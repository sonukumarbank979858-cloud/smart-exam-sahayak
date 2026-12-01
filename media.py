"""Smart Exam Sahayak - audio (Arjun voice) and video maker.

Pipeline (same as Smart Exam Academy videos):
  script (AI) -> Arjun voice per slide (edge-tts, hi-IN-ArjunNeural)
  -> slide image (left: heading + points, right: picture)
  -> right-side picture animated (slow zoom / pan) -> per-slide clip -> one MP4.
"""
import shutil
import asyncio, json, os, re, subprocess, tempfile, time, html, urllib.parse, random, traceback
import requests

VOICES = {"arjun": "hi-IN-ArjunNeural", "madhur": "hi-IN-MadhurNeural",
          "swara": "hi-IN-SwaraNeural", "ananya": "hi-IN-AnanyaNeural",
          "aarav": "hi-IN-AaravNeural", "kunal": "hi-IN-KunalNeural", "rehaan": "hi-IN-RehaanNeural",
          "aarti": "hi-IN-AartiNeural", "kavya": "hi-IN-KavyaNeural"}
W, H = 1280, 720
IMG = 500  # right picture size


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr[-800:])
    return p.stdout


def duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                      "-of", "csv=p=0", path]).strip())


# ---------------- AUDIO ----------------
def _chunks(text, size=2500):
    parts, cur = [], ""
    for s in re.split(r"(?<=[।!?.\n])\s*", text):
        if len(cur) + len(s) > size and cur:
            parts.append(cur); cur = ""
        cur += s + " "
    if cur.strip():
        parts.append(cur)
    return parts


_BAD = set()  # इस run में जो आवाज़ें नहीं चलीं
FALLBACK = ["hi-IN-MadhurNeural", "hi-IN-SwaraNeural"]  # मुफ़्त Edge सेवा में यही दो हिंदी आवाज़ें बचीं


def _pct(x):
    try: return float(str(x).replace("%", "").replace("Hz", ""))
    except ValueError: return 0.0


def _airvoz(part, voice, p, rate, pitch, volume):
    """airvoz.com (मुफ़्त, बिना लॉगिन) — इसमें Arjun समेत सारी हिंदी आवाज़ें हैं। 3000 अक्षर प्रति अनुरोध।"""
    r = requests.post("https://airvoz.com/api/tts", timeout=120,
                      headers={"User-Agent": "Mozilla/5.0", "Origin": "https://airvoz.com",
                               "Referer": "https://airvoz.com/text-to-speech"},
                      json={"input": part[:3000], "voice": voice, "language": voice[:5],
                            "speed": round(1 + _pct(rate) / 100, 2), "pitch": round(1 + _pct(pitch) / 100, 2),
                            "volume": round(1 + _pct(volume) / 100, 2)})
    if r.status_code != 200 or "audio" not in r.headers.get("content-type", "") or len(r.content) < 1000:
        raise RuntimeError(f"airvoz {r.status_code}: {r.text[:120] if 'audio' not in r.headers.get('content-type','') else 'छोटी फ़ाइल'}")
    open(p, "wb").write(r.content)


def _say(edge_tts, part, v, p, rate, pitch, volume):
    """पहले airvoz (असली Arjun आवाज़), न चले तो Edge; Edge में Arjun बंद हो तो Madhur, फिर Swara।"""
    last = None
    if "airvoz" not in _BAD:
        for attempt in range(3):
            try:
                _airvoz(part, v, p, rate, pitch, volume); return v
            except Exception as e:
                last = e; time.sleep(3 * (attempt + 1))
        print("airvoz failed, Edge पर जा रहा हूँ:", last)
        if "auth" in str(last) or "429" in str(last): _BAD.add("airvoz")
    for voice in [v] + [f for f in FALLBACK if f != v]:
        if voice in _BAD: continue
        for attempt in range(2):
            try:
                asyncio.run(edge_tts.Communicate(part, voice, rate=rate, pitch=pitch, volume=volume).save(p))
                if os.path.getsize(p) > 0: return voice
            except Exception as e:
                last = e; time.sleep(2)
        _BAD.add(voice); print("TTS voice failed, switching:", voice, last)
    raise RuntimeError(f"आवाज़ नहीं बनी: {last}")


def tts(text, out, voice="arjun", rate="+0%", pitch="+0Hz", volume="+0%"):
    """Text -> MP3 in the chosen Hindi voice. Long text is split and joined."""
    import edge_tts
    v = VOICES.get(voice.lower(), voice)
    pieces = []
    for i, part in enumerate(_chunks(text)):
        p = f"{out}.{i}.mp3"
        _say(edge_tts, part, v, p, rate, pitch, volume)
        pieces.append(p)
    if len(pieces) == 1:
        os.replace(pieces[0], out)
    else:
        lst = out + ".txt"
        open(lst, "w").write("".join(f"file '{p}'\n" for p in pieces))
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out])
    if POLISH:
        try: polish(out)
        except Exception as e: print("polish skipped:", e)
    return out


POLISH = os.environ.get("AUDIO_POLISH", "1") != "0"


def polish(path):
    """हर आवाज़ की अपने-आप एडिटिंग (स्टूडियो जैसी): लंबी चुप्पी छोटी, गूँज/हम्म हटाना,
    हल्की गर्माहट (bass), साफ़ उच्चारण (presence), compressor से बराबर आवाज़, YouTube वाली loudness।"""
    tmp = path + ".pol.mp3"
    af = ",".join([
        "highpass=f=70",
        "silenceremove=stop_periods=-1:stop_duration=0.45:stop_threshold=-45dB",  # 0.45s से लंबी चुप्पी काटो
        "equalizer=f=120:t=q:w=1:g=2",      # गर्माहट
        "equalizer=f=3500:t=q:w=1.2:g=2",   # साफ़ आवाज़
        "equalizer=f=7500:t=q:w=2:g=-2",    # 'स' की तीखापन कम
        "acompressor=threshold=-20dB:ratio=3:attack=10:release=150:makeup=2",
        "loudnorm=I=-16:TP=-1.5:LRA=9",
        "apad=pad_dur=0.25",                # वाक्य के बाद हल्का ठहराव
    ])
    run(["ffmpeg", "-y", "-i", path, "-af", af, "-ar", "44100", "-b:a", "160k", tmp])
    if os.path.getsize(tmp) > 1000: os.replace(tmp, path)
    return path


def edit_audio(src, out, speed=1.0, volume=1.0, trim=None, denoise=False, music=None, music_vol=0.12):
    """Audio editing: speed, volume, trim 'start-end' seconds, noise clean, background music."""
    f = []
    if denoise: f += ["highpass=f=80", "afftdn=nf=-25"]
    if speed != 1.0:
        s = speed
        while s > 2: f.append("atempo=2"); s /= 2
        while s < 0.5: f.append("atempo=0.5"); s /= 0.5
        f.append(f"atempo={s}")
    if volume != 1.0: f.append(f"volume={volume}")
    f.append("loudnorm=I=-16:TP=-1.5")
    cmd = ["ffmpeg", "-y"]
    if trim:
        a, b = trim
        cmd += ["-ss", str(a)] + (["-to", str(b)] if b else [])
    cmd += ["-i", src]
    if music:
        cmd += ["-stream_loop", "-1", "-i", music, "-filter_complex",
                f"[0:a]{','.join(f)}[v];[1:a]volume={music_vol}[m];[v][m]amix=inputs=2:duration=first[o]",
                "-map", "[o]"]
    else:
        cmd += ["-af", ",".join(f)]
    run(cmd + ["-b:a", "128k", out])
    return out


def parse_edit_args(text):
    """'speed 1.2 volume 1.5 trim 5-60 clean' -> kwargs"""
    kw = {}
    m = re.search(r"(speed|गति)\s*([\d.]+)", text);  kw["speed"] = float(m.group(2)) if m else 1.0
    m = re.search(r"(volume|आवाज़)\s*([\d.]+)", text); kw["volume"] = float(m.group(2)) if m else 1.0
    m = re.search(r"trim\s*([\d.]+)\s*-\s*([\d.]*)", text)
    if m: kw["trim"] = (float(m.group(1)), float(m.group(2)) if m.group(2) else None)
    kw["denoise"] = bool(re.search(r"clean|साफ", text))
    return kw


# ---------------- SCRIPT ----------------
SCRIPT_PROMPT = """You are the script writer for the YouTube channel "Smart Exam Academy" (Bihar university & competitive exam prep, Hindi).
Write a video script on: "{topic}". Make {n} slides. Style: teach like a story, simple Hindi (Devanagari), exam-focused,
friendly teacher voice ("दोस्तों"). Slide 1 = intro hook, last slide = summary + "चैनल को सब्सक्राइब करें".
Return JSON: {{"title": str, "slides": [{{"heading": str (max 8 words), "points": [3-4 short Hindi bullet points, max 10 words each],
"narration": str (what the teacher speaks for this slide, 60-110 Hindi words, natural spoken Hindi, numbers in words),
"image_prompt": str (English, a clear educational illustration for this slide, no text in image)}}]}}"""


def make_script(ai, topic, n=8):
    data = json.loads(ai(SCRIPT_PROMPT.format(topic=topic, n=n), as_json=True))
    if isinstance(data, list):
        data = {"title": topic, "slides": data}
    return data


def script_from_text(ai, text):
    """User gave own script -> split into slides with headings/points/image prompts."""
    prompt = ("Split this Hindi teaching script into video slides. Keep the narration text EXACTLY as given "
              "(only divide it). Return JSON {\"title\": str, \"slides\": [{\"heading\", \"points\" (3-4 short Hindi points), "
              "\"narration\", \"image_prompt\" (English)}]}.\nSCRIPT:\n" + text)
    return json.loads(ai(prompt, as_json=True))


# ---------------- PICTURES ----------------
IMG_STYLE = ", vibrant detailed 3D educational illustration, cinematic lighting, rich colors, no text, no letters, no words, no labels, no watermark"
_img_cache = {}


def _gw_image(prompt, out):
    """Cloudflare FLUX (Vyom Gateway /v1/images) — तेज़ और मुफ़्त, बिना अक्षर वाली साफ़ तस्वीर।"""
    import agent
    if not agent.GTOKEN: return None
    url = agent.GATEWAY.rsplit("/chat/completions", 1)[0] + "/images"
    for _ in range(2):
        try:
            r = requests.post(url, json={"prompt": prompt + IMG_STYLE}, timeout=90,
                              headers={"Authorization": f"Bearer {agent.GTOKEN}"})
            if r.ok and r.headers.get("content-type", "").startswith("image") and len(r.content) > 5000:
                open(out, "wb").write(r.content); return out
            print("gw image", r.status_code, r.text[:150])
        except Exception as e:
            print("gw image err", e)
        time.sleep(3)
    return None


def _wiki_image(prompt, out):
    """विषय के Wikipedia पेज की मुख्य तस्वीर (random चार्ट नहीं)।"""
    q = " ".join(re.sub(r"[^A-Za-z0-9 ]", " ", prompt).split()[:5])
    if not q: return None
    r = requests.get("https://en.wikipedia.org/w/api.php", timeout=30, headers={"User-Agent": "SmartExamSahayak/1.0"},
                     params={"action": "query", "format": "json", "generator": "search", "gsrsearch": q, "gsrlimit": 3,
                             "prop": "pageimages", "piprop": "thumbnail", "pithumbsize": 800}).json()
    pages = sorted((r.get("query", {}).get("pages", {}) or {}).values(), key=lambda p: p.get("index", 9))
    for pg in pages:
        u = (pg.get("thumbnail") or {}).get("source", "")
        if u and not re.search(r"(chart|graph|plot|map|logo|flag|svg|table|diagram_of)", u, re.I):
            img = requests.get(u, timeout=60, headers={"User-Agent": "SmartExamSahayak/1.0"})
            if img.ok:
                open(out + ".src", "wb").write(img.content)
                run(["ffmpeg", "-y", "-i", out + ".src", "-vf",
                     "scale=768:768:force_original_aspect_ratio=decrease,pad=768:768:(ow-iw)/2:(oh-ih)/2:white",
                     "-frames:v", "1", out])
                return out
    return None


def get_image(prompt, out):
    if re.search(r"[\u0900-\u097F]", prompt):     # हिंदी prompt से तस्वीर में बिगड़े अक्षर आते हैं
        prompt = re.sub(r"[\u0900-\u097F]+", " ", prompt).strip(" ,") or "education study books"
    key = prompt.strip().lower()
    if key in _img_cache and os.path.exists(_img_cache[key]):
        shutil.copy(_img_cache[key], out); return out
    got = _gw_image(prompt, out)
    if not got:   # pollinations: अब 45 सेकंड में 1 तस्वीर — सिर्फ़ एक कोशिश
        try:
            url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt + IMG_STYLE)
                   + f"?width=768&height=768&nologo=true&seed={random.randint(1, 99999)}")
            r = requests.get(url, timeout=90)
            if r.ok and r.headers.get("content-type", "").startswith("image"):
                open(out, "wb").write(r.content); got = out
        except Exception: pass
    if not got:
        try: got = _wiki_image(prompt, out)
        except Exception: got = None
    if not got:
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x1e88e5:s=768x768", "-frames:v", "1", out])
    _img_cache[key] = out
    return out


# ---------------- SLIDES ----------------
CSS = f"""@page {{ size: {W}px {H}px; margin: 0 }}
body {{ margin:0; width:{W}px; height:{H}px; font-family:'Noto Sans Devanagari','Noto Sans',sans-serif;
  background: linear-gradient(135deg,#0b1d51,#1565c0); color:#fff; position:relative; overflow:hidden }}
.brand {{ position:absolute; top:22px; left:40px; font-size:22px; color:#ffd54f; font-weight:700 }}
.no {{ position:absolute; top:22px; right:40px; font-size:20px; color:#bbdefb }}
.left {{ position:absolute; top:90px; left:40px; width:640px }}
h1 {{ font-size:42px; line-height:1.25; margin:0 0 24px; color:#fff; border-left:8px solid #ffd54f; padding-left:16px }}
li {{ font-size:29px; line-height:1.35; margin:0 0 16px; }}
ul {{ padding-left:30px; margin:0 }}
.frame {{ position:absolute; left:{W-IMG-50-10}px; top:{(H-IMG)//2-10}px; width:{IMG+20}px; height:{IMG+20}px;
  background:#ffd54f; border-radius:18px }}
.foot {{ position:absolute; bottom:0; left:0; right:0; height:46px; background:#ffd54f; color:#0b1d51;
  font-size:22px; font-weight:700; padding:8px 40px; box-sizing:border-box }}"""


def slide_png(slide, idx, total, title, out_png):
    from weasyprint import HTML
    pts = "".join(f"<li>{html.escape(p)}</li>" for p in slide.get("points", [])[:4])
    doc = (f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>"
           f"<div class='brand'>Smart Exam Academy</div><div class='no'>{idx}/{total}</div>"
           f"<div class='left'><h1>{html.escape(slide.get('heading',''))}</h1><ul>{pts}</ul></div>"
           f"<div class='frame'></div><div class='foot'>{html.escape(title[:75])}</div></body></html>")
    pdf = out_png[:-4] + ".pdf"
    HTML(string=doc).write_pdf(pdf)
    run(["pdftoppm", "-png", "-singlefile", "-scale-to-x", str(W), "-scale-to-y", str(H), pdf, out_png[:-4]])
    return out_png


def slide_clip(bg, pic, audio, out, idx):
    d = duration(audio) + 0.6
    frames = int(d * 25)
    # alternate animation: zoom-in, zoom-out, pan
    if idx % 3 == 0:
        z = f"zoompan=z='min(zoom+0.0009,1.25)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
    elif idx % 3 == 1:
        z = f"zoompan=z='if(eq(on,0),1.25,max(zoom-0.0009,1.0))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
    else:
        z = f"zoompan=z=1.2:x='(iw-iw/zoom)*on/{frames}':y='ih/2-(ih/zoom/2)'"
    fc = (f"[1:v]scale=1500:1500,{z}:d={frames}:s={IMG}x{IMG}:fps=25,"
          f"format=yuva420p,fade=t=in:st=0:d=0.6:alpha=1[p];"
          f"[0:v][p]overlay={W-IMG-50}:{(H-IMG)//2}:shortest=1,format=yuv420p,"
          f"fade=t=in:st=0:d=0.3,fade=t=out:st={d-0.3:.2f}:d=0.3[v]")
    run(["ffmpeg", "-y", "-loop", "1", "-t", f"{d:.2f}", "-i", bg, "-i", pic, "-i", audio,
         "-filter_complex", fc, "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "27", "-r", "25", "-c:a", "aac", "-b:a", "128k", "-af", "apad", "-t", f"{d:.2f}", out])
    return out


def make_video(script, voice="arjun", rate="+0%", progress=None, workdir=None, shrink=True):
    wd = workdir or tempfile.mkdtemp(prefix="vid_")
    slides, title = script["slides"], script.get("title", "")
    clips = []
    for i, s in enumerate(slides, 1):
        if progress: progress(f"🎬 स्लाइड {i}/{len(slides)} बन रही है…")
        a = tts(s["narration"], f"{wd}/a{i}.mp3", voice, rate)
        bg = slide_png(s, i, len(slides), title, f"{wd}/s{i}.png")
        pic = get_image(s.get("image_prompt", s.get("heading", "")), f"{wd}/p{i}.jpg")
        clips.append(slide_clip(bg, pic, a, f"{wd}/c{i}.mp4", i))
    lst = f"{wd}/list.txt"
    open(lst, "w").write("".join(f"file '{c}'\n" for c in clips))
    out = f"{wd}/video.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out])
    # Telegram bot upload limit is 50 MB
    if shrink and os.path.getsize(out) > 48 * 1024 * 1024:
        small = f"{wd}/video_small.mp4"
        run(["ffmpeg", "-y", "-i", out, "-vf", "scale=854:480", "-c:v", "libx264", "-crf", "30",
             "-preset", "veryfast", "-c:a", "aac", "-b:a", "96k", small])
        out = small
    full_script = "\n\n".join(f"[{i}] {s['heading']}\n{s['narration']}" for i, s in enumerate(slides, 1))
    return out, full_script


# =====================================================================
# Smart Exam Academy style (learned from the channel's own videos)
#  A) STORY / DOCUMENTARY (e.g. "चंड अशोक से देवानांप्रिय अशोक", ~13 min):
#     hook ("कभी उन्हें चंड अशोक कहते थे…") → background → turning point →
#     cliff-hanger lines ("ये जानने के लिए अगले हिस्से में चलिए") → quotes from sources →
#     legacy → "लाइक, शेयर, सब्सक्राइब". Full-screen pictures, slow zoom, caption strip.
#  B) CHAPTER ONE-SHOT (e.g. "मानव रोग एवं स्वास्थ्य Chapter 13", ~1h20m):
#     intro ("PDF का लिंक डिस्क्रिप्शन में है") → भाग 1 संपूर्ण हिंदी अर्थ
#     (English term → "यानी" हिंदी अर्थ → परिभाषा → उदाहरण → "याद रखें" line) →
#     भाग 2 MCQ (प्रश्न, 4 विकल्प, सोचने का समय, उत्तर + कारण) → भाग 3 लघु उत्तरीय →
#     भाग 4 दीर्घ उत्तरीय (प्रश्न + पूरा उत्तर) → summary + CTA.
# =====================================================================

STORY_PROMPT = """You write documentary-style history/GK story videos for the Hindi YouTube channel "Smart Exam Academy".
Topic: "{topic}". Make {n} scenes. Style rules:
- Scene 1 = a gripping hook (a contrast or mystery), e.g. "कभी उन्हें चंड अशोक कहते थे… और फिर…".
- Tell it chronologically like a storyteller: background, conflict, turning point, result, legacy.
- Every 3-4 scenes end with a cliff-hanger line like "आगे क्या हुआ? ये जानने के लिए अगले हिस्से में चलिए।"
- Use real dates, places, names, quotes from primary sources where they exist; say "मान्यता है" / "कहा जाता है" for uncertain facts.
- Add 1-2 exam facts naturally ("परीक्षा के लिए याद रखें: …").
- Last scene: lesson of the story + "वीडियो अच्छा लगे तो लाइक, शेयर और चैनल को सब्सक्राइब कीजिए।"
Return JSON {{"title": str (YouTube title, Hindi + English mix, max 90 chars),
"slides": [{{"heading": str (max 7 Hindi words, shown as caption), "points": [],
"narration": str (90-140 spoken Hindi words, Devanagari, numbers in words),
"image_prompt": str (English, cinematic historically accurate painting of this scene, no text)}}]}}"""


def make_story(ai, topic, n=12):
    d = json.loads(ai(STORY_PROMPT.format(topic=topic, n=n), as_json=True))
    return d if isinstance(d, dict) else {"title": topic, "slides": d}


ONESHOT_PARTS = {
    "terms": """For the chapter "{topic}" ({level}) write PART 1 "संपूर्ण हिंदी अर्थ": the {n} most important terms.
Each line you write is shown on screen AND read aloud one by one, so keep lines short, clear, exam-ready Hindi (Devanagari).
Return JSON {{"slides": [{{"en": "English term", "hi": "हिंदी अर्थ (1-3 words)",
"points": [3-4 short Hindi sentences (max 14 words each): definition, cause/feature, example],
"remember": "one short याद रखें line, max 12 words (a fact or trick)",
"image_prompt": "English: one clear object/illustration for this term, no text"}}]}}""",
    "mcq": """For the chapter "{topic}" ({level}) write PART 2: {n} important exam MCQs (PYQ-style, mix easy/medium/hard).
Return JSON {{"slides": [{{"question": "<question in Hindi>", "options": ["4 short options in Hindi, no letters"],
"answer_letter": "A|B|C|D", "explain": [2 short Hindi sentences explaining the answer (max 14 words each)],
"remember": "one short याद रखें trick line, max 12 words",
"image_prompt": "English: one clear object/illustration for this question, no text"}}]}}""",
    "short": """For the chapter "{topic}" ({level}) write PART 3 "लघु उत्तरीय प्रश्न": {n} short-answer questions.
Return JSON {{"slides": [{{"question": "<question in Hindi>",
"points": [3-4 items {{"text": "on-screen point, max 12 Hindi words", "say": "spoken explanation of this point, 1-2 Hindi sentences"}}],
"remember": "one short याद रखें line, max 12 words", "image_prompt": "English diagram/object, no text"}}]}}""",
    "long": """For the chapter "{topic}" ({level}) write PART 4 "दीर्घ उत्तरीय प्रश्न": {n} long-answer questions.
Return JSON {{"slides": [{{"question": "<question in Hindi>",
"points": [5-6 items {{"text": "on-screen heading/point, max 12 Hindi words", "say": "spoken exam answer for this point, 2-3 Hindi sentences"}}] (cover भूमिका, मुख्य बिंदु, निष्कर्ष),
"remember": "one short याद रखें line, max 12 words", "image_prompt": "English diagram/object, no text"}}]}}""",
}
PART_TITLES = {"terms": "भाग 1 · संपूर्ण हिंदी अर्थ", "mcq": "भाग 2 · महत्वपूर्ण MCQ",
               "short": "भाग 3 · लघु उत्तरीय प्रश्न", "long": "भाग 4 · दीर्घ उत्तरीय प्रश्न"}


PARTS_CH = {"terms": "भाग 1 : संपूर्ण हिंदी अर्थ", "mcq": "भाग 2 : वस्तुनिष्ठ प्रश्न",
            "short": "भाग 3 : लघु उत्तरीय प्रश्न", "long": "भाग 4 : दीर्घ उत्तरीय प्रश्न"}


def _shape(k, s, qno):
    """AI के उत्तर को चैनल-स्लाइड के खानों में बदलो (पुराने ढाँचे से भी काम चले)।"""
    s = dict(s); s["part"] = PARTS_CH[k]
    if k == "terms":
        s["kind"] = "term"
        if not s.get("en"):
            m = re.match(r"\s*(.+?)\s*\((.+)\)\s*$", s.get("heading", ""))
            if m: s["en"], s["hi"] = m.group(1), m.group(2)
            else: s["hi"] = s.get("heading", "")
    elif k == "mcq":
        s["kind"] = "mcq"; s["qno"] = qno
        s["question"] = s.get("question") or re.sub(r"^\s*प्रश्न\s*[:：]\s*", "", s.get("heading", ""))
        s["options"] = s.get("options") or s.get("points", [])[:4]
        L = (s.get("answer_letter") or "").strip().upper()[:1]
        if L not in "ABCD" or not L:
            m = re.search(r"\(?([A-Da-d])\)", s.get("answer", "")); L = m.group(1).upper() if m else ""
        s["answer_letter"] = L
        if not s.get("explain"):
            why = s.get("narration", "").split("क्योंकि", 1)
            s["explain"] = [("क्योंकि" + why[1]).strip()[:160]] if len(why) > 1 else []
        s["options"] = [re.sub(r"^\(?[A-Da-d]\)?[\.\):]?\s*", "", str(o)) for o in s["options"]]
    else:
        s["kind"] = "qa"; s["question"] = s.get("question") or s.get("heading", "")
    return s


def make_oneshot(ai, topic, level="SSC, Railway, Bihar University", sizes=None, progress=None):
    sizes = sizes or {"terms": 8, "mcq": 15, "short": 4, "long": 2}
    meta = {}
    try:
        meta = json.loads(ai(f'For the exam chapter "{topic}" return JSON {{"series": "<subject in Hindi> सीरीज़ (e.g. जीव विज्ञान सीरीज़)", '
                             '"chapter_no": number or null, "title": "<clean Hindi chapter name without number>", "en": "<English chapter name>"}', as_json=True))
    except Exception: pass
    m_ = re.search(r"(अध्याय|chapter|ch\.?)\s*(\d+)", topic, re.I)
    chno = (m_.group(2) if m_ else None) or meta.get("chapter_no")
    clean = meta.get("title") or re.sub(r"(अध्याय|chapter|ch\.?)\s*\d+\s*[:\-–|]?", "", topic, flags=re.I).strip() or topic
    label = f"अध्याय {chno} : {clean}" if chno else clean
    slides = [{"kind": "intro", "series": meta.get("series") or "सामान्य अध्ययन सीरीज़", "chapter_no": chno, "title": clean,
               "heading": clean, "points": [], "parts": [PARTS_CH[k] for k in sizes if sizes[k]],
               "narration": f"नमस्कार दोस्तों, स्मार्ट एग्ज़ाम एकेडमी में आपका स्वागत है। आज हम {clean} का पूरा वन शॉट रिवीजन करेंगे। "
                            "इस वीडियो की PDF का लिंक डिस्क्रिप्शन में है। इस वीडियो में हम ये भाग पढ़ेंगे।",
               "image_prompt": f"{meta.get('en') or 'education'}, main symbolic objects, 3D icons"}]
    for k, n in sizes.items():
        if not n: continue
        if progress: progress(f"✍️ {PART_TITLES[k]} लिख रहा हूँ…")
        d = json.loads(ai(ONESHOT_PARTS[k].format(topic=topic, level=level, n=n), as_json=True))
        part = d.get("slides", d) if isinstance(d, dict) else d
        slides.append({"heading": PARTS_CH[k], "points": [], "kind": "section",
                       "narration": f"तो चलिए अब शुरू करते हैं {PARTS_CH[k].replace(':', '—')}।",
                       "image_prompt": f"{meta.get('en') or 'education'}, " + {"terms": "open book with glowing icons", "mcq": "quiz question mark and checklist",
                                                                                  "short": "student writing answers in notebook", "long": "detailed study notes and books"}[k]})
        for qi, s in enumerate(part, 1):
            slides.append(_shape(k, s, qi))
    slides.append({"kind": "bullets", "part": "", "heading": "रिवीजन पूरा!", "points": ["PDF लिंक डिस्क्रिप्शन में", "कमेंट में अपना स्कोर बताइए", "लाइक · शेयर · सब्सक्राइब"],
                   "narration": f"तो दोस्तों, आज हमने {clean} का पूरा रिवीजन कर लिया। MCQ में आपके कितने सही हुए, कमेंट में ज़रूर बताइए। "
                                "वीडियो अच्छा लगा हो तो लाइक, शेयर और चैनल को सब्सक्राइब कीजिए। धन्यवाद।",
                   "image_prompt": "happy Indian students celebrating success with books"})
    return {"title": f"{clean} | One Shot Revision | MCQ & Important Questions", "chapter_label": label, "slides": slides}


SECTION_CSS = f"""@page {{ size:{W}px {H}px; margin:0 }} body {{ margin:0; width:{W}px; height:{H}px;
 background:linear-gradient(135deg,#ffd54f,#ff8f00); font-family:'Noto Sans Devanagari',sans-serif; color:#0b1d51;
 display:flex; align-items:center; justify-content:center; text-align:center }}
 h1 {{ font-size:72px; margin:0 }} .b {{ position:absolute; top:24px; left:40px; font-size:24px; font-weight:700 }}"""


def section_png(title, out_png):
    from weasyprint import HTML
    pdf = out_png[:-4] + ".pdf"
    HTML(string=f"<html><head><meta charset='utf-8'><style>{SECTION_CSS}</style></head><body>"
                f"<div class='b'>Smart Exam Academy</div><h1>{html.escape(title)}</h1></body></html>").write_pdf(pdf)
    run(["pdftoppm", "-png", "-singlefile", "-scale-to-x", str(W), "-scale-to-y", str(H), pdf, out_png[:-4]])
    return out_png


def caption_png(text, out_png):
    """transparent bottom caption strip for story scenes"""
    from weasyprint import HTML
    css = (f"@page {{ size:{W}px 120px; margin:0 }} body {{ margin:0; width:{W}px; height:120px; background:rgba(0,0,0,0.62);"
           "font-family:'Noto Sans Devanagari',sans-serif; color:#fff; display:flex; align-items:center; padding:0 40px; box-sizing:border-box }"
           ".t { font-size:40px; font-weight:700; border-left:8px solid #ffd54f; padding-left:16px }"
           ".b { margin-left:auto; color:#ffd54f; font-size:22px; font-weight:700 }")
    pdf = out_png[:-4] + ".pdf"
    HTML(string=f"<html><head><meta charset='utf-8'><style>{css}</style></head><body><div class='t'>{html.escape(text)}</div>"
                f"<div class='b'>Smart Exam Academy</div></body></html>").write_pdf(pdf)
    run(["pdftoppm", "-png", "-singlefile", "-scale-to-x", str(W), "-scale-to-y", "120", pdf, out_png[:-4]])
    return out_png


def story_clip(pic, cap, audio, out, idx):
    """full-screen picture with slow Ken-Burns zoom + caption strip"""
    d = duration(audio) + 0.6
    frames = int(d * 25)
    z = ("z='min(zoom+0.0006,1.18)'" if idx % 2 else "z='if(eq(on,0),1.18,max(zoom-0.0006,1.0))'")
    fc = (f"[0:v]scale=2560:2560:force_original_aspect_ratio=increase,crop=2560:1440,"
          f"zoompan={z}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps=25[bg];"
          f"[bg][1:v]overlay=0:{H-120}:shortest=1,format=yuv420p,fade=t=in:st=0:d=0.5,fade=t=out:st={d-0.5:.2f}:d=0.5[v]")
    run(["ffmpeg", "-y", "-loop", "1", "-t", f"{d:.2f}", "-i", pic, "-loop", "1", "-t", f"{d:.2f}", "-i", cap, "-i", audio,
         "-filter_complex", fc, "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
         "-r", "25", "-c:a", "aac", "-b:a", "128k", "-af", "apad", "-t", f"{d:.2f}", out])
    return out


def section_clip(png, audio, out):
    d = duration(audio) + 0.8
    run(["ffmpeg", "-y", "-loop", "1", "-t", f"{d:.2f}", "-i", png, "-i", audio, "-vf",
         f"zoompan=z='min(zoom+0.0007,1.08)':d={int(d*25)}:s={W}x{H}:fps=25,format=yuv420p,fade=t=in:st=0:d=0.4",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-r", "25", "-c:a", "aac", "-b:a", "128k",
         "-af", "apad", "-t", f"{d:.2f}", out])
    return out


def make_any_video(script, style="slides", voice="arjun", rate="+0%", progress=None, shrink=True):
    """style: 'slides' (text left + animated picture right) or 'story' (full-screen picture + caption)."""
    wd = tempfile.mkdtemp(prefix="vid_")
    slides, title = script["slides"], script.get("title", "")
    clips, t0 = [], 0.0
    script.setdefault("part", "फटाफट रिवीज़न")
    for i, s in enumerate(slides, 1):
        if progress and (i == 1 or i % 5 == 0): progress(f"🎬 सीन {i}/{len(slides)} बन रहा है…")
        if style != "story":
            import academy
            if s.get("kind") not in ("intro", "section"): s.setdefault("part", script.get("part", ""))
            chap = script.get("chapter_label", title.split("|")[0].strip())
            if s.get("reuse_pic") and os.path.exists(f"{wd}/r{i-1}.png"):
                shutil.copy(f"{wd}/r{i-1}.png", f"{wd}/r{i}.png")
            else:
                src = get_image(s.get("image_prompt", s.get("heading", "")) + ", single subject isolated on plain dark navy blue background, centered",
                                f"{wd}/p{i}.jpg")
                academy.ring_pic(src, f"{wd}/r{i}.png")
            st = academy.steps(s)
            prev = None
            for j, (rv, say, pad) in enumerate(st):
                aj = tts(say, f"{wd}/a{i}_{j}.mp3", voice, rate)
                dur = duration(aj) + pad + 0.1
                cur = academy.render(s, chap, f"{wd}/s{i}_{j}.png", rv)
                dl = academy.delta(prev, cur, f"{wd}/d{i}_{j}.png") if prev else None
                clips.append(academy.seg_clip(prev or cur, dl, f"{wd}/r{i}.png", aj, f"{wd}/c{i}_{j}.mp4", t0, wd, dur,
                                              first=j == 0, last=j == len(st) - 1))
                t0 += dur
                prev = cur
            continue
        a = tts(s.get("narration", s.get("heading", "")), f"{wd}/a{i}.mp3", voice, rate)
        if s.get("kind") == "section":
            clips.append(section_clip(section_png(s["heading"], f"{wd}/s{i}.png"), a, f"{wd}/c{i}.mp4")); continue
        pic = f"{wd}/p{i-1}.jpg" if s.get("reuse_pic") and os.path.exists(f"{wd}/p{i-1}.jpg") else \
            get_image(s.get("image_prompt", s.get("heading", "")), f"{wd}/p{i}.jpg")
        if s.get("reuse_pic"): run(["cp", pic, f"{wd}/p{i}.jpg"]); pic = f"{wd}/p{i}.jpg"
        if style == "story":
            clips.append(story_clip(pic, caption_png(s.get("heading", ""), f"{wd}/cap{i}.png"), a, f"{wd}/c{i}.mp4", i))
        else:
            clips.append(slide_clip(slide_png(s, i, len(slides), title, f"{wd}/s{i}.png"), pic, a, f"{wd}/c{i}.mp4", i))
    lst = f"{wd}/list.txt"
    open(lst, "w").write("".join(f"file '{c}'\n" for c in clips))
    out = f"{wd}/video.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out])
    if shrink and os.path.getsize(out) > 48 * 1024 * 1024:
        small = f"{wd}/video_small.mp4"
        run(["ffmpeg", "-y", "-i", out, "-vf", "scale=854:480", "-c:v", "libx264", "-crf", "30", "-preset", "veryfast",
             "-c:a", "aac", "-b:a", "96k", small])
        out = small
    full = "\n\n".join(f"[{i}] {s.get('heading') or s.get('question') or s.get('en','')}\n" +
                         " ".join(x[1] for x in __import__('academy').steps(s)) for i, s in enumerate(slides, 1))
    return out, full, wd


THUMB_CSS = f"""@page {{ size:{W}px {H}px; margin:0 }} body {{ margin:0; width:{W}px; height:{H}px; position:relative;
 font-family:'Noto Sans Devanagari',sans-serif; background:#0b1d51; overflow:hidden }}
 img {{ position:absolute; right:0; top:0; width:{H}px; height:{H}px; object-fit:cover }}
 .t {{ position:absolute; left:40px; top:90px; width:490px; font-size:62px; line-height:1.15; font-weight:800; color:#fff;
 text-shadow:4px 4px 0 #000 }} .y {{ color:#ffd54f }} .b {{ position:absolute; left:40px; bottom:40px; background:#e53935;
 color:#fff; font-size:34px; font-weight:800; padding:10px 24px; border-radius:10px }}"""


def thumbnail_pro(ai, topic, title, wd, kind="oneshot"):
    """चैनल जैसी थंबनेल: बाएँ-दाएँ AI तस्वीरें, अध्याय रिबन, बड़ा पीला शीर्षक, English उपशीर्षक, MCQ बॉक्स, परीक्षा पट्टी, 100% सील।"""
    import thumb
    info = {}
    try:
        info = json.loads(ai(f"YouTube thumbnail for Hindi exam-prep video on '{topic}'. Return JSON "
                             '{"en": short English title (max 32 chars), "left": English image prompt of the main subject, '
                             '"right": English image prompt of a second related subject (person/object), both on dark blue background}',
                             as_json=True))
    except Exception: traceback.print_exc()
    pics = [get_image(info.get("left") or topic, f"{wd}/thL.jpg"),
            get_image(info.get("right") or (topic + " related scene"), f"{wd}/thR.jpg")]
    m_ = re.search(r"(अध्याय|chapter|ch\.?)\s*(\d+)", topic, re.I)
    clean = re.sub(r"(अध्याय|chapter|ch\.?)\s*\d+\s*[:\-–|]?", "", topic, flags=re.I).strip() or topic
    opts = {"story": dict(band="पूरी कहानी हिंदी में", boxes=("STORY", "आसान भाषा|पूरा इतिहास")),
            "slides": dict(band="फटाफट रिवीज़न", boxes=("MCQ", "Important|Questions"))}.get(kind, {})
    return thumb.make(clean, f"{wd}/thumb.jpg", en=(info.get("en") or "")[:40],
                      chapter=f"अध्याय {m_.group(2)}" if m_ else "", pics=pics, **opts)


def thumbnail(title, pic, out_png, tag="ONE SHOT"):
    from weasyprint import HTML
    words = title.split("|")[0].strip().split()
    half = max(1, len(words) // 2)
    t = html.escape(" ".join(words[:half])) + " <span class='y'>" + html.escape(" ".join(words[half:])) + "</span>"
    pdf = out_png[:-4] + ".pdf"
    HTML(string=f"<html><head><meta charset='utf-8'><style>{THUMB_CSS}</style></head><body>"
                f"<img src='file://{pic}'><div class='t'>{t}</div><div class='b'>{html.escape(tag)}</div></body></html>").write_pdf(pdf)
    run(["pdftoppm", "-png", "-singlefile", "-scale-to-x", str(W), "-scale-to-y", str(H), pdf, out_png[:-4]])
    return out_png


def youtube_meta(ai, title, topic):
    p = (f"For a Hindi YouTube video '{title}' on '{topic}' (channel Smart Exam Academy, Bihar exam prep) write JSON "
         "{\"title\": SEO title max 95 chars Hindi+English, \"description\": 120-200 word Hindi description with chapters line "
         "'PDF लिंक: ' placeholder and 5 hashtags, \"tags\": [15 tags]}")
    try:
        return json.loads(ai(p, as_json=True))
    except Exception:
        return {"title": title, "description": "", "tags": []}
