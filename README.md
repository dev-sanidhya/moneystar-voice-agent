# MoneyStar voice agent

Hinglish outbound loan caller ("Sumit") with a browser demo. Speech in: Plivo Mayna. Voice out: Plivo Koyal. Understanding: GPT-6 Luna, with Groq then Gemini as backup (Sarvam-105B also works if its key is set).

Without a Plivo key it runs in test mode: Gemini transcription, Groq or Gemini for understanding, and the Mac's built-in Hindi voice (robotic, never demo with it). Adding the Plivo key switches everything over.

## Run

    .venv/bin/python scripts/setup_keys.py      # once: Plivo token and one LLM key
    .venv/bin/python -m agent.server            # then open http://localhost:8080 in Chrome

The first start generates all script audio once (under Rs 15 of Koyal credit) and saves it in `cache/`. Use headphones or a quiet room.
Fresh setup: `uv venv -p 3.13 .venv && uv pip install -p .venv/bin/python -r requirements.txt`

## How it replies quickly and accurately

- The LLM never writes the pitch. It returns what the customer meant and the details they gave. `agent/dialogue.py` picks the next approved line.
- Approved lines are already recorded in Koyal's voice, so there is no voice delay. Only live text (callback time, read-back number, off-script answers) is generated on the call.
- Obvious replies ("haan", "nahi", "85 hazaar") skip the LLM.
- Thinking starts on partial words, before the final transcript. If the customer goes on, it is thrown away and the two halves are joined.

## Guardrails (in code, not in the prompt)

- **Rates and claims** exist only in `agent/script.py` and `agent/script_en.py`. Off-script answers can't contain a number, promise, question or Roman Hindi (`guard`).
- **Facts:** a salary or EMI is saved only if the customer said that figure, and an EMI can't overwrite a salary. A correction after the offer changes the plan.
- **Consent:** WhatsApp needs a clear yes or "bhej do". "Sochta hoon", "wife se poochkar" and "mat bhejo" never send.
- **Do not call** beats everything else, cancels a queued WhatsApp, and blocks the number for all later calls (`data/do_not_call.txt`, stored as hashes).
- **Who answered:** voicemail gets no pitch. A child or family member hears nothing about loans. A death in the family means no more calls.
- **Money trouble:** he stops selling, says something kind and offers to end the call.
- **Privacy:** OTP, card, Aadhaar and PAN numbers are hidden from the LLM, screen and logs. Logs mask phone numbers, are readable only by the owner, and are deleted after 30 days (`LOG_DAYS`).
- **AI question** is always answered honestly, even when asked along with something else.

## When something breaks

| Failure | What happens |
|---|---|
| LLM slow or down | Backup asked at 0.9 s, keyword rules at 3 s. A provider that fails 3 times rests for 30 s |
| Speech recognition drops | Reconnects. If the final words never arrive, the partial ones are used after 2 s |
| Plivo balance runs out mid-call | He says goodbye instead of going silent |
| Koyal slow or down on a live line | A saved line plays after 2.5 s; phone numbers are read digit by digit from saved clips |
| A bug in our code | The customer hears "sorry, clear nahi aaya" and the question again; the log records it |
| Customer's audio stops or arrives in odd-sized pieces | Silence is filled in and samples stay aligned |
| Server restart | Live calls end properly and their logs are saved |

## Test

    .venv/bin/python -m pytest -q -n 6           # 237 offline tests, about 10 s (20,000 random conversations included)
    .venv/bin/python -m scripts.personas         # 26 improvising customers played by an LLM; also takes A, B, C or names
    .venv/bin/python -m scripts.check_accuracy   # 50 customer replies; add `fresh` for 25 more, `rules` for no LLM
    .venv/bin/python -m scripts.check_hearing    # speech recognition accuracy and delay
    .venv/bin/python -m scripts.check_voice      # how fast Koyal starts speaking
    .venv/bin/python -m scripts.check_pronunciation  # words Koyal may mispronounce; add `en`
    .venv/bin/python -m scripts.simulate         # spoken calls (server must be running); add `phone` for a noisy 8 kHz line
    .venv/bin/python -m scripts.many_calls 30    # 30 calls at once with fake services

`python -m scripts.show_call 3` prints the last three calls. Settings (`VOICE=Aman|Ishaan`, `PACE`, `PORT`, model names) are in `agent/config.py`. Each call is logged in `calls/`, with latency and cost.

## Not in the demo

WhatsApp messages are previews. The phone side (ConVox SIP trunk, transfer to an RM, 8 kHz audio, DND scrubbing, calling hours) comes with the pilot.
