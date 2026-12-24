"""Why answers went wrong on the live calls of 24 Dec 2026, one test for each cause."""
import asyncio, json
import pytest
from agent import writer as W
from agent.call import Call
from agent.nlu import NLU, Blank, Brain, asks_too, several, topics


class Null:
    async def send_str(self, *_): pass


def call(stage="opening"):
    c = Call(Null(), None, None, Brain(None), "sir", ""); c.dlg.open(); c.dlg.stage, c.dlg.pitched = stage, stage != "opening"; return c


def said(c, text, u, *sentences, asks="none"):
    """What she says when the model understood `u` and wrote these sentences"""
    say = W.Say(False, W.allowed([text], {}), []); say.feed(" ".join(sentences), True); u.say, u.asks = say if say.good else None, asks
    c.turns.append({"who": "customer", "text": text}); return c._own_words(c.dlg.handle(u, text), u)


@pytest.mark.parametrize("s", ["EMI हमेशा कम या बराबर ही मिलता है।", "नहीं sir, हमेशा कम ही रहेगी EMI।", "आपकी EMI कभी नहीं बढ़ेगी।", "आपकी EMI अभी से कम ही रहेगी।", "It is always lower than your EMI."])
def test_promises_about_the_emi_are_blocked(s): assert W.check(s, s.isascii(), set(), []) == "promise"


@pytest.mark.parametrize("s", ["हम आपका data नहीं बेचते sir।", "MoneyStar कोई fee नहीं लेता और न ही data बेचता है।"])
def test_nobody_told_us_about_selling_data(s): assert W.check(s, False, set(), []) == "untrue"


def test_opening_hours_are_never_invented():
    assert W.check("जी sir, हमारा office Saturday भी खुला रहता है।", False, set(), []) == "untrue" and W.check("Office के timing मुझे पक्का नहीं पता sir, advisor confirm कर देंगे।", False, set(), []) is None


@pytest.mark.parametrize("s", ["आपकी details सिर्फ हमारे loan advisor और lender देखते हैं।", "Fixed EMI चाहिए तो Personal Loan, और कभी कभी पैसा चाहिए तो Overdraft लीजिए।", "Slip इसी number पर भेज दीजिए sir।", "Personal Loan में EMI fixed रहती है, Overdraft में 3 साल बाद बढ़ती है।", "उस पर बदलने का फ़ायदा शायद कम ही रहेगा sir।"])
def test_right_answers_are_not_blocked(s): assert W.check(s, False, set(), []) is None


def test_overdraft_emi_is_still_never_called_fixed(): assert W.check("Overdraft में EMI fixed रहती है sir।", False, set(), []) == "untrue"


def test_a_sent_message_is_still_never_claimed(): assert W.check("मैंने आपको link भेज दी है sir।", False, set(), []) == "forbidden"


def test_she_may_repeat_the_customers_own_rate_but_not_invent_one():
    for text, s in (("मुझे 8 percent मिल रहा है", "8% पहले से अच्छा rate है sir।"), ("आठ percent वाला है", "8% पहले से अच्छा rate है sir।"), ("HDFC साढ़े दस percent दे रहा है", "10.5% से हमारा final offer compare कर लीजिए।")):
        assert W.check(s, False, W.allowed([text], {}), []) is None, text
        assert W.check(s, False, W.allowed(["rate बताओ"], {}), []) == "figure"


def test_top_up_is_possible_not_certain(): assert W.tidy("आपको top-up भी मिल जाएगा।") == "आपको top-up भी मिल सकता है।"


def test_the_model_gets_our_approved_answer():
    assert topics("ये बाद में EMI बढ़ा तो नहीं दोगे") == ["after3", "fixed"] and topics("तुम लोग data बेच देते हो") == ["privacy"]
    c = call(); _, ctx = c._prepare("तुम लोग data बेच देते हो"); assert any("loan advisor और lender" in h for h in ctx["hints"]) and "OUR APPROVED ANSWER" in W.user_message("x", "opening", {}, ctx)


def test_no_one_minute_please_after_answering_them():
    c = call(); t = said(c, "अभी वाली से कम है क्या?", NLU("question", "other"), "हो सकता है sir, पर ये आपकी अभी की EMI पर है।", "आप salaried हैं या self-employed?", asks="employment")
    o = t.lines[0][1]; assert t.lines[0][0] == "live" and not o["drop_q"] and o["ask"] == "ask_employment" and c.dlg.stage == "employment"      # and if that question gets blocked, the right one is asked


def test_a_question_inside_information_is_answered():
    assert asks_too("मेरे तीन loan हैं, सबको एक कर दोगे?") and asks_too("मेरे पास पहले से 8 percent वाला loan है") and asks_too("car loan चल रहा है मेरा, उसको भी जोड़ दो") and not asks_too("TCS में हूँ")
    c = call("employment"); t = said(c, "मेरे तीन loan हैं, सबको एक कर दोगे?", NLU("info", None, {"has_loan": True}), "जी sir, personal loans एक साथ जुड़ सकते हैं।"); assert t.lines[0][0] == "live"
    c = call("employment"); t = said(c, "salaried हूँ", NLU("info", None, {"employment": "salaried"}), "अच्छा sir, ये तो ठीक है आपके लिए।"); assert t.lines[0][0] != "live"      # a plain answer: the script goes on


def test_two_questions_at_once_do_not_get_half_an_answer(): assert several("मेरा CIBIL सात सौ बीस है, कितना loan मिलेगा") and not several("कोई hidden charges हैं क्या?")


class Models(Brain):
    """Two models: what each writes is given"""
    def __init__(self, *replies): super().__init__(None); self.replies = list(replies); self.asked = 0
    async def _stream(self, m, msgs, say):
        r = self.replies[self.asked]; self.asked += 1; rd = W.Reader(); say.feed(rd.feed(json.dumps(r, ensure_ascii=False)), True)
        if not say.good and rd.fields.get("intent") in ("question", "info", "unclear"): raise Blank("blank")
        return rd.fields


@pytest.fixture
def two(monkeypatch):
    from agent import config as C
    m = [dict(name=n, key="k", url="", model=n, extra={}) for n in ("one", "two")]; monkeypatch.setattr(C, "SPEAKERS", m); monkeypatch.setattr(C, "LLMS", m)


async def test_a_blank_reply_goes_to_the_next_model_at_once(two):
    b = Models({"intent": "question", "q": "other", "asks": "none", "say": ""}, {"intent": "question", "q": "other", "asks": "none", "say": "जी sir, bank statement भी चाहिए होता है।"})
    u = await b.converse("statement भी देना पड़ेगा क्या", "wa_a", {}, {"history": [], "lang": "", "said": []}); assert b.asked == 2 and u.src == "two" and u.say.good == 1 and not b.fails.get("one")


async def test_a_worry_is_not_someone_reading_out_a_card(two):
    r = {"intent": "question", "q": "sensitive", "asks": "none", "say": "आपकी details सिर्फ हमारे loan advisor और lender देखते हैं।"}
    assert (await Models(r).converse("नहीं नहीं यार तुम लोग data बेच देते हो", "opening", {}, {"history": [], "lang": "", "said": []})).q == "privacy"
    assert (await Models(r).converse("मेरा OTP है 4 5 8 2", "wa_a", {}, {"history": [], "lang": "", "said": []})).q == "sensitive"


async def test_what_if_is_a_question_not_trouble(two):
    r = {"intent": "question", "q": "distress", "asks": "none", "say": "तब भी EMI देनी पड़ती है sir, lender को पहले बता दीजिए।"}; text = "और अगर बीच में नौकरी चली गई तो"
    u = await Models(r).converse(text, "employment", {}, {"history": [], "lang": "", "said": []}); c = call("employment"); c.turns.append({"who": "customer", "text": text}); assert c._own_words(c.dlg.handle(u, text), u).lines[0][0] == "live"
    c = call("employment"); assert c.dlg.handle(NLU("question", "distress"), "मेरी नौकरी चली गई है, EMI नहीं भर पा रहा").lines[0][0] == "q_distress"


def test_nobody_is_pitched_to_while_driving():
    c = call(); r, ctx = c._prepare("जल्दी बोलो यार गाड़ी चला रहा हूँ"); assert ctx is None and r.intent == "busy" and c.dlg.handle(r, "").lines[-1][0] == "ask_callback" and c.dlg.stage == "callback"
    assert (call()._prepare("car loan चल रहा है मेरा")[0] or NLU("x")).intent != "busy"


async def test_the_big_plans_emi_is_not_quoted_for_the_small_loan(two):
    seen = []
    class M(Models):
        async def _stream(self, m, msgs, say): seen.append(msgs[1]["content"]); return await super()._stream(m, msgs, say)
    r = {"intent": "question", "q": "other", "asks": "none", "say": "हो सकता है sir, आख़िरी फ़ैसला lender का होता है।"}
    for stage in ("wa_b", "employment"): await M(r).converse("मुझे दो लाख मिल जाएगा?", stage, {}, {"history": [], "lang": "", "said": []})
    assert "EMI WORKED OUT" not in seen[0] and "EMI WORKED OUT" in seen[1]
