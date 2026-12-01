"""Smart Exam Academy चैनल जैसी स्लाइडें (स्क्रीनशॉट से सीखी शैली)।
लाल ऊपरी पट्टी (सुनहरी किनारी) · पीला 'भाग' बटन · 'English = हिंदी' शीर्षक · MCQ के 4 डिब्बे (सही = हरा ✓)
· प्रश्न-बॉक्स · गोल घेरे में तैरती तस्वीर · तारे जैसे बिंदु · नीचे चलती लाल पट्टी + पीला 'ऐप डाउनलोड करें' ब्लॉक।"""
import math, os, random, re, subprocess
from PIL import Image, ImageDraw, ImageFilter
from thumb import font

W, H = 1280, 720
RING = (1010, 372, 215)            # centre x, y, radius
PIC = 390                          # picture size inside the ring
BAR_Y = 672
TICKER = ["स्मार्ट एग्ज़ाम अकैडमी", "वीडियो अच्छा लगे तो लाइक, शेयर और सब्सक्राइब करें", "ऑनलाइन टेस्ट",
          "पूरी तैयारी एक ही ऐप में", "ऐप डाउनलोड करने का लिंक चैनल के डिस्क्रिप्शन में"]
YEL, LBLUE, WHITE = "#ffd54f", "#6fd0ff", "#ffffff"


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode: raise RuntimeError(p.stderr[-1500:])


def wrap(d, text, f, width):
    out, line = [], ""
    for w in str(text).split():
        t = (line + " " + w).strip()
        if d.textlength(t, font=f) <= width or not line: line = t
        else: out.append(line); line = w
    if line: out.append(line)
    return out


def _bg():
    img = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(14 + 6 * t), int(32 + 14 * t), int(72 + 34 * t), 255))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cx, cy, r = RING
    ImageDraw.Draw(glow).ellipse((cx - r - 40, cy - r - 40, cx + r + 40, cy + r + 40), fill=(40, 90, 170, 90))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(70)))
    d = ImageDraw.Draw(img)
    rnd = random.Random(7)
    for _ in range(46):            # floating dots
        x, y = rnd.randint(760, 1260), rnd.randint(70, 660)
        s = rnd.choice([2, 3, 3, 4, 5])
        a = rnd.randint(90, 230)
        d.ellipse((x - s, y - s, x + s, y + s), fill=(190, 215, 255, a))
    # rings (broken arcs like the channel)
    d.arc((cx - r, cy - r, cx + r, cy + r), 200, 520, fill=(90, 160, 220, 255), width=3)
    d.arc((cx - r - 14, cy - r - 14, cx + r + 14, cy + r + 14), 250, 330, fill=(110, 180, 235, 230), width=3)
    d.arc((cx - r - 14, cy - r - 14, cx + r + 14, cy + r + 14), 80, 150, fill=(110, 180, 235, 230), width=3)
    return img


def _chrome(img, chapter, part):
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((20, 12, 1260, 62), 14, fill="#9b1b22", outline="#e8b923", width=2)
    d.text((40, 10), "स्मार्ट एग्ज़ाम अकैडमी", font=font(30, "hi", "Bold"), fill=YEL)
    f = font(25, "hi", "Bold")
    ch = chapter
    while d.textlength(ch, font=f) > 700: ch = ch[:-2]
    d.text((1240 - d.textlength(ch, font=f), 14), ch, font=f, fill=WHITE)
    if part:
        f = font(25, "hi", "Bold")
        w = d.textlength(part, font=f)
        d.rounded_rectangle((40, 78, 40 + w + 48, 118), 20, fill="#ffcf3f")
        d.text((64, 78), part, font=f, fill="#8b1a1a")
    d.rectangle((0, BAR_Y, W, H), fill="#d32030")


def _bullets(d, pts, y, width=690, size=30, gap=12, x=48):
    f = font(size, "hi", "SemiBold")
    lh = int(size * 1.32)
    for p in pts:
        p = re.sub(r"^\s*[•\-–]\s*", "", str(p))
        lines = wrap(d, p, f, width)
        if y + lh * len(lines) > BAR_Y - 12: break
        d.ellipse((x, y + lh // 2 - 2, x + 11, y + lh // 2 + 9), fill="#ffcf3f")
        for ln in lines:
            d.text((x + 22, y), ln, font=f, fill=WHITE)
            y += lh
        y += gap
    return y


def _letter(d, cx, cy, ch, fill, tc):
    d.ellipse((cx - 17, cy - 17, cx + 17, cy + 17), fill=fill)
    f = font(24, "en")
    d.text((cx - d.textlength(ch, font=f) / 2, cy - 17), ch, font=f, fill=tc)


def render(slide, chapter, out):
    img = _bg()
    k = slide.get("kind", "bullets")
    _chrome(img, chapter, slide.get("part", "") if k not in ("intro", "outro", "section") else "")
    d = ImageDraw.Draw(img)
    if k == "intro":
        d.text((48, 105), slide.get("series", "सामान्य अध्ययन सीरीज़"), font=font(36, "hi", "Bold"), fill=LBLUE)
        y = 170
        if slide.get("chapter_no"):
            d.text((48, y), f"अध्याय {slide['chapter_no']}", font=font(70, "hi"), fill=YEL); y += 92
        for ln in wrap(d, slide.get("title", slide.get("heading", "")), font(60, "hi"), 680)[:3]:
            d.text((48, y), ln, font=font(60, "hi"), fill=WHITE); y += 76
    elif k == "section":
        f = font(64, "hi")
        lines = wrap(d, slide.get("heading", ""), f, 660)
        y = 300 - len(lines) * 40
        for ln in lines:
            d.text((48, y), ln, font=f, fill=YEL); y += 84
        d.line((50, y + 10, 600, y + 10), fill="#ffcf3f", width=4)
    elif k == "term":
        x, y = 48, 128
        fe, fh, fq = font(50, "en"), font(58, "hi"), font(50, "en")
        en, hi = slide.get("en", ""), slide.get("hi", "")
        if en and d.textlength(en + " = " + hi, font=fe) > 700: fe, fh = font(40, "en"), font(48, "hi")
        if en:
            d.text((x, y + 4), en, font=fe, fill=LBLUE); x += d.textlength(en, font=fe) + 16
            d.text((x, y + 4), "=", font=fq, fill=YEL); x += d.textlength("=", font=fq) + 16
        d.text((x, y - 6), hi or slide.get("heading", ""), font=fh, fill=YEL)
        d.line((48, 212, 740, 212), fill="#ffcf3f", width=3)
        _bullets(d, slide.get("points", []), 226)
    elif k in ("mcq_q", "mcq_a"):
        f = font(25, "hi", "Bold")
        lab = f"प्रश्न {slide.get('qno', '')}".strip()
        w = d.textlength(lab, font=f)
        d.rounded_rectangle((40, 128, 40 + w + 70, 170), 10, fill="#2b8be0")
        d.text((75, 130), lab, font=f, fill=WHITE)
        y = 176
        fq = font(34, "hi", "Bold")
        for ln in wrap(d, slide.get("question", ""), fq, 700)[:3]:
            d.text((44, y), ln, font=fq, fill=WHITE); y += 46
        y += 12
        opts = (slide.get("options") or [])[:4]
        ans = slide.get("answer_letter", "") if k == "mcq_a" else ""
        fo = font(29, "hi", "SemiBold")
        for i, o in enumerate(opts):
            L = "ABCD"[i]
            bx, by = 40 + (i % 2) * 362, y + (i // 2) * 74
            ok = L == ans
            d.rounded_rectangle((bx, by, bx + 345, by + 60), 10, fill="#22a447" if ok else "#1d3466",
                                outline="#b8f5b0" if ok else "#3d5a99", width=3 if ok else 2)
            _letter(d, bx + 30, by + 30, L, YEL if ok else "#c9a227", "#5a2a00")
            t = re.sub(r"^\(?[A-Da-d]\)?[\.\):]?\s*", "", str(o))
            while d.textlength(t, font=fo) > 260: t = t[:-2]
            d.text((bx + 58, by + 8), t, font=fo, fill=WHITE)
            if ok:
                d.line([(bx + 300, by + 32), (bx + 312, by + 44), (bx + 332, by + 16)], fill=WHITE, width=5)
        y += 74 * ((len(opts) + 1) // 2) + 16
        if k == "mcq_a": _bullets(d, slide.get("explain", []), y, size=28, gap=8)
    elif k == "qa":
        fq = font(32, "hi", "Bold")
        ql = wrap(d, slide.get("question", slide.get("heading", "")), fq, 660)[:3]
        bh = 46 + 44 * len(ql)
        d.rounded_rectangle((40, 128, 750, 128 + bh), 14, fill="#163068", outline="#ffcf3f", width=3)
        d.text((58, 128), "प्रश्न :", font=font(28, "hi", "Bold"), fill=YEL)
        y = 166
        for ln in ql:
            d.text((58, y), ln, font=fq, fill=WHITE); y += 44
        y = 128 + bh + 6
        d.text((44, y), "उत्तर :", font=font(30, "hi", "Bold"), fill=LBLUE)
        _bullets(d, slide.get("points", []), y + 46, size=29, gap=8)
    else:   # bullets / outro
        fh = font(48, "hi")
        y = 128
        for ln in wrap(d, slide.get("heading", ""), fh, 690)[:2]:
            d.text((48, y), ln, font=fh, fill=YEL); y += 60
        d.line((48, y + 8, 740, y + 8), fill="#ffcf3f", width=3)
        _bullets(d, slide.get("points", []), y + 24)
    img.convert("RGB").save(out)
    return out


def ring_pic(src, out):
    """तस्वीर को गोल, किनारे धुंधले — घेरे के अंदर तैरती हुई।"""
    p = Image.open(src).convert("RGBA")
    s = min(p.size)
    p = p.crop(((p.width - s) // 2, (p.height - s) // 2, (p.width + s) // 2, (p.height + s) // 2)).resize((PIC, PIC))
    m = Image.new("L", (PIC, PIC), 0)
    ImageDraw.Draw(m).ellipse((18, 18, PIC - 18, PIC - 18), fill=255)
    p.putalpha(m.filter(ImageFilter.GaussianBlur(14)))
    p.save(out)
    return out


_strip = {}


def ticker_assets(wd):
    if wd in _strip: return _strip[wd]
    f = font(28, "hi", "Bold")
    txt = "   •   ".join(TICKER) + "   •   "
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    L = int(tmp.textlength(txt, font=f))
    s = Image.new("RGBA", (L * 2 + 10, H - BAR_Y), (0, 0, 0, 0))
    d = ImageDraw.Draw(s)
    d.text((0, 2), txt, font=f, fill=WHITE); d.text((L, 2), txt, font=f, fill=WHITE)
    sp = f"{wd}/ticker.png"; s.save(sp)
    b = Image.new("RGBA", (262, H - BAR_Y), (0, 0, 0, 0))
    d = ImageDraw.Draw(b)
    d.polygon([(0, 0), (238, 0), (262, H - BAR_Y), (0, H - BAR_Y)], fill="#ffcf3f")
    lp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "logo.png")
    if os.path.exists(lp):        # चैनल का असली लोगो, गोल
        lg = Image.open(lp).convert("RGBA").resize((42, 42), Image.LANCZOS)
        m = Image.new("L", (42, 42), 0); ImageDraw.Draw(m).ellipse((0, 0, 41, 41), fill=255)
        d.ellipse((5, 2, 49, 46), fill="#1e5bb8")
        b.paste(lg, (6, 3), m)
    else:
        d.ellipse((6, 3, 48, 45), fill=WHITE, outline="#1e5bb8", width=3)
        d.text((18, 2), "S", font=font(30, "en"), fill="#1e5bb8")
    d.text((58, -4), "ऐप डाउनलोड करें", font=font(25, "hi", "Bold"), fill="#8b1a1a")
    d.text((58, 22), "लिंक डिस्क्रिप्शन में", font=font(17, "hi", "SemiBold"), fill="#8b1a1a")
    bp = f"{wd}/tblock.png"; b.save(bp)
    _strip[wd] = (sp, bp, L)
    return _strip[wd]


def clip(bg, pic_png, audio, out, t0, wd, dur):
    """bg + तैरती गोल तस्वीर + चलती पट्टी (पिछली स्लाइड से लगातार) + आवाज़।"""
    sp, bp, L = ticker_assets(wd)
    cx, cy, _ = RING
    px, py = cx - PIC // 2, cy - PIC // 2
    fc = (f"[1:v]format=rgba,fade=t=in:st=0:d=0.5:alpha=1[p];"
          f"[0:v][p]overlay=x={px}:y='{py}+7*sin(2*PI*t/4)':shortest=1[a];"
          f"[a][2:v]overlay=x='262-mod(({t0:.2f}+t)*110,{L})':y={BAR_Y}[b];"
          f"[b][3:v]overlay=0:{BAR_Y},format=yuv420p,fade=t=in:st=0:d=0.25[v]")
    run(["ffmpeg", "-y", "-loop", "1", "-t", f"{dur:.2f}", "-i", bg, "-loop", "1", "-t", f"{dur:.2f}", "-i", pic_png,
         "-loop", "1", "-t", f"{dur:.2f}", "-i", sp, "-loop", "1", "-t", f"{dur:.2f}", "-i", bp, "-i", audio,
         "-filter_complex", fc, "-map", "[v]", "-map", "4:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
         "-r", "25", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-af", "apad", "-t", f"{dur:.2f}", out])
    return out
