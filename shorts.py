"""YouTube Shorts (9:16, लगभग 60 सेकंड): हुक + 3 MCQ (प्रश्न, विकल्प, सीधे सही उत्तर — उलटी गिनती नहीं) + सब्सक्राइब।
वही अकादमी-स्लाइड वीडियो बनता है, फिर खड़े फ़्रेम (1080x1920) में: ऊपर शीर्षक पट्टी, बीच में स्लाइड, नीचे सब्सक्राइब पट्टी।"""
import json, os, re
from PIL import Image, ImageDraw
import media, thumb, academy

SW, SH = 1080, 1920


def script(ai, topic):
    p = (f"हिंदी YouTube Shorts के लिए '{topic}' पर परीक्षा-उपयोगी सामग्री। JSON दो: "
         '{"topic_en": "topic in English, 2-5 words", "title": "छोटा आकर्षक शीर्षक (25 अक्षर तक)", "hook": "पहली पंक्ति जो दर्शक को रोके (जैसे: 90% छात्र ये गलत करते हैं!)", '
         '"mcqs": [{"question": "", "options": ["", "", "", ""], "answer_letter": "A/B/C/D", "explain": ["एक पंक्ति व्याख्या"], "image_prompt": "English, 3-8 words: one concrete thing showing THIS question\'s subject, must not give away the answer"}]} '
         "ठीक 3 MCQ, तथ्य बिल्कुल सही, विकल्प छोटे।")
    d = ai(p, as_json=True)
    d = json.loads(d) if isinstance(d, str) else d
    title = d.get("title") or topic
    sl = [{"kind": "bullets", "part": "Shorts", "heading": d.get("hook") or title,
           "points": [f"{topic} : 3 सवाल", "जवाब कमेंट में लिखिए"], "narration": f"{d.get('hook','')} {topic} पर तीन सवाल। कितने सही कर पाएँगे?",
           "image_prompt": f"{d.get('topic_en') or 'Indian history book'}, symbolic illustration, no text"}]
    for i, m in enumerate(d.get("mcqs", [])[:3], 1):
        sl.append(media._shape("mcq", m, i)); sl[-1]["part"] = "Shorts"; sl[-1]["no_countdown"] = True
    sl.append({"kind": "bullets", "part": "Shorts", "heading": "कितने सही हुए?", "points": ["कमेंट में स्कोर बताइए", "रोज़ ऐसे सवालों के लिए सब्सक्राइब करें"],
               "narration": "कितने सही हुए? कमेंट में बताइए, और रोज़ ऐसे सवालों के लिए सब्सक्राइब कीजिए।",
               "image_prompt": "Happy Indian students giving thumbs up, illustration, no text"})
    return {"title": title, "chapter_label": title[:30], "part": "Shorts", "slides": sl}


def _band(text, out, top=True):
    img = Image.new("RGBA", (SW, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if top:
        d.rounded_rectangle((40, 60, SW - 40, 250), 30, fill="#c62828", outline="#ffd54f", width=6)
        f = thumb.fit(d, text, "hi", SW - 140, 96, 48)
        thumb.ctext(img, SW // 2, 95, text, f, "#ffeb3b", stroke=4, stroke_fill="#3e0000")
    else:
        d.rounded_rectangle((120, 60, SW - 120, 220), 80, fill="#ffd600")
        f = thumb.fit(d, text, "hi", SW - 300, 80, 40)
        thumb.ctext(img, SW // 2, 85, text, f, "#b71c1c")
    img.save(out); return out


def vertical(src, title, out, wd):
    top = _band(title, f"{wd}/top.png", True)
    bot = _band("🔔 सब्सक्राइब करें".replace("🔔 ", ""), f"{wd}/bot.png", False)
    fc = (f"[0:v]scale={SW}:{SH}:force_original_aspect_ratio=increase,crop={SW}:{SH},boxblur=25:2,eq=brightness=-0.25[bg];"
          f"[0:v]scale={SW}:-2[fg];[bg][fg]overlay=0:(H-h)/2[v1];[v1][1:v]overlay=0:230[v2];[v2][2:v]overlay=0:H-480,format=yuv420p[v]")
    media.run(["ffmpeg", "-y", "-i", src, "-i", top, "-i", bot, "-filter_complex", fc, "-map", "[v]", "-map", "0:a",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out])
    return out


LETTERS = ["A", "B", "C", "D"]
import random
# हर Short में अलग रूप: रंग, पट्टी, विकल्प-आकार, संरेखण बदलते हैं
THEMES = [
    {"g1": (30, 70, 215), "g2": (110, 40, 180), "band": "#ffd600", "bandt": "#1a237e", "opt": "#ffffff", "optt": "#1a237e", "ok": "#2ecc5b", "r": 36, "align": "c"},
    {"g1": (10, 25, 60), "g2": (0, 90, 110), "band": "#00e5ff", "bandt": "#002b36", "opt": "#16324f", "optt": "#ffffff", "ok": "#00c853", "r": 70, "align": "l"},
    {"g1": (120, 10, 40), "g2": (230, 80, 20), "band": "#ffffff", "bandt": "#b71c1c", "opt": "#fff3e0", "optt": "#4e1a00", "ok": "#1faa59", "r": 18, "align": "c"},
    {"g1": (5, 70, 50), "g2": (10, 30, 80), "band": "#ffca28", "bandt": "#1b3a1b", "opt": "#e8f5e9", "optt": "#0d3b23", "ok": "#2ecc5b", "r": 50, "align": "l"},
    {"g1": (40, 20, 70), "g2": (200, 30, 120), "band": "#ff4081", "bandt": "#ffffff", "opt": "#ffffff", "optt": "#311b92", "ok": "#00bfa5", "r": 75, "align": "c"},
    {"g1": (15, 15, 20), "g2": (60, 60, 70), "band": "#ffd600", "bandt": "#111111", "opt": "#2b2b33", "optt": "#ffd600", "ok": "#43a047", "r": 12, "align": "l"},
]


def _hex(c):
    c = c.lstrip("#"); return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def theme_for(key):
    """8 स्लाइड-थीम (slidethemes.py) में से एक को Shorts कार्ड के रंगों में बदलो (9:16 में भी वही थीम)।"""
    import slidethemes
    t = slidethemes.get(key)
    light = sum(_hex(t["bg"][0])) > 500                       # विज्ञान/भूगोल जैसी हल्की पृष्ठभूमि
    return {"g1": _hex(t["bg"][0]), "g2": _hex(t["bg"][1]), "band": t["block"], "bandt": t["block_txt"],
            "opt": t["opt_bg"], "optt": t["opt_txt"], "ok": t["ok_bg"], "r": 28, "align": "l",
            "txt": t["text"] if light else "#ffffff", "stroke": "#ffffff" if light else "#000000",
            "frame": t["frame"], "key": t["key"]}


def pick_theme(topic="", subject=""):
    """Shorts की थीम: यूज़र की तय थीम (/theme …) → विषय से (base न हो तो) → पुराने रंग-बिरंगे रूप में से कोई।"""
    import slidethemes
    mode = slidethemes.pref().get("mode", "auto")
    key = mode if mode in slidethemes.THEMES else slidethemes.detect(f"{subject} {topic}")
    if mode not in slidethemes.THEMES and key == slidethemes.DEFAULT: return random.choice(THEMES)
    return theme_for(key)


PIC_BOX = (SW - 60 - 340, 72, 340)          # 9:16: तस्वीर ऊपर-दाएँ (x, y, आकार) — प्रश्न/विकल्प के ऊपर, कुछ नहीं ढकता


def _pic_card(src, th, size):
    """गोल कोनों वाला तस्वीर-कार्ड, थीम के रंग की किनारी।"""
    p = Image.open(src).convert("RGB")
    s = min(p.size)
    p = p.crop(((p.width - s) // 2, (p.height - s) // 2, (p.width + s) // 2, (p.height + s) // 2)).resize((size - 16, size - 16), Image.LANCZOS)
    card_ = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(card_).rounded_rectangle((0, 0, size - 1, size - 1), 34, fill=th.get("frame", th["band"]))
    m = Image.new("L", p.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, p.width - 1, p.height - 1), 28, fill=255)
    card_.paste(p, (8, 8), m)
    return card_


def quiz_script(ai, topic):
    p = (f"हिंदी YouTube Shorts क्विज़ '{topic}' पर। JSON दो: "
         '{"subject": "विषय एक शब्द में (जैसे इतिहास, भूगोल, विज्ञान)", "title": "छोटा शीर्षक", '
         '"mcqs": [{"question": "छोटा प्रश्न (60 अक्षर तक)", "options": ["", "", "", ""], "answer_index": 0, '
         '"image_prompt": "English, 3-8 words: one concrete thing showing THIS question\'s subject, must not give away the answer"}]} '
         "ठीक 5 MCQ, तथ्य बिल्कुल सही (परीक्षा-स्तर), विकल्प छोटे (20 अक्षर तक), answer_index 0-3, सही उत्तर अलग-अलग स्थान पर। तारीख़ हिंदी में लिखो (जैसे 26 जनवरी 1950), 1950-01-26 जैसी नहीं।")
    d = ai(p, as_json=True)
    return json.loads(d) if isinstance(d, str) else d


def card(subject, n, total, q, opts, ans, out, th=None, show=4, only=None, pic=None):
    th = th or THEMES[0]
    """स्क्रीनशॉट वाला Shorts कार्ड: ग्रेडिएंट, लोगो, पीली पट्टी, प्रश्न, 4 विकल्प; ans दिया हो तो सही हरा।"""
    img = Image.new("RGB", (SW, SH)); px = img.load()
    for y in range(SH):
        k = y / SH; c = tuple(int(a + (b - a) * k) for a, b in zip(th['g1'], th['g2']))
        for x in range(SW): px[x, y] = c
    d = ImageDraw.Draw(img)
    lp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "logo.png")
    tcol, stroke = th.get("txt", "#ffffff"), th.get("stroke", "#000000")
    has_pic = False
    if pic and os.path.exists(pic):                  # प्रश्न की तस्वीर ऊपर-दाएँ; लोगो + नाम बाएँ
        try:
            x, y, s = PIC_BOX
            img.paste(pc := _pic_card(pic, th, s), (x, y), pc); has_pic = True
        except Exception as e: print("shorts pic err", e)
    cx, nw = ((60 + PIC_BOX[0] - 20) // 2, PIC_BOX[0] - 100) if has_pic else (SW // 2, SW - 200)
    if os.path.exists(lp):
        lg = Image.open(lp).convert("RGBA"); lg.thumbnail((150, 150) if has_pic else (190, 190))
        img.paste(lg, (cx - lg.width // 2, 84 if has_pic else 110), lg)
    f = thumb.fit(d, "स्मार्ट एग्ज़ाम एकेडमी", "hi", nw, 64, 34)
    if has_pic:     # दो पंक्तियाँ ताकि नाम बड़ा रहे
        for i, ln in enumerate(("स्मार्ट एग्ज़ाम", "एकेडमी")):
            f2 = thumb.fit(d, "स्मार्ट एग्ज़ाम", "hi", nw, 60, 34)
            thumb.ctext(img, cx, 248 + i * int(f2.size * 1.1), ln, f2, tcol)
    else:
        thumb.ctext(img, SW // 2, 320, "स्मार्ट एग्ज़ाम एकेडमी", f, tcol)
    d.rounded_rectangle((60, 430, SW - 60, 530), min(th["r"], 50), fill=th["band"])
    band = f"{subject}  |  सवाल {n}/{total}"
    thumb.ctext(img, SW // 2, 448, band, thumb.fit(d, band, "hi", SW - 200, 56, 36), th["bandt"])
    # प्रश्न, 2-3 पंक्तियों में
    words, lines, cur = q.split(), [], ""
    fq = thumb.fit(d, "अ" * 14, "hi", SW - 160, 70, 50)
    for w in words:
        if cur and d.textlength(cur + " " + w, font=fq) > SW - 140: lines.append(cur); cur = w
        else: cur = (cur + " " + w).strip()
    if cur: lines.append(cur)
    y = 590
    for ln in lines[:4]:
        thumb.ctext(img, SW // 2, y, ln, fq, tcol, stroke=3, stroke_fill=stroke); y += int(fq.size * 1.35)
    fo = thumb.fit(d, "(A) " + max(opts, key=len), "hi", SW - 220, 64, 36)
    oy = max(940, y + 80)
    ti = Image.new("RGBA", (SW, SH), (0, 0, 0, 0)) if only is not None else img
    dd = ImageDraw.Draw(ti)
    for i, o in enumerate(opts[:4]):
        if (only is not None and i != only) or (only is None and i >= show): oy += 170; continue
        box = (80, oy, SW - 80, oy + 140)
        dim = ans is not None and i != ans
        if ans is not None and i == ans:
            dd.rounded_rectangle(box, th["r"], fill=th["ok"], outline="#ffffff", width=6); col = "#ffffff"
        else:
            fc = _hex(th["opt"])
            if dim: fc = tuple(int(v * 0.55 + 140 * 0.45) for v in fc)
            dd.rounded_rectangle(box, th["r"], fill=fc); col = ("#c3c7da" if sum(fc) < 380 else "#555a70") if dim else th["optt"]
        txt = f"({LETTERS[i]}) {o}"
        ty = oy + 70 - int(fo.size * 0.62)
        if th["align"] == "l": dd.text((130, ty), txt, font=fo, fill=col)
        else: thumb.ctext(ti, SW // 2, ty, txt, fo, col)
        oy += 170
    if only is not None: ti.save(out); return out
    if ans is not None:
        fh = thumb.fit(d, "सही उत्तर हरे रंग में", "hi", SW - 300, 64, 40)
        thumb.ctext(img, SW // 2, oy + 20, "सही उत्तर हरे रंग में", fh, th["band"])
    ff = thumb.fit(d, "पूरा वीडियो पेज पर | फ़ॉलो करें", "hi", SW - 300, 50, 32)
    thumb.ctext(img, SW // 2, SH - 140, "पूरा वीडियो पेज पर | फ़ॉलो करें", ff, tcol)
    img.save(out); return out


# ---- Ken Burns (ऊपर-दाएँ तस्वीर के अंदर) ----
PIC_ANIM = os.environ.get("PIC_ANIM", "1") != "0"
KB_T = float(os.environ.get("KB_SHORT_T", "12"))      # Shorts: इतने सेकंड में पूरा ज़ूम (फिर ठहर जाता है)


def kb_src(src, out):
    """तस्वीर → 2x बड़ी वर्ग (कार्ड के भीतर की फ़ोटो जितनी x2) ताकि ज़ूम में धुंधलापन न आए।"""
    q = PIC_BOX[2] - 16
    p = Image.open(src).convert("RGB"); s = min(p.size)
    p.crop(((p.width - s) // 2, (p.height - s) // 2, (p.width + s) // 2, (p.height + s) // 2)).resize((2 * q, 2 * q), Image.LANCZOS).save(out, quality=93)
    return out


def kb_mask(wd):
    q = PIC_BOX[2] - 16
    pth = f"{wd}/kbmask_short.png"
    if not os.path.exists(pth):
        m = Image.new("L", (q, q), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, q - 1, q - 1), 28, fill=255); m.save(pth)
    return pth


def make(ai, topic, progress=None, voice="arjun"):
    import tempfile
    d = quiz_script(ai, topic)
    subject = (d.get("subject") or "सामान्य ज्ञान")[:14]
    qs = [m for m in d.get("mcqs", []) if len(m.get("options", [])) == 4][:5]
    wd = tempfile.mkdtemp(prefix="short_", dir=os.environ.get("TMPDIR") if os.path.isdir(os.environ.get("TMPDIR") or "/nonexistent") else None)
    segs = []; th = pick_theme(topic, subject)
    # हर प्रश्न की तस्वीर पहले ही (साथ-साथ); कुछ न मिले तो थीम-चिह्न — Short कभी न रुके
    pics = [f"{wd}/q{n}.jpg" for n in range(1, len(qs) + 1)]
    apics = [None] * len(qs)
    def _pic(k):
        m = qs[k]
        s = {"kind": "mcq", "question": m.get("question", ""), "image_prompt": m.get("image_prompt", ""),
             "options": m.get("options", []), "answer_letter": "ABCD"[int(m.get("answer_index", 0)) % 4]}
        media.slide_image(s, pics[k], th.get("key"))                           # प्रश्न: विषय की तस्वीर (उत्तर न खुले)
        try:                                                                     # उत्तर: सही उत्तर की तस्वीर
            a = media.slide_image(s, f"{wd}/qa{k + 1}.jpg", th.get("key"), view="a")
            if s.get("pic_source") != "emblem" and not media._same_file(a, pics[k]): apics[k] = a
        except Exception as e: print("shorts answer pic err", e)
    if progress: progress(f"🖼 {len(qs)} तस्वीरें (हर प्रश्न की) ढूँढ रहा हूँ…")
    try: media._pool(_pic, list(range(len(qs))), media.IMG_WORKERS)
    except Exception as e: print("shorts pics err", e)
    mask = kb_mask(wd) if PIC_ANIM else None
    def seg(png, mp3, out, over=None, pad=0.15, kb=None):
        """png स्थिर; over दिया हो तो वह विकल्प दाएँ से फिसलकर आए (0.3 s), आवाज़ के साथ।
        kb = {'src','ts','idx'}: ऊपर-दाएँ तस्वीर के अंदर धीमा Ken Burns (पाठ स्थिर)।"""
        cmd = ["ffmpeg", "-y", "-loop", "1", "-i", png]
        if over: cmd += ["-loop", "1", "-i", over]
        cmd += ["-i", mp3]
        ai = 2 if over else 1
        fc, base = "", "[0:v]"
        if kb and mask and os.path.exists(kb.get("src", "")):
            cmd += ["-loop", "1", "-framerate", "25", "-i", kb["src"], "-loop", "1", "-i", mask]
            x, y, s_ = PIC_BOX
            fc += academy.kb_filter(ai + 1, ai + 2, s_ - 16, kb.get("ts", 0), KB_T, kb.get("idx", 0), False, out="kp", fps=25)
            fc += f";[0:v][kp]overlay={x + 8}:{y + 8}[b0];"
            base = "[b0]"
        fc += (f"{base}[1:v]overlay=x='if(lt(t,0.3),W*(1-t/0.3),0)':y=0,format=yuv420p[v]" if over else f"{base}format=yuv420p[v]")
        tr = "silenceremove=start_periods=1:start_threshold=-45dB"   # TTS के आगे-पीछे की चुप्पी हटाओ
        fc += f";[{ai}:a]{tr},areverse,{tr},areverse,apad=pad_dur={pad}[a]"
        media.run(cmd + ["-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-shortest", "-r", "25", "-c:v", "libx264",
                         "-preset", "veryfast", "-c:a", "aac", "-ar", "44100", "-ac", "2", out])
        segs.append(out)
        return out
    for n, m in enumerate(qs, 1):
        a = int(m.get("answer_index", 0)) % 4; o = [str(x) for x in m["options"]]
        if progress: progress(f"🎬 सवाल {n}/{len(qs)} बन रहा है…")
        P = lambda tag: f"{wd}/{tag}{n}"
        def say(tag, text): return media.tts(text, P(tag) + ".mp3", voice) or P(tag) + ".mp3"
        pic = pics[n - 1]; apic = apics[n - 1] or pic
        kq = {"src": kb_src(pic, P("kq") + ".jpg"), "ts": 0.0, "idx": 2 * n} if mask else None
        def nxt(outp):
            if kq: kq["ts"] += media.duration(outp)                    # अगला टुकड़ा वहीं से ज़ूम जारी रखे
        card(subject, n, len(qs), m["question"], o, None, P("s0") + ".png", th, show=0, pic=pic)
        nxt(seg(P("s0") + ".png", say("v0", f"सवाल {n}. {m['question']}"), P("g0") + ".mp4", pad=0.2, kb=kq))
        for i in range(4):
            card(subject, n, len(qs), m["question"], o, None, P(f"s{i}") + ".png", th, show=i, pic=pic)
            card(subject, n, len(qs), m["question"], o, None, P(f"o{i}") + ".png", th, only=i)
            nxt(seg(P(f"s{i}") + ".png", say(f"v{i+1}", f"ऑप्शन {LETTERS[i]}, {o[i]}"), P(f"g{i+1}") + ".mp4",
                    over=P(f"o{i}") + ".png", kb=kq))
        card(subject, n, len(qs), m["question"], o, a, P("ans") + ".png", th, pic=apic)       # उत्तर: उत्तर की तस्वीर
        ka = {"src": kb_src(apic, P("ka") + ".jpg"), "ts": 0.0, "idx": 2 * n + 1} if mask else None
        seg(P("ans") + ".png", say("va", f"सही उत्तर है ऑप्शन {LETTERS[a]}, {o[a]}."), P("ga") + ".mp4", pad=0.6, kb=ka)
    open(f"{wd}/list.txt", "w").write("".join(f"file '{s}'\n" for s in segs))
    out = f"{wd}/short.mp4"
    media.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", f"{wd}/list.txt", "-c", "copy", "-movflags", "+faststart", out])
    sc = {"title": d.get("title") or topic, "part": "Shorts", "slides": [media._shape("mcq", {"question": m["question"], "options": m["options"],
          "answer_letter": "ABCD"[int(m.get("answer_index", 0)) % 4]}, i) for i, m in enumerate(qs, 1)],
          "video_full": out, "video_parts": [out], "video_minutes": None}
    return out, sc, out
