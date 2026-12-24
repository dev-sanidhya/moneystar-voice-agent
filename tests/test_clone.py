"""The cloned voice, against a stand-in for Sarvam. Nothing here uses the internet or any credit."""
import asyncio, io, json, wave
import numpy as np, pytest, pytest_asyncio
from aiohttp import ClientSession, web
from aiohttp.test_utils import TestServer
from agent import clone as K, config as C, tidy as T
from agent.speech import Voice
from scripts import clone as S
from tests.test_call import rig as koyal_rig     # noqa: F401  the whole pipeline, with a fake Plivo

R = C.OUT_RATE
def quiet(s): return bytes(int(R * s) * 2)


def said(*parts, room=40):
    """Speech and what recognition reports. parts: (word, seconds of pause after it). A word is a hum of 0.3 s; pauses hold faint room noise, as in a real clone"""
    out, heard, at = [np.zeros(int(.2 * R))], [], .2
    for w, p in parts:
        n = int(.3 * R); t = np.arange(n) / R; out += [5000 * np.sin(2 * np.pi * 170 * t) * np.minimum(1, np.minimum(t, t[::-1]) / .01), np.zeros(int(p * R))]; heard.append({"text": w, "start": at, "end": at + .3}); at += .3 + p
    y = np.concatenate(out + [np.zeros(int(.4 * R))]); return (y + np.random.default_rng(1).normal(0, room, len(y))).astype("<i2").tobytes(), heard
def pauses(b): y = np.frombuffer(b, "<i2").astype(float); return [round(z - a, 2) for a, z in T.quiet(y) if a > .05 and z < len(y) / R - .08]


class Sarvam:
    def __init__(self): self.asked = []; self.texts = []; self.created = []; self.deleted = []; self.fail = []; self.twice = 0; self.pause = .3; self.deaf = False; self.heard = {}
    async def speak(self, req):
        if req.headers.get("api-subscription-key") != "k": return web.Response(status=401)
        d = dict(await req.post()); self.asked.append(d); f = self.fail.pop(0) if self.fail else None
        if f: return web.json_response({"error": {"message": "no"}}, status=f)
        self.texts.append(d["text"]); w = d["text"].split(); w = w[:1] + w if self.twice else w; self.twice = max(0, self.twice - 1); b, h = said(*[(x, 0 if self.twice_flat else self.pause) for x in w]); self.heard[len(b)] = h; return web.Response(body=b)
    twice_flat = False
    async def stt(self, req):
        if self.deaf: await asyncio.sleep(1)
        d = await req.post(); b = wave.open(io.BytesIO(d["file"].file.read())); return web.json_response({"transcript": "", "words": self.heard.get(b.getnframes() * 2, [])})
    async def create(self, req):
        p = await req.post(); self.created.append({**{k: v for k, v in p.items() if k != "file"}, "type": p["file"].content_type}); return web.json_response({"status": "success", "data": {"voice_id": "svc-1", "reference_text": "जी"}}, status=201)
    async def delete(self, req): self.deleted.append(req.match_info["id"]); return web.json_response({"status": "success"})


@pytest_asyncio.fixture
async def sarvam(monkeypatch, tmp_path):
    f = Sarvam(); app = web.Application(); app.router.add_post("/voices/clone/stream", f.speak); app.router.add_post("/speech-to-text", f.stt); app.router.add_post("/voices/create", f.create); app.router.add_delete("/voices/delete/{id}", f.delete)
    srv = TestServer(app); await srv.start_server(); u = str(srv.make_url("")).rstrip("/")
    for k, v in dict(TTS="sarvam", CLONED=True, SHAPE=False, SARVAM_KEY="k", SARVAM_HTTP=u, CLONE="", CHECK_LIVE=True, ROOT=tmp_path, PACES={"": 1.0, "fast": 1.1, "slow": .9}).items(): monkeypatch.setattr(C, k, v)
    monkeypatch.setattr(S, "DIR", tmp_path / "voices"); monkeypatch.setattr(S, "OUT", tmp_path / "recordings")
    S.keep({"active": "me", "voices": {"me": {"voice_id": "svc-me", "gain": 1.0, "made": "x", "consent": "x"}}})
    async with ClientSession() as h: f.http = h; yield f
    await srv.close()


def test_pauses_follow_the_punctuation():
    b, h = said(("आपके", .5), ("चल", .4), ("रहे", 0), ("loans", .4), ("को,", .5), ("मिलाकर", .5), ("देखिए।", .8), ("ठीक", .3), ("है?", 0)); out, left = T.tidy(b, "आपके चल रहे loans को, मिलाकर देखिए। ठीक है?", h); p = pauses(out)
    assert left == [] and len(p) == 7 and sum(x <= .1 for x in p) == 5 and .24 <= p[3] <= .39 and .43 <= p[5] <= .63       # five in the middle of phrases closed, comma and full stop kept


def test_a_word_said_twice_is_cut():
    b, h = said(("Good", 0), ("evening,", .4), ("good", 0), ("evening,", .4), ("sir।", 0)); out, left = T.tidy(b, "Good evening, sir।", h)
    assert left == [] and 1.05 < len(out) / 2 / R < 1.45


def test_a_repeat_without_a_quiet_moment_is_reported_not_hacked():
    b, h = said(("आप", 0), ("आप", 0), ("कैसे", 0), ("हैं?", 0)); out, left = T.tidy(b, "आप कैसे हैं?", h); assert left or len(out) < len(b) - R * .5


def test_meant_repeats_and_joined_words_are_fine():
    for text, heard in (("जी, जी, बिल्कुल।", ("जी,", "जी,", "बिल्कुल।")), ("आप self-employed हैं?", ("आप", "सेल्फ", "एम्प्लॉयड", "हैं?")), ("MoneyStar से EMI", ("मनी", "स्टार", "से", "ईएमआई"))):
        _, extra, wrong = T.align(text, said(*[(w, .1) for w in heard])[1]); assert not extra and not wrong, text


def test_missing_word_is_noticed(): assert T.align("आप कैसे हैं?", said(("आप", .1), ("हैं?", 0))[1])[2] == ["कैसे"]


def test_breath_before_and_in_a_long_phrase():
    w = "आपके सारे चल रहे loans को मिलाकर और उनकी EMI".split(); b, h = said(*[(x, .5 if x == "मिलाकर" else 0) for x in w]); assert .15 < max(pauses(T.tidy(b, " ".join(w), h)[0])) < .25


def test_without_recognition_the_estimate_still_closes_most():
    b, _ = said(("आप", .4), ("चल", .4), ("कर", 0), ("घर", 0), ("पर,", .5), ("अब", 0), ("बस", .4), ("कल", 0), ("तक।", 0)); p = pauses(T.tidy(b, "आप चल कर घर पर, अब बस कल तक।", None)[0]); assert sum(x <= .1 for x in p) == 3 and max(p) > .2


async def test_what_is_sent(sarvam):
    v = Voice(sarvam.http); out = b"".join([c async for c in v.stream("नमस्ते sir, EMI की बात है।")]); [c async for c in v.stream("Good morning sir")]
    assert sarvam.asked[0] == dict(voice_id="svc-me", text="नमस्ते sir, EMI की बात है।", language_code="hi-IN", pace="1.0", output_audio_codec="linear16", speech_sample_rate="24000")
    assert sarvam.asked[1]["language_code"] == "en-IN" and len(out) % 2 == 0 and not v.unsure


async def test_saved_lines_are_made_again_until_the_words_are_right(sarvam):
    sarvam.twice_flat = True; sarvam.twice = 2; v = Voice(sarvam.http); await v.make("एक दो तीन"); assert 1 <= len(sarvam.texts) <= 3 and not v.unsure
    sarvam.texts.clear(); sarvam.twice = 1; [c async for c in v.stream("चार पाँच छह")]; assert len(sarvam.texts) == 1              # a live reply gets one try


async def test_live_reply_does_not_wait_for_slow_recognition(sarvam, monkeypatch):
    monkeypatch.setattr(K, "HEAR_LIVE_S", .1); sarvam.deaf = True; t = asyncio.get_running_loop().time(); assert b"".join([c async for c in Voice(sarvam.http).stream("एक दो।")]); assert asyncio.get_running_loop().time() - t < .8


async def test_tries_again_only_when_it_can_help(sarvam, monkeypatch):
    v = Voice(sarvam.http); sarvam.fail = [500]; assert b"".join([c async for c in v.stream("एक")]) and len(sarvam.asked) == 2
    sarvam.fail = [402]
    with pytest.raises(RuntimeError, match="credit is used up"): [c async for c in v.stream("दो")]
    assert len(sarvam.asked) == 3; monkeypatch.setattr(C, "SARVAM_KEY", "wrong")
    with pytest.raises(RuntimeError, match="API key"): [c async for c in v.stream("एक")]


async def test_each_voice_has_its_own_saved_lines_and_volume(sarvam):
    v = Voice(sarvam.http); await v.make("एक"); assert Voice(sarvam.http).cached("एक") and v.dir.name == "me"
    b = K.book(); b["voices"]["speaker"] = {"voice_id": "svc-d", "gain": 2.0, "made": "x", "consent": "x"}; b["active"] = "speaker"; S.keep(b)
    d = Voice(sarvam.http); assert d.cached("एक") is None; loud = await d.make("एक"); assert 1.9 < K.level(loud) / K.level(v.cached("एक")) < 2.1


async def test_no_voice_says_so(sarvam):
    S.keep({"active": "", "voices": {}})
    with pytest.raises(RuntimeError, match="No cloned voice"): [c async for c in Voice(sarvam.http).stream("एक")]


def talking(s, room=5):
    n = int(R * s); t = np.arange(n) / R; return ((3000 * np.sin(2 * np.pi * 180 * t) * (np.sin(2 * np.pi * 1.5 * t) > -.6)) + np.random.default_rng(1).normal(0, room, n)).astype("<i2").tobytes()


async def test_add_makes_tests_and_picks_the_voice(sarvam, tmp_path):
    S.wav(tmp_path / "a.wav", quiet(1) + talking(14) + quiet(1)); await S.add(sarvam.http, "speaker", tmp_path / "a.wav", "signed form")
    b = K.book(); v = b["voices"]["speaker"]; assert b["active"] == "speaker" and v["voice_id"] == "svc-1" and v["consent"] == "signed form" and v["gain"] != 1
    assert sarvam.created == [{"name": "speaker", "language": "hi-IN", "style": "conversational", "remove_background_noise": "false", "type": "audio/wav"}] and sorted(sarvam.texts) == sorted(S.LINES)
    assert (tmp_path / "recordings" / "speaker - recording, then clone.mp3").stat().st_size > 10000


async def test_nothing_is_sent_without_consent_or_with_a_bad_recording(sarvam, tmp_path):
    S.wav(tmp_path / "ok.wav", talking(14)); S.wav(tmp_path / "short.wav", talking(3)); S.wav(tmp_path / "long.wav", talking(40))
    for name, consent in (("ok", ""), ("short", "yes"), ("long", "yes")):
        with pytest.raises(SystemExit): await S.add(sarvam.http, "x1", tmp_path / f"{name}.wav", consent)
    assert not sarvam.created


def test_noisy_room_is_noticed(): assert S.look(talking(14, 900))[2] and not S.look(talking(14))[2]


async def test_delete_needs_the_name_typed(sarvam, monkeypatch):
    v = Voice(sarvam.http); await v.make("एक"); monkeypatch.setattr("builtins.input", lambda *_: "yes")
    with pytest.raises(SystemExit): await S.delete(sarvam.http, "me")
    assert not sarvam.deleted; monkeypatch.setattr("builtins.input", lambda *_: "me"); await S.delete(sarvam.http, "me")
    assert sarvam.deleted == ["svc-me"] and not v.dir.exists() and not K.book()["voices"]


@pytest.fixture
def quick(monkeypatch):
    """136 lines at once: the sound work itself is tested above"""
    async def hear(*_): return [{}]
    monkeypatch.setattr(K, "tidy", lambda pcm, *_: (pcm, [])); monkeypatch.setattr(K.Sarvam, "hear", hear)


@pytest_asyncio.fixture
async def both(quick, sarvam, koyal_rig): yield sarvam, *koyal_rig


async def test_whole_call_in_the_cloned_voice(both):
    s, f, c = both; assert (await (await c.http.get(c.srv.make_url("/health"))).json())["voice"] == "me"
    await c.finish_playing(); await f.said("हाँ जी बोलिए"); await c.agent("Overdraft Backup Plan"); assert c.bytes > R and len(s.texts) > 100     # every fixed line came from the clone
