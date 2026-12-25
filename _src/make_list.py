#!/usr/bin/env python3
"""Long landscape video (1920x1080, 3-6 min) for YouTube: buyer guides like "Best Kitchen Gifts for Mom 2026".

Called from make_video.py for queue entries with "style": "list":

  {"slug": "...", "asin": "<any site product>", "style": "list", "title": "Best Kitchen Gifts for Mom 2026",
   "voice": "en-US-GuyNeural", "rate": "+4%", "bpm": 96, "music_seed": 2,
   "scenes": [
     {"photo": "photo-...", "say": "...", "chapter": "Intro", "focus": [0.5, 0.5],
      "card": {"type": "title", "text": "...", "sub": "..."}},
     {"photo": ..., "say": ..., "chapter": "#5 Crock-Pot slow cooker",
      "card": {"type": "number", "n": 5, "asin": "B003OAJGJO"}},
     {"photo": ..., "say": ..., "card": {"type": "points", "items": ["...", "...", "..."]}},
     {"photo": ..., "say": ..., "card": {"type": "limit", "text": "..."}},
     {"photo": ..., "say": ..., "card": {"type": "verdict", "text": "..."}},
     {"photo": ..., "say": ..., "card": {"type": "cta", "text": "Links for every product are in the description"}}]}

A scene's "say" is spoken (edge-tts) and shown as word-by-word captions. A scene with "chapter" starts a
YouTube chapter: videos/<slug>.chapters.txt is written next to the MP4 (paste it into the description).
Rules: Unsplash photos only (use photos already checked on the site), products on the site only, no price, no stars.
"""
import random, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_video as mv
import make_story as ms
from make_pin import load_photo, font, wrap, FOREST, PAPER, BRASS, INK, SERIF, SANS

LW, LH = 1920, 1080
WHITE = (255, 255, 255)
XF = 0.5


def _set_size(w, h):
    mv.W, mv.H, ms.W, ms.H = w, h, w, h


def plain_bg():
    g = Image.linear_gradient("L").resize((LW + 400, LH + 225))
    return Image.composite(Image.new("RGB", g.size, (20, 48, 38)), Image.new("RGB", g.size, FOREST), g)


def layer():
    return Image.new("RGBA", (LW, LH), (0, 0, 0, 0))


def shade_left(img, strength=170):
    g = Image.linear_gradient("L").rotate(90, expand=True).resize((LW, LH))  # 255 left -> 0 right
    g = g.point(lambda v: int(strength * (v / 255) ** 1.6))
    bot = Image.linear_gradient("L").resize((LW, LH)).point(lambda v: int(150 * max(0, (v - 150) / 105) ** 1.4))
    from PIL import ImageChops
    g = ImageChops.lighter(g, bot)
    return Image.composite(Image.new("RGB", (LW, LH), (10, 14, 12)), img, g)


def chip(d, x, y, text, f, fill, color):
    tw = d.textlength(text, font=f)
    d.rounded_rectangle([x, y, x + tw + 44, y + f.size + 26], radius=(f.size + 26) // 2, fill=fill)
    d.text((x + 22, y + 10), text, font=f, fill=color)
    return y + f.size + 26


def card_layer(card, P, title):
    ov = layer(); d = ImageDraw.Draw(ov)
    t = card.get("type")
    x, maxw = 110, 820
    if t == "title":
        y = 250
        y = chip(d, x, y, card.get("sub", "Buyer's guide").upper(), font(SANS, 34, 800), BRASS, INK) + 40
        for size in range(104, 60, -4):
            tf = font(SERIF, size); lines = wrap(d, card["text"], tf, maxw)
            if len(lines) <= 4:
                break
        for ln in lines:
            mv.text_shadow(d, (x, y), ln, tf); y += int(size * 1.15)
    elif t == "number":
        p = P[card["asin"]]
        nf = font(SERIF, 230)
        mv.text_shadow(d, (x - 6, 150), card.get("label", f"#{card['n']}"), nf, fill=BRASS)
        y = 430
        for ln in wrap(d, p["name"], font(SERIF, 64), maxw)[:3]:
            mv.text_shadow(d, (x, y), ln, font(SERIF, 64)); y += 76
        y += 24
        y = chip(d, x, y, "Best for: " + card.get("best", p["best"]), font(SANS, 36, 700), PAPER + (240,), FOREST) + 18
        chip(d, x, y, f"GreatAtHome score {float(p['score']):.1f}/10", font(SANS, 32, 800), BRASS, INK)
    elif t in ("points", "limit", "verdict", "cta"):
        head = {"points": "Why it's worth it", "limit": "Keep in mind", "verdict": "Our verdict",
                "cta": "Links in the description"}[t]
        head = card.get("head") or head
        items = card.get("items") or [card.get("text", "")]
        bf = font(SANS, 44 if t == "points" else 46, 700)
        rows = [wrap(d, it, bf, maxw - 120 if t == "points" else maxw - 60) for it in items]
        h = 120 + sum(56 * len(r) + 34 for r in rows) + 40
        y0 = max(110, (LH - 200 - h) // 2)
        d.rounded_rectangle([x - 30, y0, x + maxw + 40, y0 + h], radius=36, fill=PAPER + (246,))
        d.rectangle([x + 10, y0, x + 220, y0 + 12], fill=(FOREST if t != "limit" else BRASS))
        hf = font(SANS, 40, 800)
        d.text((x + 10, y0 + 44), head.upper(), font=hf, fill=(FOREST if t != "limit" else (150, 95, 20)))
        y = y0 + 120
        for r in rows:
            if t == "points":
                d.ellipse([x + 14, y + 8, x + 58, y + 52], fill=FOREST)
                d.line([(x + 25, y + 31), (x + 33, y + 40), (x + 48, y + 21)], fill=WHITE, width=6)
                tx = x + 90
            else:
                tx = x + 10
            for ln in r:
                d.text((tx, y), ln, font=bf, fill=INK); y += 56
            y += 34
        if t == "cta":
            d.text((x + maxw - 40, y0 + 50), "#ad", font=font(SANS, 34, 700), fill=FOREST)
    return ov


def caption_frame(words, n_shown, cur):
    ov = layer(); d = ImageDraw.Draw(ov)
    f = font(SANS, 50, 800)
    maxw = LW - 520
    lines, line = [], []
    for i, w in enumerate(words):
        test = " ".join(x for _, x in line + [(i, w)])
        if line and d.textlength(test, font=f) > maxw:
            lines.append(line); line = []
        line.append((i, w))
    if line:
        lines.append(line)
    # show the 2-line window that holds the current word
    li = next((k for k, ln in enumerate(lines) if ln[-1][0] >= cur), len(lines) - 1)
    start = li - (li % 2)
    win = [ln for ln in lines[start:start + 2] if ln[0][0] < n_shown] or lines[start:start + 1]
    lh = 64
    hbox = lh * len(win) + 36
    y0 = LH - 70 - hbox
    wbox = max(d.textlength(" ".join(w for _, w in ln), font=f) for ln in win) + 70
    x0 = (LW - wbox) / 2
    d.rounded_rectangle([x0, y0, x0 + wbox, y0 + hbox], radius=26, fill=(12, 18, 15, 170))
    y = y0 + 16
    for ln in win:
        x = (LW - d.textlength(" ".join(w for _, w in ln), font=f)) / 2
        for i, w in ln:
            if i < n_shown:
                d.text((x + 2, y + 3), w, font=f, fill=(0, 0, 0, 120))
                d.text((x, y), w, font=f, fill=BRASS if i == cur else WHITE)
            x += d.textlength(w + " ", font=f)
        y += lh
    return ov


def chrome_layer(progress, chapter):
    ov = layer(); d = ImageDraw.Draw(ov)
    d.rectangle([0, LH - 8, LW, LH], fill=(255, 255, 255, 50))
    d.rectangle([0, LH - 8, int(LW * progress), LH], fill=BRASS + (255,))
    f = font(SANS, 32, 800)
    mv.text_shadow(d, (LW - 60 - d.textlength("GreatAtHome", font=f), 44), "GreatAtHome", f)
    if chapter:
        cf = font(SANS, 28, 700)
        tw = d.textlength(chapter, font=cf)
        d.rounded_rectangle([LW - 90 - tw, 96, LW - 50, 146], radius=25, fill=(12, 18, 15, 150))
        d.text((LW - 70 - tw, 105), chapter, font=cf, fill=WHITE)
    return ov


def fmt(t):
    t = int(t)
    return f"{t // 60}:{t % 60:02d}"


def render_list(prod, e, slug):
    old = (mv.W, mv.H)
    _set_size(LW, LH)
    try:
        return _render(e, slug)
    finally:
        _set_size(*old)


def _render(e, slug):
    mv.OUT.mkdir(exist_ok=True)
    P = mv.products()
    tmp = Path(tempfile.mkdtemp())
    scenes = [dict(s) for s in e["scenes"]]
    t, chapter = 0.0, ""
    for i, s in enumerate(scenes):
        vp = tmp / f"vo{i}.mp3"
        s["vo"] = vp if mv.tts(s["say"], vp, e.get("voice"), e.get("rate")) else None
        vd = mv.dur_of(vp) if s["vo"] else 0.4 * len(s["say"].split()) + 0.4
        s["vd"] = vd
        s["dur"] = max(3.0, vd + 0.7)
        s["start"] = t
        if s.get("chapter"):
            chapter = s["chapter"]; s["is_ch"] = True
        s["ch"] = chapter
        t += s["dur"]
    total = t
    cache = {}
    rnd = random.Random(slug)
    for i, s in enumerate(scenes):
        if s["photo"] not in cache:
            # "plain" = brand-free dark green gradient (for a product we have no real photo of)
            cache[s["photo"]] = mv.cover(plain_bg() if s["photo"] == "plain" else load_photo(s["photo"]), 1.0)
        fx, fy = s.get("focus", [0.5, 0.5])
        s["move"] = ms.MOVES[(i + rnd.randint(0, 4)) % len(ms.MOVES)](fx, fy)
        s["words"] = s["say"].split()
        s["trans"] = ms.TRANS[(i + rnd.randint(0, 4)) % len(ms.TRANS)]
        s["card_ov"] = card_layer(s["card"], P, e.get("title", "")) if s.get("card") else None
    # "Scan to shop" QR card, top-right under the chapter chip, from scene 2 to the end
    qr = mv.qr_layer(mv.qr_url(P[e["asin"]], e), LW, LH, LW - 40 - 236, 170, 200)

    def scene_frame(i, tt):
        s = scenes[i]
        lt = tt - s["start"]
        z0, z1, c0, c1 = s["move"]
        fr = mv.kb_frame(cache[s["photo"]], z0, z1, c0, c1, (lt + XF) / (s["dur"] + 2 * XF))
        fr = shade_left(fr, 175 if s["card_ov"] else 90)
        if s["card_ov"]:
            a = mv.ease(lt / 0.5)
            fr = mv.paste_fade(fr, s["card_ov"], a, dy=30 * (1 - a))
        words = s["words"]
        speak = max(0.6, s["vd"] - 0.1)
        k = min(len(words), int(max(0.0, lt - 0.1) / speak * len(words)) + 1)
        fr = mv.paste_fade(fr, caption_frame(words, k, k - 1), 1.0)
        if qr is not None and i > 0:
            fr = mv.paste_fade(fr, qr, mv.ease(lt / 0.5) if i == 1 else 1.0)
        fr = mv.paste_fade(fr, chrome_layer(min(1.0, tt / total), s["ch"]), 1.0)
        return fr

    silent = tmp / "v.mp4"
    fps = 25
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{LW}x{LH}",
           "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p",
           "-profile:v", "high", str(silent)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(total * fps)
    cover_frame = None
    for fi in range(n):
        tt = fi / fps
        i = max(j for j, s in enumerate(scenes) if s["start"] <= tt)
        fr = scene_frame(i, tt)
        if i + 1 < len(scenes) and tt > scenes[i + 1]["start"] - XF:
            p = (tt - (scenes[i + 1]["start"] - XF)) / XF
            fr = ms.transition(fr, scene_frame(i + 1, scenes[i + 1]["start"]), p, scenes[i]["trans"])
        if fi == int(2.0 * fps):
            cover_frame = fr
        ff.stdin.write(fr.tobytes())
    ff.stdin.close()
    if ff.wait():
        sys.exit("ffmpeg failed")

    music = tmp / "m.wav"
    ms.upbeat_music(music, total + 0.3, bpm=int(e.get("bpm", 96)), seed=int(e.get("music_seed", 1)))
    inputs, filt, labels, k = ["-i", str(silent), "-i", str(music)], [], [], 2
    for i, s in enumerate(scenes):
        if not s["vo"]:
            continue
        ms_ = int((s["start"] + 0.1) * 1000)
        inputs += ["-i", str(s["vo"])]
        filt.append(f"[{k}:a]aresample={mv.SR},adelay={ms_}|{ms_},volume=1.7[v{i}]")
        labels.append(f"[v{i}]"); k += 1
    if labels:
        # amix has an input limit in practice; mix voice lines in groups of 16
        groups = [labels[j:j + 16] for j in range(0, len(labels), 16)]
        glabels = []
        for gi, g in enumerate(groups):
            filt.append(f"{''.join(g)}amix=inputs={len(g)}:normalize=0[g{gi}]"); glabels.append(f"[g{gi}]")
        filt.append(f"{''.join(glabels)}amix=inputs={len(glabels)}:normalize=0[vo]" if len(glabels) > 1
                    else f"{glabels[0]}anull[vo]")
        filt.append("[1:a]volume=0.12[m]")
        filt.append("[m][vo]amix=inputs=2:normalize=0,alimiter=limit=0.9[a]")
    else:
        filt.append("[1:a]volume=0.5,alimiter=limit=0.9[a]")
    mp4 = mv.OUT / f"{slug}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filt),
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", str(mv.SR),
                    "-t", f"{total:.2f}", "-movflags", "+faststart", str(mp4)], check=True)
    cover_frame.save(mv.OUT / f"{slug}.jpg", "JPEG", quality=90, optimize=True, progressive=True)
    chapters = [f"{fmt(s['start'])} {s['chapter']}" for s in scenes if s.get("is_ch")]
    if chapters and not chapters[0].startswith("0:00"):
        chapters[0] = "0:00 " + chapters[0].split(" ", 1)[1]
    (mv.OUT / f"{slug}.chapters.txt").write_text("\n".join(chapters) + f"\n# total {fmt(total)}\n")
    print(f"  list: {len(scenes)} scenes, {total:.1f}s, {len(labels)} voice lines")
    print(f"videos/{slug}.mp4  ->  https://shamangaro.github.io/greatathome/videos/{slug}.mp4")
    return mp4
