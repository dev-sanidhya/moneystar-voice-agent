# Plan.md - MoneyStar voice agent

## What and why
Web demo on Wed 23 Dec 2026 for Sumit Chopra (MS Group / MoneyStar), ahead of a 3-month AI calling pilot (Rs 2/min, 1.5 lakh min/month).
Stack agreed with Atharva: Plivo Mayna (STT) + Koyal (TTS) + GPT-6 Luna or Sarvam-105B.

## Approach
Script-locked state machine; the LLM only classifies and extracts; script audio is pre-generated. See README.md.
Guardrail ideas carried over from ria-voice-agent (do-not-call final, hesitation is not yes, figures checked in code, honest AI disclosure).

## Decisions
- Cascaded stack, not Gemini Live: approved wording and the Rs 2/min price both need it.
- Wording softened where the script promised too much: SCRIPT_CHANGES.md needs MoneyStar's approval.
- Cost per call is only in calls/*.json, never on the demo screen.
- Separate folder and repo, not part of the Agency repo.

## Changes after a real person tried it (22 Dec, close to midnight)
Reported: loop on "dus lakh", lost context, thrown by "salary slip kyun bhejun", stuck in English, didn't know the product, foreign accent in English.
- Product knowledge in one file (agent/knowledge.py, 27 topics). Figures from Bajaj's public pages or placeholders; MoneyStar must confirm (table in SCRIPT_CHANGES.md).
- Figures only ever come from approved lines. The model's own words (guarded) are used for open chat and when the same objection comes back.
- Model sees the last 12 turns. No question more than twice. One check for "a month or a year".
- Language switches both ways, and plain Hindi lines exist. Pace: normal 1.15 (raised from 1.05 on 23 Dec at Sanidhya's request), fast 1.2 (the Koyal maximum), slow 0.92.
- Neha (Koyal Ritika) replaces Sumit; VOICE=Meera is the other choice.
- English words go to the voice in Devanagari (agent/accent.py) because the Hindi voices reject en-IN and read Latin spelling with a foreign accent.
- Tests: 366 offline. Spoken calls with office sound leaking in: friend, curious and english pass, typical reply 0.8 s, longest 2.2 s with free LLM quota used up.
- 23 Dec: smart routing. Script first; the model only when the script has no answer, the same thing comes up again, or the rules aren't sure (Call._prepare, fresh, _unrepeat). Offline replay of past spoken calls: 79% script; hard conversations 44%; plan on 60 to 70%.
- Do not spend Plivo credit on tests: offline tests only unless Sanidhya asks. RECORD_LINES=0 by default.
- Still to build: call recording and 6-month storage (LOG_DAYS is 30 now). Facts are in writer.FACTS and knowledge.py: change both.
- Long parts (over 25 words) always at 1.2x.
- Free quotas can't carry this for real use: Groq gives 100 requests a day per model, and one call needs about 10 to 15. Buy OpenAI credit before the demo.
- 23 Dec: page redesigned with Aperture branding (web/index.html, web/aperture.png; colours and fonts from aperture-edifice-demo). The mark is Neha: gold when she speaks, white when she listens. Captions follow her voice one sentence at a time; the full transcript is in a tab. The socket protocol did not change.
- 23 Dec: echo and noise handling. Echo confirmed by a real call (she said "Sir, aapki", the recogniser heard it back): the bar is much higher for her first 4 s of speech, her own words in a row are ignored, and scraps over the greeting do not stop her. Gate.bar (while she speaks a sound must beat her echo by 2.5 times and last 0.12 s), resume from the cut line, steady volume, sound complaints repeat the line, the model is told what was not heard. Each call log now has `mic` levels: check them first if it happens again.
- Office sound plays in the browser. Mayna turned even faint murmur into words, so agent/speech.py Gate only passes audio at speaking level. This also helps in a noisy demo room.
- The friend's call itself was not in calls/, so the failures were rebuilt from the description (tests/test_live_call.py).

## State (22 Dec 2026, evening, before those changes)
- Hardened the way ria-voice-agent was: gap list from Ria's bugs, code-level fixes, a test per bug, improvising customers, spoken calls, load test.
- 248 offline tests. 26 LLM-played customers: 22 passed on the last full run; the other 4 pass after fixes (not all 26 rerun on the final code).
- Load: 30 calls at once with fake services, all finished, no stalls.
- Plivo connected (22 Dec, 21:45). Koyal first sound 0.07 to 0.17 s; Mayna final text about 0.2 s after speech; 8 of 8 test replies right; 97% of script words survive a Koyal to Mayna round trip.
- Spoken calls on Plivo: typical reply 0.56 to 0.75 s with no LLM available (Groq and Gemini free quotas used up). Not yet timed with an LLM on the Plivo stack.
- Test keys: Groq 8k tokens a minute per model and Gemini 503s make replies slow (up to 3.5 s) when several test calls run together.

## Gemini to Plivo: what changes
- Nothing in the flow, script, guardrails or page. agent/config.py switches when PLIVO_AUTH_TOKEN is set.
- Transcription: gemini-transcribe-live-1 becomes Mayna (PlivoSTT). We detect the pause at 0.25 s and send Finalize; Plivo says about 0.2 s after that.
- Voice: Mac voice becomes Koyal. Script lines are saved audio (about Rs 16 once); live lines stream.
- To check with real keys: Mayna on Hinglish and names, on 8 kHz; Koyal's pronunciation of CIBIL, OD, BT, EMI, and of the English lines.

## LLM choice (22 Dec, late)
- Sanidhya chose GPT-6 Luna over Sarvam for the demo. No free route: OpenAI's free tier doesn't support Luna, and Vercel's free credit doesn't cover it. Cheapest is $5 of OpenAI credit.
- Without that key the demo runs on Groq gpt-oss-20b (free, but 100 requests a day per model and 8k tokens a minute), then Gemini. Today's tests used all 100; they return slowly, about 4 an hour per model. Don't run test scripts on Groq before the demo. Compare speed with scripts/probe_models.

- One paid key, not several free accounts: Groq's terms bar use 'intended to avoid incurring Fees' and sharing accounts. Scripted calls need about 1.3 LLM requests each (max 4), so one free key covers about 25 calls even at the max.
- Script length in Koyal: opening 19 s, main pitch about 55 s. Suggest a shorter version to MoneyStar.

## Next
1. Sanidhya runs scripts/setup_keys.py (Plivo, and OpenAI if bought), restarts, waits for "Ready to call".
2. check_hearing, check_accuracy openai, personas, simulate, simulate phone. Then a real microphone call and listen to every line.
3. MoneyStar confirms the product answers and approves SCRIPT_CHANGES.md, including the English lines, and confirms it may use Bajaj's name.
4. Pilot: ConVox SIP bridge, RM transfer, real WhatsApp sending, server in AWS Mumbai, Plivo auto-recharge and low-balance alert, shared do-not-call list with ConVox, monitoring.
- Private repo: github.com/dev-sanidhya/moneystar-voice-agent (main), pushed as dev-sanidhya.

## Load test (23 Dec 2026)
- Real server process against fake speech and model services: 100 calls at once with every reply live all finished, replies about 0.8 s, under half of one Mac core.
- Found and fixed: a cap of 100 outside connections made replies queue at volume. `agent/server.py` now has no cap.
- Not tested: real provider limits, the phone bridge, call recording, a cloud server.

## Voice (23 Dec 2026)
- Koyal, Ritika, seed 7, pace 1.2. English words stay in Latin letters inside Hindi; all-English sentences are respelt for the Indian accent (`agent/accent.py`).
- Pauses only at real breaks, about 0.45 s, never closer than 1.1 s (`Rhythm` in `agent/speech.py`). Anything over 25 words is always at 1.2, whatever the base pace.
- Pitch movement cut to 80% (`agent/calm.py`), in saved and live lines. A live line starts in about 0.65 s.
- She answers 1.15 to 1.6 s after the customer stops. Live replies are 1 or 2 sentences, about 25 words.
- The page adds the phone's tone (`web/handset.wav`) and a room behind her in three layers that do not repeat (`scripts/make_phone_sound.py`). On a real call the network does the phone part, so the phone bridge must not add it.
- Tried and dropped: added breaths, telephone coding, extra muffling, synthetic wind noise. Each made her sound less natural.
- Recorded: Hinglish lines for "sir". "Ma'am", plain Hindi and English are made live.

## Next
- Phone bridge (8 kHz), a higher `MAX_CALLS`, monitoring and balance alerts, provider limits in writing, then the load test on the real server.
- Shorter spoken wording for the long script lines, once approved.
