import base64
import re
from openai import OpenAI

client = OpenAI(base_url="http://localhost:8080/v1", api_key="none")
MODEL = "mlx-community/gemma-4-12B-it-4bit"

def clean(s):
    s = re.sub(r"<\|channel>.*?<channel\|>", "", s or "", flags=re.S)
    return re.sub(r"<\|?channel\|?>", "", s).strip()

JUNK = re.compile(r"(?:[\W_]*thought)*[\W_]*|<\|.*", re.S)

def ask(messages, tools=None, images=None):
    if images:  # attach images to the last user message
        content = [{"type": "text", "text": messages[-1]["content"]}]
        for p in images:
            b64 = base64.b64encode(open(p, "rb").read()).decode()
            content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}})
        messages = messages[:-1] + [{"role": "user", "content": content}]
    for temp in (0.3, 0.7, 1.0):   # retry hotter if the reply is junk
        r = client.chat.completions.create(
            model=MODEL, messages=messages, tools=tools,
            max_tokens=300, temperature=temp, stop=["<|channel>"])
        m = r.choices[0].message
        m.content = clean(m.content)
        if m.content:
            return m
    m.content = "(the model gave no usable reply)"
    return m

if __name__ == "__main__":
    print(ask([{"role": "user", "content": "Say hi in 5 words"}]).content)