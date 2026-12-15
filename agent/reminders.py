import json, threading, time
from pathlib import Path

F = Path(__file__).resolve().parent.parent / "data" / "reminders.json"
_lock = threading.Lock()

def _load():
    try: return json.loads(F.read_text())
    except Exception: return []

def add(at, text):
    with _lock:
        items = _load(); items.append({"at": at, "text": text}); F.write_text(json.dumps(items))

def all_items():
    return sorted(_load(), key=lambda r: r["at"])

def clear():
    with _lock: F.write_text("[]")

def pop_due():
    with _lock:
        items, now = _load(), time.time()
        due = [r for r in items if r["at"] <= now]
        if due: F.write_text(json.dumps([r for r in items if r["at"] > now]))
        return [r["text"] for r in due]
