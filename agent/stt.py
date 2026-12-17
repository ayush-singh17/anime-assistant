import io
import numpy as np, soundfile as sf

MODEL = "mlx-community/whisper-large-v3-turbo"
MAX_BYTES = 1_100_000      # a bit over 30 s

def transcribe(data: bytes) -> str:
    if len(data) > MAX_BYTES:
        raise ValueError("too long")
    audio, sr = sf.read(io.BytesIO(data), dtype="float32")
    if sr != 16000 or audio.ndim != 1:
        raise ValueError("need 16 kHz mono")
    # Whisper invents words from silence, so skip it
    if len(audio) < 4800 or np.sqrt(np.mean(audio**2)) < 0.005:
        return ""
    import mlx_whisper
    r = mlx_whisper.transcribe(audio, path_or_hf_repo=MODEL, language="en",
                               condition_on_previous_text=False)
    return r["text"].strip()[:500]
