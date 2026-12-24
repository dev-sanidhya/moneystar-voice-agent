# MoneyStar voice agent, cloned voice

A copy of `../moneystar-voice-agent` that speaks in a voice cloned from one short recording by Inworld TTS-2 (`agent/inworld.py`). Hearing is still Plivo Mayna. The original is not touched and both can run at once: this one is on port 8081.

## Run

    .venv/bin/python -m scripts.bakeoff keys                                     # once: Inworld key (skip the Svara questions)
    .venv/bin/python -m scripts.clone check voice.m4a                            # free: is the recording good enough?
    .venv/bin/python -m scripts.clone add speaker voice.m4a consent="who, when"   # make the voice and a test clip, about Rs 1
    .venv/bin/python -m agent.server                                             # then open http://localhost:8081 in Chrome
    .venv/bin/python -m scripts.time_replies                                     # how long customers wait, about Rs 6 of the voice

Nothing has to be recorded first: every line can be made live. `python -m scripts.clone prepare` saves the fixed lines, about Rs 30. What to read out for a sample: `RECORDING_SCRIPT.md`.
After choosing or changing a voice: `python -m scripts.greetings` (natural greetings), then `scripts.clone prepare`. `python -m scripts.make_backgrounds` rebuilds the office sounds, `python -m scripts.sample_call` makes a sample call.

Tests: `.venv/bin/python -m pytest -n 8`. `TTS=plivo` goes back to Koyal, `TTS=sarvam` to the rejected Sarvam voice.
India servers (Enterprise plan): set `INWORLD_HTTP=https://api.in.inworld.ai` and the new key in `.env`, then make the voice again.

The rest of this file comes from the original project. What it says about Koyal's sound (pauses, tune, stress, spelling) does not apply to a cloned voice.

## How it replies quickly and accurately

- **Script first.** If the rules are certain what the customer meant and the recorded answer hasn't been used yet, it plays at once: no model call.
- **The model steps in** (`agent/writer.py`) when the script has no answer, when the same thing is asked again, or when the rules aren't sure. It sees the whole conversation and starts speaking after its first sentence. Then the call goes back to the script.
- **"Say that again"** (`agent/again.py`): did not hear and did not understand are different. *Not heard* ("क्या बोला?", "आवाज़ नहीं आई", the same question word for word straight after the answer): the very same words and sound again, no model and nothing new to pay. The second time is slower; the third time, a bad line ends in a callback, otherwise she explains. *Not understood* ("समझ नहीं आया", "मतलब?"): the saved simple version first, then the model explains her last answer in new words. None of these ever counts as a yes.
- If the model is down, a recorded fact may play one second time, then she offers the advisor. `LLM_ALWAYS=1` makes the model write everything.
- `agent/dialogue.py` still decides where the call goes, what is sent and when it ends.
- Every sentence is checked before it is spoken: real figures only, no promises, no OTP requests, nothing she has already said. If none survive, or the model takes over 2.8 s, the approved recorded line plays.
- Gemini Flash-Lite answers first; if it is slow, Qwen on Groq and others are asked too. `LLM_SPEAKS=0` goes back to approved lines only.
- She speaks at 1.2 throughout, with pauses only at real breaks, set by `Rhythm` in `agent/speech.py` and the rhythm settings in `agent/config.py`. She answers 1.15 to 1.6 s after the customer stops (`REPLY_GAP=0,0` for as fast as possible).
- Thinking starts on partial words, before the final transcript. If the customer goes on, it is thrown away and the two halves are joined.

## How she holds a conversation

- **Knows the product:** `agent/knowledge.py` holds 27 topics (what's included and not, eligibility, limits, fees, top-up, prepayment, missed EMI, balance transfer steps, documents, privacy and more). EMI questions are worked out from the amount the customer says.
- **Remembers:** the model gets the last 12 turns and every fact so far. "Abhi toh bataya" makes her look it up, apologise and move on.
- **Never loops:** no question is asked more than twice, and the second time it's in other words. "Dus lakh" gets one check (a month or a year?), then she moves on.
- **Handles objections:** "salary slip kyun bhejun" gets a reason, and a second refusal gets the form that needs no slip. Rudeness is met calmly; a customer who stays annoyed is offered the way out. Only real swearing ends the call.
- **Follows instructions:** "jaldi batao" means shorter lines for the rest of the call, "dheere" slows down, and Hindi or English switches at once, both ways.
- **English words:** sent in English letters, with full punctuation. EMI goes as "E M I". Long stretches get one breath at a natural place (`agent/accent.py`).
- **Sounds like Plivo's own samples:** same spelling and seed (`SEED=7`) as the Ritika recordings on plivo.com.
- **Sounds like a phone call:** the page plays her through `web/handset.wav` (a phone's tone and tiny echo) with a room behind her: three layers of different lengths that repeat only after about 58 hours. Both come from `scripts/make_phone_sound.py`. The background can be turned off. On a real call the network does the phone part.
- **Two scripts:** `SCRIPT=client` (default, the original approved wording) or `SCRIPT=relaxed` (test wording in `agent/script_relaxed.py`, not approved).
- **One voice for everything:** saved lines and fresh replies go through the same steps (`Line` in `agent/speech.py`, `agent/shape.py`) with fixed settings (`agent/config.py`): pauses by punctuation, less of Koyal's repeating tune, no false stress, no sharp moments. After changing a setting: `python -m scripts.reshape` (free).

## Guardrails (in code, not in the prompt)

- **Rates and claims** come only from the facts in `agent/writer.py` (`FACTS`), which must match `agent/script.py`, `agent/script_en.py` and `agent/knowledge.py`. Every sentence with an unknown figure or a promise is dropped (`writer.check`).
- **Facts:** a salary or EMI is saved only if the customer said that figure, and an EMI can't overwrite a salary. A correction after the offer changes the plan.
- **Consent:** WhatsApp needs a clear yes, given after she has actually asked, or "bhej do". "Sochta hoon", "wife se poochkar" and "mat bhejo" never send.
- **Do not call** beats everything else, cancels a queued WhatsApp, and blocks the number for all later calls (`data/do_not_call.txt`, stored as hashes).
- **Who answered:** voicemail gets no pitch. A child or family member hears nothing about loans. A death in the family means no more calls.
- **Money trouble:** she stops selling, says something kind and offers to end the call.
- **Privacy:** OTP, card, Aadhaar and PAN numbers are hidden from the LLM, screen and logs. Logs mask phone numbers, are readable only by the owner, and are deleted after 30 days (`LOG_DAYS`).
- **AI question** is always answered honestly, even when asked along with something else.

## When something breaks

| Failure | What happens |
|---|---|
| LLM slow or down | Backup asked at 0.9 s, keyword rules at 3 s. A provider that fails 3 times rests for 30 s |
| LLM quota used up | Rested for 20 s; clear answers from keyword rules go out by 1.6 s |
| Her own voice comes back through the speakers | `agent/ear.py` knows what she is saying at each moment, learns how late and how loud it comes back, and ignores it. A customer talking over it still gets through. `mic` in the call log shows what it learned |
| Noise, or people talking near the customer | A speech detector (`agent/vad.onnx`, Silero, MIT licence) drops fans, traffic, horns and clatter. Voices well below the customer's level count as the room. Limit: someone right beside the phone, nearly as loud |
| Noise still cuts her off | She carries on from the line that was cut |
| Murmur or office sound reaches the microphone | Anything below speaking level is sent to the recogniser as silence |
| Speech recognition drops | Reconnects. If the final words never arrive, the partial ones are used after 2 s |
| Plivo balance runs out mid-call | She says goodbye instead of going silent |
| Koyal slow or down on a live line | A saved line plays after 2.5 s; phone numbers are read digit by digit from saved clips |
| A bug in our code | The customer hears "sorry, clear nahi aaya" and the question again; the log records it |
| Customer's audio stops or arrives in odd-sized pieces | Silence is filled in and samples stay aligned |
| Server restart | Live calls end properly and their logs are saved |

## Test

    .venv/bin/python -m pytest -q -n 6           # 525 offline tests, about 20 s (20,000 random conversations included)
    .venv/bin/python -m scripts.personas         # 26 improvising customers played by an LLM; also takes A, B, C or names
    .venv/bin/python -m scripts.check_accuracy   # 50 customer replies; add `fresh` for 25 more, `rules` for no LLM
    .venv/bin/python -m scripts.check_hearing    # speech recognition accuracy and delay
    .venv/bin/python -m scripts.check_voice      # how fast Koyal starts speaking
    .venv/bin/python -m scripts.check_pronunciation  # words Koyal may mispronounce; add `en`
    .venv/bin/python -m scripts.simulate         # spoken calls (server must be running); add `phone` for a noisy 8 kHz line, `office` for background sound
    .venv/bin/python -m scripts.check_routing    # 88 tricky sentences: script or model? free, no network
    .venv/bin/python -m scripts.talk friend      # a long text conversation with the real model; also rude, english
    .venv/bin/python -m scripts.make_office      # rebuild the office sound from recordings/, free
    .venv/bin/python -m scripts.make_phone_sound  # rebuild the phone and room sound, free
    .venv/bin/python -m scripts.many_calls 30    # 30 calls at once with fake services

`python -m scripts.check_noise` scores noise and echo on made-up calls (free). `python -m scripts.simulate in=crowd:10 echo dnc` phones the running agent from a noisy place (crowd, traffic, fan, nearby, clatter; uses credit).

`python -m scripts.show_call 3` prints the last three calls. Settings (`VOICE=Ritika|Meera`, `PACE`, `PACE_FAST`, `PORT`, model names) are in `agent/config.py`. Each call is logged in `calls/`, with latency and cost.

## Not in the demo

WhatsApp messages are previews. The phone side (ConVox SIP trunk, transfer to an RM, 8 kHz audio, DND scrubbing, calling hours) comes with the pilot.
