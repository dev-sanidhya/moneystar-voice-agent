"""All tunables in one place. Secrets come from .env, everything else can be overridden by env vars."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
env = os.environ.get

PLIVO_ID = env("PLIVO_AUTH_ID", "")
PLIVO_TOKEN = env("PLIVO_AUTH_TOKEN", "")
PLIVO_WS = env("PLIVO_WS", "wss://api.plivo.com/v1/Account")
PLIVO_HTTP = env("PLIVO_HTTP", "https://api.plivo.com/v1/Account")

# Her voice. inworld: a voice cloned by Inworld TTS-2 (agent/inworld.py), the chosen one. sarvam: cloned by Sarvam, rejected by ear. plivo: Koyal, exactly as in the original project.
# Hearing is Plivo Mayna in every case.
TTS = env("TTS", "inworld")
CLONED = TTS in ("inworld", "sarvam")
INWORLD_KEY = env("INWORLD_API_KEY", "")
INWORLD_HTTP = env("INWORLD_HTTP", "https://api.inworld.ai")          # India servers, Enterprise plan only: https://api.in.inworld.ai (other key, and clone the voice again there)
INWORLD_WS = env("INWORLD_WS", INWORLD_HTTP.replace("http", "ws", 1))
INWORLD_MODEL = env("INWORLD_MODEL", "inworld-tts-2")
_by = lambda inworld, sarvam, plivo: {"inworld": inworld, "sarvam": sarvam}.get(TTS, plivo)
SARVAM_KEY = env("SARVAM_API_KEY", "")
SARVAM_HTTP = env("SARVAM_HTTP", "https://api.sarvam.ai")
CLONE = env("CLONE", "")               # name of the cloned voice. Empty: the one chosen with `python -m scripts.clone use <name>`
TAKES = 4                              # a saved line with a wrong or repeated word is made again, up to this many times
CHECK_LIVE = env("CHECK_LIVE", "1") == "1"   # check the words of live replies too: about 0.3 s and Rs 0.49 a minute of speech. 0: pauses are set by estimate, repeats stay
TTS_INR = _by(1.86, 2.0, 0.65)         # rupees per 1,000 characters, before GST. Inworld: $20 a million without a plan, at Rs 93 (inworld.ai/pricing, 24 Dec 2026)

VOICES = {"Ritika": "Hiqcy02wuf8a4sCMcdNO", "Meera": "6uWzc4xFj31t4jNJUaED"}  # Koyal female Hindi voices (the script is written for a woman)
VOICE = env("VOICE", "Ritika")
PACE = float(env("PACE", _by("0.92", "1.25", "1.2")))       # the most Koyal allows (0.7 to 1.2), and the nearest to the reference calls
SEED = int(env("SEED", "2"))           # Koyal gives a different reading for each seed. 2 is the approved one
RECORD_LINES = env("RECORD_LINES", "0") == "1"   # 1: record missing lines at start-up (uses Koyal credit). 0: only what is already saved
SCRIPT = env("SCRIPT", "client")       # client: the original, approved script. relaxed: reworded test lines (agent/script_relaxed.py), not approved
LONG_WORDS = 25       # a line or live reply longer than this is always spoken at the fast pace (1.2). Sanidhya's standing rule: keep it
# her sound (agent/shape.py). Fixed numbers, so any sentence comes out the same way. Chosen by ear against two reference calls: Plan.md
SHAPE = env("SHAPE", "0" if CLONED else "1") == "1"       # 0: the voice as it was made. Must stay 0 for a clone: it moves every voice to Neha's pitch
MID_HZ = float(env("MID_HZ", "243"))   # where every line sits, as in the reference calls
BRIGHT_DB, LOUD_DB = -11.0, 32.3       # and how bright and how loud, so a fresh reply sounds like the line before it
PHRASE_LIFT = .35                      # how much higher or lower one phrase may sit than the rest of its line, as a share of what Koyal did
FALL_CUT = .6                          # how much of the tune Koyal repeats in every phrase is taken out
TUNE = float(env("TUNE", ".8"))        # how much of the rest is kept. Lower sounds flat and robotic
STRESS_CUT = .25                       # how far falsely stressed syllables come down. Higher sounds flat
PAUSE_COMMA_S = (.27, .36)
PAUSE_STOP_S = (.46, .60)
BREATH_WORDS = 12                      # a stretch longer than this without a stop gets one, at a natural place
FIRST_S = 1.2                          # a live reply may start at a comma once this much is ready
LINE_GAP_S = (.42, .56)                # between two lines of one turn: a full stop, however short the line
REPLY_GAP_S = tuple(float(x) for x in env("REPLY_GAP", "1.15,1.6").split(","))    # 0,0 answers as fast as possible
PACES = {"": PACE, "fast": float(env("PACE_FAST", _by("0.96", "1.3", "1.2"))), "slow": float(env("PACE_SLOW", _by("0.84", "1.05", "1.0")))}   # fast: long lines, or when the customer is in a hurry. slow: on request
GEMINI_KEY = env("GEMINI_API_KEY", "")
# Plivo (Mayna + Koyal) as soon as its token is set. Until then, for testing: Gemini transcription and the Mac's Hindi voice.
SPEECH = env("SPEECH", "plivo" if PLIVO_TOKEN else "test")
OUT_RATE = 24000
IN_RATE = 16000

# name, url, model, extra body. First one with a key is primary, the next is the hedge/backup.
LLMS = [
    dict(name="openai", key=env("OPENAI_API_KEY", ""), url="https://api.openai.com/v1/chat/completions",
         model=env("OPENAI_MODEL", "gpt-6-luna"),
         extra={"reasoning_effort": "none", "max_completion_tokens": 450, "response_format": {"type": "json_object"}}),
    # DeepSeek, run by Sarvam on the same key. Right far more often than Sarvam's own model on hard questions (scripts/check_answers.py), and as quick once its thinking is off
    dict(name="deepseek", key=SARVAM_KEY if env("SARVAM_LLM", "1") == "1" else "", url="https://api.sarvam.ai/v2/chat/completions", model=env("DEEPSEEK_MODEL", "deepseekv4.1-flash-1017"),
         extra={"reasoning_effort": "none", "max_tokens": 450, "temperature": 0, "response_format": {"type": "json_object"}}),
    dict(name="sarvam", key=SARVAM_KEY if env("SARVAM_LLM", "1") == "1" else "",      # the key is for the voice; SARVAM_LLM=0 keeps Sarvam's own model from writing replies
          url="https://api.sarvam.ai/v2/chat/completions",
         model=env("SARVAM_MODEL", "sarvam-105b"), extra={"reasoning_effort": None, "max_tokens": 450, "temperature": 0, "response_format": {"type": "json_object"}}),      # without the format it thinks aloud and never answers
    dict(name="groq", key=env("GROQ_API_KEY", ""), url="https://api.groq.com/openai/v1/chat/completions",
         model=env("GROQ_MODEL", "openai/gpt-oss-20b"),
         extra={"reasoning_effort": "low", "max_completion_tokens": 450, "temperature": 0,
                "response_format": {"type": "json_object"}}),
    dict(name="groq2", key=env("GROQ_API_KEY", ""), url="https://api.groq.com/openai/v1/chat/completions",
         model="openai/gpt-oss-120b",
         extra={"reasoning_effort": "low", "max_completion_tokens": 450, "temperature": 0,
                "response_format": {"type": "json_object"}}),
    dict(name="qwen", key=env("GROQ_API_KEY", ""), url="https://api.groq.com/openai/v1/chat/completions", model="qwen/qwen3.8-27b",
         extra={"max_completion_tokens": 700, "temperature": 0, "response_format": {"type": "json_object"}}),
    dict(name="gemini2", key=env("GEMINI_API_KEY", ""), url="https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", model="gemini-3.1-flash-lite",
         extra={"reasoning_effort": "minimal", "max_tokens": 700, "temperature": 0, "response_format": {"type": "json_object"}}),
    dict(name="gemini", key=env("GEMINI_API_KEY", ""), url="https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
         model=env("GEMINI_MODEL", "gemini-3.5-flash-lite"),
         extra={"reasoning_effort": env("GEMINI_EFFORT", "minimal"), "max_tokens": 400, "temperature": 0, "response_format": {"type": "json_object"}}),
]
# The quickest first. First sentence, measured 24 Dec 2026: deepseek and sarvam 0.5 s, qwen 0.5, groq2 0.75, groq 0.5 but it misreads people, gemini2 1.2, gemini 1.5 to 3.5. A model that is out of quota refuses at once, so asking it first costs almost nothing.
SPEAKERS = [m for n in ("openai", "deepseek", "sarvam", "qwen", "groq2", "groq", "gemini2", "gemini") for m in LLMS if m["name"] == n]
LLM_SPEAKS = env("LLM_SPEAKS", "1") == "1"        # 0: only approved, recorded lines
LLM_ALWAYS = env("LLM_ALWAYS", "0") == "1"        # 1: the model writes every reply. 0: script first, the model only when the script has no fresh answer
SPEAK_HEDGE_S = float(env("SPEAK_HEDGE_S", "0.7"))
SPEAK_TIMEOUT_S = float(env("SPEAK_TIMEOUT_S", "2.8"))   # nothing to say by now: use the approved line
LLM_HEDGE_S = float(env("LLM_HEDGE_S", "0.9"))    # no answer by now: also ask the backup
LLM_SURE_S = float(env("LLM_SURE_S", "1.6"))      # keyword rules already have a clear answer: wait only this long for the LLM
LLM_TIMEOUT_S = float(env("LLM_TIMEOUT_S", "3.0"))  # then fall back to keyword rules

# Start thinking on partial words, before the final transcript. Off on Groq's free tier, where extra calls hit the limit.
_primary = next((m["name"] for m in LLMS if m["key"]), "")
# Off: with words arriving one by one it asked the model about 6 times a sentence, which 25 calls at once cannot afford (Sarvam: 50 a minute, 200 on Pro). Replies are at 1.5 s without it.
EARLY_THINK = env("EARLY_THINK", "0") == "1"

# turn taking (seconds)
HOLD_COMPLETE = 0.10    # the answer is clearly complete
HOLD_SENTENCE = 0.25    # a finished sentence: people often pause at a comma and go on
HOLD_CONSENT = 0.55     # a bare "theek hai" to "WhatsApp bhej doon?": wait in case "...wife se pooch kar" follows
HOLD_DEFAULT = 0.35
HOLD_HESITANT = 1.10    # ended on "aur", "matlab", "lekin"...
FILLER_AFTER = 1.8      # still thinking: say a short "ji sir". Answers normally start by 1.6
SILENCE_S = 6.0
HOLD_SILENCE_S = 30.0
MAX_CALL_S = 360
LOG_DAYS = int(env("LOG_DAYS", "30"))
TTS_FIRST_S = _by(2.5, 3.2, 2.5)         # live line: no sound by now, use a saved line
MAX_CALLS = int(env("MAX_CALLS", "5"))

SALARY_THRESHOLD = 75000
PORT = int(env("PORT", "8081"))      # the original project uses 8080, so both can run
