import asyncio, io, json, queue, secrets, sys, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.append(".")
import numpy as np
import soundfile as sf
from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from agent import memory, reminders, stt
from agent.loop import run
from agent.safety import redact

TOKEN_FILE = Path("data/.token")
if not TOKEN_FILE.exists():
    TOKEN_FILE.write_text(secrets.token_hex(24))
TOKEN = TOKEN_FILE.read_text().strip()

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["POST", "GET"], allow_headers=["Content-Type", "X-Token"])

class Msg(BaseModel):
    text: str

@app.post("/chat")
def chat(m: Msg, x_token: str = Header(default="")):
    if not secrets.compare_digest(x_token, TOKEN):
        raise HTTPException(status_code=403)
    return {"reply": run(m.text)}

@app.post("/chat_stream")
def chat_stream(m: Msg, x_token: str = Header(default="")):
    if not secrets.compare_digest(x_token, TOKEN):
        raise HTTPException(status_code=403)
    q = queue.Queue()
    def work():
        try:
            q.put(("done", run(m.text, emit=lambda k, t: q.put((k, t)))))
        except Exception as e:
            q.put(("done", f"Stopped: {type(e).__name__}"))
    threading.Thread(target=work, daemon=True).start()
    def lines():
        while True:
            kind, text = q.get()
            yield json.dumps({"kind": kind, "text": text}) + "\n"
            if kind == "done":
                return
    return StreamingResponse(lines(), media_type="application/x-ndjson")

VOICE = "af_heart"
_tts, _tts_thread = None, ThreadPoolExecutor(max_workers=1)

def _synth(text):
    global _tts
    if _tts is None:
        from mlx_audio.tts.utils import load_model
        _tts = load_model("mlx-community/Kokoro-82M-bf16")
    return [np.array(r.audio, dtype=np.float32).reshape(-1)
            for r in _tts.generate(text=text, voice=VOICE, speed=1.0, lang_code="a")]

_tts_thread.submit(_synth, "hi").add_done_callback(
    lambda f: f.exception() and print("[tts]", f.exception()))

class Speak(BaseModel):
    text: str

@app.post("/speak")
def speak(m: Speak, x_token: str = Header(default="")):
    if not secrets.compare_digest(x_token, TOKEN):
        raise HTTPException(status_code=403)
    text = redact(m.text)[:600]
    chunks = _tts_thread.submit(_synth, text).result()
    audio = np.concatenate(chunks) if chunks else np.zeros(2400, dtype=np.float32)
    buf = io.BytesIO()
    sf.write(buf, audio, 24000, format="WAV", subtype="PCM_16")
    return Response(content=buf.getvalue(), media_type="audio/wav")

@app.post("/transcribe")
async def transcribe(request: Request, x_token: str = Header(default="")):
    if not secrets.compare_digest(x_token, TOKEN):
        raise HTTPException(status_code=403)
    data = await request.body()
    try:   # same thread as TTS, for MLX
        text = await asyncio.wrap_future(_tts_thread.submit(stt.transcribe, data))
    except (ValueError, RuntimeError):
        raise HTTPException(status_code=400)
    return {"text": text}

@app.get("/reminders/due")
def due(x_token: str = Header(default="")):
    if not secrets.compare_digest(x_token, TOKEN):
        raise HTTPException(status_code=403)
    return {"due": reminders.pop_due()}

@app.post("/memory/undo/{fid}")
def undo_auto(fid: int, x_token: str = Header(default="")):
    if not secrets.compare_digest(x_token, TOKEN):
        raise HTTPException(status_code=403)
    if not any(i == fid and s == "auto" for i, _, s in memory.all_facts()):
        raise HTTPException(status_code=404)
    memory.forget(fid)
    return {"ok": True}
