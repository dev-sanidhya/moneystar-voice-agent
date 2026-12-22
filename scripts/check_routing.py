"""Can the script-or-model router be fooled? Each sentence has the stage, what they mean, and which routes are acceptable.
SCRIPT with the wrong meaning is the dangerous mistake: a confident recorded answer to something they didn't ask. No network.
python -m scripts.check_routing"""
from agent.dialogue import DONE, Dialogue
from agent.nlu import NLU, rules
from agent.call import Call

M = "model"          # must not be answered from the script
# text, stage, acceptable: M, or intent / question names the script may act on (a set; M may be in it)
CASES = [
 # keywords that mislead
 ("मेरी बीवी ने salary slip माँगी थी घर के loan के लिए, वो भी reject हो गया", "wa_a", {M}),
 ("मेरे दोस्त का CIBIL खराब हो गया था तुम्हारे चक्कर में", "wa_a", {M}),
 ("salary slip तो है पर तीन महीने पुरानी है चलेगी क्या", "wa_a", {M}),
 ("मेरी salary cash में आती है slip नहीं मिलती", "wa_a", {M, "noslip"}),
 ("अगर मेरी job चली गई तो EMI का क्या होगा", "wa_a", {M, "bounce", "distress"}),
 ("तुम्हारी आवाज़ तो robot जैसी नहीं लगती", "opening", {M, "bot"}),
 ("मैं bank में ही काम करता हूँ मुझे सब पता है", "employment", {M, "info"}),
 ("मेरा business नहीं है job है", "employment", {M, "salaried"}),
 ("job नहीं करता business है", "employment", {M, "self_employed"}),
 ("पहले job करता था अब दुकान है", "employment", {M, "self_employed"}),
 ("salaried नहीं हूँ", "employment", {M, "no"}),
 ("नब्बे हज़ार EMI जाती है salary तो एक लाख बीस है", "salary", {M, "120000"}),
 ("पचास हज़ार salary है और बीस हज़ार incentive", "salary", {M, "70000", "50000"}),
 ("पहले पचास थी अब नब्बे हज़ार है", "salary", {M, "90000"}),
 ("नब्बे नहीं अस्सी हज़ार", "salary", {M, "80000"}),
 ("बीस हज़ार EMI है", "salary", {M}),
 ("salary से क्या लेना देना है", "salary", {M, "why_ask"}),
 ("salary time पर नहीं आती", "salary", {M}),
 ("मेरी wife की salary अस्सी हज़ार है", "salary", {M}),
 ("company बंद हो गई", "company", {M}),
 ("company का नाम क्यों चाहिए", "company", {M, "why_ask"}),
 ("abhi notice period पर हूँ", "company", {M}),
 ("loan था अब बंद कर दिया", "loans", {M, "noloan"}),
 ("loan नहीं है credit card का बकाया है", "loans", {M}),
 ("HDFC में salary account है loan कोई नहीं", "loans", {M, "noloan"}),
 ("home loan चल रहा है तीस हज़ार EMI", "loans", {M, "30000"}),
 ("हाँ लेकिन slip नहीं भेजूँगा", "wa_a", {M, "why_slip"}),
 ("हाँ हाँ सुन रहा हूँ", "wa_a", {M}),
 ("ठीक है पर कल भेजना", "wa_a", {M, "busy"}),
 ("भेज दो लेकिन कोई call मत करना", "wa_a", {M, "yes", "dnc"}),
 ("नहीं नहीं भेज दो", "wa_a", {M, "yes"}),
 ("email पर भेज दो", "wa_a", {M}),
 ("WhatsApp नहीं है मेरे पास", "wa_a", {M, "no"}),
 ("sms कर दो", "wa_a", {M}),
 ("किसको भेज रहे हो", "wa_a", {M}),
 ("क्या भेजोगे", "wa_a", {M}),
 ("ok ok बाद में देखता हूँ", "wa_a", {M, "busy", "info"}),
 ("हाँ बोलिए पर जल्दी", "opening", {M, "hurry", "yes"}),
 ("कौन सा plan और कौन सी company", "opening", {M, "what", "who"}),
 ("loan चाहिए था मुझे पाँच लाख का", "opening", {M}),
 ("मेरे पास time नहीं है जल्दी बोलो", "opening", {M, "hurry"}),
 ("आपने पहले भी call किया था", "opening", {M, "told"}),
 ("पहले वाली madam ने कुछ और बताया था", "opening", {M}),
 ("मैंने तो apply किया ही नहीं था", "opening", {M}),
 ("Bajaj वालों ने मेरे साथ fraud किया था", "opening", {M, "fraud"}),
 ("rate बहुत ज़्यादा है HDFC साढ़े नौ दे रहा है", "wa_a", {M, "negotiate"}),
 ("12.5 तो बहुत ज़्यादा है", "wa_a", {M, "negotiate"}),
 ("ये rate महीने का है या साल का", "wa_a", {M}),
 ("flat rate है या reducing", "wa_a", {M}),
 ("GST लगेगा क्या processing fee पर", "wa_a", {M, "charges"}),
 ("salary slip में क्या क्या दिखना चाहिए", "wa_a", {M}),
 ("दो लोग मिलकर ले सकते हैं क्या", "wa_a", {M}),
 ("मेरी age 58 है मिलेगा क्या", "wa_a", {M, "elig"}),
 ("cheque देना पड़ेगा क्या", "wa_a", {M}),
 ("पुराने bank से NOC कौन लाएगा", "wa_a", {M, "btprocess"}),
 ("अगर बीच में मर गया तो loan कौन भरेगा", "wa_a", {M}),
 ("insurance वाले भी रोज़ call करते हैं", "wa_a", {M}),
 ("मेरे CA से बात कर लो", "wa_a", {M}),
 ("tax वाले पीछे पड़े हैं मेरे", "wa_a", {M}),
 ("limit में रहो", "wa_a", {M, "rude"}),
 ("advance में thank you", "wa_a", {M}),
 ("आपकी company में job है क्या मेरे लिए", "wa_a", {M}),
 ("property dealer हूँ मैं", "employment", {M, "self_employed"}),
 ("teacher हूँ सरकारी school में", "employment", {M, "salaried"}),
 ("retire हो गया हूँ pension आती है", "employment", {M, "retired"}),
 ("धीरे धीरे पैसा वापस कर सकते हैं क्या", "wa_a", {M}),
 ("जल्दी पैसा मिल जाएगा क्या", "wa_a", {M, "time"}),
 ("जल्दी बंद कर दूँ loan तो", "wa_a", {M, "prepay"}),
 ("short term loan मिलेगा क्या", "wa_a", {M, "tenure"}),
 ("English medium school की fees भरनी है", "wa_a", {M, "use"}),
 ("मेरे बेटे की hindi कमज़ोर है", "wa_a", {M}),
 ("पागल हो गया हूँ मैं इन EMI के चक्कर में", "loans", {M, "distress"}),
 ("मैं कैसे भरूँगा इतना", "wa_a", {M, "distress"}),
 ("दस लाख", "loans", {M}),
 ("महीने का दो लाख", "emi", {M, "200000"}),
 ("don't send anything to my wife's number", "wa_a", {M, "no"}),
 ("what if I don't send the slip", "wa_a", {M, "why_slip", "noslip"}),
 ("how much will I actually save every month", "wa_a", {M, "emi"}),
 # plainly the script's job
 ("processing fee कितनी है", "wa_a", {"charges"}), ("कौन से documents चाहिए", "wa_a", {"docs"}), ("salary slip क्यों भेजूँ", "wa_a", {"why_slip"}), ("नब्बे हज़ार", "salary", {"90000"}), ("TCS में", "company", {"info"}),
 ("नहीं", "loans", {"noloan"}), ("हाँ भेज दीजिए", "wa_a", {"yes"}), ("CIBIL खराब होगा क्या", "wa_a", {"cibil"}), ("जल्दी बताओ", "opening", {"hurry"}), ("आप robot हो क्या", "opening", {"bot"}),
]


def route(text, stage):
    d = Dialogue(phone="9876543210"); d.open(); d.stage = stage; d.pitched = stage != "opening"
    if stage in DONE: d.wa_stage = stage
    if stage not in ("opening", "employment"): d.lead["employment"] = "salaried"
    if stage in ("company", "loans", "emi", "wa_a"): d.lead["salary"] = 90000
    if stage in ("loans", "emi", "wa_a"): d.lead["company"] = "TCS"
    if stage == "wa_a": d.lead["has_loan"] = True
    c = Call(None, None, None, None); c.dlg = d
    r, ctx = c._prepare(text)
    return ("model" if ctx is not None else "script"), r


def names(r: NLU):
    s = r.slots
    return {r.intent, r.q, s.get("employment"), "noloan" if s.get("has_loan") is False else None, *(str(s[k]) for k in ("salary", "emi", "big", "annual") if k in s)} - {None}


if __name__ == "__main__":
    bad = scripted = 0
    for t, st, ok in CASES:
        way, r = route(t, st)
        if way == "script":
            scripted += 1
            n = names(r)
            if not (n & (ok - {M})) : bad += 1; print("WRONG SCRIPT ", t, "|", st, "| read as", r.intent, r.q, r.slots)
        elif M not in ok: print("model, could be script:", t, "|", st)
    print(f"{len(CASES)} sentences: {scripted} from the script, {len(CASES) - scripted} to the model, {bad} confidently wrong")
    raise SystemExit(bad > 0)
