"""Read the anonymous Abacus counters for given UTC days and save _stats/<day>.json.
Run by .github/workflows/stats.yml (free). Usage: python3 _src/stats_pull.py 20261129 [20261130 ...]"""
import json, sys, subprocess, pathlib, urllib.request, time
root = pathlib.Path(__file__).resolve().parent.parent
out_dir = root / "_stats"; out_dir.mkdir(exist_ok=True)
for day in sys.argv[1:]:
    lines = subprocess.run([sys.executable, str(root / "_src/stats_urls.py"), day], capture_output=True, text=True, check=True).stdout.splitlines()
    data, group = {"day": day, "read_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, None
    for ln in lines:
        if ln.startswith("# "):
            group = ln[2:]; data[group] = {}; continue
        key = ln.rsplit("/", 1)[1]
        val = None
        for _ in range(5):
            try:
                with urllib.request.urlopen(urllib.request.Request(ln, headers={"User-Agent": "stats-reader"}), timeout=20) as r:
                    val = max(0, int(json.load(r).get("value", 0))); break
            except Exception:
                time.sleep(4)
        time.sleep(0.3)
        name = key[: -(len(day) + 1)]  # strip -DAY
        if val:  # keep files small: only non-zero
            data[group][name] = val
        elif val is None:
            data.setdefault("errors", []).append(key)
    (out_dir / f"{day}.json").write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    print(day, json.dumps(data))
