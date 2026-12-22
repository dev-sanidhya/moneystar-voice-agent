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

VOICES = {"Ritika": "Hiqcy02wuf8a4sCMcdNO", "Meera": "6uWzc4xFj31t4jNJUaED"}  # Koyal female Hindi voices (the script is written for a woman)
VOICE = env("VOICE", "Ritika")
PACE = float(env("PACE", "1.05"))
PACES = {"": PACE, "fast": float(env("PACE_FAST", "1.2")), "slow": float(env("PACE_SLOW", "0.92"))}   # Koyal allows 0.7 to 1.2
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
    dict(name="sarvam", key=env("SARVAM_API_KEY", ""), url="https://api.sarvam.ai/v2/chat/completions",
         model=env("SARVAM_MODEL", "sarvam-105b"), extra={"reasoning_effort": None, "max_tokens": 450, "temperature": 0}),
    dict(name="groq", key=env("GROQ_API_KEY", ""), url="https://api.groq.com/openai/v1/chat/completions",
         model=env("GROQ_MODEL", "openai/gpt-oss-20b"),
         extra={"reasoning_effort": "low", "max_completion_tokens": 450, "temperature": 0,
                "response_format": {"type": "json_object"}}),
    dict(name="groq2", key=env("GROQ_API_KEY", ""), url="https://api.groq.com/openai/v1/chat/completions",
         model="openai/gpt-oss-120b",
         extra={"reasoning_effort": "low", "max_completion_tokens": 450, "temperature": 0,
                "response_format": {"type": "json_object"}}),
    dict(name="gemini", key=env("GEMINI_API_KEY", ""), url="https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
         model=env("GEMINI_MODEL", "gemini-3.5-flash-lite"),
         extra={"reasoning_effort": env("GEMINI_EFFORT", "minimal"), "max_tokens": 400, "temperature": 0, "response_format": {"type": "json_object"}}),
]
LLM_HEDGE_S = float(env("LLM_HEDGE_S", "0.9"))    # no answer by now: also ask the backup
LLM_SURE_S = float(env("LLM_SURE_S", "1.6"))      # keyword rules already have a clear answer: wait only this long for the LLM
LLM_TIMEOUT_S = float(env("LLM_TIMEOUT_S", "3.0"))  # then fall back to keyword rules

# Start thinking on partial words, before the final transcript. Off on Groq's free tier, where extra calls hit the limit.
_primary = next((m["name"] for m in LLMS if m["key"]), "")
EARLY_THINK = env("EARLY_THINK", "0" if _primary.startswith("groq") else "1") == "1"

# turn taking (seconds)
HOLD_COMPLETE = 0.10    # the answer is clearly complete
HOLD_SENTENCE = 0.25    # a finished sentence: people often pause at a comma and go on
HOLD_CONSENT = 0.55     # a bare "theek hai" to "WhatsApp bhej doon?": wait in case "...wife se pooch kar" follows
HOLD_DEFAULT = 0.35
HOLD_HESITANT = 1.10    # ended on "aur", "matlab", "lekin"...
FILLER_AFTER = 0.70     # still thinking: say a short "ji sir"
SILENCE_S = 6.0
HOLD_SILENCE_S = 30.0
MAX_CALL_S = 360
LOG_DAYS = int(env("LOG_DAYS", "30"))
TTS_FIRST_S = 2.5         # live line: no sound by now, use a saved line
MAX_CALLS = int(env("MAX_CALLS", "5"))

SALARY_THRESHOLD = 75000
PORT = int(env("PORT", "8080"))
