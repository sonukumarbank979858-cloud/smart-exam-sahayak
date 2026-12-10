"""Smart Exam Academy चैनल जैसी स्लाइडें — अब विषय के अनुसार थीम (slidethemes.py) के साथ।
हर स्लाइड (शीर्षक, प्रश्न, विकल्प, सही उत्तर, व्याख्या, अंत) थीम के रंग/सजावट से बनती है।
'card' लेआउट = चैनल के अपने वीडियो जैसा: बायाँ पैनल, दाएँ तस्वीर-कार्ड + 'सोचिए…' डिब्बा, लाल प्रश्न-बटन,
पीले A/B/C/D, बोली जा रही लाइन पीली + लहरदार रेखा, अलग 'सही उत्तर' दृश्य, हरा 'याद रखें' डिब्बा।
'ring' लेआउट = ऊपर रंगीन पट्टी, गोल घेरे में तैरती तस्वीर, 2x2 विकल्प। नीचे हमेशा चलती पट्टी + 'ऐप डाउनलोड करें'।"""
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
TICKER = ["स्मार्ट एग्ज़ाम अकैडमी", "यूट्यूब: @SmartExamAcademy", "वीडियो अच्छा लगे तो लाइक, शेयर और सब्सक्राइब करें", "ऑनलाइन टेस्ट",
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


# ============================================================ थीम (slidethemes.py)
import slidethemes as _st

_WD_THEME = {}                     # वीडियो का काम-फ़ोल्डर → थीम (ticker/तस्वीर की जगह के लिए)


def set_wd_theme(wd, key):
    _WD_THEME[wd] = key if key in _st.THEMES else _st.DEFAULT


def theme_of(slide=None, wd=None):
    k = (slide or {}).get("_theme") or (_WD_THEME.get(wd) if wd else None) or _st.DEFAULT
    return _st.get(k)


# card लेआउट (चैनल के अपने वीडियो जैसा): बायाँ पैनल + दाएँ तस्वीर-कार्ड + टिप डिब्बा
PANEL = (28, 96, 940, 644)
CARD = (964, 100, 288)              # तस्वीर: x, y, आकार
TIP = (962, 408, 1254, 590)


def geom(t):
    if t["layout"] == "card":
        return dict(x=50, w=862, top=112, lim=PANEL[3] - 14)
    return dict(x=48, w=690, top=128, lim=BAR_Y - 12)


SPLIT = (560, 0, 720)               # प्रीमियम: दाएँ बड़ी तस्वीर (x, y, आकार), बाएँ की ओर घुलती


def pic_pos(t):
    """(x, y, आकार, तैरना?) — डिज़ाइन (720p) के माप में।"""
    if t["layout"] == "card": return CARD[0], CARD[1], CARD[2], False
    if t["layout"] == "split": return SPLIT[0], SPLIT[1], SPLIT[2], False
    cx, cy, _ = RING
    return cx - PIC // 2, cy - PIC // 2, PIC, True


def _rgba(h, a):
    h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def _layer(img, fn, blur=0):
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    fn(_SD(lay))
    if blur: lay = lay.filter(ImageFilter.GaussianBlur(P(blur)))
    img.alpha_composite(lay)


def _bg(t=None):
    t = t or _st.get()
    key = ("bg", t["key"])
    if key in _strip: return _strip[key].copy()
    if t["layout"] == "split":
        _strip[key] = _bg_split(t)
        return _strip[key].copy()
    img = Image.new("RGBA", (OW, OH))
    rd = ImageDraw.Draw(img)
    a, b = _st._c(t["bg"][0]), _st._c(t["bg"][1])
    for y in range(OH):
        k = y / OH
        rd.line([(0, y), (OW, y)], fill=tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3)) + (255,))
    pat = t["pattern"]
    rnd = random.Random(7)
    if pat == "stars":                                   # पुरानी शैली: चमक + तारे + टूटे घेरे
        cx, cy, r = RING
        _layer(img, lambda d: d.ellipse((cx - r - 40, cy - r - 40, cx + r + 40, cy + r + 40), fill=(40, 90, 170, 90)), 70)
        d = _SD(img)
        for _ in range(46):
            x, y, s = rnd.randint(760, 1260), rnd.randint(70, 660), rnd.choice([2, 3, 3, 4, 5])
            d.ellipse((x - s, y - s, x + s, y + s), fill=(190, 215, 255, rnd.randint(90, 230)))
    elif pat == "heritage":                              # धरोहर: सुनहरी दोहरी किनारी, कोनों पर फूल, जाली
        def jaali(d):
            for gx in range(780, 1280, 44):
                for gy in range(80, 660, 44):
                    d.polygon([(gx, gy - 14), (gx + 14, gy), (gx, gy + 14), (gx - 14, gy)], outline=_rgba(t["deco"], 40), width=2)
        _layer(img, jaali)
        cx, cy, r = RING
        _layer(img, lambda d: d.ellipse((cx - r - 30, cy - r - 30, cx + r + 30, cy + r + 30), fill=_rgba("#e8a040", 70)), 60)
        d = _SD(img)
        d.rectangle((6, 6, 1274, BAR_Y - 4), outline=t["frame"], width=3)
        d.rectangle((14, 70, 1266, BAR_Y - 12), outline=_rgba(t["frame"], 120), width=1)
        for x, y in ((14, 70), (1266, 70), (14, BAR_Y - 12), (1266, BAR_Y - 12)):
            for ang in range(0, 360, 45):
                ox, oy = x + 10 * math.cos(math.radians(ang)), y + 10 * math.sin(math.radians(ang))
                d.ellipse((ox - 5, oy - 5, ox + 5, oy + 5), fill=t["frame"])
            d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=t["hl"])
    elif pat == "fresh":                                 # ताज़ा: हल्के घेरे + अणु/षट्भुज
        def soft(d):
            d.ellipse((880, 120, 1240, 480), fill=_rgba("#bdeee3", 160))
            d.ellipse((1060, 380, 1300, 620), fill=_rgba("#ffe1cf", 150))
            d.ellipse((-120, 520, 220, 860), fill=_rgba("#c9f0e6", 120))
        _layer(img, soft, 40)
        def hexes(d):
            for i, (hx, hy) in enumerate(((800, 120), (842, 144), (800, 168), (1220, 600), (1178, 624))):
                pts = [(hx + 22 * math.cos(math.radians(60 * k)), hy + 22 * math.sin(math.radians(60 * k))) for k in range(6)]
                d.polygon(pts, outline=_rgba(t["deco"], 200), width=2)
            for (x1, y1), (x2, y2) in (((1200, 110), (1250, 150)), ((1250, 150), (1240, 210))):
                d.line((x1, y1, x2, y2), fill=_rgba(t["deco"], 220), width=3)
            for x, y, s in ((1200, 110, 9), (1250, 150, 12), (1240, 210, 8)):
                d.ellipse((x - s, y - s, x + s, y + s), fill=_rgba("#ff9a6a" if s == 12 else "#5cc3b0", 230))
        _layer(img, hexes)
    elif pat == "chart":                                 # चार्ट: हल्की ग्रिड
        def grid(d):
            for x in range(0, 1281, 40): d.line((x, 0, x, BAR_Y), fill=_rgba(t["deco"], 22), width=1)
            for y in range(0, BAR_Y, 40): d.line((0, y, 1280, y), fill=_rgba(t["deco"], 22), width=1)
        _layer(img, grid)
    elif pat == "dots":                                  # मूल: हल्की चमक
        _layer(img, lambda d: d.ellipse((860, 40, 1300, 480), fill=(40, 80, 200, 60)), 80)
    # ---- स्थिर ढाँचा: पैनल, तस्वीर-फ़्रेम, घेरे ----
    d = _SD(img)
    if t["layout"] == "card":
        x0, y0, x1, y1 = PANEL
        if pat == "board":                               # लकड़ी का फ़्रेम + ब्लैकबोर्ड
            d.rounded_rectangle((x0 - 8, y0 - 8, x1 + 8, y1 + 8), 14, fill="#6b4a26", outline="#3e2a12", width=2)
            d.rounded_rectangle((x0, y0, x1, y1), 8, fill=t["panel"])
            def board(dd):
                for x in range(x0 + 24, x1, 34): dd.line((x, y0 + 4, x, y1 - 4), fill=(255, 255, 255, 14), width=1)
                for y in range(y0 + 24, y1, 34): dd.line((x0 + 4, y, x1 - 4, y), fill=(255, 255, 255, 14), width=1)
            _layer(img, board)
            def dust(dd):
                for _ in range(9):
                    x, y, r = rnd.randint(x0 + 60, x1 - 60), rnd.randint(y0 + 40, y1 - 40), rnd.randint(30, 80)
                    dd.ellipse((x - r * 2, y - r, x + r * 2, y + r), fill=(255, 255, 255, 10))
            _layer(img, dust, 18)
            def chalk(dd):
                f = font(40, "hi", "Bold")
                for (x, y, s) in ((700, 520, "a² + b² = c²"), (560, 590, "π ≈ 3.14"), (820, 590, "√2"), (760, 440, "÷ ×")):
                    dd.text((x, y), s, font=f, fill=(255, 255, 255, 22))
            _layer(img, chalk)
            d = _SD(img)
            d.rectangle((x0 + 30, y1 + 1, x0 + 230, y1 + 7), fill="#8a6a3f")       # चॉक की पटरी
            d.rounded_rectangle((x0 + 60, y1 - 3, x0 + 110, y1 + 3), 2, fill="#f4f4f0")
        elif pat == "scroll":                            # पांडुलिपि: चर्मपत्र + ऊपर-नीचे लपेटे बेलन
            d.rounded_rectangle((x0, y0 + 10, x1, y1 - 10), 6, fill=t["panel"])
            def tex(dd):
                for _ in range(260):
                    x, y = rnd.randint(x0 + 6, x1 - 6), rnd.randint(y0 + 14, y1 - 14)
                    dd.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(150, 100, 40, rnd.randint(10, 30)))
            _layer(img, tex)
            d = _SD(img)
            d.rectangle((x0 + 10, y0 + 22, x1 - 10, y1 - 22), outline=t["panel_line"], width=2)
            d.rectangle((x0 + 16, y0 + 28, x1 - 16, y1 - 28), outline=_rgba(t["panel_line"], 120), width=1)
            for yy in (y0 + 2, y1 - 18):
                d.rounded_rectangle((x0 - 14, yy - 4, x1 + 14, yy + 20), 12, fill="#c99a52", outline="#7a5420", width=2)
                d.line((x0 - 6, yy + 4, x1 + 6, yy + 4), fill="#ecd29a", width=3)
                for xx in (x0 - 22, x1 + 6):
                    d.rounded_rectangle((xx, yy - 8, xx + 16, yy + 24), 6, fill="#7a1420", outline="#3a0a10", width=2)
        else:
            d.rounded_rectangle((x0, y0, x1, y1), 16, fill=t["panel"], outline=t["panel_line"], width=2)
        if pat == "civic":                               # तिरंगा पट्टी + अशोक चक्र जैसा हल्का चिह्न
            for i, c in enumerate(("#ff9933", "#ffffff", "#138808")):
                d.rectangle((0, 84 + i * 4, 1280, 88 + i * 4), fill=c)
            def chakra(dd):
                cx, cy, r = 800, 520, 96
                dd.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(120, 170, 230, 40), width=6)
                dd.ellipse((cx - 12, cy - 12, cx + 12, cy + 12), fill=(120, 170, 230, 40))
                for k in range(24):
                    a_ = math.radians(k * 15)
                    dd.line((cx, cy, cx + r * math.cos(a_), cy + r * math.sin(a_)), fill=(120, 170, 230, 40), width=2)
            _layer(img, chakra)
        if pat == "chart":                               # पैनल के कोने में बढ़ते बार + रेखा-ग्राफ़
            def bars(dd):
                bx = 660
                for i, h in enumerate((36, 58, 48, 80, 104)):
                    dd.rectangle((bx + i * 48, 628 - h, bx + i * 48 + 30, 628), fill=_rgba(t["deco"], 34))
                pts = [(bx + 15 + i * 48, 614 - h) for i, h in enumerate((44, 64, 58, 88, 112))]
                dd.line(pts, fill=_rgba(t["hl"], 60), width=4)
                for x, y in pts: dd.ellipse((x - 6, y - 6, x + 6, y + 6), fill=_rgba(t["hl"], 70))
            _layer(img, bars)
        d = _SD(img)
        px, py, ps, _ = pic_pos(t)
        d.rounded_rectangle((px - 4, py - 4, px + ps + 4, py + ps + 4), 16, fill=t["bg"][1], outline=t["frame"], width=3)
        f = font(17, "en")
        for yy, s in ((598, "Like • Share • Subscribe"), (620, t["handle"])):
            d.text((1108 - d.textlength(s, font=f) / 2, yy), s, font=f, fill=t["sub"] if yy == 620 else t["top"])
    else:
        cx, cy, r = RING
        rc = _st._c(t["ring"])
        d.arc((cx - r, cy - r, cx + r, cy + r), 200, 520, fill=rc + (255,), width=3)
        d.arc((cx - r - 14, cy - r - 14, cx + r + 14, cy + r + 14), 250, 330, fill=rc + (230,), width=3)
        d.arc((cx - r - 14, cy - r - 14, cx + r + 14, cy + r + 14), 80, 150, fill=rc + (230,), width=3)
        if pat == "heritage":
            for k in range(36):
                a_ = math.radians(k * 10)
                x, y = cx + (r + 28) * math.cos(a_), cy + (r + 28) * math.sin(a_)
                d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=t["frame"])
        f = font(19, "en")
        d.text((cx - d.textlength(t["handle"], font=f) / 2, cy + r + (40 if pat == "heritage" else 22)), t["handle"], font=f, fill=t["sub"])
    _strip[key] = img
    return img.copy()


def _bg_split(t):
    """प्रीमियम पृष्ठभूमि: बाएँ→दाएँ ढलान, नीचे-बाएँ विषय-रंग की चमक, हल्की तिरछी रोशनी, बाएँ पट्टी।"""
    a, b = _st._c(t["bg"][0]), _st._c(t["bg"][1])
    g = Image.linear_gradient("L").rotate(90).resize((OW, OH))
    img = Image.composite(Image.new("RGBA", (OW, OH), a + (255,)), Image.new("RGBA", (OW, OH), b + (255,)), g)
    _layer(img, lambda d: d.ellipse((-300, 360, 440, 1080), fill=_rgba(t["acc"], 46)), 100)
    _layer(img, lambda d: d.ellipse((300, -260, 900, 260), fill=_rgba(t["acc2"], 26)), 110)
    def rays(d):
        for i, x in enumerate((120, 260, 420)):
            d.polygon([(x, 0), (x + 60, 0), (x - 160, BAR_Y), (x - 220, BAR_Y)], fill=(255, 255, 255, 6 + 2 * i))
    _layer(img, rays, 6)
    def dots(d):
        for gx in range(470, 560, 18):
            for gy in range(96, 220, 18): d.ellipse((gx - 1.5, gy - 1.5, gx + 1.5, gy + 1.5), fill=_rgba(t["acc"], 70))
    _layer(img, dots)
    d = _SD(img)
    d.rectangle((0, 0, 10, BAR_Y), fill=t["acc"])
    d.rectangle((10, 0, 13, BAR_Y), fill=t["acc2"])
    return img


def _clip(d, text, f, maxw):
    """चौड़ाई से बड़ा हो तो शब्द पर काटकर '…' लगाओ।"""
    text = str(text or "")
    if d.textlength(text, font=f) <= maxw: return text
    words = text.split()
    while words and d.textlength(" ".join(words) + "…", font=f) > maxw: words.pop()
    if words: return " ".join(words) + "…"
    while text and d.textlength(text + "…", font=f) > maxw: text = text[:-1]
    return text + "…"


def _top_label(slide, rv):
    k = slide.get("kind", "bullets")
    if k in ("mcq", "mcq_q", "mcq_a"):
        return "उत्तर व व्याख्या" if rv.get("ans") else f"प्रश्न {slide.get('qno', '')}".strip()
    if k == "term": return "संपूर्ण हिंदी अर्थ"
    if k == "qa": return "उत्तर लेखन"
    if k == "intro": return "आज का अध्याय"
    if k == "section": return "नया भाग"
    return "संपूर्ण नोट्स"


def _chrome(img, chapter, part, t=None, slide=None, rv=None):
    t = t or _st.get()
    d = _SD(img)
    if t["layout"] == "card":
        fb = font(30, "en")
        d.text((24, 6), t["brand_en"], font=fb, fill=t["brand"])
        x = 24 + d.textlength(t["brand_en"], font=fb) + 18
        chip = part or t["subject"]
        fc = font(20, "hi", "Bold")
        chip = _clip(d, chip, fc, 330)
        cw = d.textlength(chip, font=fc)
        d.rounded_rectangle((x, 12, x + cw + 34, 46), 17, fill=t["chip_bg"])
        d.text((x + 17, 10), chip, font=fc, fill=t["chip_fg"])
        lab = _top_label(slide or {}, rv or {})
        fl = font(26, "hi", "Bold")
        d.text((1256 - d.textlength(lab, font=fl), 8), lab, font=fl, fill=t["top"])
        fs = font(17, "hi", "SemiBold")
        ch = _clip(d, chapter, fs, 880)
        d.text((26, 54), ch, font=fs, fill=t["sub"])
    elif t["layout"] == "split":
        fb = font(22, "en")
        d.text((40, 16), "SMART EXAM ACADEMY", font=fb, fill=t["acc"])
        x = 40 + d.textlength("SMART EXAM ACADEMY", font=fb) + 16
        d.rectangle((x, 24, x + 3, 46), fill=t["acc2"])
        fs = font(21, "hi", "Bold")
        d.text((x + 16, 14), _clip(d, chapter, fs, 760 - x - 16), font=fs, fill=t["sub"])
        if part:
            fp = font(22, "hi", "Bold")
            pt = _clip(d, part, fp, 520)
            w = d.textlength(pt, font=fp)
            d.rounded_rectangle((40, 70, 40 + w + 40, 110), 20, fill=t["chip_bg"])
            d.text((60, 72), pt, font=fp, fill=t["chip_fg"])
    else:
        bar, line = t.get("top_bar", ("#9b1b22", "#e8b923"))
        d.rounded_rectangle((20, 12, 1260, 62), 14, fill=bar, outline=line, width=2)
        d.text((40, 10), "स्मार्ट एग्ज़ाम अकैडमी", font=font(30, "hi", "Bold"), fill=t["brand"] if t["key"] != "vigyan" else "#ffffff")
        f = font(25, "hi", "Bold")
        ch = _clip(d, chapter, f, 700)
        d.text((1240 - d.textlength(ch, font=f), 14), ch, font=f, fill="#ffffff")
        if part:
            w = d.textlength(part, font=f)
            d.rounded_rectangle((40, 78, 40 + w + 48, 118), 20, fill=t["chip_bg"])
            d.text((64, 78), part, font=f, fill=t["chip_fg"])
    d.rectangle((0, BAR_Y, W, H), fill=t["bar"])


def _wave(d, x0, x1, y, col):
    pts, x = [], x0
    while x <= x1:
        pts.append((x, y + 2.2 * math.sin((x - x0) / 3.2)))
        x += 2
    if len(pts) > 1: d.line(pts, fill=col, width=2)


def _bullets_t(d, t, pts, y, lim, g, size=30, gap=12, cur=None):
    """बिंदु; cur = अभी बोली जा रही (आख़िरी) लाइन — पीली + लहरदार रेखा (चैनल शैली)।"""
    f = font(size, "hi", "SemiBold")
    lh = int(size * 1.32)
    x = g["x"]
    for i, p in enumerate(pts):
        lines = wrap(d, re.sub(r"^\s*[•\-–]\s*", "", str(p)), f, g["w"] - 24)
        if y + lh * len(lines) > lim: break
        d.ellipse((x, y + lh // 2 - 2, x + 11, y + lh // 2 + 9), fill=t["dot"])
        hot = cur is not None and i == cur
        for ln in lines:
            d.text((x + 22, y), ln, font=f, fill=t["hl"] if hot else t["text"])
            if hot and t.get("hl_wave", True):
                _wave(d, x + 22, x + 22 + d.textlength(ln, font=f), y + lh - 1, t["wave"])
            y += lh
        y += gap
    return y


def _bullets(d, pts, y, width=690, size=30, gap=12, x=48):      # पुराना API (बाहर इस्तेमाल हो तो)
    return _bullets_t(d, _st.get("classic"), pts, y, BAR_Y - 12, dict(x=x, w=width + 24), size, gap)


def _bullets_lim(d, pts, y, lim, size=30, gap=12):
    return _bullets_t(d, _st.get("classic"), pts, y, lim, dict(x=48, w=714), size, gap)


def _letter(d, cx, cy, ch, fill, tc):
    d.ellipse((cx - 17, cy - 17, cx + 17, cy + 17), fill=fill)
    f = font(24, "en")
    d.text((cx - d.textlength(ch, font=f) / 2, cy - 17), ch, font=f, fill=tc)


def _fit(d, text, size, maxw, minsize=20, kind="hi", weight="SemiBold"):
    s = size
    while s > minsize and d.textlength(text, font=font(s, kind, weight)) > maxw: s -= 2
    f = font(s, kind, weight)
    while d.textlength(text, font=f) > maxw and len(text) > 2: text = text[:-2]
    return f, text


def _rem_box(d, rem, show, t=None):
    """ring लेआउट: नीचे 'याद रखें' डिब्बा। लौटाता है डिब्बे का ऊपरी y।"""
    t = t or _st.get("classic")
    if not rem: return BAR_Y - 12
    f = font(26, "hi", "Bold")
    lines = wrap(d, rem, f, 660)[:2]
    top = BAR_Y - 12 - (34 + 34 * len(lines))
    if show:
        d.rounded_rectangle((40, top, 740, BAR_Y - 12), 10, fill=t["rem_bg"])
        d.text((56, top + 2), "याद रखें", font=font(21, "hi", "Bold"), fill=t["rem_label"])
        y = top + 30
        for ln in lines:
            d.text((56, y), ln, font=f, fill=t["rem_txt"]); y += 34
    return top


def _tip(d, t, text, ok=False, label=""):
    """card लेआउट: दाएँ नीचे टिप डिब्बा ('सोचिए… सही उत्तर क्या है?' / हरा 'याद रखें')।"""
    x0, y0, x1, y1 = TIP
    d.rounded_rectangle((x0, y0, x1, y1), 14, fill=t["tip_ok"] if ok else t["tip_bg"],
                        outline="#d8f7d0" if ok else t["tip_line"], width=2)
    txt_col = "#ffffff" if ok else t["tip_txt"]
    y = y0 + 12
    if label:
        fl = font(19, "hi", "Bold")
        lw = d.textlength(label, font=fl)
        d.text(((x0 + x1) / 2 - lw / 2, y), label, font=fl, fill="#fff59d" if ok else t["hl"]); y += 30
    if not text: return
    for size in (24, 22, 20, 18):
        f = font(size, "hi", "Bold")
        lines = wrap(d, text, f, x1 - x0 - 28)
        if len(lines) * size * 1.35 <= (y1 - y - 10): break
    lines = lines[:max(1, int((y1 - y - 10) // (size * 1.35)))]
    total = len(lines) * size * 1.35
    yy = y + max(0, ((y1 - y) - total) / 2 - 6)
    for ln in lines:
        d.text(((x0 + x1) / 2 - d.textlength(ln, font=f) / 2, yy), ln, font=f, fill=txt_col); yy += size * 1.35



def item(x):
    """(स्क्रीन पर लिखा, बोला जाने वाला)"""
    if isinstance(x, dict): return str(x.get("text", "")), str(x.get("say") or x.get("text", ""))
    return str(x), str(x)


def clean_opt(o):
    return re.sub(r"^\(?[A-Da-d]\)?[\.\):]?\s*", "", item(o)[0])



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
    t = theme_of(slide)
    g = geom(t)
    card = t["layout"] == "card"
    img = _bg(t)
    k = slide.get("kind", "bullets")
    _chrome(img, chapter, slide.get("part", "") if k not in ("intro", "outro", "section") else "", t, slide, rv)
    d = _SD(img)
    n = rv.get("n", 99)
    rem_t = item(slide["remember"])[0] if slide.get("remember") else ""
    if card:
        lim = g["lim"]
    else:
        lim = _rem_box(d, rem_t, bool(rv.get("rem")), t) - 8
    pts = [item(p)[0] for p in slide.get("points", [])]
    X, Wd = g["x"], g["w"]
    cur = (min(n, len(pts)) - 1) if pts and not rv.get("rem") else None
    tip_text, tip_ok, tip_label = "", False, ""
    if card and rem_t and rv.get("rem"):
        tip_text, tip_ok, tip_label = rem_t, True, "याद रखें"
    if k == "intro":
        y = g["top"] + 4
        d.text((X, y), slide.get("series", "सामान्य अध्ययन सीरीज़"), font=font(32, "hi", "Bold"), fill=t.get("series", t["sub"]) if card else LBLUE if t["key"] == "classic" else t["head"]); y += 50
        if slide.get("chapter_no"):
            d.text((X, y), f"अध्याय {slide['chapter_no']}", font=font(60, "hi"), fill=t["head"] if card else t["hl"]); y += 80
        ft = font(54, "hi")
        for ln in wrap(d, slide.get("title", slide.get("heading", "")), ft, Wd)[:2]:
            d.text((X, y), ln, font=ft, fill=t["hl"] if (card and not slide.get("chapter_no")) else t["text"]); y += 70
        y += 14
        for p in slide.get("parts", [])[:max(0, n)]:
            d.rounded_rectangle((X - 4, y, X + min(Wd, 700), y + 50), 10, fill=t["opt_bg"], outline=t["opt_line"], width=2)
            d.ellipse((X + 14, y + 16, X + 32, y + 34), fill=t["ok_bg"])
            fp, pp = _fit(d, p, 28, min(Wd, 700) - 60)
            d.text((X + 46, y + 4), pp, font=fp, fill=t["opt_txt"]); y += 62
        if card: tip_text = "अंत तक देखें — हर प्रश्न का उत्तर व्याख्या सहित"
    elif k == "section":
        f = font(64, "hi")
        lines = wrap(d, slide.get("heading", ""), f, Wd - 20)
        y = (330 if card else 300) - len(lines) * 40
        for ln in lines:
            x = (PANEL[0] + PANEL[2]) / 2 - d.textlength(ln, font=f) / 2 if card else X
            d.text((x, y), ln, font=f, fill=t["head"] if card else t["hl"]); y += 84
        x0 = (PANEL[0] + PANEL[2]) / 2 - 280 if card else 50
        d.line((x0, y + 10, x0 + 560, y + 10), fill=t["dot"], width=4)
        if card: tip_text = "तो चलिए शुरू करते हैं"
    elif k == "term" and t["layout"] == "split":         # प्रीमियम: English ऊपर, बड़ा हिंदी शब्द नीचे, छोटी रंगीन रेखा
        en, hi = slide.get("en", ""), slide.get("hi", "") or slide.get("heading", "")
        y = g["top"] - 6
        if en:
            fe, en_ = _fit(d, en, 38, Wd, 26, "en", "Bold")
            d.text((X, y), en_, font=fe, fill=t["acc"]); y += 54
        fh = font(64, "hi")
        hl = wrap(d, hi, fh, Wd)
        if len(hl) > 1: fh = font(52, "hi"); hl = wrap(d, hi, fh, Wd)
        for ln in hl[:2]:
            d.text((X, y), ln, font=fh, fill=t["text"]); y += 74 if fh.size >= font(64, "hi").size else 62
        d.rounded_rectangle((X, y + 8, X + 120, y + 14), 3, fill=t["acc2"])
        _bullets_t(d, t, pts[:n], y + 32, lim, g, cur=cur)
    elif k == "term":
        x, y = X, g["top"] + (6 if card else 0)
        fe, fh = font(50, "en"), font(58, "hi")
        en, hi = slide.get("en", ""), slide.get("hi", "")
        if en and d.textlength(en + " = " + hi, font=fe) > Wd: fe, fh = font(40, "en"), font(48, "hi")
        if en:
            d.text((x, y + 4), en, font=fe, fill=t["sub"] if card else LBLUE if t["key"] == "classic" else t["head"])
            x += d.textlength(en, font=fe) + 16
            d.text((x, y + 4), "=", font=fe, fill=t["hl"]); x += d.textlength("=", font=fe) + 16
        d.text((x, y - 6), hi or slide.get("heading", ""), font=fh, fill=t["head"] if card else t["hl"])
        yl = y + 84
        d.line((X, yl, X + Wd, yl), fill=t["rule"], width=3)
        _bullets_t(d, t, pts[:n], yl + 14, lim, g, cur=cur)
        if card and not tip_text: tip_text = f"{en} = {hi}" if en else hi
    elif k in ("mcq", "mcq_q", "mcq_a"):
        opts = (slide.get("options") or [])[:4]
        L = slide.get("answer_letter", "")
        ai = "ABCD".find(L) if L else -1
        ans = L if rv.get("ans") else ""
        ex = [item(e)[0] for e in slide.get("explain", [])]
        if ans and 0 <= ai < len(opts) and (ex or rem_t) and (card or t["key"] != "classic"):
            # चैनल शैली: अलग 'सही उत्तर' दृश्य — बड़ा उत्तर + व्याख्या, हरा ट्रिक डिब्बा
            fl = font(20, "hi", "Bold")
            d.rounded_rectangle((X - 2, g["top"], X + d.textlength("सही उत्तर", font=fl) + 30, g["top"] + 34), 10, fill=t["ans_chip"])
            d.text((X + 13, g["top"] + 1), "सही उत्तर", font=fl, fill="#ffffff")
            fa = font(46, "hi", "Bold")
            y = g["top"] + 44
            for ln in wrap(d, f"({L}) {clean_opt(opts[ai])}", fa, Wd)[:2]:
                d.text((X, y), ln, font=fa, fill=t["ans_big"]); y += 60
            d.line((X, y + 6, X + Wd, y + 6), fill=t["rule"], width=2)
            fq = font(22, "hi", "SemiBold")
            ql = wrap(d, "प्रश्न: " + slide.get("question", ""), fq, Wd)[:2]
            y += 14
            for ln in ql:
                d.text((X, y), ln, font=fq, fill=t["sub"] if t["key"] not in ("sahitya", "vigyan") else t["text"]); y += 30
            y += 10
            shown = ex[:n]
            _bullets_t(d, t, shown, y, lim, g, size=29, gap=8, cur=(len(shown) - 1 if shown and not rv.get("rem") else None))
            if card and not tip_text: tip_text, tip_ok, tip_label = f"सही उत्तर: ({L})", True, ""
        else:
            f = font(24, "hi", "Bold")
            lab = f"प्रश्न {slide.get('qno', '')}.".strip() if card else f"प्रश्न {slide.get('qno', '')}".strip()
            w = d.textlength(lab, font=f)
            top = g["top"]
            d.rounded_rectangle((X - 6, top, X + w + (30 if card else 64), top + 40), 20 if card else 10, fill=t["q_bg"])
            d.text((X + (9 if card else 27), top + 1), lab, font=f, fill=t["q_fg"])
            y = top + 48
            fq = font(34, "hi", "Bold")
            ql = wrap(d, slide.get("question", ""), fq, Wd)
            if len(ql) > 3:
                fq = font(29, "hi", "Bold"); ql = wrap(d, slide.get("question", ""), fq, Wd)
            for ln in ql[:3]:
                d.text((X - 4, y), ln, font=fq, fill=t["text"]); y += 46 if fq.size >= font(34, "hi", "Bold").size else 40
            y += 10
            shown = rv.get("o", 4)
            curo = (shown - 1) if (not ans and 0 < shown <= len(opts)) else -1
            if card:
                rh = 56 if len(ql) <= 2 else 50
                for i, o in enumerate(opts[:shown]):
                    Lt = "ABCD"[i]
                    by = y + i * (rh + 12)
                    ok, dim, hot = Lt == ans, bool(ans) and Lt != ans, i == curo
                    fill = t["ok_bg"] if ok else t["dim_bg"] if dim else t["cur_bg"] if hot else t["opt_bg"]
                    line = t["ok_line"] if ok else t["dim_line"] if dim else t["cur_line"] if hot else t["opt_line"]
                    d.rounded_rectangle((X - 4, by, X + Wd, by + rh), 10, fill=fill, outline=line, width=3 if (ok or hot) else 2)
                    _letter(d, X + 26, by + rh / 2, Lt, t["let_bg"] if not dim else t["dim_line"], t["let_fg"])
                    fo, tt = _fit(d, clean_opt(o), 29, Wd - 110)
                    col = t["ok_txt"] if ok else t["dim_txt"] if dim else t["cur_txt"] if hot else t["opt_txt"]
                    d.text((X + 56, by + rh / 2 - fo.size / S * 0.72), tt, font=fo, fill=col)
                    if hot and t.get("hl_wave", True):
                        _wave(d, X + 56, X + 56 + d.textlength(tt, font=fo), by + rh - 7, t["wave"])
                    if ok: d.line([(X + Wd - 48, by + rh / 2), (X + Wd - 36, by + rh / 2 + 12), (X + Wd - 16, by + rh / 2 - 14)], fill="#ffffff", width=5)
                y += (rh + 12) * len(opts) + 6
                if not tip_text:
                    tip_text, tip_ok = (f"सही उत्तर: ({L})", True) if ans else ("सोचिए… सही उत्तर क्या है?", False)
            else:
                fo0 = 29
                fz = font(25, "hi", "SemiBold")
                if any(d.textlength(clean_opt(o), font=fz) > 270 for o in opts):     # लंबे विकल्प: एक के नीचे एक
                    for i, o in enumerate(opts[:shown]):
                        Lt = "ABCD"[i]
                        by = y + i * 54
                        ok, dim, hot = Lt == ans, bool(ans) and Lt != ans, i == curo
                        fill = t["ok_bg"] if ok else t["dim_bg"] if dim else t["cur_bg"] if hot else t["opt_bg"]
                        line = t["ok_line"] if ok else t["dim_line"] if dim else t["cur_line"] if hot else t["opt_line"]
                        d.rounded_rectangle((X - 8, by, X + Wd + 8, by + 46), 10, fill=fill, outline=line, width=3 if (ok or hot) else 2)
                        _letter(d, X + 18, by + 23, Lt, t["let_bg"] if not dim else t["dim_line"], t["let_fg"])
                        fo, tt = _fit(d, clean_opt(o), 26, Wd - 90)
                        col = t["ok_txt"] if ok else t["dim_txt"] if dim else t["cur_txt"] if hot else t["opt_txt"]
                        d.text((X + 46, by + 23 - fo.size / S * 0.72), tt, font=fo, fill=col)
                        if ok: d.line([(X + Wd - 34, by + 24), (X + Wd - 24, by + 34), (X + Wd - 6, by + 10)], fill="#ffffff", width=5)
                    y += 54 * len(opts) + 8
                    opts_done = True
                else:
                    opts_done = False
                for i, o in enumerate([] if opts_done else opts[:shown]):
                    Lt = "ABCD"[i]
                    bx, by = X - 8 + (i % 2) * 362, y + (i // 2) * 74
                    ok, dim, hot = Lt == ans, bool(ans) and Lt != ans, i == curo
                    fill = t["ok_bg"] if ok else t["dim_bg"] if dim else t["cur_bg"] if hot else t["opt_bg"]
                    line = t["ok_line"] if ok else t["dim_line"] if dim else t["cur_line"] if hot else t["opt_line"]
                    d.rounded_rectangle((bx, by, bx + 345, by + 60), 10, fill=fill, outline=line, width=3 if (ok or hot) else 2)
                    _letter(d, bx + 30, by + 30, Lt, t["let_bg"] if not dim else t["dim_line"], t["let_fg"])
                    fo, tt = _fit(d, clean_opt(o), fo0, 250 if ok else 272)
                    col = t["ok_txt"] if ok else t["dim_txt"] if dim else t["cur_txt"] if hot else t["opt_txt"]
                    d.text((bx + 58, by + 30 - fo.size / S * 0.72), tt, font=fo, fill=col)
                    if ok: d.line([(bx + 300, by + 32), (bx + 312, by + 44), (bx + 332, by + 16)], fill="#ffffff", width=5)
                if not opts_done: y += 74 * ((len(opts) + 1) // 2) + 14
                if rv.get("ans"):
                    shown_ex = ex[:n]
                    _bullets_t(d, t, shown_ex, y, lim, g, size=28, gap=8,
                               cur=(len(shown_ex) - 1 if shown_ex and not rv.get("rem") else None))
    elif k == "qa":
        fq = font(32, "hi", "Bold")
        ql = wrap(d, slide.get("question", slide.get("heading", "")), fq, Wd - 40)[:3]
        bh = 46 + 44 * len(ql)
        top = g["top"]
        d.rounded_rectangle((X - 8, top, X + Wd, top + bh), 14, fill=t["opt_bg"], outline=t["dot"], width=3)
        d.text((X + 10, top), "प्रश्न :", font=font(28, "hi", "Bold"), fill=t["hl"] if card else t["head"])
        y = top + 38
        for ln in ql:
            d.text((X + 10, y), ln, font=fq, fill=t["opt_txt"]); y += 44
        y = top + bh + 6
        if n >= 0:
            d.text((X - 4, y), "उत्तर :", font=font(30, "hi", "Bold"), fill=t["ok_bg"] if t["key"] in ("sahitya", "vigyan") else LBLUE if t["key"] == "classic" else t["hl"])
            _bullets_t(d, t, pts[:n], y + 46, lim, g, size=29, gap=8, cur=cur)
        if card and not tip_text: tip_text = slide.get("part", "") or "उत्तर ध्यान से लिखें"
    else:
        fh = font(48, "hi")
        y = g["top"]
        for ln in wrap(d, slide.get("heading", ""), fh, Wd)[:2]:
            d.text((X, y), ln, font=fh, fill=t["head"] if card else t["hl"]); y += 60
        d.line((X, y + 8, X + Wd, y + 8), fill=t["rule"], width=3)
        _bullets_t(d, t, pts[:n], y + 24, lim, g, cur=cur)
        if card and not tip_text: tip_text = (slide.get("tip") or slide.get("heading", ""))[:60]
    if card: _tip(d, t, tip_text, tip_ok, tip_label)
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




def _mask(t):
    """तस्वीर का आकार-मास्क (L): card = गोल कोने, ring = धुंधले किनारों वाला गोला। (q, mask)"""
    if t["layout"] == "card":
        q = P(CARD[2]); m = Image.new("L", (q, q), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, q - 1, q - 1), P(14), fill=255)
        return q, m
    if t["layout"] == "split":                       # बाएँ 30% पारदर्शी → 62% तक पूरी तस्वीर (पाठ कभी नहीं ढकता)
        q = P(SPLIT[2])
        g = Image.linear_gradient("L").rotate(90).resize((q, q))
        m = g.point(lambda v: 0 if v < 77 else min(255, int((v - 77) * 255 / 81)))
        top = Image.linear_gradient("L").resize((q, q)).point(lambda v: min(255, v * 8))   # ऊपर हल्का घुलना
        return q, ImageChops.multiply(m, top)
    q = P(PIC); m = Image.new("L", (q, q), 0)
    ImageDraw.Draw(m).ellipse((P(18), P(18), q - P(18), q - P(18)), fill=255)
    return q, m.filter(ImageFilter.GaussianBlur(P(14)))


def _square(src):
    p = Image.open(src).convert("RGB")
    s = min(p.size)
    return p.crop(((p.width - s) // 2, (p.height - s) // 2, (p.width + s) // 2, (p.height + s) // 2))


def ring_pic(src, out, theme=None):
    """ring थीम: तस्वीर गोल, किनारे धुंधले (घेरे में तैरती)। card थीम: गोल कोनों वाला चौकोर कार्ड।
    साथ में Ken Burns के लिए out[:-4]+'_kb.jpg' (2x बड़ी वर्ग तस्वीर) भी बनती है (PIC_ANIM=0 पर नहीं)।"""
    t = _st.get(theme) if isinstance(theme, str) or theme is None else theme
    q, m = _mask(t)
    sq = _square(src)
    p = sq.resize((q, q), Image.LANCZOS).convert("RGBA")
    p.putalpha(m)
    p.save(out)
    if PIC_ANIM:
        try: sq.resize((2 * q, 2 * q), Image.LANCZOS).save(out[:-4] + "_kb.jpg", quality=93)
        except Exception as e: print("kb src err", e)
    return out


# ---- दाएँ तस्वीर का धीमा Ken Burns (ज़ूम/पैन) — सिर्फ़ तस्वीर के अंदर, पाठ कभी नहीं हिलता ----
PIC_ANIM = os.environ.get("PIC_ANIM", "1") != "0"
KB_ZOOM = float(os.environ.get("KB_ZOOM", "0.12"))     # कुल ज़ूम (12%) एक दृश्य में
KB_FADE = 0.5


def kb_mask(theme, wd):
    t = _st.get(theme) if isinstance(theme, str) or theme is None else theme
    pth = os.path.join(wd, f"kbmask_{t['key']}_{RES}.png")
    if not os.path.exists(pth): _mask(t)[1].save(pth)
    return pth


def kb_expr(ts, T, idx, A=None, fps=None):
    """zoompan के z/x/y (हर फ़्रेम): p = दृश्य में प्रगति 0→1 (कई कदम-क्लिप में लगातार: ts = दृश्य में पहले बीता समय)।
    idx से 4 चालें: बीच में ज़ूम-इन, ज़ूम-आउट, बाएँ→दाएँ पैन, ऊपर की ओर ज़ूम-इन।"""
    A = KB_ZOOM if A is None else A
    fps = fps or FPS
    T = max(0.5, float(T))
    pr = f"min(1,max(0,({ts:.3f}+on/{fps})/{T:.3f}))"
    e = f"({pr}*{pr}*(3-2*{pr}))"                       # smoothstep: धीरे शुरू, धीरे रुके
    m = idx % 4
    if m == 0: z, x, y = f"1+{A}*{e}", "(iw-iw/zoom)/2", "(ih-ih/zoom)/2"
    elif m == 1: z, x, y = f"1+{A}*(1-{e})", "(iw-iw/zoom)/2", "(ih-ih/zoom)/2"
    elif m == 2: z, x, y = f"{1 + A:.3f}", f"(iw-iw/zoom)*{e}", "(ih-ih/zoom)/2"
    else: z, x, y = f"1+{A}*{e}", "(iw-iw/zoom)/2", "(ih-ih/zoom)*0.3"
    return z, x, y


def kb_filter(src_idx, mask_idx, q, ts, T, idx, fade, out="p", fps=None):
    """[src] (2q वर्ग) → zoompan → q×q, मास्क से आकार, चाहें तो धीरे उभरना (fade)। RGBA लेबल [out]।"""
    fps = fps or FPS
    z, x, y = kb_expr(ts, T, idx, fps=fps)
    f = (f"[{src_idx}:v]zoompan=z='{z}':x='{x}':y='{y}':d=1:s={q}x{q}:fps={fps},format=rgb24[kz];"
         f"[{mask_idx}:v]format=gray,scale={q}:{q}[km];[kz][km]alphamerge,format=rgba")
    if fade: f += f",fade=t=in:st=0:d={KB_FADE}:alpha=1"
    return f + f"[{out}]"


_strip = {}


def ticker_assets(wd):
    if wd in _strip: return _strip[wd]
    t = _st.get(_WD_THEME.get(wd))
    f = font(28, "hi", "Bold")
    txt = "   •   ".join(TICKER) + "   •   "
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    L = int(tmp.textlength(txt, font=f))            # असली पिक्सेल
    bh = OH - P(BAR_Y)
    s = Image.new("RGBA", (L * 2 + 10, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(s)
    d.text((0, P(2)), txt, font=f, fill=t["tick_txt"]); d.text((L, P(2)), txt, font=f, fill=t["tick_txt"])
    sp = f"{wd}/ticker.png"; s.save(sp)
    b = Image.new("RGBA", (P(262), bh), (0, 0, 0, 0))
    d = _SD(b)
    d.polygon([(0, 0), (238, 0), (262, H - BAR_Y), (0, H - BAR_Y)], fill=t["block"])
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
    d.text((58, -4), "ऐप डाउनलोड करें", font=font(25, "hi", "Bold"), fill=t["block_txt"])
    d.text((58, 22), "लिंक डिस्क्रिप्शन में", font=font(17, "hi", "SemiBold"), fill=t["block_txt"])
    bp = f"{wd}/tblock.png"; b.save(bp)
    _strip[wd] = (sp, bp, L)
    return _strip[wd]


def compose_frame(base, pic_png, theme, out, wd=None):
    """वीडियो का एक स्थिर फ़्रेम (स्लाइड + तस्वीर + नीचे की पट्टी) — झलक/जाँच के लिए।"""
    import tempfile
    t = _st.get(theme)
    wd = wd or tempfile.mkdtemp(prefix="cf_")
    set_wd_theme(wd, t["key"])
    sp, bp, L = ticker_assets(wd)
    img = Image.open(base).convert("RGBA")
    if pic_png and os.path.exists(pic_png):
        x, y, _s, _f = pic_pos(t)
        img.alpha_composite(Image.open(pic_png).convert("RGBA"), (P(x), P(y)))
    tk = Image.open(sp).convert("RGBA")
    img.alpha_composite(tk.crop((0, 0, min(tk.width, OW - P(262)), tk.height)), (P(262), P(BAR_Y)))
    img.alpha_composite(Image.open(bp).convert("RGBA"), (0, P(BAR_Y)))
    img.convert("RGB").save(out)
    return out


def seg_clip(base, dl, pic_png, audio, out, t0, wd, dur, first=False, last=False, with_audio=True, kb=None):
    """एक कदम: पिछली अवस्था + नया हिस्सा (धीरे उभरकर, थोड़ा नीचे से ऊपर) + तस्वीर + चलती पट्टी + आवाज़।
    with_audio=False: सिर्फ़ वीडियो (लंबे वीडियो में आवाज़ अंत में एक साथ जुड़ती है, ताकि sync न बिगड़े)।
    kb = {'src': 2x वर्ग jpg, 'mask': png, 'ts': दृश्य में बीता समय, 'T': दृश्य की लंबाई, 'idx': चाल, 'fade': bool}
    → तस्वीर के अंदर Ken Burns (धीमा ज़ूम/पैन) + दृश्य की शुरुआत में धीरे उभरना; न हो तो पहले जैसी स्थिर तस्वीर।"""
    sp, bp, L = ticker_assets(wd)
    x_, y_, _s, floaty = pic_pos(_st.get(_WD_THEME.get(wd)))
    px, py = P(x_), P(y_)
    amp = 7 if floaty else 0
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
    if kb and PIC_ANIM and os.path.exists(kb.get("src", "")) and os.path.exists(kb.get("mask", "")):
        i1 = ins.index(pic_png)                       # तस्वीर-इनपुट: स्थिर PNG की जगह 2x वर्ग फ़ोटो, 25 fps पर
        ins[i1 - 5:i1 + 1] = ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.2f}", "-i", kb["src"]]
        mi = 5 + (1 if dl else 0)
        ins += ["-loop", "1", "-t", f"{dur:.2f}", "-i", kb["mask"]]
        q = P(pic_pos(_st.get(_WD_THEME.get(wd)))[2])
        fc += kb_filter(1, mi, q, kb.get("ts", 0), kb.get("T", dur), kb.get("idx", 0), kb.get("fade", first)) + ";"
    else:
        fc += f"[1:v]format=rgba{',fade=t=in:st=0:d=0.5:alpha=1' if first else ''}[p];"
    fc += f"{cur}[p]overlay=x={px}:y='{py}+{amp * S:.1f}*sin(2*PI*({t0:.2f}+t)/4)':eval=frame:shortest=1[a];"
    fc += f"[a][2:v]overlay=x='{tx}-mod(({t0:.2f}+t)*{sp_:.1f},{L})':y={by}[b];"
    fades = ",fade=t=in:st=0:d=0.3" if first else ""
    if last: fades += f",fade=t=out:st={max(0, dur - 0.3):.2f}:d=0.3"
    fc += f"[b][3:v]overlay=0:{by},format=yuv420p{fades}[v]"
    aud = (["-map", "4:a", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "1", "-af", "apad"]
           if with_audio else ["-an"])
    tune = [] if "zoompan" in fc else ["-tune", "stillimage"]     # चलती तस्वीर पर stillimage-tune नहीं
    run(["ffmpeg", "-y", *ins, "-filter_complex", fc, "-map", "[v]", "-c:v", "libx264",
         "-preset", "veryfast", *tune, "-crf", CRF, "-r", str(FPS), *aud,
         "-t", f"{dur:.3f}", out])
    return out


def clip(bg, pic_png, audio, out, t0, wd, dur):
    """bg + तस्वीर + चलती पट्टी (पिछली स्लाइड से लगातार) + आवाज़।"""
    sp, bp, L = ticker_assets(wd)
    x_, y_, _s, floaty = pic_pos(_st.get(_WD_THEME.get(wd)))
    px, py = P(x_), P(y_)
    by = P(BAR_Y)
    fc = (f"[1:v]format=rgba,fade=t=in:st=0:d=0.5:alpha=1[p];"
          f"[0:v][p]overlay=x={px}:y='{py}+{(7 if floaty else 0) * S:.1f}*sin(2*PI*t/4)':shortest=1[a];"
          f"[a][2:v]overlay=x='{P(262)}-mod(({t0:.2f}+t)*{110 * S:.1f},{L})':y={by}[b];"
          f"[b][3:v]overlay=0:{by},format=yuv420p,fade=t=in:st=0:d=0.25[v]")
    run(["ffmpeg", "-y", "-loop", "1", "-t", f"{dur:.2f}", "-i", bg, "-loop", "1", "-t", f"{dur:.2f}", "-i", pic_png,
         "-loop", "1", "-t", f"{dur:.2f}", "-i", sp, "-loop", "1", "-t", f"{dur:.2f}", "-i", bp, "-i", audio,
         "-filter_complex", fc, "-map", "[v]", "-map", "4:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", CRF,
         "-r", "25", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-af", "apad", "-t", f"{dur:.2f}", out])
    return out
