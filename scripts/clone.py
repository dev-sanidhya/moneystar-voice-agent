"""Clone a voice from one short recording and give it to the agent.
  python -m scripts.clone key                                     save the Sarvam key (typed hidden, kept in .env only)
  python -m scripts.clone check FILE                              free, nothing leaves this Mac: is the recording good enough?
  python -m scripts.clone add NAME FILE consent="who, when"       send it to Inworld, make the voice, then speak 6 test lines (about Rs 2)
  python -m scripts.clone test NAME                               speak the 6 test lines again
  python -m scripts.clone say "text"                              say anything in the voice in use
  python -m scripts.clone prepare                                 record every fixed line, so calls answer at once (about Rs 50)
  python -m scripts.clone list | use NAME | delete NAME"""
import asyncio, base64, datetime, getpass, json, re, shutil, subprocess, sys, wave
import aiohttp
import numpy as np
from agent import clone as K, config as C, inworld as I
from agent.speech import Voice
from scripts.setup_keys import load, save

R, DIR, OUT = C.OUT_RATE, C.ROOT / "voices", C.ROOT / "recordings"
# Nothing here gives away whether a man or a woman is speaking, so any voice can be judged. The last two are not in the script.
LINES = ["Hello sir, good evening! क्या आपके पास सिर्फ एक minute है इसके बारे में सुनने के लिए?",
         "Short में sir, आपके चल रहे loans को मिलाकर एक कर सकते हैं, जिससे monthly EMI कम हो सकती है।",
         "sir, आप salaried हैं या self-employed?",
         "Got it sir. और क्या आपका अभी Bajaj Finance या किसी और bank से कोई running loan चल रहा है? और उसकी कितनी EMI जा रही है?",
         "अरे कोई बात नहीं sir, आप आराम से घर पर पूछ लीजिए। कल शाम को call कर लें, ठीक रहेगा?",
         "जी, समझ सकते हैं sir। रोज़ इतने calls आते हैं, तो irritation होना normal है।"]


def pcm(path) -> bytes:
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(R), "-f", "s16le", "-"], capture_output=True)
    if r.returncode or not r.stdout: sys.exit(f"I could not open {path} as sound. {r.stderr.decode()[:200]}")
    return r.stdout


def look(raw: bytes):
    """The recording without the silence at its ends, what is wrong with it, and whether the room is noisy."""
    y = np.frombuffer(raw, "<i2").astype(float); n = R // 50
    if len(y) < n * 10: sys.exit("The recording is empty or far too short.")
    db = 20 * np.log10(np.sqrt((y[:len(y) // n * n].reshape(-1, n) ** 2).mean(1)) / 32768 + 1e-7); top = np.percentile(db, 95); on = np.where(db > top - 25)[0]
    a, b = max(0, on[0] - 10), min(len(db), on[-1] + 15); y, db = y[a * n:b * n], db[a:b]
    s, talk, room = len(y) / R, float(np.median(db[db > top - 20])), float(np.percentile(db, 4)); clip = float(np.mean(np.abs(y) > 32700)); stop, warn = [], []
    if s < 5: stop.append("shorter than 5 seconds")
    elif s < 10: warn.append("a little short: 12 to 18 seconds is best")
    if s > 30: stop.append("longer than 30 seconds: keep the best 12 to 18")
    elif s > 20: warn.append("a little long: Sarvam works best with 10 to 15 seconds")
    if clip > .01: stop.append("distorted: move back from the phone or speak softer")
    if talk < -50: stop.append("almost silent")
    if talk - room < 20: warn.append("the room is noisy, so Sarvam will clean it first. A quieter room gives a better voice")
    print(f"Recording: {s:.1f} s, voice {talk:.0f} dB, room {talk - room:.0f} dB below it."); [print("  Problem:", x) for x in stop]; [print("  Note:", x) for x in warn]
    if not stop + warn: print("  Good recording.")
    return y.astype("<i2").tobytes(), stop, talk - room < 20


def wav(path, b: bytes):
    with wave.open(str(path), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(R); w.writeframes(b)


def mp3(path, b: bytes):
    path.parent.mkdir(exist_ok=True); subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(R), "-ac", "1", "-i", "-", "-b:a", "192k", str(path)], input=b, check=True); print("Listen:", path)


def keep(b: dict): DIR.mkdir(exist_ok=True); p = DIR / "clones.json"; p.write_text(json.dumps(b, ensure_ascii=False, indent=1)); p.chmod(0o600)


async def ask(http, method, path, **kw):
    base, head, who = (C.INWORLD_HTTP, I.headers(), "Inworld") if path.startswith("/voices/v1") else (C.SARVAM_HTTP, K.headers(), "Sarvam")
    async with http.request(method, base + path, headers=head, **kw) as r:
        t = await r.text(); d = json.loads(t) if t[:1] == "{" else {}
        if r.status < 400: return d
        e = d.get("error") or d; sys.exit(f"{who} said no ({r.status}): " + (" ".join(e.get("failure_reasons") or []) or str(e.get("message") or "no reason given")[:250]))


async def add(http, name, path, consent):
    if not re.fullmatch(r"[a-z0-9_-]{2,30}", name): sys.exit("Use a short name in small letters, such as speaker.")
    if not consent: sys.exit('Add who agreed and when, for example consent="own voice, 24 Dec 2026". Sarvam allows only voices we have the right to clone.')
    b = K.book()
    if name in b["voices"]: sys.exit(f"There is a voice called {name} already. Pick another name, or delete that one first.")
    clean, stop, noisy = look(pcm(path))
    if stop: sys.exit("Nothing was sent. Please record it again.")
    home = DIR / name; home.mkdir(parents=True, exist_ok=True); wav(home / "sample.wav", clean)
    if C.TTS == "inworld":
        d = await ask(http, "POST", "/voices/v1/voices:clone", json={"displayName": name, "languageCode": "hi-IN", "voiceSamples": [{"audioData": base64.b64encode((home / "sample.wav").read_bytes()).decode()}], "audioProcessingConfig": {"removeBackgroundNoise": noisy}})
        b["voices"][name] = {"inworld": d["voice"]["voiceId"], "made": datetime.date.today().isoformat(), "consent": consent}; b["active"] = name; keep(b); print("Voice made."); return await test(http, name)
    form = aiohttp.FormData(); [form.add_field(k, v) for k, v in dict(name=name, language="hi-IN", style="conversational", remove_background_noise="true" if noisy else "false").items()]
    form.add_field("file", (home / "sample.wav").read_bytes(), filename="sample.wav", content_type="audio/wav")
    d = (await ask(http, "POST", "/voices/create", data=form))["data"]
    b["voices"][name] = {"voice_id": d["voice_id"], "gain": 1.0, "made": datetime.date.today().isoformat(), "consent": consent, "heard": d.get("reference_text")}; b["active"] = name; keep(b)
    print("Voice made. Sarvam heard:", d.get("reference_text")); await test(http, name)


async def make(http, v: dict, texts: list[str]) -> list[bytes]:
    """Each line as the agent would save it: words checked, pauses put right"""
    x, s, sem = Voice(http), K.Sarvam(http), asyncio.Semaphore(3); x.clone = v
    async def one(t):
        async with sem:
            if C.TTS == "inworld": b = b"".join([c async for c in x.stream(t, takes=C.TAKES)]); return b, x.unsure.pop(t, [])
            return await s.line(t, v, C.PACES[""], C.TAKES)
    done = await asyncio.gather(*map(one, texts)); [print("  Please listen to this one, a word may be wrong:", t, w) for t, (_, w) in zip(texts, done) if w]
    return [b for b, _ in done]


async def test(http, name):
    """The recording first, then the clone. Also sets the voice's one fixed volume."""
    b = K.book(); v = b["voices"][name]; new = C.TTS == "inworld"; parts = await make(http, {**v, "id": v["inworld" if new else "voice_id"], "gain": 1.0}, LINES)
    v[g := "inworld_gain" if new else "gain"] = round(float(np.clip(K.LEVEL / max(1, K.level(b"".join(parts))), .3, 4)), 2); keep(b); gap = bytes(int(R * .7) * 2)
    mine = pcm(DIR / name / "sample.wav"); mine = K.louder(mine, K.LEVEL / max(1, K.level(mine)))
    mp3(OUT / f"{name} - recording, then clone.mp3", mine + bytes(int(R * 1.5) * 2) + gap.join(K.louder(p, v[g]) for p in parts))


async def prepare(http):
    v = Voice(http)
    if not v.clone: sys.exit("There is no cloned voice yet.")
    await v.prewarm(("sir",), lambda d, n: print(f"\r{d} of {n} lines", end="", flush=True)); print(f"\nEvery fixed line is ready in {v.clone['name']}'s voice.")
    for t, w in v.unsure.items(): print("  Please listen to this one:", t, w)


async def delete(http, name):
    b = K.book(); v = b["voices"].get(name) or sys.exit(f"There is no voice called {name}.")
    if input(f"This deletes {name}'s voice at every service, the recording and every saved line. It cannot be undone. Type {name} to go on: ").strip() != name: sys.exit("Nothing was deleted.")
    if v.get("inworld"): await ask(http, "DELETE", f"/voices/v1/voices/{v['inworld']}")
    if v.get("voice_id"): await ask(http, "DELETE", f"/voices/delete/{v['voice_id']}")
    if v.get("murf"):
        async with http.delete(C.env("MURF_HTTP", "https://api.murf.ai") + f"/v1/speech/voices/cloned/{v['murf']}", headers={"api-key": load().get("MURF_API_KEY", "")}) as r:
            if r.status >= 300 and r.status != 404: sys.exit(f"Murf did not delete its copy ({r.status}). Nothing here was deleted. Try again.")
    b["voices"].pop(name); b["active"] = "" if b["active"] == name else b["active"]; keep(b)
    for p in (DIR / name, C.ROOT / "cache" / name): shutil.rmtree(p, ignore_errors=True)
    print(f"Deleted. Clips of {name} in recordings/ are still there.")


async def key(http):
    x = getpass.getpass("Sarvam API key (nothing shows while you paste): ").strip()
    if not x: sys.exit("Nothing saved.")
    async with http.get(C.SARVAM_HTTP + "/voices", headers={"api-subscription-key": x}) as r: ok = r.status
    if ok in (401, 403): sys.exit("Sarvam does not accept this key. Nothing saved.")
    v = load(); v["SARVAM_API_KEY"] = x; save(v); print("The key works. Saved in .env." if ok < 300 else f"Saved in .env, but Sarvam's check answered {ok}.")


async def main(a):
    if not a: return print(__doc__)
    consent = next((x[8:].strip() for x in a if x.startswith("consent=")), ""); a = [x for x in a if not x.startswith("consent=")]
    if a[0] == "check" and len(a) == 2: return look(pcm(a[1]))
    if a[0] == "list": b = K.book(); return [print("*" if n == b["active"] else " ", n, "|", v["made"], "| consent:", v["consent"]) for n, v in b["voices"].items()] or print("No voices yet.")
    if a[0] == "use" and len(a) == 2:
        b = K.book(); b["voices"].get(a[1]) or sys.exit(f"There is no voice called {a[1]}."); b["active"] = a[1]; keep(b); return print(f"The agent will use {a[1]} after a restart.")
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=120, connect=10)) as http:
        if a[0] == "key": return await key(http)
        if not (C.INWORLD_KEY if C.TTS == "inworld" else C.SARVAM_KEY): sys.exit("The key for the voice is missing. Run: python -m scripts.bakeoff keys")
        try:
            if a[0] == "add" and len(a) == 3: await add(http, a[1], a[2], consent)
            elif a[0] == "say" and len(a) == 2: v = K.active() or sys.exit("There is no cloned voice yet."); mp3(OUT / f"{v['name']} - say.mp3", (await make(http, v, [a[1]]))[0])
            elif a[0] == "test" and len(a) == 2 and a[1] in K.book()["voices"]: await test(http, a[1])
            elif a[0] == "prepare": await prepare(http)
            elif a[0] == "delete" and len(a) == 2: await delete(http, a[1])
            else: print(__doc__)
        except RuntimeError as e: sys.exit(f"Stopped: {e}")


if __name__ == "__main__": asyncio.run(main(sys.argv[1:]))
