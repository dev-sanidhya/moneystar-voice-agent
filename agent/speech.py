"""Plivo Mayna (speech to text) and Koyal (text to speech) clients."""
from __future__ import annotations
import array, asyncio, base64, hashlib, json, tempfile, time, wave
from urllib.parse import urlencode
import aiohttp
from . import config as C
from .script import DIGITS, DIGITS_EN, STATIC, STATIC_EN, render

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


class PlivoSTT:
    """One Mayna stream per call. Reconnects if the line drops. Events go to `on(kind, data)`."""

    def __init__(self, http: aiohttp.ClientSession, on, log=lambda *_: None):
        self.http, self.on, self.log = http, on, log
        self.q: asyncio.Queue = asyncio.Queue(maxsize=250)  # about 5 s of audio while reconnecting
        self.closed = False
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
        ear = Pause()
        while True:
            pcm, w = await self._next()
            if pcm is None:
                await ws.send_str('{"type":"CloseStream"}'); return
            self._track(pcm, w)
            await ws.send_bytes(pcm)
            e = ear.hear(pcm, self.secs)
            if e == "start": await self.on("SpeechStarted", {})
            elif e == "stop":
                await ws.send_str('{"type":"Finalize"}')
                await self.on("SpeechStopped", {})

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


class Voice:
    """Koyal. Fixed script lines come from a disk cache (instant); live text streams over HTTP."""

    def __init__(self, http: aiohttp.ClientSession):
        self.http = http
        self.mem: dict[str, bytes] = {}
        self.chars = 0
        self.dir = C.ROOT / "cache"
        self.dir.mkdir(exist_ok=True)

    def _key(self, text: str) -> str:
        return hashlib.sha1((f"{C.VOICE}|{C.PACE}|koyal-v1|{text}" if C.SPEECH == "plivo" else f"mac|{text}").encode()).hexdigest()

    def cached(self, text: str) -> bytes | None:
        k = self._key(text)
        if k not in self.mem:
            p = self.dir / f"{k}.pcm"
            if p.exists(): self.mem[k] = tail(p.read_bytes())
        return self.mem.get(k)

    async def stream(self, text: str):
        """Yield PCM chunks as Koyal makes them. Retries only while nothing has been spoken yet."""
        if C.SPEECH != "plivo":
            yield trim(await mac_voice(text))
            return
        for attempt in range(3):
            got, head = False, b""
            try:
                async with self.http.post(f"{C.PLIVO_HTTP}/{C.PLIVO_ID}/TTS/", headers=auth(), json={
                    "voice_id": C.VOICES[C.VOICE], "text": text, "language": "hi", "pace": C.PACE,
                    "output_format": {"container": "raw", "encoding": "pcm_s16le", "sample_rate": C.OUT_RATE}}) as r:
                    if r.status != 200:
                        body = (await r.text())[:200]
                        if r.status in (429, 502, 503) and attempt < 2:
                            await asyncio.sleep(0.3 * (attempt + 1)); continue
                        raise RuntimeError(f"Koyal {r.status}: {body}")
                    self.chars += len(text)
                    odd = b""
                    async for c in r.content.iter_any():
                        c = odd + c
                        odd = c[len(c) // 2 * 2:]
                        c = c[: len(c) // 2 * 2]
                        if not got:
                            head += c
                            t = trim(head)
                            if not t: continue
                            got, c = True, t
                        if c: yield c
                    return
            except (aiohttp.ClientError, asyncio.TimeoutError):
                if got or attempt == 2: raise

    async def make(self, text: str) -> bytes:
        b = self.cached(text)
        if b is None:
            b = b"".join([c async for c in self.stream(text)])
            k = self._key(text)
            (self.dir / f"{k}.pcm").write_bytes(b)
            self.mem[k] = b = tail(b)
        return b

    async def prewarm(self, sirs=("sir", "ma'am"), progress=lambda d, n: None, en=False):
        texts = [render(i, s, en)[0] for s in sirs for i in (STATIC_EN if en else STATIC)] + (DIGITS_EN if en else DIGITS)
        texts = list(dict.fromkeys(texts))
        texts = [t for t in texts if self.cached(t) is None]
        sem, done = asyncio.Semaphore(4), 0

        async def one(t):
            nonlocal done
            async with sem:
                for n in range(5):
                    try: await self.make(t); break
                    except RuntimeError as e:
                        if n == 4 or not any(c in str(e) for c in ("429", "503", "500")): raise
                        await asyncio.sleep(4 * (n + 1))
            done += 1
            progress(done, len(texts))
        await asyncio.gather(*map(one, texts))
