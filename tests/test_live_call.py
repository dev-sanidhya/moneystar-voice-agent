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
def test_voice_gets_full_punctuation_and_english_in_english_letters():
    from agent.accent import spoken
    for x in ("आपका loan approve हो गया है।", "Thank you sir. ये एक plan है।", "Hello sir, good evening!", "मैं नेहा बोल रही हूँ, MoneyStar से, Bajaj Finserv की तरफ़ से।"): assert spoken(x) == x
    assert spoken("आपकी monthly EMI कम होगी।") == "आपकी monthly E M I कम होगी।" and "E M I" in spoken("दो EMIs हैं")


def test_long_stretches_get_one_breath_at_a_natural_place():
    from agent.accent import spoken
    assert "करके, आपकी" in spoken("Actually मैंने आपके running loans को consolidate करके आपकी monthly किस्त कम करने के लिए call किया है।")
    assert ", और" in spoken("आपकी salary slip मिलते ही हमारे advisor देख लेंगे और आपको exact rate आज ही बता देंगे।")
    assert "," not in spoken("आप job करते हैं और अपना काम भी?")


@pytest.mark.parametrize("line", ["open", "q_who"])
def test_she_stops_after_her_name(line): assert "नेहा बोल रही हूँ, MoneyStar से, Bajaj" in render(line, "sir")[0]


def test_voice_seed_and_speed():
    from agent import config as C
    assert C.SEED == 2 and C.PACES["slow"] < C.PACES[""] <= 1.2


def koyal(*parts):
    """What Koyal sends: sound, and the time of every character. parts: (word, seconds of sound, seconds of silence after it)"""
    import math, array
    pcm, chars, at, ph = b"", [], 0.0, 0.0
    for w, sec, quiet in parts:
        if chars: chars.append((" ", int(at * 1000), 0))
        chars += [(c, int(at * 1000), int(sec * 1000) if i == len(w) - 1 else 0) for i, c in enumerate(w)]; a = array.array("h")
        for i in range(int(24000 * sec)):
            ph += 2 * math.pi * (260 + 60 * math.sin(i / 24000 * 9)) / 24000; a.append(int(3500 * sum(math.sin(ph * k) / k for k in range(1, 6))))
        pcm += a.tobytes() + bytes(int(24000 * quiet) * 2); at = len(pcm) / 48000
    return pcm, chars


SAID = [("अच्छा", .4, .0), ("sir,", .4, .3), ("आपका", .5, .22), ("loan", .5, 0.), ("है।", .5, .2), ("Rate", .5, .0), ("कम", .6, .0), ("होगा।", .6, .3)]


def quiet_spots(pcm):
    import array
    a = array.array("h", pcm); m = [max(map(abs, a[i:i + 240])) < 200 for i in range(0, len(a) - 240, 240)]; out, n = [], 0
    for x in m + [False]:
        if x: n += 1
        else:
            if n >= 5: out.append(n / 100)
            n = 0
    return out


def test_pauses_follow_the_punctuation_not_the_silence():
    from agent.shape import ready
    from agent.speech import Line
    if not ready(): pytest.skip("praat-parselmouth is not installed")
    pcm, chars = koyal(*SAID); x = Line("x"); out = b"".join(x.feed(pcm, chars) + [x.end()]); q = quiet_spots(out)
    assert any(.4 < v < .68 for v in q)                              # a full stop: 0.2 s from Koyal becomes a real stop
    assert len([v for v in q if v > .17]) == 2                       # sir, and the full stop. The stray 0.22 s after a plain word is closed


def test_fresh_replies_sound_exactly_like_saved_lines():
    """The same steps whether the sound comes at once (saved lines) or in small pieces (a fresh reply), and the first sentence does not wait for the last."""
    from agent.speech import Line
    pcm, chars = koyal(*SAID); a = Line("x"); whole = b"".join(a.feed(pcm, chars) + [a.end()])
    b, out, first = Line("x"), [], None
    for i in range(0, len(pcm), 4800):
        at = i / 48; got = b.feed(pcm[i:i + 4800], [c for c in chars if at <= c[1] < at + 100])
        if got and first is None: first = i / len(pcm)
        out += got
    out.append(b.end()); assert b"".join(out) == whole and first < .8


async def test_every_line_goes_through_the_same_path(tmp_path, monkeypatch):
    """Saved and fresh speech for a sentence nobody recorded: byte for byte the same."""
    from agent import config as C
    from agent.speech import Voice
    pcm, chars = koyal(*SAID); monkeypatch.setattr(C, "SPEECH", "plivo")
    async def fake(self, text, pace):
        for i in range(0, len(pcm), 9600): yield pcm[i:i + 9600], []
        yield b"", chars
    monkeypatch.setattr(Voice, "_koyal", fake)
    v = Voice.__new__(Voice); v.mem, v.dir, v.idle = {}, tmp_path, []
    fresh_ = b"".join([c async for c in v.stream("कोई भी नई बात।")]); assert v.cached("कोई भी नई बात।") is None
    assert await v.make("कोई भी नई बात।") == fresh_ == v.cached("कोई भी नई बात।") and len(list(tmp_path.iterdir())) == 3


def test_she_is_calmer_but_not_flat():
    """A phrase that falls like Koyal's: the shared fall shrinks, but plenty of her tune is left."""
    from agent.shape import ready, shape
    if not ready(): pytest.skip("praat-parselmouth is not installed")
    import array, math, numpy as np, parselmouth
    from agent import config as C
    from agent.shape import FALL
    ph, a = 0.0, array.array("h")
    for i in range(48000):
        x = i / 48000; ph += 2 * math.pi * 265 * 2 ** ((np.interp(x, np.linspace(0, 1, 12), FALL) + math.sin(x * 25)) / 12) / 24000; a.append(int(3500 * sum(math.sin(ph * k) / k for k in range(1, 6))))
    def pitch(b):
        f = parselmouth.Sound(np.frombuffer(b, "<i2").astype(float), 24000).to_pitch(.01, 120, 450).selected_array["frequency"]; f = 12 * np.log2(f[f > 0] / C.MID_HZ); return np.percentile(f, 95) - np.percentile(f, 5), np.median(f)
    (r0, _), (r1, m1) = pitch(a.tobytes()), pitch(shape(a.tobytes())); assert .3 * r0 < r1 < .8 * r0 and abs(m1) < 1.5
    assert shape(b"") == b"" and shape(bytes(400)) == bytes(400) and len(shape(bytes(48000))) > 40000      # nothing, a click, silence


def test_loud_echo_before_the_browser_settles_is_not_a_customer():
    """23 Dec, 14:59: her own "Sir, aapki" came back in the first seconds and cut her off."""
    import random
    from agent.speech import Gate
    rnd = random.Random(8); g = Gate(lambda: True)
    assert mic(g, [max(0, rnd.gauss(1100, 300)) for _ in range(120)] + [max(0, rnd.gauss(300, 90)) for _ in range(400)]) == 0
    assert mic(g, [2600] * 50) >= 35


def test_every_reply_sits_where_the_opening_sat():
    """23 Dec: questions came back up to 3 semitones higher and brighter than the opening, so she sounded like another person after the first line."""
    from agent.shape import ready, shape
    if not ready(): pytest.skip("praat-parselmouth is not installed")
    import array, math, numpy as np, parselmouth
    def line(hz, loud, bright):
        ph, a = 0.0, array.array("h")
        for i in range(48000): ph += 2 * math.pi * hz * 2 ** (math.sin(i / 4000) / 12) / 24000; a.append(int(loud * sum(math.sin(ph * k) / k ** bright for k in range(1, 11))))
        return a.tobytes()
    def band(y): X = np.abs(np.fft.rfft(y)) ** 2; f = np.fft.rfftfreq(len(y), 1 / 24000); return 10 * np.log10(X[(f > 200) & (f < 1000)].sum() / len(y) ** 2)      # her voice itself
    def measured(b):
        y = np.frombuffer(b, "<i2").astype(float); f = parselmouth.Sound(y, 24000).to_pitch(.01, 120, 450).selected_array["frequency"]; return 12 * np.log2(np.median(f[f > 0]) / 243), band(y)
    opening, question = measured(shape(line(262, 6500, 1.6))), measured(shape(line(318, 5200, 1.3)))
    assert abs(opening[0]) < .5 and abs(opening[0] - question[0]) < .5 and abs(opening[1] - question[1]) < 2
