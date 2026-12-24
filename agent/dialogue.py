"""The call flow as a state machine. Pure logic: understanding in, script lines out. No audio, no network."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from datetime import datetime
from . import again as A, config as C, knowledge as KB, numbers as N
from .nlu import NLU, R_MAYBE, R_NOTINT, when as time_in, R_ANYLANG, R_ABUSE, R_BOT, R_DISTRESS, R_WHATIF, R_NOSEND, R_YAHI, YES_CORE, hindi_time, language, says_send, toks, unsure, HINDI_WORD, _FQ, R_DAY
from .script import DIGITS, DIGITS_EN, render


@dataclass
class Turn:
    lines: list[tuple[str, dict]] = field(default_factory=list)
    end: str | None = None                       # outcome when the call ends after these lines
    actions: list[dict] = field(default_factory=list)
    replay: bool = False                         # the same words again: never swapped for something new
    slow: bool = False                           # and a little slower: the second time they did not hear


# said around the point, not the point itself: never what "say that again" is about
ASIDE = {"hold", "unclear", "silence1", "told_ok", "quick_ok", "hindi_ok", "q_lang", "q_lang_no", "slow_ok", "rude_ok"}
REPLAY_WORDS = 80                                # an answer with its question. A reply up to this long is said again in full; the pitch is twice that
PLAN = ("open", "pitch", "a_benefit", "a_noloan", "k_benefit", "q_bt")      # "samajh nahi aaya" after these: the plan itself, simply
ANSWERS = {"diff": "q_diff", "why": "q_why", "cibil": "q_cibil", "noslip": "q_noslip", "time": "q_time", "oldemi": "q_oldemi",
           "bot": "q_bot", "who": "q_who", "fraud": "q_fraud", "source": "q_source", "charges": "q_charges", "bt": "q_bt", "lang": "q_lang",
           "guarantee": "q_guarantee", "distress": "q_distress", "sensitive": "q_sensitive", "offtopic": "q_offtopic", "hurry": "pitch_quick", "tenure": "q_tenure", "negotiate": "q_negotiate",
           "why_slip": "k_why_slip", "why_ask": "k_why_ask", "benefit": "k_benefit", "smalltalk": "small_ok", "told": "told_ok", "rude": "rude_ok", "slow": "slow_ok", "explain": "k_what",
           **{k: f"k_{k}" for k in KB.K}, "other": "q_advisor"}
# for customers on the link or form (cases B and C), the overdraft plan's limits and papers don't apply
LINK_ANSWERS = {"amount": "q_amount_link", "limit": "q_amount_link", "docs": "q_time", "next": "q_time"}
OWN_WORDS = {"other", "smalltalk"}                      # the model answers in its own words (after guard)
FACTUAL = {"amount", "diff", "charges", "tenure", "time", "sensitive", "emi", *KB.K} - {"privacy", "cancel"}   # always the approved line: it has figures
R_HURRY = dict(_FQ)["hurry"]
# in a hurry: the same facts in fewer words
SHORT = {"pitch1": "pitch_quick", "pitch2": None, "ask_qual": "ask_employment", "ask_company": "ask_company_short", "a_benefit": None, "a_noloan": None,
         "a_whatsapp": "a_wa_quick", "b_offer": "b_quick", "c_offer": "c_quick"}
AGAIN = {"opening": "again_opening", "employment": "again_employment", "company": "again_company", "loans": "again_loans", "emi": "again_emi", "wa_a": "again_wa", "wa_b": "again_wa", "wa_c": "again_wa"}
RE_ASK = {"opening": "open_short", "employment": "ask_employment", "salary": "ask_salary_monthly", "salary_band": "ask_salary_band",
          "company": "ask_company_short", "loans": "ask_loans_short", "emi": "ask_emi", "wa_a": "wa_short", "wa_b": "wa_short",
          "wa_c": "wa_short", "wa_other": "wa_other", "alt_number": "ask_number", "callback": "ask_callback_short"}
DONE = {"wa_a": ("a_done", "salary_slip_request"), "wa_b": ("b_done", "loan_application_link"), "wa_c": ("c_done", "multi_bank_form_link")}


class Dialogue:
    def __init__(self, title: str = "sir", phone: str = ""):
        self.sir = "ma'am" if title.lower().startswith(("ma", "mrs", "ms")) else "sir"
        self.phone = phone
        self.en = False                     # English, on request
        self.hi = False                     # plain Hindi, on request
        self.pace = ""                      # "", "fast" or "slow", on request
        self.pend: int | None = None        # "dus lakh": waiting to hear if it is a month or a year
        self.hindi_turns = 0
        self.asking = True                  # did her last line ask for the WhatsApp go-ahead? A "haan" to anything else is not consent
        self.said: dict[str, int] = {}      # how often each question was answered
        self.wants_wa = False
        self.pitched = False
        self.stage = "opening"
        self.lead: dict = {}
        self.misses = 0
        self.asked: dict[str, int] = {}
        self.day = ""                         # the day they named for a callback: "कल" now, "साढ़े चार" a moment later
        self.human = False
        self.wa_stage = None
        self.alt = ""
        self.point: list[tuple[str, dict]] = []     # what she last said that matters: this is what gets said again
        self.last = []
        self.topic: str | None = None               # what they asked last
        self.answered: dict[str, tuple] = {}        # the answer each question got, so a missed one can be said again
        self.missed = 0                             # how many times running they have not heard us
        self.check = False                          # she has just asked "can you hear me?"
        self.cut: list | None = None                # the lines still to come when they cut in. []: a live reply was cut
        self.ended: str | None = None
        self.actions: list[dict] = []

    # ---- helpers
    @property
    def last(self) -> list[tuple[str, dict]]: return self._last

    @last.setter
    def last(self, lines):
        self._last = lines
        if main := [l for l in lines if l[0] not in ASIDE]: self.point = main

    def text(self, line: tuple[str, dict]) -> tuple[str, str]:
        lid, kw = line
        return (kw["tts"], kw["show"]) if lid == "free" else render(lid, self.sir, self.en, self.hi, **kw)

    def known(self) -> dict:
        return {k: v for k, v in self.lead.items() if k in ("employment", "salary", "salary_band", "company", "has_loan", "lenders", "emi")}

    def _t(self, *lines, end=None, actions=()) -> Turn:
        out = [(l, {}) if isinstance(l, str) else l for l in lines if l]
        if self.pace == "fast": out = [(SHORT.get(l, l), kw) for l, kw in out if SHORT.get(l, l)]
        self.pitched = self.pitched or any(l in ("pitch1", "pitch_quick") for l, _ in out)
        t = Turn(out, end, list(actions))
        self.last = out or self.last
        self.actions += t.actions
        if end:
            self.ended, self.stage = end, "closing"
        return t

    def open(self, now: datetime | None = None) -> Turn:
        h = (now or datetime.now()).hour
        return self._t("open_morning" if h < 12 else "open_afternoon" if h < 17 else "open_evening", "open")

    def _to(self, stage: str, line: str, *before) -> Turn:
        self.stage = stage
        return self._t(*before, line)

    def _again(self, *before) -> Turn:
        """Back to our question after an answer. Never the same words twice in a row, and never more than twice for one fact."""
        st = self.stage
        n = self.asked["re_" + st] = self.asked.get("re_" + st, 0) + 1
        if st == "salary" and self.pend:
            if n == 1: return self._t(*before, "ask_big")
            self._monthly()
            return self._next(*before)
        if st == "salary" and n >= 2: return self._to("salary_band", "ask_salary_band", *before)
        if st == "salary_band" and n > 1: return self._t(*before) if n == 2 and before else self._offer("wa_c", *before)
        if n > 3 and before: return self._t(*before)
        if n == 1 or st not in AGAIN: return self._t(*before, RE_ASK.get(st) if n % 2 or not before else None)
        return self._t(*before, AGAIN[st] if n % 2 == 0 or not before else None)      # every other time just answer, and let them talk

    # ---- the same thing again
    def _asks(self, line) -> bool: return self.text(line)[0].rstrip().endswith("?")

    def replay(self, text: str = "", q: str | None = None) -> Turn:
        """They did not hear: the very same lines. All of a short reply; of a long one, from the line they lost."""
        p, words = self.point or [("open", {})], lambda ls: sum(len(self.text(l)[0].split()) for l in ls)
        if q in self.answered and not (q == self.topic and p[0][0] == "free"):      # "rate kitna bola tha?": the answer they mean, then back to our question
            p = [self.answered[q], *[l for l in p[-1:] if self._asks(l) and l != self.answered[q]]]
        elif text and A.QUESTION.search(text) and self._asks(p[-1]): p = p[-1:]
        elif words(p) > REPLAY_WORDS and not A.ALL.search(text):
            if self.cut: p = p[-len(self.cut):]
            elif not A.sound(text) and not A.AWAY.search(N.norm(text)): p = p[-1:]
        if self.cut is not None and self.stage in RE_ASK and not any(self._asks(l) for l in p):      # cut off before she got to her question
            p = [*p, (RE_ASK[self.stage], {})]; self.asking = True
        self._last = p
        return Turn(list(p), self.ended if self.stage == "closing" else None, replay=True, slow=self.missed == 2 and not self.pace)

    def _explain(self) -> Turn:
        """They heard, but did not follow. The model says it afresh; these lines are for when a simpler saved one exists, or the model is down."""
        st, body = self.stage, [l for l in self.point if not self._asks(l) or l[0].startswith("open")]
        self.said["explain"] = self.said.get("explain", 0) + 1
        if any(l[0].startswith(PLAN) for l in body): body = [("k_what", {})]
        if st == "alt_confirm": return self._t(self._check_line())
        if body and st in RE_ASK: return self._again(body[0])
        return self._t(AGAIN.get(st) or RE_ASK.get(st) or self.point[-1])      # only our question was unclear: ask it in simpler words

    def _monthly(self):
        self.lead["salary"], self.pend = self.pend, None
        self.lead.pop("salary_band", None)

    def _annual(self, v) -> Turn:
        """A yearly package. Far above or below the line: no need to ask again. Close to it: ask once for the monthly figure."""
        self.lead.setdefault("employment", "salaried")
        self.lead.pop("salary", None)
        self.pend = None
        m = 0 if v is True else v / 12
        if m >= 95000 or 0 < m < C.SALARY_THRESHOLD:
            self.lead["salary_band"] = "above" if m >= 95000 else "below"
            return self._next()
        if self.asked.get("annual"): return self._to("salary_band", "ask_salary_band")
        self.asked["annual"] = 1
        return self._to("salary", "ask_salary_monthly")

    def _skip(self, *before) -> Turn:
        """They say they already told us. Don't argue and don't ask again: work with what we have."""
        L, st = self.lead, self.stage
        if st == "salary" and self.pend: self._monthly()
        elif st == "salary": return self._to("salary_band", "ask_salary_band", *before)
        elif st == "salary_band": return self._offer("wa_c", *before)
        elif st == "company": L["company"] = "not shared"
        elif st == "loans": L["has_loan"] = True; self.asked["emi"] = 1
        elif st not in ("emi", "employment"): return self._again(*before)
        return self._next(*before)

    # ---- the qualification path: always moves to the first thing we don't know yet
    def _next(self, *before) -> Turn:
        L = self.lead
        if "employment" not in L and ("salary" in L or "salary_band" in L):
            L["employment"] = "salaried"
        if "employment" not in L:
            n = self.asked["emp"] = self.asked.get("emp", 0) + 1
            if n > 3:
                return self._offer("wa_c", *before)
            return self._to("employment", "ask_employment" if n == 1 else "again_employment", *before)
        if L["employment"] != "salaried":
            return self._offer("wa_c", *before)
        if "salary" not in L and "salary_band" not in L:
            return self._to("salary", "ask_salary", *before)
        above = L["salary"] >= C.SALARY_THRESHOLD if "salary" in L else L["salary_band"] == "above"
        L["qualified"] = above
        if not above:
            return self._offer("wa_b", *before)
        if "company" not in L:
            return self._to("company", "ask_company", *before)
        if "has_loan" not in L:
            return self._to("loans", "ask_loans", *before)
        if L["has_loan"] and "emi" not in L and not self.asked.get("emi"):
            self.asked["emi"] = 1
            return self._to("emi", "ask_emi", *before)
        return self._offer("wa_a", *before)

    def _offer(self, stage: str, *before) -> Turn:
        self.stage = self.wa_stage = stage
        if stage == "wa_a" and self.wants_wa:                # they already said "WhatsApp kar do": don't ask again
            t = self._send()
            t.lines[:0] = [(b, {}) if isinstance(b, str) else b for b in (*before, "a_benefit" if self.lead.get("has_loan", True) else "a_noloan")]
            return t
        if stage == "wa_a":
            return self._t(*before, "a_benefit" if self.lead.get("has_loan", True) else "a_noloan", "a_whatsapp")
        return self._t(*before, "b_offer" if stage == "wa_b" else "c_offer")

    def _send(self) -> Turn:
        line, kind = DONE[self.wa_stage]
        to = self.lead.get("whatsapp") or self.phone or "same number"
        return self._t(line, end={"wa_a": "qualified", "wa_b": "link_sent", "wa_c": "form_sent"}[self.wa_stage],
                       actions=[{"type": "whatsapp", "template": kind, "to": to}])

    def _fill(self, s: dict):
        for k in ("employment", "salary", "salary_band", "company", "has_loan", "lenders", "emi"):
            if k in s:
                self.lead[k] = s[k]
        if "salary" in s: self.lead.pop("salary_band", None)
        if ("emi" in s or "lenders" in s) and s.get("has_loan") is not False: self.lead["has_loan"] = True
        if s.get("gender"): self.sir = "ma'am" if s["gender"] == "female" else "sir"

    def _callback(self, when: str | None, text: str = "") -> Turn:
        if m := R_DAY.search(text): self.day = m.group(0)
        if when and self.day and not R_DAY.search(when) and re.search(r"\d|बजे|baje|सुबह|शाम|subah|shaam|morning|evening", when, re.I): when = f"{self.day} {when}"
        if re.search(r"(कल|kal|आज|aaj|शाम|shaam|सुबह|subah|tomorrow) (भी |bhi )?(नहीं|nahi|मत|mat\b)", text, re.I) and not re.search(r"\d", text):
            return self._t("not_interested", end="not_interested")       # "abhi nahi, kal bhi nahi": let them go
        if when and (len(when.split()) > 6 or R_MAYBE.search(text)):    # "kal ka toh pata nahi..." is not a time
            when = None if R_MAYBE.search(text) and not re.search(r"\d", text) else time_in(when)
        kind = "advisor_callback" if self.human else "callback"
        if when and re.search(r"कभी भी|kabhi bhi|any ?time|जब मर्जी", when, re.I): when = "tomorrow morning" if self.en else "कल सुबह"
        vague = not when or not re.search(r"\d|सुबह|शाम|दोपहर|रात|कल|परसों|आज|घंटे|मिनट|बजे|monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
                                          r"सोमवार|मंगल|बुध|गुरु|शुक्र|शनि|रवि|संडे|मंडे|kal|shaam|subah|baje|morning|evening|afternoon|tomorrow|today|hour|minute|week|हफ्ते|weekend|lunch|लंच|noon", when, re.I)
        if vague:
            n = self.asked["cb"] = self.asked.get("cb", 0) + 1
            if n == 1:
                self.stage = "callback"
                return self._t("human" if self.human else "ask_callback")
            if n == 2:
                self.stage = "callback"
                return self._t("ask_callback_short")
            return self._t("callback_default", end="callback", actions=[{"type": kind, "when": "kal subah"}])
        if not self.en: when = hindi_time(when)
        self.lead["callback"] = when
        return self._t(("callback_ok", {"when": when}), end="callback", actions=[{"type": kind, "when": when}])

    # ---- main entry
    def handle(self, u: NLU, text: str = "") -> Turn:
        if u.intent == "yes" and (self.stage in DONE or self.stage in ("wa_other", "alt_confirm")) and unsure(text):
            u = NLU("info", u.q, u.slots, u.reply, u.src, u.ms)      # whoever read it as a yes: hesitation never sends anything
        if u.intent in ("yes", "info") and R_NOSEND.search(text) and (self.stage in DONE or self.stage in ("wa_other", "alt_confirm")):
            u = NLU("no", u.q, u.slots, u.reply, u.src, u.ms)
        if self.pend and not u.q and u.intent in ("unclear", "question", "repeat") and (N.MONTHLY.search(text) or N.ANNUAL.search(text)):
            u = NLU("info", None, u.slots, None, u.src, u.ms)         # "mahine ka" answers "a month, or a year?"
        if self.stage in DONE and u.intent == "yes" and not self.asking and not says_send(text):
            u = NLU("info", u.q, u.slots, u.reply, u.src, u.ms, u.say, u.asks)
        i, q, s = u.intent, u.q, dict(u.slots)
        cut, self.cut, check, self.check = self.cut, None, self.check, False
        if check and i != "repeat" and not q and A.here(text) and not says_send(text) and not (self.stage == "opening" and re.search(r"बोल|बता|bol|bata", text)):
            i = "repeat"                                      # "haan, aa rahi hai": they can hear us, but have not heard the question
        elif i == "repeat" and set(s) & {"employment", "salary", "salary_band", "annual", "big", "company", "has_loan", "emi"}: i = "info"      # an answer came with it
        elif i == "repeat" and q and q not in self.answered and self.stage != "closing" and not A.sound(text): i = "question"      # "rate kya bola?", but we never gave one: answer it
        if (i, q) != (u.intent, u.q): u = NLU(i, q, u.slots, u.reply, u.src, u.ms)
        if i != "repeat": self.missed = 0
        elif self.stage != "closing" or self.missed < 2:
            self.missed, self.cut = self.missed + 1, cut
            if self.missed > 2 and A.sound(text): return self.stuck()      # three times running: it is the line. Try another day
            if self.missed > 2: i, q = "question", "explain"; u = NLU(i, q, {}, None, u.src, u.ms)      # they hear us well enough: the words are the trouble
            else:
                t = self.replay(text, q); self.cut = None
                return t
        if self.stage == "closing":
            return self._closing(u, text)
        self._fill(s)
        if self.stage not in DONE and says_send(text) and i not in ("no", "dnc"):
            self.wants_wa = True
        elif R_NOSEND.search(text) or i == "no" and self.stage in ("loans", "emi") and "has_loan" not in s:
            self.wants_wa = False
        if i != "unclear":
            self.misses = 0

        # 1. things that end or redirect the call whatever the stage
        if i == "dnc":
            return self._t("dnc", end="do_not_call", actions=[{"type": "do_not_call"}])
        if i == "voicemail":                                  # hang up without a word: no pitch to a machine
            self.ended, self.stage = "voicemail", "closing"
            a = [{"type": "callback", "when": "later"}]
            self.actions += a
            return Turn([], "voicemail", a)
        if i == "loss":
            return self._t("loss", end="do_not_call", actions=[{"type": "do_not_call"}])
        if i == "wrong_person":
            return self._t("wrong", end="wrong_number")
        if i == "away":                                       # someone else picked up: say nothing about loans, try later
            return self._t("away", end="callback", actions=[{"type": "callback", "when": s.get("when") or "later"}])
        want = language(text) or (s.get("lang") if q == "lang" or s.get("lang") != ("en" if self.en else "hi") and i in ("question", "unclear") else None)
        if self.en and not want:                              # they went back to Hindi without saying so: follow them
            h = len(HINDI_WORD.findall(text))
            self.hindi_turns = self.hindi_turns + 1 if h >= 3 and h * 2 > len(text.split()) else 0
            if self.hindi_turns >= 2: self.en, self.hindi_turns = False, 0
        if want and (want == "en") != self.en or want == "hi" and not self.hi:
            self.en, self.hi, self.hindi_turns = want == "en", want == "hi", 0
            ok = "q_lang" if self.en else "hindi_ok"
            if set(s) - {"gender", "lang"} and not q:         # they also told us something: use it, now in their language
                t = self._stage("info", s, text) if self.stage != "opening" else self._next()
                t.lines.insert(0, (ok, {}))
                return t
            if any(l.startswith(("pitch", "a_", "b_", "c_")) for l, _ in self.last) and q in (None, "lang", "other", "rude"):
                return self._t(ok, *self.last)                # they may not have followed it: say it again in their language
            if q in (None, "lang", "other", "rude"): return self._t(ok, RE_ASK.get(self.stage))
        elif want and q in (None, "lang") and i in ("question", "info", "unclear", "no", "yes") and not set(s) - {"gender", "lang"}:
            return self._again("q_lang" if self.en else "hindi_ok")
        if q == "lang":
            return self._t("q_lang_no" if R_ANYLANG.search(text) else "q_lang", RE_ASK.get(self.stage))
        if R_HURRY.search(text) or q == "hurry": self.pace = "fast"      # and it stays that way
        if q == "slow": self.pace = "slow"
        if i == "abusive" and text and not R_ABUSE.search(text): i, q, u = "question", "rude", NLU("question", "rude", u.slots, u.reply, u.src, u.ms)
        if i == "abusive":
            return self._t("abuse", end="abusive")
        if i == "human":
            self.human = True
            return self._callback(s.get("when"))
        if q == "sensitive":
            return self._again("q_sensitive")
        if self.stage == "callback":
            if i in ("not_interested",) or (i == "no" and not s.get("when")):
                return self._t("not_interested", end="not_interested")
            if not s.get("when") and i in ("info", "yes") and {"employment", "salary", "salary_band", "big", "annual", "company", "has_loan", "emi"} & s.keys():
                self.stage = "employment"                     # they went back to the conversation: so do we
                self.human = False
                return self._stage(i, s, text)
            if not q:
                return self._callback(s.get("when") or (text if i in ("info", "busy") else None), text)
        if i == "busy" and (q == "distress" or R_DISTRESS.search(text)):
            return self._t("q_distress", "bye", end="not_interested")
        if i == "busy":
            return self._callback(s.get("when"), text)
        if i == "hold":
            return self._t("hold")
        if i == "not_interested" and q != "oldemi" and (R_DISTRESS.search(text) or q == "distress"):
            return self._t("q_distress", "bye", end="not_interested")
        if i == "not_interested" and q != "oldemi":
            return self._t("not_interested", end="not_interested")
        if i == "goodbye" and not q:
            return self._t("bye", end="ended_by_customer")

        # someone in real trouble: stop selling, be kind, and make it easy to leave
        if (q == "distress" or R_DISTRESS.search(text)) and not R_WHATIF.search(text) and not self.asked.get("distress") and self.stage != "callback":
            self.asked["distress"] = 1
            self.wants_wa, self.stage = False, "opening"
            return self._t("q_distress", "soft_ask")

        # 2. questions: answer, then return to where we were (or move on if they also answered)
        if q:
            t = self._question(u, text)
            if q != "bot" and R_BOT.search(text):             # asked along with something else: the AI question is never skipped
                t.lines.insert(0, ("q_bot", {}))
            return t

        # 3. one miss is normal, three in a row means the line is bad
        if i == "unclear":
            self.misses += 1
            if self.misses >= 3:
                return self._t("give_up", end="bad_line", actions=[{"type": "callback", "when": "later"}])
            return self._t("unclear", RE_ASK.get(self.stage))
        return self._stage(i, s, text)

    def _answer(self, u: NLU, text: str) -> tuple[str, dict]:
        """The approved line. The second time round, or for open chat, the model's own words if they passed the guard."""
        q = u.q
        n = self.said[q] = self.said.get(q, 0) + 1
        if u.reply and (q in OWN_WORDS or n > 1 and q not in FACTUAL):
            return ("free", {"tts": u.reply, "show": u.reply})
        if q == "emi":
            big = [x for x in N.amounts(text) if 20000 <= x <= 10_000_000]
            return ("k_emi", KB.emi_figures(max(big) if big else 500000, self.en))
        if self.wa_stage in ("wa_b", "wa_c") and q in LINK_ANSWERS: return (LINK_ANSWERS[q], {})
        return ("q_amount_plan" if q == "amount" else ANSWERS[q], {})

    def _question(self, u: NLU, text: str) -> Turn:
        q, st = u.q, self.stage
        useful = {k: v for k, v in u.slots.items() if k not in ("gender", "lang")}
        if q == "hurry":
            if st in ("opening", "employment") and not useful:
                self.stage = "employment"
                self.asked["emp"] = max(1, self.asked.get("emp", 0))
                return self._t("quick_ok", "ask_employment") if self.pitched and self.said.get("hurry") else self._hurried()
            if st in DONE and not useful:
                return self._t("quick_ok", {"wa_a": "a_wa_quick", "wa_b": "b_quick", "wa_c": "c_quick"}[st])
            if not useful: return self._again("quick_ok")
        if q == "slow":
            t = self._t("slow_ok", *self.point); t.replay = True      # too fast to catch: the same words, slower
            return t
        if q == "explain": return self._explain()
        ans = self._answer(u, text) if q != "hurry" else ("quick_ok", {})
        self.answered[q], self.topic = ans, q
        if q == "rude":
            if self.said[q] == 2:                             # still annoyed: offer the way out ourselves
                if st not in DONE: self.stage = self.wa_stage = "wa_c"
                return self._t("rude_two")
            if self.said[q] > 2: return self._t("not_interested", end="not_interested")
        if q == "why_slip" and st == "wa_a" and self.said[q] >= 2:
            self.stage = self.wa_stage = "wa_c"               # no slip, no problem: the form doesn't need one
            return self._t("a_alt")
        if q == "told" and st != "opening" and not useful: return self._skip(ans)
        if st == "opening":
            if u.intent in ("yes", "info") or any(k in self.lead for k in ("employment", "salary", "salary_band")):
                return self._next(ans)
            if q in ("source", "fraud", "why") and self.said[q] == 1: return self._t(ans, "soft_ask")
            return self._again(ans)
        if st in ("employment", "salary", "salary_band", "company", "loans", "emi") and useful:
            t = self._stage("info", useful, text)
            t.lines.insert(0, ans)
            return t
        if st in DONE and u.intent == "yes":
            t = self._send()
            t.lines.insert(0, ans)
            return t
        if st == "alt_confirm":
            return self._t(ans, self._check_line())
        if q == "why_ask" and st in ("salary", "salary_band"):
            if st == "salary_band" and self.said[q] > 1: return self._offer("wa_c", ans)
            return self._to("salary_band", "ask_salary_band", ans)
        if q == "why_ask" and st == "company" and self.said[q] > 1: return self._skip(ans)
        return self._again(ans)

    def _hurried(self) -> Turn:
        return self._t("pitch_quick", "ask_employment")

    def _stage(self, i: str, s: dict, text: str) -> Turn:
        st = self.stage
        if st == "opening":
            if i == "no":
                return self._t("not_interested", end="not_interested")
            if self.pitched:
                return self._next()
            self.pitched = True
            if any(k in self.lead for k in ("employment", "salary", "salary_band")):
                return self._next("pitch1", "pitch2")
            self.stage = "employment"
            self.asked["emp"] = 1
            return self._t("pitch1", "pitch2", "ask_qual")
        if st in ("employment", "salary", "salary_band"):
            if s.get("big") and not self.pend and not self.asked.get("big"):
                self.asked["big"], self.pend = 1, s["big"]
                self.lead.setdefault("employment", "salaried")
                return self._to("salary", "ask_big")
            if self.pend:                                     # the answer to "a month, or a year?"
                v = s.get("big") or self.pend
                if s.get("salary") or s.get("salary_band") or s.get("employment", "salaried") != "salaried": self.pend = None
                elif s.get("annual") or N.ANNUAL.search(text) and not N.NOT_ANNUAL.search(text): return self._annual(s["annual"] if isinstance(s.get("annual"), int) and s["annual"] is not True else v)
                else:
                    self.pend = v
                    self._monthly()                           # they said it twice: believe them and move on
                    return self._next()
            elif s.get("big"): self.lead["salary"] = s["big"]
            if s.get("annual"): return self._annual(s["annual"])
            if s.get("range") or (st == "salary" and not ({"salary", "salary_band", "employment"} & s.keys())):
                self.lead.setdefault("employment", "salaried")
                self.lead.pop("salary", None)
                return self._to("salary_band", "ask_salary_band")
            if st == "salary_band" and not ({"salary", "salary_band", "employment"} & s.keys()):
                return self._offer("wa_c")
            if st == "salary" and s.get("employment") == "salaried" and "salary" not in s and "salary_band" not in s:
                return self._to("salary_band", "ask_salary_band")
            return self._next()
        if st == "company":
            if "company" not in self.lead and i == "yes" and len(toks(text)) <= 3 and not self.asked.get("co"):
                self.asked["co"] = 1                          # "haan" is not a company name
                return self._t("ask_company_short")
            if "company" not in self.lead and i == "yes":
                self.lead["company"] = "not shared"
            if "company" not in self.lead:
                asks = len(text.split()) > 6 or re.search(r"\?|क्या|कौन|कैसे|क्यों|कितन|\b(kya|kaun|kaise|kyun|what|why|how|can)\b", text, re.I)      # not a company name
                self.lead["company"] = "not shared" if i == "no" or asks else (text.strip(" .।?")[:60] or "not shared")
            return self._next()
        if st == "loans":
            if "has_loan" not in self.lead:
                if i in ("yes", "no"):
                    self.lead["has_loan"] = i == "yes"
                elif self.asked.get("loans"):
                    self.lead["has_loan"] = True
                else:
                    self.asked["loans"] = 1
                    return self._t("ask_loans_short")
            return self._next()
        if st == "emi":
            return self._next()
        if st in DONE and ({"salary", "salary_band", "employment"} & s.keys()):   # corrected themselves after the offer
            L = self.lead
            job = L.get("employment", "salaried") == "salaried"
            above = L["salary"] >= C.SALARY_THRESHOLD if "salary" in L else L.get("salary_band") == "above"
            if st != ("wa_c" if not job else "wa_a" if above else "wa_b") and (not job or "salary" in L or "salary_band" in L):
                self.wants_wa = self.wants_wa or i == "yes"
                return self._next()
        if st in DONE:
            if s.get("other_number"):
                return self._number_turn(text) if len(N.digits(text)) >= 8 else self._to("alt_number", "ask_number")
            if i == "no" and R_NOSEND.search(text):          # "kuch mat bhejiye": don't ask for another number
                return self._t("no_link", end="declined_whatsapp")
            if i == "no":
                return self._to("wa_other", "wa_other")
            if i == "yes" or (i == "info" and (says_send(text) or self.asking and any(w in YES_CORE for w in toks(text))) and "नहीं" not in toks(text) and not unsure(text)):
                return self._send()
            if not self.asking and not unsure(text): return self._t("again_wa")      # just talking, she hadn't asked
            n = self.asked["wa"] = self.asked.get("wa", 0) + 1   # "sochta hoon" is not a yes: ask again, then let go
            return self._t(("k_think" if unsure(text) else "wa_short") if n == 1 else "again_wa") if n < 3 else self._t("no_link", end="declined_whatsapp")
        if st == "wa_other" and i == "yes" and R_YAHI.search(text) and self.wa_stage:
            return self._send()
        if st == "wa_other":
            if len(N.digits(text)) >= 8:
                return self._number_turn(text)
            if i == "no":
                return self._t("no_link", end="declined_whatsapp")
            return self._to("alt_number", "ask_number")
        if st == "alt_number":
            if i == "no":
                return self._t("no_link", end="declined_whatsapp")
            return self._number_turn(text)
        if st == "alt_confirm":
            if i == "yes":
                self.lead["whatsapp"] = self.alt
                return self._send()
            if len(N.digits(text)) >= 8:
                self.alt = ""
                return self._number_turn(text)
            self.alt = ""
            return self._to("alt_number", "ask_number")
        return self._next()

    def _check_line(self):
        d = self.alt
        return ("number_check", {"spoken": ", ".join(" ".join((DIGITS_EN if self.en else DIGITS)[int(c)] for c in p) for p in (d[:3], d[3:6], d[6:])), "number": f"{d[:5]} {d[5:]}"})

    def _number_turn(self, text: str) -> Turn:
        self.stage = "alt_number"
        self.alt += N.digits(text)
        ok = N.phone(self.alt)
        if ok:
            self.alt, self.stage = ok, "alt_confirm"
            return self._t(self._check_line())
        if 0 < len(self.alt) < 10:
            return self._t("number_more")
        self.alt = ""
        n = self.asked["num"] = self.asked.get("num", 0) + 1
        if n >= 3:
            self.human = True
            return self._t("no_link", end="declined_whatsapp")
        return self._t("number_bad")

    def _closing(self, u: NLU, text: str = "") -> Turn:
        """The customer spoke during our goodbye. Do-not-call still wins; a real question gets an answer."""
        if u.intent == "dnc" and self.ended == "do_not_call":     # already promised: don't apologise all over again
            return self._t("dnc_ok", end="do_not_call")
        if u.intent in ("dnc", "loss"):
            return self._t(u.intent, end="do_not_call", actions=[{"type": "cancel_whatsapp"}, {"type": "do_not_call"}])
        if (u.intent in ("not_interested", "no") or R_NOTINT.search(N.norm(text)) or unsure(text) or R_NOSEND.search(text)) and self.ended in ("qualified", "link_sent", "form_sent"):
            return self._t("no_link", end="declined_whatsapp", actions=[{"type": "cancel_whatsapp"}])
        if u.q:
            ended = self.ended
            if u.q in ("hurry", "lang", "slow", "told", "rude"): return self._t("bye", end=ended)
            return self._t(self._answer(u, text), "bye", end=ended)
        if u.intent in ("yes", "info") and not self.asked.get("again"):   # "haan... bhej do" cut our last line short: finish it
            self.asked["again"] = 1
            return Turn(self.last, self.ended)
        return Turn([], self.ended)

    def retry(self) -> Turn:
        return self._t("unclear", RE_ASK.get(self.stage))

    def stuck(self, outcome: str = "bad_line") -> Turn:
        return self._t("give_up", end=outcome, actions=[{"type": "callback", "when": "later"}])

    def silence(self, n: int) -> Turn:
        if n == 1:
            self.check = True
            return Turn([("silence1", {})])
        if n == 2:
            keep = self.last
            t = Turn([(RE_ASK[self.stage], {})]) if self.stage in RE_ASK else Turn(keep[-1:])
            return t
        return self._t("silence_end", end="no_response", actions=[{"type": "callback", "when": "later"}])

    def timeup(self) -> Turn:
        return self._t("timeup", end="time_limit", actions=[{"type": "advisor_callback", "when": "next working day"}])
