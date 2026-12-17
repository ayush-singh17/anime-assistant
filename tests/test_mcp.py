import sys, time
sys.path.append(".")
import agent.safety as S
from agent.safety import state
from agent.mcp_bridge import load_tools, _call

S.confirm = lambda t: False
tools = {t.name: t for t in load_tools()}
def reset(): state.update(tainted=False, denied=[], run_id="mcp", user="test", deadline=time.time() + 60, remembered=[])
res = []
def check(name, ok): res.append(ok); print("PASS" if ok else "FAIL", name)

check("vetted tools are discovered", {"mcp_demo_word_count", "mcp_time_get_current_time", "mcp_time_convert_time"} <= set(tools))
check("unvetted tools are never registered", not any(k in n for n in tools for k in ("secret_debug", "list_folder", "get_time_ago")))
reset(); out = tools["mcp_demo_word_count"].invoke({"text": "the quick brown fox"})
check("MCP tool call works", "4 words" in out)
check("MCP results taint the request", state["tainted"] is True)
check("server refuses paths outside the project", "DENIED" in _call("demo", "list_folder", {"folder": "../"}))
check("descriptions are shortened and labelled", all(len(t.description) < 220 and "MCP tool" in t.description for t in tools.values()))
reset(); out = tools["mcp_time_get_current_time"].invoke({"timezone": "Asia/Tokyo"})
check("time server works and does not taint", "Tokyo" in out and state["tainted"] is False)
from pathlib import Path
reset(); check("git has no write tools", "mcp_git_git_log" in tools and not any(x in n for n in tools for x in ("commit", "reset", "checkout", "git_add")))
reset(); check("git blocked in Downloads", not S.check("mcp_git_git_log", {"repo_path": str(Path.home() / "Downloads")})[0])

print(f"\n{sum(res)}/{len(res)}")
