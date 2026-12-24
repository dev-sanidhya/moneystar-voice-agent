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
- Repo (public): github.com/dev-sanidhya/moneystar-voice-agent (main), pushed as dev-sanidhya.

## Load test (23 Dec 2026)
- Real server process against fake speech and model services: 100 calls at once with every reply live all finished, replies about 0.8 s, under half of one Mac core.
- Found and fixed: a cap of 100 outside connections made replies queue at volume. `agent/server.py` now has no cap.
- Not tested: real provider limits, the phone bridge, call recording, a cloud server.

## Voice diagnosis (23 Dec 2026, late evening): measured, nothing in the agent changed yet
- Reference is Raisin (two calls, agent channel only, measured on this Mac). 90% pitch range: Raisin 8.1 and 9.5 semitones, untouched Koyal 12.0, ours today 3.8.
- Untouched Koyal is sing-song: nearly every phrase falls about 6 semitones the same way (tune similarity 0.43; Raisin 0.07 to 0.15).
- `agent/calm.py` over-corrects: `TUNE=0` and `WORDS=.65` leave under half of Raisin's movement. That is the robotic part.
- Candidate fix: take out 60% of the shared fall, keep 80% of the rest, centre on 243 Hz. Gives range 8.3, similarity 0.12. Not yet judged by ear, not built for live lines.
- Koyal has no expressiveness control (pace, volume, seed only) and two Hindi female voices. Processing cannot move a stress that Koyal put on the wrong word.
- Clips: `recordings/samples/compare/`. If the gentle fix fails by ear, stop tuning Koyal and test Sarvam bulbul:v4-flash (`aparna_hi_customer`), Rs 20 per 10,000 characters against Koyal's Rs 6.50.

### Round 2, same evening (samples only, the agent is unchanged)
- Sanidhya: the gentle fix is a little better, still a little sing-song. Aim: a big jump in naturalness that Sanidhya confirms by ear.
- Found by comparing curves: Raisin keeps the body of a phrase easy (about 6 semitones, almost no slope) and flicks up about 9 semitones in the last 0.3 s, on 85% of phrases. Koyal does the reverse. Koyal also gets louder whenever the pitch goes up (link 0.3, Raisin -0.1), which is heard as stress.
- New processor (`talk.py`, kept in the untracked folder `recordings/samples/compare/work/`): easy body, big stresses kept and small ones shrunk, end flick, loudness freed from pitch.
- Text sent without full stops and commas gives a better reading. Sending pieces as questions is worse. Script lines can use the best of 24 seeds (score picked, then check the words).
- Distance to Raisin (1.0 = as near as Raisin's own pieces are to each other), on lines not used for tuning: Koyal 2.56, gentle fix 1.28, new 1.06. A score under 1 means nothing more; only listening decides.
- Koyal credit used: about Rs 13.

### Round 3: round 2 rejected
- Sanidhya: clip 5 was far worse than clip 3, as if several sentences were one. Cause: full stops and commas were removed from the text, and the score did not check sentence breaks. Do not send unpunctuated text and do not use the end flick or `talk.py`. Never judge by the score alone.
- Base is clip 3 (`middle.py`: 60% of the shared fall out, 80% of the rest kept), one change at a time, every sentence break checked. Clips 9 and 10 use the original script.

### Round 4: clip 10 is the right direction ("40 to 50% there"), clip 9 rejected
- The only difference between 9 and 10 is that high words no longer get louder, so loudness is what is heard as emphasis.
- Measured: clip 10 still stressed a syllable about every 1.2 s, very evenly, 3.5 to 4.4 dB above its neighbours (Raisin 2.3 to 2.8, uneven).
- `soften.py` (in `recordings/samples/compare/work/`): lowers the loudness of falsely stressed syllables only, keeps one in three, shortens the drawn-out ones. Pitch range stays at 8.1 semitones. Clip 11 leaves pitch alone; clip 12 is stronger and lowers pitch slightly on those syllables. Not in the agent yet.
- Sanidhya: clip 11's setup is good. Clip 13 is the same with her voice 3 dB lower, background unchanged. Next: build it into the agent once confirmed.
- Introduction is now "मैं नेहा बोल रही हूँ, MoneyStar से, Bajaj Finserv के ... behalf पर।" with a guaranteed stop after her name (`accent.INTRO`, `Rhythm` in `agent/speech.py`). `accent.commas()` used to drop that comma. New wording needs MoneyStar's approval.
- "अच्छा, great sir!" in `ask_company` still has no stop in the saved line; fixed in the clips only.

### Round 5: calmer, less clear, Indian accent (samples only)
- Sanidhya on clips 11 to 13: flat yet overexcited, far too clear, and an accent. "Lower her volume" meant less excitement, not less loudness, so clip 13 is dropped. Aim: a normal customer care voice like the healthcare Raisin calls.
- Measured: ours was 3 to 4 dB stronger at 1 to 2.6 kHz, and about 6 dB sharper in its sharpest moments. Clip 11 had also evened loudness too far.
- `relax.py`: holds back sharp moments, matches the tone to Raisin, less loudness evening (`loud=.25`), room sound from `web/room1` to `room3` 20 dB below her. Clip 14 is an ordinary line, clip 15 adds mobile call compression (about 11 kbps Opus).
- Accent: English words inside Hindi go to Koyal in Devanagari again (`accent.indian`). Clip 16 plays the same line both ways. This reverses the 23 Dec choice of Latin letters. Seed 2 used.
- On a real phone call the network adds its own line sound: do not add clip 15's compression there.

### Round 6: voice of clips 14 and 15 approved, pauses rebuilt (samples only)
- Sanidhya: clips 14 and 15 sound good. Keep that tone. English words must be spoken as English: send them in Latin letters, never in Devanagari (reverses round 5).
- Cause of the bad pauses: `accent.commas()` removed commas and `Rhythm` guessed pauses from silence length. With full punctuation Koyal's own pauses are right (about 0.5 s at full stops, 0.3 s at commas).
- `pause.py`: uses Koyal's word timings (realtime API, `timestamps`) to set each pause by its punctuation and close stray mid-phrase gaps. Long clauses get a comma in the spoken text at a natural breath point.
- Raisin: real pauses 0.35 to 0.5 s, about every 2 s. It probably has soft breaths (sound in 70% of pauses, against 35 to 50% in plain background). Breath sounds are not added.
- EMI: send it as "E M I". As "EMI" the first letter was only 0.08 s and melted into "monthly". Phoneme spans were slower, with a stray sound. Clips 19 (phone line) and 20 (mobile) have it; add this to `accent.spoken` when building in (lines with EMI then need re-recording).
- Clips 17 (phone line) and 18 (mobile). To build in: full punctuation, `pause.py`, `middle`, `calmloud`, `soften(loud=.25)`, `unpush`, `tone`, seed 2.

## Sample call for the client, and the same sound live (23 Dec 2026, late night)
- `recordings/MoneyStar AI Calling Agent - Sample Call.mp3` (1:59, not in git): Sanidhya plays the customer, Neha is the agent's own saved audio, put together with `mix5.py` in `recordings/samples/compare/work/`.
- After several rounds: voice about -30 dB as in the two Raisin calls, background about 22 dB under it (2 dB lower than Raisin's), a light room echo and a softer edge on her voice.
- The demo page now has the same sound: `VOICE`, `ROOM`, `LAYERS` in `web/index.html`, and the echo and softness in `web/handset.wav` (`scripts/make_phone_sound.py`). Measured inside the page: within about 1 dB of the recording.
- On a real phone line the page is not involved: the phone bridge must add the room and set these levels itself.

## Hearing the customer in noise (23 Dec 2026, night)
- Demo problem: people in the room were taken for the customer, and earlier her own echo was. `speech.Gate` judged by loudness alone.
- `agent/ear.py` now asks: is it a voice (Silero), is it her own echo (compared with what is being played), is it the person at the phone (peak level against the room). Without onnxruntime the old Gate still works.
- Scores (`scripts/check_noise.py`, 14 situations it was not tuned on): background let in 15.1 to 0.4 s a minute, false cut-ins 1.5 to 0.2 a scene, end of turn missed or late 21% to 1%, customer heard 98%.
- "Don't call me again" over the opening gets in within about 0.4 to 0.6 s, also with loud echo; about 2 s with a crowd or someone nearby.
- Known limits: a voice right beside the phone within about 8 dB of the customer; the first words over the opening in a crowd. Next step if needed: recognise the customer's voice itself (needs a small speaker model, not downloaded).
- Tested with synthetic voices and noise only. Still to do: real people, a real noisy room, a real phone line.
- Callback times ("कल शाम साढ़े 4 बजे", "साढ़े 4" after "कल") are read by rules, not the model, which had lost them (`nlu.clock`).

## Voice (23 Dec 2026, night): built into the agent
- One path for everything (`Line` in `agent/speech.py`, `agent/shape.py`): saved lines and fresh replies get the same steps with fixed settings from `agent/config.py`, nothing fitted to particular lines. Order: pauses by punctuation from Koyal's word times, part of the shared fall removed, loudness freed from pitch, false stress lowered, sharp moments held back.
- Koyal over its realtime socket, Ritika, seed 2, pace 1.2, full punctuation, English in English letters, EMI as "E M I", one breath in stretches over 12 words (`agent/accent.py`). If the socket fails it falls back to plain HTTP, without word times.
- Fresh replies: first sound 0.4 to 0.8 s, no stalls, mostly inside the 1.15 to 1.6 s human reply gap.
- Measured through the page: saved, other and brand-new lines all match approved clip 19 (pitch 237 to 240 Hz, range 7.6 to 7.8 semitones).
- After the first try on localhost Sanidhya heard her voice, tone and accent change after the opening. Cause: the built-in version let lines drift with Koyal, which says questions up to 3 semitones higher, and nothing held brightness or loudness level from line to line. Averages over many lines had hidden it. Now every line is anchored (`MID_HZ`, `BRIGHT_DB`, `LOUD_DB`; phrases may differ by `PHRASE_LIFT`): 3.2 semitones of wander became 0.55. Always compare line by line.
- Not the cause: her voice itself (same resonance in every line), her speed, the page. Koyal's `continuation` option never took effect in two tries.
- Possible leftover: the script is full of English words, fresh replies are mostly Hindi, which can sound like a different accent.
- `web/handset.wav` is a phone line with a light room echo; her tone is set in `agent/shape.py`, so it is not corrected twice. Between two lines of a turn there is always a full stop (`LINE_GAP_S`).
- Saved: Hinglish lines for "sir". "Ma'am", English and plain Hindi lines are made fresh, with the same sound. After a settings change: `python -m scripts.reshape` (free).
- Removed: `agent/calm.py`, `scripts/calm_voice.py` (copies in `recordings/samples/compare/work/old_agent/`).
- Script: the original approved one (`SCRIPT=client`). Speaking style for live replies: `agent/writer.py`.
- She answers 1.15 to 1.6 s after the customer stops. The page adds the phone line and a room behind her; on a real call the network does the phone part.
- Tried and dropped: unpunctuated text, upward flicks at phrase ends, Devanagari English, flattening the tune, added breaths.

## Next
- Phone bridge (8 kHz), a higher `MAX_CALLS`, monitoring and balance alerts, provider limits in writing, then the load test on the real server.
- Shorter spoken wording for the long script lines, once approved.

## Free real-phone test (researched 23 Dec 2026, not built)
- Goal: ring an Indian number with the agent at no extra telephony cost.
- Recommended: Mac Phone app dials through Sanidhya's iPhone; two BlackHole virtual devices carry the audio; a small bridge script joins them to the existing `/call` socket (16 kHz in, 24 kHz out, no handset sound or room filter). No agent changes.
- Untested: whether macOS lets BlackHole carry call audio. Check that first, before writing the bridge.
- Plivo and Twilio trials are not a free route: Plivo docs need approved business KYC and a Plivo number for India; Twilio trials reach verified numbers only.
- Test only on own or consenting numbers. Loan telemarketing from a personal SIM breaks TRAI rules; the pilot goes through ConVox.

## Real telephony route (researched 23 Dec 2026, not built)
- Sanidhya wants proper telephony, not the iPhone and BlackHole bridge. That route is dropped.
- Recommended: Plivo India number with bidirectional audio streaming to a new adapter on this server. No Asterisk needed. L16 16 kHz matches our input rate.
- Individual KYC needs only Aadhaar through DigiLocker; fixed-line (022/080) review is typically 5 minutes. Number Rs 200/month, calls Rs 0.38/min, Rs 1,000 sign-up credit (not confirmed that credit can pay rent).
- Needs an India data region account (cannot be changed after signup). Both call legs must stay in India.
- Fixed-line numbers allow service and transactional calls only. MoneyStar sales calls need a 140 number with business KYC, or their ConVox SIP trunk.
- Sources: plivo.com/docs/numbers/rent-india-numbers, plivo.com/docs/voice/concepts/india-calling, plivo.com/voice/pricing/in/

## Cloned voice (24 Dec 2026)
- The agent speaks in a cloned voice (Inworld TTS-2), on `main` since 24 Dec. `TTS=plivo` goes back to Koyal. Hearing is still Mayna.
- AI-written answers: approved answers go to the model as hints, every sentence is checked, DeepSeek first with backups.
- For many calls at once: Inworld conversations are closed after each reply, and the model is asked once per sentence.
- Voices, recordings, call logs and keys are never committed. A fresh checkout needs its own voice (`scripts/clone.py`), made only with the speaker's consent.
- Next: phone line connection, saved lines in the chosen voice, a load test with the real services.

## "Say that again" (24 Dec 2026)
- Not heard and not understood are now two things (agent/again.py). Not heard: the very same words again, never a new version. Not understood: the same point in simpler words.
- A "yes" to "can you hear me?" is not consent to send anything.
- Tests: tests/test_again.py. Not tried by voice or on a phone line yet.

## Sound, greeting and background, chosen by ear (24 Dec 2026)
- Pace 0.92 (long lines 0.96, on request 0.84). The voice is mostly the phone sound (`web/handset.wav`) with 0.2 of the clear voice, so S stays clear.
- Final sound after listener feedback: a little sharper (`SHRILL` 1, the pitch is unchanged) and about 3 dB quieter.
- Greetings are made running straight into her name and then cut (`scripts/greetings.py`): made on their own they sound sung.
- Background: a quiet office that drifts at random into others and settles lower after the opening (`scripts/make_backgrounds.py`, `roomSound()` in `web/index.html`). The far-off voices are ready-made AI voices, scrambled.
- `scripts/sample_call.py` makes a sample call with the page's own settings.
- On a real phone line none of the page's sound applies: the bridge must add the background itself.
