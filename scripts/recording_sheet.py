"""The sheet the telecaller reads from: every line the agent plays, once, plus the extras.   python -m scripts.recording_sheet
Makes "Recording sheet.pdf", and data/recording_sheet.json (number -> line), which is needed to cut the recording into lines later."""
import html, json, subprocess, sys, tempfile
from pathlib import Path
from agent import config as C
from agent.script import DIGITS, STATIC, render

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SAMPLE = "Hello sir, good evening! MoneyStar से call है, बस एक minute लगेगा। आपके जो loans चल रहे हैं ना, उनकी monthly EMI थोड़ी कम हो सकती है। अच्छा, आप salaried हैं, या अपना business है? जी, जी, बिल्कुल। कोई tension नहीं है sir, आप आराम से देख लीजिए, फिर बताइए। ठीक है? और हाँ, घर पर भी एक बार पूछ लीजिए, कोई जल्दी नहीं है। मैं कल शाम को call कर लूँगी, तब आराम से बात करते हैं।"
FIRST = "open pitch1 pitch_quick ask_employment ask_company ask_loans a_benefit a_wa_quick a_done k_why_slip q_bot not_interested".split()
MAIN = "open_ soft_ask pitch ask_ a_ b_ c_ wa_ number_ quick_ok again_ callback_ right".split()
SHORT = ["जी sir।", "हाँ जी।", "अच्छा।", "जी, समझ गई।", "ठीक है sir।", "एक second sir।", "जी, बताइए।", "हाँ, सुन रही हूँ।", "हम्म।", "जी, सही बात है।"]
# questions customers really ask that have no approved line yet. Only from facts we already use; MoneyStar has to approve the wording first
NEW = ["हो सकता है sir, पर ये आपकी अभी की EMI और बचे हुए loan पर depend करता है। अगर अभी की EMI पहले से कम है, तो बदलने का फ़ायदा नहीं होगा।",
       "EMI कम होने की guarantee मैं नहीं दे सकती sir. ये आपकी अभी की EMI, बचे हुए loan और profile पर depend करता है।",
       "तो आपका rate पहले से अच्छा है sir. हमारा नौ point नौ नौ percent से शुरू होता है, तो सिर्फ rate के लिए बदलना ठीक नहीं रहेगा।",
       "नौ point नौ नौ percent starting rate है sir. आपका exact rate, profile और CIBIL देखकर lender तय करता है।",
       "Fixed EMI चाहिए, तो Personal Loan ठीक रहता है। कभी कभी पैसा चाहिए, तो Overdraft, जिसमें interest सिर्फ use किए हुए पैसे पर लगता है।",
       "नौ साल में EMI छोटी रहती है sir, पर total interest ज़्यादा हो सकता है। Final offer में दोनों चीज़ें देखकर ही decide कीजिएगा।",
       "नौकरी चली जाए, तो भी EMI देनी होती है sir. ऐसे में lender को पहले ही बता देना अच्छा रहता है, क्योंकि EMI छूटने से CIBIL पर असर पड़ता है।",
       "बिल्कुल sir, आप bank से सीधे भी बात कर सकते हैं। हम बस आपको सही offer तक पहुँचाने में help करते हैं।",
       "Loan lender का होता है sir, MoneyStar का नहीं। तो आपका loan और उसकी शर्तें lender के साथ ही रहती हैं।",
       "नहीं sir, PAN या Aadhaar का number phone पर मत बताइए, मुझे भी नहीं।",
       "कोई बात नहीं sir, गाड़ी चलाते वक़्त बात नहीं करते। मैं बाद में call कर लूँ? कौन सा time ठीक रहेगा?",
       "बार बार call आने के लिए sorry sir. आप कहें, तो मैं आपका number अभी list से हटवा देती हूँ।"]


def parts() -> list[tuple[str, str, list[tuple[str, str]]]]:
    say = lambda i: (i, render(i, "sir")[0]); rest = [i for i in STATIC if i not in FIRST]; main = [i for i in rest if any(i.startswith(m) for m in MAIN)]; asked = [i for i in rest if i not in main and i[:2] in ("q_", "k_")]
    return [("Part 1. Voice sample", "Read this 3 times. Then stay silent for 20 seconds and keep recording: we need the sound of the empty room.", [("sample", SAMPLE)] * 3),
            ("Part 2. Main lines first", "Stop after this part and send it. We check that everything matches before you record the rest.", [say(i) for i in FIRST]),
            ("Part 3. The rest of the call", "", [say(i) for i in main]), ("Part 4. When the customer asks something", "Answer as if they have just asked you.", [say(i) for i in asked]),
            ("Part 5. Small lines and goodbyes", "", [say(i) for i in rest if i not in main and i not in asked]),
            ("Part 6. Short reactions", "Say each one twice, softly, the way you do while listening to someone.", [(f"react_{n}", t) for n, t in enumerate(SHORT)]),
            ("Part 7. Single numbers", "One at a time, in the same tone, as if reading back a phone number.", [(f"digit_{n}", t) for n, t in enumerate(DIGITS)]),
            ("Part 8. New answers", "Wait. Record these only when Sanidhya says the wording is approved.", [(f"new_{n}", t) for n, t in enumerate(NEW)])]


RULES = ["Talk, don't read. Imagine a real customer on the line. Calm, friendly, your normal phone speed.", "Leave 2 full seconds of silence after every line.", "Made a mistake? Pause, then say the whole line again. Don't stop the recording: we keep the last good one.",
         "Say the words exactly as written. If a line feels unnatural to say, mark it and tell us. Please don't change it yourself.", "Quiet room, fan and AC off, phone notifications off. Phone or mic one hand away from your mouth, a little to the side.",
         "Keep the same place, same device and same distance for every part. If you can, finish in one day.", "Use the phone's voice recorder, not a call and not a WhatsApp voice note. Send the original file.", "Take a break and drink water after each part. Start a new recording for each part."]


def main():
    P, n, rows, key = parts(), 0, "", {}
    for title, note, lines in P:
        rows += f"<section><h2>{title}</h2>" + (f"<p class=note>{note}</p>" if note else "")
        for i, t in lines: n += 1; key[n] = {"id": i, "text": t}; rows += f"<div class=l><b>{n}</b><span>{html.escape(t)}</span><i></i></div>"
        rows += "</section>"
    page = f"""<!doctype html><meta charset=utf-8><title>Recording sheet</title><style>@page{{size:A4;margin:15mm 14mm}}body{{font:14.5pt/1.6 'Kohinoor Devanagari','Helvetica Neue',sans-serif;color:#1a1a1a;margin:0}}h1{{font-size:24pt;margin:0 0 2mm}}h2{{font-size:16pt;margin:9mm 0 1mm;break-after:avoid}}
.note{{margin:0 0 2mm;font-size:12pt;color:#8a3b12;break-after:avoid}}.sub{{color:#555;margin:0 0 5mm;font-size:12pt}}ol{{font-size:12.5pt;line-height:1.5;padding-left:7mm}}li{{margin:0 0 1.6mm}}.l{{display:flex;gap:5mm;padding:3mm 0;border-bottom:1px solid #ddd;break-inside:avoid}}.l b{{flex:0 0 10mm;color:#777;font-weight:500;font-size:12pt;padding-top:.6mm}}.l span{{flex:1}}.l i{{flex:0 0 5mm;height:5mm;border:1.2px solid #888;border-radius:1mm;margin-top:1.4mm}}</style>
<h1>Recording sheet</h1><p class=sub>{n} lines, about {round(sum(len(v['text'].split()) for v in key.values()) / 185)} minutes of speaking. Allow 1.5 to 2 hours with breaks. Tick each box when the line is done.</p><h2>Before you start</h2><ol>{''.join(f'<li>{r}</li>' for r in RULES)}</ol>{rows}"""
    out = C.ROOT / "Recording sheet.pdf"
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "s.html").write_text(page); r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={d}/p", "--no-pdf-header-footer", f"--print-to-pdf={out}", f"file://{d}/s.html"], capture_output=True, timeout=60)
    if not out.exists(): sys.exit(r.stderr.decode()[-300:])
    (C.ROOT / "data" / "recording_sheet.json").write_text(json.dumps(key, ensure_ascii=False, indent=1)); print(out, n, "lines"); [print(f"  {t}: {len(l)}") for t, _, l in P]


if __name__ == "__main__": main()
