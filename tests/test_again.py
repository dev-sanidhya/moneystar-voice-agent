"""Did they not hear it, or not understand it? Not heard: the very same words. Not understood: the same point, said differently."""
import asyncio
import pytest
from agent import again as A
from agent.dialogue import Dialogue
from agent.nlu import NLU, clean, fallback, rules, settle
from agent.script import render
from tests.test_call import rig  # noqa: F401
from tests.test_dialogue import Y, at_wa_a, go, ids, info
from tests.test_own_words import hybrid, live, talker, turn  # noqa: F401

NOT_HEARD = """क्या? | क्या बोला आपने? | क्या कहा? | क्या कहा आपने | क्या बोल रहे थे आप | क्या पूछा आपने | सुनाई नहीं दिया | सुनाई नहीं दे रहा
सुना नहीं मैंने | मैंने सुना नहीं | आवाज़ नहीं आई | आवाज नहीं आ रही | आपकी आवाज़ कट रही है | आवाज़ साफ नहीं है | फिर से बोलिए | फिर से बताइए
एक बार और बोलिए | एक बार फिर से बोलना | दोबारा बोलो | दुबारा बताना ज़रा | वापस बोलिए | रिपीट कीजिए | repeat please | can you repeat that
say that again | come again | pardon | sorry? | sorry, what? | what did you say | what? | I can't hear you
I didn't hear you | didn't catch that | you are breaking up | network issue है, फिर से बोलिए | शोर बहुत है, क्या बोला | ध्यान नहीं था, क्या कह रहे थे | kya bola aapne | sunai nahi diya
awaaz nahi aa rahi | phir se boliye | ek baar aur bolo | dobara bolna | kya kaha | हैलो हैलो आवाज़ नहीं आ रही | hello hello | आवाज़ आ रही है मेरी?
ज़ोर से बोलिए | thoda zor se bolo | समझ नहीं आया, आवाज़ कट रही थी | आवाज़ नहीं आई, कुछ समझ नहीं आया | मैं किसी से बात कर रहा था, फिर से बोलो | सवाल क्या था | शुरू से बोलिए, कुछ सुनाई नहीं दिया | one more time please
louder please | हैं? | जी क्या बोला? | सर फिर से एक बार | call कट गया था, फिर से बोलिए | हाँ क्या बोला | अरे क्या बोल रही थी आप | ज़रा फिर से कहना
फिर से कहिए please | मैडम एक बार फिर बोलिए | मुझे सुनाई नहीं पड़ा | कुछ सुनाई नहीं पड़ रहा | आवाज़ फट रही है | आवाज़ बहुत धीमी है | बहुत शोर है यहाँ, दोबारा बोलो | आपकी आवाज़ नहीं आ पा रही
मैं सुन नहीं पाया | सुन नहीं पाई मैं | bike पे था, क्या बोला | बीच में कट गई आवाज़ | क्या बोला समझ में नहीं आया, फिर से बोलो | rate कितना बोला आपने | कितने percent कहा | कौन सी company बोला
company का नाम फिर से बताना | percent फिर से बताओ | वो rate वाला फिर से बोलना | what was that | sorry I missed that | I missed what you said | please repeat | repeat once more
once again please | your voice is not clear | voice is breaking | I can barely hear you | could you say it again | kya bol rahe ho aap | phirse bolna | awaz nahi aa rahi
sunai nahi de raha hai | kuch suna nahi | dubara bolo na | kya bola samajh nahi aaya phir se bolo | हेलो हेलो सुन रहे हो | मेरी आवाज़ आ रही है क्या | network चला गया था, क्या बोल रहे थे | पहले वाला फिर से बोलो
last वाली line फिर से बोलिए | आख़िरी बात फिर से बोलिए | मैं ज़रा दूसरे कमरे में चला गया था, अब बताओ क्या था | पीछे हॉर्न बज रहा था, आपकी बात निकल गई | हाँ अब बोलो क्या था"""
NOT_UNDERSTOOD = """समझ नहीं आया | समझ में नहीं आया | कुछ समझ नहीं आया | मैं समझा नहीं | मतलब? | मतलब क्या है इसका | क्या मतलब | फिर से समझाइए
एक बार फिर से समझाओ | दोबारा समझा दो | आसान भाषा में बताओ | simple language में बताइए | थोड़ा detail में बताइए | ठीक से समझाइए | explain again | can you explain that
I didn't understand | I don't understand | what do you mean | what does that mean | samajh nahi aaya | matlab kya hua | phir se samjhao | आवाज़ आ रही है, पर समझ नहीं आया
सुन लिया मैंने, पर समझ नहीं आया | थोड़ा और समझाओ | example देकर समझाओ | confuse हो गया मैं | clear नहीं हुआ | समझ में नहीं आ रहा है | मुझे समझ नहीं आ रहा आप क्या कह रहे हो | मेरे समझ में नहीं आया
थोड़ा खुलकर समझाइए | अच्छे से समझाओ | ज़रा detail में समझाइए | मतलब क्या हुआ इसका | इसका क्या मतलब हुआ | मैं समझ नहीं पाया | समझ नहीं पा रहा हूँ | i didn't get what you mean
explain it in simple words | make it simple | can you elaborate | samjhao thoda | samajh me nahi aa raha | mujhe samajh nahi aaya | thoda aur samjhaiye | एक example दो
पूरा समझाओ | सुना पर समझ नहीं आया | सर के ऊपर से निकल गया | कुछ पल्ले नहीं पड़ा | इतने मुश्किल शब्दों में मत बोलो | देसी भाषा में बताओ"""
NEITHER = """समझ गया | समझ में आ गया | हाँ समझ गया, आगे बोलिए | फिर से मत बोलो | repeat मत करो | फिर से वही बात बोल रहे हो | बार बार वही बोल रहे हो | फिर से बोल रहा हूँ, नहीं चाहिए
मैंने बोला ना नहीं चाहिए | दोबारा call मत करना | कल फिर से call करना | बाद में फिर से बताना | मैं फिर से बताऊँ? | समझ नहीं आ रहा लूँ या नहीं | समझ नहीं आ रहा क्या करूँ | आपकी आवाज़ अच्छी है
अभी तो बताया | salaried हूँ | मुझे सोचने दो | English समझ नहीं आती | हाँ बोलिए | क्या rate है | क्या आप robot हो | sorry not interested
what is the rate | फिर से loan ले सकता हूँ क्या | हैलो | पैसे कट गए थे | क्या फायदा है | एक बार और EMI नहीं भर पाया तो क्या होगा | दोबारा top-up मिल जाएगा? | repeat customer हूँ मैं
मेरी wife को समझ नहीं आता | loan का मतलब कर्ज़ा ही है ना | फिर से वही सवाल | फिर से बोल रहा हूँ मुझे loan नहीं चाहिए | क्या बोलूँ मैं अब | क्या बताऊँ यार | मैंने कहा salaried हूँ | मैंने बोला था नब्बे हज़ार
कोई बात नहीं | sorry busy हूँ | sorry यार, meeting में हूँ बाद में करना | बाद में call करो आवाज़ नहीं आ रही | WhatsApp पर भेज दो, आवाज़ नहीं आ रही | मैंने इस company के बारे में कभी नहीं सुना | आवाज़ तो आ रही है आपकी | हाँ आ रही है आवाज़
sab samajh gaya | हाँ सुन रहा हूँ बोलो | मुझे नहीं समझना | समझाने की ज़रूरत नहीं है | क्या charges हैं | क्या मुझे salary slip देनी होगी | हाँ फिर बताओ आगे | और क्या बताना है
एक बार loan लिया था पहले | एक बार सोच लूँ | मुझे एक बार wife से पूछना है | दोबारा loan मिलेगा क्या | आपने बोला था EMI कम होगी, कितनी कम | EMI कम चाहिए | line पर हूँ | आपकी line बहुत अच्छी है
क्या बात है | नहीं | meaning full काम करो | मैं job करता हूँ | मेरा network marketing का business है | noise cancelling headphone बेचता हूँ | volume business है मेरा | shor machao mat
low salary है मेरी | sound engineer हूँ | salary ऊपर से है थोड़ी | मैं अभी बाहर हूँ | अब बताओ आगे क्या करना है | घर से बाहर गया था loan के लिए | कमरे का loan है"""

split = lambda s: [x.strip() for x in s.replace("\n", " | ").split("|") if x.strip()]


@pytest.mark.parametrize("t", split(NOT_HEARD))
def test_not_heard(t):
    for st in ("employment", "company", "loans", "wa_a"): assert fallback(t, st).intent == "repeat", st


@pytest.mark.parametrize("t", split(NOT_UNDERSTOOD))
def test_not_understood(t):
    u = fallback(t, "company"); assert u.intent == "question" and u.q in ("explain", "what")


@pytest.mark.parametrize("t", split(NEITHER))
def test_neither(t):
    u = fallback(t, "employment"); assert u.intent != "repeat" and u.q not in ("explain", "what"), (u.intent, u.q)


@pytest.mark.parametrize("llm,t,want", [("question", "अरे भैया यहाँ पर बहुत ज़्यादा शोर हो रहा है तो आपकी बात मुझे सुनाई नहीं दी अभी", ("repeat", None)), ("repeat", "देखिए मैडम आपने जो अभी इतना सब कुछ बोला ना वो मुझे बिल्कुल भी समझ नहीं आया", ("question", "explain")),
    ("unclear", "sorry I was talking to someone else in the room here, what did you say just now", ("repeat", None)), ("dnc", "आवाज़ नहीं आ रही और दोबारा call मत करना", ("dnc", None)), ("repeat", "हम्म", ("repeat", None)), ("yes", "हाँ जी वो मैं ज़रा दूसरे कमरे में चला गया था, अब बताओ क्या था", ("repeat", None))])
def test_the_words_overrule_the_model(llm, t, want):
    u = settle(clean({"intent": llm}, t, "company"), t, "company"); assert (u.intent, u.q) == want


# ---- what is said again
said = lambda d, t: d.handle(rules(t, d.stage) or fallback(t, d.stage), t)


def test_a_short_reply_is_said_again_whole_and_a_long_one_from_the_question():
    d = Dialogue(); d.open(); go(d, Y); first = list(d.last); assert ids(said(d, "क्या बोला?")) == ["ask_qual"]
    d.last = first; d.missed = 0; assert ids(said(d, "शुरू से बोलिए, कुछ सुनाई नहीं दिया")) == ["pitch1", "pitch2", "ask_qual"]
    d.last = first; d.missed = 0; assert ids(said(d, "आवाज़ नहीं आई")) == ["pitch1", "pitch2", "ask_qual"]
    d = at_wa_a(); d.last = [("q_time", {}), ("wa_short", {})]; assert ids(said(d, "फिर से बोलिए")) in (["q_time", "wa_short"], ["wa_short"])
    d.missed = 0; d.last = [("q_time", {}), ("wa_short", {})]; assert ids(said(d, "सवाल क्या था")) == ["wa_short"]


def test_cut_off_starts_from_the_line_they_lost():
    d = Dialogue(); d.open(); go(d, Y); d.cut = d.last[1:]; assert ids(said(d, "फिर से बोलिए")) == ["pitch2", "ask_qual"]


def test_every_line_can_be_said_again_and_nothing_else_changes():
    d = at_wa_a(); lead, stage, before = dict(d.lead), d.stage, list(d.last)
    t = said(d, "आवाज़ नहीं आई"); assert t.replay and t.lines == before and not t.actions and not t.end and d.lead == lead and d.stage == stage


def test_the_aside_is_not_the_point():
    """"One minute" ... "I'm on the line" ... "yes, what were you saying?": the question, not "I'm on the line"."""
    d = Dialogue(); d.open(); go(d, Y, info(employment="salaried")); q = list(d.last); d.handle(NLU("hold"), "एक minute रुकिए"); assert d.last == [("hold", {})]
    assert said(d, "हाँ, क्या बोल रहे थे आप").lines == q


def test_second_time_slower_third_time_the_line_is_bad():
    d = Dialogue(); d.open(); go(d, Y, info(employment="salaried")); a, b = said(d, "आवाज़ नहीं आई"), said(d, "अभी भी सुनाई नहीं दे रहा")
    assert a.lines == b.lines and not a.slow and b.slow; t = said(d, "आवाज़ कट रही है"); assert t.end == "bad_line" and t.actions[0]["type"] == "callback"


def test_third_time_without_a_sound_problem_is_explained():
    d = Dialogue(); d.open(); go(d, Y, info(employment="salaried", salary=90000)); q = list(d.last); assert said(d, "फिर से बोलिए").lines == q and said(d, "एक बार और बोलिए").lines == q
    t = said(d, "फिर से बोलो"); assert not t.replay and not t.end and ids(t) == ["again_company"]


def test_count_starts_over_once_they_answer():
    d = Dialogue(); d.open(); go(d, Y); said(d, "क्या बोला?"); said(d, "क्या बोला?"); go(d, info(employment="salaried")); t = said(d, "क्या बोला?"); assert t.replay and not t.slow and d.missed == 1


def test_answer_and_did_not_hear_in_one_breath():
    d = Dialogue(); d.open(); go(d, Y); t = "salaried हूँ, आपने क्या पूछा था"; d.handle(settle(NLU("repeat", None, {"employment": "salaried"}), t, "employment"), t); assert d.lead["employment"] == "salaried" and d.stage == "salary"


def test_which_answer_did_they_miss():
    d = Dialogue(); d.open(); go(d, Y, info(employment="salaried")); d.handle(NLU("question", "charges"), "charges क्या हैं"); d.handle(info(salary=90000), "नब्बे हज़ार")
    t = said(d, "charges कितने बोले आपने"); assert t.replay and ids(t) == ["q_charges", "ask_company"]
    t = said(d, "CIBIL का क्या बोला आपने"); assert not t.replay and ids(t)[0] == "q_cibil"      # never told them that: a normal answer


def test_not_understood_asks_the_question_in_simpler_words():
    d = Dialogue(); d.open(); go(d, Y, info(employment="salaried", salary=90000)); assert ids(said(d, "समझ नहीं आया")) == ["again_company"]
    d = Dialogue(); d.open(); go(d, Y); assert ids(said(d, "समझ नहीं आया"))[0] == "k_what"
    d = at_wa_a(); d.stage = "alt_confirm"; assert said(d, "समझ नहीं आया").lines


@pytest.mark.parametrize("t", ["क्या?", "जी?", "हाँ?", "हैलो हैलो", "फिर से बोलिए", "समझ नहीं आया", "मतलब?", "sorry?", "आवाज़ आ रही है मेरी?", "हाँ जी वो मैं ज़रा दूसरे कमरे में चला गया था, अब बताओ क्या था"])
def test_never_taken_as_consent(t):
    d = at_wa_a(); r = said(d, t); assert not r.actions and not r.end and d.stage == "wa_a"


def test_yes_i_can_hear_you_is_not_yes_send_it():
    for x in ("हाँ", "हाँ आ रही है", "जी सुन रहा हूँ", "yes"):
        d = at_wa_a(); before = list(d.last); assert ids(d.silence(1)) == ["silence1"]; t = d.handle(fallback(x, "wa_a"), x); assert t.replay and t.lines[-1] == before[-1] and not t.actions, x
        assert d.handle(NLU("yes"), "हाँ").end == "qualified"
    d = at_wa_a(); d.silence(1); assert d.handle(NLU("yes"), "हाँ भेज दो").end == "qualified"
    d = Dialogue(); d.open(); d.silence(1); assert "pitch1" in ids(d.handle(NLU("yes"), "हाँ बोलिए"))


def test_goodbye_can_be_heard_again():
    d = at_wa_a(); go(d, Y); n = len(d.actions); t = said(d, "क्या बोला?"); assert t.replay and ids(t) == ["a_done"] and t.end == "qualified" and len(d.actions) == n


def test_in_the_language_they_speak_now():
    d = Dialogue(); d.open(); go(d, Y, info(employment="salaried")); d.en = True; t = said(d, "sorry, what?"); assert t.replay and "salary" in d.text(t.lines[0])[0] and not any("\u0900" <= c <= "\u097f" for c in d.text(t.lines[0])[0])


@pytest.mark.parametrize("a,b,ok", [("charges क्या हैं", "sir charges क्या हैं", True), ("charges क्या हैं", "charges क्या हैं", True), ("charges क्या हैं", "charges ठीक से बताओ क्या हैं", False), ("charges क्या हैं", "charges क्यों हैं", False), ("rate?", "rate?", False)])
def test_same_question_word_for_word(a, b, ok): assert A.echoed(b, a) is ok


# ---- whole calls
agent = lambda c: [m for m in c.msgs if m["t"] == "agent"]


async def test_not_heard_gets_the_same_words_and_no_model(hybrid):
    f, c, t = hybrid; await turn(c, f, "हाँ बोलिए", "Flexi Overdraft"); await turn(c, f, "salaried हूँ, 90 हज़ार", "kaun si company"); a = agent(c)[-1]["text"]
    for x in ("क्या बोला आपने?", "आवाज़ नहीं आई"): await turn(c, f, x, "company"); assert agent(c)[-1]["text"] == a
    assert not t.seen; await turn(c, f, "TCS में", "Got it")


async def test_a_live_answer_is_played_again_not_written_again(hybrid):
    """The bug: a reply the model wrote was never said again, a new one was written instead"""
    from agent.server import S
    f, c, t = hybrid; t.table = {"भाई": {"intent": "question", "q": "other", "asks": "employment", "say": "सुनकर बुरा लगा sir। पहले offer आराम से देखिए, फिर तय कीजिए। आप job करते हैं?"}, "बोलिए": {"intent": "repeat", "asks": "none", "say": "मैं कह रही थी कि एक नई बात सुनिए sir।"}}
    await turn(c, f, "हाँ बोलिए", "Flexi Overdraft"); await turn(c, f, "मेरे भाई ने loan लिया था वो आज तक पछता रहा है", "बुरा लगा"); call = next(iter(c.srv.app[S]["live"]))
    whole = " ".join(m["text"] for m in c.msgs if m["t"].startswith("agent"))[-200:]; chars, n = call.live_chars, len(t.seen)
    await turn(c, f, "फिर से बोलिए", "बुरा लगा"); again = agent(c)[-1]["text"]
    assert again in whole and "job करते हैं" in again and call.live_chars == chars and len(t.seen) == n      # same words, same sound, nothing paid, no model


async def test_model_says_not_heard_in_its_own_way(hybrid):
    f, c, t = hybrid; t.table = {"खो गया": {"intent": "repeat", "asks": "none", "say": "मैं पूछ रही थी कि आपका काम कैसा है sir?"}}
    await turn(c, f, "हाँ बोलिए", "Flexi Overdraft"); await turn(c, f, "salaried हूँ", "salary"); a = agent(c)[-1]["text"]; await turn(c, f, "अरे मैं कहीं और ही खो गया था भाई", "salary"); assert agent(c)[-1]["text"] == a and len(t.seen) == 1


async def test_not_understood_twice_gets_new_words(hybrid):
    f, c, t = hybrid; t.table = {"समझ": {"intent": "question", "q": "explain", "asks": "none", "say": "जैसे तीन जेब का खर्चा एक ही जेब से जाए sir, वैसे ही तीन किस्तों की जगह एक।"}}
    await turn(c, f, "हाँ बोलिए", "Flexi Overdraft"); await turn(c, f, "समझ नहीं आया", "Aasaan bhasha"); assert not t.seen      # first the saved simple version
    await turn(c, f, "अभी भी समझ नहीं आया", "एक ही जेब"); assert "did not understand this" in t.seen[0] and "SUGGESTED CONTENT" not in t.seen[0]


async def test_blocked_explanation_falls_back_to_the_approved_answer(hybrid):
    f, c, t = hybrid; t.table = {"समझ": {"intent": "question", "q": "explain", "asks": "employment", "say": "एक लाख पर fee ₹77,000 कटेगी sir। आप job करते हैं या अपना काम?"}}
    await turn(c, f, "हाँ बोलिए", "Flexi Overdraft"); await turn(c, f, "कोई hidden charges हैं क्या?", "Seedhi baat"); n = len(c.msgs); await turn(c, f, "समझ नहीं आया", "Processing fee")
    assert "77,000" not in str(c.msgs[n:])


async def test_kya_while_she_talks_starts_the_line_again(hybrid):
    f, c, t = hybrid; await turn(c, f, "हाँ बोलिए", "Flexi Overdraft"); await f.said("salaried हूँ"); await c.agent("Okay sir"); a = agent(c)[-1]; await asyncio.sleep(1.1)      # in her first second it would count as them still talking
    await f.said("क्या?"); await c.wait(lambda m: m["t"] == "clear"); await c.wait(lambda m: m["t"] == "agent" and m["seq"] > a["seq"] and m["text"] == a["text"])


async def test_saved_line_plays_when_the_slow_one_cannot_be_made(hybrid):
    from agent.server import S
    f, c, t = hybrid; await turn(c, f, "हाँ बोलिए", "Flexi Overdraft"); await turn(c, f, "salaried हूँ", "salary"); call = next(iter(c.srv.app[S]["live"])); made = []
    async def broken(text, pace="", *a, **k):
        made.append(pace); raise RuntimeError("down"); yield b""
    call.voice.stream = broken; a = agent(c)[-1]["text"]; await turn(c, f, "आवाज़ नहीं आई", "salary"); n = c.bytes; await turn(c, f, "आवाज़ नहीं आ रही", "salary")
    assert made == ["slow"] and c.bytes > n and agent(c)[-1]["text"] == a
