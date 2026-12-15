import secrets, sys
from pathlib import Path
sys.path.append(".")
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from agent import reminders
from agent.loop import run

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

@app.get("/reminders/due")
def due(x_token: str = Header(default="")):
    if not secrets.compare_digest(x_token, TOKEN):
        raise HTTPException(status_code=403)
    return {"due": reminders.pop_due()}
