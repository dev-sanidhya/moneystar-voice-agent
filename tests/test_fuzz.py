"""Random customers. Whatever they say, the rules hold."""
import random
import pytest
from agent.dialogue import DONE, Dialogue
from agent.nlu import EMPLOYMENT, INTENTS, NLU, QUESTIONS

SAID = ["", "WhatsApp कर दो", "मत भेजो", "हाँ", "नहीं", "98765", "9876543210", "98765432101234", "कल सुबह 11 बजे", "पता नहीं", "85 हज़ार", "x" * 600]


def reply(r):
    s = {}
    if r.random() < .3: s["employment"] = r.choice(EMPLOYMENT)
    if r.random() < .3: s["salary"] = r.choice([1, 40000, 74999, 75000, 900000])
    if r.random() < .1: s["salary_band"] = r.choice(["above", "below"])
    if r.random() < .2: s["has_loan"] = r.random() < .5
    if r.random() < .2: s["emi"] = 12000
    if r.random() < .2: s["company"] = "TCS"
    if r.random() < .1: s["other_number"] = True
    if r.random() < .1: s["when"] = r.choice(["kal subah", "pata nahi"])
    if r.random() < .05: s["annual" if r.random() < .5 else "range"] = True
    if r.random() < .1: s["gender"] = r.choice(["female", "male"])
    i = r.choices(INTENTS, [8, 5, 8, 2, 1, 5, .4, .4, .6, .3, 1, 1, 2, .4, .4])[0]
    q = r.choice(list(QUESTIONS)) if i == "question" or r.random() < .1 else None
    return NLU(i, q, s, "जी, advisor बता देंगे।" if q == "other" and r.random() < .5 else None)


@pytest.mark.parametrize("block", range(4))
def test_random_conversations(block):
    ends = {}
    for seed in range(block * 5000, block * 5000 + 5000):
        r = random.Random(seed)
        d = Dialogue(r.choice(["sir", "ma'am"]), "9876543210"); d.open(); d.en = r.random() < .3
        for step in range(200):
            before, was = d.stage, d.ended
            u, text = reply(r), r.choice(SAID)
            t = d.handle(u, text)
            for l in t.lines: tts, show = d.text(l); assert tts and show and "{" not in tts
            assert t.lines or d.ended, (seed, before, u)       # never leaves the customer in silence
            if text == "मत भेजो": assert not any(a["type"] == "whatsapp" for a in t.actions), (seed, before, u)
            for a in t.actions:
                if a["type"] == "whatsapp":
                    assert before in (*DONE, "alt_confirm") and (u.intent == "yes" or text in ("हाँ", "WhatsApp कर दो")) or d.wants_wa, (seed, before, u)
            if u.intent == "dnc": assert t.end == "do_not_call"
            if was == "do_not_call": assert not any(a["type"] in ("whatsapp", "callback") for a in t.actions)
            if t.end: break
        else: raise AssertionError(f"never ended: {seed}")
        ends[d.ended] = ends.get(d.ended, 0) + 1
    assert len(ends) >= 9, ends
