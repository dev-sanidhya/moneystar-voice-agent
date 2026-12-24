"""The listening test, against stand-ins for Inworld, Svara and Murf. No internet, no credit."""
import base64, json
import pytest, pytest_asyncio
from aiohttp import ClientSession, web
from aiohttp.test_utils import TestServer
from agent import clone as K, config as C
from scripts import bakeoff as B, clone as S
from tests.test_clone import said


@pytest_asyncio.fixture
async def world(monkeypatch, tmp_path):
    seen = {"clone": [], "inworld": [], "svara": [], "svara_status": 200}; sound = said(("जी", .1), ("sir", 0))[0]
    async def clone(r): seen["clone"].append(await r.json()); return web.json_response({"voice": {"voiceId": "w__me"}}) if r.headers["Authorization"] == "Basic i" else web.Response(status=401)
    async def speak(r): seen["inworld"].append(await r.json()); return web.json_response({"audioContent": base64.b64encode(sound).decode()})
    async def sv(r): assert r.headers["Authorization"] == "Bearer s"; seen["svara"].append(await r.json()); return web.Response(body=sound, status=seen["svara_status"])
    app = web.Application(); app.router.add_post("/voices/v1/voices:clone", clone); app.router.add_post("/tts/v1/voice", speak); app.router.add_post("/v1/audio/speech", sv); srv = TestServer(app); await srv.start_server(); u = str(srv.make_url("")).rstrip("/")
    for m, k, x in ((B, "INWORLD", u), (B, "SVARA", u), (C, "ROOT", tmp_path), (C, "SARVAM_KEY", ""), (S, "DIR", tmp_path / "voices"), (S, "OUT", tmp_path / "recordings")): monkeypatch.setattr(m, k, x)
    seen["keys"] = {"INWORLD_API_KEY": "i", "SVARA_API_KEY": "s", "SVARA_VOICE_ID": "sv_1"}; monkeypatch.setattr(B, "load", lambda: seen["keys"])
    S.keep({"active": "me", "voices": {"me": {"voice_id": "x", "gain": 1.0}}}); (tmp_path / "voices" / "me").mkdir(); S.wav(tmp_path / "voices" / "me" / "sample.wav", sound); seen["out"] = tmp_path / "recordings" / "bakeoff"
    async with ClientSession() as h: seen["http"] = h; yield seen
    await srv.close()


async def test_three_blind_clips_with_the_same_lines(world):
    await B.run(world["http"], "me"); assert sorted(p.name for p in world["out"].iterdir()) == ["Voice A.mp3", "Voice B.mp3", "Voice C.mp3", "answers.txt"]
    a = (world["out"] / "answers.txt").read_text(); assert all(x in a for x in ("Inworld TTS-2:", "Inworld TTS-2 Flash:", "Svara Turbo:"))
    assert sorted(d["text"] for d in world["inworld"]) == sorted(S.LINES * 2) and sorted(d["input"] for d in world["svara"]) == sorted(S.LINES) and {d["voiceId"] for d in world["inworld"]} == {"w__me"}
    await B.run(world["http"], "me"); assert len(world["clone"]) == 1 and K.book()["voices"]["me"]["inworld"] == "w__me"      # the voice is made once


async def test_one_service_failing_does_not_stop_the_others(world, capsys):
    world["svara_status"] = 402; await B.run(world["http"], "me"); assert len(list(world["out"].glob("*.mp3"))) == 2 and "Svara Turbo failed: no credit left" in capsys.readouterr().out
    world["svara_status"] = 200; world["keys"]["INWORLD_API_KEY"] = "bad"; b = K.book(); b["voices"]["me"].pop("inworld"); S.keep(b); await B.run(world["http"], "me")
    assert [p.name for p in world["out"].glob("*.mp3")] == ["Voice A.mp3"] and "key is not accepted" in capsys.readouterr().out                # and old clips are gone


async def test_nothing_set_up_says_so(world):
    world["keys"].clear()
    with pytest.raises(SystemExit, match="keys"): await B.run(world["http"], "me")


@pytest_asyncio.fixture
async def murf(world, monkeypatch, tmp_path):
    m = world | {"create": [], "speak": [], "gone": [], "status": [{"status": "PROCESSING"}, {"status": "COMPLETED", "voiceId": "cln_1"}]}; sound = said(("जी", .1), ("sir", 0))[0]; key = lambda r: r.headers.get("api-key") == "m"
    async def create(r): m["create"].append(dict(await r.post())); return web.json_response({"requestId": "q1"}) if key(r) else web.Response(status=403)
    async def look(r): return web.json_response(m["status"].pop(0) if len(m["status"]) > 1 else m["status"][0])
    async def speak(r): m["speak"].append(await r.json()); return web.Response(body=sound)
    async def gone(r): m["gone"].append(r.match_info["id"]); return web.json_response({})
    async def voices(r): return web.json_response([], status=200 if r.query.get("model") == "falcon-2.1" else 400) if key(r) else web.json_response({"error_message": "Invalid"}, status=403)
    app = web.Application(); app.router.add_post("/v1/speech/voices/create", create); app.router.add_get("/v1/speech/voice-clone-creation-status/q1", look); app.router.add_post("/v1/speech/stream", speak); app.router.add_get("/v1/speech/voices", voices); app.router.add_delete("/v1/speech/voices/cloned/{id}", gone)
    srv = TestServer(app); await srv.start_server(); u = str(srv.make_url("")).rstrip("/"); monkeypatch.setattr(B, "MURF", u); monkeypatch.setattr(B, "MURF_SPEAK", u); monkeypatch.setenv("MURF_HTTP", u); monkeypatch.setattr(B, "WAIT", 0)
    world["keys"]["MURF_API_KEY"] = "m"; S.wav(tmp_path / "yes.wav", sound); m["yes"] = str(tmp_path / "yes.wav"); m["clips"] = tmp_path / "recordings" / "murf test"; yield m
    await srv.close()


async def test_murf_against_inworld(murf, capsys):
    await B.against_murf(murf["http"], "me", murf["yes"]); assert sorted(p.name for p in murf["clips"].iterdir()) == ["Voice A.mp3", "Voice B.mp3", "answers.txt"]
    a = (murf["clips"] / "answers.txt").read_text(); assert "Inworld TTS-2:" in a and "Murf Falcon 2.1:" in a and "first sound" in capsys.readouterr().out
    c = murf["create"][0]; assert set(c) == {"tag", "audio", "consentAudio"} and c["tag"].startswith("test-") and "me" not in c["tag"].split("-")
    assert sorted(d["text"] for d in murf["speak"]) == sorted(S.LINES) and {(d["voiceId"], d["locale"], d["format"]) for d in murf["speak"]} == {("cln_1", "hi-IN", "PCM")}
    await B.against_murf(murf["http"], "me"); assert len(murf["create"]) == 1 and K.book()["voices"]["me"]["murf"] == "cln_1"          # made once, and no consent recording the second time


async def test_murf_needs_consent_and_says_why_it_refused(murf):
    with pytest.raises(SystemExit, match="word for word"): await B.against_murf(murf["http"], "me")
    assert not murf["create"]; murf["status"][:] = [{"status": "FAILED", "errorCode": "CONSENT_PHRASE_MISMATCH"}]
    with pytest.raises(SystemExit, match="does not say Murf's sentence"): await B.against_murf(murf["http"], "me", murf["yes"])
    assert "murf" not in K.book()["voices"]["me"] and not murf["speak"]


async def test_a_wrong_murf_key_is_not_saved(murf, monkeypatch):
    kept = []; monkeypatch.setattr(B, "save", kept.append); monkeypatch.setattr(B.getpass, "getpass", lambda *_: "bad")
    with pytest.raises(SystemExit, match="Not saved"): await B.key_murf(murf["http"])
    monkeypatch.setattr(B.getpass, "getpass", lambda *_: "m"); await B.key_murf(murf["http"]); assert [k["MURF_API_KEY"] for k in kept] == ["m"]


async def test_deleting_a_voice_deletes_murfs_copy(murf, monkeypatch):
    b = K.book(); b["voices"]["me"] = {"murf": "cln_1", "gain": 1.0}; S.keep(b); monkeypatch.setattr("builtins.input", lambda *_: "me"); monkeypatch.setattr(S, "load", lambda: murf["keys"])
    await S.delete(murf["http"], "me"); assert murf["gone"] == ["cln_1"] and not K.book()["voices"]
