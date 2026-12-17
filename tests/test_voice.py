import io, sys
sys.path.append(".")
import numpy as np, soundfile as sf
from agent.stt import transcribe, MAX_BYTES
res = []
def check(name, ok): res.append(ok); print("PASS" if ok else "FAIL", name)
def wav(sec, sr=16000):
    b = io.BytesIO(); sf.write(b, np.zeros(int(sec*sr)), sr, format="WAV", subtype="PCM_16"); return b.getvalue()
def rejected(d):
    try: transcribe(d); return False
    except (ValueError, RuntimeError): return True

check("silence gives no text", transcribe(wav(2)) == "")
check("oversized audio rejected", rejected(b"0" * (MAX_BYTES + 1)))
check("garbage rejected", rejected(b"not audio"))
check("wrong sample rate rejected", rejected(wav(1, 44100)))
print(f"\n{sum(res)}/{len(res)}")
