import html, re, ipaddress, socket, subprocess, urllib.request, urllib.error
from urllib.parse import urljoin, urlparse, parse_qs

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
        for _ in range(4):                      # every redirect is checked again
            _safe(url)
            try:
                with _opener.open(urllib.request.Request(url, headers={"User-Agent": "assistant"}), timeout=10) as r:
                    if not re.search("text|xml|json", r.headers.get_content_type()):
                        return "Error: not a text page"
                    return _text(r.read(500_000).decode(r.headers.get_content_charset() or "utf-8", "replace"))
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
    """Get YouTube captions. Leave url empty to use the video open in Chrome. For a moment, set at to 'mm:ss'."""
    vid = video_id(url or chrome_url())
    if not vid:
        return "DENIED: no YouTube video in that link or in Chrome's front tab"
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        parts = YouTubeTranscriptApi().fetch(vid, languages=["en", "hi"])
        if at:
            sec = 0
            for x in at.split(":"):
                sec = sec * 60 + int(x)
            parts = [p for p in parts if sec - 60 <= p.start <= sec + 45]
        text = " ".join(p.text for p in parts)
    except Exception as e:
        return f"Error: couldn't get captions ({type(e).__name__})"
    return text[:10000] + (" [only the first part of the video]" if len(text) > 10000 else "")
