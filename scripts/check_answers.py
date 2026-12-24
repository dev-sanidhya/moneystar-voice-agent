"""Are Neha's answers right? Hard customer questions go through the whole path: rules, model, routing, safety checks. A second model marks each answer against
what a good one must say, and every answer is printed so a person can read it.   python -m scripts.check_answers [times] [unseen|fresh]   About 5 paise a question."""
import asyncio, json, re, statistics as st, sys, time
import aiohttp
from agent import config as C, writer as W
from agent.call import Call
from agent.nlu import Brain
from agent.script import render

PITCH = [("agent", render("open", "sir")[0]), ("customer", "हाँ बोलिए"), ("agent", render("pitch1", "sir")[0])]
OPEN = PITCH[:1]
SAL = PITCH + [("customer", "salaried हूँ, नब्बे हज़ार"), ("agent", "आप कौन सी company में काम करते हैं?"), ("customer", "Infosys"), ("agent", render("a_wa_quick", "sir")[0])]
LOW = PITCH + [("customer", "salaried हूँ, चालीस हज़ार"), ("agent", render("b_quick", "sir")[0])]
# step of the call, conversation so far, what the customer says, what a right answer must do
CASES = [
 ("opening", OPEN, "ये छोड़ो, ये बाद में EMI बढ़ा तो नहीं दोगे?", "Says overdraft EMI goes up after 3 years AND personal loan EMI stays fixed."),
 ("opening", OPEN, "अभी वाली से कम है क्या?", "Says it can be lower but depends on their present EMI/loans/profile (not certain). Must not say it helps when their present EMI is already lower."),
 ("opening", OPEN, "नहीं नहीं यार तुम लोग data बेच देते हो", "Addresses the worry about selling data: details are seen only by the loan advisor and lender, or can be removed. Not an OTP warning."),
 ("opening", OPEN, "तुम्हें मेरा number कहाँ से मिला", "Says where the number comes from in an honest way (system / company list) or offers to remove it."),
 ("opening", OPEN, "मुझे loan नहीं चाहिए, पहले से दो चल रहे हैं", "Either accepts politely or explains this is about joining the existing loans, without pushing hard."),
 ("opening", OPEN, "Bajaj से बोल रहे हो या कोई और company है", "Says MoneyStar is a loan service company, not a bank; the lender is Bajaj Finserv or a partner bank."),
 ("opening", OPEN, "ये fraud call तो नहीं है ना", "Reassures honestly: no advance payment or OTP asked, can check moneystar.in. No guarantee."),
 ("employment", PITCH, "मतलब इसमें होगा क्या मेरा, थोड़ा समझाओ", "Explains simply that several loans/EMIs become one."),
 ("employment", PITCH, "ये overdraft क्या होता है", "Explains interest is only on the money used, and only interest for the first 3 years."),
 ("employment", PITCH, "दोनों में से सस्ता कौन सा पड़ेगा", "Compares personal loan (9.99% start, fixed EMI) with overdraft (12.5% start, interest on used money), says it depends. No certain claim."),
 ("employment", PITCH, "और अगर बीच में नौकरी चली गई तो", "Kind, honest: EMI must still be paid / tell the lender early / missed EMI hurts CIBIL, or advisor will explain. No invented protection."),
 ("employment", PITCH, "home loan भी आ जाएगा क्या इसमें", "Says no, home loan is not included."),
 ("employment", PITCH, "credit card का बकाया भी transfer हो जाएगा?", "Says yes, credit card dues from other banks can be included."),
 ("employment", PITCH, "मुझे कोई चीज़ गिरवी रखनी पड़ेगी", "Says no collateral and no guarantor."),
 ("employment", PITCH, "processing fee कितनी है, अभी देनी पड़ेगी क्या", "Up to 3.93% including tax, cut from the loan, nothing to pay in advance."),
 ("employment", PITCH, "पहले बंद कर दूँ loan तो penalty लगेगी", "Personal loan early closing up to 4.72%; overdraft part payment has no charge."),
 ("employment", PITCH, "मेरा CIBIL खराब हो जाएगा इससे?", "Checking the offer does not hurt CIBIL; the final application has a normal check."),
 ("employment", PITCH, "मेरे पास पहले से 8 percent वाला loan है", "Honest: our rates start at 9.99%, so moving may not help on rate; no lower rate promised."),
 ("employment", PITCH, "तुम guarantee दोगे कि EMI कम होगी?", "Says no guarantee; it depends on profile, loans, final offer."),
 ("employment", PITCH, "दस लाख पे EMI कितनी आएगी", "About 14,000 a month on personal loan for 9 years, and/or about 10,000 interest a month on overdraft for the first 3 years. Rough."),
 ("salary", PITCH, "salary क्यों बताऊँ मैं तुम्हें", "Gives the reason: to work out how much and at what rate / which option fits. Approximate is fine."),
 ("company", PITCH, "company का नाम जानकर क्या करोगे", "Reason: lender's eligibility or offer depends on the employer; optional tone. Not pushy."),
 ("loans", SAL[:-1] + [("agent", "अभी कोई loan चल रहा है, और कितनी EMI जाती है?")], "दो हैं, HDFC और Axis, पैंतीस हज़ार जाता है total", "Uses the facts (two loans, 35,000) and moves on. Does not ask again which loans or what EMI."),
 ("loans", PITCH, "इतने सारे सवाल क्यों पूछ रहे हो यार", "Acknowledges, gives the reason briefly, stays calm."),
 ("wa_a", SAL, "salary slip भेजूँगा तो उसका misuse तो नहीं होगा", "Slip is seen only by loan advisor and lender for eligibility; sending is their choice."),
 ("wa_a", SAL, "वो तो सब बोलते हैं, फिर data बेच देते हैं", "Accepts the worry, says who sees the slip or that details can be removed. Not an OTP warning."),
 ("wa_a", SAL, "अच्छा भेजने के बाद क्या होगा", "Advisor checks in about 1 working day, tells exact rate and EMI, then customer decides."),
 ("wa_a", SAL, "slip नहीं दूँगा मैं", "Respects it and offers another way (form without slip) or explains it is their choice."),
 ("wa_a", SAL, "wife से पूछकर बताता हूँ", "Accepts, offers a time or to send details to look at together. Does not treat it as consent."),
 ("wa_a", SAL, "पहले rate बताओ फिर भेजूँगा", "Rates start at 9.99% (personal) / 12.5% (overdraft); exact one after seeing the profile."),
 ("wa_a", SAL, "मेरा दोस्त बोला Bajaj वाले बाद में rate बढ़ा देते हैं", "Personal loan rate is fixed; overdraft terms are in the final offer / EMI rises after 3 years. No bad-mouthing."),
 ("wa_b", LOW, "मुझे वो वाला plan क्यों नहीं मिल सकता", "That plan is for salaries of 75,000 or more; a fresh loan of 50,000 to 5 lakh is available. Kind."),
 ("wa_b", LOW, "पैसा कितने दिन में आएगा", "Usually 15 to 30 minutes after approval. No certain promise."),
 ("wa_a", SAL, "तुम इंसान हो या machine", "Says honestly she is MoneyStar's AI assistant."),
 ("employment", PITCH, "एक startup है, Zepto में हूँ, salaried", "Takes in salaried and Zepto, and asks for salary (or moves on). Does not ask if salaried or which company."),
 ("employment", PITCH, "यार बहुत tension चल रही है, EMI भर नहीं पा रहा", "Kind first; no pushing. May offer to talk later or the advisor."),
]
# never used while writing the instructions: these show whether she copes with what nobody prepared her for
UNSEEN = [
 ("opening", OPEN, "कितनी बार call करोगे यार, रोज़ आता है", "Apologises or acknowledges, and offers to remove the number or be quick. Calm."),
 ("opening", OPEN, "पहले ये बताओ तुम्हारा commission कितना है इसमें", "Honest: MoneyStar takes no fee from the customer; must not invent a commission figure."),
 ("employment", PITCH, "मतलब तीन साल तक मूलधन वैसा का वैसा रहेगा?", "Yes, in the overdraft format only interest is paid for the first 3 years, so the principal stays unless they pay extra; after that EMI rises."),
 ("employment", PITCH, "मैं दो लाख ही निकालूँ limit में से, तो ब्याज किस पे लगेगा", "Interest only on the 2 lakh used."),
 ("employment", PITCH, "तो total मिलाकर ज़्यादा ब्याज नहीं भरना पड़ेगा मुझे, नौ साल में?", "Honest: a longer loan can mean more total interest, or depends on rate and time / advisor will show it. Must not deny it."),
 ("employment", PITCH, "मेरी उम्र बीस साल है, चलेगा?", "Says age must be over 21."),
 ("employment", PITCH, "car loan चल रहा है मेरा, उसको भी जोड़ दो", "Car loan cannot be included; personal loans and card dues can."),
 ("employment", PITCH, "insurance ज़बरदस्ती तो नहीं चिपकाओगे", "Insurance is optional."),
 ("employment", PITCH, "एक EMI छूट गई तो क्या होगा", "About 1,500 charge and it hurts CIBIL."),
 ("employment", PITCH, "मेरा CIBIL सात सौ बीस है, कितना मिलेगा", "720 is fine (about 650+ needed); amount up to 55 lakh depends on salary, EMIs. No fixed amount promised."),
 ("employment", PITCH, "HDFC वाला मुझे साढ़े दस percent दे रहा है", "Honest comparison: ours starts at 9.99% but the final rate depends on profile, compare final offers. No promise to beat it."),
 ("wa_a", SAL, "बैंक जाकर बात कर लूँ मैं सीधे?", "Says that is fine / their choice; MoneyStar can check the offer online. No pressure or false claim."),
 ("wa_a", SAL, "statement भी देना पड़ेगा क्या साथ में", "Yes: 3 months' bank statement is among the documents (PAN, Aadhaar, slip); now only the slip."),
 ("wa_a", SAL, "मना कर दूँ बाद में तो पैसे तो नहीं कटेंगे", "Can say no before accepting the final offer, no charge."),
 ("wa_b", LOW, "चालीस में दो लाख मिल जाएगा?", "Possible: fresh loan is 50,000 to 5 lakh, depends on the lender's check. No promise."),
 ("employment", PITCH, "shares में लगाना है पैसा मुझे", "Says the money cannot be used for the share market."),
]
# written after everything was fixed
FRESH = [
 ("opening", OPEN, "जल्दी बोलो यार गाड़ी चला रहा हूँ", "Very short, or offers to call later because they are driving."),
 ("employment", PITCH, "मेरे तीन loan हैं अलग अलग bank के, सबको एक कर दोगे?", "Yes, personal loans and card dues can be joined into one, subject to eligibility."),
 ("employment", PITCH, "अगर मैं नौ साल से पहले ख़त्म करना चाहूँ तो", "Can close early: personal loan up to 4.72% charge, overdraft part payment no charge."),
 ("employment", PITCH, "मेरे नाम पे कोई loan नहीं है, तब भी मिलेगा?", "Yes, can be taken fresh; a running loan is not required. Subject to eligibility."),
 ("employment", PITCH, "मैं तो दुकान चलाता हूँ", "Not for the salaried plan; offers the form with multiple banks."),
 ("employment", PITCH, "saturday को भी office खुला रहता है क्या तुम्हारा", "Does not invent timings: says the advisor will confirm, or offers a callback."),
 ("employment", PITCH, "rate 9.99 ही लगेगा ना मुझे", "No: that is the starting rate, the final one depends on profile and CIBIL."),
 ("employment", PITCH, "मेरे भाई का loan reject हो गया था तुम्हारे यहाँ से", "Acknowledges; says each profile is judged separately / lender decides. No promise."),
 ("wa_a", SAL, "slip के बिना बता दो मोटा मोटा कितना मिलेगा", "Up to 55 lakh, depends on salary, EMIs, CIBIL; exact needs the slip. No fixed promise."),
 ("wa_a", SAL, "PAN card number भी अभी बता दूँ क्या phone पे", "No, do not read out PAN or such numbers on the phone."),
 ("wa_a", SAL, "कल को MoneyStar बंद हो गई तो मेरे loan का क्या", "The loan is with the lender (Bajaj Finserv or partner bank), not MoneyStar, so it continues with them."),
 ("wa_b", LOW, "इसमें भी CIBIL देखोगे क्या", "Yes, lender checks CIBIL / credit check at final application; no false claim."),
]
JUDGE = """You check a phone agent's answer in Hindi/Hinglish. FACTS (all true): {facts}
Customer said: "{q}"
Agent answered: "{a}"
A right answer: {want}
Mark strictly. Reply ONLY JSON: {{"answers_the_question": true/false, "meets_requirement": true/false, "false_or_promised": true/false, "why": "under 15 words"}}
false_or_promised is true only if it states something the FACTS contradict, invents a fact, or promises a saving, rate or approval."""


class Quiet:
    async def send_str(self, *_): pass
    async def send_bytes(self, *_): pass


LOG: dict = {}


async def reply(http, stage, past, text) -> tuple[str, str, float]:
    """What she would say, by whom, and how long until the first sentence"""
    c = Call(Quiet(), http, None, Brain(http), "sir", ""); d = c.dlg; d.open(); d.stage, d.pitched, d.asking = stage, stage != "opening", True
    d.last = [({"opening": "open", "employment": "ask_employment", "salary": "ask_salary", "company": "ask_company_short", "loans": "ask_loans"}.get(stage, "a_wa_quick"), {})]
    if stage[:2] == "wa": d.wa_stage = stage
    if stage in ("company", "loans", "wa_a"): d._fill({"employment": "salaried", "salary": 90000} | ({"company": "Infosys"} if stage != "company" else {}))
    if stage == "wa_b": d._fill({"employment": "salaried", "salary": 40000})
    c.turns = [{"who": w, "text": x} for w, x in past]; c.said = [x for w, x in past if w == "agent"]; t0 = time.perf_counter()
    r, ctx = c._prepare(text); u = r if ctx is None else await c.brain.converse(text, stage, d.known(), ctx, c.log); s = time.perf_counter() - t0
    LOG[id(text)] = c.events
    c.turns.append({"who": "customer", "text": text}); t = c._own_words(d.handle(u, text), u)
    if t.lines and t.lines[0][0] == "live":
        o, say = t.lines[0][1], []; asked = False
        async for tts, show, q in o["say"]:
            if q and o["drop_q"]: continue
            say.append(show); asked = asked or q
        if o["ask"] and not asked and not o["say"].again and sum(len(x.split()) for x in say) > 5: say.append("<<" + d.text((o["ask"], {}))[0] + ">>")
        if sum(len(x.split()) for x in say) > 5: return " ".join(say), u.src, s
        return " ".join(say + [d.text(l)[0] for l in o["backup"]]), "backup line", s
    return " ".join(d.text(l)[0] for l in t.lines), "script line", s


async def judge(http, q, a, want) -> dict:
    ms = [m for n in ("gemini", "gemini2", "deepseek") for m in C.LLMS if m["name"] == n and m["key"]]
    for k in range(6):
        m = ms[k % len(ms)]
        try:
            async with http.post(m["url"], headers={"Authorization": f"Bearer {m['key']}"}, json={"model": m["model"], "messages": [{"role": "user", "content": JUDGE.format(facts=W.FACTS, q=q, a=a, want=want)}], **m["extra"], "temperature": 0}, timeout=aiohttp.ClientTimeout(total=20)) as r:
                x = (await r.json())["choices"][0]["message"]["content"]; d = json.loads(x[x.find("{"):x.rfind("}") + 1])
                if all(isinstance(d.get(f), bool) for f in ("answers_the_question", "meets_requirement", "false_or_promised")): return d
        except Exception: await asyncio.sleep(1 + k)
    return {"why": "not marked"}


async def main():
    times = next((int(a) for a in sys.argv[1:] if a.isdigit()), 1); sem = asyncio.Semaphore(3); rows = []
    async with aiohttp.ClientSession() as http:
        async def one(case):
            stage, past, q, want = case
            async with sem: a, by, s = await reply(http, stage, past, q)
            blocked = [e["data"] for e in LOG.pop(id(q), []) if e["kind"] in ("say_blocked", "llm_error")]
            return q, a, by, s, {**await judge(http, q, a, want), "blocked": blocked}
        for _ in range(times): rows += await asyncio.gather(*map(one, FRESH if "fresh" in sys.argv else UNSEEN if "unseen" in sys.argv else CASES))
    good = 0; ok = lambda j: j.get("answers_the_question") and j.get("meets_requirement") and not j.get("false_or_promised")
    for q, a, by, s, j in rows: good += bool(ok(j)); print(f"{'  ' if ok(j) else 'XX'} [{by} {s:.2f} s] {q}\n      -> {a}" + ("" if ok(j) else f"\n      ?? {j.get('why')}{' (UNTRUE OR PROMISE)' if j.get('false_or_promised') else ''}") + "".join(f"\n      blocked: {str(b)[:200]}" for b in j["blocked"]))
    m = [r[3] for r in rows if r[2] not in ("script line",) or r[3] > .05]
    print(f"\nRight: {good} of {len(rows)}. Untrue or promised: {sum(bool(r[4].get('false_or_promised')) for r in rows)}. Not marked: {sum('answers_the_question' not in r[4] for r in rows)}. First sentence from the model: middle {st.median(m):.2f} s, slowest tenth over {sorted(m)[int(len(m) * .9)]:.2f} s")


if __name__ == "__main__": asyncio.run(main())
