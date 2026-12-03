"""प्रीमियम YouTube थंबनेल (चैनल के नमूनों जैसी शैली): पूरी चौड़ाई की AI पृष्ठभूमि,
सुनहरे रिबन, 3D सुनहरा हिंदी शीर्षक, सफ़ेद English पट्टी, ▶ ONE SHOT बटन, किताबों का ढेर,
चेकलिस्ट, पीली परीक्षा-पट्टी, चमक। हिंदी अक्षर PIL + raqm से (AI तस्वीर में अक्षर नहीं — बिगड़ते हैं)।"""
import os, random, re
from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageEnhance, ImageChops
from thumb import font, fit, split_title, save_jpg

W, H = 1280, 720


def _hex(c, a=255):
    c = c.lstrip("#"); return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def _grad(size, stops, vertical=True):
    """कई रंगों वाली ढलान (stops = [(0,'#fff'),(0.5,'#fc0'),(1,'#e60')])।"""
    w, h = size
    g = Image.new("RGBA", size)
    d = ImageDraw.Draw(g)
    n = h if vertical else w
    for i in range(n):
        t = i / max(1, n - 1)
        for k in range(len(stops) - 1):
            if stops[k][0] <= t <= stops[k + 1][0]:
                a, b = _hex(stops[k][1]), _hex(stops[k + 1][1])
                u = (t - stops[k][0]) / max(1e-6, stops[k + 1][0] - stops[k][0])
                col = tuple(int(a[j] + (b[j] - a[j]) * u) for j in range(4)); break
        d.line([(0, i), (w, i)] if vertical else [(i, 0), (i, h)], fill=col)
    return g


def _mask_text(text, f, xy, stroke=0, size=(W, H)):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).text(xy, text, font=f, fill=255, stroke_width=stroke, stroke_fill=255)
    return m


def _fill_mask(img, mask, fill):
    """mask वाली जगह पर रंग/ढलान भरो।"""
    bb = mask.getbbox()
    if not bb: return
    if isinstance(fill, list):
        g = _grad((bb[2] - bb[0], bb[3] - bb[1]), fill)
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0)); layer.paste(g, bb[:2])
    else:
        layer = Image.new("RGBA", img.size, _hex(fill) if isinstance(fill, str) else fill)
    img.paste(layer, (0, 0), mask)


GOLD = [(0, "#fffde7"), (0.3, "#fff176"), (0.65, "#ffd200"), (1, "#ff9800")]


def title3d(img, cx, y, text, f, fill=GOLD, edge="#8a0000", out="#1a0000", depth=9, glow=(255, 140, 0, 150)):
    """बड़ा 3D शीर्षक: चमक → गहराई (extrude) → काली+लाल रूपरेखा → सुनहरी ढलान → ऊपर चमकीली परत।"""
    d = ImageDraw.Draw(img)
    w = d.textlength(text, font=f)
    x = cx - w / 2
    s_out, s_edge = max(6, f.size // 11), max(3, f.size // 22)
    if glow:
        gm = _mask_text(text, f, (x, y), s_out + 6).filter(ImageFilter.GaussianBlur(18))
        _fill_mask(img, gm, glow)
    for i in range(depth, 0, -1):                       # extrude नीचे-दाएँ
        _fill_mask(img, _mask_text(text, f, (x + i * 0.6, y + i), s_out), "#2b0500" if i > 2 else out)
    _fill_mask(img, _mask_text(text, f, (x, y), s_out), out)
    _fill_mask(img, _mask_text(text, f, (x, y), s_edge), edge)
    core = _mask_text(text, f, (x, y))
    _fill_mask(img, core, fill)
    bb = core.getbbox()
    if bb:                                             # ऊपरी आधे में सफ़ेद चमक
        hl = Image.new("L", img.size, 0)
        hd = ImageDraw.Draw(hl)
        top, mid = bb[1], bb[1] + (bb[3] - bb[1]) * 0.42
        for yy in range(int(top), int(mid)):
            hd.line([(0, yy), (W, yy)], fill=int(120 * (1 - (yy - top) / max(1, mid - top))))
        _fill_mask(img, ImageChops.multiply(hl, core), (255, 255, 255, 255))
    return w


def ribbon(img, cx, y, text, f, fill=("#7a0a0a", "#3d0000"), color=None, border="#ffcf40", pad=46, h=None, tails=True):
    """सुनहरी किनारी वाला रिबन (दोनों ओर पूँछ)।"""
    d = ImageDraw.Draw(img)
    w = d.textlength(text, font=f)
    h = h or int(f.size * 1.35)
    x0, x1 = cx - w / 2 - pad, cx + w / 2 + pad
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x0 + 4, y + 8, x1 + 4, y + h + 8), 14, fill=(0, 0, 0, 150))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
    d = ImageDraw.Draw(img)
    if tails:
        for sx, dirn in ((x0, -1), (x1, 1)):
            pts = [(sx, y + 10), (sx + dirn * 34, y + 10), (sx + dirn * 20, y + h / 2 + 5), (sx + dirn * 34, y + h), (sx, y + h)]
            d.polygon(pts, fill=fill[1], outline=border)
    g = _grad((int(x1 - x0), h), [(0, fill[0]), (1, fill[1])])
    m = Image.new("L", g.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, g.size[0] - 1, h - 1), 14, fill=255)
    img.paste(g, (int(x0), int(y)), m)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x0, y, x1, y + h), 14, outline=border, width=5)
    d.rounded_rectangle((x0 + 8, y + 8, x1 - 8, y + h - 8), 10, outline=_hex(border, 140), width=2)
    ty = y + (h - f.size) / 2 - f.size * 0.22
    col = color or [(0, "#ffffff"), (1, "#ffe9a8")]
    if not isinstance(col, str):                  # हल्की पट्टी पर गहरे अक्षर: रूपरेखा नहीं
        _fill_mask(img, _mask_text(text, f, (cx - w / 2, ty), 3), "#1a0000")
    _fill_mask(img, _mask_text(text, f, (cx - w / 2, ty)), col)
    return x0, x1, y + h


def play_button(img, cx, y, text, f):
    d = ImageDraw.Draw(img)
    w = d.textlength(text, font=f)
    r = int(f.size * 0.82)
    tot = 2 * r + 24 + w + 50
    x0 = cx - tot / 2
    h = int(f.size * 1.45)
    bx0 = x0 + r
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((bx0, y + 8, x0 + tot + 6, y + h + 10), h // 2, fill=(0, 0, 0, 160))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)))
    g = _grad((int(tot - r), h), [(0, "#e02020"), (0.5, "#b00000"), (1, "#6e0000")])
    m = Image.new("L", g.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, g.size[0] - 1, h - 1), h // 2, fill=255)
    img.paste(g, (int(bx0), int(y)), m)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((bx0, y, x0 + tot, y + h), h // 2, outline="#ffd54f", width=4)
    ccx, ccy = x0 + r, y + h / 2                     # सफ़ेद गोला + लाल ▶
    d.ellipse((ccx - r, ccy - r, ccx + r, ccy + r), fill="#ffffff", outline="#ffd54f", width=5)
    t = r * 0.5
    d.polygon([(ccx - t * 0.7, ccy - t), (ccx - t * 0.7, ccy + t), (ccx + t, ccy)], fill="#d00000")
    tx = x0 + 2 * r + 24
    ty = y + (h - f.size) / 2 - f.size * 0.2
    _fill_mask(img, _mask_text(text, f, (tx, ty), 3), "#3a0000")
    _fill_mask(img, _mask_text(text, f, (tx, ty)), [(0, "#ffffff"), (1, "#fff1b0")])
    return y + h


def strip(img, cx, y, text, f, w=None):
    """पीली ब्रश-पट्टी + लाल ✔।"""
    d = ImageDraw.Draw(img)
    tw = d.textlength(text, font=f)
    w = w or tw + 170
    h = int(f.size * 1.45)
    x0, x1 = cx - w / 2, cx + w / 2
    rnd = random.Random(len(text))
    pts = [(x0 + rnd.randint(0, 14), y + i * h / 6) for i in range(7)]
    pts += [(x1 - rnd.randint(0, 14), y + h - i * h / 6) for i in range(7)]
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).polygon([(a + 5, b + 8) for a, b in pts], fill=(0, 0, 0, 150))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
    m = Image.new("L", img.size, 0); ImageDraw.Draw(m).polygon(pts, fill=255)
    _fill_mask(img, m, [(0, "#fff176"), (0.5, "#ffd600"), (1, "#f9a825")])
    d = ImageDraw.Draw(img)
    bx, by, s = cx - tw / 2 - 74, y + h / 2 - 26, 52                   # ✔ डिब्बा
    d.rounded_rectangle((bx, by, bx + s, by + s), 8, fill="#ffffff", outline="#b71c1c", width=4)
    d.line([(bx + 10, by + 27), (bx + 22, by + 40), (bx + 46, by + 6)], fill="#d50000", width=8, joint="curve")
    tx = cx - tw / 2 + 4
    d.text((tx, y + (h - f.size) / 2 - f.size * 0.2), text, font=f, fill="#0b1d51")
    return y + h


def books(img, x, ybot, labels, f):
    """बाएँ-नीचे किताबों का ढेर: हर किताब की रीढ़ पर लेबल।"""
    cols = [("#c62828", "#7f0000"), ("#1565c0", "#0a2f6b"), ("#2e7d32", "#0f4a14"), ("#6a1b9a", "#38006b"), ("#ef6c00", "#8a3a00")]
    h = int(f.size * 1.7)
    y = ybot - h
    for i, lab in enumerate(reversed(labels)):
        c = cols[(len(labels) - 1 - i) % len(cols)]
        d = ImageDraw.Draw(img)
        w = max(250, int(d.textlength(lab, font=f)) + 70)
        off = (i % 2) * 14
        x0 = x + off
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((x0 + 6, y + 8, x0 + w + 8, y + h + 8), 10, fill=(0, 0, 0, 170))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)))
        g = _grad((w, h), [(0, c[0]), (0.55, c[0]), (1, c[1])])
        m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), 10, fill=255)
        img.paste(g, (x0, y), m)
        d = ImageDraw.Draw(img)
        d.rectangle((x0 + w - 22, y + 6, x0 + w - 6, y + h - 6), fill="#f5ecd0")       # पन्ने
        for k in range(4): d.line([(x0 + w - 21, y + 10 + k * (h - 20) / 3), (x0 + w - 7, y + 10 + k * (h - 20) / 3)], fill="#c8b98a", width=1)
        d.line([(x0 + 14, y + 7), (x0 + w - 30, y + 7)], fill="#ffd54f", width=3)
        d.line([(x0 + 14, y + h - 8), (x0 + w - 30, y + h - 8)], fill="#ffd54f", width=3)
        lw = d.textlength(lab, font=f)
        tx, ty = x0 + (w - 22 - lw) / 2, y + (h - f.size) / 2 - f.size * 0.22
        d.text((tx, ty), lab, font=f, fill="#ffffff", stroke_width=2, stroke_fill="#000000")
        y -= h - 4
    return y


def checklist(img, x, y, items, f):
    """दाईं ओर क्रीम कार्ड पर ✔ सूची।"""
    if not items: return
    d = ImageDraw.Draw(img)
    lh = int(f.size * 1.5)
    w = max(int(d.textlength(t, font=f)) for t in items) + 84
    h = lh * len(items) + 22
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle((x + 6, y + 8, x + w + 6, y + h + 8), 14, fill=(0, 0, 0, 160))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
    g = _grad((w, h), [(0, "#fffdf3"), (1, "#f3e3b5")])
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), 14, fill=255)
    img.paste(g, (x, y), m)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x, y, x + w, y + h), 14, outline="#b8860b", width=4)
    for i, t in enumerate(items):
        yy = y + 12 + i * lh
        s = int(f.size * 0.9)
        bx, by = x + 16, yy + (lh - s) / 2
        d.rounded_rectangle((bx, by, bx + s, by + s), 6, fill="#ffffff", outline="#b71c1c", width=3)
        d.line([(bx + s * .18, by + s * .52), (bx + s * .42, by + s * .78), (bx + s * .9, by + s * .12)], fill="#d50000", width=6, joint="curve")
        d.text((x + 28 + s, yy + (lh - f.size) / 2 - f.size * 0.2), t, font=f, fill="#3b0a0a")
        if i < len(items) - 1: d.line([(x + 18, yy + lh), (x + w - 18, yy + lh)], fill="#e2cf9a", width=1)


def sparkles(img, n=14, seed=3, avoid=None):
    rnd = random.Random(seed)
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for _ in range(n):
        x = rnd.choice((rnd.randint(30, 230), rnd.randint(1050, W - 30)))
        y, r = rnd.randint(40, 430), rnd.randint(6, 15)
        if avoid and avoid[0] < x < avoid[2] and avoid[1] < y < avoid[3]: continue
        d.polygon([(x, y - r * 2), (x + r * .35, y - r * .35), (x + r * 2, y), (x + r * .35, y + r * .35),
                   (x, y + r * 2), (x - r * .35, y + r * .35), (x - r * 2, y), (x - r * .35, y - r * .35)], fill=(255, 245, 200, 235))
    glow = lay.filter(ImageFilter.GaussianBlur(5))
    img.alpha_composite(glow); img.alpha_composite(lay)


def background(bg=None, pics=(), theme_cols=("#0b1d51", "#12306e")):
    """पूरी चौड़ाई AI पृष्ठभूमि; न हो तो दोनों बगल की तस्वीरों + धुँधली परत से 16:9 बनाओ।"""
    if bg and os.path.exists(bg):
        img = ImageOps.fit(Image.open(bg).convert("RGBA"), (W, H), Image.LANCZOS)
    else:
        img = _grad((W, H), [(0, theme_cols[0]), (1, theme_cols[1])])
        pics = [p for p in pics if p and os.path.exists(p)]
        if pics:
            blur = ImageOps.fit(Image.open(pics[0]).convert("RGBA"), (W, H)).filter(ImageFilter.GaussianBlur(28))
            img = Image.blend(img, blur, 0.55)
            for k, p in enumerate(pics[:2]):
                pic = ImageOps.fit(Image.open(p).convert("RGBA"), (470, H), Image.LANCZOS)
                m = Image.new("L", (470, H), 255); md = ImageDraw.Draw(m)
                for i in range(180):
                    xx = 470 - 180 + i if k == 0 else 179 - i
                    md.line([(xx, 0), (xx, H)], fill=255 - int(255 * i / 180))
                pic.putalpha(m)
                img.alpha_composite(pic, (0 if k == 0 else W - 470, 0))
    img = ImageEnhance.Color(img.convert("RGB")).enhance(1.25)
    img = ImageEnhance.Contrast(img).enhance(1.08).convert("RGBA")
    v = Image.new("L", (W, H), 0); vd = ImageDraw.Draw(v)        # बीच में हल्की गहरी परत (अक्षर साफ़) + किनारों पर vignette
    vd.ellipse((260, 120, 1020, 640), fill=150)
    v = v.filter(ImageFilter.GaussianBlur(90))
    img.alpha_composite(Image.new("RGBA", (W, H), (20, 4, 0, 0)), (0, 0))
    dark = Image.new("RGBA", (W, H), (25, 6, 0, 255)); img.paste(dark, (0, 0), v.point(lambda p: int(p * 0.55)))
    edge = Image.new("L", (W, H), 255); ImageDraw.Draw(edge).ellipse((-200, -160, W + 200, H + 160), fill=0)
    img.paste(Image.new("RGBA", (W, H), (0, 0, 0, 255)), (0, 0), edge.filter(ImageFilter.GaussianBlur(80)).point(lambda p: int(p * 0.7)))
    return img


def make(title, out, bg=None, pics=(), series="", subject="", unit="", en="", tag="ONE SHOT क्लास",
         bottom="All Exams", book_labels=(), points=(), badge=""):
    img = background(bg, pics)
    d = ImageDraw.Draw(img)
    cx, y = W // 2, 14
    if series:
        f = fit(d, series, "en" if series.isascii() else "hi", 560, 56, 30)
        _, _, y = ribbon(img, cx, y, series, f, color=[(0, "#ffffff"), (0.5, "#ffe066"), (1, "#ffb300")])
        y += 6
    if subject:
        f = fit(d, subject, "en" if subject.isascii() else "hi", 400, 40, 24)
        _, _, y = ribbon(img, cx, y, subject, f, fill=("#fff6d8", "#f0d590"), color="#4a0d0d", border="#b8860b", pad=34, tails=False)
        y += 8
    if unit:
        f = fit(d, unit, "en" if unit.isascii() else "hi", 300, 42, 26)
        _, _, y = ribbon(img, cx, y, unit, f, fill=("#e53935", "#8e0000"), color="#ffffff", pad=30, tails=False)
        y += 4
    lines = split_title(title)
    room = (420 if en else 470) - y                   # शीर्षक के लिए जगह
    size = min(150, int(room / (1.02 * len(lines))) + 14)
    for ln in lines:
        f = fit(d, ln, "hi", 800, size, 70)
        title3d(img, cx, y - int(f.size * 0.18), ln, f)
        y += int(f.size * 1.0)
    y += 10
    if en:
        f = fit(d, en, "en", 640, 44, 24)
        _, _, y = ribbon(img, cx, y, en, f, fill=("#ffffff", "#e8eef9"), color="#0b1d51", border="#0b1d51", pad=30, tails=False)
        y += 12
    sy = H - 84                                       # नीचे की पीली पट्टी की जगह पक्की
    if tag:
        tf = fit(d, tag, "hi", 440, 54, 30)
        play_button(img, cx + (60 if book_labels else 0), min(max(y, 462), sy - int(tf.size * 1.45) - 12), tag, tf)
    if bottom:
        bf_ = fit(d, bottom, "en" if bottom.isascii() else "hi", 560 if book_labels else 760, 46, 24)
        strip(img, cx + (90 if book_labels else 0), sy, bottom, bf_)
    if book_labels:
        bf = font(32, "hi")
        books(img, 14, H - 18, list(book_labels)[:3], bf)
    if points:
        pf = font(30, "hi")
        checklist(img, W - 300, 150, list(points)[:5], pf)
    sparkles(img, 10, seed=len(title), avoid=(W - 320, 130, W, 420) if points else None)
    if badge:
        import thumb
        thumb.draw_badge(img, badge, 18, 18)
    return save_jpg(img, out)
