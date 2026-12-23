"""Many calls at once against the running code with fake Plivo and LLM servers: does one busy process keep every call quick?
python -m scripts.many_calls [calls]   (default 30, the pilot's peak). About 30 s."""
import asyncio, os, pathlib, resource, sys, tempfile, time
import aiohttp
from aiohttp import web
from aiohttp.test_utils import TestServer
from agent import config as C, server
from tests.test_call import Client, Fake

N = int(sys.argv[1]) if len(sys.argv) > 1 else 30


async def main():
    made = []

    async def stt(req):
        f = Fake(); f.tag = len(made); made.append(f); return await f.stt_ws(req)
    base = Fake(); base.llm_delay = 0.4; base.tts_ms = 10
    base.llm = {"TCS": {"intent": "info", "company": "TCS"}, "HDFC": {"intent": "info", "has_loan": True, "lenders": "HDFC", "emi": 20000}, "CIBIL": {"intent": "question", "q": "cibil"}}
    app = web.Application()
    app.router.add_get("/A/STT/Realtime/", stt); app.router.add_get("/A/TTS/Realtime/", base.tts_ws); app.router.add_post("/A/TTS/", base.tts); app.router.add_post("/chat", base.chat)
    p = TestServer(app); await p.start_server(); u = str(p.make_url("")).rstrip("/")
    C.SPEECH, C.PLIVO_ID, C.PLIVO_TOKEN, C.PLIVO_WS, C.PLIVO_HTTP, C.MAX_CALLS = "plivo", "A", "t", u.replace("http", "ws", 1), u, N + 1
    C.LLMS = [dict(name="a", key="k", url=u + "/chat", model="m", extra={})]
    C.ROOT = pathlib.Path(tempfile.mkdtemp()); (C.ROOT / "web").mkdir()
    s = TestServer(server.make_app()); await s.start_server()
    lat, ends, lag = [], [], []

    async def beat():
        while True:
            t = time.perf_counter(); await asyncio.sleep(0.02); lag.append(time.perf_counter() - t - 0.02)

    async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(limit=0)) as h:
        for _ in range(200):
            j = await (await h.get(s.make_url("/health"))).json()
            if j["ready"]: break
            await asyncio.sleep(0.05)
        else: print("not ready:", j); os._exit(1)
        print("ready", flush=True)
        hb = asyncio.create_task(beat())
        lock = asyncio.Lock()

        async def one(i):
            await asyncio.sleep(i * 0.1)
            async with lock:
                n = len(made); ws = await h.ws_connect(s.make_url("/call"))
                while len(made) == n: await asyncio.sleep(0.005)
                f = made[n]
            c = Client(ws)

            async def mic():
                nxt = time.perf_counter()
                while not ws.closed:
                    await ws.send_bytes(bytes(640)); nxt += 0.02; await asyncio.sleep(max(0, nxt - time.perf_counter()))
            m = asyncio.create_task(mic())
            await c.agent("Main Neha", 10)
            for said, want in (("हाँ बोलिए", "Flexi Overdraft"), ("salaried हूँ 90000", "kaun si company"), ("मैं TCS में हूँ", "Got it"), ("HDFC का loan है 20000 EMI", "latest salary slip"), ("CIBIL खराब होगा क्या", "soft inquiry"), ("हाँ", "Done sir")):
                await asyncio.sleep(1.5); await c.finish_playing(); await f.said(said); await c.agent(want, 10)
            await c.finish_playing(); ends.append((await c.wait(lambda x: x["t"] == "ended", 10))["outcome"])
            lat.extend(x["ms"] for x in c.msgs if x["t"] == "latency"); m.cancel()
        t0 = time.process_time(), time.perf_counter()
        res = await asyncio.gather(*(one(i) for i in range(N)), return_exceptions=True)
        cpu = (time.process_time() - t0[0]) / (time.perf_counter() - t0[1]); hb.cancel()
    bad = [repr(r)[:160] for r in res if r]
    lat.sort(); lag.sort()
    print(f"{N} calls at once: {ends.count('qualified')} finished correctly, {len(bad)} failed {bad[:2]}")
    print(f"reply time p50 {lat[len(lat)//2]} ms, p95 {lat[int(len(lat)*.95)]} ms, max {lat[-1]} ms (the fake LLM takes 400 ms)")
    print(f"process stalls p99 {lag[int(len(lag)*.99)]*1000:.0f} ms, CPU {cpu*100:.0f}% of one core (this includes the fake servers and customers), memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1e6:.0f} MB")
    os._exit(0)
if __name__ == "__main__": asyncio.run(main())
