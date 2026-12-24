"""Puts right what a cloned voice gets wrong, one whole line at a time. The voice itself is never touched.
Sarvam's clone stops and breathes in the middle of phrases, and now and then says a word twice. Speech recognition tells us when each word was said:
1. a word that is not in the text is cut out, if there is a quiet moment on both sides of it;
2. a pause where the text has no comma or full stop is closed up;
3. a pause at a comma or full stop is kept, at a normal length."""
from __future__ import annotations
import difflib, random, re
import numpy as np, parselmouth
from . import config as C
from .accent import indian
from .shape import BEFORE, gap

R, H = C.OUT_RATE, C.OUT_RATE // 100
MARK = ",.?!।"
CLOSED_S = .07          # what is left of a pause that should not be there: about the time a mouth needs for a p, t or k
NOTICE_S = .13          # shorter than this is part of ordinary speech
QUIET_DB = 20           # this far below her loudest moments, and without a tone, is a pause or a breath


def norm(w: str) -> str: return re.sub(r"[^\w\u0900-\u097F]", "", w.lower()).replace("़", "").replace("ँ", "ं")
def words(text: str) -> list[str]: return [w for w in text.split() if norm(w)]
def like(a: str, b: str) -> float: return difflib.SequenceMatcher(None, a, b).ratio()
def syllables(w: str) -> int: return max(1, len(re.findall(r"[\u0905-\u0914]|[\u0915-\u0939](?!\u094D)", norm(indian(w)))))


def align(text: str, heard: list[dict]):
    """Match the text with what was heard. Returns the text's words with their times [(word, start, end)], the extra words [(start, end, word)] and the words that are missing or wrong."""
    a = [(w, norm(indian(w))) for w in words(text)]; b = [(norm(indian(w["text"])), w["start"], w["end"]) for w in heard if norm(w["text"])]; n, m = len(a), len(b)      # recognition may write English words either way
    D = np.full((n + 1, m + 1), 1e9); back = {}; D[0, 0] = 0
    for i in range(n + 1):
        for j in range(m + 1):
            way = []
            if i and j: way.append((D[i - 1, j - 1] + 1.6 * (1 - like(a[i - 1][1], b[j - 1][0])), 1, 1))
            if i and j > 1 and (x := like(a[i - 1][1], b[j - 2][0] + b[j - 1][0])) > .8: way.append((D[i - 1, j - 2] + .1 + 1.6 * (1 - x), 1, 2))        # one word heard as two
            if i > 1 and j and (x := like(a[i - 2][1] + a[i - 1][1], b[j - 1][0])) > .8: way.append((D[i - 2, j - 1] + .1 + 1.6 * (1 - x), 2, 1))        # two words heard as one
            if i: way.append((D[i - 1, j] + 1, 1, 0))
            if j: way.append((D[i, j - 1] + .9, 0, 1))
            if way: D[i, j], *back[i, j] = min(way)
    out, extra, wrong, i, j = [], [], [], n, m
    while i or j:
        di, dj = back[i, j]
        if not di: extra.append((b[j - 1][1], b[j - 1][2], b[j - 1][0]))
        elif not dj: wrong.append(a[i - 1][0])
        else:
            said, want, s, e = "".join(x[0] for x in b[j - dj:j]), "".join(x[1] for x in a[i - di:i]), b[j - dj][1], b[j - 1][2]
            if like(said, want) < .4: wrong.append(a[i - di][0])
            out += [(a[k][0], s, e) for k in range(i - 1, i - di - 1, -1)]
        i, j = i - di, j - dj
    return out[::-1], extra[::-1], wrong[::-1]


def quiet(y: np.ndarray) -> list[tuple[float, float]]:
    """Pauses and breaths, in seconds. An s or sh is not one, however soft."""
    m = len(y) // H; F = y[:m * H].reshape(m, H); e = 20 * np.log10(np.sqrt((F ** 2).mean(1)) + 1); top = np.percentile(e, 95)
    S = np.abs(np.fft.rfft(F * np.hanning(H), axis=1)) ** 2; f = np.fft.rfftfreq(H, 1 / R); hiss = (S[:, f > 3500].sum(1) > .5 * S[:, f > 100].sum(1)) & (e > top - 27)
    p = parselmouth.Sound(y / 32768, R).to_pitch(.01, 60, 450); tone = np.array([p.get_value_at_time((k + .5) * .01) > 0 for k in range(m)])
    d = np.diff(np.r_[0, ((e < top - QUIET_DB) & ~tone & ~hiss).astype(int), 0]); out = []
    for a, z in zip(np.where(d == 1)[0] * .01, np.where(d == -1)[0] * .01):
        if out and a - out[-1][1] <= .03: out[-1] = (out[-1][0], z)            # a click inside a pause
        else: out.append((a, z))
    return [(a, z) for a, z in out if z - a >= .05]


def guess(text: str, total: float, gaps) -> list[tuple[str, float, float]]:
    """Without speech recognition: when each word was probably said, going by its syllables. A pause close to a comma or full stop counts as belonging to it."""
    w = words(text); c = np.cumsum([0] + [syllables(x) for x in w]) / max(1, sum(map(syllables, w))); talk = total - sum(z - a for a, z in gaps); ends = c[1:] * talk; own = {}
    for n, (a, z) in enumerate(gaps):
        s = a - sum(q - p for p, q in gaps[:n]); near = [k for k in range(len(w)) if w[k][-1] in MARK and abs(ends[k] - s) < .45]
        if near: k = min(near, key=lambda k: abs(ends[k] - s)); own[k] = max(own.get(k, (0, 0)), (z - a, n))
    at = lambda s: s + sum(z - a for n, (a, z) in enumerate(gaps) if a - sum(q - p for p, q in gaps[:n]) < s)
    out = [(w[k], at(c[k] * talk), at(ends[k])) for k in range(len(w))]
    for k, (_, n) in own.items(): out[k] = (w[k], min(out[k][1], gaps[n][0] - .02), gaps[n][0])
    return [(x, s, e) if x[-1] not in MARK or k in own else (x.rstrip(MARK) or x, s, e) for k, (x, s, e) in enumerate(out)]


def tidy(pcm: bytes, text: str, heard: list[dict] | None):
    """16-bit sound in and out, and what is still wrong with it: a list of words"""
    y = np.frombuffer(pcm[:len(pcm) // 2 * 2], "<i2").astype(float)
    if len(y) < R // 5: return pcm, []
    total, q, rnd = len(y) / R, quiet(y), random.Random(text); inside = [(a, z) for a, z in q if a > .03 and z < total - .03]
    said, extra, wrong = align(text, heard) if heard else (guess(text, total, inside), [], []); edits, left = [], []
    start = next((z for a, z in q if a <= .03), 0.) - .03; end = next((a for a, z in q if z >= total - .03), total) + .06

    def length(at: float, have: float) -> float:
        """How long the pause at this moment may be"""
        k = max((i for i in range(len(said)) if (said[i][1] + said[i][2]) / 2 < at), default=None)
        if k is None: return 0.
        w = said[k][0]; nxt = said[k + 1][0] if k + 1 < len(said) else ""
        if w[-1] in MARK: return min(have, gap(w, nxt, k == 0 or said[k - 1][0][-1] in ".?!।", rnd))
        since = next((n for n in range(k + 1) if said[k - n][0][-1] in MARK), k + 1)
        if nxt.lower() in BEFORE and since >= 5: return min(have, .2)          # people do breathe here, in a long phrase
        return min(have, CLOSED_S) if have >= NOTICE_S else have
    groups = []
    for s, e, w in extra:                                                      # words said twice, next to each other, go together
        if groups and s - groups[-1][1] < .6: groups[-1] = (groups[-1][0], e, groups[-1][2] + [w])
        else: groups.append((s, e, [w]))
    for s, e, w in groups:
        before = [g for g in q if s - .35 < g[1] < s + .12] or ([(0., 0.)] if s < .15 else []); after = [g for g in q if e - .12 < g[0] < e + .35] or ([(total, total)] if e > total - .15 else [])
        if before and after:
            a, z = before[-1][0], after[0][1]
            if a <= .03: start = max(start, z - .03)
            elif z >= total - .03: end = min(end, a + .06)
            else: edits.append((a, z, length(a, max(before[-1][1] - before[-1][0], after[0][1] - after[0][0]))))
        else: left += w
    for a, z in inside:
        if a < start or z > end or any(a < v and z > u for u, v, _ in edits): continue
        edits.append((a, z, length((a + z) / 2, z - a)))
    out, at = np.zeros(0), max(0., start); fade = int(.012 * R)
    for a, z, keep in sorted(edits) + [(min(total, end), None, 0)]:
        if z is not None and z - a - keep < .02: continue
        cut = min(total, end) if z is None else a + keep / 2; b = y[int(at * R):int(cut * R)].copy()
        if len(out) >= fade and len(b) >= fade: k = np.linspace(0, 1, fade); out[-fade:] = out[-fade:] * (1 - k) + b[:fade] * k; b = b[fade:]
        out = np.concatenate([out, b]); at = z - keep / 2 if z is not None else at
    n = min(len(out), int(.03 * R)); out[-n:] *= np.linspace(1, 0, n); n = min(len(out), int(.008 * R)); out[:n] *= np.linspace(0, 1, n)
    return out.astype("<i2").tobytes(), left + wrong
