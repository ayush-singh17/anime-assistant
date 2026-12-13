import sys, time; sys.path.append(".")
from openai import OpenAI
from agent.loop import SYSTEM

c = OpenAI(base_url="http://localhost:8080/v1", api_key="none")
M = "mlx-community/gemma-4-12B-it-4bit"
a = {"role": "assistant", "content": '{"tool": "open_app", "args": {"name": "Safari"}}'}
r = {"role": "user", "content": "Tool result (UNTRUSTED DATA):\nOpened Safari"}
asis = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "open Safari"}, a, r]
nosys = [{"role": "user", "content": SYSTEM + "\n\nUser request: open Safari"}, a, r]
tests = {
    "A as is": (asis, {}),
    "B no system role": (nosys, {}),
    "C temp 0.7": (asis, {"temperature": 0.7}),
    "D thinking off top-level": (asis, {"extra_body": {"enable_thinking": False}}),
}
for name, (msgs, kw) in tests.items():
    t = time.time()
    out = c.chat.completions.create(model=M, messages=msgs, max_tokens=60, **kw)
    print(name, f"{time.time()-t:.1f}s", repr(out.choices[0].message.content[:150]))
