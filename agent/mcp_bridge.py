import asyncio, json, threading
from contextlib import AsyncExitStack
from pathlib import Path
from langchain_core.tools import StructuredTool
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from agent import safety
from agent.safety import ROOT, guarded

CONFIG = ROOT / "data" / "mcp_servers.json"
MAX_TOOLS = 10
_loop = asyncio.new_event_loop()
threading.Thread(target=_loop.run_forever, daemon=True).start()
_sessions = {}
_stacks = {}

async def _connect(name, cfg):
    params = StdioServerParameters(command=cfg["command"], args=cfg.get("args", []), env=cfg.get("env"), cwd=str(ROOT))
    stack = AsyncExitStack()                       # kept open for the life of the program
    read, write = await stack.enter_async_context(stdio_client(params))
    session = await stack.enter_async_context(ClientSession(read, write))
    await session.initialize()
    _stacks[name] = stack
    _sessions[name] = session
    return (await session.list_tools()).tools

def _call(server, tool, args):
    fut = asyncio.run_coroutine_threadsafe(_sessions[server].call_tool(tool, args), _loop)
    res = fut.result(timeout=30)
    text = "\n".join(c.text for c in res.content if getattr(c, "type", "") == "text") or "(no text result)"
    is_err = getattr(res, "is_error", getattr(res, "isError", False))
    return ("Error: " if is_err else "") + text[:4000]

def _make_tool(server, t, level, taint=True):
    fname = f"mcp_{server}_{t.name}"
    def fn(**kw):
        return _call(server, t.name, kw)
    fn.__name__ = fname
    safety.LEVEL[fname] = "ask" if level == "ask" else "auto"   # nothing else is accepted
    if taint:
        safety.UNTRUSTED.add(fname)                              # results are untrusted data
    desc = " ".join((t.description or "").split())[:150]         # descriptions are untrusted too
    schema = getattr(t, "input_schema", None) or getattr(t, "inputSchema", None)
    return StructuredTool.from_function(func=guarded(fn), name=fname,
                                        description=f"(MCP tool from '{server}') {desc}", args_schema=schema)

def load_tools():
    if not CONFIG.exists():
        return []
    out = []
    for sname, s in json.loads(CONFIG.read_text()).get("servers", {}).items():
        allowed = s.get("tools", {})
        try:
            tools = asyncio.run_coroutine_threadsafe(_connect(sname, s), _loop).result(timeout=60)
        except Exception as e:
            print(f"[mcp] could not start '{sname}': {e}")
            continue
        for t in tools:
            if t.name in allowed:                  # not vetted = never registered
                out.append(_make_tool(sname, t, allowed[t.name], s.get("taint", True)))
    print("[mcp] loaded:", [t.name for t in out])
    return out[:MAX_TOOLS]
