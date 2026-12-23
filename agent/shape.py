"""How Neha sounds, for every sentence: saved lines and fresh replies go through the same steps, with the same fixed numbers.
1. Pauses: each silence is matched to the word it follows (Koyal reports when it says each word) and set by the punctuation there.
2. Tune: Koyal lets every phrase fall about 6 semitones the same way, like singing. Part of that shared fall goes, the rest of her tune stays.
3. Stress: Koyal gets louder whenever she goes higher, heard as a stressed word every second or so. Only that extra loudness goes.
4. Calm: the sharp moments (1 to 3 kHz jumping out) that sound overexcited are held back.
Matched by ear and by measurement to two reference calls: Plan.md, "Voice diagnosis". Without praat-parselmouth or scipy she stays as Koyal made her."""
from __future__ import annotations
import random
from . import config as C
try:
    import numpy as np, parselmouth
    from parselmouth.praat import call
    from scipy.signal import find_peaks, resample_poly
except ImportError: parselmouth = None

R, STEP = C.OUT_RATE, .01
STOP, SOFT = "।.?!", {"sir,", "ma'am,", "देखिए,", "अच्छा,", "हाँ,", "जी,", "ji,", "तो,"}
BEFORE = {"और", "ताकि", "तो", "या", "लेकिन", "जिसमें", "क्योंकि", "and", "so", "but", "because"}


def ready() -> bool: return parselmouth is not None and C.SHAPE


def runs(m):
    d = np.diff(np.r_[0, m.astype(int), 0]); return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def smooth(x, n):
    h = np.hanning(n + 2)[1:-1]; return np.convolve(np.pad(x, n // 2, "edge"), h / h.sum(), "valid")


def rms(y, hop):
    n = len(y) // hop; return np.sqrt((y[:n * hop].reshape(n, hop) ** 2).mean(1)) if n else np.zeros(0)


# ---- pauses
def gap(word: str, nxt: str, opens: bool, rnd: random.Random) -> float | None:
    """How long she stops between these two words. None: the punctuation asks for nothing."""
    if word[-1:] in STOP: return rnd.uniform(*C.PAUSE_STOP_S)
    if word.lower() in SOFT: return .12 if opens else rnd.uniform(.2, .26)
    if word[-1:] == ",": return rnd.uniform(*C.PAUSE_COMMA_S)
    return None


def pauses(y, words, seed: str):
    """words: [(word, start, end)] in seconds from the start of y. Silences inside this stretch only."""
    h = R // 100; e = rms(y, h)
    if len(e) < 20 or len(words) < 2: return y
    rnd, end, best = random.Random(seed), len(y) / R, {}
    for a, b in runs(e < np.percentile(e, 90) * .07):
        a, b = a * .01, b * .01
        if b - a < .04 or a < .08 or b > end - .08: continue
        k = min(range(len(words) - 1), key=lambda i: abs(words[i + 1][1] - b))
        if not -.09 <= words[k + 1][1] - b <= .17: continue                   # inside a word: the closed part of p, t or k. Leave it
        if k not in best or b - a > best[k][1] - best[k][0]: best[k] = (a, b)
    out, at = [], 0
    for k in sorted(best):
        (a, b), w, nxt = best[k], words[k][0], words[k + 1][0]; have = b - a
        t = min(have, .03) if (w, nxt) in (("E", "M"), ("M", "I")) else gap(w, nxt, k == 0 or words[k - 1][0][-1:] in STOP, rnd)
        if t == .12: t = min(have, t)
        if t is None: t = rnd.uniform(.24, .3) if nxt in BEFORE and have >= .16 else .09 if have > .11 else None
        if t is None: continue
        c = (a + b) / 2; cut = max(0., have - t) / 2
        out += [y[at:int((c - cut) * R)], np.zeros(int(max(0., t - have) * R))]; at = int((c + cut) * R)
    return np.concatenate(out + [y[at:]])


# ---- tune and stress
FALL = [1.34, 2.3, 2.41, 1.92, 1.61, .99, .29, -.36, -1.13, -2.22, -3.68, -3.47]     # the tune Koyal gives every phrase, in semitones


def voiced(y):
    s = parselmouth.Sound(y, R); p = s.to_pitch(STEP, 120, 450); f = p.selected_array["frequency"]; return s, f, p.xs(), np.where(f > 0)[0]


def tune(y, heard: dict):
    """Every line sits on the same middle pitch: Koyal says questions up to 3 semitones higher, and she then sounds like someone else.
    heard: this line so far, so that one phrase can still sit a little higher than another."""
    s, f, t, on = voiced(y)
    if len(on) < 12: return y
    heard.setdefault("pitch", []).extend(f[on]); med = float(np.median(f[on])); lift = float(np.clip(C.PHRASE_LIFT * 12 * np.log2(med / np.median(heard["pitch"])), -1, 1))
    at, new = [], []
    for g in np.split(on, np.where(np.diff(on) > 20)[0] + 1):
        st = 12 * np.log2(f[g] / med); x = (g - g[0]) / max(1, g[-1] - g[0])
        at.extend(g); new.extend((st - C.FALL_CUT * min(1, len(g) / 80) * np.interp(x, np.linspace(0, 1, 12), FALL)) * C.TUNE)
    new = np.array(new); new += lift - np.median(new); tier = call("Create PitchTier", "t", 0, s.duration)
    for i, v in zip(at, new): call(tier, "Add point", float(t[i]), float(np.clip(C.MID_HZ * 2 ** (v / 12), 130, 430)))
    m = call(s, "To Manipulation", STEP, 120, 450); call([tier, m], "Replace pitch tier")
    return call(m, "Get resynthesis (overlap-add)").values[0]


def unlink(y, k=.8):
    """Take away the loudness that rides on high notes."""
    s, f, t, on = voiced(y)
    if len(on) < 12: return y
    h = R // 100; pad = np.pad(y, h); at = np.clip((t * R).astype(int), 0, len(y) - 1)
    db = 20 * np.log10(np.array([np.sqrt(np.mean(pad[i:i + 2 * h] ** 2)) for i in at]) + 1e-6); g = np.zeros(len(t)); med = np.median(f[on])
    for q in np.split(on, np.where(np.diff(on) > 20)[0] + 1):
        if len(q) < 30: continue
        a, b = q[0], q[-1] + 1; c = smooth(np.interp(np.arange(a, b), q, 12 * np.log2(f[q] / med)), 9); L = smooth(np.maximum(db[a:b], db[a:b].max() - 24), 13)
        ok = db[a:b] > db[a:b].max() - 20; c = c - c[ok].mean(); slope = max(0, np.sum(c[ok] * (L[ok] - L[ok].mean())) / max(1e-6, np.sum(c[ok] ** 2))); g[a:b] = np.clip(-k * slope * c, -5, 4)
    return y * 10 ** (np.interp(np.arange(len(y)) / R, t, smooth(g, 9)) / 20)


def syllables(y):
    """(centre, pitch in semitones, loudness, length, start, end) of each"""
    s = parselmouth.Sound(resample_poly(y, 2, 3), R * 2 // 3); it = s.to_intensity(80, .005); v, t = it.values[0], it.xs(); p = s.to_pitch_ac(.01, 120, very_accurate=False, pitch_ceiling=500)
    k, _ = find_peaks(v, height=np.percentile(v, 95) - 18, prominence=1.5); k = [i for i in k if p.get_value_at_time(t[i]) > 0]; out = []
    for n, i in enumerate(k):
        a = k[n - 1] if n and t[i] - t[k[n - 1]] < .45 else None; b = k[n + 1] if n + 1 < len(k) and t[k[n + 1]] - t[i] < .45 else None
        lo = a + int(np.argmin(v[a:i])) if a is not None else max(0, i - 16); hi = i + int(np.argmin(v[i:b])) if b is not None else min(len(v) - 1, i + 24)
        f = [q for q in (p.get_value_at_time(x) for x in np.arange(t[lo], t[hi], .01)) if q > 0]
        if f: out.append((t[i], 12 * np.log2(np.percentile(f, 80)), v[i], t[hi] - t[lo], t[lo], t[hi]))
    return np.array(out)


def soften(y, keep=3, rounds=2):
    """Syllables that stand out from their neighbours in loudness, pitch and length are brought down. One in `keep` stays, so what is left is uneven, as in real talk."""
    for r in range(rounds):
        Y = syllables(y)
        if len(Y) < 5: return y
        Z = np.zeros((len(Y), 3))
        for i in range(len(Y)):
            w = [j for j in range(max(0, i - 4), min(len(Y), i + 5)) if j != i and abs(Y[j, 0] - Y[i, 0]) < 1.1]
            if len(w) >= 3: Z[i] = Y[i, 1:4] - np.median(Y[w, 1:4], 0)
        q = np.clip(Z[:, 0], -6, 8) / 2.6 + np.clip(Z[:, 1], -8, 8) / 3.2 + np.clip(Z[:, 2], -.12, .2) / .075
        big = [i for i in range(len(Y)) if q[i] > 1.6]; hold = {max(big[k:k + keep], key=lambda i: q[i]) for k in range(0, len(big), keep)}
        tt = np.arange(int(len(y) / R * 200) + 2) / 200; g, dur = np.zeros(len(tt)), []
        for i in range(len(Y)):
            a, b, ex = Y[i, 4], Y[i, 5], Z[i, 1]; cut = C.STRESS_CUT * (.45 if i in hold else 1) * max(0, ex - 1.2) if ex > 0 else -C.STRESS_CUT * .45 * max(0, -ex - 2.5)
            g[(tt >= a) & (tt <= b)] -= np.clip(cut, -2.5, 6)
            if r == 0 and i in big and i not in hold and Z[i, 2] > .03: dur.append((a, b, max(.78, 1 - .5 * Z[i, 2] / (b - a))))
        y = y * 10 ** (np.interp(np.arange(len(y)) / R, tt, smooth(g, 17)) / 20)
        if dur:
            s = parselmouth.Sound(y, R); m = call(s, "To Manipulation", .01, 120, 500); D = call("Create DurationTier", "d", 0, s.duration)
            for a, b, k in dur:
                for t, v in ((a, 1), (a + .012, k), (b - .012, k), (b, 1)): call(D, "Add point", float(t), float(v))
            call([D, m], "Replace duration tier"); y = call(m, "Get resynthesis (overlap-add)").values[0]
    return y


# ---- calm
def unpush(y, heard: dict, cap=-13., ratio=.45, n=768, h=240):
    """Where 1 to 3.2 kHz jumps out against the body of the voice, hold that part back for that moment. Then bring the whole line to the same brightness and
    loudness as every other line."""
    w = np.hanning(n + 1)[:-1]; x = np.pad(y, (n, n + h)); F = np.lib.stride_tricks.sliding_window_view(x, n)[::h] * w; Z = np.fft.rfft(F, axis=1); f = np.fft.rfftfreq(n, 1 / R); X = np.abs(Z) ** 2
    lo = 10 * np.log10(X[:, (f > 200) & (f < 1000)].sum(1) + 1e-9); hi = 10 * np.log10(X[:, (f > 1000) & (f < 3200)].sum(1) + 1e-9)
    cut = np.where(lo > np.percentile(lo, 95) - 26, np.clip((hi - lo - cap) * (1 - ratio), 0, 8), 0); cut = np.convolve(np.pad(cut, 2, "edge"), np.ones(5) / 5, "valid")
    top = np.clip((np.log2(np.maximum(f, 1)) - np.log2(850)) / (np.log2(1500) - np.log2(850)), 0, 1)
    Z = Z * 10 ** (-cut[:, None] * top / 20); X = np.abs(Z) ** 2; body = (f > 200) & (f < 1000); v = lo > np.percentile(lo, 95) - 20
    e = heard.setdefault("energy", [0., 0., 0]); e[0] += X[v][:, body].sum(); e[1] += X[v][:, (f > 1000) & (f < 3200)].sum(); e[2] += int(v.sum())
    bright, loud = 10 * np.log10(e[1] / e[0] + 1e-9), 10 * np.log10(e[0] / max(1, e[2]) + 1e-9)
    Z = Z * 10 ** ((np.clip(C.BRIGHT_DB - bright, -3, 3) * top + np.clip(C.LOUD_DB - loud, -4, 4)) / 20)
    G = np.fft.irfft(Z, n, axis=1) * w; out, norm = np.zeros(len(x)), np.zeros(len(x))
    for i in range(len(G)): out[i * h:i * h + n] += G[i]; norm[i * h:i * h + n] += w * w
    return (out / np.maximum(norm, 1e-3))[n:n + len(y)]


def shape(pcm: bytes, words=(), seed: str = "", heard: dict | None = None) -> bytes:
    """One stretch of speech, 16-bit in and out."""
    if not ready() or len(pcm) < R // 2: return pcm                              # under a quarter of a second
    try:
        y = np.frombuffer(pcm[:len(pcm) // 2 * 2], "<i2").astype(float) / 32768
        heard = {} if heard is None else heard
        if words: y = pauses(y, words, seed)
        y = unpush(soften(unlink(tune(y, heard))), heard)
        return (np.clip(y, -.98, .98) * 32767).astype("<i2").tobytes()
    except Exception: return pcm                                                 # a livelier line is better than none
