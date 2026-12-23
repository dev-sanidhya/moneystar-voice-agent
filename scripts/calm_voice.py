"""Make the calmer copy of every saved line (agent/calm.py). Free, and the originals stay: cache/x.pcm -> cache/x.calm.pcm.
Run it after recording new lines.   python -m scripts.calm_voice"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from agent import config as C
from agent.calm import calm, ready


def one(p: Path): p.with_suffix(".calm.pcm").write_bytes(calm(p.read_bytes()))


if __name__ == "__main__":
    assert ready(), "pip install -r requirements.txt first"
    files = [Path(a) for a in sys.argv[1:]] or [p for p in (C.ROOT / "cache").glob("*.pcm") if not p.name.endswith(".calm.pcm") and not p.with_suffix(".calm.pcm").exists()]
    with ProcessPoolExecutor(6) as ex: list(ex.map(one, files))
    print(len(files), "lines calmed")
