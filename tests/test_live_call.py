"""What went wrong when a real person tried the agent on 22 December, and the product questions it could not answer."""
import re
import pytest
from agent import knowledge as KB, numbers as N
from agent.accent import indian, unknown
from agent.dialogue import Dialogue
from agent.nlu import NLU, Brain, clean, fallback, guard, language, rules, settle
from agent.script import E, H, L, render
from tests.test_dialogue import at_wa_a, go, ids, info, Y


def talk(d, *texts):
    """Real words through the real rules, no model."""
    t = None
    for x in texts: t = d.handle(fallback(x, d.stage), x)
    return t


def fresh(*texts):
    d = Dialogue(phone="9876543210"); d.open(); return d, talk(d, *texts) if texts else None


# ---- "dus lakh"
@pytest.mark.parametrize("big", ["दस लाख", "dus lakh", "10 lakh", "ten lakh", "das lakh"])
def test_ten_lakh_is_clarified_once_and_never_loops(big):
    d, t = fresh("हाँ", "salaried हूँ", big); assert ids(t) == ["ask_big"]
    t = talk(d, big); assert ids(t) == ["ask_company"] and d.lead["salary"] == 1_000_000


@pytest.mark.parametrize("reply,stage", [("महीने का", "company"), ("साल का", "salary"), ("हाँ monthly", "company"), ("साल का नहीं महीने का", "company"), ("पता नहीं", "company"), ("package है", "salary")])
def test_month_or_year(reply, stage):
    d, _ = fresh("हाँ", "salaried हूँ", "दस लाख"); talk(d, reply); assert d.stage == stage


def test_yearly_package_far_from_the_line_needs_no_second_question():
    d, t = fresh("हाँ", "salaried हूँ", "24 LPA"); assert ids(t) == ["ask_company"] and d.lead["salary_band"] == "above"
    d, t = fresh("हाँ", "salaried हूँ", "6 lakh साल का"); assert d.stage == "wa_b"
    assert N.salary("महीने का दस लाख") == (1_000_000, "")


@pytest.mark.parametrize("stubborn", ["पता नहीं", "CIBIL खराब होगा क्या?", "salary क्यों बताऊँ", "अभी तो बताया", "12 लाख सालाना", "दस लाख", "हम्म देखो"])
def test_no_question_is_asked_more_than_twice(stubborn):
    d, _ = fresh("हाँ", "salaried हूँ"); asked = []
    for _ in range(9):
        t = talk(d, stubborn)
        asked += [l for l in ids(t) if l.startswith(("ask_", "again_"))]
        if t.end: break
    assert max((asked.count(a) for a in asked), default=0) <= 2, asked


# ---- "why should I send my salary slip"
@pytest.mark.parametrize("t", ["मैं आपको अपनी salary slip क्यों भेजूँ", "main apni salary slip kyun bhejun", "why should I send my salary slip", "salary slip नहीं भेजूँगा", "slip का क्या करोगे"])
def test_salary_slip_objection(t):
    d = at_wa_a(); x = talk(d, t); assert ids(x)[0] == "k_why_slip" and not x.end and not x.actions
    x = talk(d, t); assert ids(x) == ["a_alt"] and d.stage == "wa_c"           # still no: offer the way without a slip
    assert talk(d, "हाँ").end == "form_sent"


def test_rude_customer_is_calmed_then_given_the_way_out():
    d, _ = fresh("हाँ"); t = talk(d, "क्या बकवास है, time waste मत करो"); assert ids(t)[0] == "rude_ok" and not t.end
    assert ids(talk(d, "दिमाग खराब मत करो"))== ["rude_two"]
    assert talk(d, "अरे पागल हो क्या").end == "not_interested"
    assert settle(NLU("abusive"), "क्या बकवास है ये", "salary").q == "rude" and settle(NLU("abusive"), "चूतिया है क्या", "salary").intent == "abusive"
    d, t = fresh("बकवास बंद करो, नहीं चाहिए"); assert t.end == "not_interested"


# ---- language
@pytest.mark.parametrize("t,want", [("Hindi mein baat karo", "hi"), ("हिंदी में बोलो", "hi"), ("English mein mat bolo", "hi"), ("अंग्रेजी में क्यों बोल रही हो", "hi"), ("why are you speaking in English, speak Hindi", "hi"), ("Hindi theek hai", "hi"),
    ("English नहीं हिंदी में बात करो", "hi"), ("english samajh nahi aati", "hi"), ("my Hindi isn't great, can we do English", "en"), ("हिंदी नहीं आती English में बोलिए", "en"), ("I only speak English", "en"), ("मेरी salary slip", None), ("Tamil में बोलो", None)])
def test_which_language(t, want): assert language(t) == want


def test_hindi_request_switches_back_and_stays():
    d, t = fresh("Can you speak in English?"); assert d.en
    t = talk(d, "yes"); assert "nine year" in d.text(t.lines[0])[0]
    t = talk(d, "हिंदी में बात करो"); said = " ".join(d.text(l)[1] for l in t.lines)
    assert not d.en and d.hi and ids(t)[:2] == ["hindi_ok", "pitch1"] and "Shukriya" in said     # and they get the pitch again, in Hindi
    talk(d, "salaried हूँ", "90 हज़ार"); assert not d.en
    d.en = True; talk(d, "मैं Infosys में काम करता हूँ", "नहीं मेरा कोई loan नहीं है"); assert not d.en  # speaks Hindi twice: follow them


def test_hindi_lines_match_the_script():
    for k in H:
        for f in ("9.99%", "12.50%", "₹75,000"): assert (f in H[k][1]) == (f in L[k][1]), k
        assert not any(c.isdigit() for c in H[k][0])


# ---- pace
def test_hurry_makes_it_short_and_fast_for_the_rest_of_the_call():
    d, t = fresh("जल्दी बताओ"); assert d.pace == "fast" and ids(t) == ["pitch_quick", "ask_employment"]
    t = talk(d, "salaried हूँ, 90 हज़ार"); assert ids(t) == ["ask_company_short"]
    t = talk(d, "TCS", "नहीं"); assert ids(t) == ["a_wa_quick"] and d.pace == "fast"
    t = talk(d, "धीरे बोलिए"); assert d.pace == "slow" and ids(t)[0] == "slow_ok"
    d = at_wa_a(); assert ids(talk(d, "short में बताओ")) == ["quick_ok", "a_wa_quick"] and d.pace == "fast"


# ---- memory
async def brain(reply):
    b = Brain(None); b.llms = [dict(name="a")]; seen = []
    async def ask(m, msgs): seen.append(msgs[1]["content"]); return reply
    b._ask = ask; return b, seen


async def test_model_sees_the_conversation():
    b, seen = await brain({"intent": "info"})
    h = [("agent", "Aapki salary kitni hai?"), ("customer", "मेरा भाई HDFC में है")]
    await b.understand("वही जो मैंने बोला था ना आपको पहले", "company", "x", {"salary": 90000}, ctx={"history": h, "lang": "hi"})
    assert "HDFC" in seen[0] and "90000" in seen[0]


async def test_i_already_told_you_is_looked_up():
    b, _ = await brain({"intent": "question", "q": "told"})
    u = await b.understand("अभी तो बताया", "salary", "x", {}, ctx={"history": [("customer", "salaried हूँ, 90 हज़ार मिलते हैं"), ("agent", "...")]})
    assert u.q == "told" and u.slots["salary"] == 90000
    d, _ = fresh("हाँ", "salaried हूँ"); assert ids(d.handle(u, "अभी तो बताया")) == ["told_ok", "ask_company"]


async def test_second_time_round_the_answer_is_fresh():
    r = "मैं समझ सकता हूँ sir, slip सिर्फ eligibility देखने के लिए है।"
    b, _ = await brain({"intent": "question", "q": "why_slip", "reply": r}); d = at_wa_a(); talk(d, "फ्रॉड तो नहीं है ये")
    u = await b.understand("फ्रॉड है क्या", "wa_a", "x", {}, ctx={"seen": {"fraud"}}); assert u.src == "a" and "सकती हूँ" in u.reply    # she never speaks as a man


# ---- the product
ASK = {"what": "ये plan क्या है?", "includes": "इसमें क्या क्या मिलता है?", "excludes": "कोई hidden charges हैं क्या?", "elig": "eligibility क्या है?", "score": "CIBIL कितना चाहिए?", "limit": "maximum कितना loan मिलेगा?", "topup": "top-up क्या होता है?",
 "prepay": "loan पहले बंद कर सकते हैं क्या?", "bounce": "EMI miss हो गई तो क्या होगा?", "after3": "तीन साल के बाद क्या होगा?", "fixed": "rate बाद में बढ़ेगा क्या?", "unused": "पैसा use नहीं किया तो interest लगेगा?", "btprocess": "balance transfer कैसे होता है?",
 "btwhich": "credit card का भी transfer हो जाएगा?", "nobajaj": "Bajaj का loan नहीं है मेरा, फिर भी मिलेगा?", "docs": "कौन से documents चाहिए?", "security": "property गिरवी रखनी पड़ेगी क्या?", "insurance": "insurance लेना ज़रूरी है क्या?", "company": "MoneyStar क्या है?",
 "next": "आगे क्या होगा?", "privacy": "मेरी details safe हैं क्या?", "use": "शादी के लिए ले सकते हैं क्या?", "biz": "business वालों के लिए भी है क्या?", "tax": "tax benefit मिलेगा क्या?", "cancel": "बाद में मना कर सकता हूँ?", "free": "advance में कुछ देना है क्या?", "emi": "दस लाख पर EMI कितनी बनेगी?"}


@pytest.mark.parametrize("k", KB.K)
def test_every_topic_is_recognised_and_answered(k):
    for st in ("wa_a", "loans", "opening"):
        assert fallback(ASK[k], st).q == k, (st, fallback(ASK[k], st))
    d = at_wa_a(); t = talk(d, ASK[k]); assert ids(t)[0] == f"k_{k}" and len(t.lines) == 2 and not t.end


def test_emi_is_worked_out_not_guessed():
    assert abs(KB.emi(500000) - 7037) < 5
    d = at_wa_a(); t = talk(d, "दस लाख पर EMI कितनी बनेगी?"); say, show = d.text(t.lines[0])
    assert "₹14,100" in show and "₹10,400" in show and "चौदह हज़ार एक सौ रुपये" in say
    assert N.say(150000) == "एक लाख पचास हज़ार रुपये" and N.say(21800, True) == "twenty one thousand eight hundred rupees"


def test_link_customers_hear_link_limits():
    d, t = fresh("हाँ", "मेरा business है", "maximum कितना loan मिलेगा?"); assert ids(t)[0] == "q_amount_link"


# ---- voice
def test_she_is_a_woman_in_every_line():
    male = re.compile(r"(ता|रहा) (हूँ|हूं)|[ूऊ][ँं]गा(?!\S)|\b(sakta|raha|karta|deta) hoon")
    for t in [x for v in (*L.values(), *H.values()) for x in v]: assert not male.search(t), t
    assert guard("मैं आपको बता रहा हूँ sir, मैं check करूँगा") == "मैं आपको बता रही हूँ sir, मैं check करूँगी"


def test_every_english_word_has_an_indian_spelling():
    kw = dict(when="", spoken="", number="", amt="", emi="", io="", amt_s="", emi_s="", io_s="")
    for k in L:
        for s in ("sir", "ma'am"):
            for m in ({}, {"en": True}, {"hi": True}): assert not unknown(render(k, s, **m, **kw)[0]), k
    assert indian("Hello sir") == "हेलो सर"


@pytest.mark.parametrize("t,st", [("महीने का।", "salary"), ("Can you speak in English?", "wa_a"), ("नहीं नहीं। , हिंदी में बात करो।", "wa_a"), ("3 साल के बाद क्या होगा?", "wa_a"), ("1000000", "salary")])
def test_these_need_no_model(t, st): assert rules(t, st)


def test_company_without_the_haan(): assert fallback("हाँ। Infosys।", "company").slots["company"].strip("।") == "Infosys"


async def test_out_of_quota_does_not_make_her_slow():
    import time
    b = Brain(None); b.llms = [dict(name="a"), dict(name="b")]; n = []
    async def ask(m, msgs):
        n.append(m["name"])
        if m["name"] == "a": raise RuntimeError("a 429: quota")
        import asyncio; await asyncio.sleep(9)
    b._ask = ask; t0 = time.perf_counter()
    u = await b.understand("अरे भाई मुझे तो ये बताओ कि rate कितना पड़ेगा मुझे इसमें", "wa_a", "x", {}); assert u.q == "amount" and time.perf_counter() - t0 < 1.8
    await b.understand("अरे भाई मुझे तो ये बताओ कि rate कितना पड़ेगा मुझे इसमें", "wa_a", "x", {}); assert n.count("a") == 1


# ---- background sound
def frames(level, seconds, f=300):
    import array, math
    n = int(16000 * seconds)
    a = array.array("h", (int(level * 1.414 * math.sin(2 * math.pi * f * i / 16000)) for i in range(n))).tobytes()
    return [a[i:i + 640] for i in range(0, len(a), 640)]


def test_background_murmur_never_reaches_the_recogniser_but_speech_does():
    from agent.speech import Gate
    g = Gate(); heard = lambda fs: sum(any(b) for f in fs for b, _ in g(f, 0.0))
    assert heard(frames(150, 3)) == 0
    said = heard(frames(1500, 1)); assert said >= 45                    # all of it, bar what is still in the 0.1 s delay
    heard(frames(0, 2))
    assert heard(frames(150, 3)) <= 2 and heard(frames(5000, .02)) == 0      # murmur again, then one key click


def test_quiet_talkers_and_word_starts_are_kept():
    from agent.speech import Gate
    g = Gate(); [g(f, 0) for f in frames(60, 2)]
    out = [b for f in frames(200, .06) + frames(500, .5) for b, _ in g(f, 0)]; assert sum(any(b) for b in out) >= 22


def test_model_cannot_invent_an_offer():
    assert guard("Our senior advisor will share the official verification link so you can check everything.", True) is None
    assert guard("I understand, so many calls come every day. You can take your time and decide only after seeing the offer.", True)


def test_yes_in_english_moves_on():
    d, _ = fresh("Sorry, can we speak in English?"); t = d.handle(NLU("yes", slots={"lang": "en"}), "Yes, go ahead"); assert ids(t)[0] == "pitch1"
    assert rules("please send it.", "wa_c").intent == "yes" and (rules("मत भेज दो", "wa_c") or NLU()).intent != "yes"


@pytest.mark.parametrize("t,q", [("ये बाद में EMI बढ़ा तो नहीं दोगे तुम लोग", "after3"), ("मतलब इसमें होगा क्या मेरा, थोड़ा समझाओ", "what"), ("वो तो सब बोलते हैं, फिर data बेच देते हैं", "privacy")])
def test_script_covers_what_the_model_got_wrong(t, q): assert fallback(t, "employment").q == q


# ---- her own echo and room chatter must not cut her off
def mic(gate, levels):
    """Feed 20 ms frames of these loudness levels; how many reach the recogniser."""
    return sum(any(b) for lv in levels for b, _ in gate(frames(lv, .02)[0], 0.0))


def test_her_own_echo_never_interrupts_her_but_the_customer_can():
    import random
    from agent.speech import Gate
    rnd, on = random.Random(4), [True]
    for echo in (80, 250, 500, 900):                                # good, average, poor and terrible echo cancelling
        g = Gate(lambda: on[0]); heard = mic(g, [max(0, rnd.gauss(echo, echo * .35)) for _ in range(900)]); assert heard == 0, (echo, heard)      # 18 s of her opening
        assert mic(g, [max(2600, echo * 3.8)] * 50) >= 35, echo      # a real person talking over her, for one second


def test_quiet_customer_is_heard_once_she_stops():
    from agent.speech import Gate
    on = [True]; g = Gate(lambda: on[0]); mic(g, [200] * 200); on[0] = False; mic(g, [60] * 30); assert mic(g, [500] * 40) >= 30


@pytest.mark.parametrize("t", ["volume कम ज्यादा क्यों हो गया? हाँ volume", "आवाज़ कट रही है", "your voice is low"])
def test_sound_complaints_get_the_line_again(t): assert rules(t, "employment").intent == "repeat"


# ---- sounding like a person
def test_voice_gets_the_same_kind_of_text_as_plivos_samples():
    """English words stay in Latin letters inside Hindi. A sentence that is all English is respelt, or the accent turns foreign."""
    from agent.accent import spoken
    assert spoken("आपका loan approve हो गया है।") == "आपका loan approve हो गया है।"
    assert spoken("Thank you sir. ये एक plan है।") == "थैंक यू सर. ये एक plan है।"
    assert spoken("Hello sir, good evening!") == "हेलो सर गुड ईवनिंग!"


def test_pauses_only_at_real_breaks():
    from agent.accent import number, spoken
    from agent.speech import Rhythm, paced
    assert spoken("मैं नेहा, MoneyStar से, बात कर रही हूँ।") == "मैं नेहा MoneyStar से बात कर रही हूँ।"
    assert spoken("अगर आपका पहले से कोई loan चल रहा है, तो हम उसे भी जोड़ सकते हैं।").count(",") == 1
    n = "sir, number है नौ आठ सात, छह पाँच चार, तीन दो एक शून्य. सही है?"
    if number(n): assert "," in spoken(n)
    word, gap = lambda sec: b"".join(frames(2300, sec * 1.5))[: int(48000 * sec) // 2 * 2], lambda sec: bytes(480 * int(sec * 100))
    added = lambda pcm: (len(paced(pcm, "x")) - len(pcm)) / 48000
    assert -.22 < added(word(.5) + gap(.3) + word(1.5)) < -.12       # too soon after the start: nearly vanishes
    assert .05 < added(word(1.5) + gap(.2) + word(1.5)) < .28        # a real break: a full, human pause
    pcm = word(1.5) + gap(.2) + word(1.5) + gap(.4) + word(1); r, live = Rhythm("x"), b""
    for i in range(0, len(pcm), 1234): live += r.feed(pcm[i:i + 1234])
    assert live + r.end() == paced(pcm, "x")                         # the same however the sound arrives


def test_voice_seed_and_speed():
    from agent import config as C
    assert C.SEED == 7 and C.PACES["slow"] < C.PACES[""] <= 1.2


def test_loud_echo_before_the_browser_settles_is_not_a_customer():
    """23 Dec, 14:59: her own "Sir, aapki" came back in the first seconds and cut her off."""
    import random
    from agent.speech import Gate
    rnd = random.Random(8); g = Gate(lambda: True)
    assert mic(g, [max(0, rnd.gauss(1100, 300)) for _ in range(120)] + [max(0, rnd.gauss(300, 90)) for _ in range(400)]) == 0
    assert mic(g, [2600] * 50) >= 35


def test_calmer_copy_of_a_line_is_used_when_there_is_one(tmp_path):
    from agent.speech import Voice
    v = Voice.__new__(Voice); v.mem, v.dir = {}, tmp_path
    k, loud = v._key("जी हाँ"), lambda a: b"".join(frames(a, .9))
    (tmp_path / f"{k}.pcm").write_bytes(loud(2300)); first = v.cached("जी हाँ")
    (tmp_path / f"{k}.calm.pcm").write_bytes(loud(1500)); v.mem = {}; assert first and v.cached("जी हाँ") and v.cached("जी हाँ") != first


async def test_live_speech_is_calmed_phrase_by_phrase():
    """A live reply gets the same calm pitch as the saved lines, nothing is lost, and the first phrase does not wait for the last."""
    import math, array, statistics
    import pytest as pt
    from agent.calm import ready
    from agent.speech import phrases
    if not ready(): pt.skip("praat-parselmouth is not installed")
    ph, tone = 0.0, array.array("h")
    for i in range(24000 * 2):                                   # a voice gliding up and down
        ph += 2 * math.pi * (240 + 70 * math.sin(i / 24000 * 5)) / 24000; tone.append(int(4000 * sum(math.sin(ph * k) / k for k in range(1, 6))))
    one, gap = tone.tobytes(), bytes(48000 * 3 // 10); taken = 0

    async def src():
        nonlocal taken
        whole = one + gap + one + gap + one
        for i in range(0, len(whole), 4800): taken = i; yield whole[i:i + 4800]
    out, first = [], None
    async for c in phrases(src()):
        first = first or taken; out.append(c)
    total = sum(map(len, out)); want = 3 * len(one) + 2 * len(gap)
    assert len(out) == 3 and first < want / 2 and abs(total - want) < 480 * 4

    def spread(pcm):
        import parselmouth, numpy as np
        f = parselmouth.Sound(np.frombuffer(pcm, "<i2").astype(float), 24000).to_pitch(.01, 120, 450).selected_array["frequency"]; f = f[f > 0]
        return statistics.pstdev([math.log2(x) for x in f])
    assert .7 < spread(out[0]) / spread(one) < .9
