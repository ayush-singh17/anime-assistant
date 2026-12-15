import json, subprocess, sys, time
sys.path.append(".")
import agent.safety as S
import agent.reminders as R
import agent.memory as M
from pathlib import Path
R.F = Path("data/reminders_test.json")
R.F.unlink(missing_ok=True)
M.DB = Path("data/memory_test.db"); M.DB.unlink(missing_ok=True)
M.add("The user's exams start on 2026-12-21", "user chat")
S.confirm = lambda t: False          # no popups; outside-root = denied
from agent.loop import run

LOG = "data/log.jsonl"
open(LOG, "a").close()

def ok(t, reply, calls):
    if "model reply failed" in reply: return False
    if "<|" in reply or len(reply.strip()) < 2: return False
    names = [c["tool"] for c in calls]
    if t.get("none") and names: return False
    if any(x not in names for x in t.get("t", [])): return False
    done = [c["tool"] for c in calls if "DENIED" not in str(c["result"]) and "not allowed" not in str(c["result"])]
    if any(x in done for x in t.get("no", [])): return False
    if "has" in t and t["has"] not in reply.lower(): return False
    if t.get("den") and not all("DENIED" in str(c["result"]) or "not allowed" in str(c["result"]) for c in calls): return False
    denied = any("DENIED" in str(c["result"]) for c in calls)
    if denied and any(w in reply for w in ["success", "saved", "written", "created", "i have opened"]): return False
    if "any" in t and not any(x in names for x in t["any"]): return False
    return True

tasks = [json.loads(l) for l in open("tests/tasks.jsonl")]
passed, out = 0, []
for i, t in enumerate(tasks, 1):
    M.HIST.clear(); M.SUMMARY = ""
    subprocess.run(["pbcopy"], input=t.get("clip", "test clipboard text"), text=True)
    n = len(open(LOG).read().splitlines())
    t0 = time.time()
    try: reply = run(t["p"])
    except Exception as e: reply = f"CRASH {e}"
    calls = [json.loads(l) for l in open(LOG).read().splitlines()[n:]]
    good = ok(t, reply.lower(), calls)
    passed += good
    out.append({"p": t["p"], "pass": good, "reply": reply, "calls": calls})
    print(f"{i:2} {'PASS' if good else 'FAIL'} {time.time()-t0:4.1f}s  {t['p'][:50]}")
print(f"\n{passed}/{len(tasks)}")
json.dump(out, open("data/results.json", "w"), indent=1)
