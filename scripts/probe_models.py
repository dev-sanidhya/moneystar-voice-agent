"""Which LLM answers fastest right now? 4 real requests to each, side by side.   python -m scripts.probe_models"""
import asyncio, copy, time
import aiohttp
from agent import config as C
from agent.nlu import Brain, SYSTEM

GEMINI = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-flash-lite", "gemini-3.8-flash", "gemini-3.6-flash"]


async def main():
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as h:
        b, todo = Brain(h), []
        for m in b.llms:
            for name in GEMINI if m["name"] == "gemini" else [m["model"]]:
                x = copy.deepcopy(m); x["model"] = name
                if name.startswith("gemini-2.5"): x["extra"]["reasoning_effort"] = "none"
                todo.append(x)

        async def one(m):
            out = []
            for t in ("मैं salaried हूँ 85 हज़ार मिलती है", "अपनी दुकान है मेरी", "मैं Infosys में हूँ", "processing fee कितनी है"):
                t0 = time.perf_counter()
                try:
                    r = await b._ask(m, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": f'Stage: employment\nCustomer: "{t}"'}])
                    out.append(f"{int((time.perf_counter() - t0) * 1000)}ms")
                except Exception as e: out.append(type(e).__name__ + " " + str(e)[:90].replace("\n", " "))
            return m["model"], out, r if "ms" in out[-1] else None
        for r in await asyncio.gather(*map(one, todo)): print(*r)
if __name__ == "__main__": asyncio.run(main())
