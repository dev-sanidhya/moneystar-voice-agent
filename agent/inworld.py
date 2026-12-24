"""A cloned voice from Inworld TTS-2, chosen by ear on 24 Dec 2026. It is played exactly as it is made: only the silence at the ends is cut and the volume is set.
Every call keeps one connection open from the start, so a reply never waits for one. All sentences of a reply share one context, so the tone carries on from one to the next."""
from __future__ import annotations
import asyncio, base64, json, uuid
from collections import deque
import aiohttp
from . import config as C
from .clone import Refused, louder
from .tidy import align

START_S = .25          # sound in hand before a line starts, so it cannot stutter
HOLD_S = .1            # always kept back, with any silence before it, until we know whether more is coming
CANNOT = {3: "Inworld did not accept the request", 7: "Inworld does not allow this key to do that", 16: "Inworld does not accept the key"}


def headers() -> dict: return {"Authorization": f"Basic {C.INWORLD_KEY}"}


class Inworld:
    def __init__(self, http: aiohttp.ClientSession):
        self.http, self.ws, self.reader, self.lock = http, None, None, asyncio.Lock()
        self.inbox: dict[str, asyncio.Queue] = {}               # what has arrived, for each context
        self.ctx, self.kind, self.past = None, None, deque(maxlen=5)

    async def open(self):
        async with self.lock:
            if self.ws is not None and not self.ws.closed: return
            self.ctx = None; self.ws = await self.http.ws_connect(C.INWORLD_WS + "/tts/v1/voice:streamBidirectional", headers=headers(), heartbeat=20, max_msg_size=0)
            if self.reader: self.reader.cancel()
            self.reader = asyncio.create_task(self._read(self.ws))

    async def _read(self, ws):
        try:
            async for m in ws:
                if m.type != aiohttp.WSMsgType.TEXT: continue
                d = json.loads(m.data); r = d.get("result") or {"status": d.get("error")}; q = self.inbox.get(r.get("contextId"))
                for x in [q] if q else list(self.inbox.values()) if d.get("error") else []: x.put_nowait(r)
        finally:
            for q in self.inbox.values(): q.put_nowait(None)

    async def _send(self, **m):
        if self.ws is None or self.ws.closed: raise ConnectionError("Inworld closed the line")
        await self.ws.send_json(m)

    async def reply(self):
        """The next sentence starts a new reply"""
        c, self.ctx = self.ctx, None
        if c:
            self.inbox.pop(c, None)
            try: await self._send(close_context={}, contextId=c)
            except (ConnectionError, aiohttp.ClientError): pass

    async def speak(self, text: str, voice_id: str, pace: float):
        """Yield raw sound as it is made. Tries again only while nothing has been heard."""
        kind, last = (voice_id, "hi-IN", pace), ""       # also for English words and lines, as in the approved clip: one accent from start to end
        for attempt in range(3):
            got = done = False; c = None
            try:
                await self.open()
                if self.ctx is None or self.kind != kind:
                    await self.reply(); self.ctx, self.kind = uuid.uuid4().hex, kind; self.inbox[self.ctx] = asyncio.Queue()
                    await self._send(create={"voiceId": voice_id, "modelId": C.INWORLD_MODEL, "language": kind[1], "audioConfig": {"audioEncoding": "PCM", "sampleRateHertz": C.OUT_RATE, "speakingRate": pace},
                                             **({"synthesisContext": {"previousRequests": [{"text": t[:390]} for t in self.past]}} if self.past else {})}, contextId=self.ctx)
                c = self.ctx; q = self.inbox[c]; await self._send(send_text={"text": text, "flush_context": {}}, contextId=c)
                while True:
                    r = await asyncio.wait_for(q.get(), 10)
                    if r is None: raise ConnectionError("Inworld closed the line")
                    s = r.get("status") or {}
                    if s.get("code"):
                        if s["code"] in CANNOT: raise Refused(f"{CANNOT[s['code']]}: {str(s.get('message'))[:160]}")
                        raise ConnectionError(("429 " if s["code"] == 8 else "503 ") + f"Inworld: {str(s.get('message'))[:160]}")
                    if a := (r.get("audioChunk") or {}).get("audioContent"): got = True; yield base64.b64decode(a)
                    if "flushCompleted" in r:
                        done = True
                        if not got: raise ConnectionError("503 Inworld sent no sound")
                        self.past.append(text); return
            except aiohttp.WSServerHandshakeError as e:
                if e.status in (401, 403): raise Refused(f"{e.status} Inworld does not accept the key") from None
                last = f"{e.status} Inworld refused the connection"
            except (aiohttp.ClientError, asyncio.TimeoutError, ConnectionError) as e:
                if got: raise
                last = str(e) or "503 Inworld did not answer"
            finally:
                if not done and c and c == self.ctx:            # stopped half way: she was interrupted, or it failed. The rest must never reach the next reply
                    self.ctx = None; self.inbox.pop(c, None)
                    if self.ws is not None and not self.ws.closed: asyncio.ensure_future(self._cancel(self.ws, c))
            await asyncio.sleep(.3 * attempt)
        raise RuntimeError(last)

    @staticmethod
    async def _cancel(ws, c):
        try: await ws.send_json({"cancel_context": {}, "contextId": c})
        except Exception: pass

    async def close(self):
        if self.reader: self.reader.cancel()
        if self.ws is not None: await self.ws.close()


async def ends(sound, gain: float, trim, tail):
    """Cut the silence before the first word and after the last one, and set the volume"""
    buf, started, begun, hold, enough = b"", False, False, int(C.OUT_RATE * HOLD_S) * 2, int(C.OUT_RATE * START_S) * 2
    async for b in sound:
        buf += louder(b, gain)
        if not started: buf = trim(buf) or buf[-480:]; started = len(buf) > 480
        if not started or not begun and len(buf) < enough: continue
        x = memoryview(buf).cast("h"); k = len(x)
        while k > 0 and -200 < x[k - 1] < 200: k -= 1              # silence waits here: it may be the end
        k = min(len(buf) - hold, k * 2)
        if k > 0: begun = True; yield bytes(buf[:k]); buf = buf[k:]
    if started and (buf := tail(buf)): yield buf


async def checked(make, hear, text: str, takes: int):
    """A line to be saved: made again until speech recognition finds every word once. hear: None if there is no key for it"""
    best = None
    for _ in range(takes):
        pcm = await make(); heard = await hear(pcm, 15) if hear else None
        if not heard: return pcm, ["(not checked)"]
        _, extra, wrong = align(text, heard); bad = [x[2] for x in extra] + wrong
        if best is None or len(bad) < len(best[1]): best = pcm, bad
        if not bad: break
    return best
