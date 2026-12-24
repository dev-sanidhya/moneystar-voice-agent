"""Backgrounds to choose from: people on calls far away, typing, small desk sounds, and hardly any hum. No machine rumble, which is what made the first one sound like a factory.
The far-off people are Plivo's ready-made voices (data/voices), cut up and blurred by the room so that no word can be made out. Nobody real is heard. Free.
  python -m scripts.make_backgrounds        writes web/bg1.wav and so on, all equally loud to the ear"""
import json, re, subprocess
import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt
from agent import config as C

R, WEB, S, FADE, LUFS = 24000, C.ROOT / "web", 64, 3, -50.0      # LUFS: as loud as the first bed was at ROOM .45
# far: people across the room (how many, how much of the time each talks, how loud). near: one person a few desks away. keys: bursts of typing. hum: air conditioning
SETS = {"1": ("Quiet office, a few people talking", dict(far=3, talk=.3, far_db=0, near=0, keys=9, keys_db=-5, desk=7, ring=0, hum=-13)),
        "2": ("Call centre, light", dict(far=7, talk=.42, far_db=0, near=0, keys=14, keys_db=-9, desk=5, ring=1, hum=-16)),
        "3": ("Call centre, busier", dict(far=13, talk=.6, far_db=0, near=1, near_db=-3, keys=16, keys_db=-12, desk=4, ring=2, hum=-20)),
        "4": ("Small office, someone at a nearby desk", dict(far=2, talk=.3, far_db=-5, near=1, near_db=0, keys=16, keys_db=-3, desk=10, ring=0, hum=-13)),
        "5": ("Almost silent office, mostly typing", dict(far=2, talk=.16, far_db=-2, near=0, keys=20, keys_db=0, desk=9, ring=0, hum=-9))}


def band(x, lo, hi, order=2): return sosfilt(butter(order, [lo, hi], "band", fs=R, output="sos"), x)
def rms(x): return np.sqrt(np.mean(x ** 2)) + 1e-12
def at(x, db): return x * 10 ** (db / 20) / rms(x)


def hall(g, seconds, lo, hi):
    """The sound of the room between them and her phone"""
    n = int(seconds * 1.6 * R); ir = g.normal(size=n) * np.exp(-6.9 * np.arange(n) / (seconds * R)); ir[:int(.012 * R)] = 0; ir = band(ir, lo, hi); return ir / np.sqrt((ir ** 2).sum())


def murmur(g, x):
    """The same voice and tune with the pieces in another order, so nothing said can be followed: 0.12 to 0.3 s each, joined softly"""
    f = int(.025 * R); p = []; i = 0
    while i < len(x) - f * 3: m = int(g.uniform(.12, .3) * R); p.append(x[i:i + m + f]); i += m
    p = [q for q in p if len(q) > 3 * f]; order = sorted(range(len(p)), key=lambda k: k + g.uniform(-3.5, 3.5)); out = np.zeros(sum(len(q) - f for q in p) + f); i = 0; r = np.sin(np.linspace(0, np.pi / 2, f)) ** 2
    for k in order: q = p[k].copy(); q[:f] *= r; q[-f:] *= r[::-1]; out[i:i + len(q)] += q; i += len(q) - f
    return out


def voices():
    out = {}
    for p in sorted((C.ROOT / "data" / "voices").glob("*.pcm")): x = np.frombuffer(p.read_bytes(), "<i2") / 32768; out.setdefault(re.sub(r"_\d+$", "", p.stem), []).append(x / rms(x))
    return list(out.values())


def people(g, n, count, talk, seconds, lo, hi, who, dry=0.):
    out = np.zeros(n)
    for k in range(count):
        lines = who[k % len(who)]; speed = 1 + (g.uniform(-.09, .09) if k >= len(who) else 0); y = np.zeros(n); t = g.uniform(-3, 4)
        while t < n / R:
            x = lines[g.integers(len(lines))]; a = int(g.uniform(0, max(.01, len(x) / R - 2.5)) * R); x = x[a:a + int(g.uniform(1.4, 4.8) * R)]; x = murmur(g, x); x = np.interp(np.arange(0, len(x) - 1, speed), np.arange(len(x)), x); f = min(len(x) // 3, int(.12 * R)); x = x.copy(); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
            i = int(t * R); j = max(0, -i); m = min(len(x), n - i)
            if m > j: y[i + j:i + m] += x[j:m]
            t += len(x) / R; t += g.exponential(len(x) / R * (1 / talk - 1)) + .25
        out += (fftconvolve(y, hall(g, seconds, lo, hi))[:n] + dry * band(y, lo, hi)) * 10 ** (g.uniform(-7, 0) / 20)
    return out


def typing(g, n, bursts):
    out = np.zeros(n); desks = [(g.uniform(1500, 2600), g.uniform(.35, 1)) for _ in range(5)]
    for _ in range(bursts):
        t, (tone, loud) = g.uniform(0, n / R), desks[g.integers(5)]
        for _ in range(g.integers(5, 26)):
            t += g.uniform(.07, .19) if g.random() > .12 else g.uniform(.3, .7); m = int(.03 * R)
            for lag, amp in ((0, 1.), (g.uniform(.05, .09), .45)):       # down, then up
                i = int((t + lag) * R)
                if i + m < n: k = np.arange(m) / R; out[i:i + m] += (g.normal(size=m) * np.exp(-k / .004) + .8 * np.sin(2 * np.pi * tone * k) * np.exp(-k / .003) + .7 * np.sin(2 * np.pi * 240 * k) * np.exp(-k / .008)) * amp * loud * g.uniform(.5, 1)
    return fftconvolve(band(out, 180, 5000), hall(g, .22, 250, 4000))[:n] + .5 * band(out, 180, 4500)


def desk(g, n, count):
    """Paper, a chair, a cup put down"""
    out = np.zeros(n)
    for _ in range(count):
        i = g.integers(0, n - 2 * R); kind = g.integers(3)
        if kind == 0: m = int(g.uniform(.35, .9) * R); x = band(g.normal(size=m), 1200, 5200) * np.interp(np.arange(m), np.linspace(0, m, 14), np.r_[0, g.uniform(.15, 1, 12), 0]) * .5
        elif kind == 1: m = int(g.uniform(.25, .5) * R); x = band(g.normal(size=m), 220, 1100) * np.hanning(m) * .7
        else: m = int(.12 * R); k = np.arange(m) / R; x = (np.sin(2 * np.pi * 410 * k) + .6 * np.sin(2 * np.pi * 930 * k)) * np.exp(-k / .018) * .8
        out[i:i + m] += x * g.uniform(.4, 1)
    return fftconvolve(out, hall(g, .3, 200, 4000))[:n] + .4 * out


def ring(g, n, count):
    out = np.zeros(n)
    for c in range(count):
        s = g.uniform(6, n / R - 12)
        for q in range(2):
            m = int(1.1 * R); k = np.arange(m) / R; x = np.sin(2 * np.pi * np.where((k * 16).astype(int) % 2, 1080, 860) * k) * np.minimum(1, np.minimum(k / .03, (1.1 - k) / .08)); i = int((s + q * 3) * R); out[i:i + m] += x
    return fftconvolve(out, hall(g, .5, 400, 2200))[:n]


def hum(g, n): F = np.fft.rfft(g.normal(size=n)); f = np.fft.rfftfreq(n, 1 / R); F *= 1 / np.sqrt(1 + (170 / np.maximum(f, 1)) ** 6) / (1 + (f / 500)) ** 1.1; return np.fft.irfft(F, n)


def loudness(x) -> float:
    """As the ear judges it (LUFS)"""
    up = -20 - 20 * np.log10(rms(x)); r = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(R), "-ac", "1", "-i", "-", "-af", "ebur128", "-f", "null", "-"], input=(x * 10 ** (up / 20)).astype("<f4").tobytes(), capture_output=True).stderr.decode(); return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1]) - up


def even(x):
    """No sudden bumps: nothing in the room may jump out while she is talking"""
    n = R // 5; k = len(x) // n; e = np.sqrt((x[:k * n].reshape(k, n) ** 2).mean(1)); g = np.minimum(1, (np.percentile(e, 75) * 1.25 / (e + 1e-9))) * np.clip((np.median(e) / (e + 1e-9)) ** .25, .8, 1.5); return x * np.interp(np.arange(len(x)) / n - .5, np.arange(k), g)


def make(c, seed):
    g = np.random.default_rng(seed); n = (S + FADE) * R; who = voices(); g.shuffle(who); x = np.zeros(n)
    x += at(people(g, n, c["far"], c["talk"], .6, 230, 1900, who), c["far_db"])
    if c["near"]: x += at(people(g, n, c["near"], .3, .3, 180, 3000, who[::-1], .35), c["near_db"])
    x += at(typing(g, n, c["keys"]), c["keys_db"] - 3) + at(desk(g, n, c["desk"]), c["keys_db"] - 8) + at(hum(g, n), c["hum"])
    if c["ring"]: x += at(ring(g, n, c["ring"]), -14)
    x = even(x); f = FADE * R; r = np.linspace(0, np.pi / 2, f); x[:f] = x[:f] * np.sin(r) + x[S * R:] * np.cos(r); return x[:S * R]


def main():
    from scripts.sample_call import setting
    want = LUFS
    for k, (name, c) in SETS.items():
        x = make(c, 40 + int(k)); x *= 10 ** ((want - loudness(x)) / 20) / setting("ROOM"); p = WEB / f"bg{k}.wav"; peak = np.abs(x).max()
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(R), "-ac", "1", "-i", "-", "-map_metadata", "-1", "-fflags", "+bitexact", "-ar", "16000", str(p)], input=np.clip(x, -1, 1).astype("<f4").tobytes(), check=True)
        F = np.abs(np.fft.rfft(x)) ** 2; fr = np.fft.rfftfreq(len(x), 1 / R); e = np.sqrt((x[:len(x) // 12000 * 12000].reshape(-1, 12000) ** 2).mean(1))
        print(f"{k} {name:40s} {loudness(x * setting('ROOM')):.1f} LUFS, below 300 Hz {100 * F[fr < 300].sum() / F.sum():.0f}%, half-second swing {20 * np.log10(np.percentile(e, 95) / np.percentile(e, 5)):.1f} dB, peak {peak:.2f}")


if __name__ == "__main__": main()
