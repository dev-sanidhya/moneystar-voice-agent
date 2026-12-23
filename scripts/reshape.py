"""After changing the sound settings (agent/config.py, agent/shape.py): finish every saved line again from Koyal's own recording. Free.   python -m scripts.reshape"""
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from agent import config as C
from agent.speech import Line, trim


def one(p: Path):
    d = json.loads(p.read_text()); line = Line(d["text"]); raw = p.with_suffix(".raw.pcm").read_bytes()
    out = line.feed(raw, d["chars"]) + [line.end()]; out[0] = trim(out[0]); p.with_suffix(".neha.pcm").write_bytes(b"".join(out))


if __name__ == "__main__":
    files = [p for p in (C.ROOT / "cache").glob("*.json") if p.with_suffix(".raw.pcm").exists()]
    with ProcessPoolExecutor(6) as ex: list(ex.map(one, files))
    print(len(files), "lines finished again")
