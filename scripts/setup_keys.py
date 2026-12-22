"""Ask for API keys with hidden input. Each key is saved to .env (mode 600) as soon as it is entered, then checked with
its own provider. Values are never printed."""
import base64, getpass, json, os, pathlib, urllib.error, urllib.request

ENV = pathlib.Path(__file__).resolve().parent.parent / ".env"
KEYS = [("PLIVO_AUTH_TOKEN", "Plivo Auth Token (cx.plivo.com/home, copy icon next to Auth Token)"),
        ("GROQ_API_KEY", "Paid Groq key (console.groq.com/keys), Enter to keep the current one"),
        ("OPENAI_API_KEY", "OpenAI key for GPT-6 Luna (platform.openai.com/api-keys), Enter to skip")]


def load() -> dict:
    v = {}
    if ENV.exists():
        for line in ENV.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, x = line.split("=", 1); v[k.strip()] = x.strip()
    return v


def save(v: dict):
    tmp = ENV.with_name(".env.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f: f.write("".join(f"{k}={x}\n" for k, x in v.items()))
    os.replace(tmp, ENV)


def check(key: str, v: dict) -> str:
    if key == "PLIVO_AUTH_TOKEN":
        a = base64.b64encode(f"{v['PLIVO_AUTH_ID']}:{v[key]}".encode()).decode()
        req = urllib.request.Request(f"https://api.plivo.com/v1/Account/{v['PLIVO_AUTH_ID']}/TTS/Voices/?language=hi", headers={"Authorization": f"Basic {a}"})
    elif key == "GROQ_API_KEY":
        body = {"model": "openai/gpt-oss-20b", "messages": [{"role": "user", "content": "hi"}], "max_completion_tokens": 5}
        req = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions", json.dumps(body).encode(),
                                     {"Authorization": f"Bearer {v[key]}", "Content-Type": "application/json", "User-Agent": "moneystar-setup"})
    else:
        req = urllib.request.Request("https://api.openai.com/v1/models/gpt-6-luna", headers={"Authorization": f"Bearer {v[key]}"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            if key != "GROQ_API_KEY": return "works"
            n = int(r.headers.get("x-ratelimit-limit-requests") or 0)
            v["EARLY_THINK"] = "1" if n >= 5000 else "0"      # thinking on partial words needs spare requests
            save(v)
            return f"works, with {n} requests a day" + ("" if n >= 5000 else ". That is a small free-plan limit")
    except urllib.error.HTTPError as e:
        if e.code == 429: return "is valid, but its limit is used up right now"
        return "was REFUSED. Copy it again and rerun this" if e.code in (401, 403) else f"saved, but the check answered {e.code}"
    except Exception: return "saved, but I could not reach the provider to check it"


if __name__ == "__main__":
    v = load()
    if not v.get("PLIVO_AUTH_ID"):
        v["PLIVO_AUTH_ID"] = input("Plivo Auth ID (cx.plivo.com/home): ").strip()
    print("\nPaste a key and press Enter. Nothing shows while you paste. Enter alone skips.\n")
    for key, hint in KEYS:
        x = getpass.getpass(f"{hint}{' [already set]' if v.get(key) else ''}: ").strip()
        if not x: print("  skipped"); continue
        v[key] = x
        save(v)
        print(f"  {key} saved, {check(key, v)}.")
    print("\nDone. Tell Claude the keys are in.")
