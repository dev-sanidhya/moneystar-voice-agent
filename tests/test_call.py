"""Whole pipeline over real sockets, with a fake Plivo and a fake LLM."""
import array, asyncio, json, math
import pytest_asyncio
from aiohttp import ClientSession, web, WSMsgType
from aiohttp.test_utils import TestServer
from agent import config as C, server


class Fake:
    def __init__(self): self.stt = None; self.conns = 0; self.closed = 0; self.llm = {}; self.llm_delay = 0; self.llm_fail = False; self.tts_fail = False; self.audio = 0; self.tts_ms = 40
    async def stt_ws(self, req):
        ws = web.WebSocketResponse(); await ws.prepare(req); self.stt = ws; self.conns += 1
        async for m in ws:
            if m.type == WSMsgType.BINARY: self.audio += len(m.data)
            elif "Finalize" in m.data: self.finalized = getattr(self, "finalized", 0) + 1
            elif "CloseStream" in m.data: self.closed += 1; await ws.close()
        return ws
    async def tts(self, req):
        d = await req.json()
        if self.tts_fail and "live-fail" in d["text"]: return web.json_response({"error": "x"}, status=500)
        n = int(C.OUT_RATE * len(d["text"]) * self.tts_ms / 1000 / 10)
        return web.Response(body=array.array("h", [int(6000 * math.sin(i / 9)) for i in range(n)]).tobytes())
    async def tts_ws(self, req):
        """Koyal's live connection: sound in pieces, with the time of every character. Several replies, one after another"""
        ws = web.WebSocketResponse(); await ws.prepare(req)
        async for m in ws:
            d = json.loads(m.data); text, cid = d["text"], d["context_id"]
            if self.tts_fail and "live-fail" in text: await ws.send_json({"type": "error", "context_id": cid, "code": "x", "message": "x", "status_code": 500}); continue
            each = self.tts_ms / 10; n = int(C.OUT_RATE * len(text) * each / 1000); pcm = array.array("h", [int(6000 * math.sin(i / 9)) for i in range(n)]).tobytes(); head = len(cid).to_bytes(2, "little") + cid.encode()
            await ws.send_json({"type": "timestamps", "context_id": cid, "chars": list(text), "start_ms": [int(i * each) for i in range(len(text))], "duration_ms": [int(each)] * len(text)})
            for i in range(0, len(pcm), 48000): await ws.send_bytes(head + pcm[i:i + 48000])
            await ws.send_json({"type": "done", "context_id": cid, "characters": len(text)})
        return ws
    async def chat(self, req):
        d = await req.json(); user = d["messages"][1]["content"]
        await asyncio.sleep(self.llm_delay)
        if self.llm_fail: return web.Response(status=500)
        out = next((v for k, v in self.llm.items() if k in user.split("Customer:")[1]), {"intent": "unclear"})
        return web.json_response({"choices": [{"message": {"content": json.dumps(out)}}]})
    async def ev(self, **k): await self.stt.send_json(k)
    async def said(self, text, final=True):
        await self.ev(type="Results", is_final=final, speech_final=final, start=0, duration=0.1,
                      channel={"alternatives": [{"transcript": text, "words": [{"word": "x", "start": 0, "end": self.audio / 32000}]}]})


class Client:
    def __init__(self, ws): self.ws = ws; self.msgs = []; self.bytes = 0; self.task = asyncio.create_task(self.run())
    async def run(self):
        async for m in self.ws:
            if m.type == WSMsgType.TEXT: self.msgs.append(json.loads(m.data))
            else: self.bytes += len(m.data) - 4
    async def wait(self, pred, t=4):
        for _ in range(int(t / 0.01)):
            for m in self.msgs:
                if pred(m): return m
            await asyncio.sleep(0.01)
        raise AssertionError([m for m in self.msgs if m["t"] not in ("state",)][-6:])
    async def agent(self, needle, t=4): return await self.wait(lambda m: m["t"] == "agent" and needle in m["text"], t)
    async def finish_playing(self):
        a = [m for m in self.msgs if m["t"] == "agent"][-1]
        await self.wait(lambda m: m["t"] == "end_of_turn" and m["seq"] == a["seq"])
        await self.ws.send_json({"t": "played", "seq": a["seq"]}); await asyncio.sleep(0.02)


@pytest_asyncio.fixture
async def rig(monkeypatch, tmp_path):
    f = Fake(); app = web.Application()
    app.router.add_get("/A/STT/Realtime/", f.stt_ws); app.router.add_get("/A/TTS/Realtime/", f.tts_ws); app.router.add_post("/A/TTS/", f.tts); app.router.add_post("/chat", f.chat)
    plivo = TestServer(app); await plivo.start_server()
    monkeypatch.setattr(C, "REPLY_GAP_S", (0, 0)); monkeypatch.setattr(C, "SPEECH", "plivo"); monkeypatch.setattr(C, "SHAPE", False);      # the sound itself is tested in test_live_call.py
    monkeypatch.setattr(C, "LLM_SPEAKS", False); monkeypatch.setattr(C, "RECORD_LINES", True); monkeypatch.setattr(C, "PLIVO_ID", "A"); monkeypatch.setattr(C, "PLIVO_TOKEN", "t")
    monkeypatch.setattr(C, "PLIVO_WS", str(plivo.make_url("")).rstrip("/")); monkeypatch.setattr(C, "PLIVO_HTTP", str(plivo.make_url("")).rstrip("/"))
    monkeypatch.setattr(C, "LLMS", [dict(name="a", key="k", url=str(plivo.make_url("/chat")), model="m", extra={}), dict(name="b", key="k", url=str(plivo.make_url("/chat")), model="m", extra={})])
    monkeypatch.setattr(C, "ROOT", tmp_path); (tmp_path / "web").mkdir()
    from agent.speech import Voice
    real = Voice.prewarm
    async def only_what_is_needed(self, sirs=("sir", "ma'am"), progress=lambda d, n: None, lang="", pace=""):
        if sirs == ("sir",) and not lang and not pace: await real(self, sirs, progress)     # one set is enough here: thousands of files per test choke the disk
    monkeypatch.setattr(Voice, "prewarm", only_what_is_needed)
    srv = TestServer(server.make_app()); await srv.start_server()
    async with ClientSession() as h:
        for _ in range(400):
            if (await (await h.get(srv.make_url("/health"))).json())["ready"]: break
            await asyncio.sleep(0.01)
        ws = await h.ws_connect(srv.make_url("/call?phone=9876543210")); c = Client(ws)
        await c.agent("Main Neha")
        for _ in range(200):
            if f.stt: break
            await asyncio.sleep(0.01)
        c.root = tmp_path; c.http = h; c.srv = srv
        yield f, c
        await ws.close()
    await srv.close(); await plivo.close()


async def test_happy_path_is_fast_and_closes_the_paid_stream(rig):
    f, c = rig
    f.llm = {"TCS": {"intent": "info", "company": "TCS"}, "salaried": {"intent": "info", "employment": "salaried", "salary": 90000}, "HDFC": {"intent": "info", "has_loan": True, "lenders": "HDFC", "emi": 20000}}
    for said, expect in (("हाँ बोलिए", "Flexi Overdraft"), ("salaried हूँ 90000", "kaun si company"), ("TCS में", "Got it sir"), ("HDFC का है 20000 EMI", "ek latest salary slip"), ("हाँ", "Done sir!")):
        await c.finish_playing(); await f.said(said); await c.agent(expect)
    await c.finish_playing()
    end = await c.wait(lambda m: m["t"] == "ended"); assert end["outcome"] == "qualified" and end["lead"]["salary"] == 90000
    lat = [m["ms"] for m in c.msgs if m["t"] == "latency"]; assert len(lat) == 5 and max(lat) < 900, lat      # the fake marks speech as ending in audio that is 0.1 s old (Gate), so this reads 0.1 s high
    await asyncio.sleep(0.1); assert f.closed == 1
    log = json.loads(next((c.root / "calls").glob("*.json")).read_text()); assert log["outcome"] == "qualified" and log["usage"]["llm_calls"] == 0


async def test_backchannel_does_not_stop_him_but_real_speech_does(rig):
    f, c = rig
    await c.finish_playing(); await f.said("हाँ"); await c.agent("Flexi Overdraft")
    await asyncio.sleep(0.1); await f.ev(type="SpeechStarted"); await f.said("हाँ हाँ", False); await f.said("अच्छा"); await asyncio.sleep(0.3)
    assert not any(m["t"] == "clear" for m in c.msgs) and not any(m["t"] == "duck" for m in c.msgs)
    f.llm = {"rate": {"intent": "question", "q": "amount"}}
    await asyncio.sleep(1.0); await f.said("एक मिनट rate कितना", False); await c.wait(lambda m: m["t"] == "clear")
    await f.said("एक मिनट rate कितना है"); await c.agent("Exact amount aur rate")


async def test_echo_of_his_own_voice_is_ignored(rig):
    f, c = rig
    await asyncio.sleep(0.05); await f.said("आपकी monthly EMI कम करने के एक special overdraft plan", False); await asyncio.sleep(0.2)
    assert not any(m["t"] == "clear" for m in c.msgs)


async def test_pause_mid_sentence_is_joined(rig):
    f, c = rig
    f.llm = {"busy": {"intent": "busy", "when": "शाम 6 बजे"}, "देखिए": {"intent": "yes"}}
    await c.finish_playing(); await f.said("देखिए ठीक है"); await c.agent("Flexi Overdraft"); await asyncio.sleep(0.2)
    await f.said("पर अभी busy हूँ शाम 6 बजे करना"); await c.agent("time note kar liya")
    assert any(m["t"] == "rejoin" for m in c.msgs)


async def test_hesitation_waits(rig):
    f, c = rig
    await c.finish_playing(); n = len([m for m in c.msgs if m["t"] == "agent"])
    f.llm = {"लेकिन": {"intent": "busy"}}
    await f.said("हाँ लेकिन"); await asyncio.sleep(0.6); assert len([m for m in c.msgs if m["t"] == "agent"]) == n


async def test_llm_down_uses_rules_and_slow_llm_gets_a_filler(rig, monkeypatch):
    monkeypatch.setattr(C, "FILLER_AFTER", 0.7)
    f, c = rig
    f.llm_fail = True
    await c.finish_playing(); await f.said("अभी मैं meeting में हूँ यार बाद में बात करते हैं प्लीज"); await c.agent("Kaunsa time best")
    f.llm_fail = False; f.llm_delay = 1.2; f.llm = {"सुबह": {"intent": "info", "when": "कल सुबह"}}
    await c.finish_playing(); b = c.bytes; await f.said("मेरे ख्याल से आप ना कल सुबह कर लीजिए")
    await asyncio.sleep(0.95); assert c.bytes > b; await c.agent("कल सुबह ka time note")


async def test_early_thinking_saves_time_and_asks_once(rig, monkeypatch):
    f, c = rig
    monkeypatch.setattr(C, "EARLY_THINK", True); f.llm_delay = 0.9; f.llm = {"मेरी दुकान": {"intent": "info", "employment": "self_employed"}}
    await c.finish_playing(); await f.said("मेरी दुकान छोटी सी इधर market में ही है", False); await asyncio.sleep(1.1)
    await f.said("मेरी दुकान छोटी सी इधर market में ही है।"); await c.agent("customized application form")
    assert (await c.wait(lambda m: m["t"] == "latency"))["ms"] < 600
    await c.finish_playing(); await f.said("हाँ भेज", False); await f.said("हाँ भेज दो"); await c.agent("Done sir!")  # changed words: rethought


async def test_stt_drop_reconnects(rig):
    f, c = rig
    await c.finish_playing(); await f.stt.close(); 
    for _ in range(300):
        if f.conns == 2: break
        await asyncio.sleep(0.01)
    assert f.conns == 2; await asyncio.sleep(0.05); await f.said("हाँ"); await c.agent("Flexi Overdraft")


async def test_silence_then_goodbye(rig, monkeypatch):
    f, c = rig
    monkeypatch.setattr(C, "SILENCE_S", 0.3); await c.finish_playing()
    # patience for the first check was set at call start
    await c.agent("awaaz aa rahi hai", 8); await c.finish_playing(); await c.agent("ek minute le sakti", 3); await c.finish_playing(); await c.agent("awaaz nahi aa rahi", 3)
    await c.finish_playing(); assert (await c.wait(lambda m: m["t"] == "ended"))["outcome"] == "no_response"


async def test_bad_client_input_is_survived(rig):
    f, c = rig
    for bad in ("[1,2]", "5", "not json", '{"t":"played","seq":"x"}', '{"t":9}'): await c.ws.send_str(bad)
    await c.ws.send_bytes(b"\0" * 641); await c.ws.send_bytes(b"\0" * 639)
    for _ in range(8): await c.ws.send_bytes(b"\0" * 640)
    await asyncio.sleep(0.1)
    assert f.audio % 2 == 0 and f.audio >= 1280; await c.finish_playing(); await f.said("हाँ"); await c.agent("Flexi Overdraft")


async def test_hangup_mid_sentence_and_foreign_origin(rig):
    f, c = rig
    r = await c.http.get(c.srv.make_url("/call"), headers={"Origin": "https://evil.example"}); assert r.status == 403
    await c.ws.send_json({"t": "hangup"}); assert (await c.wait(lambda m: m["t"] == "ended"))["outcome"] == "customer_hangup"


async def test_dnc_while_he_is_talking(rig):
    f, c = rig
    await asyncio.sleep(0.05); await f.said("मुझे दोबारा call मत करना"); await c.agent("do-not-call list"); await c.finish_playing()
    assert (await c.wait(lambda m: m["t"] == "ended"))["outcome"] == "do_not_call"
