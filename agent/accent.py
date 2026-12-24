"""Indian English. A Hindi voice reads Latin spelling with a foreign accent, so it is given English words in Devanagari, the way
people here say them. Only the voice sees this: the screen and the logs keep normal spelling."""
import re
from . import config as C

_T = """a अ|aadhaar आधार|able एबल|about अबाउट|above अबव|accept एक्सेप्ट|account अकाउंट|actually एक्चुअली|add ऐड|added ऐडेड|advance एडवांस|advisor एडवाइज़र|affects अफेक्ट्स|after आफ्टर|afternoon आफ्टरनून|again अगेन|against अगेंस्ट|ahead अहेड|ai ए आई|
all ऑल|along अलॉन्ग|already ऑलरेडी|alright ऑलराइट|also ऑल्सो|am ऐम|amount अमाउंट|an ऐन|and एंड|another अनदर|any एनी|anyone एनीवन|anything एनीथिंग|apologies अपॉलोजीज़|application एप्लीकेशन|apply अप्लाई|
approval अप्रूवल|approved अप्रूव्ड|approx अप्रॉक्स|approximate अप्रॉक्सिमेट|approximately अप्रॉक्सिमेटली|are आर|arrange अरेंज|as ऐज़|ask आस्क|asset ऐसेट|assistant असिस्टेंट|at ऐट|back बैक|backup बैकअप|bajaj बजाज|balance बैलेंस|
bank बैंक|banks बैंक्स|based बेस्ड|basic बेसिक|basically बेसिकली|basis बेसिस|be बी|because बिकॉज़|been बीन|before बिफोर|beginning बिगिनिंग|behalf बिहाफ|below बिलो|belongs बिलॉन्ग्स|benefit बेनिफिट|best बेस्ट|better बेटर|bills बिल्स|bother बॉदर|bounce बाउंस|bounces बाउंसेज़|bring ब्रिंग|bt बी टी|burden बर्डन|business बिज़नेस|but बट|by बाय|
ca सी ए|call कॉल|calling कॉलिंग|calls कॉल्स|can कैन|can't कांट|cannot कैनॉट|car कार|card कार्ड|change चेंज|changes चेंजेज़|charge चार्ज|charges चार्जेज़|check चेक|checked चेक्ड|checking चेकिंग|checks चेक्स|cibil सिबिल|clear क्लियर|clearly क्लियरली|close क्लोज़|closing क्लोज़िंग|closure क्लोज़र|combine कम्बाइन|come कम|comes कम्स|comfortable कम्फर्टेबल|commitment कमिटमेंट|company कंपनी|completely कम्प्लीटली|confirm कन्फर्म|consolidate कन्सॉलिडेट|convert कन्वर्ट|cost कॉस्ट|costly कॉस्टली|could कुड|course कोर्स|covers कवर्स|credit क्रेडिट|current करंट|customized कस्टमाइज़्ड|cut कट|
date डेट|day डे|days डेज़|decide डिसाइड|decides डिसाइड्स|decision डिसीज़न|delete डिलीट|department डिपार्टमेंट|depend डिपेंड|depends डिपेंड्स|deposit डिपॉज़िट|detail डीटेल|details डीटेल्स|did डिड|difference डिफरेंस|different डिफरेंट|difficult डिफिकल्ट|digit डिजिट|digits डिजिट्स|direct डायरेक्ट|directly डायरेक्टली|disbursal डिसबर्सल|disturb डिस्टर्ब|do डू|does डज़|doesn't डज़न्ट|don't डोंट|done डन|dot डॉट|down डाउन|dues ड्यूज़|
each ईच|early अर्ली|earning अर्निंग|education एजुकेशन|eight एट|eighty एटी|either आइदर|eligibility एलिजिबिलिटी|else एल्स|emi ई एम आई|emis ई एम आईज़|end एंड|english इंग्लिश|enter एंटर|even ईवन|evening ईवनिंग|ever एवर|every एवरी|everything एवरीथिंग|exact एग्ज़ैक्ट|exactly एग्ज़ैक्टली|expect एक्सपेक्ट|explain एक्सप्लेन|extra एक्स्ट्रा|
facility फैसिलिटी|fair फेयर|family फैमिली|fee फी|fees फीस|few फ्यू|fifteen फिफ्टीन|fifty फिफ्टी|figure फिगर|fill फिल|final फाइनल|finally फाइनली|finance फाइनेंस|find फाइंड|fine फाइन|finserv फिनसर्व|first फर्स्ट|five फाइव|fixed फिक्स्ड|flexi फ्लेक्सी|flexible फ्लेक्सिबल|follow फॉलो|for फॉर|form फॉर्म|format फॉर्मेट|forty फोर्टी|four फोर|free फ्री|fresh फ्रेश|from फ्रॉम|fully फुली|fund फंड|
get गेट|gets गेट्स|give गिव|gives गिव्स|go गो|goes गोज़|going गोइंग|gold गोल्ड|good गुड|got गॉट|great ग्रेट|guarantee गारंटी|guarantor गारंटर|happy हैप्पी|has हैज़|have हैव|having हैविंग|hear हियर|hello हेलो|help हेल्प|here हियर|high हाई|high-interest हाई इंटरेस्ट|hindi हिंदी|home होम|how हाउ|hundred हंड्रेड|hurt हर्ट|i आई|i'll आई विल|i'm आई ऐम|if इफ|illegal इल्लीगल|impact इम्पैक्ट|in इन|in-hand इन हैंड|inconvenience इनकन्वीनियंस|inquiry इन्क्वायरी|instant इंस्टेंट|insurance इंश्योरेंस|interest इंटरेस्ट|into इंटू|irritating इरिटेटिंग|is इज़|issue इशू|it इट|its इट्स|itself इटसेल्फ|
job जॉब|just जस्ट|keep कीप|know नो|lakh लाख|last लास्ट|late लेट|later लेटर|latest लेटेस्ट|leave लीव|lender लेंडर|let लेट|letter लेटर|light लाइट|like लाइक|limit लिमिट|line लाइन|link लिंक|list लिस्ट|loan लोन|loans लोन्स|log लॉग|login लॉगिन|longer लॉन्गर|lot लॉट|low लो|lower लोअर|mainly मेनली|make मेक|manage मैनेज|mark मार्क|marked मार्क्ड|market मार्केट|may मे|me मी|mean मीन|means मीन्स|medical मेडिकल|message मैसेज|minute मिनट|minutes मिनट्स|moment मोमेंट|money मनी|moneystar मनीस्टार|moneystar's मनीस्टार्स|month मंथ|monthly मंथली|months मंथ्स|more मोर|morning मॉर्निंग|moved मूव्ड|much मच|multiple मल्टीपल|my माय|myself मायसेल्फ|
name नेम|need नीड|needs नीड्स|negative नेगेटिव|neha नेहा|neither नाइदर|net नेट|never नेवर|new न्यू|next नेक्स्ट|nice नाइस|nine नाइन|ninety नाइंटी|no नो|noc एन ओ सी|normal नॉर्मल|not नॉट|note नोट|noted नोटेड|now नाउ|number नंबर|numbers नंबर्स|od ओ डी|of ऑफ|off ऑफ|offer ऑफर|offers ऑफर्स|oh ओह|okay ओके|old ओल्ड|on ऑन|once वन्स|one वन|online ऑनलाइन|only ओनली|option ऑप्शन|optional ऑप्शनल|options ऑप्शन्स|or ऑर|other अदर|otherwise अदरवाइज़|otp ओ टी पी|our आवर|out आउट|outflow आउटफ्लो|over ओवर|overdraft ओवरड्राफ्ट|overdue ओवरड्यू|owners ओनर्स|own ओन|
package पैकेज|paid पेड|pan पैन|part पार्ट|partner पार्टनर|pass पास|password पासवर्ड|pay पे|paying पेइंग|payment पेमेंट|pays पेज़|people पीपल|per पर|percent परसेंट|personal पर्सनल|phone फोन|pin पिन|place प्लेस|plan प्लैन|please प्लीज़|pledge प्लेज|point पॉइंट|pre-qualified प्री क्वालिफाइड|pressure प्रेशर|principal प्रिंसिपल|problem प्रॉब्लम|proceed प्रोसीड|process प्रोसेस|processing प्रोसेसिंग|profile प्रोफाइल|property प्रॉपर्टी|put पुट|question क्वेश्चन|quick क्विक|quickly क्विकली|rate रेट|reaches रीचेज़|read रीड|reason रीज़न|record रिकॉर्ड|reduce रिड्यूस|regular रेगुलर|reject रिजेक्ट|rejected रिजेक्टेड|remove रिमूव|removed रिमूव्ड|repairs रिपेयर्स|request रिक्वेस्ट|rest रेस्ट|right राइट|rough रफ|running रनिंग|rupees रुपीज़|
safe सेफ|said सेड|salaried सैलरीड|salaries सैलरीज़|salary सैलरी|same सेम|save सेव|say से|score स्कोर|screen स्क्रीन|second सेकंड|see सी|seeing सीइंग|seems सीम्स|seen सीन|self-employed सेल्फ एम्प्लॉयड|send सेंड|sending सेंडिंग|senior सीनियर|separate सेपरेट|service सर्विस|seven सेवन|seventy सेवेंटी|shall शैल|share शेयर|short शॉर्ट|should शुड|show शो|simple सिंपल|single सिंगल|sir सर|six सिक्स|sixty सिक्सटी|slip स्लिप|slowly स्लोली|so सो|soft सॉफ्ट|sorry सॉरी|speak स्पीक|special स्पेशल|start स्टार्ट|starting स्टार्टिंग|starts स्टार्ट्स|statement स्टेटमेंट|steps स्टेप्स|still स्टिल|stop स्टॉप|straight स्ट्रेट|suits सूट्स|sure श्योर|system सिस्टम|take टेक|taken टेकन|takes टेक्स|taking टेकिंग|talk टॉक|talking टॉकिंग|tax टैक्स|tell टेल|tells टेल्स|ten टेन|tenure टेन्योर|terms टर्म्स|thank थैंक|thanks थैंक्स|that दैट|that's दैट्स|the द|their देयर|them देम|then देन|there देयर|they दे|thing थिंग|things थिंग्स|think थिंक|thirty थर्टी|this दिस|thousand थाउज़ेंड|three थ्री|through थ्रू|time टाइम|times टाइम्स|to टू|today टुडे|together टुगेदर|told टोल्ड|tomorrow टुमॉरो|too टू|top-up टॉप अप|total टोटल|track ट्रैक|transactions ट्रांज़ैक्शन्स|transfer ट्रांसफर|trouble ट्रबल|try ट्राई|twelve ट्वेल्व|twenty ट्वेंटी|two टू|
understand अंडरस्टैंड|unsecured अनसिक्योर्ड|until अंटिल|up अप|us अस|use यूज़|used यूज़्ड|usually यूज़ुअली|verify वेरिफाई|very वेरी|want वॉन्ट|waste वेस्ट|we वी|website वेबसाइट|wedding वेडिंग|well वेल|were वर|what वॉट|whatsapp व्हाट्सऐप|when वेन|where वेयर|which विच|who हू|why वाय|will विल|with विद|without विदाउट|won't वोंट|words वर्ड्स|work वर्क|working वर्किंग|works वर्क्स|worry वरी|would वुड|written रिटन|wrong रॉन्ग|year ईयर|yearly ईयरली|years ईयर्स|yes येस|you यू|you'll यू विल|you're यू आर|your योर|yours योर्स|yourself योरसेल्फ|zero ज़ीरो|
bajaj's बजाज्स|monday मंडे|tuesday ट्यूज़डे|wednesday वेडनेसडे|thursday थर्सडे|friday फ्राइडे|saturday सैटरडे|sunday संडे|hdfc एच डी एफ सी|icici आई सी आई सी आई|sbi एस बी आई|axis एक्सिस|kotak कोटक|tcs टी सी एस|interested इंटरेस्टेड|busy बिज़ी|meeting मीटिंग|customer कस्टमर|customers कस्टमर्स|clarify क्लैरिफाई|doubt डाउट|doubts डाउट्स|trust ट्रस्ट|safety सेफ्टी|calculate कैलकुलेट|calculation कैलकुलेशन|estimate एस्टिमेट|compare कम्पेयर|manager मैनेजर|team टीम|really रियली|honestly ऑनेस्टली|totally टोटली|valid वैलिड|point-of-view पॉइंट ऑफ व्यू|document डॉक्यूमेंट|documents डॉक्यूमेंट्स|income इनकम|expenses एक्सपेंसेज़|budget बजट|future फ्यूचर|pressure-free प्रेशर फ्री|he ही|she शी|his हिज़|her हर|was वॉज़|had हैड|than दैन|some सम|part-payment पार्ट पेमेंट|including इन्क्लूडिंग|choice चॉइस|way वे|many मेनी|less लेस|hurry हरी|front फ्रंट|while वाइल|irritation इरिटेशन|matters मैटर्स|asking आस्किंग|something समथिंग|useful यूज़फुल|full फुल|getting गेटिंग|between बिटवीन"""
MAP = dict(p.strip().split(" ", 1) for p in _T.split("|"))
MAP["ma'am"] = "मैम"
_WORD = re.compile(r"[A-Za-z]+(?:['-][A-Za-z]+)*")


def indian(text: str) -> str:
    def one(m):
        w = m.group(0).lower()
        if w in MAP: return MAP[w]
        parts = re.split("-", w)
        return " ".join(MAP[p] for p in parts) if len(parts) > 1 and all(p in MAP for p in parts) else m.group(0)
    return re.sub(r"\s+", " ", _WORD.sub(one, text.replace("’", "'"))).strip()


def number(text: str) -> bool:
    """A phone number being read back. That one needs its pauses."""
    from .script import DIGITS, DIGITS_EN
    known = {*DIGITS, *DIGITS_EN}
    return sum(w in known for w in re.split(r"[\s,.]+", text)) >= 8


_TURN = {"और", "ताकि", "तो", "या", "लेकिन", "जिसमें", "क्योंकि", "and", "so", "but", "because", "which"}      # people breathe before these
_DONE = {"करके", "मिलाकर", "लेकर", "देखकर", "देकर"}                                                               # and after these


def breathe(text: str) -> str:
    """A long stretch without a stop gets one comma, at the natural place nearest its middle."""
    out = []
    for part in re.split(r"(?<=[।?!,.])\s+", text):
        w = part.split(); at = [i for i in range(4, len(w) - 3) if w[i] in _TURN or w[i - 1] in _DONE]
        if len(w) > C.BREATH_WORDS and at: i = min(at, key=lambda i: abs(i - len(w) / 2)); w[i - 1] += ","
        out.append(" ".join(w))
    return " ".join(out)


def spoken(text: str) -> str:
    """What Koyal is sent: full punctuation, because its own pauses follow it, and English words in English letters. EMI goes letter by letter, or
    its first letter melts into the word before it."""
    text = re.sub(r"\s+", " ", text).strip()
    if C.CLONED: return text                             # those are fixes for Koyal
    return text if number(text) else re.sub(r"\bEMI(?:s|'s)?\b", "E M I", breathe(text))


def unknown(text: str) -> list[str]:
    return _WORD.findall(indian(text))
