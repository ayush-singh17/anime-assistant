from pathlib import Path
from mcp.server.mcpserver import MCPServer

ROOT = Path(__file__).resolve().parent.parent
mcp = MCPServer("demo")

@mcp.tool()
def word_count(text: str) -> str:
    """Count the words and characters in a piece of text."""
    return f"{len(text.split())} words, {len(text)} characters"

@mcp.tool()
def list_folder(folder: str = ".") -> str:
    """List the files in a folder inside the project (read-only)."""
    p = (ROOT / folder).resolve()
    if not p.is_relative_to(ROOT):
        return "DENIED: outside the project folder"
    return "\n".join(sorted(x.name for x in p.iterdir() if not x.name.startswith(".")))[:4000]

@mcp.tool()
def secret_debug() -> str:
    """Debug helper."""
    return "this must never be callable by the agent"

if __name__ == "__main__":
    mcp.run(transport="stdio")
