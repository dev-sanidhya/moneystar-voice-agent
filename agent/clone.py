"""A cloned voice from Sarvam. Voices are made by scripts/clone.py and kept in voices/clones.json.
The clone copies the pace, energy and tone of its sample, so the voice is never reshaped: only its pauses and extra words are put right (agent/tidy.py), and it gets one fixed volume."""
from __future__ import annotations
import asyncio, io, json, re, wave
import aiohttp
import numpy as np
from . import config as C
from .tidy import tidy

LEVEL = 3500            # how loud Neha is in the original project; the page is set up for this
HEAR_LIVE_S = 1.2       # a live reply waits this long for its word check, then its pauses are set by estimate
FINAL = {400, 401, 402, 403, 404, 422}       # Sarvam says asking again will not help with these
WHY = {401: "Sarvam does not accept the API key", 402: "the Sarvam credit is used up", 403: "Sarvam does not allow this for the account", 404: "Sarvam no longer has this voice"}


def book() -> dict:
    p = C.ROOT / "voices" / "clones.json"
    return json.loads(p.read_text()) if p.exists() else {"active": "", "voices": {}}


def active() -> dict | None:
    """The voice in use: CLONE=<name> if set, otherwise the one chosen with `scripts.clone use`"""
    b = book(); name = C.CLONE or b["active"]; v = b["voices"].get(name)
    if not v: return None
    if C.TTS == "inworld": return {"name": name, "id": v["inworld"], "gain": v.get("inworld_gain", 1.0)} if v.get("inworld") else None
    return {"name": name, "gain": 1.0, **v, "id": v["voice_id"]} if v.get("voice_id") else None


def headers() -> dict: return {"api-subscription-key": C.SARVAM_KEY}


def language(text: str) -> str: return "hi-IN" if re.search(r"[\u0900-\u097F]", text) else "en-IN"


def level(pcm: bytes) -> float:
    """How loud the speech is, leaving out the pauses"""
    y = np.frombuffer(pcm[:len(pcm) // 2 * 2], "<i2").astype(float); n = C.OUT_RATE // 50
    if len(y) < n: return 0.0
    e = np.sqrt((y[:len(y) // n * n].reshape(-1, n) ** 2).mean(1)); return float(np.median(e[e >= np.percentile(e, 95) * .1]))


def louder(pcm: bytes, gain: float) -> bytes:
    return pcm if gain == 1 else np.clip(np.frombuffer(pcm, "<i2") * gain, -32000, 32000).astype("<i2").tobytes()


class Refused(RuntimeError): """Asking again will not help"""


class Sarvam:
    """The whole line is fetched in one go: a 10 second line takes about a second. (Sarvam's live connection only sends sound as fast as it is played, which leaves no time to check it.)"""
    def __init__(self, http: aiohttp.ClientSession): self.http = http

    async def _post(self, path: str, fields: dict, file: bytes | None = None, tries: int = 3, wait: float = 20):
        last = ""
        for attempt in range(tries):
            f = aiohttp.FormData(); [f.add_field(k, str(v)) for k, v in fields.items()]
            if file is not None: f.add_field("file", file, filename="line.wav", content_type="audio/wav")
            try:
                async with self.http.post(C.SARVAM_HTTP + path, headers=headers(), data=f, timeout=aiohttp.ClientTimeout(total=wait)) as r:
                    if r.status == 200: return await r.read()
                    t = await r.text(); e = (json.loads(t).get("error") or {}) if t[:1] == "{" else {}; last = f"{r.status} {WHY.get(r.status) or 'Sarvam: ' + str(e.get('message') or 'no reason given')[:200]}"
                    if r.status in FINAL: raise Refused(last)
            except (aiohttp.ClientError, asyncio.TimeoutError) as e: last = f"503 Sarvam did not answer ({type(e).__name__})"
            if attempt + 1 < tries: await asyncio.sleep(.3 * (attempt + 1))
        raise RuntimeError(last)

    async def speak(self, text: str, voice_id: str, pace: float) -> bytes:
        b = await self._post("/voices/clone/stream", dict(voice_id=voice_id, text=text, language_code=language(text), pace=pace, output_audio_codec="linear16", speech_sample_rate=C.OUT_RATE))
        if len(b) < 2000: raise RuntimeError("503 Sarvam sent no sound")
        return b[:len(b) // 2 * 2]

    async def hear(self, pcm: bytes, wait: float) -> list[dict] | None:
        """Every word that was said, with its time. None: no answer in time"""
        f = io.BytesIO()
        with wave.open(f, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(C.OUT_RATE); w.writeframes(pcm)
        try: return json.loads(await self._post("/speech-to-text", dict(model="saaras:v4", mode="transcribe", language_code="hi-IN", timestamp_granularity="word"), f.getvalue(), tries=1, wait=wait)).get("words") or None
        except (RuntimeError, ValueError): return None

    async def line(self, text: str, voice: dict, pace: float, takes: int = 1):
        """One finished line, and what is still wrong with it. Lines that are saved may take several tries; a live reply gets one."""
        best = None
        for _ in range(takes):
            raw = louder(await self.speak(text, voice["voice_id"], pace), voice["gain"]); heard = await self.hear(raw, HEAR_LIVE_S if takes == 1 else 15) if takes > 1 or C.CHECK_LIVE else None
            pcm, wrong = await asyncio.to_thread(tidy, raw, text, heard); wrong = wrong if heard else ["(not checked)"]
            if best is None or len(wrong) < len(best[1]): best = pcm, wrong
            if not wrong: break
        return best
