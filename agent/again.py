"""They want it again. Did they not HEAR it, or not UNDERSTAND it? Two different needs:
repeat  = did not hear: the very same words once more, never a new version.
explain = heard it, did not follow: the same point in simpler, different words."""
from __future__ import annotations
import re
from .numbers import norm

_NO = r"(?:नहीं|नही|nahi|nahin|nhi|ना\b|not)"
_AGAIN = r"(?:फिर से|फिरसे|फिर एक बार|phir se|fir se|phirse|दोबारा|दुबारा|dobara|dubara|dobaara|एक बार (?:और|फिर)|ek baar (?:aur|phir|fir)|वापस|wapas|वापिस|once again|once more)"
_SAID = r"(?:बोला|बोले|बोली|बोल रह[ेी]|कहा|कह रह[ेी]|पूछा|पूछ रह[ेी]|बताया|बता रह[ेी]|bola|bole|boli|bol rah[ei]|kaha|keh rah[ei]|kah rah[ei]|poocha|pucha|pooch rah[ei]|puch rah[ei]|bataya|bata rah[ei])"

# the sound itself failed
SOUND = re.compile("|".join((
    rf"(?:आवाज़|आवाज|awaa?j|awaa?z|voice|sound|line) (?:(?:तो|भी|ही|कुछ|साफ|साफ़|ठीक|सही|से|पूरी|बराबर|आपकी|मेरे|तक|clear|क्लियर|is|was|toh|saaf|theek|se|aapki|आ|aa|रही|rahi) )*{_NO}(?! (?:लग|lag|है क्या))",
    r"(?:आवाज़|आवाज|awaa?j|awaa?z|voice|sound|line) .{0,18}?(?:कट|टूट|फट|गूंज|गूँज|धीमी|धीमा|कम|\bkat|\btoot|dheemi|dhimi|\bkam\b|\blow\b|break|crack|unclear)",
    rf"(?:सुनाई|सुनायी|सुनने में|सुन|\bsunai|\bsunayi|\bsun) .{{0,8}}?{_NO}", rf"(?:सुना|\bsuna) {_NO}", rf"{_NO} .{{0,6}}?(?:सुना|सुनाई|सुन पा|\bsuna|\bsunai|\bsun pa)",
    r"(?:can.?t|cannot|can not|couldn.?t|could not|didn.?t|did not|don.?t|not able to|unable to|hardly|barely) (?:really |properly )?hear", r"(?:not|in) ?audible", r"(?:didn.?t|did not|couldn.?t) (?:catch|get) (?:that|you|it|what you said)",
    r"\bbreaking( up)?\b", r"(?:network|नेटवर्क|signal|सिग्नल|connection|line|लाइन) .{0,12}?(?:issue|problem|प्रॉब्लम|दिक्कत|खराब|ख़राब|kharab|weak|कमज़ोर|कमजोर|bad|poor|चला गया|chala gaya)",
    r"(?:कट|टूट|फट) (?:गई|गयी|रही|जा रही) .{0,6}(?:आवाज़|आवाज)|\bi (?:just )?missed (?:that|it|what|the last)", r"\bnois[ey]\b(?! cancel)|शोर(?! मच)|\bshor\b(?! mach)", r"(?:ज़ोर|जोर|\bzor|\bjor) (?:से|se)|\blouder\b|speak up|volume|वॉल्यूम|वाल्यूम|ऊँचा बोल|ऊंचा बोल|तेज आवाज|तेज़ आवाज़", r"(?:call|कॉल|फोन|phone) (?:बीच में )?(?:कट|cut|\bkat) (?:गया|गई|हो|gaya|gayi|ho)")), re.I)
# they were not listening for a moment
AWAY = re.compile(rf"(?:ध्यान|dhyan) {_NO}|(?:किसी|kisi|कोई|koi) .{{0,14}}?(?:बात|baat) .{{0,8}}?(?:था|थी|tha|thi)\b|(?:कमरे|बाहर|दरवाज़े|दरवाजे|gate|kamre|bahar|bahaar|उधर|इधर|दूर) .{{0,14}}?(?:गया|गई|गयी|आ गया|था|थी|gaya|gayi|tha|thi)\b.{{0,24}}(?:क्या|kya|बता|बोल|bata|bol)|(?:हॉर्न|horn|train|ट्रेन|गाना|music|बारिश|बच्चा|कुत्ता) .{{0,40}}(?:निकल|क्या|दोबारा|फिर)|i was (?:talking|speaking) to|was not (?:listening|paying)|wasn.?t (?:listening|paying)", re.I)
# is the line working at all?
CHECK = re.compile(r"(?:मेरी|meri) (?:आवाज़|आवाज|awaa?z|awaa?j) .{0,6}(?:आ रही|aa rahi)|(?:आवाज़|आवाज|awaa?z|awaa?j) (?:आ रही|aa rahi) (?:है|hai) (?:मेरी|meri|क्या|kya|आपको|aapko)|(?:सुन|\bsun) (?:रहे|रही|rahe|rahi|पा रहे|pa rahe) (?:हो|हैं|ho|hain)( क्या| kya| ना| na)?$|can you hear me|are you there|am i audible", re.I)
HEARD = re.compile(rf"(?:आवाज़|आवाज|awaa?z|awaa?j) (?:तो |toh |to |ठीक |साफ |saaf |बराबर )?(?:आ रही|aa rahi|साफ|saaf|ठीक|theek|clear) (?:है|hai)(?! (?:मेरी|meri|क्या|kya))|(?:सुन लिया|sun liya|सुना मैंने|मैंने सुना|maine suna|सुन रहा हूँ|सुन रही हूँ|सुनाई (?:तो )?(?:दिया|दे रहा है)|sunai (?:toh )?(?:diya|de raha hai))(?! {_NO})|(?:i heard|i can hear|heard you)", re.I)
HEARSAY = re.compile(r"बारे में|baare (?:में|mein|me)|नाम|\bnaam\b|कभी|\bkabhi\b|पहले|\bpehle\b|ऐसा|\baisa\b|heard of|hear about|hear from", re.I)      # "never heard of this company"

SAY_AGAIN = re.compile(rf"{_AGAIN}(?: से| se)? .{{0,14}}?(?:बोल|बता|कह|सुना|\bbol|\bbata|\bkah|\bkeh|\bsuna|say|tell|repeat)|(?:बोल|बता|कह|\bbol|\bbata)\S*(?: \S+)? {_AGAIN}|\brepeat\b(?! (?:customer|loan|order|borrower))|रिपीट|(?:say|tell me) (?:that|it|this) again|come again|कम अगेन|(?:one|1) more time|\bonce more\b|\bpardon\b|पार्डन", re.I)
WHAT_SAID = re.compile(rf"(?:क्या|kya) (?:अभी |abhi |आप |aap |आपने |aapne )?{_SAID}|{_SAID} (?:क्या|kya)(?: था| tha| थे)?$|what (?:did|were|are|was) (?:you|that|u)(?: just)?(?: say| saying| said| asking| ask)|what was (?:that|the question)|what.?s that$|(?:बता|बोल|\bbata|\bbol)\S* (?:तो |ना |to )?(?:क्या|kya) (?:था|थी|बात थी|tha|thi)|(?:सवाल|question|\bsawal|\bsawaal) (?:क्या|kya)|(?:क्या|kya|what was the) (?:सवाल|question)", re.I)
DETAIL = re.compile(rf"(?:कितना|कितनी|कितने|कौन सा|कौन सी|कौनसा|किस|\bkitn[aei]|\bkaun s[ai]|\bkis\b) .{{0,22}}?(?:बोला|बोले|कहा|बताया|\bbola|\bbole|\bkaha|\bbataya)(?: था| थे| tha)?(?: आपने| aapne| तुमने)?$|(?:how much|which|what) .{{0,24}}did you (?:say|tell)", re.I)
ONLY = {norm(x) for x in ("क्या", "kya", "what", "व्हाट", "वॉट", "हैं", "हें", "sorry", "सॉरी", "sorry what", "sorry क्या", "huh", "excuse me", "एक्सक्यूज मी", "फिर से", "phir se", "फिर से एक बार", "एक बार फिर से", "एक बार और", "एक बार फिर", "ek baar aur", "ek baar phir", "ek baar phir se", "dobara", "दोबारा", "दुबारा", "again", "once again", "again please")}
_FILL = {norm(x) for x in "sir सर madam mam maam मैडम मैम जी ji please प्लीज हाँ हां haan अरे are यार yaar ज़रा जरा zara हेलो हैलो hello अच्छा achha मैंने".split()}
_HELLO = {"hello", "हेलो", "हैलो", "हलो", "helo", "alo", "अलो"}
MINE = re.compile(rf"(?:मैंने|मैने|maine|उसने|उन्होंने|usne|unhone) .{{0,10}}{_SAID}|{_AGAIN} .{{0,8}}(?:बोल|बता|कह|\bbol|\bbata|\bkah|\bkeh)(?:ऊँ|ऊं|ूँ|ूं|ता|ती|oon|aun|ta|ti| रहा हूँ| रही हूँ| रहा हूं| रही हूं| raha h| rahi h| देता| देती| दूँ| दूं| dun)", re.I)      # "shall I tell you again?", "I'm telling you again"
STOP = re.compile(rf"(?:{_AGAIN}|repeat|रिपीट|\bagain\b) .{{0,14}}?(?:मत|\bmat\b|{_NO})|(?:don.?t|do not|stop) (?:repeat|say)|(?:मत|\bmat\b) (?:बोल|दोहरा|repeat|समझा)|(?:वही|\bwahi\b|same) .{{0,16}}(?:बोल|बता|bol|bata|line|thing|बात)|बार बार|baar baar|बोल रहे (?:हो|हैं) {_AGAIN}|{_AGAIN} (?:बोल|bol) (?:रहे|रही|rahe|rahi) (?:हो|हैं|ho|hain)", re.I)

FOLLOW = re.compile("|".join((
    rf"(?:समझ|\bsamajh|\bsamaj) (?:में |मे |mein |me |ही |कुछ )*{_NO}", rf"{_NO} (?:समझ|\bsamajh)(?!ना|na\b)", rf"(?:समझा|समझी|\bsamjha|\bsamjhi) {_NO}",
    r"समझा(?:ओ|ओगे|इए|इये|इएगा| दो| दीजिए| दीजिये| दोगे| सकते| सकती|ना)|\bsamjha ?(?:o\b|iye|do\b|dijiye|na\b|sakte)|\bsamjhao", r"(?:don.?t|didn.?t|do not|did not|can.?t|cannot|couldn.?t|not) (?:really |quite )?(?:understand|understood|understanding|follow|following|getting)",
    r"\bexplain|\belaborate|एक्सप्लेन", r"(?:आसान|सरल|सीधी|सिंपल|simple|easy|\baasan|\basaan|plain) .{0,8}?(?:भाषा|शब्द|words|language|तरीके|way|terms|bhasha|shabd|में|mein)", r"\bdetails? (?:में|mein|me\b)|in (?:more )?detail|विस्तार|डिटेल में",
    r"ऊपर से (?:निकल|गया|गयी|जा रह)|upar se (?:nikal|gaya)|(?:पल्ले|palle|दिमाग में|dimag me) .{0,6}?(?:नहीं|nahi)|(?:मुश्किल|कठिन|भारी|mushkil|difficult|hard|big) (?:शब्द|भाषा|हिंदी|english|words?|shabd|language)|(?:देसी|desi) (?:तरीके|भाषा|में|way|language|tarike)|घुमा(?: ?फिरा)? ?(?:के|कर)",
    r"what (?:do|does|did) (?:you|that|this|it) mean|\bmeaning\b(?! ?full)|get what you(?:.re| are)? (?:mean|say)", r"^(?:मतलब|matlab)(?: (?:क्या|kya|समझ).{0,14})?$|^(?:क्या|kya) (?:मतलब|matlab)(?: (?:है|हुआ|hai|hua).{0,8})?$|(?:इसका|उसका|iska|uska) (?:क्या |kya )?(?:मतलब|matlab)|(?:मतलब|matlab) (?:क्या|kya) (?:है|हुआ|hai|hua)", r"confus|कन्फ्यूज|कंफ्यूज", rf"\bclear {_NO} (?:हुआ|हुई|hua|है|hai)|क्लियर {_NO}", r"(?:example|उदाहरण|एग्जांपल|udaharan) .{0,8}(?:दे|दो|से|de|do|se)|(?:with|give) (?:me )?an example|make it simple")), re.I)
HARD = re.compile(r"(?:मुश्किल|कठिन|भारी|mushkil|difficult|hard|big) (?:शब्द|भाषा|हिंदी|english|words?|shabd|language)", re.I)
UNDECIDED = re.compile(r"(?:लूँ|लूं|करूँ|करूं|जाऊँ|जाऊं|चुकाऊँ|चुकाऊं|\bloon\b|\blun\b|\bkaroon|\bkarun)|या नहीं|ya nahi|(?:आपको|तुम्हें|तुमको|aapko|tumhe|tumko) (?:क्या|kya)? ?(?:मतलब|matlab)|(?:ज़रूरत|जरूरत|zaroorat|zarurat|need) .{0,6}(?:नहीं|nahi)|no need", re.I)
WORDS_AGAIN = re.compile(rf"{_AGAIN}(?: से| se)? .{{0,8}}?(?:बोल|कह|\bbol|\bkah|\bkeh|say|repeat)|\brepeat\b|say (?:that|it) again|रिपीट", re.I)

ALL = re.compile(r"शुरू से|शुरु से|shuru se|पूरा|पूरी|\bpoora|\bpura|कुछ (?:भी )?(?:\S+ )?(?:नहीं|नही) |कुछ (?:भी )?(?:सुनाई|सुना|समझ)|kuch (?:bhi )?(?:nahi|suna)|from the (?:start|beginning|top)|everything|anything|सब कुछ|सारा", re.I)
QUESTION = re.compile(r"सवाल|\bsawaa?l|question|पूछा|पूछ रह|poocha|pucha|pooch rah|puch rah|\bask", re.I)
HERE = {norm(x) for x in "हाँ हां जी ji haan han yes yeah हा ha आ aa रही rahi है hai सुन sun सुनाई sunai दे de रहा raha हूँ हूं hoon hu दिया diya sir सर madam मैडम mam मैम hello हेलो हैलो i can hear you i'm here am आवाज़ आवाज awaaz clear साफ saaf ठीक theek बिल्कुल bilkul तो to toh बोलिए बोलिये बोलो बताइए बताइये बताओ boliye bolo bataiye batao आपकी aapki नहीं नही nahi no".split()}


def bare(t: str) -> str: return " ".join(x for x in norm(t).split() if x not in _FILL)


def sound(text: str) -> bool:
    """The line or the noise is to blame, not the words"""
    t = norm(text); w = t.split()
    return bool(SOUND.search(t) or CHECK.search(t)) and not HEARD.search(t) or len(w) > 1 and all(x in _HELLO for x in w)


def kind(text: str) -> str | None:
    """repeat, explain or None. The caller has already ruled out anger, refusal and "call later"."""
    t = norm(text); w = t.split()
    if not w: return None
    heard = HEARD.search(t)
    if len(w) > 1 and all(x in _HELLO for x in w): return "repeat"
    if len(w) == 1 and w[0] in _HELLO | {"जी", "ji", "हाँ", "हां", "haan"} and text.strip().endswith("?"): return "repeat"      # "ji?" is "sorry?", and must never pass for a yes
    follow = FOLLOW.search(t) and not UNDECIDED.search(t)
    if follow and HARD.search(t): return "explain"              # "don't use such difficult words" is not "stop repeating"
    if STOP.search(t): return None
    if not heard:
        if (SOUND.search(t) or AWAY.search(t)) and not HEARSAY.search(t) or CHECK.search(t): return "repeat"
    if follow: return "repeat" if WORDS_AGAIN.search(t) and not heard and not re.search(r"समझा(?!\s*(?:नहीं|नही))|\bsamjha(?! nahi)|explain", t, re.I) else "explain"      # "samajh nahi aaya, phir se boliye": the words again
    if MINE.search(t) or UNDECIDED.search(t): return None
    if bare(text) in ONLY or not bare(text) and "sorry" in w: return "repeat"
    if DETAIL.search(t) or SAY_AGAIN.search(t) or WHAT_SAID.search(t): return "repeat"
    return None


def here(text: str) -> bool:
    """An answer to "can you hear me?" and nothing more"""
    w = norm(text).split()
    return 0 < len(w) <= 8 and all(x in HERE for x in w)


_SOFT = _FILL | {norm(x) for x in "तो toh to वो woh ये yeh ye है hai आप aap ना na मतलब ok okay ओके लेकिन पर but और aur so then फिर phir".split()}
_PUSH = re.compile(r"सीधा|सीधे|seedh|exact|ठीक से|theek se|properly|clearly|साफ साफ|saaf saaf|पक्का|pakka|सच|sach|फिर भी|phir bhi|जवाब|jawab|answer", re.I)


def echoed(text: str, before: str) -> bool:
    """The same question, word for word, straight after our answer: they missed the answer. New words mean they want something else."""
    a, b = ([x for x in norm(t).split() if x not in _SOFT] for t in (text, before))
    return len(a) >= 2 and a == b and not _PUSH.search(norm(text))
