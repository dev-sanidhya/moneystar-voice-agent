"""Print the last calls in short form.   python -m scripts.show_call [how many]"""
import json, sys
from agent import config as C
for p in sorted((C.ROOT / "calls").glob("*.json"))[-int(sys.argv[1] if len(sys.argv) > 1 else 1):]:
    d = json.loads(p.read_text())
    print(f"\n=== {d['id']} {d['outcome']} {d['seconds']}s lead={json.dumps(d['lead'], ensure_ascii=False)} latency={d['latency_ms'] and d['latency_ms']['all']}")
    for t in d["turns"]:
        if t["who"] == "agent": print(f"  {t['t']:>6} SUMIT {t['lines']} {t.get('latency_ms', '')}ms {('cut at ' + t['interrupted_at']) if 'interrupted_at' in t else ''}")
        else: print(f"  {t['t']:>6} CUST  {t['text']}  [{t['intent']} {t['q'] or ''} {t['slots']} {t['by']} {t['think_ms']}ms]")
    print("  events:", [(e["t"], e["kind"], str(e.get("data", ""))[:110]) for e in d["events"]][:25])
