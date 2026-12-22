"""Hindi / Hinglish / English number understanding for salary, EMI and phone numbers."""
from __future__ import annotations
import re

_DEV = """एक दो तीन चार पांच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस
इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस
इकतालीस बयालीस तैंतालीस चौवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ
इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्यासी अस्सी
इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पंचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे""".split()
assert len(_DEV) == 99
W = {w: i + 1 for i, w in enumerate(_DEV)}
W.update({"पाँच": 5, "छः": 6, "छे": 6, "पन्द्रह": 15, "पचत्तर": 75, "पिचहत्तर": 75, "पच्चासी": 85, "पिचासी": 85, "शून्य": 0, "ज़ीरो": 0, "जीरो": 0})
_ROM = dict(ek=1, do=2, teen=3, char=4, chaar=4, paanch=5, panch=5, chhe=6, chah=6, che=6, saat=7, aath=8, nau=9, das=10, dus=10, gyarah=11, gyara=11,
            barah=12, terah=13, chaudah=14, pandrah=15, solah=16, satrah=17, atharah=18, unnis=19, bees=20, pachis=25, pachees=25,
            tees=30, paintis=35, chalis=40, chaalis=40, paintalis=45, pachas=50, pachaas=50, pachpan=55, saath=60, painsath=65,
            sattar=70, pachhattar=75, pachattar=75, pichattar=75, assi=80, pachasi=85, pichasi=85, nabbe=90, pachanve=95, zero=0)
_EN = dict(one=1, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10, eleven=11, twelve=12, thirteen=13,
           fourteen=14, fifteen=15, sixteen=16, seventeen=17, eighteen=18, nineteen=19, twenty=20, thirty=30, forty=40, fifty=50,
           sixty=60, seventy=70, eighty=80, ninety=90)
W.update(_ROM); W.update(_EN)
_FRAC = {"डेढ़": 1.5, "डेढ": 1.5, "ढाई": 2.5, "dedh": 1.5, "dhai": 2.5}
_HALF = {"साढ़े", "साढे", "sadhe", "saadhe", "saade"}
_UNIT = {"हज़ार": 1e3, "हजार": 1e3, "hazar": 1e3, "hazaar": 1e3, "thousand": 1e3, "k": 1e3, "लाख": 1e5, "lakh": 1e5, "lakhs": 1e5,
         "lac": 1e5, "करोड़": 1e7, "crore": 1e7, "सौ": 100, "sau": 100, "hundred": 100}
ANNUAL = re.compile(r"\b(lpa|ctc|annual(ly)?|per year|yearly|per annum|saal(ana)?)\b|सालाना|साल का|साल की|साल में|पैकेज|\bpackage\b", re.I)

MONTHLY = re.compile(r"\b(monthly|month|per month|mahine?|maheene?|mahina|har mah\w*|in.?hand)\b|महीन|मंथली|महिन|हर माह", re.I)
NOT_ANNUAL = re.compile(r"(साल|saal|annual\w*|yearly|package|पैकेज)\S*( का| की| ka| ki)? (नहीं|nahi|not)|not (annual|yearly|per year)", re.I)


def norm(t: str) -> str:
    """Lower-case, one form for nukta letters, no punctuation (keeps digits joined: 85,000 -> 85000)."""
    import unicodedata
    t = unicodedata.normalize("NFC", (t or "").lower())
    for a, b in (("ड़", "ड़"), ("ढ़", "ढ़"), ("ज़", "ज़"), ("फ़", "फ़")):
        t = t.replace(a, b)
    t = re.sub(r"(?<=\d),(?=\d)", "", t)
    t = re.sub(r"(\d)(k|lakh|lac|हज़ार|हजार|लाख)\b", r"\1 \2", t)
    t = re.sub(r"[?!।,;:\"'“”()₹|/]|\.(?!\d)", " ", t)
    return re.sub(r"\s+", " ", t).strip()


_W = {norm(k): v for k, v in W.items()}
_F = {norm(k): v for k, v in _FRAC.items()}
_H = {norm(k) for k in _HALF}
_U = {norm(k): v for k, v in _UNIT.items()}


def _points(toks: list[str]) -> list[str]:
    """'one point two lakh' -> '1.2 lakh'."""
    val = lambda w: w if w.isdigit() else str(_W[w]) if w in _W else None
    out, i = [], 0
    while i < len(toks):
        a = val(toks[i])
        if a and i + 2 < len(toks) and toks[i + 1] in ("point", "पॉइंट", "प्वाइंट", "दशमलव") and val(toks[i + 2]):
            dec, i = val(toks[i + 2]), i + 3
            while i < len(toks) and val(toks[i]) and len(val(toks[i])) == 1: dec += val(toks[i]); i += 1
            out.append(f"{a}.{dec}")
        else:
            out.append(toks[i]); i += 1
    return out


def amounts(text: str) -> list[int]:
    """Every rupee-like amount, units applied. Bare small numbers are returned as they are."""
    toks = _points(norm(text).replace("-", " ").split())
    out, total, cur, half, has = [], 0.0, None, False, False

    def close():
        nonlocal total, cur, half, has
        if has:
            small = cur if cur and total and total % 1e5 == 0 and 5 <= cur < 100 else 0     # "ek lakh bees" is 1,20,000, not 1,00,020
            out.append(int(round(total + (cur or 0) + small * 999)))
        total, cur, half, has = 0.0, None, False, False

    for i, w in enumerate(toks):
        nxt = toks[i + 1] if i + 1 < len(toks) else ""
        if re.fullmatch(r"\d+(\.\d+)?", w):
            if cur is not None:
                close()
            cur, has = float(w), True
        elif w in _H:
            half = True
            continue
        elif w in _F:
            cur, has = _F[w], True
        elif w in _W:
            v = _W[w]
            # "do", "one", "saath" are everyday words: only a number next to a unit or another number
            if w in ("do", "दो", "one", "एक", "ek", "saath", "teen", "nau") and nxt not in _U and cur is None and not half:
                continue
            if cur is not None and cur in (20, 30, 40, 50, 60, 70, 80, 90) and v < 10 and w in _EN:
                cur += v
            else:
                if cur is not None:
                    close()
                cur = v
            has = True
        elif w in _U and has:
            u = _U[w]
            base = (cur if cur is not None else 1) + (0.5 if half else 0)
            if total and total % (u * 10) and u >= total:
                total = total * u
            else:
                total += base * u
            cur, half = None, False
            continue
        elif w in ("point",) and cur is not None:
            continue
        else:
            close()
            continue
        if half and cur is not None and nxt not in _U:
            cur += 0.5
            half = False
    close()
    return out


def salary(text: str) -> tuple[int | None, str]:
    """(figure, note). note: '' it is monthly; 'annual' per year; 'big' could be either; 'range' straddles; 'none'."""
    vals = [v for v in amounts(text) if v >= 5]
    if not vals:
        return None, "none"
    fixed = [v * 1000 if 5 <= v < 1000 else v for v in vals]
    big = [v for v in fixed if 3000 <= v <= 10_000_000]
    if not big:
        return None, "none"
    monthly = MONTHLY.search(text) and (not ANNUAL.search(text) or NOT_ANNUAL.search(text))
    if not monthly and ANNUAL.search(text): return next((int(v * 1e5) for v in vals if v < 200), max(big)), "annual"      # "12 LPA"
    if not monthly and max(big) >= 1_000_000: return max(big), "big"      # "dus lakh": a month or a year? ask once
    if len(big) >= 2 and re.search(r"\d\s*(-|से|se|to|या|ya|or)\s*\d", norm(text).replace(" - ", "-")):
        return (big[0], "range")
    return big[-1], ""


def say(n: int, en: bool = False) -> str:
    """7000 -> 'सात हज़ार रुपये', for figures worked out during the call."""
    n, out = int(n), []
    names = ("crore", "lakh", "thousand", "hundred") if en else ("करोड़", "लाख", "हज़ार", "सौ")

    def small(k):
        if not en: return _DEV[k - 1]
        e = {v: w for w, v in _EN.items()}
        return e[k] if k in e else f"{e[k // 10 * 10]} {e[k % 10]}"
    for u, name in zip((10**7, 10**5, 1000, 100), names):
        k, n = divmod(n, u)
        if k: out.append(f"{small(min(k, 99))} {name}")
    if n or not out: out.append(small(n) if n else ("zero" if en else "ज़ीरो"))
    return " ".join(out) + (" rupees" if en else " रुपये")


def digits(text: str) -> str:
    """Spoken digits as a string, for phone numbers. Handles 'double nine' and Hindi digit words."""
    out, rep = "", 1
    for w in norm(text).replace("-", " ").split():
        if w in ("double", "डबल"):
            rep = 2; continue
        if w in ("triple", "ट्रिपल"):
            rep = 3; continue
        if w.isdigit():
            out += w * rep if len(w) == 1 else w
        elif w in _W and _W[w] < 10:
            out += str(_W[w]) * rep
        elif w in _W:
            out += str(_W[w])
        rep = 1
    return out


def phone(d: str) -> str | None:
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    if len(d) == 11 and d.startswith("0"):
        d = d[1:]
    return d if len(d) == 10 and d[0] in "6789" else None


_DW = "(?:" + "|".join(sorted((re.escape(w) for w, v in W.items() if v < 10), key=len, reverse=True)) + r"|\d)"
_SPOKEN_SECRET = re.compile(r"(?i)((?:otp|pin|cvv|aadhaa?r|card|ओटीपी|पिन|आधार|कार्ड)(?:\W+\S+){0,3}?\W+)" + _DW + r"(?:[\s,।.-]+" + _DW + r"(?![^\s,।.-])){2,}")
_SPOKEN_LONG = re.compile(r"(?i)(?<![^\s,।.-])" + _DW + r"(?:[\s,।.-]+" + _DW + r"(?![^\s,।.-])){11,}")


def redact(text: str) -> str:
    """Hide card, Aadhaar, account numbers, OTP-like codes and PAN before anything is stored or shown."""
    t = re.sub(r"\b[A-Za-z]{5}\d{4}[A-Za-z]\b", "[PAN hidden]", text or "")
    t = re.sub(r"(?<!\d)(?:\d[ -]?){12,19}(?!\d)", "[number hidden] ", t)
    t = _SPOKEN_LONG.sub("[number hidden]", _SPOKEN_SECRET.sub(r"\1[hidden]", t))      # read out in words
    return re.sub(r"(?i)((?:otp|pin|cvv|ओटीपी|पिन)\D{0,15})\d{3,8}", r"\1[hidden]", t).strip()
