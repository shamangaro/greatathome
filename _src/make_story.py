#!/usr/bin/env python3
"""Storytelling Short (25-40 s, 1080x1920) for YouTube Shorts + Pinterest video pins.

Structure (one Unsplash photo per scene, each with its own camera move):
  hook (problem) -> problem -> product as the solution -> 3 benefits -> use case -> CTA card
Captions are animated word by word in sync with the voice (edge-tts), varied transitions,
our own synthesized upbeat music. Called from make_video.py for queue entries with "style": "story":

  {"slug": "...", "asin": "...", "style": "story",
   "scenes": [{"photo": "photo-...", "say": "...", "focus": [0.5, 0.5]}, ...],   # 7 scenes
   "cta_photo": "photo-...", "cta_say": "The link is in the description."}

Rules: Unsplash photos only, only products on the site, no price, no Amazon stars.
"""
import math, random, subprocess, sys, tempfile, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_pin import load_photo, font, wrap, FOREST, PAPER, BRASS, INK, SERIF, SANS
from make_video import (W, H, FPS, OUT, ease, cover, kb_frame, layer, paste_fade, text_shadow,
                        cta_layer, tts, dur_of, SR, qr_layer, qr_url)

WHITE = (255, 255, 255)
XF = 0.35  # transition length


# ------------------------------------------------------------------ music (upbeat, our own)

def plain_bg():
    g = Image.linear_gradient("L").resize((W + 200, H + 360))
    return Image.composite(Image.new("RGB", g.size, (20, 48, 38)), Image.new("RGB", g.size, FOREST), g)

def upbeat_music(path, dur, bpm=112, seed=0):
    import numpy as np
    t = np.arange(int(dur * SR)) / SR
    out = np.zeros_like(t)
    beat = 60 / bpm
    prog = [[261.63, 329.63, 392.00], [220.00, 261.63, 329.63], [174.61, 220.00, 261.63], [196.00, 246.94, 293.66]]
    nbeats = int(dur / beat) + 1
    for b in range(nbeats):
        s = int(b * beat * SR)
        if s >= len(t):
            break
        ch = prog[(b // 4 + seed) % 4]
        # kick on every beat
        e = min(s + int(0.25 * SR), len(t)); tt = t[s:e] - t[s]
        out[s:e] += 0.55 * np.exp(-tt * 18) * np.sin(2 * np.pi * (55 + 90 * np.exp(-tt * 30)) * tt)
        # offbeat hat (noise)
        hs = s + int(beat / 2 * SR); he = min(hs + int(0.05 * SR), len(t))
        if hs < len(t):
            rng = np.random.default_rng(b)
            out[hs:he] += 0.07 * rng.standard_normal(he - hs) * np.exp(-(t[hs:he] - t[hs]) * 60)
        # bass on the beat
        out[s:e] += 0.22 * np.exp(-tt * 6) * np.sin(2 * np.pi * ch[0] / 2 * tt)
        # chord stab on beats 2 and 4
        if b % 2 == 1:
            ce = min(s + int(0.35 * SR), len(t)); ct = t[s:ce] - t[s]
            out[s:ce] += 0.06 * np.exp(-ct * 8) * sum(np.sin(2 * np.pi * f * 2 * ct) for f in ch)
        # bright pluck sixteenth arpeggio
        for k in range(2):
            ps = s + int(k * beat / 2 * SR); pe = min(ps + int(0.25 * SR), len(t))
            if ps >= len(t):
                break
            pt = t[ps:pe] - t[ps]
            out[ps:pe] += 0.07 * np.exp(-pt * 12) * np.sin(2 * np.pi * ch[(b * 2 + k) % 3] * 4 * pt)
    fade = np.minimum(1, np.minimum(t / 0.5, (dur - t) / 1.5))
    out = out * fade
    out = out / (np.abs(out).max() + 1e-9) * 0.7
    st = np.stack([out, np.roll(out, 220)], 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype("<i2").tobytes())


# ------------------------------------------------------------------ captions
CAP_F = None


def caption_frame(words, n_shown, cur, y_center, big=False):
    """Word-by-word caption: shown words in white, current word brass, in a dark rounded box."""
    f = font(SANS, 76 if big else 64, 800)
    ov = layer(); d = ImageDraw.Draw(ov)
    maxw = W - 160
    lines, line = [], []
    for i, w in enumerate(words):
        test = " ".join(x for _, x in line + [(i, w)])
        if line and d.textlength(test, font=f) > maxw:
            lines.append(line); line = []
        line.append((i, w))
    if line:
        lines.append(line)
    lh = int(f.size * 1.22)
    hbox = lh * len(lines) + 56
    y0 = int(y_center - hbox / 2)
    shown_lines = [ln for ln in lines if ln[0][0] < n_shown]
    if not shown_lines:
        return ov
    wbox = max(d.textlength(" ".join(w for _, w in ln), font=f) for ln in lines) + 80
    x0 = (W - wbox) / 2
    d.rounded_rectangle([x0, y0, x0 + wbox, y0 + hbox], radius=34, fill=(12, 18, 15, 175))
    y = y0 + 28
    for ln in lines:
        x = (W - d.textlength(" ".join(w for _, w in ln), font=f)) / 2
        for i, w in ln:
            if i < n_shown:
                col = BRASS if i == cur else WHITE
                d.text((x + 2, y + 3), w, font=f, fill=(0, 0, 0, 120))
                d.text((x, y), w, font=f, fill=col)
            x += d.textlength(w + " ", font=f)
        y += lh
    return ov


def tag_layer(text):
    ov = layer(); d = ImageDraw.Draw(ov)
    f = font(SANS, 40, 800)
    # sits to the right of the "Scan to shop" QR card (x 40-330), so the two never overlap
    x0, x1 = 360, W - 40
    lines = wrap(d, text, f, x1 - x0 - 56)[:3]
    y = 170
    for ln in lines:
        tw = d.textlength(ln, font=f)
        cx = (x0 + x1) / 2
        d.rounded_rectangle([cx - tw / 2 - 28, y - 8, cx + tw / 2 + 28, y + 56], radius=30, fill=BRASS)
        d.text((cx - tw / 2, y), ln, font=f, fill=INK)
        y += 74
    return ov


def banner_layer(text):
    """Optional urgency line (videos.json "banner"), shown on the hook scene only, top center."""
    ov = layer(); d = ImageDraw.Draw(ov)
    f = font(SANS, 42, 800)
    lines = wrap(d, text, f, W - 200)[:2]
    y = 170
    for ln in lines:
        tw = d.textlength(ln, font=f)
        d.rounded_rectangle([(W - tw) / 2 - 30, y - 10, (W + tw) / 2 + 30, y + 60], radius=32, fill=(178, 34, 34, 235))
        d.text(((W - tw) / 2, y), ln, font=f, fill=WHITE)
        y += 80
    return ov


def chrome_layer(progress):
    """Brand + thin progress bar at the top."""
    ov = layer(); d = ImageDraw.Draw(ov)
    d.rectangle([0, 0, W, 10], fill=(255, 255, 255, 60))
    d.rectangle([0, 0, int(W * progress), 10], fill=BRASS + (255,))
    f = font(SANS, 34, 800)
    text_shadow(d, (60, 60), "GreatAtHome", f)
    return ov


# ------------------------------------------------------------------ camera moves
MOVES = [
    lambda fx, fy: (1.05, 1.22, (fx, fy), (fx, fy)),                    # push in
    lambda fx, fy: (1.25, 1.06, (fx, fy), (fx, fy)),                    # pull out
    lambda fx, fy: (1.25, 1.25, (fx - 0.12, fy), (fx + 0.12, fy)),      # pan right
    lambda fx, fy: (1.25, 1.25, (fx + 0.12, fy), (fx - 0.12, fy)),      # pan left
    lambda fx, fy: (1.22, 1.30, (fx, fy + 0.08), (fx, fy - 0.08)),      # tilt up + push
]
TRANS = ["fade", "slide_left", "zoom", "slide_up", "wipe"]


def transition(a, b, p, kind):
    p = ease(p)
    if kind == "fade":
        return Image.blend(a, b, p)
    if kind == "slide_left":
        out = a.copy(); dx = int(W * p)
        out.paste(a.crop((dx, 0, W, H)), (0, 0)); out.paste(b.crop((0, 0, dx, H)), (W - dx, 0))
        return out
    if kind == "slide_up":
        out = a.copy(); dy = int(H * p)
        out.paste(a.crop((0, dy, W, H)), (0, 0)); out.paste(b.crop((0, 0, W, dy)), (0, H - dy))
        return out
    if kind == "zoom":
        z = 1 + 0.25 * p
        cw, ch = W / z, H / z
        za = a.transform((W, H), Image.EXTENT, ((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2), Image.BILINEAR)
        return Image.blend(za, b, p)
    if kind == "wipe":
        out = a.copy(); x = int(W * p)
        out.paste(b.crop((0, 0, x, H)), (0, 0))
        return out
    return b


def shade_bottom(img, strength=150):
    g = Image.linear_gradient("L").resize((W, H))  # 0 top -> 255 bottom
    g = g.point(lambda v: int(strength * max(0, (v - 90) / 165) ** 1.3))
    black = Image.new("RGB", (W, H), (10, 14, 12))
    return Image.composite(black, img, g)


# ------------------------------------------------------------------ render
def render_story(prod, e, slug):
    OUT.mkdir(exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    scenes = [dict(s) for s in e["scenes"]]
    scenes.append({"photo": e.get("cta_photo") or prod["photo"], "say": e.get("cta_say") or
                   "Tap our channel name for the link. Follow for more home finds!", "cta": True})
    # voice first: scene length follows the voice
    t = 0.0
    for i, s in enumerate(scenes):
        vp = tmp / f"vo{i}.mp3"
        s["vo"] = vp if tts(s["say"], vp, e.get("voice"), e.get("rate")) else None
        vd = dur_of(vp) if s["vo"] else 0.36 * len(s["say"].split()) + 0.4
        s["vd"] = vd
        s["dur"] = max(2.6, vd + (1.4 if s.get("cta") else 0.45))
        s["start"] = t
        t += s["dur"]
    total = t
    cache = {}
    rnd = random.Random(slug)
    for i, s in enumerate(scenes):
        if s["photo"] not in cache:
            # "plain" = brand-free dark green gradient (product with no real photo)
            cache[s["photo"]] = cover(plain_bg() if s["photo"] == "plain" else load_photo(s["photo"]), 1.0)
        fx, fy = s.get("focus", [0.5, 0.5])
        s["move"] = MOVES[(i + rnd.randint(0, 4)) % len(MOVES)](fx, fy)
        s["words"] = s.get("caption", s["say"]).split()
        s["trans"] = TRANS[i % len(TRANS)]
    tag = tag_layer(prod["name"])
    banner = banner_layer(e["banner"]) if e.get("banner") else None
    # "Scan to shop" QR card (top-left, clear of YouTube/Pinterest UI), from scene 2 to the end
    qr = qr_layer(qr_url(prod, e), W, H, 40, 150, 250)
    cta = cta_layer(prod["name"], float(prod["score"]), e.get("best", prod["best"]), e.get("cta_label", "Tap the link to shop" if slug.endswith("-pin") else "Link on our channel page"))

    def scene_frame(i, tt):
        s = scenes[i]
        lt = tt - s["start"]
        z0, z1, c0, c1 = s["move"]
        fr = kb_frame(cache[s["photo"]], z0, z1, c0, c1, (lt + XF) / (s["dur"] + 2 * XF))
        fr = shade_bottom(fr, 110 if i else 60)
        if s.get("cta"):
            a = ease(lt / 0.45)
            fr = paste_fade(fr, cta, a, dy=60 * (1 - a))
        else:
            if i == 0 and banner is not None:
                a = ease(lt / 0.4)
                fr = paste_fade(fr, banner, a, dy=-30 * (1 - a))
            if i == 2:  # product reveal tag
                a = ease(lt / 0.4)
                fr = paste_fade(fr, tag, a, dy=-30 * (1 - a))
            words = s["words"]
            speak = max(0.6, s["vd"] - 0.1)
            k = min(len(words), int(max(0.0, lt - 0.12) / speak * len(words)) + 1)
            fr = paste_fade(fr, caption_frame(words, k, k - 1, 720 if i == 0 else 1330, big=(i == 0)), 1.0)
        if qr is not None and i > 0:
            fr = paste_fade(fr, qr, ease(lt / 0.4) if i == 1 else 1.0)
        fr = paste_fade(fr, chrome_layer(min(1.0, tt / total)), 1.0)
        return fr

    silent = tmp / "v.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
           "-profile:v", "high", str(silent)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(total * FPS)
    cover_frame = None
    for fi in range(n):
        tt = fi / FPS
        i = max(j for j, s in enumerate(scenes) if s["start"] <= tt)
        fr = scene_frame(i, tt)
        if i + 1 < len(scenes) and tt > scenes[i + 1]["start"] - XF:
            p = (tt - (scenes[i + 1]["start"] - XF)) / XF
            fr = transition(fr, scene_frame(i + 1, scenes[i + 1]["start"]), p, scenes[i]["trans"])
        if fi == int(1.4 * FPS):
            cover_frame = fr
        ff.stdin.write(fr.tobytes())
    ff.stdin.close()
    if ff.wait():
        sys.exit("ffmpeg failed")

    # audio: upbeat music ducked under the voice lines
    music = tmp / "m.wav"; upbeat_music(music, total + 0.3, bpm=int(e.get("bpm", 112)),
                                          seed=int(e.get("music_seed", sum(map(ord, slug)) % 4)))
    inputs, filt, labels, k = ["-i", str(silent), "-i", str(music)], [], [], 2
    for i, s in enumerate(scenes):
        if not s["vo"]:
            continue
        ms = int((s["start"] + 0.12) * 1000)
        inputs += ["-i", str(s["vo"])]
        filt.append(f"[{k}:a]aresample={SR},adelay={ms}|{ms},volume=1.7[v{i}]")
        labels.append(f"[v{i}]"); k += 1
    if labels:
        filt.append("[1:a]volume=0.20[m]")
        filt.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0[vo]")
        filt.append("[m][vo]amix=inputs=2:normalize=0,alimiter=limit=0.9[a]")
    else:
        filt.append("[1:a]volume=0.5,alimiter=limit=0.9[a]")
    print(f"  story: {len(scenes)} scenes, {total:.1f}s, {len(labels)} voice lines")
    mp4 = OUT / f"{slug}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filt),
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", str(SR),
                    "-t", f"{total:.2f}", "-movflags", "+faststart", str(mp4)], check=True)
    cover_frame.save(OUT / f"{slug}.jpg", "JPEG", quality=88, optimize=True, progressive=True)
    print(f"videos/{slug}.mp4  ->  https://shamangaro.github.io/greatathome/videos/{slug}.mp4")
    return mp4
