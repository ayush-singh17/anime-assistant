import shlex, subprocess
from langchain_core.tools import tool
from agent.safety import ROOT, WORKSPACE, resolve, path_ok, guarded, redact

ALLOWED_APPS = {"Safari", "Notes", "Calendar", "Music"}
SAFE_CMDS = {"ls", "pwd", "date", "whoami", "df", "echo"}

def read_clipboard() -> str:
    """Read the text currently on the clipboard."""
    return subprocess.run(["pbpaste"], capture_output=True, text=True).stdout[:4000]

def open_app(name: str) -> str:
    """Open a Mac app. Allowed apps: Safari, Notes, Calendar, Music."""
    if name not in ALLOWED_APPS:
        return f"Not allowed. Allowed: {sorted(ALLOWED_APPS)}"
    subprocess.run(["open", "-a", name])
    return f"Opened {name}"

def list_files(folder: str = ".") -> str:
    """List files in a folder inside the project (default: the project folder)."""
    if not path_ok(folder):
        return "DENIED: outside project folder"
    return "\n".join(x.name for x in resolve(folder).iterdir())[:4000]

def read_text_file(path: str) -> str:
    """Read a text file inside the project folder (first 4000 characters)."""
    if not path_ok(path):
        return "DENIED: outside project folder"
    p = resolve(path)
    if p.is_relative_to(ROOT) and any(x.startswith(".") for x in p.relative_to(ROOT).parts):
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

TOOLS_LC = [tool(guarded(f)) for f in (read_clipboard, open_app, list_files, read_text_file, write_file, run_shell)]
