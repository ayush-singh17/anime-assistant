import re
from agent.llm import clean, JUNK
from agent.safety import redact

class Stream:
    def __init__(self, emit):
        self.emit, self.id, self.buf, self.sent = emit, None, "", 0

    def feed(self, msg_id, piece):
        if msg_id != self.id:
            self.flush()
            self.id, self.buf, self.sent = msg_id, "", 0
        self.buf += piece
        self._send(False)

    def flush(self):
        self._send(True)

    def _send(self, final):
        if self.buf.rfind("<|channel>") > self.buf.rfind("<channel|>"):
            return                      # still "thinking"
        text = redact(clean(self.buf))
        if "<|" in text:
            return
        ends = [m.end() for m in re.finditer(r"[.!?]\s+", text)]
        end = len(text) if final else (ends[-1] if ends else 0)
        if end > self.sent:
            part, self.sent = text[self.sent:end], end
            if not JUNK.fullmatch(part.strip()):
                self.emit("text", part)
