"""फ़ॉर्म के काग़ज़ात: फ़ोटो/हस्ताक्षर को सही px + KB में बदलना, फ़ोटो से PDF, PDF छोटा करना, PDF जोड़ना।
सिर्फ़ Pillow + poppler-utils (pdftoppm, pdfunite) + ghostscript (हो तो) — कोई नया pip पैकेज नहीं।"""
import io, os, re, shutil, subprocess, tempfile
from PIL import Image, ImageOps, ImageFilter

# आम आकार — हर साल notice बदल सकता है, इसलिए जवाब में हमेशा "notice में जाँचें" लिखा जाता है।
PRESETS = {
    ("photo", "ssc"): {"min_kb": 20, "max_kb": 50, "w": 276, "h": 354, "note": "SSC: 3.5×4.5 cm, 20–50 KB (नए SSC फ़ॉर्म में फ़ोटो अक्सर webcam से live ली जाती है)"},
    ("sign", "ssc"): {"min_kb": 10, "max_kb": 20, "w": 300, "h": 100, "note": "SSC हस्ताक्षर: लगभग 6×2 cm, 10–20 KB"},
    ("photo", "bpsc"): {"min_kb": 20, "max_kb": 50, "w": 276, "h": 354, "note": "BPSC: 3.5×4.5 cm, 20–50 KB (नए फ़ॉर्म में फ़ोटो webcam से भी ली जाती है)"},
    ("sign", "bpsc"): {"min_kb": 5, "max_kb": 15, "w": 220, "h": 100, "note": "BPSC हस्ताक्षर: 220×100 px, 15 KB तक"},
    ("photo", "ibps"): {"min_kb": 20, "max_kb": 50, "w": 200, "h": 230, "note": "IBPS/SBI बैंक: 200×230 px, 20–50 KB"},
    ("sign", "ibps"): {"min_kb": 10, "max_kb": 20, "w": 140, "h": 60, "note": "IBPS/SBI बैंक: 140×60 px, 10–20 KB"},
}
CHECK_NOTICE = "⚠️ ये आम आकार हैं — फ़ॉर्म के notice/अपलोड पेज पर लिखा सही आकार ज़रूर मिलाइए।"

PHOTO_WORDS = r"(?:फ़ोटो|फोटो|photo|foto|तस्वीर)"
SIGN_WORDS = r"(?:signature|sign|साइन|हस्ताक्षर|सिग्नेचर|दस्तख़त|दस्तखत)"
DOC_CMD = re.compile(rf"^/?\s*(?P<kind>{PHOTO_WORDS}|{SIGN_WORDS})(?=\s|$)\s*(?P<rest>.*)$", re.I | re.S)


def parse_doc_command(text):
    """'फ़ोटो 20-50kb 200x230' / 'signature 10-20kb 140x60' / 'photo ssc' → spec dict, वरना None।
    बिना KB/px/preset वाला अकेला 'फ़ोटो' None देता है (ताकि आम बातचीत न टूटे)।"""
    m = DOC_CMD.match((text or "").strip())
    if not m: return None
    kind = "sign" if re.match(SIGN_WORDS, m.group("kind"), re.I) else "photo"
    rest = m.group("rest").lower().replace("×", "x").replace("*", "x")
    spec = {"kind": kind, "min_kb": None, "max_kb": None, "w": None, "h": None, "note": "",
            "mode": "pad" if kind == "sign" else "crop"}
    hit = False
    for (k, name), p in PRESETS.items():
        if k == kind and re.search(rf"\b{name}\b", rest):
            spec.update(p); hit = True
    kb = re.search(r"(\d+(?:\.\d+)?)\s*(?:-|–|से|to)\s*(\d+(?:\.\d+)?)\s*(?:kb|केबी)", rest)
    if kb:
        spec["min_kb"], spec["max_kb"] = float(kb.group(1)), float(kb.group(2)); hit = True
    else:
        kb1 = re.search(r"(?:max|तक|अधिकतम)?\s*(\d+(?:\.\d+)?)\s*(?:kb|केबी)", rest)
        if kb1: spec["min_kb"], spec["max_kb"] = 0, float(kb1.group(1)); hit = True
    px = re.search(r"(\d{2,4})\s*x\s*(\d{2,4})(?!\s*(?:kb|cm))", rest)
    if px:
        spec["w"], spec["h"] = int(px.group(1)), int(px.group(2)); hit = True
    if re.search(r"white|सफ़ेद|सफेद|pad|fit|पूरा", rest): spec["mode"] = "pad"
    if re.search(r"crop|काटो|काट", rest): spec["mode"] = "crop"
    if spec["min_kb"] is not None and spec["min_kb"] > spec["max_kb"]:
        spec["min_kb"], spec["max_kb"] = spec["max_kb"], spec["min_kb"]
    return spec if hit else None


def _open_rgb(path):
    im = Image.open(path)
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, "white"); bg.paste(im, mask=im.split()[-1]); return bg
    return im.convert("RGB")


def fit_image(im, w, h, mode="crop"):
    """crop: अनुपात रखकर काटो (फ़ोटो में ऊपर का हिस्सा/चेहरा बचे)। pad: पूरा रखो, बाकी सफ़ेद।"""
    if mode == "crop":
        return ImageOps.fit(im, (w, h), Image.LANCZOS, centering=(0.5, 0.35))
    im = ImageOps.contain(im, (w, h), Image.LANCZOS)
    bg = Image.new("RGB", (w, h), "white"); bg.paste(im, ((w - im.width) // 2, (h - im.height) // 2))
    return bg


def _jpeg(im, q, sub=2):
    b = io.BytesIO(); im.save(b, "JPEG", quality=q, optimize=True, subsampling=sub); return b.getvalue()


def _pad_jpeg(data, need):
    """JPEG में COM (comment) segment जोड़कर फ़ाइल बड़ी करो — तस्वीर वैसी ही रहती है, फ़ाइल सही JPEG रहती है।"""
    seg, left = b"", need
    while left > 0:
        n = min(65533, max(0, left - 4))
        seg += b"\xff\xfe" + (n + 2).to_bytes(2, "big") + b" " * n
        left -= n + 4
    return data[:2] + seg + data[2:]


def to_target(im, min_kb, max_kb, fixed_px=True):
    """quality की binary search: max_kb से नीचे सबसे अच्छी quality। min से छोटी हो तो quality/4:4:4 बढ़ाओ, फिर padding।"""
    lo_b, hi_b = (min_kb or 0) * 1024, max_kb * 1024
    note = ""
    for _ in range(12):
        lo, hi, best = 5, 95, None
        while lo <= hi:
            mid = (lo + hi) // 2; d = _jpeg(im, mid)
            if len(d) <= hi_b: best, lo = d, mid + 1
            else: hi = mid - 1
        if best is not None: break
        if fixed_px: return _jpeg(im, 5), "⚠️ इस px में सबसे कम quality पर भी फ़ाइल बड़ी है"
        im = im.resize((max(20, int(im.width * .85)), max(20, int(im.height * .85))), Image.LANCZOS)
    data = best
    if len(data) < lo_b:
        for q in (96, 98, 100):
            d = _jpeg(im, q, sub=0)
            if len(d) <= hi_b and len(d) > len(data): data = d
        if len(data) < lo_b:
            data = _pad_jpeg(data, int(lo_b - len(data) + 300)); note = "(तस्वीर छोटी थी, इसलिए फ़ाइल को min KB तक भरा गया)"
    return data, note


def make_form_image(src, spec, out_dir="/tmp"):
    """फ़ोटो/हस्ताक्षर तैयार करो। लौटाता है (path, info dict)।"""
    im = _open_rgb(src)
    kind = spec.get("kind", "photo")
    if kind == "sign":   # हस्ताक्षर: काग़ज़ सफ़ेद, स्याही गहरी
        im = ImageOps.autocontrast(im, cutoff=1)
    w, h = spec.get("w"), spec.get("h")
    fixed = bool(w and h)
    if fixed:
        im = fit_image(im, w, h, spec.get("mode") or ("pad" if kind == "sign" else "crop"))
    elif max(im.size) > 1200:
        im = ImageOps.contain(im, (1200, 1200), Image.LANCZOS)
    max_kb = spec.get("max_kb") or (50 if kind == "photo" else 20)
    data, note = to_target(im, spec.get("min_kb") or 0, max_kb, fixed_px=fixed)
    kb = len(data) / 1024
    name = f"{'photo' if kind == 'photo' else 'signature'}_{im.width}x{im.height}_{kb:.0f}kb.jpg"
    path = os.path.join(out_dir, name)
    with open(path, "wb") as f: f.write(data)
    ok = kb <= max_kb + 0.01 and kb >= (spec.get("min_kb") or 0) - 0.01
    return path, {"w": im.width, "h": im.height, "kb": round(kb, 1), "ok": ok, "note": note,
                  "min_kb": spec.get("min_kb") or 0, "max_kb": max_kb}


def caption(info, spec):
    rng = f"{info['min_kb']:g}–{info['max_kb']:g} KB" if info["min_kb"] else f"{info['max_kb']:g} KB तक"
    c = f"{'✅' if info['ok'] else '⚠️'} {info['w']}×{info['h']} px · {info['kb']} KB (माँग: {rng}) · JPG"
    if info.get("note"): c += "\n" + info["note"]
    if spec.get("note"): c += "\n📋 " + spec["note"]
    if spec.get("note") or not spec.get("w"): c += "\n" + CHECK_NOTICE
    return c


# ---------------- PDF ----------------
A4 = (1240, 1754)   # 150 dpi


def clean_scan(im):
    """हल्की सफ़ाई: रंग हटाओ, contrast, काग़ज़ सफ़ेद, अक्षर साफ़।"""
    g = ImageOps.autocontrast(ImageOps.grayscale(im), cutoff=2)
    g = g.point(lambda v: 255 if v > 200 else v)
    return g.filter(ImageFilter.SHARPEN).convert("RGB")


def images_to_pdf(paths, out, clean=False):
    """हर फ़ोटो एक A4 पेज (चौड़ी फ़ोटो → A4 आड़ा पेज), EXIF से सही दिशा, 150 dpi।"""
    pages = []
    for p in paths:
        im = _open_rgb(p)
        if clean: im = clean_scan(im)
        size = A4 if im.height >= im.width else (A4[1], A4[0])
        margin = 40
        im = ImageOps.contain(im, (size[0] - 2 * margin, size[1] - 2 * margin), Image.LANCZOS)
        pg = Image.new("RGB", size, "white"); pg.paste(im, ((size[0] - im.width) // 2, (size[1] - im.height) // 2))
        # JPEG में दबाकर रखो ताकि PDF हल्का हो
        pages.append(Image.open(io.BytesIO(_jpeg(pg, 80))))
    if not pages: raise ValueError("कोई फ़ोटो नहीं मिली")
    pages[0].save(out, "PDF", resolution=150, save_all=True, append_images=pages[1:])
    return out


def _gs(src, out, preset):
    if not shutil.which("gs"): return False
    r = subprocess.run(["gs", "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.4",
                        f"-dPDFSETTINGS=/{preset}", f"-sOutputFile={out}", src], capture_output=True, timeout=300)
    return r.returncode == 0 and os.path.exists(out) and os.path.getsize(out) > 0


def _rerender(src, out, dpi, q, gray=False):
    """हर पेज को तस्वीर बनाकर दोबारा PDF (text select नहीं होगा, पर फ़ाइल बहुत छोटी)।"""
    d = tempfile.mkdtemp()
    subprocess.run(["pdftoppm", "-r", str(dpi), "-jpeg", "-jpegopt", "quality=95"] + (["-gray"] if gray else []) +
                   [src, os.path.join(d, "p")], check=True, capture_output=True, timeout=300)
    files = sorted(f for f in os.listdir(d) if f.endswith(".jpg"))
    pages = []
    for f in files:
        im = Image.open(os.path.join(d, f)).convert("L" if gray else "RGB")
        pages.append(Image.open(io.BytesIO(_jpeg(im, q))))
    pages[0].save(out, "PDF", resolution=dpi, save_all=True, append_images=pages[1:])
    shutil.rmtree(d, ignore_errors=True)
    return out


def compress_pdf(src, out, target_kb):
    """target_kb से नीचे लाओ। पहले ghostscript (text बचता है), फिर पेज दोबारा render (dpi/quality घटाकर)।
    लौटाता है (path, kb, method, ok)।"""
    target = target_kb * 1024
    if os.path.getsize(src) <= target:
        shutil.copy(src, out); return out, round(os.path.getsize(out) / 1024, 1), "पहले से छोटी थी", True
    tmp = out + ".try.pdf"
    best = None   # (size, path, method)
    for preset in ("ebook", "screen"):
        if _gs(src, tmp, preset):
            s = os.path.getsize(tmp)
            if best is None or s < best[0]:
                shutil.copy(tmp, out + f".{preset}.pdf"); best = (s, out + f".{preset}.pdf", f"ghostscript {preset}")
            if s <= target: break
    if best is None or best[0] > target:
        for dpi, q, gray in ((150, 70, False), (120, 60, False), (100, 50, False), (90, 40, False),
                             (80, 35, True), (72, 25, True), (60, 20, True)):
            try: _rerender(src, tmp, dpi, q, gray)
            except Exception as e:
                print("rerender fail", e); break
            s = os.path.getsize(tmp)
            if best is None or s < best[0]:
                shutil.copy(tmp, out + ".rr.pdf"); best = (s, out + ".rr.pdf", f"पेज दोबारा बनाए ({dpi} dpi{', काला-सफ़ेद' if gray else ''})")
            if s <= target: break
    if best is None: raise RuntimeError("PDF छोटा नहीं हो सका")
    shutil.move(best[1], out)
    for ext in (".ebook.pdf", ".screen.pdf", ".rr.pdf", ".try.pdf"):
        try: os.remove(out + ext)
        except OSError: pass
    kb = os.path.getsize(out) / 1024
    return out, round(kb, 1), best[2], kb <= target_kb


def merge_pdfs(paths, out):
    if len(paths) < 2: raise ValueError("जोड़ने के लिए कम से कम 2 PDF चाहिए")
    if shutil.which("pdfunite"):
        r = subprocess.run(["pdfunite"] + list(paths) + [out], capture_output=True, timeout=300)
        if r.returncode == 0: return out
    if shutil.which("gs"):
        subprocess.run(["gs", "-q", "-dNOPAUSE", "-dBATCH", "-sDEVICE=pdfwrite", f"-sOutputFile={out}"] + list(paths),
                       check=True, capture_output=True, timeout=300)
        return out
    raise RuntimeError("pdfunite/ghostscript नहीं मिला")


def parse_kb(text, default=None):
    m = re.search(r"(\d+(?:\.\d+)?)\s*(kb|केबी|mb|एमबी)", (text or "").lower())
    if not m: return default
    v = float(m.group(1))
    return v * 1024 if m.group(2) in ("mb", "एमबी") else v
