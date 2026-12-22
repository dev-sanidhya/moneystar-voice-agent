"""Mayna transcribes every saved Koyal line back. Words that don't survive the round trip are worth listening to.
python -m scripts.check_pronunciation [en]"""
import asyncio, difflib, struct, sys
import aiohttp
from agent import config as C, numbers as N
from agent.script import STATIC, STATIC_EN, render
from agent.speech import Voice, auth

EN = "en" in sys.argv


def wav(p): return b"RIFF" + struct.pack("<I", 36 + len(p)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, C.OUT_RATE, C.OUT_RATE * 2, 2, 16) + b"data" + struct.pack("<I", len(p)) + p


async def main():
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=40)) as h:
        v, sem, rows = Voice(h), asyncio.Semaphore(6), []

        async def one(i):
            t = render(i, "sir", EN)[0]; b = v.cached(t)
            if not b: return
            async with sem:
                async with h.post(f"{C.PLIVO_HTTP}/{C.PLIVO_ID}/STT/?model=mayna-v1&language=multi&mayna_languages=hi,en", headers={**auth(), "Content-Type": "audio/wav"}, data=wav(b)) as r:
                    d = await r.json()
                    if r.status != 200: rows.append((0, i, t, str(d)[:150])); return
            x = d["channels"][0]["transcript"]
            rows.append((difflib.SequenceMatcher(None, N.norm(t).split(), N.norm(x).split()).ratio(), i, t, x))
        await asyncio.gather(*map(one, STATIC_EN if EN else STATIC))
        rows.sort(); print(len(rows), "lines, average match", round(sum(r[0] for r in rows) / max(1, len(rows)), 2))
        for m, i, t, x in rows[:14]:
            a, b = N.norm(t).split(), N.norm(x).split()
            print(round(m, 2), i, [(" ".join(a[p:q]), "->", " ".join(b[r:s])) for o, p, q, r, s in difflib.SequenceMatcher(None, a, b).get_opcodes() if o != "equal"][:7])
if __name__ == "__main__": asyncio.run(main())
