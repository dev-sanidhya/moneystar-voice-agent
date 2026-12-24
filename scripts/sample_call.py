"""A sample call to send to the client: Neha's real lines in the active voice, and a recorded customer, with the sound of the page.
  python -m scripts.sample_call [cut=7.1] [bg=2] [to=30] [out=name.mp3]     about Rs 4 of the voice the first time, then free: her lines are saved
Same script, order and timing as the first sample call (23 Dec). The customer is Sanidhya, recorded for this: recordings/my_voice/sanidhya_lines.m4a, copied from the original project."""
import asyncio, random, re, subprocess, sys, wave
import aiohttp
import numpy as np
from scipy.signal import lfilter
from agent import config as C
from agent.script import render
from agent.speech import Voice

R, WEB = C.OUT_RATE, C.ROOT / "web"
MINE = next(p for p in (C.ROOT / "recordings/my_voice/sanidhya_lines.m4a", C.ROOT.parent / "moneystar-voice-agent/recordings/my_voice/sanidhya_lines.m4a") if p.exists())
CUTS = [(.84, 1.75), (3.36, 4.67), (6.15, 8.39), (9.96, 11.26), (12.72, 15.75), (17.23, 18.87), (20.74, 22.77), (24.70, 26.48)]      # where each customer line is in that file
TURNS = [["open_evening", "open"], ["pitch1"], ["pitch_quick", "ask_employment"], ["ask_company_short"], ["ask_loans"], ["a_wa_quick"], ["k_why_slip", "wa_short"], ["q_bot", "again_wa"], ["a_done"]]
WAITS = [.75, None, .7, .6, .8, .65, .55, .7]              # how long the customer takes to answer. None: they cut in while she explains
NAME = "MoneyStar AI Calling Agent - Sample Call (new voice).mp3"


def sound(path) -> np.ndarray:
    return np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(R), "-f", "s16le", "-"], capture_output=True, check=True).stdout, "<i2") / 32768


def setting(name: str) -> float: return float(re.search(rf"\b{name}=([\d.]+)", (WEB / "index.html").read_text())[1])      # always the page's own


def biquad(x, kind, f, db, q=1.):
    """The browser's own filters"""
    A = 10 ** (db / 40); w = 2 * np.pi * f / R; c, s = np.cos(w), np.sin(w)
    if kind == "peaking": a = s / (2 * q); b, d = [1 + a * A, -2 * c, 1 - a * A], [1 + a / A, -2 * c, 1 - a / A]
    else: k = s * np.sqrt(2) * np.sqrt(A); b, d = [A * (A + 1 - (A - 1) * c + k), 2 * A * (A - 1 - (A + 1) * c), A * (A + 1 - (A - 1) * c - k)], [A + 1 + (A - 1) * c + k, -2 * (A - 1 + (A + 1) * c), A + 1 + (A - 1) * c - k]
    return lfilter(b, d, x)


def phone(x, shrill=None, voice=None):
    """phone() in web/index.html"""
    clear, late, hs, sh = setting("CLEAR"), int(setting("LATE") * R), sound(WEB / "handset.wav"), setting("SHRILL") if shrill is None else shrill; n = len(x) + len(hs); wet = np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(hs, n), n)[:len(x)]
    y = (voice or setting("VOICE")) * ((1 - clear) * wet + clear * .52 * np.r_[np.zeros(late), x[:len(x) - late]]); return biquad(biquad(y, "lowshelf", 350, -4 * sh), "peaking", 2700, 5.5 * sh, .8) if sh else y


def pair(name: str): return tuple(float(x) for x in re.search(rf"\b{name}=\[([\d.]+),([\d.]+)\]", (WEB / "index.html").read_text()).groups())


def room(n, bed="", seed=4):
    """roomSound() in web/index.html, with chance held still. bed: only that one, unchanging"""
    if bed: return np.resize(np.roll(sound(WEB / f"bg{bed}.wav"), -3 * R), n) * setting("ROOM")
    rnd, beds, out, log = random.Random(seed), [sound(WEB / f"bg{k}.wav") for k in (1, 2, 5, 4)], np.zeros(n), []; within = lambda p: rnd.uniform(*p); drift = setting("DRIFT"); s = np.arange(n) / R
    g = [np.ones(n)] + [np.zeros(n) for _ in beds[1:]]; t, now, last = within(pair("HOME")), 0, 0
    while t < n / R:
        nxt = 0 if now else rnd.choice([k for k in range(1, len(beds)) if k != last]); last = nxt or last; w = np.clip((s - t) / drift, 0, 1) * np.pi / 2; after = s >= t; g[now] = np.where(after, np.cos(w), g[now]); g[nxt] = np.where(after, np.sin(w), g[nxt]); log.append((t, (1, 2, 5, 4)[nxt])); now = nxt; t += drift + within(pair("AWAY" if now else "HOME"))
    for b, a in zip(beds, g): out += np.resize(np.roll(b, -rnd.randrange(len(b))), n) * a
    at, lv, u = [0, setting("OPENING")], [1, 1], setting("OPENING") + 8
    while u < n / R + 20: at.append(u); lv.append(within(pair("CALM"))); u += rnd.uniform(8, 18)
    print("Background: 1", *[f"| {int(a // 60)}:{a % 60:02.0f} to {k}" for a, k in log]); return out * np.interp(s, at, lv) * setting("ROOM")


def loud(x): n = R // 50; e = np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1)); return float(np.median(e[e > np.percentile(e, 95) * .1]))


def customer(x, k):
    a, b = CUTS[k]; c = x[int((a - .12) * R):int((b + .22) * R)].copy(); f = int(.07 * R); c[:f] *= np.linspace(0, 1, f) ** 2; f = int(.16 * R); c[-f:] *= np.linspace(1, 0, f) ** 2
    F = np.fft.rfft(c); fr = np.fft.rfftfreq(len(c), 1 / R); F *= 1 / np.sqrt(1 + (180 / np.maximum(fr, 1)) ** 8) / np.sqrt(1 + (fr / 3500) ** 8); return np.fft.irfft(F, len(c))      # they are on a phone


def pause_near(x, at):
    """The quietest moment close to `at`: she stops between two words"""
    n = R // 100; i = np.arange(int((at - .5) * 100), int((at + .5) * 100)); return (i[np.argmin([np.sqrt((x[j * n:(j + 4) * n] ** 2).mean()) for j in i])] + 2) / 100


async def lines(ids):
    async with aiohttp.ClientSession() as http:
        v = Voice(http); print("Voice:", v.clone["name"], "| pace", C.PACES); sem = asyncio.Semaphore(2)
        async def one(i):
            t = render(i, "sir")[0]; pace = "fast" if len(t.split()) > C.LONG_WORDS else ""
            async with sem: return i, np.frombuffer(await v.make(t, pace), "<i2") / 32768
        out = dict(await asyncio.gather(*map(one, ids))); [print("  Listen to this one, a word may be wrong:", t, w) for t, w in v.unsure.items()]; return out


async def main(args):
    cut = next((float(a[4:]) for a in args if a.startswith("cut=")), 7.1); hers = await lines([i for t in TURNS for i in t]); x = sound(MINE); rnd = random.Random(12); her, him = np.zeros(240 * R), np.zeros(240 * R); t = .9; log = []
    want = loud(phone(hers["open"])) * 10 ** (-1.5 / 20)
    def she(ids, stop=None):
        nonlocal t
        for k, i in enumerate(ids):
            y = hers[i].copy()
            if stop: y = y[:int(stop * R)]; f = int(.05 * R); y[-f:] *= np.linspace(1, 0, f)
            a = int(t * R); her[a:a + len(y)] += y; log.append((t, "Neha", i)); t += len(y) / R + (rnd.uniform(*C.LINE_GAP_S) if k < len(ids) - 1 else 0)
    def they(k):
        nonlocal t
        y = customer(x, k); y *= want / loud(y); a = int(t * R); him[a:a + len(y)] += y; log.append((t, "Customer", k + 1)); t += CUTS[k][1] - CUTS[k][0] + .12
    for n, ids in enumerate(TURNS):
        if n < 8 and WAITS[n] is None: stop = pause_near(hers[ids[0]], cut); t0 = t; she(ids, stop); t = t0 + stop - .95; they(n); t = max(t, t0 + stop)
        else:
            she(ids)
            if n < 8: t += WAITS[n]; they(n)
        t += rnd.uniform(*C.REPLY_GAP_S) if n < 8 else 1.1
    n = int(t * R); y = phone(her[:n]) + him[:n]; opt = lambda k: next((a[len(k) + 1:] for a in args if a.startswith(k + "=")), ""); n = min(n, int(float(opt("to") or 999) * R)); y = y[:n] + room(n, opt("bg")); f = int(.5 * R); y[:f] *= np.linspace(0, 1, f); f = int(.9 * R); y[-f:] *= np.linspace(1, 0, f); y *= min(1, .97 / np.abs(y).max())      # as loud as the page plays it
    if "dry" in args: (C.ROOT / "recordings" / "her_dry.pcm").write_bytes((her[:n] * 32767).astype("<i2").tobytes())
    out = C.ROOT / "recordings" / (opt("out") or NAME)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(R), "-ac", "1", "-i", "-", "-ar", "44100", "-b:a", "160k", "-metadata", "title=MoneyStar AI calling agent: sample call", str(out)], input=(y * 32767).astype("<i2").tobytes(), check=True)
    for a, who, what in log: print(f"{int(a // 60)}:{a % 60:04.1f} {who:8s} {what}")
    print("Saved:", out)


if __name__ == "__main__": asyncio.run(main(sys.argv[1:]))
