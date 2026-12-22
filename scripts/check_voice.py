"""How fast does Koyal start speaking on live lines? 6 requests, one after another.   python -m scripts.check_voice"""
import asyncio, time
import aiohttp
from agent import config as C
from agent.speech import Voice

async def main():
    async with aiohttp.ClientSession() as h:
        v = Voice(h)
        for t in ["Done sir, कल सुबह ग्यारह बजे का time note कर लिया है।", "sir, number है नौ आठ एक, दो तीन चार, पाँच छह सात आठ. सही है?", "जी sir, इसकी जानकारी senior loan advisor confirm कर देंगे।"] * 2:
            t0, first, n = time.perf_counter(), None, 0
            async for c in v.stream(t):
                first = first or time.perf_counter() - t0; n += len(c)
            print(f"first sound {first*1000:.0f} ms, whole line {(time.perf_counter()-t0)*1000:.0f} ms, {n/2/C.OUT_RATE:.1f} s of audio")
if __name__ == "__main__": asyncio.run(main())
