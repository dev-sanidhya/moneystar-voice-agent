import os
os.environ.setdefault("SCRIPT", "client")      # the tests check the approved wording. tests/test_edge_cases.py checks the relaxed one
import os
os.environ["TTS"] = "plivo"      # the tests carried over from the original project check Koyal. test_clone.py switches to the cloned voice
for k in ("EARLY_THINK", "SARVAM_LLM"): os.environ.setdefault(k, "0")      # whatever keys are in .env: these tests count the questions to the model
