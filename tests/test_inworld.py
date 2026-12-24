"""The chosen voice, against a stand-in for Inworld. No internet, no credit."""
import asyncio, base64, json
import numpy as np, pytest, pytest_asyncio
from aiohttp import ClientSession, WSMsgType, web
from aiohttp.test_utils import TestServer
from agent import clone as K, config as C, inworld as I
from agent.speech import Voice
from scripts import clone as S
from tests.test_call import rig as koyal_rig     # noqa: F401
from tests.test_clone import said, talking

R = C.OUT_RATE


class Fake:
    def __init__(self): self.conns = 0; self.open = 0; self.made = []; self.texts = []; self.cancelled = []; self.closed = []; self.fail = []; self.slow = 0; self.long = False; self.cloned = []
    async def ws(self, req):
        if req.headers.get("Authorization") != "Basic k": return web.Response(status=401)
        ws = web.WebSocketResponse(); await ws.prepare(req); self.conns += 1; self.open += 1; jobs = []
        async def play(c, text):
            b = said(*[(w, .05) for w in text.split()], room=0)[0] * (4 if self.long else 1)
            for i in range(0, len(b), 4800):
                if c in self.cancelled: return
                await ws.send_json({"result": {"contextId": c, "audioChunk": {"audioContent": base64.b64encode(b[i:i + 4800]).decode()}, "status": {"code": 0}}}); await asyncio.sleep(self.slow)
            await ws.send_json({"result": {"contextId": c, "flushCompleted": {}, "status": {"code": 0}}})
        async for m in ws:
            if m.type != WSMsgType.TEXT: break
            d = json.loads(m.data); c = d.get("contextId")
            if "create" in d: self.made.append(d["create"]); await ws.send_json({"result": {"contextId": c, "contextCreated": {}, "status": {"code": 0}}})
            elif "send_text" in d:
                f = self.fail.pop(0) if self.fail else None
                if f == "drop": await ws.close(); break
                if f: await ws.send_json({"result": {"contextId": c, "status": {"code": f, "message": "no"}}}); continue
                self.texts.append((c, d["send_text"]["text"])); jobs.append(asyncio.create_task(play(c, d["send_text"]["text"])))
            elif "cancel_context" in d: self.cancelled.append(c)
            elif "close_context" in d: self.closed.append(c)
        self.open -= 1; [j.cancel() for j in jobs]; return ws
    async def clone(self, req): self.cloned.append(await req.json()); return web.json_response({"voice": {"voiceId": "w__new"}})


@pytest_asyncio.fixture
async def iw(monkeypatch, tmp_path):
    f = Fake(); app = web.Application(); app.router.add_get("/tts/v1/voice:streamBidirectional", f.ws); app.router.add_post("/voices/v1/voices:clone", f.clone); srv = TestServer(app); await srv.start_server(); u = str(srv.make_url("")).rstrip("/")
    for k, v in dict(TTS="inworld", CLONED=True, SHAPE=False, INWORLD_KEY="k", INWORLD_HTTP=u, INWORLD_WS=u, SARVAM_KEY="", CLONE="", ROOT=tmp_path, PACES={"": 1.0, "fast": 1.05, "slow": .9}).items(): monkeypatch.setattr(C, k, v)
    monkeypatch.setattr(S, "DIR", tmp_path / "voices"); monkeypatch.setattr(S, "OUT", tmp_path / "recordings"); S.keep({"active": "me", "voices": {"me": {"inworld": "w__me", "inworld_gain": 1.0, "made": "x", "consent": "x"}}})
    async with ClientSession() as h: f.http = h; yield f
    await srv.close()


async def collect(v, t, pace=""): return b"".join([c async for c in v.stream(t, pace)])


async def test_one_reply_keeps_its_tone_and_the_next_starts_fresh(iw):
    v = Voice(iw.http).for_call(); await v.open(); out = await collect(v, "जी sir।"); await collect(v, "ठीक है।"); await v.new_reply(); await collect(v, "अच्छा sir।")
    a, b, c = [x[0] for x in iw.texts]; assert a == b != c and iw.closed == [a] and iw.conns == 1 and .6 < len(out) / 2 / R < .85       # silence at both ends is gone
    assert iw.made[0] == {"voiceId": "w__me", "modelId": "inworld-tts-2", "language": "hi-IN", "audioConfig": {"audioEncoding": "PCM", "sampleRateHertz": 24000, "speakingRate": 1.0}}
    assert [x["text"] for x in iw.made[1]["synthesisContext"]["previousRequests"]] == ["जी sir।", "ठीक है।"]; await v.close()


async def test_calls_never_share_a_conversation(iw):
    v = Voice(iw.http); a, b = v.for_call(), v.for_call(); await asyncio.gather(collect(a, "एक दो।"), collect(b, "तीन चार।")); await a.new_reply(); await collect(a, "पाँच।")
    assert iw.conns == 2 and [x["text"] for x in iw.made[2]["synthesisContext"]["previousRequests"]] == ["एक दो।"] and a.mem is b.mem; await a.close(); await b.close()


async def test_interruption_cancels_and_never_leaks(iw):
    iw.long, iw.slow = True, .005; v = Voice(iw.http).for_call(); it = v.stream("एक लंबी बात जो बीच में कट गई।"); await it.__anext__(); await it.aclose(); await asyncio.sleep(.05)
    assert iw.cancelled == [iw.texts[0][0]]; iw.long, iw.slow = False, 0; out = await collect(v, "दो।"); assert len(out) / 2 / R < .5 and iw.conns == 1; await v.close()


async def test_a_line_starts_with_a_little_in_hand(iw):
    v = Voice(iw.http).for_call(); it = v.stream("एक दो तीन चार पाँच।"); first = await it.__anext__(); assert len(first) >= int((I.START_S - I.HOLD_S - .02) * R) * 2; await it.aclose(); await v.close()


@pytest.mark.parametrize("bad", ["drop", 5, 8, 14])
async def test_tries_again_before_anything_is_heard(iw, bad):
    v = Voice(iw.http).for_call(); await collect(v, "एक।"); iw.fail = [bad]; assert await collect(v, "दो।") and iw.texts[-1][1] == "दो।"; await v.close()


async def test_a_wrong_key_says_so_at_once(iw, monkeypatch):
    monkeypatch.setattr(C, "INWORLD_KEY", "bad"); v = Voice(iw.http).for_call(); await v.open()
    with pytest.raises(RuntimeError, match="does not accept the key"): await collect(v, "एक।")


async def test_saved_lines_are_checked_and_made_again(iw):
    n = 0
    async def make(): nonlocal n; n += 1; return b"x" * n
    async def hear(p, _): return said(*[(w, 0) for w in (["एक", "एक", "दो"] if len(p) < 3 else ["एक", "दो"])])[1]
    assert await I.checked(make, hear, "एक दो", 4) == (b"xxx", []) and (await I.checked(make, None, "एक", 4))[1] == ["(not checked)"]


async def test_add_makes_the_voice_in_inworld(iw, tmp_path):
    S.wav(tmp_path / "a.wav", talking(14)); await S.add(iw.http, "speaker", tmp_path / "a.wav", "signed form"); v = K.book()["voices"]["speaker"]
    assert v["inworld"] == "w__new" and v["inworld_gain"] != 1 and "voice_id" not in v and iw.cloned[0]["displayName"] == "speaker" and K.active()["id"] == "w__new"


async def test_no_slot_is_held_while_the_customer_talks(iw):
    """25 calls must not need 25 slots: the conversation is given back as soon as she has finished"""
    from agent.call import Call
    from agent.nlu import Brain
    class Ws:
        async def send_str(self, *_): pass
        async def send_bytes(self, *_): pass
    c = Call(Ws(), iw.http, Voice(iw.http), Brain(iw.http), "sir", ""); await c.say(c.dlg.open())
    for _ in range(200):
        if len(iw.texts) == 2 and {x[0] for x in iw.texts} == set(iw.closed): break
        await asyncio.sleep(.01)
    assert {x[0] for x in iw.texts} == set(iw.closed) and len(iw.texts) == 2 and c.voice.inworld.ctx is None; c.speak_task.cancel(); await c.voice.close()


@pytest_asyncio.fixture
async def both(iw, koyal_rig): yield iw, *koyal_rig


async def test_whole_call(both):
    f, plivo, c = both; await c.finish_playing(); n = len(f.made); await plivo.said("हाँ जी बोलिए"); await c.agent("Overdraft Backup Plan"); assert c.bytes > R and f.open >= 1
    await c.ws.close(); await asyncio.sleep(.3); assert f.open == 0          # nothing stays open after the call
