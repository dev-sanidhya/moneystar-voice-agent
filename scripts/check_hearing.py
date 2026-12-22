"""How well and how fast is speech recognised? Plays 8 spoken replies in real time, side by side.   python -m scripts.check_hearing"""
import asyncio, time
import aiohttp
from agent import config as C
from agent.speech import STT
from scripts.simulate import F, tts

SAY = ["हाँ जी, बताइए", "मैं salaried हूँ, नब्बे हज़ार salary है", "Infosys में हूँ", "हाँ, HDFC का loan है, बाईस हज़ार EMI जाती है",
       "इससे CIBIL खराब तो नहीं होगा?", "नहीं", "नौ आठ एक दो तीन चार पाँच छह सात आठ", "मुझे दोबारा call मत करना"]


async def one(h, text):
    pcm = await tts(h, F, text)
    got, done = [], asyncio.Event()
    t = {}

    async def on(k, d):
        if k == "Results":
            x = d["channel"]["alternatives"][0]["transcript"]
            t.setdefault("first", time.perf_counter())
            if d["is_final"]: got.append(x); t["final"] = time.perf_counter(); done.set()
        if k == "fatal": done.set()
    logs = []
    s = STT(h, on, lambda k, d=None: logs.append((k, d)))
    run = asyncio.create_task(s.run())
    await asyncio.wait_for(s.ready.wait(), 10)
    nxt, pcm = time.perf_counter(), bytes(9600) + pcm
    end = nxt + len(pcm) / 32000
    pcm += bytes(32000 * 3)
    for i in range(0, len(pcm), 640):
        s.feed(pcm[i:i + 640]); nxt += 0.02
        await asyncio.sleep(max(0, nxt - time.perf_counter()))
    s.close()
    try: await asyncio.wait_for(run, 3)
    except asyncio.TimeoutError: pass
    return text, " ".join(got), f"final {int((t['final'] - end) * 1000)} ms after the audio ended" if "final" in t else "NO RESULT", logs


async def main():
    async with aiohttp.ClientSession() as h:
        for r in await asyncio.gather(*(one(h, x) for x in SAY), return_exceptions=True): print(r)
if __name__ == "__main__": asyncio.run(main())
