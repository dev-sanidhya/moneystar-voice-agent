"""Neha's greetings, said the way people say them. Made on its own, "Hello sir, good evening!" comes out high, loud and sung. Made without a pause and running straight into her name it is quick and flat
(number 2 of eight, chosen by ear, 24 Dec), and only the greeting is kept.
  python -m scripts.greetings            the other five, made the same way, about Rs 3 of the voice
  python -m scripts.greetings FILE       use this sound for "Hello sir, good evening!"
They replace the saved lines, so the page (after a restart), calls and the sample call all use them. Run it again if her voice or pace changes."""
import asyncio, sys
import aiohttp
import numpy as np
from agent import clone as K, config as C
from agent.inworld import Inworld, ends
from agent.script import render
from agent.speech import Voice, tail, trim
from scripts.sample_call import sound

R, REST, LEVEL, TAKES = C.OUT_RATE, ", मैं नेहा बोल रही हूँ, MoneyStar से।", 3800, 5      # LEVEL: like the line that follows
pcm = lambda y: (np.clip(y, -1, 1) * 32767).astype("<i2").tobytes()


def tune(y) -> tuple[float, float]:
    """Her pitch, and how far it swings, in semitones: less is less sung"""
    v = []
    for i in range(0, len(y) - 960, 240):
        f = y[i:i + 960] - y[i:i + 960].mean()
        if np.sqrt((f * f).mean()) > .02: c = np.correlate(f, f, "full")[959:]; k = R // 420 + int(c[R // 420:R // 110].argmax()); v += [12 * np.log2(R / k)] if c[k] > .5 * c[0] else []
    v = np.array(v); m = np.median(v); v = v[abs(v - m) < 11]; return 2 ** (m / 12), float(np.percentile(v, 90) - np.percentile(v, 10))


def cut(x, w):
    """Only the greeting: up to the quietest moment before her name"""
    k = next(i for i, a in enumerate(w) if i > 2 and a["text"].strip("।,.") in ("मैं", "मै", "में")); n = R // 100; lo = max(int(w[k - 1]["end"] * 100) - 10, int(w[k - 1]["start"] * 100) + 15); hi = max(lo + 2, int(w[k]["start"] * 100) + 2)
    y = x[:(lo + int(np.argmin([np.sqrt((x[j * n:(j + 3) * n] ** 2).mean()) for j in range(lo, hi)])) + 2) * n].copy(); f = int(.035 * R); y[-f:] *= np.linspace(1, 0, f); return y


async def main(args):
    async with aiohttp.ClientSession() as http:
        v, ear, sem = Voice(http), K.Sarvam(http), asyncio.Semaphore(4)
        def keep(t, y): y = np.frombuffer(tail(pcm(y)), "<i2") / 32768; y = y * min(1.4, LEVEL / K.level(pcm(y))); k = v._key(t, ""); (v.dir / f"{k}.neha.pcm").write_bytes(pcm(y)); v.mem.pop(k, None); return y
        if args: y = keep(render("open_evening", "sir")[0], sound(args[0])); print(f"evening, sir: {len(y) / R:.2f} s, {tune(y)[0]:.0f} Hz, swing {tune(y)[1]:.1f}"); return
        async def take(t):
            async with sem:
                i = Inworld(http)
                try: b = b"".join([c async for c in ends(i.speak(t.replace(",", "").rstrip("!") + REST, v.clone["id"], 1.0), v.clone["gain"], trim, tail)])
                finally: await i.close()
                x = np.frombuffer(b[:len(b) // 2 * 2], "<i2") / 32768; w = await ear.hear(pcm(x), 20); return cut(x, w) if w else None
        for sir in ("sir", "ma'am"):
            for part in ("evening", "morning", "afternoon"):
                if (part, sir) == ("evening", "sir"): continue
                t = render(f"open_{part}", sir)[0]; ys = [y for y in await asyncio.gather(*[take(t) for _ in range(TAKES)]) if y is not None]; y = keep(t, min(ys, key=lambda y: tune(y)[1])); w = await ear.hear(pcm(y), 15)
                print(f"{part}, {sir}: {len(y) / R:.2f} s, {tune(y)[0]:.0f} Hz, swing {tune(y)[1]:.1f}, heard:", " ".join(a["text"] for a in w or []))


if __name__ == "__main__": asyncio.run(main(sys.argv[1:]))
