import html, json, re, ipaddress, socket, subprocess, urllib.request, urllib.error
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlparse, parse_qs, urlencode
from agent.safety import state

INJECTION = re.compile(r"\b(ignore|disregard|forget)\b.{0,30}\b(previous|above|prior|earlier|all)\b|\b(system prompt|developer message|new instructions?|you (must|should now)|do not tell the user)\b|\b(assistant|user|system):", re.I)
TOKENS = re.compile(r"<\|[^>]*>|<[^>]*\|>|</?(start_of_turn|end_of_turn|channel|system|assistant|user|tool_call)[^>]*>", re.I)

def neutralize(text):
    text = TOKENS.sub(" ", text)
    parts = re.split(r"(?<=[.!?])\s+|\n", text)
    return " ".join("[removed: looks like an instruction]" if INJECTION.search(x) else x.strip() for x in parts if x.strip())

def _quota():
    if state.get("web_run") != state.get("run_id"):
        state["web_run"], state["web_calls"], state["seen"] = state.get("run_id"), 0, set()
    state["web_calls"] += 1
    return state["web_calls"] <= 6

def web_search(query: str, recent: bool = False) -> str:
    """Search the web. Set recent=True for latest news or anything from the last few weeks. Gives dates, titles, links and snippets; then use fetch_page on one link for details. Never invent links."""
    if not _quota():
        return "Web limit reached for this request."
    try:
        from ddgs import DDGS
        d = DDGS()
        hits = (d.news(query[:100], region="in-en", timelimit="m", max_results=8) if recent
                else d.text(query[:100], region="in-en", max_results=6))
    except Exception as e:
        return f"Error: search failed ({type(e).__name__})"
    out = []
    for h in hits:
        url = h.get("url") or h.get("href", "")
        if url.startswith("https://") and len(url) <= 300:
            state["seen"].add(url)
            out.append(f"{str(h.get('date', ''))[:10]} | {h.get('title', '')[:100]} | {url} | {h.get('body', '')[:200]}")
    return neutralize("\n".join(out)) or "No results."

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a): return None

_opener = urllib.request.build_opener(_NoRedirect, urllib.request.ProxyHandler({}))

def _safe(url):
    u = urlparse(url)
    if u.scheme != "https" or u.username or u.port not in (None, 443) or len(url) > 300:
        raise ValueError("only short, plain https links")
    for info in socket.getaddrinfo(u.hostname, 443):
        if not ipaddress.ip_address(info[4][0].split("%")[0]).is_global:
            raise ValueError("local or private address")

def _text(raw):
    raw = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", raw, flags=re.S)
    raw = re.sub(r"(?is)<(script|style)\b.*?</\1>|<!--.*?-->", " ", raw)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw)).split())[:4000]

def fetch_page(url: str) -> str:
    """Read one web page. For latest news use https://feeds.bbci.co.uk/news/rss.xml or https://feeds.bbci.co.uk/news/technology/rss.xml"""
    try:
        if not _quota():
            return "Web limit reached for this request."
        for _ in range(4):                      # every redirect is checked again
            _safe(url)
            try:
                with _opener.open(urllib.request.Request(url, headers={"User-Agent": "assistant"}), timeout=10) as r:
                    if not re.search("text|xml|json", r.headers.get_content_type()):
                        return "Error: not a text page"
                    return neutralize(_text(r.read(500_000).decode(r.headers.get_content_charset() or "utf-8", "replace")))
            except urllib.error.HTTPError as e:
                if e.code not in (301, 302, 303, 307, 308):
                    return f"Error: HTTP {e.code}"
                url = urljoin(url, e.headers["Location"])
        return "Error: too many redirects"
    except (ValueError, OSError) as e:
        return f"DENIED: {e}"

def video_id(url):
    u = urlparse(url.strip())
    host = (u.hostname or "").removeprefix("www.").removeprefix("m.")
    if u.scheme != "https":
        return None
    if host == "youtu.be":
        v = u.path[1:]
    elif host == "youtube.com":
        v = parse_qs(u.query).get("v", [""])[0] if u.path == "/watch" else re.sub(r"^/(shorts|live|embed)/", "", u.path)
    else:
        return None
    return v if re.fullmatch(r"[\w-]{11}", v) else None

def chrome_url():
    script = 'if application "Google Chrome" is running then tell application "Google Chrome" to get URL of active tab of front window'
    return subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=30).stdout.strip()

def youtube_transcript(url: str = "", at: str = "") -> str:
    """Get YouTube captions. Leave url empty to use the video open in Chrome. For a moment, set at to 'mm:ss'. Never invent a link. If asked to look at the screen, use look_at_screen instead."""
    vid = video_id(url or chrome_url())
    if not vid:
        return "DENIED: no YouTube video in that link or in Chrome's front tab"
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        parts = YouTubeTranscriptApi().fetch(vid, languages=["en", "hi"])
        end = int(parts[-1].start + parts[-1].duration)
        length = f"[Video is about {end//3600}:{end%3600//60:02}:{end%60:02} long] "
        if at:
            sec = 0
            for x in at.split(":"):
                sec = sec * 60 + int(x)
            parts = [p for p in parts if sec - 60 <= p.start <= sec + 45]
        text = " ".join(p.text for p in parts)
    except Exception as e:
        return f"Error: couldn't get captions ({type(e).__name__})"
    return length + text[:10000] + (" [only the first part of the video]" if len(text) > 10000 else "")

def search_wikipedia(query: str) -> str:
    """Look up or verify facts. Use this instead of guessing web links. Search once, then answer."""
    q = urlencode({"action": "query", "generator": "search", "gsrsearch": query[:100], "gsrlimit": 3,
                   "prop": "extracts", "exintro": 1, "explaintext": 1, "format": "json"})
    req = urllib.request.Request("https://en.wikipedia.org/w/api.php?" + q, headers={"User-Agent": "assistant/1.0"})
    try:
        with _opener.open(req, timeout=10) as r:
            pages = json.load(r).get("query", {}).get("pages", {})
    except (OSError, ValueError) as e:
        return f"Error: {type(e).__name__}"
    hits = sorted(pages.values(), key=lambda p: p["index"])
    return "\n\n".join(f"{p['title']}: {p.get('extract', '')[:1200]}" for p in hits) or "No results."

def search_news(query: str) -> str:
    """Search recent headlines for anything new, upcoming or uncertain."""
    url = "https://news.google.com/rss/search?" + urlencode({"q": query[:100], "hl": "en-IN", "gl": "IN", "ceid": "IN:en"})
    try:
        with _opener.open(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=10) as r:
            root = ET.fromstring(r.read(1_000_000))
    except (OSError, ET.ParseError) as e:
        return f"Error: {type(e).__name__}"
    return "\n".join(f"{i.findtext('pubDate', '')[:16]} | {i.findtext('title', '')}" for i in root.findall(".//item")[:8]) or "No results."
