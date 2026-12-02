"""Smart Exam Academy चैनल जैसी स्लाइडें (स्क्रीनशॉट से सीखी शैली)।
लाल ऊपरी पट्टी (सुनहरी किनारी) · पीला 'भाग' बटन · 'English = हिंदी' शीर्षक · MCQ के 4 डिब्बे (सही = हरा ✓)
· प्रश्न-बॉक्स · गोल घेरे में तैरती तस्वीर · तारे जैसे बिंदु · नीचे चलती लाल पट्टी + पीला 'ऐप डाउनलोड करें' ब्लॉक।"""
import math, os, random, re, subprocess
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from thumb import font as _font

# ---- आउटपुट क्वालिटी: डिज़ाइन 1280x720 के हिसाब से है, पर हर चीज़ असली रिज़ॉल्यूशन पर बनती है (upscale नहीं) ----
RES = int(os.environ.get("VIDEO_RES", "1080"))        # 720 / 1080 / 1440 / 2160(4K)
S = RES / 720
OW, OH = int(round(1280 * S)) // 2 * 2, int(round(720 * S)) // 2 * 2
CRF = os.environ.get("VIDEO_CRF", "22")


def font(size, *a, **k):
    return _font(max(6, int(round(size * S))), *a, **k)


def P(v):
    """डिज़ाइन (720p) के माप को असली पिक्सेल में।"""
    return int(round(v * S))


class _SD:
    """ImageDraw जैसा, पर 720p वाले निर्देशांक लेकर असली रिज़ॉल्यूशन पर बनाता है।"""
    def __init__(self, img): self.d = ImageDraw.Draw(img)

    @staticmethod
    def _xy(xy):
        xy = list(xy)
        if xy and isinstance(xy[0], (tuple, list)): return [(x * S, y * S) for x, y in xy]
        return [v * S for v in xy]

    @staticmethod
    def _k(k):
        if "width" in k: k["width"] = max(1, P(k["width"]))
        return k

    def text(self, xy, t, **k): self.d.text((xy[0] * S, xy[1] * S), t, **k)
    def textlength(self, t, font=None): return self.d.textlength(t, font=font) / S
    def rounded_rectangle(self, xy, r, **k): self.d.rounded_rectangle(self._xy(xy), r * S, **self._k(k))
    def ellipse(self, xy, **k): self.d.ellipse(self._xy(xy), **self._k(k))
    def rectangle(self, xy, **k): self.d.rectangle(self._xy(xy), **self._k(k))
    def line(self, xy, **k): self.d.line(self._xy(xy), **self._k(k))
    def polygon(self, xy, **k): self.d.polygon(self._xy(xy), **self._k(k))
    def arc(self, xy, a, b, **k): self.d.arc(self._xy(xy), a, b, **self._k(k))

W, H = 1280, 720
RING = (1010, 372, 215)            # centre x, y, radius
PIC = 390                          # picture size inside the ring
BAR_Y = 672
TICKER = ["स्मार्ट एग्ज़ाम अकैडमी", "वीडियो अच्छा लगे तो लाइक, शेयर और सब्सक्राइब करें", "ऑनलाइन टेस्ट",
          "पूरी तैयारी एक ही ऐप में", "ऐप डाउनलोड करने का लिंक चैनल के डिस्क्रिप्शन में"]
YEL, LBLUE, WHITE = "#ffd54f", "#6fd0ff", "#ffffff"
FPS = 25
MCQ_THINK = float(os.environ.get("MCQ_THINK", "1"))   # "तीन… दो… एक…" के बाद अतिरिक्त ठहराव (सेकंड)
TTS_WPS = float(os.environ.get("TTS_WPS", "2.4"))     # Arjun आवाज़: लगभग इतने शब्द प्रति सेकंड (अनुमान के लिए)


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
    if "bg" in _strip: return _strip["bg"].copy()
    img = Image.new("RGBA", (OW, OH))
    rd = ImageDraw.Draw(img)
    for y in range(OH):
        t = y / OH
        rd.line([(0, y), (OW, y)], fill=(int(14 + 6 * t), int(32 + 14 * t), int(72 + 34 * t), 255))
    glow = Image.new("RGBA", (OW, OH), (0, 0, 0, 0))
    cx, cy, r = RING
    _SD(glow).ellipse((cx - r - 40, cy - r - 40, cx + r + 40, cy + r + 40), fill=(40, 90, 170, 90))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(P(70))))
    d = _SD(img)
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
    _strip["bg"] = img
    return img.copy()


def _chrome(img, chapter, part):
    d = _SD(img)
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


def item(x):
    """(स्क्रीन पर लिखा, बोला जाने वाला)"""
    if isinstance(x, dict): return str(x.get("text", "")), str(x.get("say") or x.get("text", ""))
    return str(x), str(x)


def clean_opt(o):
    return re.sub(r"^\(?[A-Da-d]\)?[\.\):]?\s*", "", item(o)[0])


def _rem_box(d, rem, show):
    """नारंगी 'याद रखें' डिब्बा (नीचे)। लौटाता है डिब्बे का ऊपरी y।"""
    if not rem: return BAR_Y - 12
    f = font(26, "hi", "Bold")
    lines = wrap(d, rem, f, 660)[:2]
    top = BAR_Y - 12 - (34 + 34 * len(lines))
    if show:
        d.rounded_rectangle((40, top, 740, BAR_Y - 12), 10, fill="#f7941d")
        d.text((56, top + 2), "याद रखें", font=font(21, "hi", "Bold"), fill="#5a1a00")
        y = top + 30
        for ln in lines:
            d.text((56, y), ln, font=f, fill=WHITE); y += 34
    return top


def _bullets_lim(d, pts, y, lim, size=30, gap=12):
    f = font(size, "hi", "SemiBold")
    lh = int(size * 1.32)
    for p in pts:
        lines = wrap(d, re.sub(r"^\s*[•\-–]\s*", "", p), f, 690)
        if y + lh * len(lines) > lim: break
        d.ellipse((48, y + lh // 2 - 2, 59, y + lh // 2 + 9), fill="#ffcf3f")
        for ln in lines:
            d.text((70, y), ln, font=f, fill=WHITE); y += lh
        y += gap
    return y


def steps(slide):
    """एक स्लाइड को छोटे कदमों में बाँटो: हर कदम पर एक चीज़ आती है और उसी समय बोली जाती है।
    लौटाता है [(reveal, बोलना, अतिरिक्त_ठहराव)]"""
    k = slide.get("kind", "bullets")
    pts = [item(p) for p in slide.get("points", [])]
    rem = item(slide["remember"]) if slide.get("remember") else None
    S = []
    if k == "intro":
        parts = slide.get("parts", [])
        S.append(({"n": 0}, slide.get("narration", ""), 0.2))
        for i, p in enumerate(parts, 1): S.append(({"n": i}, p.replace(":", " —"), 0.1))
        if parts: S.append(({"n": len(parts)}, "तो चलिए शुरू करते हैं।", 0.3))
    elif k == "term":
        S.append(({"n": 0}, slide.get("say_head") or f"{slide.get('en', '')} यानी {slide.get('hi', '')}।", 0.2))
        for i, (_, say) in enumerate(pts, 1): S.append(({"n": i}, say, 0.15))
        if rem: S.append(({"n": len(pts), "rem": 1}, "याद रखें — " + rem[1], 0.4))
    elif k in ("mcq", "mcq_q", "mcq_a"):
        opts = slide.get("options") or []
        S.append(({"o": 0}, f"प्रश्न {slide.get('qno', '')}। {slide.get('question', '')}", 0.2))
        for i, o in enumerate(opts[:4]): S.append(({"o": i + 1}, f"{'ABCD'[i]} — {clean_opt(o)}", 0.1))
        if not slide.get("no_countdown"):
            S.append(({"o": 4}, "सोचिए… आपका उत्तर क्या है? तीन… दो… एक…", MCQ_THINK))   # सोचने का समय (चैनल शैली)
        L = slide.get("answer_letter", "")
        ai = "ABCD".find(L) if L else -1
        if ai >= 0 and ai < len(opts):
            S.append(({"o": 4, "ans": 1}, f"सही उत्तर है विकल्प {L} — {clean_opt(opts[ai])}।", 0.3))
        ex = [item(e) for e in slide.get("explain", [])]
        for i, (_, say) in enumerate(ex, 1): S.append(({"o": 4, "ans": 1, "n": i}, say, 0.15))
        if rem: S.append(({"o": 4, "ans": 1, "n": len(ex), "rem": 1}, "याद रखें — " + rem[1], 0.4))
    elif k == "qa":
        S.append(({"n": -1}, "प्रश्न — " + slide.get("question", ""), 0.3))
        for i, (_, say) in enumerate(pts, 1): S.append(({"n": i}, ("उत्तर — " if i == 1 else "") + say, 0.15))
        if rem: S.append(({"n": len(pts), "rem": 1}, "याद रखें — " + rem[1], 0.4))
    else:
        if pts:
            S.append(({"n": 0}, slide.get("narration") or slide.get("heading", ""), 0.2))
            for i, (_, say) in enumerate(pts, 1): S.append(({"n": i}, say, 0.15))
            if rem: S.append(({"n": len(pts), "rem": 1}, "याद रखें — " + rem[1], 0.4))
        else:
            S.append(({"n": 0}, slide.get("narration", ""), 0.3))
    return [x for x in S if x[1].strip()]


def est_seconds(slide, wps=None):
    """बिना आवाज़ बनाए स्लाइड की लगभग लंबाई (सेकंड) — 1.5 घंटे का लक्ष्य पूरा करने के लिए।"""
    wps = wps or TTS_WPS
    return sum(len(say.split()) / wps + pad + 0.45 for _, say, pad in steps(slide))


def frames_dur(sec):
    """लंबाई को पूरे फ़्रेम पर गोल करो — 1000+ टुकड़ों में भी आवाज़-वीडियो आगे-पीछे न हों।"""
    return max(2, round(sec * FPS)) / FPS


def render(slide, chapter, out, rv=None):
    rv = rv if rv is not None else {"n": 99, "o": 4, "ans": 1, "rem": 1}
    img = _bg()
    k = slide.get("kind", "bullets")
    _chrome(img, chapter, slide.get("part", "") if k not in ("intro", "outro", "section") else "")
    d = _SD(img)
    n = rv.get("n", 99)
    rem_t = item(slide["remember"])[0] if slide.get("remember") else ""
    lim = _rem_box(d, rem_t, bool(rv.get("rem"))) - 8
    pts = [item(p)[0] for p in slide.get("points", [])]
    if k == "intro":
        d.text((48, 100), slide.get("series", "सामान्य अध्ययन सीरीज़"), font=font(34, "hi", "Bold"), fill=LBLUE)
        y = 150
        if slide.get("chapter_no"):
            d.text((48, y), f"अध्याय {slide['chapter_no']}", font=font(62, "hi"), fill=YEL); y += 80
        for ln in wrap(d, slide.get("title", slide.get("heading", "")), font(54, "hi"), 680)[:2]:
            d.text((48, y), ln, font=font(54, "hi"), fill=WHITE); y += 68
        y += 14
        for p in slide.get("parts", [])[:max(0, n)]:
            d.rounded_rectangle((44, y, 740, y + 50), 10, fill="#16336e", outline="#5aa9f0", width=2)
            d.ellipse((62, y + 16, 80, y + 34), fill="#36c96b")
            d.text((94, y + 4), p, font=font(28, "hi", "SemiBold"), fill=WHITE); y += 62
    elif k == "section":
        f = font(64, "hi")
        lines = wrap(d, slide.get("heading", ""), f, 660)
        y = 300 - len(lines) * 40
        for ln in lines:
            d.text((48, y), ln, font=f, fill=YEL); y += 84
        d.line((50, y + 10, 600, y + 10), fill="#ffcf3f", width=4)
    elif k == "term":
        x, y = 48, 128
        fe, fh = font(50, "en"), font(58, "hi")
        en, hi = slide.get("en", ""), slide.get("hi", "")
        if en and d.textlength(en + " = " + hi, font=fe) > 700: fe, fh = font(40, "en"), font(48, "hi")
        if en:
            d.text((x, y + 4), en, font=fe, fill=LBLUE); x += d.textlength(en, font=fe) + 16
            d.text((x, y + 4), "=", font=fe, fill=YEL); x += d.textlength("=", font=fe) + 16
        d.text((x, y - 6), hi or slide.get("heading", ""), font=fh, fill=YEL)
        d.line((48, 212, 740, 212), fill="#ffcf3f", width=3)
        _bullets_lim(d, pts[:n], 226, lim)
    elif k in ("mcq", "mcq_q", "mcq_a"):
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
        ans = slide.get("answer_letter", "") if rv.get("ans") else ""
        fo = font(29, "hi", "SemiBold")
        for i, o in enumerate(opts[:rv.get("o", 4)]):
            L = "ABCD"[i]
            bx, by = 40 + (i % 2) * 362, y + (i // 2) * 74
            ok, dim = L == ans, bool(ans) and L != ans
            d.rounded_rectangle((bx, by, bx + 345, by + 60), 10, fill="#22a447" if ok else "#132447" if dim else "#1d3466",
                                outline="#b8f5b0" if ok else "#2a3f6e" if dim else "#3d5a99", width=3 if ok else 2)
            _letter(d, bx + 30, by + 30, L, YEL if ok else "#6b5a24" if dim else "#c9a227", "#5a2a00")
            t = clean_opt(o)
            while d.textlength(t, font=fo) > 250: t = t[:-2]
            d.text((bx + 58, by + 8), t, font=fo, fill="#7f8db0" if dim else WHITE)
            if ok: d.line([(bx + 300, by + 32), (bx + 312, by + 44), (bx + 332, by + 16)], fill=WHITE, width=5)
        y += 74 * ((len(opts) + 1) // 2) + 14
        if rv.get("ans"): _bullets_lim(d, [item(e)[0] for e in slide.get("explain", [])][:n], y, lim, size=28, gap=8)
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
        if n >= 0:
            d.text((44, y), "उत्तर :", font=font(30, "hi", "Bold"), fill=LBLUE)
            _bullets_lim(d, pts[:n], y + 46, lim, size=29, gap=8)
    else:
        fh = font(48, "hi")
        y = 128
        for ln in wrap(d, slide.get("heading", ""), fh, 690)[:2]:
            d.text((48, y), ln, font=fh, fill=YEL); y += 60
        d.line((48, y + 8, 740, y + 8), fill="#ffcf3f", width=3)
        _bullets_lim(d, pts[:n], y + 24, lim)
    img.convert("RGB").save(out)
    return out


def delta(prev, cur, out):
    """दो अवस्थाओं में जो नया आया, उसका टुकड़ा (x, y, png) — उसी को एनिमेट करेंगे।"""
    a, b = Image.open(prev).convert("RGB"), Image.open(cur).convert("RGB")
    bb = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 18 else 0).getbbox()
    if not bb: return None
    x0, y0, x1, y1 = max(0, bb[0] - P(6)), max(0, bb[1] - P(6)), min(OW, bb[2] + P(6)), min(P(BAR_Y), bb[3] + P(6))
    b.crop((x0, y0, x1, y1)).save(out)
    return x0, y0, out


def ring_pic(src, out):
    """तस्वीर को गोल, किनारे धुंधले — घेरे के अंदर तैरती हुई।"""
    p = Image.open(src).convert("RGBA")
    s = min(p.size)
    q = P(PIC)
    p = p.crop(((p.width - s) // 2, (p.height - s) // 2, (p.width + s) // 2, (p.height + s) // 2)).resize((q, q), Image.LANCZOS)
    m = Image.new("L", (q, q), 0)
    ImageDraw.Draw(m).ellipse((P(18), P(18), q - P(18), q - P(18)), fill=255)
    p.putalpha(m.filter(ImageFilter.GaussianBlur(P(14))))
    p.save(out)
    return out


_strip = {}


def ticker_assets(wd):
    if wd in _strip: return _strip[wd]
    f = font(28, "hi", "Bold")
    txt = "   •   ".join(TICKER) + "   •   "
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    L = int(tmp.textlength(txt, font=f))            # असली पिक्सेल
    bh = OH - P(BAR_Y)
    s = Image.new("RGBA", (L * 2 + 10, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(s)
    d.text((0, P(2)), txt, font=f, fill=WHITE); d.text((L, P(2)), txt, font=f, fill=WHITE)
    sp = f"{wd}/ticker.png"; s.save(sp)
    b = Image.new("RGBA", (P(262), bh), (0, 0, 0, 0))
    d = _SD(b)
    d.polygon([(0, 0), (238, 0), (262, H - BAR_Y), (0, H - BAR_Y)], fill="#ffcf3f")
    lp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "logo.png")
    if os.path.exists(lp):        # चैनल का असली लोगो, गोल
        q = P(42)
        lg = Image.open(lp).convert("RGBA").resize((q, q), Image.LANCZOS)
        m = Image.new("L", (q, q), 0); ImageDraw.Draw(m).ellipse((0, 0, q - 1, q - 1), fill=255)
        d.ellipse((5, 2, 49, 46), fill="#1e5bb8")
        b.paste(lg, (P(6), P(3)), m)
    else:
        d.ellipse((6, 3, 48, 45), fill=WHITE, outline="#1e5bb8", width=3)
        d.text((18, 2), "S", font=font(30, "en"), fill="#1e5bb8")
    d.text((58, -4), "ऐप डाउनलोड करें", font=font(25, "hi", "Bold"), fill="#8b1a1a")
    d.text((58, 22), "लिंक डिस्क्रिप्शन में", font=font(17, "hi", "SemiBold"), fill="#8b1a1a")
    bp = f"{wd}/tblock.png"; b.save(bp)
    _strip[wd] = (sp, bp, L)
    return _strip[wd]


def seg_clip(base, dl, pic_png, audio, out, t0, wd, dur, first=False, last=False, with_audio=True):
    """एक कदम: पिछली अवस्था + नया हिस्सा (धीरे उभरकर, थोड़ा नीचे से ऊपर) + तैरती तस्वीर + चलती पट्टी + आवाज़।
    with_audio=False: सिर्फ़ वीडियो (लंबे वीडियो में आवाज़ अंत में एक साथ जुड़ती है, ताकि sync न बिगड़े)।"""
    sp, bp, L = ticker_assets(wd)
    cx, cy, _ = RING
    px, py = P(cx - PIC // 2), P(cy - PIC // 2)
    by, tx, sp_ = P(BAR_Y), P(262), 110 * S
    ins = ["-loop", "1", "-t", f"{dur:.2f}", "-i", base, "-loop", "1", "-t", f"{dur:.2f}", "-i", pic_png,
           "-loop", "1", "-t", f"{dur:.2f}", "-i", sp, "-loop", "1", "-t", f"{dur:.2f}", "-i", bp, "-i", audio]
    fc = ""
    cur = "[0:v]"
    if dl:
        x, y, cp = dl
        ins += ["-loop", "1", "-t", f"{dur:.2f}", "-i", cp]
        fc += (f"[5:v]format=rgba,fade=t=in:st=0:d=0.4:alpha=1[d];"
               f"{cur}[d]overlay=x={x}:y='{y}+max(0,{14 * S:.1f}-{35 * S:.1f}*t)':eval=frame[s0];")
        cur = "[s0]"
    fc += f"[1:v]format=rgba{',fade=t=in:st=0:d=0.5:alpha=1' if first else ''}[p];"
    fc += f"{cur}[p]overlay=x={px}:y='{py}+{7 * S:.1f}*sin(2*PI*({t0:.2f}+t)/4)':eval=frame:shortest=1[a];"
    fc += f"[a][2:v]overlay=x='{tx}-mod(({t0:.2f}+t)*{sp_:.1f},{L})':y={by}[b];"
    fades = ",fade=t=in:st=0:d=0.3" if first else ""
    if last: fades += f",fade=t=out:st={max(0, dur - 0.3):.2f}:d=0.3"
    fc += f"[b][3:v]overlay=0:{by},format=yuv420p{fades}[v]"
    aud = (["-map", "4:a", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "1", "-af", "apad"]
           if with_audio else ["-an"])
    run(["ffmpeg", "-y", *ins, "-filter_complex", fc, "-map", "[v]", "-c:v", "libx264",
         "-preset", "veryfast", "-tune", "stillimage", "-crf", CRF, "-r", str(FPS), *aud,
         "-t", f"{dur:.3f}", out])
    return out


def clip(bg, pic_png, audio, out, t0, wd, dur):
    """bg + तैरती गोल तस्वीर + चलती पट्टी (पिछली स्लाइड से लगातार) + आवाज़।"""
    sp, bp, L = ticker_assets(wd)
    cx, cy, _ = RING
    px, py = P(cx - PIC // 2), P(cy - PIC // 2)
    by = P(BAR_Y)
    fc = (f"[1:v]format=rgba,fade=t=in:st=0:d=0.5:alpha=1[p];"
          f"[0:v][p]overlay=x={px}:y='{py}+{7 * S:.1f}*sin(2*PI*t/4)':shortest=1[a];"
          f"[a][2:v]overlay=x='{P(262)}-mod(({t0:.2f}+t)*{110 * S:.1f},{L})':y={by}[b];"
          f"[b][3:v]overlay=0:{by},format=yuv420p,fade=t=in:st=0:d=0.25[v]")
    run(["ffmpeg", "-y", "-loop", "1", "-t", f"{dur:.2f}", "-i", bg, "-loop", "1", "-t", f"{dur:.2f}", "-i", pic_png,
         "-loop", "1", "-t", f"{dur:.2f}", "-i", sp, "-loop", "1", "-t", f"{dur:.2f}", "-i", bp, "-i", audio,
         "-filter_complex", fc, "-map", "[v]", "-map", "4:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", CRF,
         "-r", "25", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-af", "apad", "-t", f"{dur:.2f}", out])
    return out
