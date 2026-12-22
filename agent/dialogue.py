"""The call flow as a state machine. Pure logic: understanding in, script lines out. No audio, no network."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from datetime import datetime
from . import config as C, numbers as N
from .nlu import NLU, R_MAYBE, R_NOTINT, when as time_in, R_ANYLANG, R_ENGLISH, R_BOT, R_DISTRESS, R_NOSEND, R_YAHI, YES_CORE, hindi_time, says_send, toks, unsure
from .script import DIGITS, DIGITS_EN, render


@dataclass
class Turn:
    lines: list[tuple[str, dict]] = field(default_factory=list)
    end: str | None = None                       # outcome when the call ends after these lines
    actions: list[dict] = field(default_factory=list)


ANSWERS = {"diff": "q_diff", "why": "q_why", "cibil": "q_cibil", "noslip": "q_noslip", "time": "q_time", "oldemi": "q_oldemi",
           "bot": "q_bot", "who": "q_who", "fraud": "q_fraud", "source": "q_source", "charges": "q_charges", "bt": "q_bt", "lang": "q_lang",
           "guarantee": "q_guarantee", "distress": "q_distress", "sensitive": "q_sensitive", "offtopic": "q_offtopic", "hurry": "pitch_quick", "tenure": "q_tenure", "negotiate": "q_negotiate", "other": "q_advisor"}
RE_ASK = {"opening": "open_short", "employment": "ask_employment", "salary": "ask_salary_monthly", "salary_band": "ask_salary_band",
          "company": "ask_company_short", "loans": "ask_loans_short", "emi": "ask_emi", "wa_a": "wa_short", "wa_b": "wa_short",
          "wa_c": "wa_short", "wa_other": "wa_other", "alt_number": "ask_number", "callback": "ask_callback_short"}
DONE = {"wa_a": ("a_done", "salary_slip_request"), "wa_b": ("b_done", "loan_application_link"), "wa_c": ("c_done", "multi_bank_form_link")}


class Dialogue:
    def __init__(self, title: str = "sir", phone: str = ""):
        self.sir = "ma'am" if title.lower().startswith(("ma", "mrs", "ms")) else "sir"
        self.phone = phone
        self.en = False
        self.wants_wa = False
        self.pitched = False
        self.stage = "opening"
        self.lead: dict = {}
        self.misses = 0
        self.asked: dict[str, int] = {}
        self.human = False
        self.wa_stage = None
        self.alt = ""
        self.last: list[tuple[str, dict]] = []
        self.ended: str | None = None
        self.actions: list[dict] = []

    # ---- helpers
    def text(self, line: tuple[str, dict]) -> tuple[str, str]:
        lid, kw = line
        return (kw["tts"], kw["show"]) if lid == "free" else render(lid, self.sir, self.en, **kw)

    def known(self) -> dict:
        return {k: v for k, v in self.lead.items() if k in ("employment", "salary", "company", "has_loan", "emi")}

    def _t(self, *lines, end=None, actions=()) -> Turn:
        out = [(l, {}) if isinstance(l, str) else l for l in lines if l]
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

    # ---- the qualification path: always moves to the first thing we don't know yet
    def _next(self, *before) -> Turn:
        L = self.lead
        if "employment" not in L and ("salary" in L or "salary_band" in L):
            L["employment"] = "salaried"
        if "employment" not in L:
            n = self.asked["emp"] = self.asked.get("emp", 0) + 1
            if n > 3:
                return self._offer("wa_c", *before)
            return self._to("employment", "ask_employment", *before)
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
        i, q, s = u.intent, u.q, dict(u.slots)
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
        if not self.en and R_ENGLISH.search(text):
            self.en = True
            if set(s) - {"gender"} and not q:                 # they also told us something: use it, now in English
                t = self._stage("info", s, text) if self.stage != "opening" else self._next()
                t.lines.insert(0, ("q_lang", {}))
                return t
            return self._t("q_lang", RE_ASK.get(self.stage))
        if q == "lang":
            return self._t("q_lang_no" if R_ANYLANG.search(text) else "q_lang", RE_ASK.get(self.stage))
        if i == "abusive":
            return self._t("abuse", end="abusive")
        if i == "human":
            self.human = True
            return self._callback(s.get("when"))
        if q == "sensitive":
            return self._t("q_sensitive", RE_ASK.get(self.stage))
        if self.stage == "callback":
            if i in ("not_interested",) or (i == "no" and not s.get("when")):
                return self._t("not_interested", end="not_interested")
            if i == "repeat":
                return self._t("ask_callback_short")
            if not q:
                return self._callback(s.get("when") or (text if i in ("info", "busy") else None), text)
        if i == "busy" and (q == "distress" or R_DISTRESS.search(text)):
            return self._t("q_distress", "bye", end="not_interested")
        if i == "busy":
            return self._callback(s.get("when"), text)
        if i == "hold":
            return self._t("hold")
        if i == "repeat":
            return self._t(*(self.last if len(self.last) == 1 else self.last[-1:]))
        if i == "not_interested" and q != "oldemi" and (R_DISTRESS.search(text) or q == "distress"):
            return self._t("q_distress", "bye", end="not_interested")
        if i == "not_interested" and q != "oldemi":
            return self._t("not_interested", end="not_interested")
        if i == "goodbye" and not q:
            return self._t("bye", end="ended_by_customer")

        # someone in real trouble: stop selling, be kind, and make it easy to leave
        if (q == "distress" or R_DISTRESS.search(text)) and not self.asked.get("distress") and self.stage != "callback":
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

    def _question(self, u: NLU, text: str) -> Turn:
        q = u.q
        if q == "amount":
            ans = "q_amount_link" if self.stage in ("wa_b", "wa_c") else "q_amount_plan"
        elif q == "other" and u.reply and not self.en:
            ans = ("free", {"tts": u.reply, "show": u.reply})
        else:
            ans = ANSWERS[q]
        n = self.asked["q"] = self.asked.get("q", 0) + 1
        if q == "hurry" and self.stage in ("opening", "employment"):
            self.stage = "employment"
            self.asked["emp"] = max(1, self.asked.get("emp", 0))
            return self._t("pitch_quick", "ask_employment")
        if q == "hurry":
            return self._t(RE_ASK.get(self.stage) or "bye")
        if self.stage == "opening":
            if u.intent in ("yes", "info") or any(k in self.lead for k in ("employment", "salary", "salary_band")):
                return self._next(ans)
            return self._t(ans, "soft_ask" if q in ("source", "fraud", "why") else "open_short")
        useful = {k: v for k, v in u.slots.items() if k not in ("gender",)}
        if self.stage in ("employment", "salary", "salary_band", "company", "loans", "emi") and useful:
            t = self._stage("info", useful, text)
            t.lines.insert(0, (ans, {}) if isinstance(ans, str) else ans)
            return t
        if self.stage in DONE and u.intent == "yes":
            t = self._send()
            t.lines.insert(0, (ans, {}) if isinstance(ans, str) else ans)
            return t
        if self.stage == "alt_confirm":
            return self._t(ans, self._check_line())
        return self._t(ans, RE_ASK.get(self.stage))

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
            if s.get("annual"):
                self.lead.setdefault("employment", "salaried")
                self.lead.pop("salary", None)
                return self._to("salary", "ask_salary_monthly")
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
                self.lead["company"] = "not shared" if i == "no" else (text.strip(" .।?")[:60] or "not shared")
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
            if i == "yes" or (i == "info" and (says_send(text) or any(w in YES_CORE for w in toks(text))) and "नहीं" not in toks(text) and not unsure(text)):
                return self._send()
            n = self.asked["wa"] = self.asked.get("wa", 0) + 1   # "sochta hoon" is not a yes: ask again, then let go
            return self._t("wa_short") if n < 3 else self._t("no_link", end="declined_whatsapp")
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
            return self._t("bye", end="do_not_call")
        if u.intent in ("dnc", "loss"):
            return self._t(u.intent, end="do_not_call", actions=[{"type": "cancel_whatsapp"}, {"type": "do_not_call"}])
        if (u.intent in ("not_interested", "no") or R_NOTINT.search(N.norm(text)) or unsure(text) or R_NOSEND.search(text)) and self.ended in ("qualified", "link_sent", "form_sent"):
            return self._t("no_link", end="declined_whatsapp", actions=[{"type": "cancel_whatsapp"}])
        if u.q:
            ended = self.ended
            if u.q in ("hurry", "lang"): return self._t("bye", end=ended)
            ans = ("free", {"tts": u.reply, "show": u.reply}) if u.q == "other" and u.reply and not self.en else ("q_amount_link" if u.q == "amount" else ANSWERS[u.q])
            return self._t(ans, "bye", end=ended)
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
            return Turn([("silence1", {})])
        if n == 2:
            keep = self.last
            t = Turn([(RE_ASK[self.stage], {})]) if self.stage in RE_ASK else Turn(keep[-1:])
            return t
        return self._t("silence_end", end="no_response", actions=[{"type": "callback", "when": "later"}])

    def timeup(self) -> Turn:
        return self._t("timeup", end="time_limit", actions=[{"type": "advisor_callback", "when": "next working day"}])
