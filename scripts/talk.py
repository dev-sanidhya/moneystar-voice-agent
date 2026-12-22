"""One long text conversation with the real model, in order, showing what Neha says and how fast.   python -m scripts.talk [rude|english|chat]
Uses about one request per line of the free quota."""
import asyncio, sys, time
import aiohttp
from agent import config as C, writer as W
from agent.call import Call
from agent.nlu import Brain

TALKS = {
 "friend": ["हाँ बोलिए", "मतलब इसमें होगा क्या मेरा, थोड़ा समझाओ", "अच्छा, और ये बाद में EMI बढ़ा तो नहीं दोगे तुम लोग", "मैं salaried हूँ", "दस लाख", "महीने का", "एक startup है, Zepto में हूँ", "हाँ दो loan हैं, HDFC और Axis, total पैंतीस हज़ार जाता है",
            "मैं अपनी salary slip क्यों भेजूँ तुम्हें", "वो तो सब बोलते हैं, फिर data बेच देते हैं", "और अगर मेरे दोनों loan बारह लाख के हों तो EMI कितनी बनेगी", "अभी वाली से कम है क्या", "ठीक है, भेज दो"],
 "rude": ["क्या है, बोलो जल्दी", "यार तुम लोग रोज़ call करते हो, दिमाग खराब कर रखा है", "नौकरी करता हूँ, पचास हज़ार", "तो मेरे लिए है ही नहीं तो call क्यों किया", "Bajaj से हो तुम?", "मेरा CIBIL 600 है, मिलेगा?", "सोचकर बताता हूँ", "हाँ चलो भेज दो"],
 "english": ["Yes, but speak in English please", "Go ahead", "What is the catch here", "I run a small design studio", "Will this hurt my credit score", "हिंदी में बोलिए ना, आसान रहेगा", "कितना time लगेगा इसमें", "ठीक है भेज दीजिए"],
}


class Quiet:
    async def send_str(self, *_): pass


async def main():
    name = next((a for a in sys.argv[1:] if a in TALKS), "friend")
    async with aiohttp.ClientSession() as h:
        c = Call(Quiet(), h, None, Brain(h), "sir", ""); d = c.dlg
        opened = " ".join(d.text(l)[1] for l in d.open().lines); print("NEHA  ", opened)
        c.turns.append({"who": "agent", "text": " ".join(d.text(l)[0] for l in d.last)})
        for x in TALKS[name]:
            if d.ended: break
            t0 = time.perf_counter(); n = len(c.events)
            r, ctx = c._prepare(x)
            u = r if ctx is None else await c.brain.converse(x, d.stage, d.known(), ctx, c.log)
            ms = int((time.perf_counter() - t0) * 1000)
            c.turns.append({"who": "customer", "text": x})
            t = c._own_words(d.handle(u, x), u)
            if t.lines and t.lines[0][0] == "live":
                o, say = t.lines[0][1], []
                async for tts, show, q in o["say"]:
                    if not (q and o["drop_q"]): say.append(show); c.said.append(show)
                if o["ask"] and not o["say"].again and not any(s.endswith("?") for s in say) and any(len(s.split()) > 5 for s in say): say.append("<<" + d.text((o["ask"], {}))[1] + ">>")
                d.asking = any(s.endswith(("?", ">>")) for s in say)
                text, by = " ".join(say) if any(len(s.split()) > 5 for s in say) else " ".join(say) + " BACKUP " + " ".join(d.text(l)[1] for l in o["backup"]), u.src
                d.last = [("free", {"tts": text, "show": text})]
            else:
                text, by = " ".join(d.text(l)[1] for l in t.lines), "recorded"; c.used.update(l[0] for l in t.lines)
            c.turns.append({"who": "agent", "text": text if by != "recorded" else " ".join(d.text(l)[0] for l in t.lines)})
            print(f"\nTHEM   {x}\nNEHA   {text}\n       [{by} {ms} ms, first sentence; {u.intent}/{u.q}; asks {u.asks}; now at {d.stage}{' END ' + d.ended if d.ended else ''}]")
            for e in c.events[n:]: print("       !", e["kind"], str(e.get("data"))[:170])
            await asyncio.sleep(1.0)
if __name__ == "__main__": asyncio.run(main())
