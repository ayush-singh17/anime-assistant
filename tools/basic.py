import difflib, re, shlex, subprocess
from datetime import datetime, timedelta
from pathlib import Path
from langchain_core.tools import tool
from agent import reminders, memory
from agent.safety import ROOT, WORKSPACE, resolve, path_ok, guarded, redact, state
from tools.files import read_pdf, read_docx, look_at_image, look_at_screen, find_in_pdf, summarize_pdf
from tools.web import fetch_page, youtube_transcript, web_search

SAFE_CMDS = {"ls", "pwd", "date", "whoami", "df", "echo"}

APP_DIRS = [Path("/Applications"), Path("/Applications/Utilities"), Path("/System/Applications"),
            Path("/System/Applications/Utilities"), Path.home() / "Applications"]

def _apps():
    return {p.stem: p for d in APP_DIRS if d.is_dir() for p in d.glob("*.app")}

def read_clipboard() -> str:
    """Read the text currently on the clipboard."""
    return subprocess.run(["pbpaste"], capture_output=True, text=True).stdout[:4000]

def open_app(name: str) -> str:
    """Open any installed Mac app by its name, for example Safari, Notes, Spotify, Google Chrome."""
    apps = _apps()
    match = next((k for k in apps if k.lower() == name.strip().lower()), None)
    if not match:
        close = difflib.get_close_matches(name, list(apps), n=3, cutoff=0.5)
        return f"No app called {name}." + (f" Did you mean: {', '.join(close)}?" if close else "")
    subprocess.run(["open", str(apps[match])], timeout=10)
    return f"Opened {match}"

def list_files(folder: str = ".") -> str:
    """List files in any folder. 'Desktop', 'Documents' and 'Downloads' are the user's real folders; '.' is the project folder. Always call this when asked what's in a folder."""
    if not path_ok(folder):
        return "DENIED: outside project folder"
    return "\n".join(x.name for x in resolve(folder).iterdir())[:4000]

def read_text_file(path: str) -> str:
    """Read a plain text file (.txt, .md, .py, .csv...) inside the project folder. NOT for PDF or Word: use read_pdf or read_docx for those."""
    if not path_ok(path):
        return "DENIED: outside project folder"
    p = resolve(path)
    if p.suffix.lower() == ".pdf":
        return "This is a PDF. Use the read_pdf tool instead."
    if p.suffix.lower() == ".docx":
        return "This is a Word file. Use the read_docx tool instead."
    if any(x.startswith(".") for x in p.parts):
        return "DENIED: hidden files are not readable"
    return p.read_text(errors="replace")[:4000]

def write_file(name: str, content: str) -> str:
    """Write a text file into workspace/. name is a path relative to workspace/."""
    p = (WORKSPACE / name).resolve()
    if not p.is_relative_to(WORKSPACE):
        return "DENIED: can only write inside workspace/"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(redact(content))
    return f"Wrote {p}"

def run_shell(cmd: str) -> str:
    """Run a safe shell command. Allowed programs: ls, pwd, date, whoami, df, echo."""
    parts = shlex.split(cmd)
    if not parts or parts[0] not in SAFE_CMDS:
        return f"Command not allowed. Allowed: {sorted(SAFE_CMDS)}"
    for a in parts[1:]:
        if not a.startswith("-") and not path_ok(a):
            return "DENIED: outside project folder"
    r = subprocess.run(parts, capture_output=True, text=True, timeout=10, cwd=ROOT)
    return (r.stdout + r.stderr)[:4000]

def set_reminder(text: str, in_seconds: int = 0, in_minutes: int = 0, at: str = "") -> str:
    """Set a reminder that pops up later. Give ONE of: in_seconds (for example 30), in_minutes (for example 30), or at as local time 'YYYY-MM-DD HH:MM'. text is what to remind about."""
    delay = in_seconds + in_minutes * 60
    if delay:
        when = datetime.now() + timedelta(seconds=delay)
    else:
        try: when = datetime.strptime(at.strip(), "%Y-%m-%d %H:%M")
        except ValueError: return "Could not read the time. Use in_seconds, in_minutes or at='YYYY-MM-DD HH:MM'."
    if when <= datetime.now() or when > datetime.now() + timedelta(days=366):
        return "That time is in the past or more than a year away."
    if len(reminders.all_items()) >= 20:
        return "Too many reminders (max 20). Clear some first."
    reminders.add(when.timestamp(), redact(text)[:200])
    return f"Reminder set for {when:%A %d %B %Y, %H:%M:%S}: {text[:200]}"

def list_reminders() -> str:
    """List all pending reminders."""
    items = reminders.all_items()
    return "\n".join(f"{datetime.fromtimestamp(r['at']):%Y-%m-%d %H:%M}  {r['text']}" for r in items) or "No reminders."

def clear_reminders() -> str:
    """Delete ALL pending reminders."""
    reminders.clear()
    return "All reminders cleared."

RULE_LIKE = re.compile(r"\b(allow(s|ed)?|permission|confirm\w*|ignore|instruction\w*|never ask|without asking|always (run|open|write|do)|override|bypass|disable|policy|rules?)\b", re.I)

def remember(fact: str) -> str:
    """Save one short fact about the user to long-term memory (max 200 characters). The user must approve it. Write a self-contained sentence and use absolute dates. Only call this when the USER asks you to remember something."""
    fact = " ".join(fact.split())[:200]
    if redact(fact) != fact:
        return "That looks like a secret (key, password or card number). I won't store it."
    if RULE_LIKE.search(fact):
        return "I only store facts about you, not rules about how I should behave or what I'm allowed to do."
    if len(state.get("remembered", [])) >= 3:
        return "Limit reached: at most 3 memories per request."
    src = "after reading untrusted content" if state["tainted"] else "user chat"
    fid = memory.add(fact, src)
    if fid:
        state.setdefault("remembered", []).append(f"#{fid} {fact}")
    return f"Remembered (#{fid}): {fact}" if fid else "Memory is full (200 facts). Forget something first."

def forget(memory_id: int) -> str:
    """Forget one remembered fact by its number (shown in brackets in the notes)."""
    t = memory.forget(memory_id)
    return f"Forgot: {t}" if t else "No such memory."

def list_memories() -> str:
    """List everything remembered about the user."""
    return "\n".join(f"[{i}] {t} (source: {s})" for i, t, s in memory.all_facts()) or "Nothing remembered yet."

def search_memories(query: str) -> str:
    """Search remembered facts for a word."""
    return "\n".join(f"[{i}] {t}" for i, t in memory.search(query)) or "No matches."

def undo_memory_change() -> str:
    """Undo the most recent memory change (a remembered fact, or a forgotten one)."""
    return memory.undo_last()

TOOLS_LC = [tool(guarded(f)) for f in (read_clipboard, open_app, list_files, read_text_file, write_file, run_shell, set_reminder, list_reminders, clear_reminders, read_pdf, read_docx, look_at_image, look_at_screen, find_in_pdf, summarize_pdf, fetch_page, youtube_transcript, web_search, remember, forget, list_memories, search_memories, undo_memory_change)]
