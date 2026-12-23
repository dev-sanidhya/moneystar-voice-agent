"""Build what the page needs to sound like a real call, from scratch and for free.   python -m scripts.make_phone_sound
web/handset.wav: a phone line and a small office around her voice: nothing below 130 Hz or above 3.6 kHz.
web/room1.wav, room2.wav, room3.wav: the room behind her, in three layers: rumble, far-off murmur, small clicks. They have different lengths and the page
starts each at a random point, so together they repeat only after about 58 hours."""
import array, cmath, math, random, subprocess
from agent import config as C

LINE = [(1, -60), (70, -30), (110, -9), (140, 0), (3400, 0), (3650, -12), (3900, -45)]     # Hz, dB: a plain phone line. Her tone itself is set in agent/shape.py
R, FADE, SIZE = 16000, 2, 1024
BED_S, MURMUR_S, CLICKS_S = 47, 61, 73                          # primes, so they never line up again


# how loud each part of the room is, dB per Hz
CURVE = [(20, -24), (60, -16), (100, -15.5), (150, -14.5), (200, -14), (300, -19), (400, -22), (600, -26), (800, -30), (1000, -32.5), (1300, -34.5), (1700, -35.5),
         (2200, -37.5), (2800, -38.5), (3300, -43), (4200, -45), (5000, -47), (6000, -51), (7000, -55.5), (8000, -62)]


def curve(f):
    for (a, x), (b, y) in zip(CURVE, CURVE[1:]):
        if f <= b: return x + (y - x) * max(0, math.log(max(f, a) / a) / math.log(b / a))
    return CURVE[-1][1]


def fft(x):
    n = len(x)
    if n == 1: return x
    e, o = fft(x[::2]), fft(x[1::2]); t = [cmath.exp(-2j * math.pi * k / n) * o[k] for k in range(n // 2)]
    return [e[k] + t[k] for k in range(n // 2)] + [e[k] - t[k] for k in range(n // 2)]


def save(name, x, rate, peak=1.0):
    out = array.array("h", (int(max(-1, min(1, v * peak)) * 32767) for v in x))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(rate), "-ac", "1", "-i", "-", "-map_metadata", "-1", "-fflags", "+bitexact", str(C.ROOT / "web" / name)], input=out.tobytes(), check=True)


def level(x, db):
    k = 10 ** (db / 20) / (sum(v * v for v in x) / len(x)) ** .5
    return [v * k for v in x]


def loop(x, seconds):
    """The end melts into the start, so there is no seam."""
    f, n = R * FADE, R * seconds
    for i in range(f): x[i] = x[i] * math.sin(math.pi / 2 * i / f) + x[n + i] * math.cos(math.pi / 2 * i / f)
    return x[:n]


def handset():
    rate, taps, rnd = C.OUT_RATE, 961, random.Random(3)
    pts = LINE + [(rate / 2, -75)]
    def gain(f):
        for (a, x), (b, y) in zip(pts, pts[1:]):
            if f <= b: return 10 ** ((x + (y - x) * max(0, f - a) / (b - a)) / 20)
        return 0.0
    n, mid = 2048, taps // 2
    spec = [gain(max(1, k * rate / n)) * cmath.exp(-2j * math.pi * k * mid / n) for k in range(n // 2)]
    ir = [v.real / n for v in fft([z.conjugate() for z in spec + [0j] + [spec[n // 2 - k].conjugate() for k in range(1, n // 2)]])][:taps]
    ir = [v * (.54 - .46 * math.cos(2 * math.pi * i / (taps - 1))) for i, v in enumerate(ir)]
    # the room around her: a short, quiet echo and a softer edge, so she sits in the background instead of on top of it. Same recipe as the client's sample call
    import numpy as np
    from scipy.signal import butter, fftconvolve, sosfiltfilt
    g, m = np.random.default_rng(5), int(.16 * rate); echo = g.normal(size=m) * np.exp(-np.arange(m) / (.035 * rate)); echo[:int(.006 * rate)] = 0
    echo = sosfiltfilt(butter(2, [250, 2600], "band", fs=rate, output="sos"), echo); echo *= .2 / np.linalg.norm(echo); echo[0] += 1
    x = fftconvolve(np.array(ir), echo); x = .65 * x + .35 * sosfiltfilt(butter(1, 2600, "low", fs=rate, output="sos"), x)
    save("handset.wav", x, rate, .5)                            # the page doubles it again


def bed():
    """Rumble and hiss. The level flickers quickly and unevenly in every pitch region, the way a room does; no slow waves."""
    rnd, n = random.Random(11), R * (BED_S + FADE)
    frames, knots = n // (SIZE // 2) + 2, [0, 90, 200, 450, 900, 1700, 3000, 5000, 8000]
    fast, mid, slow = ([0.0] * len(knots) for _ in range(3))
    mix, window = [0.0] * (n + 2 * SIZE), [math.sin(math.pi * i / SIZE) for i in range(SIZE)]
    size = [10 ** (curve(k * R / SIZE) / 20) for k in range(SIZE // 2)]
    pos = []
    for k in range(SIZE // 2):
        f = k * R / SIZE; j = next(i for i in range(len(knots) - 1) if f <= knots[i + 1]); pos.append((j, (f - knots[j]) / (knots[j + 1] - knots[j])))
    for fr in range(frames):
        shared = [rnd.gauss(0, 1) for _ in range(3)]
        for i in range(len(knots)):
            mid[i] = .84 * mid[i] + .54 * (.7 * shared[2] + .7 * rnd.gauss(0, 1))
            fast[i] = .45 * fast[i] + .89 * (.6 * shared[0] + .8 * rnd.gauss(0, 1)); slow[i] = .95 * slow[i] + .31 * (.7 * shared[1] + .7 * rnd.gauss(0, 1))
        lift = [1.2 * a + 3.4 * b + 3.0 * c for a, b, c in zip(fast, mid, slow)]
        half = [complex(rnd.gauss(0, 1), rnd.gauss(0, 1)) * size[k] * 10 ** ((lift[j] * (1 - t) + lift[j + 1] * t) / 20) for k, (j, t) in enumerate(pos)]; half[0] = 0j
        x = fft(half + [0j] + [half[SIZE // 2 - k].conjugate() for k in range(1, SIZE // 2)])
        for i in range(SIZE): mix[fr * SIZE // 2 + i] += x[i].real * window[i]
    save("room1.wav", level(loop(mix, BED_S), -42.5), R)


def murmur():
    """People talking at the far end of the room: our own old sample calls, dull and blurred so no word can be made out."""
    rnd, n = random.Random(5), R * (MURMUR_S + FADE)
    files, mix = sorted((C.ROOT / "recordings").glob("[1-6]_*.mp3")), [0.0] * n
    assert files, "no sample calls in recordings/"
    for i in range(7):
        af = f"highpass=250,lowpass={rnd.randint(1100, 1700)},lowpass=1900,atempo={rnd.uniform(.88, 1.1):.2f},aecho=0.8:0.8:43|77|131|190:0.6|0.5|0.4|0.3"
        raw = array.array("h", subprocess.run(["ffmpeg", "-loglevel", "error", "-stream_loop", "3", "-ss", str(3 + 7 * i), "-i", str(files[i % len(files)]), "-t", str(MURMUR_S + FADE), "-af", af, "-ac", "1", "-ar", str(R), "-f", "s16le", "-"], capture_output=True, check=True).stdout)
        k, at = rnd.uniform(.4, 1), 0.0
        for j in range(min(n, len(raw))):
            if j % 1600 == 0: goal = rnd.choice((.15, .5, 1)) if rnd.random() < .04 else at if j else k     # now nearer, now further
            at += (goal - at) * .0002; mix[j] += raw[j] * at * k
    save("room2.wav", level(loop(mix, MURMUR_S), -51), R)


def clicks():
    """Keys, a pen, a chair: small sounds at uneven moments, no two alike."""
    rnd, n = random.Random(17), R * (CLICKS_S + FADE)
    mix, t = [0.0] * n, .3
    while t < CLICKS_S + FADE - .5:
        for _ in range(rnd.choice((1, 1, 2, 3, 5, 8))):
            at, ms, loud, dull = int(t * R), rnd.uniform(10, 60), 10 ** (min(4, rnd.gauss(-3, 5)) / 20), rnd.uniform(.08, .5); lo = 0.0
            for j in range(min(int(ms * 4 * R / 1000), n - at)):
                lo += (rnd.gauss(0, 1) - lo) * dull; mix[at + j] += lo * loud * min(1, j / 90) * math.exp(-j / (ms * R / 1000)) * (1.6 - dull)
            t += rnd.uniform(.06, .3)
        t += rnd.expovariate(1 / .8)
    save("room3.wav", level(loop(mix, CLICKS_S), -57), R)


if __name__ == "__main__":
    handset(); bed(); murmur(); clicks()
    print("web/handset.wav and three room layers")
