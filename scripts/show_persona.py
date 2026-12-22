"""python -m scripts.show_persona name ...   prints saved persona calls"""
import json, sys
from agent import config as C
for n in sys.argv[1:]:
    d = json.loads((C.ROOT / "calls" / "personas" / f"{n}.json").read_text()); print("\n==", n, d["outcome"], d["hard"], d.get("lead"))
    for l in d["log"]: print("  ", l[0], l[1][:80 if l[0] == "SUMIT" else 330], "|", l[2])
