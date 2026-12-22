"""The script, all three cases, every quick answer, and the edge cases. No network."""
import pytest
from agent import numbers as N
from agent.dialogue import ANSWERS, Dialogue
from agent.nlu import NLU, clean, fallback, guard, is_backchannel, rules
from agent.script import L, render


def go(d, *steps):
    t = None
    for s in steps:
        t = d.handle(*(s if isinstance(s, tuple) else (s, "")))
    return t


ids = lambda t: [l[0] for l in t.lines]
Y, NO = NLU("yes"), NLU("no")
info = lambda **s: NLU("info", slots=s)
def ask(q, intent="question", **s): return NLU(intent, q, s)


def at_wa_a():
    d = Dialogue(phone="9876543210"); d.open()
    go(d, Y, info(employment="salaried", salary=90000), info(company="TCS"), info(has_loan=True, lenders="HDFC", emi=22000))
    assert d.stage == "wa_a"
    return d


def test_case_a_full():
    d = Dialogue(phone="9876543210")
    assert ids(d.open())[1] == "open"
    assert ids(go(d, Y)) == ["pitch1", "pitch2", "ask_qual"]
    assert ids(go(d, info(employment="salaried"))) == ["ask_salary"]
    assert ids(go(d, info(salary=90000))) == ["ask_company"]
    assert ids(go(d, info(company="Infosys"))) == ["ask_loans"]
    assert ids(go(d, info(has_loan=True, lenders="Bajaj"))) == ["ask_emi"]
    assert ids(go(d, info(emi=18000))) == ["a_benefit", "a_whatsapp"]
    t = go(d, Y)
    assert ids(t) == ["a_done"] and t.end == "qualified" and t.actions[0]["template"] == "salary_slip_request"


def test_case_b_and_threshold():
    for sal, stage in ((74999, "wa_b"), (75000, "company"), (40000, "wa_b"), (150000, "company")):
        d = Dialogue(); d.open(); go(d, Y, info(employment="salaried", salary=sal)); assert d.stage == stage
    d = Dialogue(); d.open(); t = go(d, Y, info(salary=40000), Y)
    assert t.end == "link_sent"


@pytest.mark.parametrize("e", ["self_employed", "housewife", "student", "retired", "unemployed", "other"])
def test_case_c(e):
    d = Dialogue(); d.open()
    assert ids(go(d, Y, info(employment=e))) == ["c_offer"]
    assert go(d, Y).end == "form_sent"


def test_no_loan_does_not_promise_consolidation():
    d = Dialogue(); d.open()
    assert ids(go(d, Y, info(salary=90000), info(company="TCS"), info(has_loan=False))) == ["a_noloan", "a_whatsapp"]


def test_busy_and_callback():
    d = Dialogue(); d.open()
    assert ids(go(d, NLU("busy"))) == ["ask_callback"]
    t = go(d, info(when="कल सुबह 11 बजे")); assert t.end == "callback" and t.actions[0]["when"] == "कल सुबह 11 बजे"
    d = Dialogue(); d.open(); assert go(d, NLU("busy", slots={"when": "शाम 6 बजे"})).end == "callback"
    d = Dialogue(); d.open(); assert go(d, NLU("busy"), NLU("busy"), NLU("busy")).end == "callback"


def test_not_interested_and_dnc_any_stage():
    for d in (Dialogue(), at_wa_a()):
        assert go(d, NLU("not_interested")).end == "not_interested"
    d = at_wa_a(); t = go(d, NLU("dnc")); assert t.end == "do_not_call"
    d = at_wa_a(); go(d, Y); t = go(d, NLU("dnc"))  # changed their mind during our goodbye
    assert [a["type"] for a in t.actions] == ["cancel_whatsapp", "do_not_call"]


@pytest.mark.parametrize("q", [q for q in ANSWERS if q not in ("sensitive", "hurry", "lang", "distress", "slow", "rude")] + ["amount"])
def test_every_question_returns_to_flow(q):
    for d, back in ((at_wa_a(), "wa_short"),):
        t = go(d, ask(q)); assert len(t.lines) == 2 and ids(t)[1] == back and not t.end
        assert go(d, Y).end == "qualified"
    d = Dialogue(); d.open(); t = go(d, ask(q)); assert ids(t)[-1] in ("open_short", "soft_ask")


def test_answer_plus_question_moves_forward():
    d = Dialogue(); d.open(); go(d, Y)
    assert ids(go(d, ask("amount", "info", employment="self_employed"))) == ["q_amount_plan", "c_offer"]
    d = at_wa_a(); t = go(d, ask("cibil", "yes")); assert ids(t) == ["q_cibil", "a_done"] and t.end


def test_volunteered_details_are_not_asked_again():
    d = Dialogue(); d.open(); t = go(d, info(employment="salaried", salary=100000))
    assert ids(t) == ["pitch1", "pitch2", "ask_company"]


def test_salary_refused_annual_range():
    d = Dialogue(); d.open()
    assert ids(go(d, Y, info(employment="salaried"), NO)) == ["ask_salary_band"]
    assert ids(go(d, info(salary_band="above"))) == ["ask_company"]
    d = Dialogue(); d.open(); go(d, Y, info(employment="salaried"))
    assert ids(go(d, info(annual=True))) == ["ask_salary_monthly"]
    assert ids(go(d, info(range=True))) == ["ask_salary_band"]
    assert ids(go(d, NO)) == ["c_offer"]


def test_other_whatsapp_number_in_pieces():
    d = at_wa_a()
    assert ids(go(d, NLU("info", slots={"other_number": True}))) == ["ask_number"]
    assert ids(go(d, (NLU("info"), "98123"))) == ["number_more"]
    t = go(d, (NLU("info"), "45678")); assert ids(t) == ["number_check"] and "98123 45678" in d.text(t.lines[0])[1]
    t = go(d, Y); assert t.end == "qualified" and t.actions[0]["to"] == "9812345678"


def test_wrong_number_read_back_is_retaken():
    d = at_wa_a(); go(d, NO); assert d.stage == "wa_other"
    go(d, Y, (NLU("info"), "9812345678"), (NLU("no"), "नहीं")); assert d.stage == "alt_number" and d.alt == ""
    assert go(d, NO).end == "declined_whatsapp"


def test_no_whatsapp_nothing_sent():
    d = at_wa_a(); t = go(d, NO, NO); assert t.end == "declined_whatsapp" and not d.actions


def test_maybe_is_not_a_yes():
    d = at_wa_a(); assert ids(go(d, (NLU("info"), "मैं सोचकर बताता हूँ"))) == ["k_think"] and not d.actions
    assert go(d, NLU("info"), NLU("info")).end == "declined_whatsapp"


def test_unclear_three_times_ends_politely():
    d = Dialogue(); d.open(); t = go(d, *[NLU("unclear")] * 3); assert t.end == "bad_line"


def test_human_request_books_advisor():
    d = at_wa_a(); assert ids(go(d, NLU("human"))) == ["human"]
    assert go(d, info(when="कल दोपहर")).actions[0]["type"] == "advisor_callback"


def test_silence_ladder():
    d = Dialogue(); d.open(); assert ids(d.silence(1)) == ["silence1"]; assert ids(d.silence(2)) == ["open_short"]; assert d.silence(3).end == "no_response"


def test_maam():
    d = Dialogue(); d.open(); t = go(d, NLU("info", slots={"employment": "housewife", "gender": "female"}))
    assert "ma'am" in d.text(t.lines[-1])[0] and "sir" not in d.text(t.lines[-1])[0].lower()


# ---- understanding
@pytest.mark.parametrize("text,stage,intent", [
    ("हाँ जी", "opening", "yes"), ("हाँ बोलिए", "opening", "yes"), ("ok", "wa_a", "yes"), ("नहीं", "wa_a", "no"), ("जी नहीं", "wa_b", "no"),
    ("मुझे दोबारा call मत करना", "opening", "dnc"), ("don't call me again", "company", "dnc"), ("मेरा number हटा दो", "wa_a", "dnc"),
    ("85 हज़ार", "salary", "info"), ("self employed", "employment", "info"), ("OTP है 482913", "company", "question")])
def test_rules(text, stage, intent):
    r = rules(text, stage); assert r and r.intent == intent


@pytest.mark.parametrize("text,stage", [("हाँ लेकिन rate क्या है", "wa_a"), ("नहीं पता", "loans"), ("हाँ", "employment"), ("abhi call मत करो", "opening"), ("शाम को call मत करना", "opening"),
                                        ("मेरा business है 85 हज़ार आता है", "salary"), ("75 से ऊपर", "salary"), ("Hello", "opening"), ("जी", "company")])
def test_rules_leave_ambiguity_to_llm(text, stage):
    r = rules(text, stage)
    assert r is None


def test_figures_must_come_from_the_customer():
    assert "salary" not in clean({"intent": "info", "salary": 90000}, "मैं TCS में हूँ", "salary").slots
    assert clean({"intent": "info", "salary": 85000}, "85 हज़ार मिलती है", "salary").slots["salary"] == 85000
    assert clean({"intent": "info", "salary": 100000}, "12 lakh का package है", "salary").slots.get("annual")
    assert clean({"intent": "info", "salary": 80000}, "70 से 80 हज़ार", "salary").slots.get("range")
    assert clean({"intent": "hack", "q": "x"}, "", "opening").intent == "unclear"


@pytest.mark.parametrize("bad", ["आपको 8% मिलेगा", "guarantee है sir", "पाँच लाख मिल जाएगा", "{json}", "approve हो जाएगा", "", None, "a " * 40, "बारह percent", "Haan, hum loan mein madad karte hain", "जी, आपको कौन सी details चाहिए?"])
def test_guard_blocks(bad): assert guard(bad) is None
def test_guard_allows(): assert guard("जी sir, इसकी जानकारी senior loan advisor confirm कर देंगे।")


@pytest.mark.parametrize("t,v", [("85 हज़ार", 85000), ("डेढ़ लाख", 150000), ("seventy five thousand", 75000), ("एक लाख बीस हज़ार", 120000), ("करीब 60", 60000), ("one point two lakh per month", 120000), ("एक point दो पाँच लाख", 125000), ("साढ़े तीन लाख", 350000)])
def test_salary(t, v): assert N.salary(t) == (v, "")
def test_phone(): assert N.phone(N.digits("+91 98765 43210")) == "9876543210" and N.phone("1234567890") is None
def test_redact(): assert "4111" not in N.redact("card 4111 1111 1111 1111") and "ABCDE" not in N.redact("PAN ABCDE1234F") and "9876543210" in N.redact("9876543210")
def test_voice_cache_key_works_for_both_providers(monkeypatch):
    from agent import config as C; from agent.speech import Voice
    for p in ("plivo", "gemini"): monkeypatch.setattr(C, "SPEECH", p); assert len(Voice._key(None, "नमस्ते")) == 40
def test_safety_rules_overrule_the_llm():
    from agent.nlu import settle
    assert settle(NLU("not_interested"), "अब call आया तो complaint कर दूँगा", "opening").intent == "dnc"
    assert settle(NLU("dnc"), "अभी call मत करो शाम 6 बजे करना", "opening").intent == "busy"
    assert settle(NLU("unclear"), "पापा घर पर नहीं हैं", "opening").intent == "away"
    assert settle(NLU("not_interested"), "मेरा number list से निकाल दीजिए", "wa_a").intent == "dnc"
def test_emi_never_overwrites_salary():
    t = "हां, HDFC का लोन है, 22,000 EMI जाती है।"
    c = clean({"intent": "info", "salary": 22000, "salary_band": "below", "emi": 22000, "has_loan": True}, t, "loans")
    assert c.slots == {"emi": 22000, "has_loan": True}
    d = Dialogue(); d.open(); go(d, Y, info(employment="salaried", salary=90000), info(company="Infosys"))
    assert ids(go(d, c)) == ["a_benefit", "a_whatsapp"] and d.lead["salary"] == 90000
    assert "salary" not in clean({"intent": "info", "salary": 12000}, "12 हज़ार", "emi").slots
    assert clean({"intent": "info", "salary": 60000}, "वैसे मेरी salary 60 हज़ार है", "company").slots["salary"] == 60000  # a correction still counts
    assert "emi" not in clean({"intent": "info", "salary": 90000, "emi": 90000}, "90 हज़ार मिलते हैं", "salary").slots
def test_both_answers_without_the_llm():
    assert rules("मैं salaried हूं, 90,000 salary है।", "employment").slots == {"employment": "salaried", "salary": 90000}
    for t in ("salaried हूँ EMI 20000 है", "salaried हूँ 75 से ऊपर", "salary 12 लाख सालाना"): assert "salary" not in (rules(t, "employment") or NLU()).slots
def test_backchannel(): assert is_backchannel("हाँ हाँ ठीक है") and not is_backchannel("हाँ लेकिन रुको")
def test_fallback(): assert fallback("कल शाम को call करना अभी busy हूँ", "opening").intent == "busy" and fallback("CIBIL खराब होगा क्या?", "wa_b").q == "cibil"


def test_script_is_clean():
    for k in L:
        kw = dict(when="x", spoken="x", number="x", amt="x", emi="x", io="x", amt_s="x", emi_s="x", io_s="x")
        for s in ("sir", "ma'am"):
            tts, show = render(k, s, **{a: b for a, b in kw.items() if "{" + a in "".join(L[k])})
            assert "{" not in tts + show and "\u2014" not in tts + show and "\u2013" not in tts + show
        assert not any(c.isdigit() for c in L[k][0]), k  # figures are spelled out so the voice can't misread them
