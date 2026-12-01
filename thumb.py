"""YouTube थंबनेल — Smart Exam Academy चैनल जैसी शैली (PIL + raqm से हिंदी)।"""
import os, re
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps, features

W, H = 1280, 720
FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")


def font(size, kind="hi", weight="ExtraBold"):
    path = {"hi": "Baloo2.ttf", "en": "Poppins-ExtraBold.ttf", "noto": "NotoSansDevanagari.ttf"}[kind]
    eng = ImageFont.Layout.RAQM if features.check("raqm") else ImageFont.Layout.BASIC
    f = ImageFont.truetype(os.path.join(FD, path), size, layout_engine=eng)
    if kind != "en":
        try: f.set_variation_by_name(weight)
        except Exception:
            try: f.set_variation_by_axes([800] if kind == "hi" else [100, 900])
            except Exception: pass
    return f


def fit(draw, text, kind, maxw, start, minsize=28, weight="ExtraBold"):
    s = start
    while s > minsize:
        f = font(s, kind, weight)
        if draw.textlength(text, font=f) <= maxw: return f
        s -= 3
    return font(minsize, kind, weight)


def ctext(img, cx, y, text, f, fill, stroke=0, stroke_fill="#000", shadow=None):
    d = ImageDraw.Draw(img)
    w = d.textlength(text, font=f)
    x = cx - w / 2
    if shadow:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((x + shadow, y + shadow), text, font=f, fill=(0, 0, 0, 200),
                                stroke_width=stroke, stroke_fill=(0, 0, 0, 200))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3)))
        d = ImageDraw.Draw(img)
    if isinstance(fill, tuple) and len(fill) == 2:   # gradient fill (top, bottom)
        mask = Image.new("L", img.size, 0)
        ImageDraw.Draw(mask).text((x, y), text, font=f, fill=255)
        if stroke: d.text((x, y), text, font=f, fill=stroke_fill, stroke_width=stroke, stroke_fill=stroke_fill)
        bb = mask.getbbox() or (0, 0, W, H)
        grad = Image.new("RGBA", img.size)
        gd = ImageDraw.Draw(grad)
        top, bot = [tuple(int(c[i:i+2], 16) for i in (1, 3, 5)) for c in fill]
        for yy in range(bb[1], bb[3] + 1):
            t = (yy - bb[1]) / max(1, bb[3] - bb[1])
            gd.line([(0, yy), (W, yy)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)) + (255,))
        img.paste(grad, (0, 0), mask)
    else:
        d.text((x, y), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    return w


def pill(img, box, fill, outline=None, r=18, width=4):
    ImageDraw.Draw(img).rounded_rectangle(box, r, fill=fill, outline=outline, width=width)


def side_pic(img, path, left):
    try: p = Image.open(path).convert("RGBA")
    except Exception: return
    p = ImageOps.fit(p, (430, H))
    m = Image.new("L", (430, H), 255)
    md = ImageDraw.Draw(m)
    for i in range(160):     # fade toward the centre
        a = int(255 * i / 160)
        x = 430 - 160 + i if left else 159 - i
        md.line([(x, 0), (x, H)], fill=255 - a)
    p.putalpha(m)
    img.alpha_composite(p, (0 if left else W - 430, 0))


def split_title(title):
    t = re.sub(r"\s*\|.*$", "", title).strip()
    words = t.split()
    if len(t) <= 14 or len(words) == 1: return [t]
    best, bd = 1, 1e9
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        if abs(len(a) - len(b)) < bd: best, bd = i, abs(len(a) - len(b))
    return [" ".join(words[:best]), " ".join(words[best:])]


def make(title, out, en="", chapter="", pics=(), band="संपूर्ण हिंदी व्याख्या",
         boxes=("MCQ", "Short & Long|Question Answer"),
         exams="SSC • Railway • Police • UPSC • BPSC", bottom="सभी प्रतियोगी परीक्षाओं के लिए महत्वपूर्ण",
         seal=("100%", "Exam Oriented")):
    img = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):   # navy background
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(8 + 10 * t), int(22 + 25 * t), int(70 + 60 * t), 255))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((340, 40, 940, 560), fill=(40, 110, 255, 110))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(90)))
    pics = list(pics) + [None, None]
    if pics[0]: side_pic(img, pics[0], True)
    if pics[1]: side_pic(img, pics[1], False)
    d = ImageDraw.Draw(img)
    cx, y = W // 2, 18
    # 1) red ribbon: अध्याय N / ONE SHOT
    tag = chapter or "ONE SHOT"
    f = font(58, "hi")
    w = d.textlength(tag, font=f)
    pill(img, (cx - w / 2 - 40, y + 6, cx + w / 2 + 40, y + 92), "#c8102e", "#ffd54f", 14, 5)
    ctext(img, cx, y - 2, tag, f, "#ffffff", 2, "#7a0010")
    y += 100
    # 2) big yellow Hindi title (1–2 lines)
    lines = split_title(title)
    size = 150 if len(lines) == 2 else 140
    for ln in lines:
        f = fit(d, ln, "hi", 640, size, 60)
        ctext(img, cx, y - int(f.size * 0.28), ln, f, ("#fff59d", "#ffb300"), 7, "#4a1000", shadow=8)
        y += int(f.size * 0.92)
    # 3) English subtitle pill
    if en:
        f = fit(d, en, "en", 600, 40, 22)
        w = d.textlength(en, font=f)
        pill(img, (cx - w / 2 - 26, y, cx + w / 2 + 26, y + f.size + 22), "#061038", "#ffd54f", 16, 4)
        ctext(img, cx, y + 6, en, f, "#ffd54f")
        y += f.size + 34
    # 4) red band
    if band:
        f = fit(d, band, "hi", 560, 52, 28)
        w = d.textlength(band, font=f)
        pill(img, (cx - w / 2 - 34, y, cx + w / 2 + 34, y + 70), "#d50000", "#ffcc80", 12, 3)
        ctext(img, cx, y - 4, band, f, "#ffffff", 2, "#5a0000")
        y += 82
    # 5) MCQ + Short & Long boxes
    if boxes:
        y = max(y, 520)
        bx = 290
        pill(img, (bx, y, bx + 270, y + 104), "#b71c1c", "#ffd54f", 12, 4)
        ctext(img, bx + 135, y + 8, boxes[0], font(68, "en"), "#ffeb3b", 3, "#4a0000")
        l1, l2 = (boxes[1].split("|") + [""])[:2]
        pill(img, (bx + 285, y, 990, y + 104), "#0d47a1", "#ffd54f", 12, 4)
        ctext(img, (bx + 285 + 990) / 2, y + 6, l1, font(40, "en"), "#ffffff")
        ctext(img, (bx + 285 + 990) / 2, y + 52, l2, font(40, "en"), "#ffeb3b")
    # 6) exam strip + bottom line
    pill(img, (150, 636, 1130, 690), "#ffd600", "#ff6f00", 14, 3)
    ctext(img, W / 2, 637, exams, fit(d, exams, "en", 940, 40, 22), "#0b1d51")
    d.rectangle((0, 690, W, H), fill="#5d0a0a")
    ctext(img, W / 2, 684, bottom, font(26, "hi"), "#ffffff")
    # 7) seal
    if seal:
        sx, sy, r = 1170, 545, 92
        sl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sl).ellipse((sx - r, sy - r, sx + r, sy + r), fill="#e65100", outline="#ffd54f", width=6)
        ImageDraw.Draw(sl).ellipse((sx - r + 12, sy - r + 12, sx + r - 12, sy + r - 12), outline="#ffd54f", width=2)
        img.alpha_composite(sl)
        ctext(img, sx, sy - 66, seal[0], font(52, "en"), "#ffffff", 2, "#6d1b00")
        ctext(img, sx, sy + 2, seal[1].split()[0], font(26, "en"), "#ffeb3b")
        ctext(img, sx, sy + 30, " ".join(seal[1].split()[1:]), font(26, "en"), "#ffeb3b")
    img.convert("RGB").save(out, quality=92)
    return out
