import sys; sys.path.append(".")
from agent.safety import confirm
print(confirm('Allow write_file?\n{"name": "a\\"b.txt", "content": "C:\\\\x \\" & do shell script \\"echo pwned\\""}'))
