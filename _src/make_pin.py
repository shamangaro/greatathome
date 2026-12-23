#!/usr/bin/env python3
"""Render a 1000x1500 Pinterest pin: Unsplash photo + readable text band.

Single pin:
  python3 _src/make_pin.py --photo URL_OR_FILE --title "Renter Friendly Backsplash Idea" \
      [--subtitle "Before & After"] [--slug renter-backsplash] [--band bottom|top]
Queue (used by the GitHub Action, renders entries whose JPG is missing):
  python3 _src/make_pin.py --queue _src/pins.json

Output: pins/<slug>.jpg  ->  https://shamangaro.github.io/greatathome/pins/<slug>.jpg
Photo-free card (no product picture): queue entry with "card": {"pros": [...], "cons": [...], "note": "..."} and no "photo".
Rules: Unsplash photos only. No Amazon logos, prices or stars on pins.
"""
import argparse, io, json, re, sys, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

SRC = Path(__file__).resolve().parent
OUT = SRC.parent / "pins"
W, H = 1000, 1500
FOREST, PAPER, BRASS, INK = (47, 93, 80), (244, 247, 243), (227, 176, 75), (30, 43, 37)
SERIF = SRC / "fonts" / "YoungSerif-Regular.ttf"
SANS = SRC / "fonts" / "Figtree.ttf"


def font(path, size, weight=None):
    f = ImageFont.truetype(str(path), size)
    if weight:
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


def load_photo(src):
    if re.match(r"https?://", src):
        if "images.unsplash.com" in src or src.startswith("photo-"):
            src = re.sub(r"\?.*$", "", src) + "?w=1400&q=85&fm=jpg"
        elif not src.startswith("https://images.unsplash.com"):
            sys.exit("Only Unsplash photos are allowed (images.unsplash.com).")
        req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0 pin-maker"})
        data = urllib.request.urlopen(req, timeout=30).read()
    elif src.startswith("photo-"):
        return load_photo("https://images.unsplash.com/" + src)
    else:
        data = Path(src).read_bytes()
    return Image.open(io.BytesIO(data)).convert("RGB")


def wrap(draw, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def render(photo, title, subtitle="", band="bottom", footer="GreatAtHome"):
    img = ImageOps.fit(load_photo(photo), (W, H), Image.LANCZOS, centering=(0.5, 0.4))
    d = ImageDraw.Draw(img)
    pad, maxw = 64, W - 128
    # fit title: shrink until <= 4 lines
    for size in range(86, 47, -4):
        tf = font(SERIF, size)
        lines = wrap(d, title, tf, maxw)
        if len(lines) <= 4:
            break
    lh = int(size * 1.12)
    sf = font(SANS, 34, 700)
    ff = font(SANS, 28, 600)
    sub_h = 64 if subtitle else 0
    band_h = pad + sub_h + lh * len(lines) + 24 + 40 + pad - 10
    y0 = H - band_h if band == "bottom" else 0
    d.rectangle([0, y0, W, y0 + band_h], fill=PAPER)
    d.rectangle([0, y0 if band == "bottom" else y0 + band_h - 10, W, (y0 + 10) if band == "bottom" else y0 + band_h], fill=FOREST)
    y = y0 + pad
    if subtitle:
        st = subtitle.upper()
        tw = d.textlength(st, font=sf)
        d.rounded_rectangle([pad, y - 6, pad + tw + 36, y + 46], radius=26, fill=BRASS)
        d.text((pad + 18, y - 2), st, font=sf, fill=INK)
        y += sub_h
    for ln in lines:
        d.text((pad, y), ln, font=tf, fill=INK)
        y += lh
    y += 24
    d.text((pad, y), footer, font=ff, fill=FOREST)
    return img


def render_card(title, subtitle="", pros=(), cons=(), note="", footer="GreatAtHome"):
    """Photo-free 2:3 card: plain background, title, pros and cons. No product picture."""
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    pad, maxw = 72, W - 144
    for size in range(84, 47, -4):
        tf = font(SERIF, size)
        lines = wrap(d, title, tf, maxw)
        if len(lines) <= 3:
            break
    lh = int(size * 1.14)
    top_h = 120 + (70 if subtitle else 0) + lh * len(lines) + 70
    d.rectangle([0, 0, W, top_h], fill=FOREST)
    y = 110
    if subtitle:
        sf = font(SANS, 34, 700)
        st = subtitle.upper()
        tw = d.textlength(st, font=sf)
        d.rounded_rectangle([pad, y - 6, pad + tw + 36, y + 46], radius=26, fill=BRASS)
        d.text((pad + 18, y - 2), st, font=sf, fill=INK)
        y += 70
    for ln in lines:
        d.text((pad, y), ln, font=tf, fill=PAPER)
        y += lh
    y = top_h + 60
    hf = font(SANS, 40, 800)
    bf = font(SANS, 40, 500)
    bl = 54
    def block(label, items, mark, color):
        nonlocal y
        d.text((pad, y), label, font=hf, fill=color)
        y += 66
        for it in items:
            r = 17
            cy = y + 26
            d.ellipse([pad, cy - r, pad + 2 * r, cy + r], fill=color)
            mw = d.textlength(mark, font=hf)
            d.text((pad + r - mw / 2, cy - 27), mark, font=hf, fill=PAPER)
            for i, ln in enumerate(wrap(d, it, bf, maxw - 60)):
                d.text((pad + 56, y), ln, font=bf, fill=INK)
                y += bl
            y += 18
        y += 30
    if pros:
        block("THE GOOD", pros, "+", FOREST)
    if cons:
        block("WATCH OUT", cons, "-", (176, 84, 52))
    ff = font(SANS, 28, 600)
    if note:
        d.text((pad, H - 140), note, font=font(SANS, 26, 500), fill=(90, 100, 95))
    d.text((pad, H - 90), footer, font=ff, fill=FOREST)
    return img


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]


def save(img, slug):
    OUT.mkdir(exist_ok=True)
    p = OUT / f"{slug}.jpg"
    img.save(p, "JPEG", quality=86, optimize=True, progressive=True)
    print(f"{p.relative_to(SRC.parent)}  ->  https://shamangaro.github.io/greatathome/pins/{slug}.jpg")
    return p


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--photo"); a.add_argument("--title"); a.add_argument("--subtitle", default="")
    a.add_argument("--slug"); a.add_argument("--band", default="bottom", choices=["bottom", "top"])
    a.add_argument("--queue"); a.add_argument("--force", action="store_true")
    o = a.parse_args()
    if o.queue:
        made = 0
        for e in json.loads(Path(o.queue).read_text()):
            slug = e.get("slug") or slugify(e["title"])
            if (OUT / f"{slug}.jpg").exists() and not o.force:
                continue
            if e.get("card"):
                c = e["card"]
                img = render_card(e["title"], e.get("subtitle", ""), c.get("pros", []), c.get("cons", []), c.get("note", ""))
            else:
                img = render(e["photo"], e["title"], e.get("subtitle", ""), e.get("band", "bottom"))
            save(img, slug)
            made += 1
        print(f"rendered {made} new pin(s)")
        return
    if not (o.photo and o.title):
        a.error("--photo and --title are required (or use --queue)")
    save(render(o.photo, o.title, o.subtitle, o.band), o.slug or slugify(o.title))


if __name__ == "__main__":
    main()
