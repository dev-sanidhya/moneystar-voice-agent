"""One blind listening test: the same recording and the same six lines in every service, exactly as each one makes them. Only the volume is matched.
  python -m scripts.bakeoff keys        save the Inworld and Svara keys (typed hidden, kept in .env only). Enter alone skips one
  python -m scripts.bakeoff run NAME    clone NAME's sample (voices/NAME/sample.wav) in Inworld, use the Svara clone, and save clips A, B, C in recordings/bakeoff/
  python -m scripts.bakeoff key murf    save the Murf key
  python -m scripts.bakeoff murf NAME [CONSENT]   Murf Falcon 2.1 against Inworld TTS-2, clips A and B in recordings/murf test/. CONSENT: NAME reading Murf's sentence, needed the first time
The names behind the letters are in answers.txt, next to the clips: open it after choosing."""
import asyncio, base64, getpass, json, pathlib, random, sys, time, uuid
import aiohttp
from agent import clone as K, config as C
from agent.tidy import align
from scripts import clone as S
from scripts.setup_keys import load, save

INWORLD, SVARA = C.env("INWORLD_HTTP", "https://api.inworld.ai"), C.env("SVARA_HTTP", "https://api.kenpathlabs.com")
basic = lambda k: {"Authorization": f"Basic {k}"}
bearer = lambda k: {"Authorization": f"Bearer {k}"}
MURF, MURF_SPEAK = C.env("MURF_HTTP", "https://api.murf.ai"), C.env("MURF_SPEAK", "https://in.api.murf.ai")      # voices are made at the first, spoken at the second (India)
murf_key = lambda k: {"api-key": k}
CONSENT = "This is my own voice, and I consent to Murf using this recording to create an AI clone of my voice."
MURF_NO = {"CONSENT_PHRASE_MISMATCH": "the consent recording does not say Murf's sentence word for word", "CONSENT_VOICE_MISMATCH": "the consent recording does not sound like the same person as the sample", "CONSENT_NO_SPEECH": "no speech was heard in the consent recording", "CLONE_LIMIT_REACHED": "this Murf plan has no room for another voice (free: 1)"}


class No(Exception): """The service refused, with its reason"""


async def ask(http, method, url, head, body=None, form=None) -> bytes:
    """form: makes the form to send, fresh for every try"""
    for attempt in range(3):
        async with http.request(method, url, headers=head, json=body, data=form() if form else None) as r:
            b = await r.read()
            if r.status < 300: return b
            if r.status in (429, 500, 502, 503, 504) and attempt < 2: await asyncio.sleep(2 * (attempt + 1)); continue
            raise No({401: "the key is not accepted", 402: "no credit left", 403: "the key is not allowed to do this. Does it have write access? " + b.decode(errors="ignore")[:200]}.get(r.status, b.decode(errors="ignore")[:250]) + f" ({r.status})")


async def inworld_voice(http, v: dict, name: str) -> str:
    """Made once, then remembered"""
    book = K.book(); me = book["voices"][name]
    if not me.get("inworld"):
        d = json.loads(await ask(http, "POST", INWORLD + "/voices/v1/voices:clone", basic(v["INWORLD_API_KEY"]), {"displayName": name, "languageCode": "hi-IN", "voiceSamples": [{"audioData": base64.b64encode((S.DIR / name / "sample.wav").read_bytes()).decode()}], "audioProcessingConfig": {"removeBackgroundNoise": False}}))
        me["inworld"] = d["voice"]["voiceId"]; S.keep(book)
    return me["inworld"]


def inworld(http, v, voice, model):
    async def say(text):
        d = json.loads(await ask(http, "POST", INWORLD + "/tts/v1/voice", basic(v["INWORLD_API_KEY"]), {"text": text, "voiceId": voice, "modelId": model, "language": "hi-IN", "audioConfig": {"audioEncoding": "PCM", "sampleRateHertz": S.R}})); return base64.b64decode(d["audioContent"])
    return say


def svara(http, v):
    async def say(text): return await ask(http, "POST", SVARA + "/v1/audio/speech", bearer(v["SVARA_API_KEY"]), {"input": text, "voice": v["SVARA_VOICE_ID"], "lang": "hi", "response_format": "pcm", "sample_rate": S.R})
    return say


async def murf_voice(http, v: dict, name: str, consent=None) -> str:
    """Made once, then remembered. Murf also wants the speaker reading CONSENT, and compares the two voices"""
    book = K.book(); me = book["voices"][name]
    if not me.get("murf"):
        if not consent: sys.exit(f'Murf needs a second recording of the same person reading this sentence, word for word:\n\n  "{CONSENT}"\n\nThen run: python -m scripts.bakeoff murf {name} "/path/to/that recording"')
        said = S.DIR / name / "murf consent.wav"; S.wav(said, S.pcm(pathlib.Path(consent).expanduser())); tag = "test-" + uuid.uuid4().hex[:8]
        def form():
            f = aiohttp.FormData(); f.add_field("tag", tag)
            for k, p in (("audio", S.DIR / name / "sample.wav"), ("consentAudio", said)): f.add_field(k, p.read_bytes(), filename=k + ".wav", content_type="audio/wav")
            return f
        job = json.loads(await ask(http, "POST", MURF + "/v1/speech/voices/create", murf_key(v["MURF_API_KEY"]), form=form))["requestId"]; end = time.monotonic() + 330; print("Murf is making the voice (up to a few minutes)...")
        while (d := json.loads(await ask(http, "GET", f"{MURF}/v1/speech/voice-clone-creation-status/{job}", murf_key(v["MURF_API_KEY"]))))["status"] != "COMPLETED":
            if d["status"] == "FAILED": raise No(MURF_NO.get(d.get("errorCode"), d.get("errorMessage") or d.get("errorCode") or "no reason given"))
            if time.monotonic() > end: raise No("it is taking too long. Try again later")
            await asyncio.sleep(WAIT)
        me["murf"] = d["voiceId"]; S.keep(book)
    return me["murf"]


WAIT = 2            # seconds between looks at a voice being made


def murf(http, v, voice, firsts: list):
    """firsts: seconds until the first sound, for each line"""
    async def say(text):
        t0 = time.perf_counter()
        async with http.post(MURF_SPEAK + "/v1/speech/stream", headers=murf_key(v["MURF_API_KEY"]), json={"text": text, "voiceId": voice, "model": "falcon-2.1", "locale": "hi-IN", "format": "PCM", "sampleRate": S.R, "channelType": "MONO"}) as r:
            if r.status >= 300: raise No(f"{(await r.read()).decode(errors='ignore')[:250]} ({r.status})")
            b = b""
            async for c in r.content.iter_any():
                if not b: firsts.append(time.perf_counter() - t0)
                b += c
        if not b: raise No("it sent no sound")
        return b
    return say


async def against_murf(http, name, consent=None):
    v = load(); K.book()["voices"].get(name) or sys.exit(f"There is no voice called {name}.")
    if not v.get("MURF_API_KEY"): sys.exit("There is no Murf key yet. Run: python -m scripts.bakeoff key murf")
    firsts = []
    try: todo = {"Inworld TTS-2": inworld(http, v, await inworld_voice(http, v, name), "inworld-tts-2"), "Murf Falcon 2.1": murf(http, v, await murf_voice(http, v, name, consent), firsts)}
    except No as e: sys.exit(f"The voice could not be made: {e}")
    await clips(http, name, todo, S.OUT / "murf test")
    if firsts: print(f"Murf's first sound: {sorted(firsts)[len(firsts) // 2]:.2f} s in the middle, {max(firsts):.2f} s at most (from this computer, India servers)")


async def one(http, service: str, say) -> tuple:
    """All six lines from one service, untouched, and a note on each"""
    sem, ear = asyncio.Semaphore(2), K.Sarvam(http)
    async def line(t):
        async with sem: t0 = time.perf_counter(); b = await say(t); s = time.perf_counter() - t0
        b = b[:len(b) // 2 * 2]; heard = await ear.hear(b, 15) if C.SARVAM_KEY else None; _, extra, wrong = align(t, heard) if heard else (0, [], []); return b, s, [e[2] for e in extra], wrong, bool(heard)
    r = await asyncio.gather(*map(line, S.LINES)); note = f"{service}: a line made in {sorted(x[1] for x in r)[3]:.1f} s, extra words {[w for x in r for w in x[2]]}, wrong words {[w for x in r for w in x[3]]}" + ("" if all(x[4] for x in r) else " (not every line was checked)")
    return [x[0] for x in r], note


async def run(http, name):
    v = load(); me = K.book()["voices"].get(name) or sys.exit(f"There is no voice called {name}."); todo = {}
    try:
        if v.get("INWORLD_API_KEY"): i = await inworld_voice(http, v, name); todo |= {"Inworld TTS-2": inworld(http, v, i, "inworld-tts-2"), "Inworld TTS-2 Flash": inworld(http, v, i, "inworld-tts-2-flash")}
    except No as e: print("Inworld could not make the voice:", e)
    if v.get("SVARA_API_KEY") and v.get("SVARA_VOICE_ID"): todo["Svara Turbo"] = svara(http, v)
    if not todo: sys.exit("Nothing to compare yet. Run: python -m scripts.bakeoff keys")
    await clips(http, name, todo, S.OUT / "bakeoff")


async def clips(http, name, todo: dict, out):
    done = await asyncio.gather(*[one(http, n, f) for n, f in todo.items()], return_exceptions=True); good = []
    for n, d in zip(todo, done):
        if isinstance(d, (No, aiohttp.ClientError, asyncio.TimeoutError)): print(f"{n} failed: {d or type(d).__name__}")
        elif isinstance(d, BaseException): raise d
        else: good.append(d)
    random.shuffle(good); out.mkdir(parents=True, exist_ok=True); gap = bytes(int(S.R * .7) * 2); mine = S.pcm(S.DIR / name / "sample.wav"); mine = K.louder(mine, K.LEVEL / max(1, K.level(mine)))
    for old in out.glob("Voice ?.mp3"): old.unlink()
    for letter, (parts, _) in zip("ABC", good): g = K.LEVEL / max(1, K.level(b"".join(parts))); S.mp3(out / f"Voice {letter}.mp3", mine + bytes(int(S.R * 1.5) * 2) + gap.join(K.louder(p, g) for p in parts))
    (out / "answers.txt").write_text("\n".join(f"{x} = {n}" for x, (_, n) in zip("ABC", good)) + "\n"); print(f"{len(good)} voices ready. Which is which: {out / 'answers.txt'}")


async def keys(http):
    v = load(); print("Nothing shows while you paste a key. Enter alone skips.\n")
    for k, hint, url, head in (("INWORLD_API_KEY", "Inworld key (the Base64 one, with write access)", INWORLD + "/voices/v1/voices:customVoiceCapacity", basic), ("SVARA_API_KEY", "Svara key", SVARA + "/v2/voices?page_size=1", bearer)):
        x = getpass.getpass(f"{hint}{' [already set]' if v.get(k) else ''}: ").strip()
        if not x: print("  skipped"); continue
        try: await ask(http, "GET", url, head(x))
        except No as e:
            if "(401)" in str(e) or "(403)" in str(e): print("  not saved:", e); continue
            print("  saved, but the check answered:", e)
        else: print("  works, saved")
        v[k] = x; save(v)
    x = input("Voice ID of your Svara clone (from its website; Enter skips): ").strip()
    if x: v["SVARA_VOICE_ID"] = x; save(v); print("  saved")


async def key_murf(http):
    x = getpass.getpass("Murf API key (nothing shows while you paste): ").strip()
    if not x: sys.exit("Nothing saved.")
    try: await ask(http, "GET", MURF + "/v1/speech/voices?model=falcon-2.1", murf_key(x))
    except No as e: sys.exit(f"Not saved: {e}")
    v = load(); v["MURF_API_KEY"] = x; save(v); print("Works, saved.")


async def main(a):
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60, connect=10)) as http:
        if a == ["keys"]: await keys(http)
        elif a == ["key", "murf"]: await key_murf(http)
        elif len(a) == 2 and a[0] == "run": await run(http, a[1])
        elif len(a) in (2, 3) and a[0] == "murf": await against_murf(http, *a[1:])
        else: print(__doc__)


if __name__ == "__main__": asyncio.run(main(sys.argv[1:]))
