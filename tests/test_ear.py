"""The customer, the people around them, noise, and her own echo (agent/ear.py). Real voices are tested by python -m scripts.check_noise."""
import math
import pytest
from agent import ear as E
if not E.ready(): pytest.skip("onnxruntime is not installed", allow_module_level=True)
import numpy as np

SR = 16000


def voice(seconds, hz, level, seed=0):
    """Something like speech: a buzzing tone in uneven syllables"""
    r = np.random.default_rng(seed); t = np.arange(int(seconds * SR)) / SR; x = sum(np.sin(2 * math.pi * hz * k * t) / k for k in range(1, 20)); e = np.zeros(len(t)); i = 0
    while i < len(t): n = int(SR * r.uniform(.12, .25)); e[i:i + n] = np.hanning(n)[:len(t) - i] * r.uniform(.6, 1); i += n + int(SR * r.uniform(0, .05))
    x = x * e; return x * level / np.sqrt((x ** 2).mean())


@pytest.fixture
def heard(monkeypatch):
    """Runs a microphone recording through her ear. A stand-in says "that is a voice" for anything but silence, so these tests are about whose voice it is."""
    monkeypatch.setattr(E.Speech, "__call__", lambda self, a: 1.0 if np.sqrt((a ** 2).mean()) > 60 else 0.0)

    def run(mic, her=None):
        now = [None]; ear = E.Ear(lambda: now[0] is not None, lambda n: now[0]); sent, events = [], []
        for k in range(len(mic) // 320):
            x = None if her is None else her[k * 320:k * 320 + 320]; now[0] = x if x is not None and np.abs(her[max(0, k * 320 - 6400):k * 320 + 6400]).max() > 0 else None
            f, e = ear(np.clip(mic[k * 320:k * 320 + 320], -32000, 32000).astype("<i2").tobytes(), k * .02); sent += f; events += [(x, k * .02) for x in e]
        return ear, sent, events
    return run


def pad(x, before, total): y = np.zeros(int(total * SR)); i = int(before * SR); y[i:i + len(x)] += x[:len(y) - i]; return y


def test_the_customer_is_heard_from_the_first_syllable(heard):
    mic = pad(voice(1.5, 150, 2000), 3, 6); ear, sent, ev = heard(mic); assert [e for e, _ in ev] == ["start", "stop"] and 4.6 < ev[1][1] < 5
    got = np.frombuffer(b"".join(b for b, _ in sent), "<i2"); assert np.abs(got).max() > 1000 and (np.abs(got.astype(float)) ** 2).sum() > .97 * (mic ** 2).sum()


def test_her_own_voice_coming_back_is_never_the_customer(heard):
    her = pad(voice(12, 240, 3000, 1), .5, 15)
    for late, loud in ((.1, .1), (.25, .35), (.5, .6)): d = int(late * SR); ear, _, ev = heard(np.r_[np.zeros(d), her[:-d]] * loud, her); assert ev == [], (late, loud, ev)
    assert abs(ear.levels()["echo_delay_s"] - .5) < .08


def test_do_not_call_me_gets_through_over_her_opening_and_her_echo(heard):
    her = pad(voice(12, 240, 3000, 1), .2, 13); d = int(.25 * SR); mic = np.r_[np.zeros(d), her[:-d]] * .15 + pad(voice(2.5, 140, 2500, 3), 4, 13)
    _, _, ev = heard(mic, her); assert ev and ev[0][0] == "start" and 4 < ev[0][1] < 5.2


def test_people_across_the_room_are_not_the_customer(heard):
    """The customer speaks, then someone 14 dB quieter does"""
    mic = pad(voice(2, 150, 2500), 3, 16) + pad(voice(3, 190, 500, 4), 8, 16) + pad(voice(1, 150, 2300, 5), 13, 16)
    _, _, ev = heard(mic); assert [e for e, _ in ev] == ["start", "stop"] * 2 and ev[2][1] > 12.9


def test_she_notices_the_end_although_others_go_on_talking(heard):
    mic = pad(voice(13, 200, 350, 6), 0, 14) + pad(voice(2, 150, 2500), 5, 14); _, _, ev = heard(mic); stops = [t for e, t in ev if e == "stop"]; assert stops and any(7 < t < 7.8 for t in stops)


def test_noise_that_is_no_voice_never_gets_in():
    """The real detector: a fan, a horn and a beep"""
    r = np.random.default_rng(1); t = np.arange(SR * 6) / SR
    for x in (r.normal(size=SR * 6) * 2500, np.sign(np.sin(2 * math.pi * 440 * t)) * 4000 * (np.sin(t * 3) > 0), np.sin(2 * math.pi * 1000 * t) * 5000):
        ear = E.Ear(); assert not [e for k in range(300) for e in ear(x[k * 320:k * 320 + 320].astype("<i2").tobytes(), 0.)[1]]


def test_odd_sized_pieces_lose_nothing(heard):
    ear = E.Ear(); n = sum(len(b) for size in (100, 7000, 640, 2, 1278) for b, _ in ear(bytes(size), 0.)[0]); assert n + len(ear.rest) == 9020
