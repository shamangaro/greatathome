#!/usr/bin/env python3
"""Static site generator for GreatAtHome. Reads products.json, writes HTML to the repo root.
Run: python3 _src/build.py
"""
import json, html, os, re
from pathlib import Path

SRC = Path(__file__).resolve().parent
OUT = SRC.parent
D = json.loads((SRC / "products.json").read_text())
S, CATS, PRODS, GUIDES = D["site"], D["categories"], D["products"], D["guides"]
# Hero review pages (reset 18/12): "<product>-review" or "<a>-vs-<b>" slugs, or kind "review". New ones join automatically.
def is_hero(g): return g.get("kind") == "review" or g["slug"].endswith("-review") or "-vs-" in g["slug"]
def is_gift(g): return any(k in g["slug"] for k in ("gift", "stocking", "secret-santa", "hostess"))
HEROES = [g for g in GUIDES if is_hero(g)]
# ASIN -> hero review page: "-review" pages map their first item, "-vs-" pages map every item (first match wins)
REVIEW_OF = {}
for _g in sorted(HEROES, key=lambda x: 0 if x["slug"].endswith("-review") else 1):
    for _a in (_g["items"][:1] if _g["slug"].endswith("-review") else _g["items"]):
        REVIEW_OF.setdefault(_a, _g)
def review_link(asin, here=None, style=""):
    rg = REVIEW_OF.get(asin)
    if not rg or rg["slug"] == here: return ""
    if rg.get("link_text"): return f'<p class="rlink"{style}><a href="{{R}}guides/{rg["slug"]}/">{e(rg["link_text"])}</a></p>'
    head = rg["title"].split(":")[0].strip()
    txt = f"Read our full {head[:-7]} review" if head.lower().endswith(" review") else f"Read our {head} comparison"
    return f'<p class="rlink"{style}><a href="{{R}}guides/{rg["slug"]}/">{e(txt)}</a></p>'
# Purely Christmas guides go last, under "Holiday gift ideas"; evergreen guides first, in this order
def is_holiday(g): return any(k in g["slug"] for k in ("stocking", "secret-santa", "hostess", "teacher", "coworkers"))
EVERGREEN_ORDER = ["best-humidifier-bedroom-winter", "small-space-organization-ideas", "best-lighting-upgrades-no-electrician", "new-puppy-checklist",
                   "best-gifts-for-renters-first-apartment", "best-gifts-for-new-homeowners", "best-gifts-for-coffee-lovers",
                   "best-gifts-for-home-cooks-who-have-everything", "practical-kitchen-gifts", "best-things-to-buy-with-amazon-gift-card-for-home"]
_ev = [g for g in GUIDES if not is_hero(g) and not is_holiday(g)]
LISTS = sorted(_ev, key=lambda g: EVERGREEN_ORDER.index(g["slug"]) if g["slug"] in EVERGREEN_ORDER else len(EVERGREEN_ORDER))
HOLIDAY = [g for g in GUIDES if not is_hero(g) and is_holiday(g)]
BASE, TAG = S["base"], S["tag"]
BY_ASIN = {p["asin"]: p for p in PRODS}
CAT = {c["slug"]: c for c in CATS}
e = html.escape

def img(pid, w=720, h=540):
    return f"https://images.unsplash.com/{pid}?w={w}&h={h}&fit=crop&fm=jpg&q=72"

def amz(asin):
    return f"https://www.amazon.com/dp/{asin}?tag={TAG}"

CSS = """
:root{--paper:#F4F7F3;--ink:#1E2B25;--soft:#56655D;--forest:#2F5D50;--brass:#E3B04B;--line:#D6DFD8;--wood:#B98B5E;--white:#FFFFFF}
*{box-sizing:border-box;margin:0;padding:0}
html{scroll-behavior:smooth}
body{font-family:"Figtree",system-ui,sans-serif;background:var(--paper);color:var(--ink);font-size:17px;line-height:1.6;-webkit-font-smoothing:antialiased}
img{max-width:100%;display:block}
a{color:var(--forest)}
a:focus-visible,button:focus-visible{outline:3px solid var(--brass);outline-offset:3px;border-radius:6px}
.wrap{max-width:1140px;margin:0 auto;padding:0 22px}
.skip{position:absolute;left:-999px}.skip:focus{left:12px;top:12px;background:#fff;padding:8px 12px;z-index:9}
header.top{border-bottom:1px solid var(--line);background:var(--paper);position:sticky;top:0;z-index:5}
header.top .wrap{display:flex;align-items:center;justify-content:space-between;height:64px;gap:16px}
.brand{font-family:"Young Serif",Georgia,serif;font-size:1.45rem;color:var(--ink);text-decoration:none;display:flex;align-items:center;gap:10px}
.brand svg{flex:none}.brand{color:#22252A}.wm{font-family:"Outfit",system-ui,sans-serif;font-weight:700;font-size:1.55rem;letter-spacing:-.03em}.wm b{font-weight:700;color:#E2725B}
h1,h2,h3{font-family:"Young Serif",Georgia,serif;font-weight:400;letter-spacing:-.01em;line-height:1.15}
.hero{padding-top:56px;padding-bottom:8px}
.hero h1{font-size:clamp(2.3rem,6vw,4.2rem);max-width:18ch}
.hero{overflow-x:clip}.hero h1.ht{position:relative;padding:.2em 0 .35em}
.ht .ht-t{display:block}
.ht .cart,.ht .puff{display:none}
@media (prefers-reduced-motion:no-preference){
.ht .ht-t{animation:htReveal 1.6s linear .3s both}
.ht .cart{display:block;position:absolute;left:-2.9em;bottom:0;width:2.6em;height:2.4em;color:#E2725B;animation:htDrive 1.6s linear .3s both,htFade .35s ease-in 1.9s forwards;pointer-events:none}
.ht .cart svg{width:100%;height:100%;display:block;overflow:visible;animation:htBump .16s ease-in-out .3s 10 alternate}
.ht .puff{display:block;position:absolute;bottom:.06em;left:var(--x);width:1.5em;height:1.5em;border-radius:50%;background:radial-gradient(circle at 40% 40%,rgba(140,128,116,.7),rgba(140,128,116,.25) 45%,rgba(140,128,116,0) 70%);opacity:0;animation:htPuff 1.4s ease-out var(--d) forwards;pointer-events:none}
}
@keyframes htReveal{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}}
@keyframes htDrive{from{left:-2.9em}to{left:100%}}
@keyframes htFade{to{opacity:0}}
@keyframes htBump{from{transform:translateY(0) rotate(0)}to{transform:translateY(-.06em) rotate(-3deg)}}
@keyframes htPuff{0%{opacity:0;transform:translate(0,0) scale(.3)}25%{opacity:.9}100%{opacity:0;transform:translate(-.8em,-1em) scale(2.4)}}
.hero p.lede{font-size:1.15rem;color:var(--soft);max-width:56ch;margin-top:18px}
.shelf{position:relative;margin-top:38px;padding-bottom:18px}
.shelf::after{content:"";position:absolute;left:-8px;right:-8px;bottom:0;height:14px;background:linear-gradient(var(--wood),#9C7148);border-radius:3px;box-shadow:0 10px 18px -10px rgba(60,40,20,.55)}
.shelf .row{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(150px,1fr);gap:16px;overflow-x:auto;scroll-snap-type:x mandatory;padding:4px 2px 0}
.shelf .row a{scroll-snap-align:start;text-decoration:none;color:var(--ink)}
.shelf .row img{aspect-ratio:3/4;object-fit:cover;border-radius:10px 10px 2px 2px}
.shelf .row span{display:block;font-size:.85rem;padding:8px 2px 10px;line-height:1.3}
.note{font-size:.82rem;color:var(--soft);margin-top:16px}
section.block{padding-top:56px;padding-bottom:8px}
.block-head{display:flex;justify-content:space-between;align-items:end;gap:16px;flex-wrap:wrap;margin-bottom:22px}
.block-head h2{font-size:clamp(1.6rem,3.4vw,2.3rem)}
.block-head p{color:var(--soft);max-width:60ch;margin-top:6px}
.block-head a.more{font-weight:600;text-decoration:none;white-space:nowrap}
.items{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
.item{display:flex;flex-direction:column;background:var(--white);border-radius:16px;overflow:hidden;box-shadow:0 1px 0 var(--line),0 8px 24px -18px rgba(30,43,37,.45)}
.ph{position:relative;display:block}a.plink{color:inherit;text-decoration:none}a.plink:hover{text-decoration:underline}a.pimg{display:block}
.item img{aspect-ratio:1/1;object-fit:cover;background:#E3E9E4;width:100%;height:auto}
.badge{position:absolute;left:10px;top:10px;background:var(--forest);color:#fff;font-size:.72rem;font-weight:700;padding:4px 9px;border-radius:999px}
.badge.b-gift,.badge.b-trending{background:var(--brass);color:var(--ink)}
.ib{padding:12px 12px 14px;display:flex;flex-direction:column;flex:1}
.score{display:flex;align-items:center;gap:6px;font-size:.8rem;color:var(--soft);white-space:nowrap}
.stars{position:relative;display:inline-block;font-size:.95rem;letter-spacing:1px;line-height:1;color:#D9DED9}
.stars::before{content:"★★★★★"}
.stars i{position:absolute;inset:0;overflow:hidden;color:var(--brass);font-style:normal;white-space:nowrap}
.stars i::before{content:"★★★★★"}
.score b{color:var(--ink);font-weight:700}
.item h3,.item h2{font-size:1.02rem;margin:8px 0 6px;line-height:1.25}
.item p{color:var(--soft);font-size:.88rem;line-height:1.45}
.item ul{display:none;list-style:none;margin:10px 0 0;font-size:.9rem}
.item li{padding:5px 0 5px 20px;position:relative;border-top:1px solid var(--line)}
.item li::before{content:"";position:absolute;left:2px;top:13px;width:8px;height:8px;border-radius:50%;background:var(--forest)}
.best{font-size:.82rem;margin-top:8px;color:var(--ink)}
.best b{font-weight:600}
.cta{margin-top:auto;padding-top:12px}
.btn{display:inline-flex;align-items:center;justify-content:center;width:100%;background:var(--brass);color:var(--ink);font-weight:700;text-decoration:none;padding:10px 8px;border-radius:999px;font-size:.84rem;white-space:nowrap;transition:background .15s}
@media (min-width:760px){.items{grid-template-columns:repeat(3,minmax(0,1fr));gap:22px}.ib{padding:16px 16px 18px}.item h3,.item h2{font-size:1.15rem}.item p{font-size:.95rem}.item ul{display:block}.btn{font-size:.95rem;padding:12px 14px}}
@media (min-width:1080px){.items{grid-template-columns:repeat(4,minmax(0,1fr))}}
.btn:hover{background:#D79E31}
.guide-links{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px}
.guide-links a{display:block;background:var(--forest);color:#F4F7F3;text-decoration:none;padding:26px 24px;border-radius:14px}
.guide-links a strong{font-family:"Young Serif",Georgia,serif;font-weight:400;font-size:1.35rem;line-height:1.25;display:block}
.guide-links a span{display:block;margin-top:10px;font-size:.92rem;opacity:.85}
.crumbs{font-size:.85rem;color:var(--soft);padding-top:28px}
.crumbs a{color:var(--soft)}
.page-head{padding-top:18px;padding-bottom:6px}
.page-head h1{font-size:clamp(2rem,5vw,3.2rem);max-width:22ch}
.page-head p{color:var(--soft);font-size:1.1rem;max-width:62ch;margin-top:14px}
article.guide{max-width:760px}
article.guide .pick{display:grid;grid-template-columns:minmax(0,1fr);gap:18px;padding:34px 0;border-top:1px solid var(--line)}
article.guide .pick img{border-radius:12px;aspect-ratio:16/10;object-fit:cover;width:100%;height:auto}
article.guide .pick>*{min-width:0}
article.guide .gscore{display:inline-block;background:#FBF4E4;color:var(--ink);border:1px solid #EAD9B0;font-size:.8rem;padding:3px 10px;border-radius:999px;margin-top:8px}
article.guide h2{font-size:1.7rem}
article.guide p{margin-top:10px}
.cmp-wrap{overflow-x:auto;margin:26px 0 6px}
table.cmp{width:100%;border-collapse:collapse;font-size:.92rem;min-width:520px}
table.cmp th,table.cmp td{text-align:left;padding:12px 10px;border-bottom:1px solid var(--line);vertical-align:top}
table.cmp th{font-weight:600;color:var(--soft);font-size:.8rem;text-transform:uppercase;letter-spacing:.04em}
table.cmp a{white-space:nowrap}
article.guide .how{padding:26px 0;border-top:1px solid var(--line)}
article.guide .verdict{background:var(--forest);color:#F4F7F3;border-radius:14px;padding:24px;margin:30px 0 0}
article.guide .verdict h2{color:inherit}
.quick{background:var(--white);border-radius:14px;padding:20px 20px 8px;margin:22px 0 6px;box-shadow:0 1px 0 var(--line),0 8px 24px -18px rgba(30,43,37,.45)}
.quick h2{font-size:1.3rem}
.quick ol{list-style:none;margin:10px 0 0;counter-reset:q}
.quick li{display:grid;grid-template-columns:minmax(0,1fr);gap:4px 14px;padding:12px 0;border-top:1px solid var(--line);counter-increment:q}
.quick li>a:first-child{text-decoration:none;color:var(--ink)}
.quick li>a:first-child::before{content:counter(q) ". ";color:var(--forest);font-weight:700}
.quick li span{font-size:.88rem;color:var(--soft)}
.quick .btn{width:auto;justify-self:start;padding:8px 16px;font-size:.85rem}
@media (min-width:760px){.quick li{grid-template-columns:minmax(0,1fr) auto;align-items:center}.quick .btn{grid-row:1/3;grid-column:2}}
.sticky-cta{position:fixed;left:0;right:0;bottom:0;z-index:6;display:flex;align-items:center;gap:12px;justify-content:space-between;background:var(--ink);color:#F4F7F3;padding:10px 16px calc(10px + env(safe-area-inset-bottom))}
.sticky-cta span{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:.9rem}
.sticky-cta small{display:block;font-size:.7rem;opacity:.75;text-transform:uppercase;letter-spacing:.05em}
.sticky-cta .btn{width:auto;flex:none;padding:9px 16px}
@media (max-width:759px){body:has(.sticky-cta) footer.foot{padding-bottom:84px}}
@media (min-width:760px){.sticky-cta{display:none}}
.faq{margin-top:30px}
.faq details{border-top:1px solid var(--line);padding:16px 0}
.faq summary{cursor:pointer;font-weight:600}
.faq details p{color:var(--soft)}
.prose{max-width:720px;padding-bottom:40px}
.prose h2{font-size:1.5rem;margin-top:30px}
.prose p{margin-top:12px}
footer.foot{margin-top:72px;background:var(--ink);color:#C9D3CD;padding:42px 0;font-size:.9rem}
footer.foot .wrap{display:grid;gap:18px;grid-template-columns:repeat(auto-fit,minmax(220px,1fr))}
footer.foot a{color:#F4F7F3;text-decoration:none;display:block;padding:3px 0}
footer.foot .brand{color:#F4F7F3}
@media (min-width:760px){article.guide .pick{grid-template-columns:280px minmax(0,1fr);align-items:start}}
/* ---- Agent 11 redesign pass 1 ---- */
/* ---- Navigation (Agent 11): visible category bar on desktop, menu button on mobile ---- */
header.top{background:#fff;box-shadow:0 1px 0 var(--line)}
nav.cats-bar{border-top:1px solid var(--line);background:#fff}
nav.cats-bar .wrap{display:flex;flex-wrap:wrap;justify-content:center;gap:8px;padding-top:10px;padding-bottom:10px;height:auto}
nav.cats-bar a,.menu-panel a{display:inline-flex;align-items:center;gap:8px;text-decoration:none;color:#22252A;font-weight:600;font-size:.95rem;padding:9px 16px;border-radius:999px;background:#F2F4F2;border:1px solid var(--line);white-space:nowrap}
nav.cats-bar a:hover,.menu-panel a:hover{background:#FCE9E4;border-color:#E2725B}
nav.cats-bar a[aria-current],.menu-panel a[aria-current]{background:#22252A;color:#fff;border-color:#22252A}
.ico{font-size:1.1rem;line-height:1}
details.menu{display:none;position:static}
details.menu summary{list-style:none;cursor:pointer;display:inline-flex;align-items:center;gap:8px;background:#22252A;color:#fff;font-weight:700;font-size:.95rem;padding:10px 16px;border-radius:999px;min-height:44px}
details.menu summary::-webkit-details-marker{display:none}
details.menu summary .bars{display:inline-block;width:18px;height:2px;background:#fff;box-shadow:0 -6px 0 #fff,0 6px 0 #fff;margin:0 2px}
details.menu[open] summary{background:#E2725B}
.menu-panel{position:absolute;left:0;right:0;top:100%;background:#fff;border-top:1px solid var(--line);box-shadow:0 18px 30px -18px rgba(0,0,0,.35);padding:16px 22px 20px;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.menu-panel a{justify-content:flex-start;padding:14px 14px;border-radius:14px;font-size:1rem;white-space:normal}
nav.cats-bar a{font-size:.9rem;padding:7px 13px}nav.cats-bar a.home{display:none}
@media (max-width:999px){nav.cats-bar{display:none}details.menu{display:block}}
.btn{min-height:44px;box-shadow:0 2px 0 #C7922F}
.btn::after{content:"→";margin-left:6px;font-weight:700}
.trust{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:26px;list-style:none}
.trust li{background:var(--white);border-radius:12px;padding:12px 14px;font-size:.86rem;color:var(--soft);line-height:1.35;box-shadow:0 1px 0 var(--line)}
.trust b{display:block;color:var(--ink);font-size:.95rem}
@media (min-width:760px){.trust{grid-template-columns:repeat(4,minmax(0,1fr))}}
.pod{display:grid;grid-template-columns:minmax(0,1fr);background:var(--white);border-radius:20px;overflow:hidden;margin-top:30px;box-shadow:0 1px 0 var(--line),0 18px 40px -26px rgba(30,43,37,.55)}
.pod .ph img{aspect-ratio:4/3;object-fit:cover;width:100%;height:100%}
.pod .pb{padding:22px 20px 24px;display:flex;flex-direction:column;gap:10px}
.pod .kicker{font-size:.75rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--forest)}
.pod h2{font-size:clamp(1.5rem,3.4vw,2.2rem)}
.pod p{color:var(--soft)}
.pod ul{list-style:none;font-size:.95rem}
.pod li{padding:6px 0 6px 22px;position:relative;border-top:1px solid var(--line)}
.pod li::before{content:"✓";position:absolute;left:2px;color:var(--forest);font-weight:700}
.pod .btn{width:auto;align-self:flex-start;padding:12px 22px;font-size:1rem}
@media (min-width:760px){.pod{grid-template-columns:1.1fr 1fr}.pod .pb{padding:34px 34px 34px 30px;justify-content:center}}
.cats{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.cats a{position:relative;display:block;border-radius:14px;overflow:hidden;color:#fff;text-decoration:none;aspect-ratio:4/3;background:var(--forest)}
.cats img{width:100%;height:100%;object-fit:cover;transition:transform .3s}
.cats a:hover img{transform:scale(1.04)}
.cats span{position:absolute;inset:auto 0 0 0;padding:28px 12px 10px;background:linear-gradient(transparent,rgba(20,30,25,.82));font-weight:700;font-size:.98rem;line-height:1.2}
.cats small{display:block;font-weight:400;font-size:.78rem;opacity:.85}
@media (min-width:760px){.cats{grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}.cats a{aspect-ratio:16/9}}
.bestfor{display:inline-block;align-self:flex-start;background:#E6ECE7;color:var(--forest);font-size:.74rem;font-weight:700;padding:3px 9px;border-radius:999px;margin-top:8px}
table.cmp td.ti{width:76px}
table.cmp td.ti img{width:64px;height:64px;object-fit:cover;border-radius:10px}
table.cmp tr.top{background:#FBF4E4}
table.cmp .tp{display:inline-block;background:var(--brass);color:var(--ink);font-size:.7rem;font-weight:700;padding:2px 8px;border-radius:999px;margin-bottom:4px}
table.cmp td .btn{width:auto;padding:8px 14px;font-size:.82rem}
@media (max-width:759px){.item .btn::after{display:none}.item .btn .hm{display:none}table.cmp{min-width:0}table.cmp thead,table.cmp td:nth-child(3){display:none}table.cmp td{padding:10px 6px}table.cmp td a{white-space:normal}table.cmp td a.btn{white-space:nowrap;padding:8px 12px}table.cmp td .btn::after{display:none}table.cmp td.ti{width:52px}table.cmp td.ti img{width:48px;height:48px}}
.why{background:#E6ECE7;border-radius:14px;padding:18px 20px;margin:22px 0 6px;font-size:.92rem;color:var(--soft)}
.why b{color:var(--ink)}
.signup{background:var(--white);border:1px solid var(--line);border-radius:16px;padding:24px 22px;margin:34px 0 0;max-width:760px}
.signup h2{font-size:1.5rem}
.signup p{color:var(--soft);margin-top:8px}
.signup label{display:block;font-weight:600;font-size:.88rem;margin:16px 0 6px}
.signup-row{display:grid;grid-template-columns:minmax(0,1fr);gap:10px}
.signup input[type=email]{width:100%;min-height:48px;font:inherit;color:var(--ink);background:#fff;border:1px solid #87958D;border-radius:999px;padding:10px 18px}
.signup input[type=email]:focus-visible{outline:3px solid var(--brass);outline-offset:2px}
.signup .btn{border:0;font-family:inherit;cursor:pointer;font-size:.95rem;padding:12px 22px}
.signup .fine{font-size:.82rem}
@media (min-width:600px){.signup-row{grid-template-columns:minmax(0,1fr) auto}.signup .btn{width:auto}}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}.btn,.cats img{transition:none}}
"""
import hashlib
CSS_V = hashlib.md5(CSS.encode()).hexdigest()[:8]

LOGO = '<svg width="34" height="34" viewBox="0 0 64 64" aria-hidden="true"><path d="M8 30 32 10l24 20" fill="none" stroke="#E2725B" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/><path d="M18 30v20a4 4 0 0 0 4 4h20a4 4 0 0 0 4-4V30" fill="none" stroke="currentColor" stroke-width="7" stroke-linejoin="round"/><circle cx="32" cy="41" r="4.5" fill="#E2725B"/></svg>'
FAVICON = '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#E2725B"/><path d="M12 32 32 15l20 17" fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/><path d="M20 31v16a3 3 0 0 0 3 3h18a3 3 0 0 0 3-3V31" fill="none" stroke="#fff" stroke-width="7" stroke-linejoin="round"/><circle cx="32" cy="40" r="4" fill="#fff"/></svg>'
WORD = '<span class="wm">great<b>at</b>home</span>'

ICONS = {"kitchen": "🍳", "organization": "🧺", "furniture": "🛋️", "home-improvement": "🛠️", "pets": "🐾", "garden": "🌿", "guides": "📖", "": "🏠"}
NAV_LINKS = [("Home", "", "")] + [(c["name"], f"{c['slug']}/", c["slug"]) for c in CATS] + [("Buying guides", "guides/", "guides")]

def nav(active=""):
    return "".join(f'<a href="{{R}}{u}"{"" if u else " class=\"home\""}{" aria-current=\"page\"" if k == active else ""}><span class="ico" aria-hidden="true">{ICONS.get(k, "")}</span>{e(n)}</a>' for n, u, k in NAV_LINKS)

TRACKER = r"""<script>
/* Anonymous visit counter: no cookies, no personal data. Counts per day (UTC). */
(function(){try{
if(navigator.webdriver)return;
var A="https://abacus.jasoncameron.dev/hit/greatathome/",d=new Date().toISOString().slice(0,10).replace(/-/g,"");
function hit(k){try{fetch(A+k,{mode:"no-cors",keepalive:true});}catch(e){}}
var path=location.pathname.replace(/^\/greatathome\/?/,"").replace(/index\.html$/,"").replace(/\/$/,"");
var slug=(path||"home").replace(/[^A-Za-z0-9]+/g,"_").slice(0,40);
hit("v-"+d);hit("p-"+slug+"-"+d);
var ls=null;try{ls=localStorage;}catch(e){}
if(ls&&ls.getItem("gah_day")!==d){ls.setItem("gah_day",d);hit("u-"+d);}
var ss=null;try{ss=sessionStorage;}catch(e){}
if(ss&&!ss.getItem("gah_s")){ss.setItem("gah_s","1");var r=document.referrer||"",src="direct";
if(/pinterest|pin\.it/i.test(r)||/utm_source=pinterest/i.test(location.search))src="pinterest";
else if(/google\./i.test(r))src="google";else if(/bing\.|duckduckgo|yahoo\./i.test(r))src="search";
else if(r&&r.indexOf(location.host)<0)src="other";hit("s-"+src+"-"+d);}
document.addEventListener("click",function(ev){var a=ev.target.closest&&ev.target.closest('a[href*="amazon.com"]');if(!a)return;
var m=a.href.match(/\/dp\/([A-Z0-9]{10})/);hit("a-"+d);if(m)hit("ax-"+m[1]+"-"+d);},true);
}catch(e){}})();
</script>"""

def page(path, title, desc, body, active="", schema=None, depth=0, og_image=None, og_type="website", published=None):
    R = "../" * depth
    canon = BASE + path
    verify = "".join(f'<meta name="{k}" content="{e(S[f])}">\n' for f, k in (("gsc", "google-site-verification"), ("bing", "msvalidate.01"), ("pinterest_verify", "p:domain_verify")) if S.get(f))
    art = (f'<meta property="article:published_time" content="{published}">\n<meta property="article:modified_time" content="{S["updated"]}">\n<meta property="article:author" content="{S["name"]}">\n') if og_type == "article" and published else ""
    ld = "".join(f'<script type="application/ld+json">{json.dumps(s, ensure_ascii=False)}</script>' for s in (schema or []))
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{canon}">
<meta name="robots" content="{"noindex,follow" if path == "404.html" else "index,follow,max-image-preview:large"}">
{verify}<meta property="og:site_name" content="{S['name']}">
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{og_image or img(PRODS[0]['photo'],1200,630)}">
{art}<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#2F5D50">
<link rel="icon" href="{R}favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="preconnect" href="https://images.unsplash.com">
<link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;600;700&family=Outfit:wght@700&family=Young+Serif&display=swap" onload="this.onload=null;this.rel='stylesheet'">
<noscript><link href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;600;700&family=Outfit:wght@700&family=Young+Serif&display=swap" rel="stylesheet"></noscript>
<link rel="stylesheet" href="{R}style.css?v={CSS_V}">
{ld}
</head>
<body>
<a class="skip" href="#content">Skip to content</a>
<header class="top"><div class="wrap">
<a class="brand" href="{R or './'}">{LOGO}{WORD}</a>
<details class="menu"><summary aria-label="Open menu"><span class="bars" aria-hidden="true"></span>Menu</summary><nav class="menu-panel" aria-label="Categories">{nav(active).replace('{R}', R)}</nav></details>
</div>
<nav class="cats-bar" aria-label="Categories"><div class="wrap">{nav(active).replace('{R}', R)}</div></nav>
</header>
<main id="content">
{body.replace('{R}', R)}
</main>
<footer class="foot"><div class="wrap">
<div><a class="brand" href="{R or './'}">{LOGO}{WORD}</a><p style="margin-top:10px">Best-selling Amazon finds for the kitchen, home, pets and plants. Updated regularly.</p></div>
<div>{''.join(f'<a href="{R}{c["slug"]}/">{e(c["name"])}</a>' for c in CATS)}</div>
<div><a href="{R}guides/">Buying guides</a><a href="{R}about/">About</a><a href="{R}privacy/">Privacy &amp; affiliate disclosure</a><a href="{S['pinterest']}" rel="noopener" target="_blank">Pinterest</a></div>
<div><p>As an Amazon Associate I earn from qualifying purchases. Prices and availability change: check Amazon for the latest price.</p><p style="margin-top:8px">Photos: Unsplash.</p></div>
</div></footer>
<script>document.addEventListener("click",function(e){{var m=document.querySelector("details.menu[open]");if(m&&!m.contains(e.target))m.removeAttribute("open");}});</script>
{TRACKER}
<script async defer src="https://assets.pinterest.com/js/pinit.js" data-pin-hover="true" data-pin-tall="true"></script>
</body>
</html>"""
    f = OUT / path / "index.html" if path and not path.endswith(".html") else OUT / (path or "index.html")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(doc)

def stars(score):
    pct = max(0, min(100, score * 10))
    return f'<span class="score" title="GreatAtHome score (our editorial rating)"><span class="stars" aria-hidden="true"><i style="width:{pct:.0f}%"></i></span><b>{score:.1f}</b>/10</span>'

def item_html(p, h="h3"):
    pts = "".join(f"<li>{e(x)}</li>" for x in p["points"])
    b = p.get("badge", "")
    bcls = "b-" + b.split()[0].lower() if b else ""
    badge = f'<span class="badge {bcls}">{e(b)}</span>' if b else ""
    return f"""<article class="item" id="p-{p['asin']}">
<a class="ph" href="{amz(p['asin'])}" target="_blank" rel="nofollow sponsored noopener">{badge}<img src="{img(p['photo'],600,600)}" alt="{e(p['alt'])}" width="600" height="600" loading="lazy" decoding="async"></a>
<div class="ib">
{stars(p.get('score', 8.5))}
<{h}><a class="plink" href="{amz(p['asin'])}" target="_blank" rel="nofollow sponsored noopener">{e(p['name'])}</a></{h}>
<p>{e(p['short'])}</p>
<ul>{pts}</ul>
<span class="bestfor">Best for: {e(p['best'])}</span>{review_link(p['asin'], style=' style="margin:8px 0 0;font-size:.9rem"')}
<div class="cta"><a class="btn" href="{amz(p['asin'])}" target="_blank" rel="nofollow sponsored noopener">Check price<span class="hm">&nbsp;on Amazon</span></a></div>
</div>
</article>"""

def itemlist(name, items, url):
    return {"@context": "https://schema.org", "@type": "ItemList", "name": name, "url": url,
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": product_ld(p, url)} for i, p in enumerate(items)]}

def product_ld(p, url):
    """Product with OUR editorial review only (never Amazon ratings, review counts or prices)."""
    return {"@type": "Product", "name": p["name"], "url": f"{BASE}{p['cat']}/#p-{p['asin']}", "image": img(p["photo"], 800, 800),
            "description": p["short"], "category": CAT[p["cat"]]["name"],
            "review": {"@type": "Review", "author": {"@type": "Organization", "name": S["name"]},
                       "reviewRating": {"@type": "Rating", "ratingValue": p.get("score", 8.5), "bestRating": 10, "worstRating": 0},
                       "reviewBody": f"Best for: {p['best']}"}}

def guide_cards(gs):
    return "".join(f'<a href="{{R}}guides/{g["slug"]}/"><strong>{e(g["title"])}</strong><span>{e(g["meta"])}</span></a>' for g in gs)

def signup(where):
    """Weekly email signup box (Buttondown). Set site.newsletter to the Buttondown username to show it; empty = hidden."""
    if not S.get("newsletter"): return ""
    return f"""<section class="signup" aria-labelledby="nl-{where}"><h2 id="nl-{where}">One honest home pick a week</h2>
<p>A short weekly email: one popular product worth buying, who should skip it, and one tip to use it better.</p>
<form action="https://buttondown.com/api/emails/embed-subscribe/{e(S['newsletter'])}" method="post" target="_blank">
<label for="nl-email-{where}">Email address</label>
<div class="signup-row"><input id="nl-email-{where}" type="email" name="email" autocomplete="email" placeholder="you@example.com" required><input type="hidden" name="embed" value="1"><button class="btn" type="submit">Send me the picks</button></div></form>
<p class="fine">Free. You will get an email to confirm. Unsubscribe any time. Emails can include affiliate links. <a href="{{R}}privacy/">Privacy</a></p></section>"""

def crumbs(trail):
    sch = {"@context": "https://schema.org", "@type": "BreadcrumbList",
           "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": BASE + u} for i, (n, u) in enumerate(trail)]}
    links = " / ".join(f'<a href="{{R}}{u}">{e(n)}</a>' if i < len(trail) - 1 else e(n) for i, (n, u) in enumerate(trail))
    return f'<nav class="crumbs wrap" aria-label="Breadcrumb">{links}</nav>', sch

# ---------- Product of the day ----------
def pick_pod():
    """site.pod (ASIN) > ASIN in daily/product-of-day.md (project file, top section) > rotating top-scored pick by date."""
    a = S.get("pod", "")
    if a in BY_ASIN: return BY_ASIN[a]
    for f in (Path("/mnt/project-files/daily/product-of-day.md"), SRC / "product-of-day.md"):
        try:
            top = f.read_text().split("## History")[0]
            for m in re.findall(r"\b(B0[A-Z0-9]{8})\b", top):
                if m in BY_ASIN: return BY_ASIN[m]
        except OSError: pass
    import datetime
    best = sorted(PRODS, key=lambda p: -p.get("score", 0))[:14]
    return best[datetime.date.fromisoformat(S["updated"]).toordinal() % len(best)]
POD = pick_pod()

# ---------- Home ----------
shelf = "".join(f'<a href="{{R}}{p["cat"]}/"><img src="{img(p["photo"],360,480)}" alt="{e(p["alt"])}" width="360" height="480" loading="eager" fetchpriority="high"><span>{e(p["name"])}</span></a>' for p in PRODS[:6])
blocks = ""
for c in CATS:
    ps = [p for p in PRODS if p["cat"] == c["slug"]]
    if not ps: continue
    blocks += f"""<section class="block wrap" aria-labelledby="h-{c['slug']}"><div class="block-head"><div><h2 id="h-{c['slug']}">{e(c['name'])}</h2><p>{e(c['intro'])}</p></div><a class="more" href="{{R}}{c['slug']}/">All {e(c['name'].lower())} finds</a></div>
<div class="items">{''.join(item_html(p) for p in ps[:4])}</div></section>"""
guides_html = guide_cards(LISTS)
reviews_html = guide_cards(HEROES)
holiday_html = guide_cards(HOLIDAY)
HOLIDAY_HEAD = '<h2>Holiday gift ideas</h2><p>Our gift guides from the holiday season, still handy for birthdays and gift exchanges.</p>'
REVIEWS_HEAD = '<h2>Honest reviews</h2><p>One product, one question: who it is for, who should skip it, and what buyers keep reporting.</p>'

pod = POD
pod_html = f"""<section class="pod" aria-labelledby="pod-h"><a class="ph" href="{amz(pod['asin'])}" target="_blank" rel="nofollow sponsored noopener"><img src="{img(pod['photo'],900,675)}" alt="{e(pod['alt'])}" width="900" height="675" fetchpriority="high"></a>
<div class="pb"><span class="kicker">Product of the day</span><h2 id="pod-h">{e(pod['name'])}</h2>{stars(pod.get('score', 8.5))}<p>{e(pod['short'])}</p>
<ul>{''.join(f'<li>{e(x)}</li>' for x in pod['points'])}</ul><span class="bestfor">Best for: {e(pod['best'])}</span>
<a class="btn" href="{amz(pod['asin'])}" target="_blank" rel="nofollow sponsored noopener">Check price on Amazon</a>
<a href="{{R}}{pod['cat']}/" style="font-size:.9rem">More {e(CAT[pod['cat']]['name'].lower())} finds</a></div></section>"""
cat_tiles = "".join(f'<a href="{{R}}{c["slug"]}/"><img src="{img(ps[0]["photo"],480,360)}" alt="" width="480" height="360" loading="lazy" decoding="async"><span>{e(c["name"])}<small>{len(ps)} picks</small></span></a>'
                    for c in CATS for ps in [[p for p in PRODS if p["cat"] == c["slug"]]] if ps)
home = f"""<section class="hero wrap">
<h1 class="ht"><span class="ht-t">Things that make home a little easier.</span><span class="puff" style="--x:0%;--d:0.47s"></span><span class="puff" style="--x:8%;--d:0.59s"></span><span class="puff" style="--x:16%;--d:0.70s"></span><span class="puff" style="--x:24%;--d:0.81s"></span><span class="puff" style="--x:32%;--d:0.93s"></span><span class="puff" style="--x:40%;--d:1.04s"></span><span class="puff" style="--x:48%;--d:1.16s"></span><span class="puff" style="--x:56%;--d:1.27s"></span><span class="puff" style="--x:64%;--d:1.39s"></span><span class="puff" style="--x:72%;--d:1.50s"></span><span class="puff" style="--x:80%;--d:1.61s"></span><span class="puff" style="--x:88%;--d:1.73s"></span><span class="cart" aria-hidden="true"><svg viewBox="0 -6 60 56"><g transform="translate(34 16) scale(1.4) translate(-34 -16)"><rect x="16" y="4" width="13" height="12" rx="1.5" fill="#C89B6D"/><path d="M16 9h13" stroke="#A97D50" stroke-width="1.6"/><rect x="30.5" y="0" width="6" height="16" rx="2" fill="#4F9D69"/><rect x="32" y="-2" width="3" height="4" rx="1" fill="#3B7A51"/><path d="M37 16c0-6 3-10 7-10s6 4 6 10z" fill="#F2E3C6"/><path d="M41 7c-1-3 1-5 3-5" stroke="#7FB24A" stroke-width="2.4" fill="none" stroke-linecap="round"/><circle cx="51.5" cy="12" r="4" fill="#D9463A"/><path d="M51.5 8c0-2 1-3 2-3" stroke="#3B7A51" stroke-width="1.4" fill="none"/></g><path d="M12 14h44l-6 20H17z" fill="#E2725B" fill-opacity=".22"/><g fill="none" stroke="#E2725B" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"><path d="M2 5h7l8 29h33l6-20H12"/><path d="M15 21h38M16 27.5h35" stroke-width="2" opacity=".7"/><path d="M17 34l-2 5h34"/></g><circle cx="19" cy="44" r="4" fill="#22252A"/><circle cx="45" cy="44" r="4" fill="#22252A"/><circle cx="19" cy="44" r="1.5" fill="#fff"/><circle cx="45" cy="44" r="1.5" fill="#fff"/></svg></span></h1>
<p class="lede">We read the Amazon best-seller and trending lists every week and keep only the popular, highly rated products that fix a real problem at home.</p>
<ul class="trust"><li><b>Best sellers only</b>Thousands bought every month</li><li><b>Checked weekly</b>Products that drop are removed</li><li><b>Our own score</b><a href="{{R}}about/">How we pick</a></li><li><b>No sponsored spots</b>Nobody pays to be listed</li></ul>
{pod_html}
<p class="note">As an Amazon Associate I earn from qualifying purchases, at no extra cost to you.</p>
</section>
<section class="block wrap" aria-labelledby="h-cats"><div class="block-head"><div><h2 id="h-cats">Shop by room</h2></div></div><div class="cats">{cat_tiles}</div></section>
{f'<section class="block wrap"><div class="block-head"><div>{REVIEWS_HEAD}</div></div><div class="guide-links">{reviews_html}</div></section>' if HEROES else ''}<section class="block wrap"><div class="block-head"><div><h2>Buying guides</h2><p>Short guides that compare a few great options so you can decide fast.</p></div></div><div class="guide-links">{guides_html}</div></section>{f'<section class="block wrap"><div class="block-head"><div>{HOLIDAY_HEAD}</div></div><div class="guide-links">{holiday_html}</div></section>' if HOLIDAY else ''}
{'<div class="wrap">' + signup("home") + '</div>' if S.get("newsletter") else ""}
{blocks}"""
page("", "GreatAtHome: Best Amazon Home & Kitchen Finds", "Hand-picked best-selling Amazon finds for the kitchen, home organization, small-space furniture, DIY, pets and indoor plants.", home, "",
     [{"@context": "https://schema.org", "@type": "WebSite", "name": S["name"], "url": BASE},
      {"@context": "https://schema.org", "@type": "Organization", "name": S["name"], "url": BASE, "logo": BASE + "favicon.svg", "sameAs": [S["pinterest"]]},
      itemlist("Best Amazon home finds", PRODS, BASE)])

# ---------- Categories ----------
for c in CATS:
    ps = [p for p in PRODS if p["cat"] == c["slug"]]
    cr, csch = crumbs([("Home", ""), (c["name"], c["slug"] + "/")])
    body = f"""{cr}<header class="page-head wrap"><h1>{e(c['title'])}</h1><p>{e(c['intro'])}</p><p class="note">★ = our GreatAtHome score out of 10 (<a href="{{R}}about/">how we score</a>). As an Amazon Associate I earn from qualifying purchases.</p></header>
<section class="block wrap" style="padding-top:26px"><div class="items">{''.join(item_html(p, 'h2') for p in ps)}</div></section>"""
    rel = [g for g in GUIDES if any(BY_ASIN[a]["cat"] == c["slug"] for a in g["items"])] or GUIDES[:3]
    body += f'<section class="block wrap"><div class="block-head"><div><h2>Related buying guides</h2></div><a class="more" href="{{R}}guides/">All guides</a></div><div class="guide-links">{guide_cards(rel[:3])}</div></section>'
    page(c["slug"] + "/", f"{c['title']} ({S['updated'][:4]}) | GreatAtHome", c["meta"], body, c["slug"],
         [csch, itemlist(c["title"], ps, BASE + c["slug"] + "/")], depth=1, og_image=img(ps[0]["photo"], 1200, 630) if ps else None)

# ---------- Guides ----------
def video_ld(g):
    # VideoObject only when the real YouTube title and publish time are recorded (video_meta, taken from Buffer)
    vid, vm, vfile = g.get("video"), g.get("video_meta") or {}, g.get("video_file")
    if not ((vid or vfile) and vm.get("name") and vm.get("upload")): return []
    if vid:
        thumb, extra = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg", {"embedUrl": f"https://www.youtube-nocookie.com/embed/{vid}", "contentUrl": f"https://www.youtube.com/watch?v={vid}"}
    else:
        if not g.get("video_poster"): return []
        thumb, extra = BASE + g["video_poster"], {"contentUrl": BASE + vfile}
    o = {"@context": "https://schema.org", "@type": "VideoObject", "name": vm["name"], "description": vm.get("description") or g["meta"],
         "thumbnailUrl": [thumb], "uploadDate": vm["upload"], **extra}
    d = vm.get("duration_s")
    if d: o["duration"] = f"PT{d // 60}M{d % 60}S"
    ch = vm.get("chapters") or []
    if ch and d:
        o["hasPart"] = [{"@type": "Clip", "name": n, "startOffset": t, "endOffset": (ch[i + 1][0] if i + 1 < len(ch) else d),
                         "url": (f"https://www.youtube.com/watch?v={vid}&t={t}s" if vid else BASE + f"guides/{g['slug']}/")} for i, (t, n) in enumerate(ch)]
    return [o]
for g in GUIDES:
    ps = [BY_ASIN[a] for a in g["items"]]
    cr, csch = crumbs([("Home", ""), ("Guides", "guides/"), (g["title"], f"guides/{g['slug']}/")])
    picks = "".join(f"""<section class="pick" id="p-{p['asin']}"><a class="pimg" href="{amz(p['asin'])}" target="_blank" rel="nofollow sponsored noopener"><img src="{img(p['photo'],800,500)}" alt="{e(p['alt'])}" width="800" height="500" loading="lazy"></a>
<div><h2>{i+1}. <a class="plink" href="{amz(p['asin'])}" target="_blank" rel="nofollow sponsored noopener">{e(p['name'])}</a></h2><span class="gscore">Our score <b>{p['score']}/10</b></span><p>{e(p['short'])}</p><ul style="margin:10px 0 0 18px">{''.join(f'<li>{e(x)}</li>' for x in p['points'])}</ul>
<p><b>Best for:</b> {e(p['best'])}</p>{review_link(p['asin'], g['slug'])}{('<p><b>Keep in mind:</b> ' + e(g.get('limits', {}).get(p['asin'], '')) + '</p>') if g.get('limits', {}).get(p['asin']) else ''}<p style="margin-top:14px"><a class="btn" style="width:auto" href="{amz(p['asin'])}" target="_blank" rel="nofollow sponsored noopener">Check price on Amazon</a></p></div></section>""" for i, p in enumerate(ps))
    faq = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in g["faq"])
    # Optional comparison-article fields: table (bool), sections [[h2, text]], verdict (text)
    table = ""
    if g.get("table"):
        rows = "".join(f'<tr{" class=\"top\"" if i == 0 else ""}><td class="ti"><img src="{img(p["photo"],128,128)}" alt="" width="64" height="64" loading="lazy"></td><td>{"<span class=\"tp\">Top pick</span><br>" if i == 0 else ""}<a href="#p-{p["asin"]}" style="color:var(--ink)"><b>{e(p["name"])}</b></a></td><td>{e(p["best"])}</td><td>{p["score"]}/10</td><td><a class="btn" href="{amz(p["asin"])}" target="_blank" rel="nofollow sponsored noopener">Check price</a></td></tr>' for i, p in enumerate(ps))
        table = f'<div class="cmp-wrap"><table class="cmp"><thead><tr><th></th><th>Product</th><th>Best for</th><th>Our score</th><th></th></tr></thead><tbody>{rows}</tbody></table></div>'
    how = "".join(f'<section class="how"><h2>{e(h)}</h2><p>{e(t)}</p></section>' for h, t in g.get("sections", []))
    vid = g.get("video", "")
    # Optional self-hosted video ("video_file": "videos/x.mp4", "video_poster": "videos/x.jpg"); a YouTube id always wins
    vfile = "" if vid else g.get("video_file", "")
    # Hero pages with a video: keep an Amazon button above the fold on desktop (the embed pushes the picks down)
    vcta = (f'<p style="margin-top:14px"><a class="btn" style="width:auto" href="{amz(ps[0]["asin"])}" target="_blank" rel="nofollow sponsored noopener">Check price on Amazon</a></p>' if (vid or vfile) and ps else "")
    video = (f'<section class="how video"><h2>Watch the video review</h2><div style="position:relative;padding-top:56.25%;border-radius:14px;overflow:hidden">'
             f'<iframe src="https://www.youtube-nocookie.com/embed/{e(vid)}" title="{e(g["title"])} video" loading="lazy" allow="accelerometer; encrypted-media; picture-in-picture" allowfullscreen style="position:absolute;inset:0;width:100%;height:100%;border:0"></iframe></div>'
             f'<p><a href="https://www.youtube.com/watch?v={e(vid)}" rel="noopener">Watch on YouTube</a></p></section>') if vid else ""
    if vfile:
        vposter = f' poster="{{R}}{e(g["video_poster"])}"' if g.get("video_poster") else ""
        video = (f'<section class="how video"><h2>Watch the video review</h2><video controls playsinline preload="none"{vposter} '
                 f'style="width:100%;height:auto;aspect-ratio:16/9;border-radius:14px;background:#000"><source src="{{R}}{e(vfile)}" type="video/mp4">'
                 f'<a href="{{R}}{e(vfile)}">Download the video review</a></video></section>')
    verdict = f'<section class="verdict"><h2>Our verdict</h2><p>{e(g["verdict"])}</p></section>' if g.get("verdict") else ""
    gdate = g.get("date", S["updated"])
    gcats = list(dict.fromkeys(p["cat"] for p in ps))
    if is_hero(g):
        # Hero reviews link to ALL other hero reviews, never to gift guides
        others, rel_h = [x for x in HEROES if x is not g], "More honest reviews"
    else:
        others, rel_h = sorted((x for x in GUIDES if x is not g and (is_holiday(g) or not is_holiday(x))), key=lambda x: -len(set(BY_ASIN[a]["cat"] for a in x["items"]) & set(gcats)))[:3], "More buying guides"
    related = (f'<section class="how"><h2>Keep browsing</h2><p>' + " · ".join(f'<a href="{{R}}{cs}/">{e(CAT[cs]["title"])}</a>' for cs in gcats) + '</p></section>'
               + (f'<section class="how"><h2>{rel_h}</h2><div class="guide-links" style="margin-top:14px">{guide_cards(others)}</div></section>' if others else ""))
    # Conversion: quick picks above the fold (when no comparison table) + sticky mobile CTA for the top pick
    quick = "" if g.get("table") else ('<section class="quick"><h2>Quick picks</h2><ol>' + "".join(
        f'<li><a href="#p-{p["asin"]}"><b>{e(p["name"])}</b></a><span>Best for: {e(p["best"])}</span>'
        f'<a class="btn" href="{amz(p["asin"])}" target="_blank" rel="nofollow sponsored noopener">Check price on Amazon</a></li>' for p in ps) + '</ol></section>')
    top = ps[0]
    sticky = (f'<div class="sticky-cta" role="complementary" aria-label="Top pick"><span><small>Top pick</small>{e(top["name"])}</span>'
              f'<a class="btn" href="{amz(top["asin"])}" target="_blank" rel="nofollow sponsored noopener">Check price</a></div>')
    body = f"""{cr}<article class="guide wrap"><header class="page-head"><h1>{e(g['title'])}</h1><p>{e(g['intro'])}</p>
<p class="note">Updated {gdate}. As an Amazon Associate I earn from qualifying purchases.</p>{vcta}</header>{quick}{video}{table}<aside class="why"><b>Why trust this list:</b> every pick is a proven Amazon best seller bought thousands of times a month, re-checked every week, and scored by us. No brand paid to be here. <a href="{{R}}about/">How we pick</a></aside>{how}{picks}{verdict}{signup("guide")}
<section class="faq"><h2>Questions</h2>{faq}</section>{related}</article>{sticky}"""
    url = BASE + f"guides/{g['slug']}/"
    page(f"guides/{g['slug']}/", g.get("seo_title") or f"{g['title']} | GreatAtHome", g["meta"], body, "guides",
         [csch, itemlist(g["title"], ps, url),
          {"@context": "https://schema.org", "@type": "Article", "headline": g["title"], "description": g["meta"], "datePublished": gdate, "dateModified": S["updated"],
           "author": {"@type": "Organization", "name": S["name"]}, "publisher": {"@type": "Organization", "name": S["name"]}, "mainEntityOfPage": url, "image": img(ps[0]["photo"], 1200, 630)},
          {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in g["faq"]]}] + video_ld(g),
         depth=2, og_image=img(ps[0]["photo"], 1200, 630), og_type="article", published=gdate)

cr, csch = crumbs([("Home", ""), ("Guides", "guides/")])
page("guides/", "Home & Kitchen Buying Guides | GreatAtHome", "Short, practical buying guides for kitchen gifts, home organization, small-space living and DIY projects, built around proven Amazon best-sellers.",
     f'{cr}<header class="page-head wrap"><h1>Buying guides</h1><p>Quick comparisons of a few great options, so you can choose in minutes.</p></header>{f'<section class="block wrap" style="padding-top:26px"><div class="block-head"><div>{REVIEWS_HEAD}</div></div><div class="guide-links">{reviews_html}</div></section>' if HEROES else ''}<section class="block wrap" style="padding-top:26px"><div class="block-head"><div><h2>Buying guides</h2></div></div><div class="guide-links">{guides_html}</div></section>{f'<section class="block wrap"><div class="block-head"><div>{HOLIDAY_HEAD}</div></div><div class="guide-links">{holiday_html}</div></section>' if HOLIDAY else ''}',
     "guides", [csch], depth=1)

# ---------- About / Privacy / 404 ----------
page("about/", "About GreatAtHome", "How GreatAtHome picks its Amazon home and kitchen finds: only proven best-sellers, checked every week, with our own simple score out of ten.",
     """<div class="wrap prose"><header class="page-head"><h1>About GreatAtHome</h1></header>
<p>GreatAtHome collects practical, popular Amazon finds for the kitchen, home organization, small-space furniture, DIY, pets and indoor plants.</p>
<h2>How we pick products</h2><p>We only list products that are already selling well on Amazon, have strong ratings from many buyers and solve a real everyday problem. We check the lists again regularly and remove products that drop off.</p>
<h2>What our score means</h2><p>Each product gets a GreatAtHome score out of 10. It is our own editorial rating, based on how well the product sells on Amazon, how buyers rate it, how useful it is day to day and its value for money. It is not an Amazon rating: check the product page on Amazon for current customer reviews.</p>\n<h2>How we make money</h2><p>As an Amazon Associate I earn from qualifying purchases. When you buy through our links, Amazon pays us a small commission. Your price stays the same.</p></div>""", "", depth=1)
PRIVACY_INTRO = ("The only personal information this site collects is your email address, and only if you sign up for our weekly email. The site sets no cookies of its own."
                 if S.get("newsletter") else "This site does not collect personal information and sets no cookies of its own.")
PRIVACY_EMAIL = ("""<h2>Weekly email</h2><p>If you sign up, your email address is stored by our email provider, <a href="https://buttondown.com/legal/privacy" rel="noopener">Buttondown</a>, and used only to send you the GreatAtHome email. You confirm your address first, and we never sell or share the list. Emails can include affiliate links. Every email has an unsubscribe link that works right away.</p>"""
                 if S.get("newsletter") else "")
page("privacy/", "Privacy & Affiliate Disclosure | GreatAtHome", "GreatAtHome privacy policy and Amazon Associates affiliate disclosure: how our links work, what we earn, and what data this site does not collect.",
     """<div class="wrap prose"><header class="page-head"><h1>Privacy &amp; affiliate disclosure</h1></header>
<h2>Affiliate disclosure</h2><p>GreatAtHome is a participant in the Amazon Services LLC Associates Program, an affiliate advertising program designed to provide a means for sites to earn advertising fees by advertising and linking to Amazon.com. As an Amazon Associate I earn from qualifying purchases.</p>
<p>Prices and availability are accurate as of the date and time shown on Amazon and are subject to change.</p>
<h2>Privacy</h2><p>{PRIVACY_INTRO} We count page views and clicks anonymously (no cookies, no IP or personal data stored by us) with a simple public counter, so we know which pages are useful. Fonts load from Google Fonts and photos from Unsplash. When you click through to Amazon, Amazon's privacy policy and cookies apply, including the cookies used to credit referrals.</p>{PRIVACY_EMAIL}</div>""".replace("{PRIVACY_INTRO}", PRIVACY_INTRO).replace("{PRIVACY_EMAIL}", PRIVACY_EMAIL), "", depth=1)
page("404.html", "Page not found | GreatAtHome", "This page does not exist. Browse our kitchen, home organization, furniture, DIY, pet and garden picks, or read one of our short buying guides.",
     '<div class="wrap prose"><header class="page-head"><h1>This page moved or never existed.</h1><p>Browse the latest finds from the <a href="/greatathome/">home page</a>.</p></header></div>', "", depth=0)

# ---------- Assets ----------
(OUT / "style.css").write_text(re.sub(r"\n\s*", "", CSS))
(OUT / "favicon.svg").write_text(FAVICON)
(OUT / ".nojekyll").write_text("")
LASTMOD = {f"guides/{g['slug']}/": g.get("date", S["updated"]) for g in GUIDES}
LASTMOD.update({"about/": "2026-11-29", "privacy/": "2026-11-29"})
urls = [""] + [c["slug"] + "/" for c in CATS] + ["guides/"] + [f"guides/{g['slug']}/" for g in GUIDES] + ["about/", "privacy/"]
(OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
    "".join(f"<url><loc>{BASE}{u}</loc><lastmod>{LASTMOD.get(u, S['updated'])}</lastmod></url>\n" for u in urls) + "</urlset>\n")
if S.get("indexnow"):
    (OUT / f"{S['indexnow']}.txt").write_text(S["indexnow"])
(OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n")
for old in ["about.html", "privacy.html"]:
    (OUT / old).unlink(missing_ok=True)
print("built", len(urls), "pages")
