"""Build the dashboard's metrics.json from the free _stats files plus Buffer pin totals.
Usage: python3 _src/dash_metrics.py --prev prev_metrics.json --pin-impr N --pin-clicks N --pin-sent N [--out metrics.json]
Keeps Amazon sales/earnings and YouTube subs/hours from --prev (they only change from verified owner screenshots).
Pass --pin-* as -1 to keep the previous Pinterest values."""
import argparse, json, pathlib, datetime, subprocess
ap = argparse.ArgumentParser()
ap.add_argument("--prev", required=True); ap.add_argument("--out", default="metrics.json")
for k in ("pin-impr", "pin-clicks", "pin-sent"): ap.add_argument("--" + k, type=int, default=-1)
a = ap.parse_args()
root = pathlib.Path(__file__).resolve().parent.parent
prev = {m["key"]: m for m in json.load(open(a.prev))}
now = datetime.datetime.now(datetime.timezone.utc)
casa = (now + datetime.timedelta(hours=1)).strftime("%Y-%m-%d %H:%M") + " (Casablanca)"  # Morocco = UTC+1
def git_json(path):
    try: return json.loads(subprocess.run(["git", "-C", str(root), "show", f"origin/main:{path}"], capture_output=True, text=True, check=True).stdout)
    except Exception: return None
day = now.strftime("%Y%m%d")
site = git_json(f"_stats/{day}.json") or {}
yt = git_json(f"_stats/youtube-{day}.json") or {}
def stamp(iso):
    if not iso: return casa
    t = datetime.datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ") + datetime.timedelta(hours=1)
    return t.strftime("%Y-%m-%d %H:%M") + " (Casablanca)"
tot = site.get("totals", {}); src = site.get("sources", {})
def put(key, value, checked):
    m = prev[key]; m["value"] = value; m["checked"] = checked
if site:
    c = stamp(site.get("read_at"))
    put("site_visitors", tot.get("u", 0), c); put("site_views", tot.get("v", 0), c)
    put("site_from_pin", src.get("s-pinterest", 0), c); put("amz_clicks_site", tot.get("a", 0), c)
if yt.get("videos") is not None and "feed_error" not in yt:
    c = stamp(yt.get("read_at"))
    put("yt_videos", len(yt["videos"]), c); put("yt_views", sum(v.get("views") or 0 for v in yt["videos"]), c)
for flag, key in (("pin_impr", "pin_impr"), ("pin_clicks", "pin_clicks"), ("pin_sent", "pin_sent")):
    v = getattr(a, flag)
    if v >= 0: put(key, v, casa)
json.dump([prev[k] for k in prev], open(a.out, "w"), ensure_ascii=False, indent=0)
print(open(a.out).read())
