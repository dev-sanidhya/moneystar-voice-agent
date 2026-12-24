"""One live call: turn taking, interruptions, latency, logging. Browser <-> this <-> Mayna / LLM / Koyal."""
from __future__ import annotations
import random, asyncio, copy, json, re, time, uuid
from collections import Counter
from datetime import datetime
import numpy as np
from . import config as C, numbers as N
from . import again as A
from .dialogue import AGAIN, ANSWERS, RE_ASK, Dialogue, Turn
from . import writer as W
from .nlu import Brain, NLU, once_more, asks_too, several, topics, STOPWORDS, is_backchannel, rules, toks, fallback
from . import store
from .script import DIGITS, DIGITS_EN, render
from .accent import spoken
from .speech import STT, Voice

R_HOURS = re.compile(r"(office|ऑफिस|दफ़्तर).{0,30}(खुल|बंद|time|कब|open|close)|saturday|sunday|शनिवार|रविवार|संडे", re.I)      # opening hours: not in our facts, so not the "who we are" line
HESITANT = set("और aur तो toh to लेकिन lekin मतलब matlab कि ki मगर but and or या ya because क्योंकि um umm uh अम्म उम्म वो woh जो actually basically की का के में mein मेरी मेरा meri mera i my is था हम्म्म like".split())
SHORT_ANSWER_END = {"में", "mein", "का", "की", "के", "ka", "ki"}
DISPUTES = {"why_slip", "why_ask", "benefit", "fraud", "source", "why", "negotiate", "rude", "privacy", "cancel", "smalltalk", "guarantee", "told", "hurry", "slow", "lang", "bot", "distress", "sensitive", "offtopic", "explain"}      # asked twice, these are doubts or demands: a replay would sound deaf
COMPLETE = re.compile(r"(\?|है|हैं|हूँ|हूं|था|थी|hai|hoon|नहीं|दो|दीजिए|दीजिये|करना|चाहिए|रुपये|रुपए|हज़ार|हजार|लाख|thousand|lakh)\W*$", re.I)


class Call:
    def __init__(self, ws, http, voice: Voice, brain: Brain, title="sir", phone=""):
        self.ws, self.voice, self.brain = ws, voice.for_call() if voice else None, brain
        self.id = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
        self.dlg = Dialogue(title, phone)
        self.stt = STT(http, self.on_stt, self.log)
        self.stt.playing = lambda: self.speaking
        self.stt.sound = self.sounding
        self.marks: list[int] = []           # where each recorded line starts in the audio
        self.cut: list | None = None         # the lines she never got to say when something cut her off
        self.t0 = time.perf_counter()
        self.events: list[dict] = []
        self.turns: list[dict] = []
        self.latency: list[int] = []
        # speaking
        self.seq = 0
        self.speaking = False
        self.speak_task: asyncio.Task | None = None
        self.sent_bytes = 0
        self.now_pcm = bytearray()           # her voice in this reply, so that its echo can be told from the customer
        self.play_start = 0.0
        self.now_text = ""
        self.pace = ""
        self.heard: dict[int, str] = {}      # her turns in the script she speaks (Devanagari), which is what the model should copy
        self.live_chars = 0                  # characters Koyal had to speak live, for the cost
        self.spoke: dict[str, bytes] = {}    # the sound of her last live sentences: "say that again" plays them as they were, free
        self.used: Counter = Counter()     # how often each recorded line was used
        self.said: list[str] = []            # every sentence she has spoken, so she never says it again
        self.end_after = False
        # listening
        self.pending = ""
        self.speech_end: float | None = None
        self.eval_task: asyncio.Task | None = None
        self.user_talking = False
        self.undo: tuple | None = None
        self.early: tuple[str, str, asyncio.Task] | None = None  # (words, stage, thinking in progress)
        self.last_activity = time.perf_counter()
        self.silences = 0
        self.patience = C.SILENCE_S
        self.fillers = 0
        self.done = asyncio.Event()
        self.outcome: str | None = None
        self.llm_calls = 0
        self.phone = phone
        self.interim = ""        # words heard but not final yet
        self.saved = asyncio.Event()
        self.broken = 0
        self.warned = False

    # ---- plumbing
    def log(self, kind: str, data=None):
        self.events.append({"t": round(time.perf_counter() - self.t0, 3), "kind": kind, **({"data": data} if data is not None else {})})

    async def send(self, **kw):
        try: await self.ws.send_str(json.dumps(kw, ensure_ascii=False))
        except (ConnectionError, RuntimeError): self.finish("hangup")

    def finish(self, outcome: str):
        if not self.done.is_set():
            self.outcome = self.outcome or outcome
            self.stt.close()
            self.done.set()

    def sounding(self, n: int):
        """The n samples (16 kHz) of her voice that the customer's speaker is playing right now. None: she is silent."""
        if not self.speaking or not self.play_start: return None
        i, k = int((time.perf_counter() - self.play_start) * C.OUT_RATE), n * 3 // 2
        a = np.frombuffer(bytes(self.now_pcm[2 * i:2 * (i + k)]), "<i2").astype(float)
        return np.interp(np.arange(n) * 1.5, np.arange(k), a) if len(a) == k else None

    def remaining(self) -> float:
        """Seconds of agent audio the customer has not heard yet."""
        if not self.speaking: return 0.0
        total = self.sent_bytes / 2 / C.OUT_RATE
        return max(0.0, total - (time.perf_counter() - self.play_start)) if self.play_start else total

    async def state(self):
        d = self.dlg
        lead = {k: v for k, v in d.lead.items() if k != "whatsapp"}
        if d.lead.get("whatsapp"): lead["whatsapp"] = "..." + d.lead["whatsapp"][-4:]
        await self.send(t="state", stage=d.stage, case=d.wa_stage, lead=lead, ended=d.ended)

    # ---- speaking
    async def say(self, turn: Turn, speech_end: float | None = None, meta: dict | None = None):
        await self.stop_speaking()
        if not turn.lines:
            if turn.end: self.finish(turn.end)
            return
        self.seq += 1
        if self.voice: await self.voice.new_reply()
        self.marks, self.cut = [], None
        self.speaking, self.sent_bytes, self.play_start, self.now_pcm = True, 0, 0.0, bytearray()
        self.end_after = bool(turn.end)
        if turn.end: self.outcome = turn.end
        live = turn.lines[0][1].get("say") if turn.lines[0][0] == "live" else None
        if live is None and not turn.replay and turn.lines[0][0] != "silence1": self.dlg.asking = True
        pairs = [self.dlg.text(l) for l in turn.lines] if live is None else []
        for l in turn.lines if live is None and not turn.replay else (): self.used[l[0]] += 1
        for p in pairs if not turn.replay else (): self.said += [x for x in re.split(r"(?<=[।?!])\s+|(?<=\.)\s+", p[0]) if x]
        self.now_text = " ".join(p[0] for p in pairs)
        show = " ".join(p[1] for p in pairs)
        rec = {"who": "agent", "lines": [l[0] for l in turn.lines], "text": N.redact(show), "t": round(time.perf_counter() - self.t0, 2), **({"replay": True} if turn.replay else {}), **(meta or {})}
        self.turns.append(rec)
        self.heard[id(rec)] = self.now_text
        if live is None: await self.send(t="agent", seq=self.seq, text=show)
        self.pace = "slow" if turn.slow else self.dlg.pace
        self.speak_task = asyncio.create_task(self._speak(self.seq, [p[0] for p in pairs], speech_end, rec, turn.lines) if live is None else self._speak_live(self.seq, live, turn.lines[0][1], speech_end, rec))
        for a in turn.actions:
            if a["type"] == "do_not_call": store.add_dnc(self.phone)
            self.log("action", {**a, "to": "..." + a["to"][-4:]} if a.get("to", "")[-4:].isdigit() else a)
            await self.send(t="action", **a)
        await self.state()

    async def _pcm(self, seq: int, pcm: bytes):
        head = seq.to_bytes(4, "little")
        for i in range(0, len(pcm), 48000):
            await self.ws.send_bytes(head + pcm[i:i + 48000])
        self.sent_bytes += len(pcm)
        if seq == self.seq: self.now_pcm += pcm

    async def _speak_live(self, seq: int, say, opt: dict, speech_end, rec):
        """Speak the model's reply sentence by sentence while it is still being written."""
        shown, asked, heard = [], False, []

        async def lines():
            nonlocal asked
            async for tts, show, is_q in say:
                if is_q and opt.get("explain") and not shown: continue      # the explanation was blocked: a bare question is no answer to "I don't follow"
                if is_q and opt.get("drop_q"): continue          # it asked for something we already have, or can't ask yet
                asked = asked or is_q
                if is_q: self.dlg.asking = opt["asks_ok"]
                yield tts, show
            if opt.get("ask") and not asked and not say.again and sum(len(x.split()) for x in shown) > 5:
                self.dlg.asking = True
                yield self.dlg.text((opt["ask"], {}))
        try:
            async for tts, show in lines():
                heard.append(tts); shown.append(show); self.said.append(show)
                self.now_text = " ".join(heard)
                rec["text"] = self.heard[id(rec)] = N.redact(" ".join(shown))
                if not self.dlg.pace and (opt.get("long") or sum(len(x.split()) for x in shown) > C.LONG_WORDS): self.pace = "fast"
                self.dlg.last = [("free", {"tts": a, "show": b}) for a, b in zip(heard, shown)]
                await self.send(t="agent" if len(shown) == 1 else "agent_more", seq=seq, text=show)
                await self._speak(seq, [tts], speech_end if len(shown) == 1 else None, rec, [("free", {})], done=False)
            if sum(len(x.split()) for x in shown) <= 5:            # nothing but "achha sir" survived the checks: the approved lines
                self.dlg.asking = True
                pairs = [self.dlg.text(l) for l in opt["backup"]]
                self.now_text = self.heard[id(rec)] = " ".join(p[0] for p in pairs)
                rec["text"] = " ".join(shown + [p[1] for p in pairs])
                rec["lines"] = [l[0] for l in opt["backup"]]
                self.used.update(rec["lines"])
                self.dlg.last = list(opt["backup"])
                await self.send(t="agent_more" if shown else "agent", seq=seq, text=" ".join(p[1] for p in pairs))
                return await self._speak(seq, [p[0] for p in pairs], speech_end, rec, opt["backup"])
            await self._speak(seq, [], None, rec, [])
        except (ConnectionError, RuntimeError): self.finish("hangup")
        finally: say.close()

    async def _speak(self, seq: int, texts: list[str], speech_end, rec, lines, done=True):
        first = True

        async def out(pcm):
            nonlocal first
            if first:
                first = False
                if speech_end and self.dlg.pace != "fast":      # nobody answers the instant the other person stops. If they go on talking, this is cancelled
                    await asyncio.sleep(max(0, speech_end + random.uniform(*C.REPLY_GAP_S) - time.perf_counter()))
                self.play_start = self.play_start or time.perf_counter()
                if speech_end:
                    ms = int((self.play_start - speech_end) * 1000)
                    rec["latency_ms"] = ms
                    self.latency.append(ms)
                    await self.send(t="latency", ms=ms, by=rec.get("by"))
            await self._pcm(seq, pcm)
        gap = lambda t: b"\0\0" * int(C.OUT_RATE * random.uniform(*C.LINE_GAP_S))
        try:
            for i, text in enumerate(texts):
                if done: self.marks.append(self.sent_bytes)
                pace = self.pace or ("fast" if len(text.split()) > C.LONG_WORDS else "")     # long lines always go faster
                b = self.voice.cached(text, pace) or (None if self.pace == "slow" else self.spoke.get(text))
                if b:
                    await out(b)
                else:
                    spoke, whole = False, b""
                    self.live_chars += len(spoken(text))
                    try:
                        it = self.voice.stream(text, pace).__aiter__()
                        c = await asyncio.wait_for(it.__anext__(), C.TTS_FIRST_S)
                        spoke, whole = True, c
                        await out(c)
                        async for c in it: whole += c; await out(c)
                        self.spoke[text] = whole
                        while len(self.spoke) > 6: del self.spoke[next(iter(self.spoke))]
                    except (ConnectionError, asyncio.CancelledError): raise
                    except Exception as e:  # voice service failed on live text: saved audio instead of dead air
                        self.log("tts_error", repr(e)[:200])
                        if not spoke:
                            same = self.voice.cached(text) or self.voice.cached(text, "fast") or self.spoke.get(text)      # these very words, at another pace
                            for b in [same] if same else self.saved_audio(lines[i][0]): await out(b)
                if i < len(texts) - 1: await out(gap(text))
            if not done: return await self._pcm(seq, gap(texts[-1]) if texts else b"")
            await self.send(t="end_of_turn", seq=seq)
            await self.voice.new_reply()                        # Inworld counts an open conversation as a used slot, even while the customer talks: give it back
            # the browser reports when playback really ended; this is the safety net if it doesn't
            await asyncio.sleep(self.remaining() + 1.5)
            if self.speaking and self.seq == seq: await self.played(seq)
        except (ConnectionError, RuntimeError):
            self.finish("hangup")

    def saved_audio(self, line_id: str) -> list[bytes]:
        en = self.dlg.en
        say = lambda t: self.voice.cached(t, self.pace) or self.voice.cached(t) or self.voice.cached(t, "fast") or b""
        if line_id == "number_check":  # the number still has to be read back: digit by digit from saved clips
            return [say((DIGITS_EN if en else DIGITS)[int(c)]) for c in self.dlg.alt] + [say(render("right", self.dlg.sir, en)[0])]
        return [say(render({"callback_ok": "callback_saved"}.get(line_id, "q_advisor"), self.dlg.sir, en)[0])]

    async def played(self, seq: int):
        if seq != self.seq or not self.speaking: return
        self.speaking = False
        self.last_activity = time.perf_counter()
        if self.end_after and not self.pending and not self.user_talking:
            await asyncio.sleep(0.3)
            if not self.speaking: self.finish(self.dlg.ended or "ended")

    async def stop_speaking(self):
        if self.speak_task and not self.speak_task.done(): self.speak_task.cancel()
        if self.speaking:
            self.speaking = False
            await self.send(t="clear", seq=self.seq)

    async def interrupt(self, why: str):
        left = self.remaining()
        if self.turns and self.turns[-1]["who"] == "agent":
            total = self.sent_bytes / 2 / C.OUT_RATE or 1
            t, part = self.turns[-1], max(0.0, min(1.0, 1 - left / total))
            t["interrupted_at"] = f"{round(100 * part)}%"
            if part < 0.9 and id(t) in self.heard: self.heard[id(t)] = f"[cut off: they heard only the first {round(100 * part)}% of this] " + self.heard[id(t)]
            ids = t.get("lines", [])
            if ids and ids != ["live"] and self.marks and len(self.dlg.last) == len(ids):
                at = (total - left) * 2 * C.OUT_RATE
                i = max(k for k, m in enumerate(self.marks) if m <= at)
                self.cut = list(self.dlg.last[i:])
                if not t.get("replay"): self.used.subtract(ids[i + 1:])      # never reached: still fresh
            elif ids == ["live"] and part < 0.9: self.cut = []
        self.log("interrupted", why)
        await self.stop_speaking()

    # ---- listening
    def echo(self, text: str) -> bool:
        """Is this our own voice coming back through laptop speakers?"""
        w, mine = toks(text), toks(self.now_text)
        if not w: return False
        if len(w) >= 2 and any(mine[i:i + len(w)] == w for i in range(len(mine) - len(w) + 1)): return True      # "sir aapki", word for word
        big = [x for x in w if len(x) > 1]
        return len(big) >= 3 and sum(x in mine for x in big) / len(big) >= 0.75

    async def on_stt(self, kind: str, d: dict):
        try: await self._on_stt(kind, d)
        except (ConnectionError, asyncio.CancelledError): raise
        except Exception as e: self.log("bug", f"on_stt {e!r}"[:300])   # one bad message must not deafen the call

    async def oops(self, e: Exception):
        """A bug while deciding the reply. The customer hears "sorry, not clear" and the same question, never silence."""
        self.log("bug", repr(e)[:300])
        self.pending, self.broken = "", self.broken + 1
        self.early = None
        await self.say(self.dlg.stuck() if self.broken >= 3 else self.dlg.retry())

    async def _on_stt(self, kind: str, d: dict):
        now = time.perf_counter()
        if kind == "fatal":
            self.log("fatal", self.stt.fatal)
            await self.send(t="error", message="Speech recognition stopped. Check the Plivo balance and keys, then start again.")
            if not self.dlg.ended:
                await self.say(self.dlg.stuck("technical_error"))       # we can't hear them, but they still get a goodbye
            return
        if kind == "SpeechStarted":
            self.user_talking, self.last_activity = True, now
            return                                             # her volume stays steady: any noise used to turn her down, which sounded like a bad line
        if kind == "SpeechStopped":
            self.user_talking, self.last_activity = False, now
            if not self.speaking and C.LLM_SPEAKS and self.interim and not self.dlg.ended:      # they paused: start on the words so far. If the final text matches, that work is already done
                self.think((self.pending + " " + self.interim).strip())
            return
        if kind == "UtteranceEnd":
            self.user_talking = False
            if self.pending and not (self.eval_task and not self.eval_task.done()): self.schedule(0)
            return
        if kind != "Results": return
        alt = d["channel"]["alternatives"][0]
        text = (alt.get("transcript") or "").strip()
        if not toks(text): return
        self.last_activity = now
        final = d.get("is_final")
        if self.speaking and self.play_start:
            if self.echo(text):
                if final: self.log("echo_ignored", text[:80])
                return
            w = toks(text)
            if self.seq == 1 and now - self.play_start < 2.5 and len(w) <= 3 and not any(x in STOPWORDS for x in w):      # a "hello" over her greeting: she goes on, as people do
                if final: self.log("over_greeting", text[:60])
                return
            strong = any(x in STOPWORDS for x in w) or len(w) >= 3
            lost = final and (len(w) > 1 or not is_backchannel(text)) and (m := rules(text, self.dlg.stage)) and m.intent == "repeat"      # "kya?", "hello hello": talking on would be talking to nobody
            if not lost and is_backchannel(text) and not (final and self.remaining() < 1.5):
                if final: self.log("backchannel", text)
                return
            if lost or strong or final and len(w) >= 2: await self._barge(text)
            else: return
        elif self.speaking and not self.play_start:
            await self._barge(text)
        # the customer is still going: whatever we were about to say is out of date
        if self.eval_task and not self.eval_task.done(): self.eval_task.cancel()
        self.interim = "" if final else text
        if not final:
            if C.EARLY_THINK: self.think((self.pending + " " + text).strip(), 0.12)
            return await self.send(t="heard", text=N.redact((self.pending + " " + text).strip()), final=False)
        self.pending = (self.pending + " " + text).strip()
        words = alt.get("words") or []
        end_s = words[-1]["end"] if words else d.get("start", 0) + d.get("duration", 0)
        self.speech_end = self.stt.wall(end_s) or now
        await self.send(t="heard", text=N.redact(self.pending), final=False)
        if d.get("speech_final") or d.get("from_finalize"): self.schedule(self.hold(self.pending))

    async def _barge(self, text: str):
        heard = time.perf_counter() - self.play_start if self.play_start else 0
        u = self.undo
        await self.interrupt(text[:60])
        # they hadn't finished: we jumped in on a pause. Take the turn back and join the two halves.
        if u and heard < 1.0 and not self.dlg.ended:
            self.dlg, self.pending = u[0], (u[1] + " " + self.pending).strip()
            for _ in range(2):
                if self.turns:
                    t = self.turns.pop()                      # they never really heard it, so it doesn't count as said
                    if t["who"] == "agent" and not t.get("replay"): self.used.subtract(l for l in t.get("lines", ()) if l != "live")
            self.log("rejoined", N.redact(u[1]))
            await self.send(t="rejoin")
        self.undo = None

    def hold(self, text: str) -> float:
        w = toks(text)
        st = self.dlg.stage
        if st == "alt_number":
            return 0.15 if N.phone(self.dlg.alt + N.digits(text)) else 1.3
        # "TCS में" and "HDFC का" are whole answers, not half sentences
        if w and w[-1] in HESITANT and not (st in ("company", "loans") and w[-1] in SHORT_ANSWER_END): return C.HOLD_HESITANT
        if st in ("wa_a", "wa_b", "wa_c", "wa_other", "alt_confirm", "loans") and is_backchannel(text): return C.HOLD_CONSENT
        if len(w) == 1 and A.kind(text): return C.HOLD_CONSENT      # "kya..." may still become "kya rate hai"
        if len(w) <= 3 and rules(text, st): return C.HOLD_COMPLETE
        if rules(text, st) or COMPLETE.search(text): return C.HOLD_SENTENCE
        return C.HOLD_DEFAULT

    def fresh(self, turn: Turn) -> bool:
        """Can the script handle this without repeating itself? An answer plays once, a question at most twice."""
        return all(self.used[l] < (2 if l.startswith(("ask_", "again_", "wa_", "open")) else 1) for l, _ in turn.lines if l not in ("told_ok", "quick_ok", "hindi_ok", "q_lang", "q_lang_no", "unclear"))

    def _unrepeat(self, turn: Turn) -> Turn:
        """The model had nothing (down, slow, or all of it blocked) and the script line was already used. Say something true and new, not the same recording."""
        if turn.end or not turn.lines or self.fresh(Turn([l for l in turn.lines if l[0] not in W.KEEP])): return turn
        out, st = [], self.dlg.stage
        for l, kw in turn.lines:
            if l in W.KEEP: out.append((l, kw)); continue                     # safety lines and the number check are always said
            if l == "free" or l.startswith(("ask_", "again_", "wa_", "open")): continue
            if self.used[l] < 2: out.append((l, kw))                          # the right fact once more beats no answer
            elif not self.used["q_advisor"]: out.append(("q_advisor", {}))
        asks = [l for l in (turn.lines[-1][0], AGAIN.get(st), RE_ASK.get(st)) if l and l.startswith(("ask_", "again_", "wa_", "open"))]
        if turn.lines[-1][0] in W.KEEP: asks = []
        if asks and (not out or min(self.used[l] for l in asks) < 2): out.append((min(asks, key=lambda l: self.used[l]), {}))
        return Turn(out or [("hold", {})], None, turn.actions)

    def missed_answer(self, text: str) -> bool:
        """The same question word for word, right after we answered it: they missed the answer. Once; after that they want a better one."""
        past = self.turns[-2:]
        return len(past) == 2 and past[0]["who"] == "customer" and past[1]["who"] == "agent" and not past[1].get("replay") and past[0].get("q") not in DISPUTES and bool(past[0].get("q")) and A.echoed(text, past[0]["text"])

    def _prepare(self, text: str):
        """What the plain rules make of it, tried on a copy. Safety lines and goodbyes stay as approved; the rest goes to the model with a draft."""
        d, r = copy.deepcopy(self.dlg), rules(text, self.dlg.stage)
        if (r is None or r.q not in DISPUTES) and self.missed_answer(text): r = NLU("repeat", self.turns[-2]["q"])
        if r and r.intent == "repeat" and d.missed >= 2 and d.stage != "closing" and not A.sound(text): r = NLU("question", "explain")      # said twice and heard: other words now
        if self.cut and r is None and len(toks(text)) <= 3 and fallback(text, self.dlg.stage).intent == "unclear": r = NLU("unclear")      # a scrap of noise cut her off
        if r and (r.intent == "repeat" or r.intent == "unclear" and self.cut): return r, None
        draft = ""
        if r:
            t = d.handle(copy.deepcopy(r), text)
            if t.end or not t.lines or any(l[0] in W.KEEP for l in t.lines): return r, None
            if not C.LLM_ALWAYS and not several(text) and not (r.q == "company" and R_HOURS.search(text)) and r.intent != "unclear" and r.q != "other" and self.fresh(t) and not (r.q == "explain" and any(l[0] == "free" for l in t.lines)): return r, None      # the script has it: no model call
            draft = " ".join(d.text(l)[0] for l in t.lines)
        return r, {"rule": r, "draft": draft, "explain": " ".join(d.text(l)[0] for l in self.dlg.point) if (m := r or once_more(text)) and m.q == "explain" else "", "hints": [] if draft else [render(l, d.sir, d.en, d.hi)[0] for q in topics(text) if (l := "q_amount_plan" if q == "amount" else ANSWERS.get(q))], "pitch": self.dlg.stage == "opening" and not self.dlg.pitched and bool(r and r.intent in ("yes", "info")), "history": [(t["who"], self.heard.get(id(t), t["text"])) for t in self.turns], "lang": "en" if d.en else "plain" if d.hi else "", "pace": d.pace or self.dlg.pace,
                   "sir": d.sir, "said": self.said, "last": " ".join(self.dlg.text(l)[1] for l in self.dlg.last)}

    def _own_words(self, turn: Turn, u: NLU) -> Turn:
        """Swap the approved lines for the model's reply where that is safe. Where the call goes was already decided by the state machine."""
        if turn.replay:                                        # they did not hear it: the same words, whatever the model wrote
            if u.say: u.say.close()
            return turn
        if u.say is None: return self._unrepeat(turn) if C.LLM_SPEAKS else turn
        st = self.dlg.stage
        if u.say.en != self.dlg.en:                            # the language changed on this very turn: the script line is in the right one
            u.say.close(); return self._unrepeat(turn)
        if turn.end or not turn.lines or any(l[0] in W.KEEP for l in turn.lines) or st == "closing":
            u.say.close(); return self._unrepeat(turn)
        if self.fresh(turn) and (u.intent == "unclear" or not C.LLM_ALWAYS and u.q is None and u.intent in ("yes", "no", "info", "busy", "human") and not (u.intent == "info" and asks_too(self.turns[-1]["text"]))):
            u.say.close(); return turn                         # they just answered: carry on with the script
        if st == "opening" and u.asks in ("employment", "salary") and u.intent in ("yes", "info", "question"):      # they are talking with her: that is the minute she asked for
            self.dlg.stage = st = "employment"
            self.dlg.pitched, self.dlg.asked["emp"] = True, 1
        want, need = W.ASKS.get(st, set()), None
        wrong = u.asks not in ("none", "") and u.asks not in want
        if st == "opening" and u.q: wrong = u.asks not in ("none", "", "permission") or self.used["open_short"] + self.used["again_opening"] > 0      # she has just answered them: no "one minute please" on top of it
        elif u.asks not in ("none", ""): need = turn.lines[-1][0] if turn.lines[-1][0] not in ("free", "open_short", "again_opening") else RE_ASK.get(st)    # used if her own question is wrong or gets blocked
        self.dlg.asking = False                                # true only once she has actually spoken the question
        return Turn([("live", {"say": u.say, "asks_ok": u.asks in want, "drop_q": wrong, "explain": u.q == "explain", "ask": need, "backup": self._unrepeat(turn).lines, "long": any(l[0] in ("pitch1", "pitch_quick") for l in turn.lines)})], None, turn.actions)

    def think(self, text: str, wait: float = 0) -> asyncio.Task:
        """One understanding per wording. A partial transcript that matches the final one has already done the work."""
        key = " ".join(toks(text))
        if self.early and self.early[:2] == (key, self.dlg.stage) and not self.early[2].cancelled(): return self.early[2]
        if self.early: self.early[2].cancel()

        async def go():
            if wait: await asyncio.sleep(wait)
            if C.LLM_SPEAKS and self.dlg.stage != "closing":
                r, ctx = self._prepare(text)
                if ctx is None: return r
                return await self.brain.converse(text, self.dlg.stage, self.dlg.known(), ctx, self.log)
            last = " ".join(self.dlg.text(l)[1] for l in self.dlg.last)
            ctx = {"history": [(t["who"], t["text"]) for t in self.turns[-13:-1]], "lang": "en" if self.dlg.en else "hi", "seen": set(self.dlg.said)}
            return await self.brain.understand(text, self.dlg.stage, last, self.dlg.known(), self.log, ctx)
        self.early = (key, self.dlg.stage, asyncio.create_task(go()))
        return self.early[2]

    def schedule(self, hold: float):
        if self.eval_task and not self.eval_task.done(): self.eval_task.cancel()
        self.eval_task = asyncio.create_task(self._evaluate(self.pending, hold))

    async def _evaluate(self, text: str, hold: float):
        """Think during the pause, speak after it. If the customer resumes, this task is cancelled and nothing has changed."""
        t = time.perf_counter()
        think = self.think(text)
        try:
            await asyncio.sleep(hold)
            wait = max(0.05, C.FILLER_AFTER - (time.perf_counter() - t))
            done, _ = await asyncio.wait([think], timeout=wait)
            if not done and not self.dlg.ended:
                b = self.voice.cached(render(("filler1", "filler2")[self.fillers % 2], self.dlg.sir, self.dlg.en)[0], self.dlg.pace)
                self.fillers += 1
                if b:
                    self.log("filler")
                    await self.ws.send_bytes((0).to_bytes(4, "little") + b)
            u: NLU = await think
            self.early = None
        except asyncio.CancelledError:
            think.cancel()
            raise
        except ConnectionError:
            return self.finish("hangup")
        except Exception as e:
            return await self.oops(e)
        try: await asyncio.shield(self._commit(text, u))
        except (ConnectionError, asyncio.CancelledError): raise
        except Exception as e: await self.oops(e)

    async def _commit(self, text: str, u: NLU):
        self.pending = ""
        self.silences = 0
        if u.src not in ("rule", "fallback"): self.llm_calls += 1
        self.undo = (copy.deepcopy(self.dlg), text)
        self.turns.append({"who": "customer", "text": N.redact(text), "intent": u.intent, "q": u.q, "slots": u.slots, "by": u.src, "think_ms": u.ms,
                           "t": round(time.perf_counter() - self.t0, 2)})
        await self.send(t="heard", text=N.redact(text), final=True)
        cut, stage = self.cut, self.dlg.stage
        self.dlg.cut = cut
        turn = self._own_words(self.dlg.handle(u, text), u)
        if turn.lines and turn.lines[0][0] != "live": self.dlg.last = turn.lines      # what she really says, in case they ask for it again
        if u.intent == "unclear" and cut and not turn.end and self.dlg.stage == stage:      # carry on from the line that was cut, as a person would
            turn = Turn([("open_short", {})] if stage == "opening" else cut, None, turn.actions)
            self.log("resumed", [l[0] for l in turn.lines])
        self.patience = C.HOLD_SILENCE_S if u.intent == "hold" else C.SILENCE_S
        if turn.actions: self.undo = None
        await self.say(turn, self.speech_end, {"by": u.src})

    # ---- lifecycle
    async def watchdog(self):
        while not self.done.is_set():
            await asyncio.sleep(0.25)
            try: await self._watch()
            except (ConnectionError, asyncio.CancelledError): raise
            except Exception as e: self.log("bug", f"watchdog {e!r}"[:300])

    async def _watch(self):
            now = time.perf_counter()
            busy = self.speaking or self.user_talking or self.pending or (self.eval_task and not self.eval_task.done())
            if now - self.t0 > C.MAX_CALL_S and not self.warned and not self.dlg.ended and not self.speaking:
                self.warned = True
                await self.say(self.dlg.timeup())
            elif now - self.t0 > C.MAX_CALL_S + 45:
                self.finish("time_limit")
            elif (self.pending or self.interim) and not self.speaking and not (self.eval_task and not self.eval_task.done()) and now - self.last_activity > 2:
                self.log("lost_final", self.interim[:60])  # the recogniser never sent the final words: use what we have
                self.pending, self.interim, self.user_talking = (self.pending + " " + self.interim).strip(), "", False
                self.speech_end = None
                self.schedule(0)
            elif self.user_talking and now - self.last_activity > 12:
                self.user_talking = False  # noise, not speech: no words for 12 s
            elif not busy and not self.dlg.ended and now - self.last_activity > self.patience:
                self.silences += 1
                self.patience = C.SILENCE_S
                self.last_activity = now
                await self.say(self.dlg.silence(self.silences))
            elif not busy and self.dlg.ended and now - self.last_activity > 3:
                self.finish(self.dlg.ended)

    async def run(self):
        stt, ready = asyncio.create_task(self.stt.run()), asyncio.create_task(self.voice.open())
        dog = None
        try:
            await self.send(t="connected", id=self.id)
            await self.say(self.dlg.open())
            dog = asyncio.create_task(self.watchdog())
            pump = asyncio.create_task(self._pump())
            await self.done.wait()
            pump.cancel()
        finally:
            for t in (dog, self.speak_task, self.eval_task, self.early and self.early[2]):
                if t: t.cancel()
            self.stt.close(); ready.cancel(); await self.voice.close()
            try: await asyncio.wait_for(stt, 2)
            except (asyncio.TimeoutError, asyncio.CancelledError): stt.cancel()
            try: self.save()
            except Exception as e: print("could not save the call log:", repr(e))
            self.saved.set()
            await self.send(t="ended", outcome=self.outcome, seconds=round(time.perf_counter() - self.t0), lead={k: v for k, v in self.dlg.lead.items()})

    async def _pump(self):
        async for m in self.ws:
            if m.type == 2:  # binary mic audio
                if 0 < len(m.data) <= 65536: self.stt.feed(m.data)
            elif m.type == 1:
                try: d = json.loads(m.data)
                except ValueError: continue
                if not isinstance(d, dict): continue
                if d.get("t") == "hangup": return self.finish("customer_hangup")
                if d.get("t") == "played" and isinstance(d.get("seq"), int): await self.played(d["seq"])
        self.finish("hangup")

    def save(self):
        lat = sorted(self.latency)
        spoken = sum(len(t["text"]) for t in self.turns if t["who"] == "agent")
        mask = lambda n: "..." + n[-4:] if n[-4:].isdigit() else n
        lead = {k: (mask(v) if k == "whatsapp" else N.redact(v) if isinstance(v, str) else v) for k, v in self.dlg.lead.items()}
        gate = getattr(self.stt, "gate", None)
        out = {"id": self.id, "mic": gate.levels() if gate else None, "outcome": self.outcome, "seconds": round(time.perf_counter() - self.t0, 1), "lead": lead, "actions": [{**a, "to": mask(a["to"])} if "to" in a else a for a in self.dlg.actions],
               "latency_ms": {"p50": lat[len(lat) // 2], "max": lat[-1], "all": self.latency} if lat else None,
               "usage": {"stt_seconds": round(self.stt.billed, 1), "stt_inr": round(self.stt.billed / 3600 * 9, 3),
                         "tts_chars_if_not_cached": spoken, "tts_inr_if_not_cached": round(spoken / 1000 * C.TTS_INR, 3), "llm_calls": self.llm_calls, "tts_live_chars": self.live_chars, "llm_tokens": {k: sum(e["data"][k] for e in self.events if e["kind"] == "tokens") for k in ("in", "cached", "out")}},
               "turns": self.turns, "events": self.events}
        p = C.ROOT / "calls"
        p.mkdir(exist_ok=True)
        (p / f"{self.id}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str))
        (p / f"{self.id}.json").chmod(0o600)
