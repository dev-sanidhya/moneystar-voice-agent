"""Build web/office.wav, the call centre behind her: far-off conversations, typing, a phone now and then, air conditioning.
Uses the sample calls in recordings/ for the voices, so it costs nothing.   python -m scripts.make_office"""
import array, math, random, subprocess
from pathlib import Path
from agent import config as C

R, N, FADE = 16000, 48, 2
LEVEL = 300                                                     # loudness of the finished file (her voice plays at about 1300)


def load(path, start, seconds):
    f = "highpass=180,lowpass=1500,lowpass=2100,aecho=0.8:0.7:60|95|140:0.45|0.35|0.25"      # across the room: dull, and it rings
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(start), "-t", str(seconds), "-i", str(path), "-af", f, "-ac", "1", "-ar", str(R), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return array.array("h", raw)


def main():
    rnd, n = random.Random(23), R * (N + FADE)
    mix = [0.0] * n
    files = sorted((C.ROOT / "recordings").glob("[1-6]_*.mp3"))
    assert files, "no sample calls in recordings/"
    for i in range(9):                                          # nine conversations, some nearer than others
        a, at, vol = load(files[i % len(files)], 3 + 5 * i % 23, N + FADE), 0, (.55, .42, .5, .3, .36, .28, .4, .25, .32)[i]
        off = rnd.randrange(R * 6)
        for j in range(min(len(a), n - off)): mix[off + j] += a[j] * vol * .30
    def key(at, loud):
        for j in range(int(.018 * R)):
            if at + j < n: mix[at + j] += rnd.gauss(0, loud) * (1 - j / (.018 * R)) ** 2.5
    for _ in range(15):                                         # typing, in bursts, at different desks
        t, loud = rnd.uniform(0, N), rnd.uniform(420, 1100)
        for _ in range(rnd.randint(4, 17)): t += rnd.uniform(.07, .24); key(int(t * R), loud * rnd.uniform(.6, 1.1))
    for start in (9.5, 34.0):                                   # a desk phone, far away, two rings
        for ring in range(2):
            for j in range(int(R * .9)):
                at = int((start + ring * 2.2) * R) + j
                if at < n: mix[at] += (math.sin(2 * math.pi * 440 * j / R) + math.sin(2 * math.pi * 480 * j / R)) * 95 * (math.sin(2 * math.pi * 20 * j / R) > -.2) * min(1, j / 400, (R * .9 - j) / 900)
    hum = 0.0
    for i in range(n): hum = hum * .985 + rnd.gauss(0, 17); mix[i] += hum * 1.15
    f = R * FADE                                                # the end melts into the start, so the loop has no seam
    for i in range(f): mix[i] = mix[i] * math.sin(math.pi / 2 * i / f) + mix[R * N + i] * math.cos(math.pi / 2 * i / f)
    mix = mix[:R * N]
    k = LEVEL / (sum(x * x for x in mix) / len(mix)) ** .5
    out = array.array("h", (int(max(-7000, min(7000, x * k))) for x in mix))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(R), "-ac", "1", "-i", "-", "-map_metadata", "-1", "-fflags", "+bitexact", str(C.ROOT / "web" / "office.wav")], input=out.tobytes(), check=True)
    print("web/office.wav", N, "s, seam step", abs(out[0] - out[-1]), "loudest", max(map(abs, out)))
if __name__ == "__main__": main()
