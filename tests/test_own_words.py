"""The model writes the replies. These check what it may say, and that the call still goes where it should."""
import asyncio, json
import pytest
from aiohttp import web
from agent import config as C
from agent.dialogue import Dialogue
from agent.nlu import NLU
from agent.writer import Reader, Say, allowed, check, spoken, user_message
from tests.test_call import Fake, rig  # noqa: F401
from tests.test_dialogue import at_wa_a, ids


def said(js, extra=frozenset(), before=(), en=False):
    s, r = Say(en, set(extra), list(before)), Reader()
    for ch in js: s.feed(r.feed(ch))
    s.feed("", True); return [s.q.get_nowait() for _ in range(s.q.qsize() - 1)], r.fields


def test_reply_is_read_while_it_arrives():
    out, f = said('{"intent":"info","salary":90000,"asks":"company","say":"अच्छा, \\"90 हज़ार\\" ठीक है sir। आप कौन सी company में हैं?"}', {90000})
    assert f == {"intent": "info", "salary": 90000, "asks": "company"} and len(out) == 2 and out[1][2] is True and "नब्बे हज़ार" in out[0][0]


@pytest.mark.parametrize("bad,why", [("आपको 8% पर मिल जाएगा sir।", "figure"), ("आपको आठ percent पर मिलेगा sir।", "figure"), ("ये loan ₹80 लाख तक मिलता है।", "figure"), ("अस्सी लाख तक मिल सकता है sir।", "figure"), ("ये 15 साल का plan है।", "figure"),
    ("Approval की guarantee है sir।", "promise"), ("आप मुझे OTP बता दीजिए sir।", "secret"), ("मैंने message भेज दिया है sir।", "forbidden"), ("हम आपका data किसी से share नहीं करते sir।", "untrue"), ("आपकी details पूरी तरह safe रहती हैं और हम उन्हें किसी के साथ share नहीं करते।", "untrue"), ("Overdraft में भी EMI fixed रहती है sir।", "untrue"), ("मैं इंसान हूँ sir, robot नहीं।", "forbidden"), ("Sir aap apni salary mujhe bata dijiye abhi", "language"),
    ("आपके loans मिलाकर एक EMI बन जाती है sir।", "repeat")])
def test_sentences_that_never_get_spoken(bad, why): assert check(bad, False, set(), ["आपके loans मिलाकर एक ही EMI बन जाती है sir।"]) == why


@pytest.mark.parametrize("ok", ["Personal Loan 9.99% से शुरू होता है।", "OD में पहले 3 साल सिर्फ interest, 12.5% से शुरू।", "Processing fee 3.93% तक हो सकती है।", "मैं कभी OTP नहीं माँगूँगी sir।", "Approval की guarantee मैं नहीं दे सकती।", "₹55 लाख तक की limit हो सकती है।", "दस लाख पर EMI ₹14,100 के आसपास बनेगी।"])
def test_true_sentences_pass(ok): assert check(ok, False, allowed(["दस लाख पर कितनी EMI"], {}), []) is None


def test_figures_are_read_out_properly():
    assert spoken("₹75,000, और 9.99% से।") == "पचहत्तर हज़ार रुपये, और नौ point नौ नौ percent से।"
    assert spoken("about ₹1,500, over 9 years", True) == "about one thousand five hundred rupees, over nine years" and "dot in" in spoken("moneystar.in पर")


def test_savings_are_possible_never_certain():
    from agent.writer import tidy
    assert tidy("ये आपकी EMI कम करता है।") == "ये आपकी EMI कम कर सकता है।" and "हो सकती है" in tidy("आपकी EMI कम हो जाएगी।")
    from agent.nlu import fallback, settle
    assert fallback("मेरा CIBIL 600 है, मिलेगा?", "wa_b").q == "score" and settle(NLU("hold"), "सोचकर बताता हूँ", "wa_b").intent == "info"


async def test_long_parts_go_faster(live, monkeypatch):
    """Standing rule: anything over 25 words is spoken at 1.2."""
    from agent import config as C
    from agent.script import render
    from agent.speech import Voice
    assert C.PACES["fast"] == 1.2 and C.LONG_WORDS == 25
    f, c, t = live; seen, real = {}, Voice.cached
    monkeypatch.setattr(Voice, "cached", lambda self, text, pace="": seen.setdefault(text, pace) and None or real(self, text, pace))
    await f.said("हाँ बोलिए"); await c.agent("Flexi"); await asyncio.sleep(.3)
    long = {k: p for k, p in seen.items() if len(k.split()) > 25}; assert long and set(long.values()) == {"fast"}
    assert all(p == "" for k, p in seen.items() if len(k.split()) <= 25)


def test_model_gets_the_whole_conversation():
    h = [("agent", "a"), ("customer", "मेरे तीन loans हैं HDFC में")] + [("agent", "b"), ("customer", "c")] * 10
    m = user_message("तो मेरे वाले का क्या होगा", "loans", {"salary": 90000}, {"history": h, "draft": "x", "sums": {1000000}}); assert "तीन loans" in m and "90000" in m and "₹14,100" in m


def test_haan_to_something_else_is_not_consent():
    d = at_wa_a(); d.asking = False; t = d.handle(NLU("yes"), "हाँ"); assert not t.actions and not t.end
    d.asking = True; assert d.handle(NLU("yes"), "हाँ").end == "qualified"
    d = at_wa_a(); d.asking = False; assert d.handle(NLU("yes"), "हाँ भेज दो").end == "qualified"


# ---- on a live call
class Talker:
    """A streaming model that answers from a table and remembers what it was shown."""
    def __init__(self): self.table, self.seen, self.dead, self.gap = {}, [], False, 0.002
    async def __call__(self, req):
        d = await req.json(); u = d["messages"][1]["content"]; self.seen.append(u)
        if self.dead: return web.Response(status=500)
        out = next((v for k, v in self.table.items() if k in u.split("CUSTOMER JUST SAID")[1]), {"intent": "unclear", "asks": "none", "say": ""})
        r = web.StreamResponse(); await r.prepare(req); js = json.dumps(out, ensure_ascii=False)
        for i in range(0, len(js), 12):
            await r.write(b"data: " + json.dumps({"choices": [{"delta": {"content": js[i:i + 12]}}]}).encode() + b"\n\n"); await asyncio.sleep(self.gap)
        await r.write(b"data: [DONE]\n\n"); return r


@pytest.fixture
def talker(monkeypatch):
    t = Talker(); monkeypatch.setattr(Fake, "chat", lambda self, req: t(req)); return t


@pytest.fixture
async def live(talker, rig, monkeypatch):
    f, c = rig; monkeypatch.setattr(C, "LLM_SPEAKS", True); monkeypatch.setattr(C, "LLM_ALWAYS", True); monkeypatch.setattr(C, "SPEAKERS", C.LLMS); await c.finish_playing(); return f, c, talker


async def test_whole_call_in_her_own_words(live):
    f, c, t = live
    t.table = {"बोलिए": {"intent": "yes", "asks": "employment", "say": "Thank you sir। आपके सारे loans एक EMI में आ सकते हैं, rate 9.99% से शुरू। आप job करते हैं?"},
               "नब्बे": {"intent": "info", "employment": "salaried", "salary": 90000, "asks": "company", "say": "बढ़िया sir, नब्बे हज़ार पर ये plan आपके लिए खुला है। किस company में हैं आप?"},
               "TCS": {"intent": "info", "company": "TCS", "asks": "loans", "say": "TCS, अच्छी जगह है। अभी कोई loan चल रहा है?"},
               "HDFC": {"intent": "info", "has_loan": True, "lenders": "HDFC", "emi": 22000, "asks": "whatsapp", "say": "HDFC वाली EMI इसमें जुड़ सकती है। WhatsApp पर message भेज दूँ, आप slip share कर दीजिएगा?"}}
    for x, y in (("हाँ बोलिए", "एक EMI में"), ("job करता हूँ, नब्बे हज़ार मिलते हैं मुझे", "plan आपके लिए खुला"), ("TCS में हूँ", "अच्छी जगह"), ("HDFC का है 22000 EMI", "जुड़ सकती है")):
        await f.said(x); await c.wait(lambda m: m["t"].startswith("agent") and y in m["text"]); await asyncio.sleep(0.1); await c.finish_playing()
    assert any(m["t"] == "agent_more" for m in c.msgs) and "TCS" in t.seen[-1] and "90000" in t.seen[-1]
    await f.said("हाँ भेज दो"); await c.agent("Done sir!"); await c.finish_playing(); assert (await c.wait(lambda m: m["t"] == "ended"))["outcome"] == "qualified"


async def test_model_down_means_the_approved_line(live):
    f, c, t = live; t.dead = True; await f.said("हाँ बोलिए"); await c.agent("Flexi Overdraft")


async def test_wrong_question_is_swapped_and_lies_are_dropped(live):
    f, c, t = live
    t.table = {"नब्बे": {"intent": "info", "employment": "salaried", "salary": 90000, "asks": "salary", "say": "आपको 5% पर मिल जाएगा sir। ठीक है, समझ गई sir। आपकी salary कितनी है?"}}
    await f.said("मैं job करता हूँ, नब्बे हज़ार मिलते हैं"); await c.agent("समझ गई"); await c.wait(lambda m: m["t"] == "agent_more" and "company" in m["text"])
    text = " ".join(m["text"] for m in c.msgs if m["t"].startswith("agent")); assert "5%" not in text and "salary कितनी" not in text


async def test_only_blocked_sentences_falls_back(live):
    f, c, t = live; t.table = {"बोलिए": {"intent": "yes", "asks": "employment", "say": "Guarantee है sir, 5% पर पक्का मिलेगा।"}}
    await f.said("हाँ बोलिए"); await c.agent("Flexi Overdraft")


async def test_never_call_again_does_not_wait_for_the_model(live):
    f, c, t = live; await f.said("मुझे दोबारा call मत करना"); await c.agent("do-not-call"); assert not t.seen


async def test_consent_needs_the_question_to_have_been_spoken(live):
    from agent.server import S
    f, c, t = live; call = next(iter(c.srv.app[S]["live"])); call.dlg = at_wa_a(); call.dlg.asking = True
    t.table = {"मेहनत": {"intent": "question", "q": "other", "asks": "none", "say": "बिल्कुल sir, आपकी मेहनत की कमाई है, सोच समझकर ही लगाइए।"}, "हाँ": {"intent": "yes", "asks": "whatsapp", "say": "ठीक है sir। तो क्या मैं details WhatsApp पर भेज दूँ आपको?"}}
    await f.said("देखो भाई मेहनत का पैसा है मेरा समझो"); await c.agent("सोच समझकर"); await c.finish_playing(); assert call.dlg.asking is False
    await f.said("हाँ"); await c.wait(lambda m: "भेज दूँ" in m.get("text", "")); await asyncio.sleep(.1); await c.finish_playing()
    assert not any(m["t"] == "action" for m in c.msgs) and call.dlg.asking
    await f.said("हाँ"); await c.wait(lambda m: m["t"] == "action")


async def test_plan_explained_while_switching_language(live):
    from agent.server import S
    f, c, t = live; t.table = {"English": {"intent": "question", "q": "lang", "lang": "en", "asks": "employment", "say": "Sure sir. This plan joins your running loans into one EMI. Are you salaried or self-employed?"}}
    await f.said("Yes but speak in English please"); m = await c.wait(lambda m: "self-employed" in m.get("text", "")); call = next(iter(c.srv.app[S]["live"])); assert call.dlg.stage == "employment" and call.dlg.en


async def test_thinking_starts_at_the_pause_and_is_used_once(live):
    f, c, t = live; t.table = {"business": {"intent": "info", "employment": "self_employed", "asks": "whatsapp", "say": "अच्छा sir। आपके लिए multi-bank form है, WhatsApp पर भेज दूँ?"}}
    await f.ev(type="SpeechStarted"); await f.said("मेरा तो अपना business है भाई", False); await c.wait(lambda m: m["t"] == "heard"); await f.ev(type="SpeechStopped"); await asyncio.sleep(.02)
    await f.said("मेरा तो अपना business है भाई"); await c.wait(lambda m: "भेज दूँ" in m.get("text", "")); assert len(t.seen) == 1


# ---- the default: script first, the model as the brain behind it
@pytest.fixture
def hybrid(live, monkeypatch):
    monkeypatch.setattr(C, "LLM_ALWAYS", False); return live


async def turn(c, f, x, y):
    n = len(c.msgs); await f.said(x)
    await c.wait(lambda m: m["t"].startswith("agent") and y in m["text"] and m in c.msgs[n:]); await asyncio.sleep(.1); await c.finish_playing()


async def test_script_answers_what_it_knows_without_the_model(hybrid):
    f, c, t = hybrid
    for x, y in (("हाँ बोलिए", "Flexi Overdraft"), ("कोई hidden charges हैं क्या?", "Seedhi baat"), ("salaried हूँ, 90 हज़ार", "kaun si company"), ("TCS में", "Got it"), ("नहीं", "salary slip")): await turn(c, f, x, y)
    assert not t.seen


async def test_same_question_again_goes_to_the_model(hybrid):
    f, c, t = hybrid; t.table = {"hidden": {"intent": "question", "q": "other", "asks": "none", "say": "समझाती हूँ sir। बस processing fee है जो loan में से कटती है, और कुछ छुपा नहीं।"}}
    await turn(c, f, "हाँ बोलिए", "Flexi Overdraft"); await turn(c, f, "कोई hidden charges हैं क्या?", "Seedhi baat"); assert not t.seen
    await turn(c, f, "कोई hidden charges हैं क्या?", "Seedhi baat"); assert not t.seen      # word for word straight after: they missed the answer, so the same one
    await turn(c, f, "कोई hidden charges हैं क्या?", "छुपा नहीं"); assert len(t.seen) == 1 and "hidden" in t.seen[0]


async def test_question_outside_the_script_goes_to_the_model(hybrid):
    f, c, t = hybrid; t.table = {"भाई": {"intent": "question", "q": "other", "asks": "none", "say": "आपके भाई के साथ जो हुआ, वो सुनकर बुरा लगा sir। इसीलिए पहले offer देखिए, फिर तय कीजिए।"}}
    await turn(c, f, "हाँ बोलिए", "Flexi Overdraft"); await turn(c, f, "मेरे भाई ने loan लिया था वो आज तक पछता रहा है", "बुरा लगा"); assert len(t.seen) == 1


async def test_plain_answer_the_rules_miss_stays_on_script(hybrid):
    f, c, t = hybrid; t.table = {"नब्बे": {"intent": "info", "employment": "salaried", "salary": 90000, "asks": "company", "say": "वाह sir, बढ़िया salary है। किस company में हैं?"}}
    await turn(c, f, "हाँ बोलिए", "Flexi Overdraft"); await turn(c, f, "देखो मैं तो एक जगह काम करता हूँ वहाँ से नब्बे हज़ार आ जाते हैं", "Aap kaun si company")


async def test_short_question_is_not_followed_by_the_backup_line(live):
    f, c, t = live; t.table = {"minister": {"intent": "question", "q": "other", "asks": "none", "say": "Sir, क्या आपने सुना? आप ठीक से बोलिए।"}}
    await f.said("हाँ minister कुछ बोल रहा था वहाँ"); await c.agent("आपने सुना"); await c.finish_playing(); assert "advisor" not in " ".join(m.get("text", "") for m in c.msgs)


async def test_noise_does_not_change_her_volume(rig):
    f, c = rig; await f.ev(type="SpeechStarted"); await asyncio.sleep(.05); assert not any(m["t"] == "duck" for m in c.msgs)


async def test_noise_cutting_the_pitch_makes_her_carry_on(live):
    """A scrap of noise mid-pitch: she carries on from the same line."""
    f, c, t = live
    from agent.server import S
    call = next(iter(c.srv.app[S]["live"])); C.LLM_ALWAYS = False
    await f.said("हाँ बोलिए"); await c.agent("Flexi Overdraft"); await asyncio.sleep(1.1)
    await f.said("bowling का"); m = await c.wait(lambda m: m["t"] == "agent" and m["seq"] >= 3); assert "clear" not in m["text"] and ("Flexi" in m["text"] or "options" in m["text"]) and not t.seen
    assert any(e["kind"] == "resumed" for e in call.events)


async def test_model_knows_what_was_not_heard(live):
    f, c, t = live; await f.said("हाँ बोलिए"); await c.agent("Flexi Overdraft"); await asyncio.sleep(1.1)
    t.table = {"भाई": {"intent": "question", "q": "other", "asks": "none", "say": "जी sir, आपकी बात बिल्कुल ठीक है और मैं समझ रही हूँ।"}}
    await f.said("रुको मेरे भाई ने भी लिया था वो परेशान है"); await c.wait(lambda m: "समझ रही" in m.get("text", "")); assert "they heard only the first" in t.seen[-1]


async def test_the_call_that_failed_at_14_59(rig):
    """"but aap" in the greeting and "sir aapki", her own words, must not stop her."""
    f, c = rig; await asyncio.sleep(.3); await f.said("but आप"); await asyncio.sleep(.3)
    from agent.server import S
    call = next(iter(c.srv.app[S]["live"])); call.play_start -= 3; call.seq, call.speaking = 2, True; call.now_text = "sir, आपकी monthly EMI कम करने के एक plan के बारे में बताना था।"
    await f.said("sir आपकी"); await f.said("आपकी monthly EMI"); await f.said("EMI कम करने का plan"); await asyncio.sleep(.2)
    assert not any(m["t"] == "clear" for m in c.msgs) and [e["kind"] for e in call.events if e["kind"] in ("over_greeting", "echo_ignored")] == ["over_greeting"] + ["echo_ignored"] * 3
    await f.said("रुको मुझे एक बात पूछनी है"); await c.wait(lambda m: m["t"] == "clear")


async def test_unclear_words_at_the_start_never_skip_the_plan(live):
    f, c, t = live; t.table = {"minister": {"intent": "unclear", "q": "other", "asks": "employment", "say": "बस एक minute चाहिए sir। आप salaried हैं या खुद का काम करते हैं?"}}
    await f.said("वो minister वाली कुछ तो था"); m = await c.wait(lambda m: m["t"] == "agent" and m["seq"] == 2)
    from agent.server import S
    assert "ek minute" in m["text"] and next(iter(c.srv.app[S]["live"])).dlg.stage == "opening"


async def test_answers_after_a_human_gap(live, monkeypatch):
    from agent import config as C
    from agent.server import S
    f, c, t = live; call = next(iter(c.srv.app[S]["live"])); monkeypatch.setattr(C, "REPLY_GAP_S", (1.2, 1.3)); n = len(call.latency)
    await f.said("हाँ बोलिए"); await c.agent("Flexi"); await asyncio.sleep(1.6)
    assert len(call.latency) > n and 1150 <= call.latency[-1] < 1600
