#!/usr/bin/env python3
"""Render a short vertical (1080x1920, 9:16) product video for Pinterest video pins.

Free and offline: one Unsplash photo of the product type (the product's site photo),
smooth Ken Burns motion, three text scenes (hook -> 3 points -> score + CTA),
own synthesized background music + free neural voiceover (edge-tts). Frames are drawn with Pillow, encoded with ffmpeg.

Queue (used by the GitHub Action, renders entries whose MP4 is missing):
  python3 _src/make_video.py --queue _src/videos.json
Single:
  python3 _src/make_video.py --asin B0CBPPDKVD --hook "Renter Friendly Backsplash" [--subtitle "No grout"]

Output: videos/<slug>.mp4 and videos/<slug>.jpg (cover)
  -> https://shamangaro.github.io/greatathome/videos/<slug>.mp4
Rules: Unsplash photos only. No Amazon images, logos, prices or stars.
"""
import argparse, json, math, re, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_pin import load_photo, font, wrap, slugify, FOREST, PAPER, BRASS, INK, SERIF, SANS

SRC = Path(__file__).resolve().parent
OUT = SRC.parent / "videos"
W, H, FPS = 1080, 1920, 30
S1, S2, S3 = 3.2, 5.0, 3.3          # scene lengths (s)
XF = 0.45                            # crossfade between scenes
DUR = S1 + S2 + S3
WHITE = (255, 255, 255)


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def cover(img, scale):
    """Resize so the photo covers W*scale x H*scale."""
    r = max(W * scale / img.width, H * scale / img.height)
    return img.resize((math.ceil(img.width * r), math.ceil(img.height * r)), Image.LANCZOS)


def kb_frame(big, z0, z1, c0, c1, p):
    """Ken Burns crop: zoom z (1 = full frame of 'big' base), centre c (0..1) at progress p."""
    p = ease(p)
    z = z0 + (z1 - z0) * p
    cx = c0[0] + (c1[0] - c0[0]) * p
    cy = c0[1] + (c1[1] - c0[1]) * p
    cw, ch = big.width / z, big.width / z * H / W
    if ch > big.height:
        ch, cw = big.height / z, big.height / z * W / H
    x = min(max(cx * big.width - cw / 2, 0), big.width - cw)
    y = min(max(cy * big.height - ch / 2, 0), big.height - ch)
    return big.transform((W, H), Image.EXTENT, (x, y, x + cw, y + ch), Image.BICUBIC)


def shade(img, top=True, bottom=True):
    g = Image.new("L", (1, H))
    for yy in range(H):
        a = 0
        if top and yy < 760:
            a = max(a, int(170 * (1 - yy / 760) ** 1.6))
        if bottom and yy > H - 900:
            a = max(a, int(190 * ((yy - (H - 900)) / 900) ** 1.4))
        g.putpixel((0, yy), a)
    black = Image.new("RGB", (W, H), (12, 18, 15))
    return Image.composite(black, img, g.resize((W, H)))


def layer():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def paste_fade(base, ov, a, dy=0):
    """Alpha-blend overlay layer ov onto base with opacity a and vertical offset dy."""
    if a <= 0:
        return base
    if dy:
        o2 = layer(); o2.paste(ov, (0, int(dy)), ov); ov = o2
    if a < 1:
        al = ov.getchannel("A").point(lambda v: int(v * a))
        ov = ov.copy(); ov.putalpha(al)
    b = base.convert("RGBA"); b.alpha_composite(ov)
    return b.convert("RGB")


# ---------------------------------------------------------------- "scan to shop" QR card
SITE = "https://shamangaro.github.io/greatathome/"


def qr_url(prod, e=None):
    """QR target: always our own site (owner rule 12/12), never Amazon directly.
    Entry field "qr_url" overrides (e.g. a gift guide page for long videos)."""
    if e and e.get("qr_url"):
        return e["qr_url"]
    return f"{SITE}{prod['cat']}/#p-{prod['asin']}"


def qr_layer(url, cw, ch, x, y, size, label="Scan to shop"):
    """RGBA layer (cw x ch) with a white rounded card at (x, y): QR code (size px) + label.
    Returns None if the qrcode package is missing (video still renders)."""
    try:
        import qrcode
    except ImportError:
        print("  qr: qrcode package missing, skipping card")
        return None
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=0, box_size=10)
    q.add_data(url); q.make(fit=True)
    img = q.make_image(fill_color=(16, 24, 20), back_color="white").convert("RGB")
    img = img.resize((size, size), Image.NEAREST)
    pad = max(14, size // 14)
    lf = font(SANS, max(26, size // 7), 800)
    ov = Image.new("RGBA", (cw, ch), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    w, h = size + 2 * pad, size + 2 * pad + lf.size + pad
    d.rounded_rectangle([x + 4, y + 6, x + w + 4, y + h + 6], radius=pad + 6, fill=(0, 0, 0, 70))
    d.rounded_rectangle([x, y, x + w, y + h], radius=pad + 6, fill=(255, 255, 255, 250))
    ov.paste(img, (x + pad, y + pad))
    tw = d.textlength(label, font=lf)
    d.text((x + (w - tw) / 2, y + size + pad + pad * 0.6), label, font=lf, fill=FOREST)
    return ov


def text_shadow(d, xy, txt, f, fill=WHITE):
    x, y = xy
    d.text((x + 3, y + 4), txt, font=f, fill=(0, 0, 0, 140))
    d.text((x, y), txt, font=f, fill=fill)


def hook_layer(hook, subtitle):
    ov = layer(); d = ImageDraw.Draw(ov)
    pad, maxw, y = 80, W - 160, 190
    if subtitle:
        sf = font(SANS, 40, 800); st = subtitle.upper()
        tw = d.textlength(st, font=sf)
        d.rounded_rectangle([pad, y, pad + tw + 48, y + 70], radius=35, fill=BRASS)
        d.text((pad + 24, y + 12), st, font=sf, fill=INK)
        y += 110
    for size in range(112, 59, -4):
        tf = font(SERIF, size); lines = wrap(d, hook, tf, maxw)
        if len(lines) <= 4:
            break
    for ln in lines:
        text_shadow(d, (pad, y), ln, tf); y += int(size * 1.14)
    return ov


def point_layers(points):
    out, pad = [], 70
    f = font(SANS, 50, 700)
    y = H - 260 - 3 * 150
    for i, pt in enumerate(points[:3]):
        ov = layer(); d = ImageDraw.Draw(ov)
        lines = wrap(d, pt, f, W - 2 * pad - 150)[:2]
        h = 56 * len(lines) + 56
        d.rounded_rectangle([pad, y, W - pad, y + h], radius=30, fill=PAPER + (242,))
        d.ellipse([pad + 28, y + h / 2 - 32, pad + 92, y + h / 2 + 32], fill=FOREST)
        d.line([(pad + 44, y + h / 2), (pad + 57, y + h / 2 + 13), (pad + 78, y + h / 2 - 12)], fill=WHITE, width=8)
        ty = y + 28
        for ln in lines:
            d.text((pad + 120, ty), ln, font=f, fill=INK); ty += 56
        out.append(ov); y += h + 26
    return out


def cta_layer(name, score, best, cta):
    ov = layer(); d = ImageDraw.Draw(ov)
    pad = 70
    nf, bf, cf, af = font(SERIF, 64), font(SANS, 42, 600), font(SANS, 46, 800), font(SANS, 30, 600)
    lines = wrap(d, name, nf, W - 2 * pad - 80)[:3]
    blines = wrap(d, "Best for: " + best, bf, W - 2 * pad - 80)[:2]
    h = 60 + 90 + 74 * len(lines) + 54 * len(blines) + 40 + 110 + 50
    y0 = H - 200 - h
    d.rounded_rectangle([pad, y0, W - pad, y0 + h], radius=40, fill=PAPER + (248,))
    d.rectangle([pad + 40, y0, W - pad - 40, y0 + 12], fill=FOREST)
    y = y0 + 60
    sc = f"GreatAtHome score {score:.1f}/10"
    sw = d.textlength(sc, font=af)
    d.rounded_rectangle([pad + 40, y, pad + 40 + sw + 40, y + 58], radius=29, fill=BRASS)
    d.text((pad + 60, y + 11), sc, font=af, fill=INK); y += 90
    for ln in lines:
        d.text((pad + 40, y), ln, font=nf, fill=INK); y += 74
    for ln in blines:
        d.text((pad + 40, y), ln, font=bf, fill=FOREST); y += 54
    y += 40
    cw = d.textlength(cta, font=cf)
    d.rounded_rectangle([pad + 40, y, pad + 40 + cw + 80, y + 92], radius=46, fill=FOREST)
    d.text((pad + 80, y + 20), cta, font=cf, fill=WHITE)
    d.text((W - pad - 40 - d.textlength("#ad", font=af), y + 30), "#ad", font=af, fill=FOREST)
    # brand footer
    ff = font(SANS, 34, 700)
    t = "GreatAtHome"
    text_shadow(d, ((W - d.textlength(t, font=ff)) / 2, H - 140), t, ff)
    return ov


# ---------------------------------------------------------------- audio
# Music: our own synthesized soft pad + pluck (no third-party track, no copyright claims).
# Voice: free neural TTS via edge-tts when the network allows it (GitHub Action); otherwise music only.
SR = 44100
VOICE = "en-US-AriaNeural"


def music_bed(path, dur=DUR + 0.5, bpm=96, seed=0):
    import numpy as np, wave
    t = np.arange(int(dur * SR)) / SR
    prog = [[261.63, 329.63, 392.00], [196.00, 246.94, 293.66], [220.00, 261.63, 329.63], [174.61, 220.00, 261.63]]
    bar = 4 * 60 / bpm
    out = np.zeros_like(t)
    for i in range(int(dur / bar) + 1):
        ch = prog[(i + seed) % 4]
        s, e = int(i * bar * SR), min(int((i + 1) * bar * SR) + SR // 4, len(t))
        if s >= len(t):
            break
        tt = t[s:e] - t[s]
        env = np.minimum(1, tt / 0.6) * np.exp(-tt * 0.35)
        pad = sum(np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt) for f in ch)
        out[s:e] += 0.12 * env * pad
        out[s:e] += 0.18 * np.exp(-tt * 3) * np.sin(2 * np.pi * ch[0] / 2 * tt)  # soft bass
        for k in range(8):  # pluck arpeggio, eighth notes
            ps = s + int(k * bar / 8 * SR)
            if ps >= len(t):
                break
            pe = min(ps + int(0.5 * SR), len(t)); pt = t[ps:pe] - t[ps]
            f = ch[k % 3] * 2
            out[ps:pe] += 0.10 * np.exp(-pt * 7) * np.sin(2 * np.pi * f * pt)
    fade = np.minimum(1, np.minimum(t / 0.8, (dur - t) / 1.2))
    out = out * fade
    out = out / (np.abs(out).max() + 1e-9) * 0.6
    st = np.stack([out, np.roll(out, 300)], 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype("<i2").tobytes())


def voice_lines(hook, prod, cta_voice):
    """(start_s, window_s, text) per scene."""
    pts = ". ".join(p.rstrip(".") for p in prod["points"][:3]) + "."
    return [(0.25, S1 - 0.35, hook.rstrip(".!") + "."),
            (S1 + 0.25, S2 - 0.4, pts),
            (S1 + S2 + 0.25, S3 - 0.5, cta_voice)]


def tts(text, path, voice=None, rate=None):
    try:
        r = subprocess.run(["edge-tts", "--voice", voice or VOICE, "--rate", rate or "+8%", "--text", text, "--write-media", str(path)],
                           capture_output=True, timeout=60)
        return r.returncode == 0 and path.exists() and path.stat().st_size > 1000
    except Exception:
        return False


def dur_of(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                                capture_output=True, text=True).stdout.strip() or 0)


def mux_audio(silent, mp4, tmp, lines):
    music = tmp / "m.wav"; music_bed(music)
    inputs, filt, labels = ["-i", str(silent), "-i", str(music)], [], []
    n = 2
    for i, (st, win, text) in enumerate(lines):
        vp = tmp / f"vo{i}.mp3"
        if not tts(text, vp):
            continue
        d = dur_of(vp)
        tempo = min(max(d / win, 1.0), 1.6) if d > win else 1.0
        inputs += ["-i", str(vp)]
        filt.append(f"[{n}:a]atempo={tempo:.3f},aresample={SR},adelay={int(st*1000)}|{int(st*1000)},volume=1.6[v{i}]")
        labels.append(f"[v{i}]"); n += 1
    if labels:  # duck music under the voice
        filt.append(f"[1:a]volume=0.22[m]")
        filt.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0[vo]")
        filt.append("[m][vo]amix=inputs=2:normalize=0,alimiter=limit=0.9[a]")
    else:
        filt.append("[1:a]volume=0.5,alimiter=limit=0.9[a]")
    print(f"  audio: music + {len(labels)} voice line(s)")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filt),
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", str(SR),
                    "-t", f"{DUR:.2f}", "-movflags", "+faststart", str(mp4)], check=True)


def render(prod, hook, subtitle="", cta="Tap to see it", out_slug=None, cta_voice="Find it at the link in the description."):
    photo = load_photo(prod["photo"])
    big = cover(photo, 1.0)
    hk, pts = hook_layer(hook, subtitle), point_layers(prod["points"])
    ct = cta_layer(prod["name"], float(prod["score"]), prod["best"], cta)
    qr = qr_layer(qr_url(prod), W, H, 40, 150, 250)
    # three camera moves over the same photo
    moves = [(1.00, 1.16, (0.5, 0.55), (0.5, 0.48)),
             (1.22, 1.30, (0.36, 0.5), (0.64, 0.5)),
             (1.18, 1.02, (0.5, 0.45), (0.5, 0.5))]
    starts = [0, S1, S1 + S2]
    lens = [S1, S2, S3]

    def scene(i, t):
        lt = t - starts[i]
        z0, z1, c0, c1 = moves[i]
        f = kb_frame(big, z0, z1, c0, c1, (lt + XF) / (lens[i] + 2 * XF))
        f = shade(f, top=(i == 0), bottom=(i > 0)) if i != 0 else shade(f, top=True, bottom=False)
        if i == 0:
            f = paste_fade(f, hk, ease(lt / 0.5), dy=40 * (1 - ease(lt / 0.5)))
        elif i == 1:
            for k, ov in enumerate(pts):
                st = 0.35 + k * 1.15
                if lt > st:
                    a = ease((lt - st) / 0.4)
                    f = paste_fade(f, ov, a, dy=50 * (1 - a))
        else:
            a = ease(lt / 0.45)
            f = paste_fade(f, ct, a, dy=60 * (1 - a))
        if qr is not None and i > 0:
            f = paste_fade(f, qr, ease((t - S1) / 0.4) if i == 1 else 1.0)
        return f

    OUT.mkdir(exist_ok=True)
    slug = out_slug or slugify(hook)
    mp4 = OUT / f"{slug}.mp4"
    tmp = Path(tempfile.mkdtemp())
    silent = tmp / "v.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
           "-profile:v", "high", str(silent)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(DUR * FPS)
    cover_frame = None
    for fi in range(n):
        t = fi / FPS
        i = 0 if t < S1 else (1 if t < S1 + S2 else 2)
        fr = scene(i, t)
        # crossfade into the next scene
        if i < 2 and t > starts[i + 1] - XF:
            fr = Image.blend(fr, scene(i + 1, t), ease((t - (starts[i + 1] - XF)) / XF))
        if fi == int(1.2 * FPS):
            cover_frame = fr
        ff.stdin.write(fr.tobytes())
    ff.stdin.close()
    if ff.wait():
        sys.exit("ffmpeg failed")
    lines = voice_lines(hook, prod, cta_voice)
    mux_audio(silent, mp4, tmp, lines)
    cover_frame.save(OUT / f"{slug}.jpg", "JPEG", quality=88, optimize=True, progressive=True)
    print(f"videos/{slug}.mp4  ->  https://shamangaro.github.io/greatathome/videos/{slug}.mp4")
    return mp4


def products():
    return {p["asin"]: p for p in json.loads((SRC / "products.json").read_text())["products"]}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--queue"); a.add_argument("--asin"); a.add_argument("--hook")
    a.add_argument("--subtitle", default=""); a.add_argument("--cta", default="Tap to see it")
    a.add_argument("--slug"); a.add_argument("--force", action="store_true")
    a.add_argument("--photo", help="local file override (testing only)")
    o = a.parse_args()
    P = products()
    jobs = json.loads(Path(o.queue).read_text()) if o.queue else [
        {"asin": o.asin, "hook": o.hook, "subtitle": o.subtitle, "cta": o.cta, "slug": o.slug}]
    made = 0
    for e in jobs:
        slug = e.get("slug") or slugify(e["hook"])
        if (OUT / f"{slug}.mp4").exists() and not o.force:
            continue
        if e["asin"] not in P:  # product removed from the site: never render it
            print(f"skip {slug}: {e['asin']} is no longer on the site")
            continue
        prod = dict(P[e["asin"]])  # only products that are on the site
        if o.photo:
            prod["photo"] = o.photo
        if e.get("style") == "list":
            from make_list import render_list
            if o.photo:
                e = dict(e, scenes=[dict(s, photo=o.photo) for s in e["scenes"]])
            render_list(prod, e, slug)
            made += 1
            continue
        if e.get("style") == "story":
            from make_story import render_story
            if o.photo:
                e = dict(e, scenes=[dict(s, photo=o.photo) for s in e["scenes"]], cta_photo=o.photo)
            render_story(prod, e, slug)
            made += 1
            continue
        render(prod, e["hook"], e.get("subtitle", ""), e.get("cta") or "Tap to see it", slug,
               e.get("voice_cta") or "Find it at the link in the description.")
        made += 1
    print(f"rendered {made} new video(s)")


if __name__ == "__main__":
    main()
