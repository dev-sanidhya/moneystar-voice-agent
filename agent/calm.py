"""Less sing-song: the ups and downs of her pitch are cut to C.CALM of what Koyal gives (12 semitones; the reference agent has 8 to 9).
Saved lines are done once by scripts/calm_voice.py, live ones as they arrive. Without praat-parselmouth she simply stays as Koyal made her."""
from . import config as C
try:
    import numpy as np, parselmouth
    from parselmouth.praat import call
except ImportError: parselmouth = None


def ready() -> bool: return parselmouth is not None and C.CALM < 1


def calm(pcm: bytes) -> bytes:
    if not ready() or len(pcm) < C.OUT_RATE // 2: return pcm            # under a quarter of a second
    try:
        s = parselmouth.Sound(np.frombuffer(pcm[: len(pcm) // 2 * 2], "<i2").astype(float) / 32768, C.OUT_RATE)
        f = s.to_pitch(.01, 120, 450).selected_array["frequency"]; f = f[f > 0]
        if len(f) < 10: return pcm
        mid = float(np.median(f)); m = call(s, "To Manipulation", .01, 120, 450); t = call(m, "Extract pitch tier")
        call(t, "Formula", f"{mid}*(self/{mid})^{C.CALM}"); call([t, m], "Replace pitch tier")
        y = call(m, "Get resynthesis (overlap-add)").values[0]
        return (np.clip(y, -1, 1) * 32767).astype("<i2").tobytes()
    except Exception: return pcm                                        # a livelier line is better than none
