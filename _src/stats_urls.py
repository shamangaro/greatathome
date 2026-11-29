"""Print the counter URLs to read for one day (UTC, YYYYMMDD).
Usage: python3 _src/stats_urls.py 20261129
Read each URL (e.g. with a fetch tool); "value" is the count, -1 means 0 (key never hit)."""
import json, sys, pathlib
day = sys.argv[1]
d = json.load(open(pathlib.Path(__file__).with_name("products.json")))
B = "https://abacus.jasoncameron.dev/info/greatathome/"
pages = ["home"] + [c["slug"].replace("-", "_") for c in d["categories"]] + ["guides"] + \
        ["guides_" + g["slug"].replace("-", "_")[:33] for g in d["guides"]] + ["about", "privacy"]
groups = {
    "totals": [f"u-{day}", f"v-{day}", f"a-{day}"],
    "sources": [f"s-{s}-{day}" for s in ["pinterest", "google", "search", "other", "direct"]],
    "pages": [f"p-{p}-{day}" for p in pages],
    "amazon_by_asin": [f"ax-{p['asin']}-{day}" for p in d["products"]],
}
for g, keys in groups.items():
    print(f"# {g}")
    for k in keys: print(B + k)
