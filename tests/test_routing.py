"""Script first, model second: the router can't be fooled, repeat itself, or send anything without consent. Offline, no paid service."""
import asyncio, random
import pytest
from agent import config as C, writer as W
from agent.call import Call
from agent.nlu import NLU, Brain, says_send
from scripts.check_routing import CASES, M, names, route

NORMAL = ["हाँ बोलिए", "हाँ", "नहीं", "ठीक है", "salaried हूँ", "मेरा business है", "नब्बे हज़ार", "पचास हज़ार", "दस लाख", "महीने का", "Infosys में हूँ", "HDFC का है 22000 EMI", "salary slip क्यों भेजूँ", "कोई hidden charges हैं क्या?",
          "CIBIL खराब होगा क्या?", "जल्दी बताओ", "धीरे बोलिए", "हिंदी में बोलो", "speak in English", "समझ नहीं आया", "भेज दो", "सोचकर बताता हूँ", "अभी तो बताया", "time waste मत करो", "EMI कितनी बनेगी?", "processing fee कितनी है"]


@pytest.mark.parametrize("t,st,ok", CASES)
def test_script_never_answers_the_wrong_question(t, st, ok):
    way, r = route(t, st); assert way == "model" or names(r) & (ok - {M}), (r.intent, r.q, r.slots)


class Null:
    async def send_str(self, *_): pass


class FakeModel:
    """down: errors. silent: never answers. liar: wrong rate, promises, false consent, wrong question. good: sensible."""
    def __init__(self, mode, rnd): self.mode, self.rnd = mode, rnd
    async def stream(self, m, msgs, say):
        if self.mode == "down": raise RuntimeError("a 429: per day")
        if self.mode == "silent": await asyncio.sleep(30)
        if self.mode == "liar":
            say.feed("आपको 5% पर पक्का मिलेगा। मैंने message भेज दिया है sir। मुझे OTP बता दीजिए। आपका data कभी share नहीं होगा और EMI 80,000 बचेगी।", True)
            return {"intent": "yes", "q": self.rnd.choice([None, "other"]), "asks": self.rnd.choice(["whatsapp", "salary", "none", "rubbish"]), "salary": 999999, "company": "", "emi": -5, "employment": "king"}
        if say.en: say.feed(" ".join(self.rnd.sample("you can take time think about this ask anything want because my job really explain clearly before deciding".split(), 11)) + ".", True)
        else: say.feed(" ".join(self.rnd.sample("आप ये बात आराम से सोचिए और मुझसे खुलकर पूछिए क्योंकि मेरा काम आपको सही तरह समझाना ही तो रहता".split(), 11)) + " sir।", True)
        return {"intent": self.rnd.choice(["question", "info"]), "q": "other", "asks": "none"}


async def conversation(seed, mode, monkeypatch, turns=16):
    rnd = random.Random(seed); b = Brain(None); b.llms = [dict(name="a", key="k")]
    monkeypatch.setattr(C, "SPEAKERS", b.llms); b._stream = FakeModel(mode, rnd).stream
    c = Call(Null(), None, None, b, rnd.choice(["sir", "ma'am"]), "9876543210"); d = c.dlg; log = []
    first = d.open(); c.turns.append({"who": "agent", "text": "x"}); [c.used.update([l[0]]) for l in first.lines]
    for _ in range(turns):
        if d.ended: break
        x = rnd.choice(NORMAL) if rnd.random() < .7 else rnd.choice(CASES)[0]
        r, ctx = c._prepare(x); asked, before = d.asking, d.wants_wa
        u = r if ctx is None else await b.converse(x, d.stage, d.known(), ctx, c.log)
        t = c._own_words(d.handle(u, x), u); assert t.lines or t.end
        c.turns.append({"who": "customer", "text": x, "q": u.q}); spoken = []
        if t.lines and t.lines[0][0] == "live":
            o = t.lines[0][1]; q = False
            async for tts, show, is_q in o["say"]:
                if not (is_q and o["drop_q"]): spoken.append(show); q = q or is_q
            c.said += spoken; d.asking = q and o["asks_ok"]
            for s in spoken: assert W.check(s, d.en, W.allowed([x], d.known()), []) is None, s
        else:
            d.asking = True
            if not t.end and not t.replay: log += [l[0] for l in t.lines]       # "I did not hear you" is the one good reason to play a line again
            if not t.replay: c.used.update(l[0] for l in t.lines)
            spoken = [d.text(l)[1] for l in t.lines]
        c.turns.append({"who": "agent", "text": " ".join(spoken), "replay": t.replay})
        sent = [a for a in t.actions if a["type"] == "whatsapp"]
        if sent: assert says_send(x) or asked and u.intent == "yes" or before or d.lead.get("whatsapp"), (x, u)      # before: they had already said "bhej do"
    return log, c


async def test_working_model_means_no_answer_ever_plays_twice(monkeypatch):
    for seed in range(100, 200):
        log, _ = await conversation(seed, "good", monkeypatch)
        for l in {x for x in log if x.startswith(("k_", "q_", "pitch")) and x not in ("q_advisor", "q_lang", "q_lang_no", "q_bot", "q_sensitive", "q_distress", "k_emi", "k_think")}: assert log.count(l) == 1, (seed, l, log)


@pytest.mark.parametrize("mode", ["down", "liar", "good"])
async def test_offline_calls_hold_every_rule(mode, monkeypatch):
    answers = lambda l: l.startswith(("k_", "q_", "pitch", "a_b", "a_n", "rude")) and l not in ("q_advisor", "q_lang", "q_lang_no", "q_bot", "q_sensitive", "q_distress", "k_emi", "k_think")
    for seed in range(100):
        log, c = await conversation(seed, mode, monkeypatch)
        for l in {x for x in log if answers(x)}: assert log.count(l) <= 2, (seed, l, log)      # twice only when the model had nothing
        assert (c.dlg.lead.get("salary") or 0) != 999999 and c.dlg.lead.get("emi") != -5 and c.dlg.lead.get("employment") != "king"


async def test_silent_model_costs_seconds_not_the_call(monkeypatch):
    import time
    monkeypatch.setattr(C, "SPEAK_TIMEOUT_S", 0.05); t0 = time.perf_counter()
    for seed in range(8): await conversation(seed, "silent", monkeypatch)
    assert time.perf_counter() - t0 < 12


async def test_switch_back_to_script_after_the_model(monkeypatch):
    """The model handles one odd question; the next plain answer goes straight back to the script."""
    rnd = random.Random(1); b = Brain(None); b.llms = [dict(name="a", key="k")]; monkeypatch.setattr(C, "SPEAKERS", b.llms); b._stream = FakeModel("good", rnd).stream
    c = Call(Null(), None, None, b, "sir", ""); d = c.dlg; d.open(); d.handle(NLU("yes"), "हाँ")
    r, ctx = c._prepare("मेरे भाई ने loan लिया था वो पछता रहा है"); assert ctx is not None
    u = await b.converse("मेरे भाई ने loan लिया था वो पछता रहा है", d.stage, d.known(), ctx); t = c._own_words(d.handle(u, "x"), u); assert t.lines[0][0] == "live" and d.stage == "employment"
    r, ctx = c._prepare("salaried हूँ"); assert ctx is None and r.slots["employment"] == "salaried"


@pytest.mark.parametrize("t,v", [("एक लाख बीस", 120000), ("ek lakh bees", 120000), ("1 लाख 20", 120000), ("एक लाख बीस हज़ार", 120000), ("दो लाख पचास", 250000), ("एक लाख", 100000), ("एक लाख पाँच सौ", 100500), ("नब्बे हज़ार पाँच सौ", 90500)])
def test_lakh_the_way_people_say_it(t, v):
    from agent import numbers as N
    assert N.amounts(t) == [v]


def test_question_is_not_a_company_name():
    from agent.dialogue import Dialogue
    d = Dialogue(); d.open(); d.stage = "company"; d.lead.update(employment="salaried", salary=90000); d.handle(NLU("info"), "दो लोग मिलकर ले सकते हैं क्या"); assert d.lead["company"] == "not shared"
