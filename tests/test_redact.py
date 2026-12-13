import sys; sys.path.append(".")
from agent.safety import redact
cases = ["sk-abcdefghijklmnopqrstuvwx", "password = hunter2", "4111 1111 1111 1111",
         "ghp_abcdefghijklmnopqrstuvwxyz", "-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----"]
for c in cases:
    out = redact(c)
    print("OK " if "REDACTED" in out else "FAIL", repr(out))
print("normal text:", redact("my exams start Monday"))
