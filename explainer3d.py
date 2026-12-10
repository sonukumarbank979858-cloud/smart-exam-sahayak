"""3D-एनिमेशन जैसे समझाने वाले Shorts (9:16, ~60-75 सेकंड) — पढ़ाई वाले "कैसे/क्यों" विषय।
हर दृश्य: AI की 3D-डायोरामा तस्वीर + धीमा कैमरा (ज़ूम/पैन, ज़रूरत पर भूकंप-झटका) + सफ़ेद फ़्लैश से दृश्य-बदलाव
+ उछलता पीला तीर + हरा लेबल-बोर्ड (AI-दृष्टि से सही जगह) + नीचे हिंदी कैप्शन + Arjun आवाज़
+ दृश्य के हिसाब से साउंड इफ़ेक्ट (whoosh, गड़गड़ाहट, धमाका, आग, पानी, हवा, अंतरिक्ष, बिजली, label-pop)।
सब मुफ़्त: तस्वीर media.get_image (Cloudflare FLUX → pollinations → Wikipedia), आवाज़ media.tts, इफ़ेक्ट ffmpeg से बनते हैं।"""
import base64, json, os, random, re, subprocess, traceback
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
_FONTS = [os.path.join(HERE, "fonts", f) for f in ("Mukta-Bold.ttf", "Baloo2.ttf", "NotoSansDevanagari.ttf")]
FB = next((p for p in _FONTS if os.path.exists(p)), None)
STYLE = (", 3D render, clean Blender diorama style like a 3D animation explainer video, stylized clay-like materials, "
         "cinematic lighting, vivid colors, dark background, vertical composition, no text, no letters, no labels, no watermark")
SFX = ("rumble", "boom", "fire", "water", "wind", "space", "electric", "machine", "nature", "none")

FALLBACK_TOPICS = ["भूकंप कैसे आता है", "ज्वालामुखी कैसे फटता है", "इंद्रधनुष कैसे बनता है", "बिजली (आकाशीय) कैसे गिरती है",
                   "दिल कैसे काम करता है", "सूर्य ग्रहण कैसे लगता है", "बादल और बारिश कैसे बनती है", "हवाई जहाज़ कैसे उड़ता है",
                   "चंद्रयान-3 चाँद पर कैसे उतरा", "सुनामी कैसे आती है", "पृथ्वी पर दिन और रात कैसे होते हैं", "बाँध से बिजली कैसे बनती है",
                   "किडनी खून कैसे साफ़ करती है", "ऋतुएँ (मौसम) क्यों बदलती हैं", "चक्रवात कैसे बनता है", "परमाणु बम कैसे काम करता है",
                   "संसद में कानून कैसे बनता है", "ज्वार-भाटा क्यों आता है", "फेफड़े साँस कैसे लेते हैं", "पौधे भोजन कैसे बनाते हैं (प्रकाश संश्लेषण)"]


def run(c):
    r = subprocess.run(c, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if r.returncode: raise RuntimeError(r.stderr[-1500:])
    return r.stdout


def dur(p):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]).strip())


def font(s): return ImageFont.truetype(FB, s)


# ---------------- विषय और स्क्रिप्ट ----------------
def pick_topics(ai, done, k=2):
    done = [d for d in (done or []) if d][-120:]
    try:
        d = ai("Smart Exam Academy (SSC, Railway, BPSC, बिहार बोर्ड/यूनिवर्सिटी के छात्र) के लिए 3D-एनिमेशन Shorts के "
               f"{k + 3} नए विषय दो, हिंदी में, 'कैसे/क्यों' वाले — विज्ञान, भूगोल, अंतरिक्ष, मानव शरीर, इतिहास की इमारतें/घटनाएँ कैसे बनीं, "
               "संविधान/सरकार की प्रक्रिया, तकनीक। हर विषय ऐसा हो जिसे 5-6 3D दृश्यों में दिखाया जा सके और परीक्षा में पूछा जाता हो। "
               "हाल की दुर्घटना/अपराध/राजनीतिक विवाद नहीं। ये पहले बन चुके हैं, इन्हें मत दोहराओ: " + "; ".join(done[-60:]) +
               '\nJSON: {"topics": ["...", "..."]}', as_json=True)
        d = json.loads(d) if isinstance(d, str) else d
        got = [t.strip() for t in d.get("topics", []) if isinstance(t, str) and t.strip() and t.strip() not in done]
    except Exception:
        traceback.print_exc(); got = []
    for t in FALLBACK_TOPICS:
        if len(got) >= k: break
        if t not in done and t not in got: got.append(t)
    return got[:k] or random.sample(FALLBACK_TOPICS, k)


def script(ai, topic):
    p = (f"हिंदी YouTube Short (3D एनिमेशन, 55-70 सेकंड) का स्क्रिप्ट: '{topic}'. छात्र परीक्षा की तैयारी वाले हैं। "
         "ठीक 6 दृश्य: 1) हुक-सवाल जो रोक ले, 2-5) क़दम-दर-क़दम प्रक्रिया (कारण → क्या होता है → नतीजा), "
         "6) परीक्षा में पूछा जाने वाला मुख्य तथ्य (नाम/यंत्र/इकाई/वर्ष)। तथ्य बिल्कुल सही। हर दृश्य 1-2 छोटे बोलचाल वाले वाक्य "
         "(कुल 120-150 शब्द)। JSON दो:\n"
         '{"title": "छोटा शीर्षक, 22 अक्षर तक, जैसे: भूकंप कैसे आता है?", "topic_en": "2-5 English words", '
         '"scenes": [{"say": "हिंदी नैरेशन", '
         '"image_prompt": "English: ONE concrete 3D diorama scene for this step (cutaway/cross-section/miniature world), objects named clearly", '
         '"labels": [{"text": "हिंदी लेबल, 16 अक्षर तक (अंग्रेज़ी शब्द कोष्ठक में चल सकता है)", "target": "English: the exact object in the image to point at"}], '
         f'"sfx": "one of {"/".join(SFX)}", "shake": false}}]}}\n'
         "हर दृश्य में 0-2 लेबल। shake=true सिर्फ़ जहाँ ज़मीन/चीज़ हिलती-टूटती हो।")
    d = ai(p, as_json=True)
    d = json.loads(d) if isinstance(d, str) else d
    sc = [s for s in d.get("scenes", []) if isinstance(s, dict) and s.get("say")][:7]
    if len(sc) < 4: raise RuntimeError("3D Short का स्क्रिप्ट अधूरा आया")
    for s in sc:
        s["sfx"] = s.get("sfx") if s.get("sfx") in SFX else "none"
        s["labels"] = [l for l in (s.get("labels") or []) if isinstance(l, dict) and l.get("text")][:2]
    return {"title": (d.get("title") or topic)[:40], "topic": topic, "topic_en": d.get("topic_en", ""), "scenes": sc}


# ---------------- तस्वीर ----------------
def frame_image(src, out):
    """कोई भी अनुपात → 1080×1920: खड़ी तस्वीर सीधे भरती है; चौकोर/चौड़ी हो तो धुंधली पृष्ठभूमि पर बड़ी करके बीच में।"""
    im = Image.open(src).convert("RGB")
    w, h = im.size
    if h / w >= 1.5:
        s = max(W / w, H / h); im = im.resize((int(w * s) + 1, int(h * s) + 1), Image.LANCZOS)
        x, y = (im.width - W) // 2, (im.height - H) // 2
        im.crop((x, y, x + W, y + H)).save(out); return out
    s = max(W / w, H / h); bg = im.resize((int(w * s) + 1, int(h * s) + 1), Image.LANCZOS)
    x, y = (bg.width - W) // 2, (bg.height - H) // 2
    bg = bg.crop((x, y, x + W, y + H)).filter(ImageFilter.GaussianBlur(40))
    bg = Image.blend(bg, Image.new("RGB", (W, H), (0, 0, 0)), 0.45)
    fw = int(W * 1.18); fh = int(h * fw / w)                     # थोड़ा बड़ा — किनारे कटें, चीज़ें बड़ी दिखें
    if fh > H * 0.78: fh = int(H * 0.78); fw = int(w * fh / h)
    fg = im.resize((fw, fh), Image.LANCZOS)
    mask = Image.new("L", (fw, fh), 255); md = ImageDraw.Draw(mask)
    for i in range(60):                                          # ऊपर-नीचे किनारे घुलें
        a = int(255 * i / 60); md.line((0, i, fw, i), fill=a); md.line((0, fh - 1 - i, fw, fh - 1 - i), fill=a)
    bg.paste(fg, ((W - fw) // 2, (H - fh) // 2 - 40), mask)
    bg.save(out); return out


def locate(img, targets):
    """AI-दृष्टि से हर target की जगह (x, y 0-1)। न मिले तो बीच के आस-पास।"""
    pts = [(0.5, 0.42 + 0.12 * i) for i in range(len(targets))]
    if not targets: return pts
    try:
        import agent
        b = open(img, "rb").read()
        if len(b) > 900_000:
            im = Image.open(img).convert("RGB"); im.thumbnail((720, 1280)); p2 = img + ".s.jpg"; im.save(p2, quality=85); b = open(p2, "rb").read()
        q = ("This is a 1080x1920 vertical image. For each object, give the CENTER point of that object as fractions of width/height (0-1). "
             "Objects: " + json.dumps(targets) + '\nReturn ONLY JSON: {"points": [{"x": 0.5, "y": 0.5}, ...]} in the same order.')
        msg = [{"role": "user", "content": [{"type": "text", "text": q},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b).decode()}}]}]
        out, _ = agent.chat(msg, vision=True, max_tokens=400)
        d = json.loads(agent.fix_json(out))
        got = d.get("points", d) if isinstance(d, dict) else d
        for i, g in enumerate(got[:len(pts)]):
            x, y = float(g["x"]), float(g["y"])
            if 0.03 < x < 0.97 and 0.12 < y < 0.9: pts[i] = (x, y)
    except Exception as e:
        print("locate:", str(e)[:200])
    return pts


# ---------------- ग्राफ़िक्स ----------------
def box_png(text, out, bg, fg, size=58, sub=None, border=None, pad=(34, 16)):
    f, fs = font(size), font(int(size * 0.55))
    d0 = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    l, t, r, b = d0.textbbox((0, 0), text, font=f); tw, th = r - l, b - t
    sw = sh = 0
    if sub:
        sl, st, sr, sb = d0.textbbox((0, 0), sub, font=fs); sw, sh = sr - sl, sb - st + 12
    w, h = max(tw, sw) + 2 * pad[0], th + sh + 2 * pad[1] + 8
    im = Image.new("RGBA", (w + 12, h + 12), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if bg[3:] != (0,): d.rounded_rectangle((8, 8, w + 8, h + 8), 14, fill=(0, 0, 0, 110))
    d.rounded_rectangle((0, 0, w, h), 14, fill=bg, outline=border or fg, width=5)
    d.text(((w - tw) / 2 - l, pad[1] - t), text, font=f, fill=fg)
    if sub: d.text(((w - sw) / 2, pad[1] + th + 14), sub, font=fs, fill=fg)
    im.save(out); return out, im.size


def arrow_png(out, direction="down", size=120, color=(255, 214, 0)):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(im); s = size
    d.polygon([(s * .32, 0), (s * .68, 0), (s * .68, s * .5), (s * .95, s * .5), (s * .5, s), (s * .05, s * .5), (s * .32, s * .5)],
              fill=color, outline=(60, 40, 0), width=4)
    im.rotate({"down": 0, "up": 180, "left": 270, "right": 90}[direction], expand=True).save(out); return out


def caption_pngs(text, wd, tag):
    """नैरेशन को 4-6 शब्दों के टुकड़ों में — नीचे बड़ा सफ़ेद कैप्शन (काली रेखा), हर टुकड़ा अलग PNG।"""
    words = text.split(); chunks, cur = [], []
    for w_ in words:
        cur.append(w_)
        if len(cur) >= 5 or re.search(r"[।?!,]$", w_): chunks.append(" ".join(cur)); cur = []
    if cur: chunks.append(" ".join(cur))
    outs = []
    for i, c in enumerate(chunks):
        f = font(64); d0 = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        while d0.textlength(c, font=f) > W - 120 and f.size > 40: f = font(f.size - 4)
        im = Image.new("RGBA", (W, 150), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        tw = d.textlength(c, font=f)
        d.text(((W - tw) / 2, 30), c, font=f, fill=(255, 255, 255), stroke_width=7, stroke_fill=(0, 0, 0))
        p = f"{wd}/cap{tag}_{i}.png"; im.save(p); outs.append((p, len(c)))
    return outs


# ---------------- साउंड इफ़ेक्ट (ffmpeg से, बिना फ़ाइल) ----------------
def sfx_wav(kind, D, out):
    D = max(1.0, D)
    src = {
        "rumble": f"anoisesrc=c=brown:d={D:.2f}:a=0.9,lowpass=f=140,tremolo=f=6:d=0.7,volume=3",
        "boom": f"anoisesrc=c=brown:d={D:.2f}:a=0.9,lowpass=f=220,volume=3,afade=t=out:st=0.2:d=1.6",
        "fire": f"anoisesrc=c=pink:d={D:.2f}:a=0.5,bandpass=f=1800:w=1500,tremolo=f=14:d=0.9,volume=1.2",
        "water": f"anoisesrc=c=pink:d={D:.2f}:a=0.6,lowpass=f=900,tremolo=f=0.6:d=0.6,volume=1.5",
        "wind": f"anoisesrc=c=pink:d={D:.2f}:a=0.6,bandpass=f=600:w=400,tremolo=f=0.35:d=0.8,volume=1.6",
        "space": f"sine=f=70:d={D:.2f},volume=0.5,tremolo=f=0.25:d=0.5",
        "electric": f"sine=f=110:d={D:.2f},volume=0.3,tremolo=f=25:d=0.9",
        "machine": f"anoisesrc=c=brown:d={D:.2f}:a=0.5,lowpass=f=400,tremolo=f=9:d=0.8,volume=1.6",
        "nature": f"anoisesrc=c=pink:d={D:.2f}:a=0.3,highpass=f=2500,tremolo=f=3:d=0.7,volume=0.8",
    }.get(kind)
    if not src: return None
    run(["ffmpeg", "-y", "-f", "lavfi", "-i", src, "-ac", "2", "-ar", "44100",
         "-af", f"afade=t=in:d=0.4,afade=t=out:st={max(0, D - 0.6):.2f}:d=0.6", out])
    return out


def ui_sfx(wd):
    """whoosh (दृश्य बदलना) और pop (लेबल आना) — एक बार बनाओ।"""
    wh, pop = f"{wd}/whoosh.wav", f"{wd}/pop.wav"
    if not os.path.exists(wh):
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anoisesrc=c=pink:d=0.7:a=0.8", "-ac", "2", "-ar", "44100",
             "-af", "highpass=f=400,lowpass=f=4000,afade=t=in:d=0.3,afade=t=out:st=0.3:d=0.4,volume=1.4", wh])
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=f=1050:d=0.14", "-ac", "2", "-ar", "44100",
             "-af", "afade=t=out:st=0.02:d=0.12,volume=0.6", pop])
    return wh, pop


# ---------------- दृश्य ----------------
def scene_clip(sc, i, wd, title_png=None, channel="Smart Exam Academy", voice="arjun"):
    import media
    a = media.tts(sc["say"], f"{wd}/a{i}.mp3", voice=voice)
    D = dur(a) + 0.5
    img = sc["frame"]
    zin = i % 2 == 0
    z = f"(1.03+0.12*t/{D:.2f})" if zin else f"(1.15-0.12*t/{D:.2f})"
    pan = random.choice([1, -1]) * 30
    sx = f"+{pan}*t/{D:.2f}" + ("+16*sin(t*37)+10*sin(t*23)" if sc.get("shake") else "")
    sy = "+14*sin(t*31)+8*sin(t*19)" if sc.get("shake") else ""
    filt = [f"[0:v]scale=w='trunc({W}*{z}/2)*2':h='trunc({H}*{z}/2)*2':eval=frame:flags=bicubic,"
            f"crop={W}:{H}:x='(iw-{W})/2{sx}':y='(ih-{H})/2{sy}',setsar=1,fps={FPS},fade=t=in:st=0:d=0.25:color=white[b0]"]
    inputs = ["-loop", "1", "-t", f"{D:.2f}", "-i", img]
    ovs, pops = [], []
    if title_png: ovs.append((title_png, "(W-w)/2", "170", 0.0))
    labels = sc.get("labels", [])
    n = len(labels)
    for j, (lb, (fx, fy)) in enumerate(zip(labels, sc.get("points", []))):
        at = min(D - 1.2, 0.9 + j * max(1.6, (D - 2) / max(1, n)))
        px, py = fx * W, fy * H
        ar = "down" if fy > 0.3 else "up"
        ap = arrow_png(f"{wd}/ar{i}_{j}.png", ar)
        off = (-60, -135) if ar == "down" else (-60, 15)
        bob = ("0", "-18*abs(sin(t*5))") if ar == "down" else ("0", "18*abs(sin(t*5))")
        ovs.append((ap, f"{px + off[0]:.0f}+{bob[0]}", f"{py + off[1]:.0f}+{bob[1]}", at))
        bp, (bw, bh) = box_png(lb["text"][:24], f"{wd}/lb{i}_{j}.png", (16, 120, 72, 255), (255, 255, 255), 56)
        lx = min(max(20, px - bw / 2), W - bw - 20)
        ly = py - 135 - bh - 8 if ar == "down" else py + 150
        ly = min(max(330, ly), H - bh - 420)
        ovs.append((bp, f"{lx:.0f}", f"{ly:.0f}", at + 0.12)); pops.append(at + 0.12)
    caps = caption_pngs(sc["say"], wd, i)
    tot = sum(c for _, c in caps) or 1; t0 = 0.15
    for p, c in caps:
        t1 = t0 + (D - 0.5) * c / tot
        ovs.append((p, "0", f"{H - 330}", t0, t1)); t0 = t1
    tag, _ = box_png(channel, f"{wd}/tag.png", (0, 0, 0, 0), (255, 255, 255), 40, border=(0, 0, 0, 0), pad=(10, 6))
    ovs.append((tag, "30", "60", 0.0))
    last, k = "b0", 1
    for ov in ovs:
        p, x, y, at = ov[:4]; until = ov[4] if len(ov) > 4 else None
        inputs += ["-loop", "1", "-t", f"{D:.2f}", "-i", p]
        filt.append(f"[{k}:v]format=rgba,fade=t=in:st={at:.2f}:d=0.25:alpha=1[o{k}]")
        en = f"between(t,{at:.2f},{until:.2f})" if until else f"gte(t,{at:.2f})"
        filt.append(f"[{last}][o{k}]overlay=x='{x}':y='{y}':enable='{en}':eval=frame[b{k}]")
        last = f"b{k}"; k += 1
    filt.append(f"[{last}]format=yuv420p[v]")
    # आवाज़: नैरेशन + दृश्य का माहौल-इफ़ेक्ट (धीमा) + शुरुआत में whoosh + हर लेबल पर pop
    wh, pop = ui_sfx(wd)
    aud = [a, wh]; amix = [f"[{k}:a]volume=1.0[va]", f"[{k + 1}:a]volume=0.55[wh]"]; names = ["[va]", "[wh]"]
    amb = sfx_wav(sc.get("sfx", "none"), D, f"{wd}/amb{i}.wav")
    if amb:
        aud.append(amb); amix.append(f"[{k + len(aud) - 1}:a]volume=0.22[amb]"); names.append("[amb]")
    for m, tp in enumerate(pops):
        aud.append(pop); idx = k + len(aud) - 1
        amix.append(f"[{idx}:a]adelay={int(tp * 1000)}|{int(tp * 1000)}[pp{m}]"); names.append(f"[pp{m}]")
    for p in aud: inputs += ["-i", p]
    filt += amix + ["".join(names) + f"amix=inputs={len(names)}:duration=longest:normalize=0,apad,atrim=0:{D:.2f}[a]"]
    out = f"{wd}/s{i}.mp4"
    run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filt), "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
         "-t", f"{D:.2f}", out])
    return out


def end_clip(wd, voice="arjun"):
    import media
    a = media.tts("ऐसे ही 3D वीडियो के लिए स्मार्ट एग्ज़ाम एकेडमी को सब्सक्राइब कीजिए।", f"{wd}/aend.mp3", voice=voice)
    D = dur(a) + 0.8
    im = Image.new("RGB", (W, H), (8, 8, 10))
    bp, (bw, bh) = box_png("और 3D वीडियो के लिए", f"{wd}/e1.png", (210, 20, 30, 255), (255, 255, 255), 68, "सब्सक्राइब करें",
                           border=(255, 255, 255))
    b = Image.open(bp); im.paste(b, ((W - bw) // 2, 700), b)
    ap = Image.open(arrow_png(f"{wd}/e2.png", "down", 170, (255, 255, 255))); im.paste(ap, ((W - 170) // 2, 700 + bh + 60), ap)
    im.save(f"{wd}/end.png")
    out = f"{wd}/send.mp4"
    run(["ffmpeg", "-y", "-loop", "1", "-t", f"{D:.2f}", "-i", f"{wd}/end.png", "-i", a, "-filter_complex",
         f"[0:v]fps={FPS},format=yuv420p,fade=t=in:st=0:d=0.25:color=white[v];[1:a]apad,atrim=0:{D:.2f}[a]", "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", out])
    return out


def build(s, out, wd, voice="arjun", get_img=None):
    """s = script() का नतीजा। get_img(prompt, path) तस्वीर लाए (डिफ़ॉल्ट media.get_image)।"""
    os.makedirs(wd, exist_ok=True)
    if get_img is None:
        import media
        get_img = lambda prompt, path: media.get_image(prompt, path, style=STYLE)
    for i, sc in enumerate(s["scenes"]):
        raw = f"{wd}/raw{i}.png"
        if not sc.get("frame"):
            get_img(sc.get("image_prompt") or s.get("topic_en") or "education", raw)
            sc["frame"] = frame_image(raw, f"{wd}/f{i}.png")
        if "points" not in sc:
            sc["points"] = locate(sc["frame"], [l.get("target") or l["text"] for l in sc["labels"]])
    tp, _ = box_png(s["title"], f"{wd}/title.png", (210, 20, 30, 255), (255, 255, 255), 84, "(3D Animation)", border=(255, 255, 255))
    clips = [scene_clip(sc, i, wd, tp if i == 0 else None, voice=voice) for i, sc in enumerate(s["scenes"])]
    clips.append(end_clip(wd, voice))
    lst = f"{wd}/list.txt"
    open(lst, "w").write("".join(f"file '{c}'\n" for c in clips))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
         "-c:a", "aac", "-b:a", "160k", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-movflags", "+faststart", out])
    return out


def make(ai, topic, wd=None):
    wd = wd or f"/tmp/x3d_{abs(hash(topic)) % 10**8}"
    s = script(ai, topic)
    out = build(s, f"{wd}/short3d.mp4", wd)
    return out, s


def meta(s):
    t = s["title"].rstrip("?।") + ("?" if s["title"].endswith("?") else "")
    title = f"{t} | 3D Animation #Shorts"[:95]
    desc = (f"{s['topic']} — 3D एनिमेशन में आसान भाषा में।\n"
            "SSC, Railway, BPSC और बिहार यूनिवर्सिटी की तैयारी के लिए Smart Exam Academy को सब्सक्राइब करें।\n"
            "#SmartExamAcademy #3DAnimation #Shorts #Science #GK")
    tags = [s["topic"], s.get("topic_en", ""), "3D Animation", "Smart Exam Academy", "GK", "Science"]
    return title, desc, [x for x in tags if x]
