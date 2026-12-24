"""How long customers wait for an answer, in whole conversations with the real voice and the real model.   python -m scripts.time_replies
The customer is typed and hearing is played by a stand-in that answers as late as Plivo Mayna does (HEAR_S), so no Plivo credit is used. Costs a few rupees of the voice.
Compare with the last calls on the Plivo setup: middle 1.56 s, most between 1.4 and 2.2 s."""
import asyncio, contextvars, json, statistics as st, sys, time
from aiohttp import ClientSession, WSMsgType, web
from aiohttp.test_utils import TestServer
from agent import config as C

MARKS: contextvars.ContextVar = contextvars.ContextVar("marks", default=None)      # one call's clock: what happened when, in the current reply
HEAR_S = .45           # a pause of 0.25 s is noticed, then Mayna needs about 0.2 s for the final text
TALKS = [["हाँ बोलिए", "मतलब इसमें होगा क्या मेरा, थोड़ा समझाओ", "और ये बाद में EMI बढ़ा तो नहीं दोगे तुम लोग", "मैं salaried हूँ", "एक startup है, Zepto में हूँ", "मैं अपनी salary slip क्यों भेजूँ तुम्हें", "वो तो सब बोलते हैं, फिर data बेच देते हैं"],
         ["हाँ जी, short में बताइए", "मेरा business है", "इसमें ब्याज कितना लगेगा", "अभी वाली से कम है क्या", "मेरा CIBIL 600 है, मिलेगा?", "आप कोई robot तो नहीं हो", "wife से पूछकर बताता हूँ"]]


def trace():
    """Note the time of every step inside a reply"""
    from agent import call, inworld, nlu, writer
    def note(name, first=True):
        m = MARKS.get()
        if m is not None and (not first or name not in m): m[name] = time.perf_counter()
    run, on, stream, speak, feed = call.Call.run, call.Call.on_stt, nlu.Brain._stream, inworld.Inworld.speak, writer.Say.feed
    async def run_(self): MARKS.set({}); self.marks_ = MARKS.get(); await run(self)
    async def on_(self, kind, d):
        if kind == "Results" and d.get("is_final"): self.marks_.clear(); self.marks_["words"] = time.perf_counter()
        return await on(self, kind, d)
    async def stream_(self, m, *a): note("asked"); return await stream(self, m, *a)
    def feed_(self, text, last=False):
        n = self.good; feed(self, text, last)
        if self.good and not n: note("sentence")
    async def speak_(self, *a):
        note("to voice")
        async for b in speak(self, *a): note("voice"); yield b
    send = call.Call.send
    async def send_(self, **k):
        if k.get("t") == "latency": m = self.marks_; k["steps"] = {n: round(m[n] - m["words"], 3) for n in ("asked", "sentence", "to voice", "voice") if n in m and "words" in m} | {"out": round(self.play_start - m.get("words", self.play_start), 3)}
        return await send(self, **k)
    call.Call.run, call.Call.on_stt, nlu.Brain._stream, writer.Say.feed, inworld.Inworld.speak, call.Call.send = run_, on_, stream_, feed_, speak_, send_


async def main():
    ears = {}; trace()
    async def stt(req):
        ws = web.WebSocketResponse(); await ws.prepare(req); me = {"ws": ws, "n": 0}; ears[len(ears)] = me
        async for m in ws:
            if m.type == WSMsgType.BINARY: me["n"] += len(m.data)
            elif m.type == WSMsgType.TEXT and "CloseStream" in m.data: await ws.close()
        return ws
    app = web.Application(); app.router.add_get("/A/STT/Realtime/", stt); plivo = TestServer(app); await plivo.start_server(); C.PLIVO_ID, C.PLIVO_TOKEN, C.SPEECH, C.PLIVO_WS = "A", "t", "plivo", str(plivo.make_url("")).rstrip("/")
    from agent import server
    srv = TestServer(server.make_app()); await srv.start_server(); rows, one_by_one = [], asyncio.Lock()
    async with ClientSession() as h:
        async def call(lines):
            async with one_by_one:                              # so each customer gets their own ear
                n = len(ears); ws = await h.ws_connect(srv.make_url("/call"))
                while n not in ears: await asyncio.sleep(.02)
            seen, got = [], asyncio.Event()
            async def read():
                async for m in ws:
                    if m.type == WSMsgType.TEXT: seen.append(json.loads(m.data)); got.set()
            async def mic():
                while not ws.closed: await ws.send_bytes(bytes(640)); await asyncio.sleep(.02)
            async def until(f, t=15):
                end = time.perf_counter() + t
                while time.perf_counter() < end:
                    if x := next((m for m in seen if f(m)), None): return x
                    got.clear()
                    try: await asyncio.wait_for(got.wait(), .2)
                    except asyncio.TimeoutError: pass
            jobs = [asyncio.create_task(read()), asyncio.create_task(mic())]; await until(lambda m: m["t"] == "end_of_turn")
            for say in lines:
                last = max(m["seq"] for m in seen if m["t"] == "end_of_turn"); await ws.send_json({"t": "played", "seq": last}); await asyncio.sleep(.3); seen.clear()
                end = ears[n]["n"] / 32000; await asyncio.sleep(HEAR_S)
                if ears[n]["ws"].closed or ws.closed: break
                await ears[n]["ws"].send_json({"type": "Results", "is_final": True, "speech_final": True, "start": 0, "duration": .1, "channel": {"alternatives": [{"transcript": say, "words": [{"word": "x", "start": 0, "end": end}]}]}})
                lat = await until(lambda m: m["t"] == "latency"); done = await until(lambda m: m["t"] == "end_of_turn"); text = " ".join(m["text"] for m in seen if m["t"].startswith("agent"))
                if lat: rows.append((lat["ms"], lat.get("by") or "", say, text, lat.get("steps") or {}))
                if not done or any(m["t"] == "ended" for m in seen): break
            [j.cancel() for j in jobs]; await ws.close()
        await asyncio.gather(*map(call, TALKS))
    await srv.close(); await plivo.close()
    for ms, by, say, text, _ in rows: print(f"{ms / 1000:.2f} s  [{by}]  {say}  ->  {text[:230]}")
    rule = [r[0] for r in rows if r[1] == "rule"]; model = [r[0] for r in rows if r[1] != "rule"]
    for name, x in (("all", [r[0] for r in rows]), ("script", rule), ("model", model)):
        if x: print(f"\n{name}: {len(x)} replies, middle {st.median(x) / 1000:.2f} s, {min(x) / 1000:.2f} to {max(x) / 1000:.2f} s")
    for name, pick in (("script", lambda b: b == "rule"), ("model", lambda b: b != "rule")):
        s = [(r[0] / 1000, r[4]) for r in rows if pick(r[1]) and {"to voice", "voice", "out"} <= set(r[4])]
        if not s: continue
        mid = lambda f: st.median(f(ms, x) for ms, x in s); w = [(ms, x) for ms, x in s if "sentence" in x and "asked" in x]; wrote = len(w) > 1; s = w if wrote else s
        print(f"\nWhere the time goes, {name} replies (middle of {len(s)}):\n  noticing the end and getting the words {mid(lambda ms, x: ms - x['out']):.2f} s"); 
        if wrote: print(f"  the model writes the first sentence {mid(lambda ms, x: x['sentence'] - x['asked']):.2f} s\n  waiting to be sure they have finished, and handing over {mid(lambda ms, x: x['to voice'] - (x['sentence'] - x['asked'])):.2f} s")
        else: print(f"  waiting to be sure they have finished {mid(lambda ms, x: x['to voice']):.2f} s")
        print(f"  the voice starts {mid(lambda ms, x: x['voice'] - x['to voice']):.2f} s\n  safety buffer, and the natural gap if there is time left {mid(lambda ms, x: x['out'] - x['voice']):.2f} s")


if __name__ == "__main__": asyncio.run(main())
