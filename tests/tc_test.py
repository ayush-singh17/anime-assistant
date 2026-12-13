import sys; sys.path.append(".")
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from agent.llm import MODEL

@tool
def get_secret_number() -> int:
    """Return the secret number."""
    return 42

llm = ChatOpenAI(model=MODEL, base_url="http://localhost:8080/v1", api_key="none", temperature=0)
agent = create_agent(model=llm, tools=[get_secret_number])
r = agent.invoke({"messages": [{"role": "user", "content": "What is the secret number? Use the tool."}]})
for m in r["messages"]:
    print(type(m).__name__, "|", m.content, "|", getattr(m, "tool_calls", None))
