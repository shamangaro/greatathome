"""Free YouTube public stats for the channel: subscribers (public count) and public videos with views.
Saves _stats/youtube-<UTC day>.json. Run by .github/workflows/stats.yml.
Watch hours are NOT public: they come only from YouTube Studio (owner)."""
import json, re, time, pathlib, urllib.request, xml.etree.ElementTree as ET
CH = "UCgxnANgw9B4YKjzO93D9pvg"
root = pathlib.Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36", "Accept-Language": "en-US,en;q=0.9"}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r: return r.read().decode("utf-8", "replace")
out = {"channel": CH, "read_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "videos": []}
try:
    x = ET.fromstring(get(f"https://www.youtube.com/feeds/videos.xml?channel_id={CH}"))
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "m": "http://search.yahoo.com/mrss/"}
    for e in x.findall("a:entry", ns):
        st = e.find("m:group/m:community/m:statistics", ns)
        link = e.find("a:link", ns).get("href")
        out["videos"].append({"id": e.find("yt:videoId", ns).text, "title": e.find("a:title", ns).text,
            "published": e.find("a:published", ns).text, "views": int(st.get("views")) if st is not None else None,
            "short": "/shorts/" in link})
except Exception as ex:
    out["feed_error"] = str(ex)[:200]
try:
    h = get(f"https://www.youtube.com/channel/{CH}")
    m = re.search(r'"subscriberCountText":\{[^}]*?"simpleText":"([^"]+)"', h) or re.search(r'"content":"([\d.,KM]+) subscribers?"', h) or re.search(r'([\d.,KM]+) subscribers?', h)
    out["subscribers_text"] = m.group(1) if m else ("0" if re.search(r'No subscribers', h) else None)
    if not m:
        i = h.find("subscriber"); out["subs_debug"] = (h[max(0, i-150):i+60] if i >= 0 else h[:200]).replace("\n", " ")
except Exception as ex:
    out["subs_error"] = str(ex)[:200]
(root / "_stats").mkdir(exist_ok=True)
p = root / "_stats" / f"youtube-{time.strftime('%Y%m%d', time.gmtime())}.json"
p.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n"); print(p.read_text())
