"""Plivo Mayna (speech to text) and Koyal (text to speech) clients."""
from __future__ import annotations
from collections import deque
import copy, random, array, asyncio, base64, hashlib, json, tempfile, time, uuid, wave
from urllib.parse import urlencode
import aiohttp
from . import config as C
from . import ear as E
from .accent import spoken
from .clone import Sarvam, active
from .inworld import Inworld, checked, ends
from .shape import STOP, gap, ready, shape
from .script import DIGITS, DIGITS_EN, STATIC, STATIC_EN, STATIC_HI, render

KEYTERMS = ["Bajaj Finserv", "Bajaj Finance", "MoneyStar", "CIBIL", "EMI", "OD", "overdraft", "balance transfer", "salaried", "self-employed",
            "business", "housewife", "HDFC", "ICICI", "Axis", "Kotak", "SBI", "IDFC", "Tata Capital", "personal loan", "salary slip", "WhatsApp", "PAN", "Aadhaar", "OTP", "robot", "recording", "loan advisor"]


def auth() -> dict:
    return {"Authorization": "Basic " + base64.b64encode(f"{C.PLIVO_ID}:{C.PLIVO_TOKEN}".encode()).decode()}


class Pause:
    """Hears the customer start and stop, on our side. Asking for the final text at 0.25 s of silence is much quicker than
    waiting for the recogniser to decide: Plivo's docs show about 0.2 s after `Finalize`, against about 0.75 s without it."""
    END_S = 0.25

    def __init__(self): self.noise, self.talking, self.loud, self.quiet, self.voiced = 200.0, False, 0.0, 0.0, 0.0

    def hear(self, pcm: bytes, at: float) -> str | None:
        n = len(pcm) / 2 / C.IN_RATE
        a = array.array("h", pcm)[::4]
        rms = (sum(x * x for x in a) / max(1, len(a))) ** 0.5
        if rms > max(350, self.noise * 3):
            self.loud, self.quiet, self.voiced = self.loud + n, 0.0, at
        else:
            self.noise, self.quiet = self.noise * 0.98 + min(rms, 600) * 0.02, self.quiet + n
            if not self.talking: self.loud = 0.0
        if not self.talking and self.loud >= 0.1:
            self.talking = True
            return "start"
        if self.talking and self.quiet >= self.END_S:
            self.talking, self.loud = False, 0.0
            return "stop"
        return None


class Gate:
    """The simpler filter, by loudness alone, for when onnxruntime is missing (agent/ear.py does this properly). Mayna turns even a faint murmur (our office sound, people across
    the room) into words, however quiet, so anything well below speaking level is sent as silence. Audio runs 0.1 s late, to keep the
    soft start of a word. That costs no reply time: we wait 0.25 s of silence before asking for the text anyway."""
    LATE_S, HANG_S, SETTLE_S = 0.1, 0.6, 4.0

    def __init__(self, playing=lambda: False):
        self.line, self.held, self.open_for, self.noise, self.loud = [], 0.0, 0.0, 120.0, 0.0
        self.playing, self.after = playing, 0.0                   # is she speaking? (and a moment after, while the room still rings)
        self.echo: deque = deque(maxlen=150)                      # how loud the mic is while only she speaks: her own voice coming back
        self.spoken = 0.0                                         # seconds she has spoken so far
        self.voice = 0.0                                          # how loud this customer usually is

    def bar(self) -> float:
        """How loud a sound must be to interrupt her: well above her own echo, and near this customer's normal voice."""
        e = sorted(self.echo)
        floor = min(1200.0, max(450.0, self.voice * 0.55)) if self.voice else 800.0
        if self.spoken < self.SETTLE_S: floor = max(floor, 2200.0)      # the browser's echo cancelling needs a few seconds to learn the room
        return max(floor, 2.5 * e[int(len(e) * 0.8)], 1.7 * e[int(len(e) * 0.97)]) if len(e) >= 8 else max(floor, 1000.0)

    def levels(self) -> dict:
        e = sorted(self.echo)
        return {"room": round(self.noise), "customer": round(self.voice), "her_echo": round(e[int(len(e) * 0.8)]) if e else None, "needed_to_interrupt": round(self.bar())}

    def __call__(self, pcm: bytes, w: float) -> list[tuple[bytes, float]]:
        n = len(pcm) / 2 / C.IN_RATE
        a = array.array("h", pcm)[::4]
        rms = (sum(x * x for x in a) / max(1, len(a))) ** 0.5
        self.after = 0.3 if self.playing() else max(0.0, self.after - n)
        if self.after > 0: self.spoken += n
        if self.after > 0 and self.open_for <= 0:                # she is speaking and nobody has cut in yet
            if rms > self.bar(): self.loud += n
            else:
                self.loud = max(0.0, self.loud - n / 2)
                self.echo.append(rms)
            if self.loud >= 0.12: self.open_for = self.HANG_S + self.LATE_S
        elif rms > max(300, self.noise * 2.2):
            self.loud += n
            self.voice = self.voice * 0.97 + rms * 0.03 if self.voice else rms
            if self.loud >= 0.035 or self.open_for > 0: self.open_for = self.HANG_S + self.LATE_S     # a single click is not speech
        else:
            self.loud, self.open_for = 0.0, self.open_for - n
            self.noise = self.noise * 0.98 + min(rms, 500) * 0.02
        # even with the gate open, a background-only frame goes as silence: murmur just before a word was heard as an extra "haan"
        self.line.append((pcm if rms > max(170, self.noise * 1.6) else bytes(len(pcm)), w)); self.held += n
        out = []
        while self.line and self.held - len(self.line[0][0]) / 2 / C.IN_RATE >= self.LATE_S - 1e-6:
            b, bw = self.line.pop(0)
            self.held -= len(b) / 2 / C.IN_RATE
            out.append((b if self.open_for > 0 else bytes(len(b)), bw))
        return out


class PlivoSTT:
    """One Mayna stream per call. Reconnects if the line drops. Events go to `on(kind, data)`."""

    def __init__(self, http: aiohttp.ClientSession, on, log=lambda *_: None):
        self.http, self.on, self.log = http, on, log
        self.q: asyncio.Queue = asyncio.Queue(maxsize=250)  # about 5 s of audio while reconnecting
        self.closed = False
        self.playing = lambda: False         # the call sets this: is she speaking right now?
        self.sound = None                    # and this: her voice at this moment, so its echo can be told apart
        self.gate: Gate | E.Ear | None = None
        self.ready = asyncio.Event()
        self.clock: list[tuple[float, float]] = []  # (audio seconds sent, wall time), for true latency
        self.secs = 0.0
        self.billed = 0.0
        self.fatal: str | None = None

    def url(self) -> str:
        return f"{C.PLIVO_WS}/{C.PLIVO_ID}/STT/Realtime/?" + urlencode({
            "model": "mayna-v1", "language": "multi", "mayna_languages": "hi,en", "encoding": "linear16", "sample_rate": C.IN_RATE,
            "interim_results": "true", "endpointing": 192, "vad_events": "true", "utterance_end_ms": 1000, "keyterm": ",".join(KEYTERMS)})

    odd = b""

    def feed(self, pcm: bytes):
        if self.closed: return
        pcm = self.odd + pcm                        # half a sample at the end waits for the next frame
        self.odd = pcm[len(pcm) // 2 * 2:]
        pcm = pcm[: len(pcm) // 2 * 2]
        if not pcm: return
        if self.q.full():
            self.q.get_nowait()
        self.q.put_nowait((pcm, time.perf_counter()))

    def wall(self, audio_s: float) -> float | None:
        """Wall time at which this second of audio reached us."""
        for s, w in reversed(self.clock):
            if s <= audio_s: return w + (audio_s - s)
        return None

    async def run(self):
        tries = 0
        while not self.closed and tries < 6:
            t0 = time.perf_counter()
            try:
                async with self.http.ws_connect(self.url(), headers=auth(), heartbeat=None, max_msg_size=0) as ws:
                    self.secs, self.clock = 0.0, []
                    self.ready.set()
                    snd = asyncio.create_task(self._send(ws))
                    try:
                        async for m in ws:
                            if m.type != aiohttp.WSMsgType.TEXT: continue
                            d = json.loads(m.data)
                            tries = 0
                            if d.get("type") == "error":
                                self.log("stt_error", {k: d.get(k) for k in ("code", "message")})
                                if d.get("code") == "insufficient_balance": self.fatal = d["code"]
                            if d.get("type") == "SpeechStopped": continue     # ours comes sooner
                            await self.on(d.get("type"), d)
                    finally:
                        snd.cancel()
                        self.billed += time.perf_counter() - t0
            except aiohttp.WSServerHandshakeError as e:
                self.log("stt_error", {"status": e.status})
                if e.status in (400, 401, 403):
                    self.fatal = f"Mayna refused the connection ({e.status})"
            except (aiohttp.ClientError, OSError, asyncio.TimeoutError) as e:
                self.log("stt_error", {"error": repr(e)[:200]})
            if self.fatal: break
            tries += 1
            if not self.closed: await asyncio.sleep(min(0.2 * 2 ** tries, 2))
        self.ready.set()
        if not self.closed:
            self.fatal = self.fatal or "speech recognition unavailable"
            await self.on("fatal", {})

    async def _next(self):
        """Next mic frame. If the line goes quiet (muted tab, phone that sends nothing in silence) we supply the silence,
        otherwise the recogniser never learns that the customer has finished."""
        try: return await asyncio.wait_for(self.q.get(), 0.2)
        except asyncio.TimeoutError: return bytes(C.IN_RATE * 2 // 5), time.perf_counter()

    def _track(self, pcm: bytes, w: float):
        n = len(pcm) / 2 / C.IN_RATE
        self.clock.append((self.secs, w - n))
        if len(self.clock) > 3000: del self.clock[:1000]
        self.secs += n

    async def _send(self, ws):
        if E.ready(): self.gate, ear = E.Ear(lambda: self.playing(), lambda n: self.sound(n) if self.sound else None), None
        else: self.gate, ear = Gate(lambda: self.playing()), Pause()
        while True:
            pcm, w = await self._next()
            if pcm is None:
                await ws.send_str('{"type":"CloseStream"}'); return
            if ear is None: frames, events = self.gate(pcm, w)
            else: frames = self.gate(pcm, w); events = []
            for b, bw in frames:
                self._track(b, bw)
                await ws.send_bytes(b)
            if ear and (e := ear.hear(pcm if self.gate.open_for > 0 else bytes(len(pcm)), self.secs)): events.append(e)      # what the gate rejects is not somebody talking
            for e in events:
                if e == "stop": await ws.send_str('{"type":"Finalize"}')
                await self.on("SpeechStarted" if e == "start" else "SpeechStopped", {})

    def close(self):
        """Close at once: Mayna bills every connected second, silence included."""
        if not self.closed:
            self.closed = True
            if self.q.full(): self.q.get_nowait()
            self.q.put_nowait((None, 0))


class GeminiSTT(PlivoSTT):
    """Testing only: same events as Mayna, from gemini-transcribe-live-1. We detect the pause ourselves and ask for the final."""
    URL = "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"

    async def run(self):
        tries = 0
        while not self.closed and tries < 6:
            t0 = time.perf_counter()
            try:
                async with self.http.ws_connect(self.URL, headers={"x-goog-api-key": C.GEMINI_KEY}, max_msg_size=0) as ws:
                    await ws.send_json({"setup": {"model": "models/gemini-transcribe-live-1", "generationConfig": {"responseModalities": ["TEXT"]},
                                                  "inputAudioTranscription": {"languageCodes": ["hi-IN", "en-IN"], "customVocabulary": KEYTERMS}}})
                    self.secs, self.voiced, self.clock = 0.0, 0.0, []
                    snd = None
                    try:
                        async for m in ws:
                            if m.type not in (aiohttp.WSMsgType.TEXT, aiohttp.WSMsgType.BINARY): continue
                            d = json.loads(m.data)
                            if "setupComplete" in d:
                                snd = asyncio.create_task(self._send(ws)); tries = 0; self.ready.set(); continue
                            c = d.get("serverContent") or {}
                            for key, final in (("interimInputTranscription", False), ("inputTranscription", True)):
                                text = (c.get(key) or {}).get("text", "").strip()
                                if text:
                                    await self.on("Results", {"type": "Results", "is_final": final, "speech_final": final, "start": 0, "duration": self.voiced,
                                                              "channel": {"alternatives": [{"transcript": text, "words": [{"end": self.voiced}]}]}})
                        self.log("stt_closed", {"code": ws.close_code})
                    finally:
                        if snd: snd.cancel()
                        self.billed += time.perf_counter() - t0
            except (aiohttp.ClientError, OSError, asyncio.TimeoutError) as e:
                self.log("stt_error", {"error": repr(e)[:200].replace(C.GEMINI_KEY or "~", "KEY")})
            tries += 1
            if not self.closed: await asyncio.sleep(min(0.2 * 2 ** tries, 2))
        self.ready.set()
        if not self.closed:
            self.fatal = "speech recognition unavailable"
            await self.on("fatal", {})

    async def _send(self, ws):
        ear, buf = Pause(), b""
        while True:
            pcm, w = await self._next()
            if pcm is None:
                await ws.close(); return
            self._track(pcm, w)
            e = ear.hear(pcm, self.secs)
            self.voiced = ear.voiced
            if e == "start": await self.on("SpeechStarted", {})
            buf += pcm
            if len(buf) >= 1920 or e == "stop":
                await ws.send_json({"realtimeInput": {"audio": {"data": base64.b64encode(buf).decode(), "mimeType": f"audio/pcm;rate={C.IN_RATE}"}}})
                buf = b""
            if e == "stop":
                await ws.send_json({"realtimeInput": {"audioStreamEnd": True}})
                await self.on("SpeechStopped", {})


def STT(http, on, log=lambda *_: None):
    return (PlivoSTT if C.SPEECH == "plivo" else GeminiSTT)(http, on, log)


async def mac_voice(text: str, rate: int = C.OUT_RATE) -> bytes:
    """The Mac's built-in Hindi voice. Testing only, for when there is no Plivo key."""
    with tempfile.TemporaryDirectory() as d:
        p = await asyncio.create_subprocess_exec("say", "-v", "Lekha", "-r", "200", "-o", f"{d}/a.wav", f"--data-format=LEI16@{rate}", text)
        await p.wait()
        with wave.open(f"{d}/a.wav") as w: return w.readframes(w.getnframes())


def trim(pcm: bytes, thresh: int = 260, keep_ms: int = 25) -> bytes:
    """Drop the silence before the first sound; every millisecond of it is latency."""
    a = array.array("h", pcm[: len(pcm) // 2 * 2])
    step = 120
    for i in range(0, len(a), step):
        if max(map(abs, a[i:i + step]), default=0) > thresh:
            return a[max(0, i - C.OUT_RATE * keep_ms // 1000):].tobytes()
    return b""


def tail(pcm: bytes, thresh: int = 200, keep_ms: int = 60) -> bytes:
    """Koyal leaves about 0.2 s of silence after a line. Without it we notice the customer's answer that much sooner."""
    a = array.array("h", pcm[: len(pcm) // 2 * 2])
    k = len(a)
    while k > 0 and max(map(abs, a[max(0, k - 120):k]), default=0) < thresh: k -= 120
    return a[: max(0, k) + C.OUT_RATE * keep_ms // 1000].tobytes()


class Line:
    """One line on its way from Koyal to the customer. Sound and word times go in as they arrive; finished stretches come out, each ending at a real pause.
    Saved lines and fresh replies both go through here, so they sound the same."""

    def __init__(self, text: str):
        self.text, self.buf, self.at, self.words, self.word, self.done, self.heard = text, b"", 0.0, [], None, 0, {}
        self.rnd, self.wait = random.Random(text), 0.0          # wait: the pause owed before the next stretch

    def feed(self, pcm: bytes = b"", chars=()) -> list[bytes]:
        self.buf += pcm
        for c, start, length in chars:
            if c == " ":
                if self.word: self.words.append(tuple(self.word)); self.word = None
            elif self.word: self.word[0] += c; self.word[2] = (start + length) / 1000
            else: self.word = [c, start / 1000, (start + length) / 1000]
        out, k = [], self.done
        starts = self.words + ([tuple(self.word)] if self.word else [])
        while k + 1 < len(starts) and starts[k + 1][1] + .2 < len(self.buf) / (2 * C.OUT_RATE):
            w = starts[k][0]
            if w[-1] in STOP or w[-1] == "," and starts[k + 1][1] - self.at >= C.FIRST_S:
                q = self._silence(starts[k][1], starts[k + 1][1] + .17)
                if q and (w[-1] in STOP or q[1] - q[0] >= .12):
                    out.append(self._cut(q[0] + .02, k + 1)); self.at = max(q[0] + .02, q[1] - .02)
                    self.wait = max(0.0, (gap(w, starts[k + 1][0], k == 0 or starts[k - 1][0][-1] in STOP, self.rnd) or 0) - .04)
            k += 1
        return out

    def _silence(self, a: float, b: float):
        """The longest quiet stretch between two moments"""
        n = C.OUT_RATE // 100; best, run = None, None
        for i in range(int(a * 100), int(b * 100) + 1):
            f = array.array("h", self.buf[i * n * 2:(i + 1) * n * 2])
            if len(f) == n and sum(x * x for x in f[::4]) < 160 * 160 * len(f[::4]):
                run = (run[0] if run else i / 100, (i + 1) / 100)
                if not best or run[1] - run[0] > best[1] - best[0]: best = run
            else: run = None
        return best if best and best[1] - best[0] >= .05 else None

    def _cut(self, end: float | None, k: int) -> bytes:
        i, j = int(self.at * C.OUT_RATE) * 2, len(self.buf) if end is None else int(end * C.OUT_RATE) * 2
        mine = [(w, max(0.0, a - self.at), b - self.at) for w, a, b in self.words[self.done:k]]; self.done = k
        pcm = shape(trim(self.buf[i:j]) if i == 0 and not mine else self.buf[i:j], mine, self.text, self.heard)
        return b"\0\0" * int(self.wait * C.OUT_RATE) + pcm

    def end(self) -> bytes:
        if self.word: self.words.append(tuple(self.word)); self.word = None
        return tail(self._cut(None, len(self.words)))


class Voice:
    """Koyal. Script lines come from a disk cache (instant); fresh text streams. Both are finished by Line."""

    def __init__(self, http: aiohttp.ClientSession):
        self.http = http
        self.mem: dict[str, bytes] = {}
        self.idle: list = []                                    # open sockets waiting for the next reply
        self.clone, self.sarvam = active() if C.CLONED else None, Sarvam(http)
        self.inworld = Inworld(http) if C.TTS == "inworld" else None
        self.unsure: dict[str, list] = {}                       # cloned lines whose words did not all check out
        self.dir = C.ROOT / "cache" / (self.clone["name"] if self.clone else "")      # each cloned voice has its own folder, so deleting a voice deletes its sound
        self.dir.mkdir(parents=True, exist_ok=True)

    def for_call(self) -> "Voice":
        """The same saved lines, with a connection of its own: calls never share a conversation"""
        v = copy.copy(self); v.inworld = Inworld(self.http) if self.inworld else None; return v

    async def open(self):
        """At the start of a call, so the first live reply does not wait for a connection"""
        if self.inworld:
            try: await self.inworld.open()
            except Exception: pass                              # the reply itself will try again, and say what is wrong

    async def new_reply(self):
        if self.inworld: await self.inworld.reply()

    async def close(self):
        if self.inworld: await self.inworld.close()

    def _key(self, text: str, pace: str = "") -> str:
        if C.CLONED:
            v = self.clone or {}; return hashlib.sha1(f"{C.TTS}2|{v.get('id')}|{v.get('gain')}|{C.PACES[pace]}|{spoken(text)}".encode()).hexdigest()
        return hashlib.sha1((f"{C.VOICE}|{C.PACES[pace]}|koyal-ws1|{C.SEED}|{spoken(text)}" if C.SPEECH == "plivo" else f"mac|{text}").encode()).hexdigest()

    def cached(self, text: str, pace: str = "") -> bytes | None:
        k = self._key(text, pace)
        if k not in self.mem:
            p = self.dir / f"{k}.neha.pcm"                      # finished. Koyal's own sound and word times are in {k}.raw.pcm and {k}.json (scripts/reshape.py)
            if p.exists(): self.mem[k] = p.read_bytes()
        return self.mem.get(k)

    async def stream(self, text: str, pace: str = "", keep: list | None = None, takes: int = 1):
        """Fresh speech, finished stretch by stretch as Koyal makes it."""
        if C.CLONED:
            if not self.clone: raise RuntimeError("No cloned voice yet. Make one with scripts/clone.py")
            if self.inworld:
                say = lambda talker: ends(talker.speak(spoken(text), self.clone["id"], C.PACES[pace]), self.clone["gain"], trim, tail)
                if takes == 1:
                    async for c in say(self.inworld): yield c
                    return
                own = Inworld(self.http)                        # a line to be saved stands on its own
                async def one(): own.past.clear(); await own.reply(); return b"".join([c async for c in say(own)])
                try: pcm, wrong = await checked(one, self.sarvam.hear if C.SARVAM_KEY else None, text, takes)
                finally: await own.close()
                if wrong: self.unsure[text] = wrong
                yield pcm; return
            pcm, wrong = await self.sarvam.line(spoken(text), self.clone, C.PACES[pace], takes)
            if wrong: self.unsure[text] = wrong
            yield pcm; return
        if C.SPEECH != "plivo":
            yield trim(await mac_voice(text)); return
        line, first = Line(spoken(text)), True
        async for pcm, chars in self._koyal(spoken(text), C.PACES[pace]):
            if keep is not None: keep.append((pcm, chars))
            for c in await asyncio.to_thread(line.feed, pcm, chars):
                yield trim(c) if first else c
                first = False
        if c := await asyncio.to_thread(line.end): yield trim(c) if first else c

    async def _socket(self):
        while self.idle:
            ws = self.idle.pop()
            if not ws.closed: return ws
        return await self.http.ws_connect(f"{C.PLIVO_WS}/{C.PLIVO_ID}/TTS/Realtime/", headers=auth(), heartbeat=30, max_msg_size=0)

    async def _koyal(self, text: str, pace: float):
        """Yield (sound, word times) as Koyal makes them. Retries only while nothing has been heard yet, then once over plain HTTP, without word times."""
        for attempt in range(3):
            got, ws = False, None
            try:
                ws = await self._socket(); ctx = uuid.uuid4().hex
                await ws.send_json({"type": "text", "context_id": ctx, "voice_id": C.VOICES[C.VOICE], "text": text, "finish": True, "language": "hi", "pace": pace, "seed": C.SEED,
                                    "continuation": False, "timestamps": True, "output_format": {"container": "raw", "encoding": "pcm_s16le", "sample_rate": C.OUT_RATE}})
                while True:
                    m = await ws.receive(timeout=10)
                    if m.type == aiohttp.WSMsgType.BINARY:
                        got = True; yield m.data[2 + int.from_bytes(m.data[:2], "little"):], []
                    elif m.type == aiohttp.WSMsgType.TEXT:
                        d = json.loads(m.data)
                        if d.get("context_id") not in (None, ctx): continue
                        if d["type"] == "timestamps": yield b"", list(zip(d["chars"], d["start_ms"], d["duration_ms"]))
                        elif d["type"] == "error": raise RuntimeError(f"Koyal {d.get('status_code')}: {d.get('code')} {d.get('message')}")
                        elif d["type"] == "done":
                            if len(self.idle) < 8: self.idle.append(ws); ws = None
                            return
                    else: raise ConnectionError("Koyal closed the line")
            except (aiohttp.ClientError, asyncio.TimeoutError, ConnectionError, RuntimeError):
                if got: raise
                if attempt == 2: break
                await asyncio.sleep(.3 * attempt)
            finally:
                if ws is not None: await ws.close()             # stopped half way: never reuse it, the rest of the old reply is still coming
        async with self.http.post(f"{C.PLIVO_HTTP}/{C.PLIVO_ID}/TTS/", headers=auth(), json={
                "voice_id": C.VOICES[C.VOICE], "text": text, "language": "hi", "pace": pace, "seed": C.SEED,
                "output_format": {"container": "raw", "encoding": "pcm_s16le", "sample_rate": C.OUT_RATE}}) as r:
            if r.status != 200: raise RuntimeError(f"Koyal {r.status}: {(await r.text())[:200]}")
            yield await r.read(), []

    async def make(self, text: str, pace: str = "") -> bytes:
        b = self.cached(text, pace)
        if b is None:
            keep: list = []; b = b"".join([c async for c in self.stream(text, pace, keep, C.TAKES)]); k = self._key(text, pace)
            if keep:
                (self.dir / f"{k}.raw.pcm").write_bytes(b"".join(p for p, _ in keep))
                (self.dir / f"{k}.json").write_text(json.dumps({"text": spoken(text), "chars": [c for _, cs in keep for c in cs]}, ensure_ascii=False))
            (self.dir / f"{k}.neha.pcm").write_bytes(b); self.mem[k] = b
        return b

    async def prewarm(self, sirs=("sir", "ma'am"), progress=lambda d, n: None, lang="", pace=""):
        """Record every fixed line once. lang: '' (the client's Hinglish), 'en' or 'hi' (plain Hindi)."""
        ids = {"": STATIC, "en": STATIC_EN, "hi": STATIC_HI}[lang]
        texts = [render(i, s, lang == "en", lang == "hi")[0] for s in sirs for i in ids] + (DIGITS_EN if lang == "en" else DIGITS)
        todo = [(t, pace or ("fast" if len(t.split()) > C.LONG_WORDS else "")) for t in dict.fromkeys(texts)]      # each line at the pace it is played
        texts = [x for x in todo if self.cached(*x) is None]
        sem, done = asyncio.Semaphore(2 if C.CLONED else 4), 0        # Inworld's free plan: 5 lines at once. Sarvam: 60 a minute

        async def one(t):
            nonlocal done
            async with sem:
                for n in range(5):
                    try: await self.make(*t); break
                    except RuntimeError as e:
                        if n == 4 or not any(c in str(e) for c in ("429", "503", "500")): raise
                        await asyncio.sleep(4 * (n + 1))
            done += 1
            progress(done, len(texts))
        await asyncio.gather(*map(one, texts))
