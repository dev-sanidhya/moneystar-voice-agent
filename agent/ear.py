"""Who is speaking to her? Three questions about every moment of the microphone:
1. Is it a human voice? Silero, a small speech detector (agent/vad.onnx, MIT licence, runs on this machine). Fans, traffic, horns and clatter end here.
2. Is it only her own voice coming back through a loudspeaker? We know what is being played, so its delay and loudness are learned and taken into account.
3. Is it the person at the phone, or people around them? A mouth at the phone is much louder at its peaks than a voice across the room. Both levels are
   learned during the call, and corrected if someone clearly closer speaks.
Settings chosen on made-up calls with known answers: python -m scripts.check_noise. Without onnxruntime, speech.Gate does a simpler job by loudness alone."""
from __future__ import annotations
from collections import deque
from pathlib import Path
try:
    import numpy as np, onnxruntime as ort
except ImportError: ort = None

RATE, FRAME, NONE = 16000, 320, -99.0                       # 20 ms steps
NEAR, KEEP, OVER = -7.0, -11.0, 4.0                         # dB: how far under the customer's usual peaks a voice may start, or go on, and how far over the room it must be
START_S, CUT_S, FIRST_S, CROWD_S = .1, .24, .36, .8          # speech needed to be let in: normally, to cut her off, the same before we know the customer's voice, and with other voices around
STOP_S, HOLD_S, BACK_S, RING_S = .26, .9, .3, .6                        # silence that ends a turn (the second while she is still speaking); what is sent from before the start, so no first syllable is lost; how long the room rings after her
LEARN_S, LOUD, LEAD, SURE = 1.6, 78, 4.0, .6                                                  # seconds of her voice needed to learn the room; peak of an ordinary voice at the phone, in dB; dB above her expected echo, and how alike sound and echo must be before we believe there is one
_net = None


def ready() -> bool: return ort is not None


def _load():
    global _net
    if _net is None:
        o = ort.SessionOptions(); o.inter_op_num_threads = o.intra_op_num_threads = 1; o.log_severity_level = 4
        _net = ort.InferenceSession(str(Path(__file__).with_name("vad.onnx")), providers=["CPUExecutionProvider"], sess_options=o)
    return _net


class Speech:
    """The chance that this moment holds a human voice"""
    def __init__(self): self.h = np.zeros((1, 1, 128), "f4"); self.c = self.h.copy(); self.past, self.buf, self.p = np.zeros(64, "f4"), np.zeros(0, "f4"), 0.0

    def __call__(self, a) -> float:
        self.buf = np.concatenate([self.buf, a.astype("f4") / 32768])
        while len(self.buf) >= 512:
            w, self.buf = self.buf[:512], self.buf[512:]
            out, self.h, self.c = _load().run(None, {"input": np.concatenate([self.past, w])[None], "h": self.h, "c": self.c}); self.past, self.p = w[-64:], float(np.ravel(out)[0])
        return self.p


class Echo:
    """What her own voice should sound like when it comes back: how late, and how loud in each band"""
    LAGS = 45                                               # up to 0.9 s
    def __init__(self): self.played, self.mic, self.n, self.lag, self.gain, self.sure = deque(maxlen=300), deque(maxlen=300), 0, None, np.full(4, NONE), 0.0

    def __call__(self, mic, played):
        self.played.append(played); self.mic.append(mic); self.n += 1
        if self.n % 10 == 0 and len(self.played) > 60 and max(p[1] for p in list(self.played)[-60:]) > 20: self._learn()
        want = np.full(4, NONE)
        if self.lag is None: return want
        k = len(self.played) - 1 - self.lag
        for j in range(-2, 12):                             # the room rings on for a moment
            if 0 <= k - j < len(self.played): want = np.maximum(want, self.played[k - j] - 1.6 * max(0, j))
        return want + self.gain

    def _learn(self):
        R, M = np.array(self.played), np.array(self.mic); r, m = R.mean(1), M.mean(1); best, at = 0.0, None
        for lag in range(self.LAGS):
            a, b = r[:len(r) - lag], m[lag:]; w = a > a.max() - 45
            if w.sum() < 40: continue
            a, b = a[w] - a[w].mean(), b[w] - b[w].mean(); c = (a * b).sum() / np.sqrt((a ** 2).sum() * (b ** 2).sum() + 1e-9)
            if c > best: best, at = c, lag
        if at is None or best <= SURE or best < self.sure * .8: return
        A, B = R[:len(R) - at], M[at:]; w = A.mean(1) > A.mean(1).max() - 18; g = np.percentile((B - A)[w], 70, 0)
        self.sure, self.lag = best, at
        k = .3 if self.n > 400 else .7                   # quick at first, then steady, so that the customer talking over her is not learned as echo
        self.gain = g if self.gain[0] <= NONE else (1 - k) * self.gain + k * g


class Ear:
    EDGES = (300, 700, 1300, 2200, 3600)

    def __init__(self, playing=lambda: False, sound=None):
        """playing: is she speaking? sound(n): the n samples (16 kHz) of her voice being played at this moment"""
        f = np.fft.rfftfreq(512, 1 / RATE); self.mask = np.array([(f >= a) & (f < b) for a, b in zip(self.EDGES, self.EDGES[1:])]); self.win = np.hanning(512)
        self.playing, self.sound, self.speech, self.echo = playing, sound, Speech(), Echo()
        self.a, self.b, self.rest = np.zeros(512), np.zeros(512), b""
        self.floor, self.room, self.run = deque(maxlen=150), deque(maxlen=400), []      # the quietest moments; how loud people around are; a voice that is not let in, while it lasts
        self.peaks, self.hers = deque(maxlen=12), deque(maxlen=12)
        self.voice: float | None = None                     # the customer's usual peak level
        self.open, self.good, self.bad, self.since, self.t, self.levels_ = False, 0.0, 0.0, 9.0, 0.0, []
        self.past: deque = deque(maxlen=100)                # was there a voice, over the last 2 s
        self.limbo: list = []                               # the same, for the first moments, when it may still be her echo
        self.hers_s = 0.0                                   # how long she has been speaking in this call
        self.held: deque = deque(maxlen=int(BACK_S / .02))

    def _bands(self, x): return 10 * np.log10((self.mask @ (np.abs(np.fft.rfft(x * self.win)) ** 2)) / 512 + 1)

    def levels(self) -> dict:
        r = lambda v: None if v is None else round(float(v), 1)
        return {"room_db": r(np.percentile(self.floor, 12)) if self.floor else None, "people_around_db": r(self._around()), "customer_db": r(self.voice),
                "echo_delay_s": None if self.echo.lag is None else round(self.echo.lag * .02, 2), "echo_db": None if self.echo.lag is None else r(self.echo.gain.mean())}

    def _around(self): return float(np.percentile(self.room, 85)) if len(self.room) >= 20 else None

    def _alone(self) -> bool:
        """This voice came out of silence. In a crowd there are always voices."""
        before = list(self.past)[:-int(FIRST_S / .02) - 10]; echo = self.echo.lag is not None
        return self._around() is None and (echo or len(before) >= 25) and sum(before) <= (.6 if echo else .2) * len(before)

    def __call__(self, pcm: bytes, w: float) -> tuple[list[tuple[bytes, float]], list[str]]:
        """What to send to the recogniser (silence, unless the customer speaks), and "start" or "stop"."""
        out, events, self.rest = [], [], self.rest + pcm
        while len(self.rest) >= FRAME * 2:
            f, self.rest = self.rest[:FRAME * 2], self.rest[FRAME * 2:]; at = w - len(self.rest) / 2 / RATE; was, e = self.open, self._step(np.frombuffer(f, "<i2").astype(float))
            if e: events.append(e)
            if self.open and not was: out += self.held; self.held.clear()
            if self.open or was: out.append((f, at))
            else: out.append((bytes(len(f)), at)); self.held.append((f, at))
        return out, events

    def _step(self, x) -> str | None:
        played = self.sound(FRAME) if self.sound else None
        self.a = np.concatenate([self.a[FRAME:], x]); self.b = np.concatenate([self.b[FRAME:], np.zeros(FRAME) if played is None else played]); self.t += .02
        p, now = self.speech(x), self._bands(self.a); self.peaks.append(now); self.hers.append(self.echo(now, self._bands(self.b)))
        self.since = 0.0 if self.playing() else self.since + .02; she = self.since < RING_S; self.hers_s += .02 if self.since == 0 else 0
        self.floor.append(10 * np.log10((10 ** (now / 10)).mean())); quiet = np.percentile(self.floor, 12) if len(self.floor) > 25 else min(self.floor[-1], 30)
        top = np.max(self.peaks, 0); peak = float(10 * np.log10((10 ** (top / 10)).mean())); around, v = self._around(), self.voice
        own = she and self.echo.lag is not None and ((over := top - np.max(self.hers, 0)) > (LEAD - 2 if self.open else LEAD)).sum() < (2 if self.open else 3) and (over > 12).sum() < 2      # nothing here that her echo does not explain
        unsure = she and self.echo.lag is None and self.hers_s < LEARN_S                    # we don't know yet whether she echoes here
        if unsure: self.limbo.append(p > .5)
        else:
            if self.limbo and self.echo.lag is None: self.past.extend(self.limbo)         # no echo here after all: those were real voices, or real silence
            self.limbo.clear()
            if not own: self.past.append(p > .5)
        if self.open:
            if len(self.levels_) >= 10: v = max(v or 0, float(np.percentile(self.levels_[-100:], 90)) - 2)      # someone closer took over in the middle: judge by them
            ok = p > .35 and not own and peak > (0 if around is None else around + 1.5 if v is None else around + max(1.5, .5 * (v - around))) and (v is None or peak > v + KEEP)
        else:
            ok = p > .5 and not own and peak > max(quiet + 2, 40) and (around is None or peak > around + OVER) and (v is None or peak > v + NEAR)
            if unsure or she and (peak < LOUD and not self._alone() if v is None else peak < v - 4): ok = False
            # a voice that is not let in tells how loud the people around are. Never one as loud as the customer: that may be the customer
            if p > .5 and not own and not unsure and not ok and (v is None or peak < v - 4): self.run.append(peak)
            elif p < .3 or ok:
                if len(self.run) >= 8 and not ok: self.room.extend(self.run)
                self.run = []
            if len(self.run) > 75: self.room.extend(self.run[:25]); self.run = self.run[25:]
        self.good = min(.8, self.good + .02) if ok else max(0.0, self.good - .01); self.bad = 0.0 if ok else self.bad + .02
        if not self.open:
            if self.good + 1e-6 < ((CUT_S if v is not None else FIRST_S if self._alone() else CROWD_S) if she else START_S if self.t > 1.5 else BACK_S): return None
            self.open, self.levels_ = True, []; return "start"
        if ok: self.levels_.append(peak)
        if self.bad + 1e-6 < ((HOLD_S if self.voice is None else .5) if she else STOP_S): return None
        self.open, self.good, self.run = False, 0.0, []
        if len(self.levels_) >= 10:
            new = float(np.percentile(self.levels_, 75)); self.voice = new if v is None or new > v + 4 else .7 * v + .3 * new      # someone clearly closer to the phone: that is the customer
        return "stop"
