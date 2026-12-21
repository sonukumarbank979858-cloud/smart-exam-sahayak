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
W, H = 1280, 720   # डिज़ाइन का माप (CSS); असली वीडियो OW x OH पर बनता है
IMG = 500  # right picture size
RES = int(os.environ.get("VIDEO_RES", "1080"))   # 720 / 1080 / 1440 / 2160(4K)
S = RES / 720
OW, OH = int(round(W * S)) // 2 * 2, int(round(H * S)) // 2 * 2
CRF = os.environ.get("VIDEO_CRF", "22")


def P(v): return int(round(v * S))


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


# ---- Supertonic 3 (Veer = M1) — मुख्य आवाज़; मुफ़्त, बिना सीमा, इसी मशीन पर बनती है ----
SUPERTONIC = os.environ.get("TTS_ENGINE", "supertonic").lower() == "supertonic"
ST_VOICE = os.environ.get("SUPERTONIC_VOICE", "M1")   # M1 = वीर
ST_NAMES = {"veer": "M1", "वीर": "M1", "karan": "M2", "करण": "M2", "mohan": "M3", "मोहन": "M3",
            "raghav": "M4", "राघव": "M4", "dev": "M5", "देव": "M5", "siya": "F1", "सिया": "F1",
            "neha": "F2", "नेहा": "F2", "meera": "F3", "मीरा": "F3", "riya": "F4", "रिया": "F4",
            "tara": "F5", "तारा": "F5"}
ST_LIST = "वीर, करण, मोहन, राघव, देव (पुरुष) · सिया, नेहा, मीरा, रिया, तारा (महिला)"
_ST = None


def _st_model():
    global _ST
    if _ST is None:
        from supertonic import TTS
        _ST = TTS(model="supertonic-3", auto_download=True)
    return _ST


def _supertonic(text, out, rate="+0%"):
    """पूरा टेक्स्ट Supertonic वीर (M1) आवाज़ में -> MP3 (44.1 kHz)।"""
    import numpy as np
    m = _st_model()
    style = m.get_voice_style(ST_VOICE)
    speed = round(1.05 * (1 + _pct(rate) / 100), 3)
    speed = max(0.7, min(1.6, speed))
    gap = None
    wavs = []
    for part in _chunks(text, 250):
        part = part.strip()
        if not re.search(r"\w", part):
            continue
        w, _d = m.synthesize(part, voice_style=style, lang="hi", speed=speed, total_steps=8)
        w = np.asarray(w, dtype=np.float32).reshape(-1)
        if gap is None:
            gap = np.zeros(int(0.22 * 44100), dtype=np.float32)
        wavs += [w, gap]
    if not wavs:
        raise RuntimeError("खाली टेक्स्ट")
    pcm = (np.clip(np.concatenate(wavs[:-1]), -1, 1) * 32767).astype("<i2")
    raw = out + ".pcm"
    open(raw, "wb").write(pcm.tobytes())
    run(["ffmpeg", "-y", "-f", "s16le", "-ar", "44100", "-ac", "1", "-i", raw,
         "-c:a", "libmp3lame", "-b:a", "128k", out])
    os.remove(raw)
    return out


# ---- Chirp HD+ (सोनू की अपनी साइट smartawaaz.me का सर्वर, Google Chirp 3 HD) — Supertonic न चले तो ----
CHIRP_URL = os.environ.get("CHIRP_URL", "https://sonu-awaaz.vercel.app/api/gcloud")
CHIRP_VOICE = os.environ.get("CHIRP_VOICE", "hi-IN-Chirp3-HD-Charon")


def _chirp(text, out, rate="+0%"):
    """टेक्स्ट -> MP3, सोनू के Chirp HD+ सर्वर से (PIN = secret SONU_TTS_PIN)। 1400 अक्षर प्रति अनुरोध।"""
    pin = os.environ.get("SONU_TTS_PIN", "").strip()
    if not pin: raise RuntimeError("SONU_TTS_PIN नहीं है")
    sp = str(round(max(0.7, min(1.5, 1 + _pct(rate) / 100)), 2))
    pieces = []
    for i, part in enumerate(_chunks(text, 1400)):
        part = part.strip()
        if not re.search(r"\w", part): continue
        p = f"{out}.c{i}.mp3"; last = None
        for attempt in range(4):
            try:
                r = requests.post(CHIRP_URL, timeout=120, json={"text": part, "voice": CHIRP_VOICE, "rate": sp, "pin": pin})
                if r.status_code in (400, 403, 429): raise RuntimeError(f"chirp {r.status_code}: {r.text[:150]}")
                if r.status_code == 200 and "audio" in r.headers.get("content-type", "") and len(r.content) > 500:
                    open(p, "wb").write(r.content); last = None; break
                last = RuntimeError(f"chirp {r.status_code}")
            except RuntimeError as e:
                if str(e).startswith("chirp 4"): raise
                last = e
            except Exception as e:
                last = e
            time.sleep(3 * (attempt + 1))
        if last: raise last
        pieces.append(p)
    if not pieces: raise RuntimeError("खाली टेक्स्ट")
    if len(pieces) == 1: os.replace(pieces[0], out)
    else:
        lst = out + ".ctxt"; open(lst, "w").write("".join(f"file '{os.path.abspath(x)}'\n" for x in pieces))
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c:a", "libmp3lame", "-b:a", "128k", out])
        for x in pieces: os.remove(x)
        os.remove(lst)
    return out


def tts(text, out, voice="arjun", rate="+0%", pitch="+0Hz", volume="+0%"):
    """Text -> MP3. पहले सोनू की Chirp HD+ आवाज़ (smartawaaz, PIN); न चले तो Supertonic वीर, फिर पुराना Edge रास्ता।"""
    if os.environ.get("SONU_TTS_PIN"):
        try:
            _chirp(text, out, rate)
            if POLISH:
                try: polish(out)
                except Exception as e: print("polish skipped:", e)
            return out
        except Exception as e:
            print("Chirp HD+ नहीं चला, Supertonic पर जा रहा हूँ:", e)
    if SUPERTONIC:
        try:
            _supertonic(text, out, rate)
            if POLISH:
                try: polish(out)
                except Exception as e: print("polish skipped:", e)
            return out
        except Exception as e:
            print("Supertonic भी नहीं चला, पुरानी आवाज़ पर जा रहा हूँ:", e)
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
IMG_TIMEOUT = float(os.environ.get("IMG_TIMEOUT", "30"))     # AI तस्वीर: एक कोशिश अधिकतम इतने सेकंड
NET_TIMEOUT = float(os.environ.get("IMG_NET_TIMEOUT", "10"))  # Wikipedia/Commons/Openverse: छोटा timeout
IMG_STYLE = ", vibrant detailed 3D educational illustration, cinematic lighting, rich colors, no text, no letters, no words, no labels, no watermark"
_img_cache = {}


def _gw_image(prompt, out, style=None):
    """Cloudflare FLUX (Vyom Gateway /v1/images) — तेज़ और मुफ़्त, बिना अक्षर वाली साफ़ तस्वीर।"""
    import agent
    if not agent.GTOKEN: return None
    url = agent.GATEWAY.rsplit("/chat/completions", 1)[0] + "/images"
    for _ in range(2):
        try:
            r = requests.post(url, json={"prompt": prompt + (style or IMG_STYLE)}, timeout=IMG_TIMEOUT,
                              headers={"Authorization": f"Bearer {agent.GTOKEN}"})
            if r.ok and r.headers.get("content-type", "").startswith("image") and len(r.content) > 5000:
                open(out, "wb").write(r.content); return out
            print("gw image", r.status_code, r.text[:150])
        except Exception as e:
            print("gw image err", e)
        time.sleep(2)
    return None


def badge(text, out):
    """तस्वीर न मिले तो बेमेल फ़ोटो की जगह साफ़ कार्ड: सही उत्तर/शब्द बड़े अक्षरों में (हमेशा प्रश्न से मेल)।"""
    import thumb
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (768, 768), "#0d2a6e"); d = ImageDraw.Draw(img)
    for r, c in ((380, "#123a8f"), (300, "#1a4fb5")): d.ellipse((384 - r, 384 - r, 384 + r, 384 + r), fill=c)
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        if len(cur + " " + w) > 12 and cur: lines.append(cur); cur = w
        else: cur = (cur + " " + w).strip()
    if cur: lines.append(cur)
    lines = lines[:3]
    f = thumb.fit(d, max(lines, key=len), "hi", 560, 150, 60)
    y = 384 - len(lines) * f.size * 0.65
    for ln in lines:
        thumb.ctext(img, 384, int(y), ln, f, "#ffeb3b", stroke=5, stroke_fill="#08163a"); y += f.size * 1.3
    img.save(out, quality=92); return out


def slide_label(s):
    if s.get("kind") == "mcq": return "?"      # उत्तर पहले न दिखे
    if s.get("kind") == "term": return s.get("hi") or s.get("en") or ""
    return (s.get("heading") or "")[:30]


def slide_subject(s):
    """स्लाइड/प्रश्न से मेल खाती तस्वीर का English विषय। image_prompt English हो तो वही; वरना प्रश्न + सही उत्तर से AI बनाए।"""
    p = str(s.get("image_prompt") or "")
    if len(re.findall(r"[A-Za-z]", p)) >= 6: return p
    txt = s.get("question") or s.get("heading") or ""
    if s.get("kind") == "mcq": txt = "Question (picture its subject, do NOT reveal the answer): " + txt
    elif s.get("kind") == "term": txt = f"{s.get('en','')} {s.get('hi','')}"
    try:
        import agent
        out = agent.simple("Give ONLY a short English phrase (3-8 words) naming one concrete thing to picture for this exam slide, "
                           f"e.g. 'Emperor Ashoka statue', 'human heart anatomy'. Slide: {txt}").strip().strip('"\'.')
        out = re.sub(r"[^A-Za-z0-9 ,'-]", "", out.splitlines()[0])[:80]
        if len(out) > 4: s["image_prompt"] = out; return out
    except Exception as e: print("slide_subject AI err", str(e)[:120])
    en = _query(" ".join(str(s.get(f, "")) for f in ("en", "question", "heading")), 4)
    return en if en and len(en) >= 3 else ""


def _wiki_image(prompt, out):
    """विषय के Wikipedia पेज की मुख्य तस्वीर (random चार्ट नहीं)।"""
    q = " ".join(re.sub(r"[^A-Za-z0-9 ]", " ", prompt).split()[:5])
    if not q: return None
    r = requests.get("https://en.wikipedia.org/w/api.php", timeout=NET_TIMEOUT, headers={"User-Agent": "SmartExamSahayak/1.0"},
                     params={"action": "query", "format": "json", "generator": "search", "gsrsearch": q, "gsrlimit": 3,
                             "prop": "pageimages", "piprop": "thumbnail", "pithumbsize": 800}).json()
    pages = sorted((r.get("query", {}).get("pages", {}) or {}).values(), key=lambda p: p.get("index", 9))
    stop = {"the", "of", "and", "a", "an", "in", "on", "with", "for", "to", "indian", "ancient", "statue", "illustration", "map", "image"}
    want = [w for w in q.lower().split() if w not in stop and len(w) > 2]
    def ok(pg):   # शीर्षक में विषय के ज़्यादातर शब्द हों, वरना बेमेल फ़ोटो (जैसे अभिनेता) आ जाती है
        t = pg.get("title", "").lower()
        return want and sum(w in t for w in want) >= max(1, (len(want) + 1) // 2)
    pages = [p for p in pages if ok(p)][:1]
    for pg in pages:
        u = (pg.get("thumbnail") or {}).get("source", "")
        if u and not re.search(r"(chart|graph|plot|map|logo|flag|svg|table|diagram_of)", u, re.I):
            if _save_square(u, out): return out
    return None


def get_image(prompt, out, wiki=True, wq=None, label=None, blank=True, hi=None, style=None):
    """तस्वीर: AI (FLUX → pollinations) → Wikipedia → Wikimedia Commons → Openverse → हिंदी Wikipedia (hi = हिंदी प्रश्न)
    → label वाला कार्ड → (blank=True हो तो) सादा रंग। blank=False पर कुछ न मिले तो None (बुलाने वाला थीम-चिह्न लगाए)।"""
    if re.search(r"[\u0900-\u097F]", prompt):     # हिंदी prompt से तस्वीर में बिगड़े अक्षर आते हैं
        prompt = re.sub(r"[\u0900-\u097F]+", " ", prompt).strip(" ,") or "education study books"
    key = prompt.strip().lower() + ("|" + style if style else "")
    if key in _img_cache and os.path.exists(_img_cache[key]):
        shutil.copy(_img_cache[key], out); return out
    got = _gw_image(prompt, out, style)
    for k in range(POLL_TRIES if not got else 0):   # pollinations: धीमा/सीमित — कम कोशिश, छोटा timeout
        if got: break
        if k: time.sleep(4 + random.randint(0, 4))
        try:
            url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt + (style or IMG_STYLE))
                   + f"?width=768&height=768&nologo=true&seed={random.randint(1, 99999)}")
            r = requests.get(url, timeout=IMG_TIMEOUT)
            if r.ok and r.headers.get("content-type", "").startswith("image") and _valid_img(r.content):
                with open(out, "wb") as fh: fh.write(r.content)
                got = out
        except Exception: pass
    if not got and not wiki: return None
    for fn, q in ((_wiki_image, wq or prompt), (_commons_image, wq or prompt), (_openverse_image, wq or prompt),
                  (_hiwiki_image, hi)):
        if got or not q: continue
        try: got = fn(q, out)
        except Exception as e: print("img source err", fn.__name__, str(e)[:120]); got = None
    if not got and label:
        try: got = badge(label, out)
        except Exception: traceback.print_exc()
    if not got:
        if not blank: return None
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x1e88e5:s=768x768", "-frames:v", "1", out])
    _img_cache[key] = out
    return out


POLL_TRIES = int(os.environ.get("POLL_TRIES", "2"))
_UA = {"User-Agent": "SmartExamSahayak/1.0 (Telegram education bot; github.com/sonukumarbank979858-cloud/smart-exam-sahayak)"}


def _valid_img(b):
    try:
        from PIL import Image
        import io
        im = Image.open(io.BytesIO(b)); im.load()
        return min(im.size) >= 200
    except Exception: return False


def _save_square(url_or_bytes, out, size=768):
    """तस्वीर लाकर 768x768 वर्ग (पोर्ट्रेट हो तो ऊपर का हिस्सा — चेहरा न कटे) JPG में। ग़लत/छोटी हो तो False।"""
    from PIL import Image
    import io
    b = url_or_bytes
    if isinstance(b, str):
        r = requests.get(b, timeout=NET_TIMEOUT, headers=_UA)
        if not r.ok: return False
        b = r.content
    try:
        im = Image.open(io.BytesIO(b)); im.load()
    except Exception: return False
    if min(im.size) < 200: return False
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA"); bg = Image.new("RGBA", im.size, (255, 255, 255, 255)); bg.alpha_composite(im); im = bg
    im = im.convert("RGB")
    s = min(im.size)
    x = (im.width - s) // 2
    y = int((im.height - s) * 0.2) if im.height > im.width else (im.height - s) // 2
    im.crop((x, y, x + s, y + s)).resize((size, size), Image.LANCZOS).save(out, quality=90)
    return True


_BAD_FILE = re.compile(r"(chart|graph|plot|logo|flag|\.svg|table|diagram_of|map_of|signature|icon|coat_of_arms|\.pdf|\.djvu|\.tif)", re.I)
_STOP = {"the", "of", "and", "a", "an", "in", "on", "with", "for", "to", "indian", "ancient", "statue", "illustration", "image",
         "single", "subject", "isolated", "plain", "dark", "navy", "blue", "background", "centered", "photo", "picture"}


def _query(prompt, n=5):
    """English खोज-शब्द (बेकार शब्द हटाकर, अधिकतम n)।"""
    ws = [w for w in re.sub(r"[^A-Za-z0-9 ]", " ", str(prompt or "")).split() if w.lower() not in _STOP]
    return " ".join(ws[:n])


def _commons_image(prompt, out):
    """Wikimedia Commons (बिना key) — फ़ाइल-खोज, बेमेल फ़ाइलें (नक्शे/लोगो/चार्ट/SVG) छोड़कर पहली फ़ोटो।"""
    q = _query(prompt)
    if not q: return None
    r = requests.get("https://commons.wikimedia.org/w/api.php", timeout=NET_TIMEOUT, headers=_UA,
                     params={"action": "query", "format": "json", "generator": "search", "gsrsearch": f"filetype:bitmap {q}",
                             "gsrnamespace": 6, "gsrlimit": 6, "prop": "imageinfo", "iiprop": "url|mime", "iiurlwidth": 800}).json()
    pages = sorted((r.get("query", {}).get("pages", {}) or {}).values(), key=lambda p: p.get("index", 9))
    for pg in pages:
        ii = (pg.get("imageinfo") or [{}])[0]
        u = ii.get("thumburl") or ii.get("url", "")
        if not u or _BAD_FILE.search(pg.get("title", "") + " " + u): continue
        if not str(ii.get("mime", "image/jpeg")).startswith(("image/jpeg", "image/png", "image/webp")): continue
        if _save_square(u, out): return out
    return None


def _openverse_image(prompt, out):
    """Openverse (CC लाइसेंस तस्वीरें, बिना key)।"""
    q = _query(prompt)
    if not q: return None
    r = requests.get("https://api.openverse.org/v1/images/", timeout=NET_TIMEOUT, headers=_UA,
                     params={"q": q, "page_size": 5, "mature": "false"}).json()
    for res in (r.get("results") or [])[:5]:
        u = res.get("thumbnail") or res.get("url")
        if not u or _BAD_FILE.search(str(res.get("title", "")) + " " + u): continue
        if _save_square(u, out): return out
    return None


_HI_STOP = set("का की के को में से है हैं था थी थे और या पर कौन कौन-सा कौन-सी कौनसा किस किसे किसने किसको क्या कब कहाँ कहां "
               "कैसे कितने कितना निम्न निम्नलिखित सबसे अधिक कम होता होती होते गया गई गए किया द्वारा लिए एक यह वह इस उस "
               "भारत भारतीय प्रश्न सही उत्तर बताइए देता देती देते जाता जाती जाते".split())


def _hiwiki_image(text, out):
    """हिंदी प्रश्न के मुख्य शब्दों से हिंदी Wikipedia पेज की मुख्य तस्वीर (AI/English विषय न मिले तब)।"""
    words = [w for w in re.findall(r"[\u0900-\u097F]+(?:-[\u0900-\u097F]+)?", str(text or "")) if w not in _HI_STOP and len(w) > 1]
    if not words: return None
    def ok(pg):   # पेज के शीर्षक में प्रश्न का कोई मुख्य शब्द हो, वरना बेमेल तस्वीर (जैसे फल की दुकान)
        t = pg.get("title", "").replace("-", " ")
        return any(w.replace("-", " ") in t for w in words[:4] if len(w) > 2)
    for q in (" ".join(words[:4]), " ".join(words[:2])):
        r = requests.get("https://hi.wikipedia.org/w/api.php", timeout=NET_TIMEOUT, headers=_UA,
                         params={"action": "query", "format": "json", "generator": "search", "gsrsearch": q, "gsrlimit": 5,
                                 "prop": "pageimages", "piprop": "thumbnail", "pithumbsize": 800}).json()
        for pg in sorted((r.get("query", {}).get("pages", {}) or {}).values(), key=lambda p: p.get("index", 9)):
            u = (pg.get("thumbnail") or {}).get("source", "")
            if u and ok(pg) and not _BAD_FILE.search(u) and _save_square(u, out): return out
    return None


# ---- प्रश्न के अनुसार दाएँ तस्वीर (सभी 8 थीम + Shorts) ----
IMG_CACHE = os.path.join(os.environ.get("DATA_DIR", "data"), "img_cache")
# चैनल की पसंदीदा शैली (अध्याय 16 पारिस्थितिकी वीडियो जैसी): दाएँ घेरे में तैरती 3D वस्तु
IMG_MODE = os.environ.get("IMG_MODE", "ai3d")
AI3D_STYLE = (", single 3D isometric diorama miniature of this subject, highly detailed realistic 3D render, "
              "one centered object isolated on a plain solid dark navy blue background (#0e2048), soft studio lighting, "
              "subtle shadow, no frame, no text, no letters, no words, no labels, no watermark")


def slide_image(s, out, theme=None, view=None):
    """एक स्लाइड/प्रश्न की दाएँ वाली तस्वीर — कभी fail नहीं होती। (imgfind.py में पूरा तरीका)
    view: 'q' = प्रश्न-दृश्य (विषय की तस्वीर, उत्तर न खुले) | 'a' = उत्तर-दृश्य (सही उत्तर की तस्वीर)।
    None = MCQ में 'q', बाक़ी में 'a'। खोज सही *उत्तर* से: AI से English Wikipedia नाम, या हिंदी Wikipedia/Wikidata
    से English नाम → Wikipedia लेख की मुख्य फ़ोटो (high-res) → Commons → Openverse → आख़िर में AI-चित्र।
    छोटी/लोगो/SVG/नक्शा/बेमेल तस्वीरें अस्वीकार; डिस्क cache data/img_cache/v2। कुछ न मिले → थीम का विषय-चिह्न।
    s['pic_source'] = 'cache' | 'net' | 'emblem'; s['pic_info'][view] = {src, entity, name, page}।
    IMG_MODE=ai3d (डिफ़ॉल्ट): पहले चैनल-शैली का AI 3D चित्र (गहरे नीले सादे पृष्ठभूमि पर अकेली 3D वस्तु — घेरे में तैरती)।"""
    if IMG_MODE == "ai3d":
        try:
            subj = slide_subject(s)
            style = AI3D_STYLE
            try:                                            # प्रीमियम थीम: पृष्ठभूमि उसी विषय-रंग की, ताकि तस्वीर स्लाइड में घुल जाए
                import slidethemes
                pb = slidethemes.get(theme or s.get("_theme")).get("pic_bg") if (theme or s.get("_theme")) else None
                if pb: style = AI3D_STYLE.replace("plain solid dark navy blue background (#0e2048)", pb) + \
                    ", object placed in the right-center of the frame, cinematic rim light, premium glossy look"
            except Exception: pass
            if subj and get_image(subj, out, wiki=False, blank=False, style=style) and os.path.getsize(out) > 1000:
                s["pic_source"] = "ai3d"; s.setdefault("pic_info", {})[view or "q"] = {"src": "ai3d", "entity": subj}
                return out
        except Exception as e:
            print("ai3d image err", str(e)[:200])
    try:
        import imgfind
        v = view or imgfind.default_view(s)
        cd = os.path.join(IMG_CACHE, "v2"); os.makedirs(cd, exist_ok=True)
        info = imgfind.find(s, out, v, cache=cd)
        if info and os.path.exists(out) and os.path.getsize(out) > 1000:
            s["pic_source"] = "cache" if info.get("cached") else "net"
            s.setdefault("pic_info", {})[v] = {k: info.get(k) for k in ("src", "entity", "name", "page")}
            return out
    except Exception as e:
        print("slide_image err", str(e)[:200])
    import slidethemes
    try: slidethemes.emblem(theme or s.get("_theme") or slidethemes.DEFAULT, out)
    except Exception:
        from PIL import Image
        Image.new("RGB", (768, 768), "#1a2e7c").save(out)
    s["pic_source"] = "emblem"
    return out


def _same_file(a, b):
    try: return open(a, "rb").read() == open(b, "rb").read()
    except Exception: return False


def has_answer_view(s):
    """MCQ जिसका सही उत्तर पता है → उत्तर खुलने पर तस्वीर बदलती है (प्रश्न: विषय → उत्तर: उत्तर की तस्वीर)।"""
    if IMG_MODE == "ai3d": return False          # चैनल शैली: हर प्रश्न की एक ही 3D तस्वीर
    import imgfind
    return s.get("kind") in ("mcq", "mcq_q") and bool(imgfind.answer_text(s))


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
    run(["pdftoppm", "-png", "-singlefile", "-scale-to-x", str(OW), "-scale-to-y", str(OH), pdf, out_png[:-4]])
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
    fc = (f"[1:v]scale={P(1500)}:{P(1500)},{z}:d={frames}:s={P(IMG)}x{P(IMG)}:fps=25,"
          f"format=yuva420p,fade=t=in:st=0:d=0.6:alpha=1[p];"
          f"[0:v][p]overlay={P(W-IMG-50)}:{P((H-IMG)//2)}:shortest=1,format=yuv420p,"
          f"fade=t=in:st=0:d=0.3,fade=t=out:st={d-0.3:.2f}:d=0.3[v]")
    run(["ffmpeg", "-y", "-loop", "1", "-t", f"{d:.2f}", "-i", bg, "-i", pic, "-i", audio,
         "-filter_complex", fc, "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-preset", "veryfast",
         "-crf", CRF, "-r", "25", "-c:a", "aac", "-b:a", "128k", "-af", "apad", "-t", f"{d:.2f}", out])
    return out


def make_video(script, voice="arjun", rate="+0%", progress=None, workdir=None, shrink=False):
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
    "terms": """For the chapter "{topic}" ({level}) write PART 1 "संपूर्ण हिंदी अर्थ": {n} important terms of this chapter{avoid}.
Cover the whole chapter in syllabus order (basic words, diseases/processes/names, scientific words, organs, causes, examples).
Each line is shown on screen AND read aloud like a teacher explaining slowly, in clear exam-ready Hindi (Devanagari).
Return JSON {{"slides": [{{"en": "English term", "hi": "हिंदी अर्थ (1-3 words)",
"points": [4 items {{"text": "on-screen point, max 12 Hindi words", "say": "teacher-style spoken explanation of this point, 2 Hindi sentences"}}] (meaning, explanation, feature/cause, example),
"remember": "one short याद रखें line, max 12 words (a fact or trick)",
"image_prompt": "English: one clear object/illustration for this term, no text"}}]}}""",
    "mcq": """For the chapter "{topic}" ({level}) write PART 2: {n} important exam MCQs{avoid} (PYQ-style, mix easy/medium/hard).
Return JSON {{"slides": [{{"question": "<question in Hindi>", "options": ["4 short options in Hindi, no letters"],
"answer_letter": "A|B|C|D", "explain": [2 short Hindi sentences explaining the answer (max 14 words each)],
"remember": "one short याद रखें trick line, max 12 words",
"image_prompt": "English: one clear object/illustration for this question, no text"}}]}}""",
    "short": """For the chapter "{topic}" ({level}) write PART 3 "लघु उत्तरीय प्रश्न": {n} short-answer questions{avoid}.
Return JSON {{"slides": [{{"question": "<question in Hindi>",
"points": [4 items {{"text": "on-screen point, max 12 Hindi words", "say": "spoken explanation of this point, 2 Hindi sentences"}}],
"remember": "one short याद रखें line, max 12 words", "image_prompt": "English diagram/object, no text"}}]}}""",
    "long": """For the chapter "{topic}" ({level}) write PART 4 "दीर्घ उत्तरीय प्रश्न": {n} long-answer questions{avoid}.
Return JSON {{"slides": [{{"question": "<question in Hindi>",
"points": [7-8 items {{"text": "on-screen heading/point, max 12 Hindi words", "say": "spoken exam answer for this point, 3 Hindi sentences"}}] (cover भूमिका, मुख्य बिंदु, उदाहरण, निष्कर्ष),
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


BATCH = {"terms": 10, "mcq": 8, "short": 4, "long": 2}
TARGET_MIN = int(os.environ.get("VIDEO_TARGET_MIN", "100"))   # one-shot वीडियो की लक्षित लंबाई (मिनट)


def _gen_part(ai, k, n, topic, level, done, progress=None, total_hint=None, deadline=None):
    """एक भाग के n आइटम, छोटे टुकड़ों में और बिना दोहराव के। deadline (time.time()) बीतने पर जितना बना उतना ही।"""
    part, tries = [], 0
    while len(part) < n and tries < 2 * (n // BATCH[k]) + 3 and not (deadline and time.time() > deadline):
        tries += 1
        m = min(BATCH[k], n - len(part))
        avoid = (" (do NOT repeat these, write new ones: " + "; ".join(x[:60] for x in done[-80:]) + ")") if done else ""
        try:
            d = json.loads(ai(ONESHOT_PARTS[k].format(topic=topic, level=level, n=m, avoid=avoid), as_json=True))
        except Exception as e:
            print("oneshot part error", k, e); continue
        got = d.get("slides", d) if isinstance(d, dict) else d
        if isinstance(got, dict): got = [got]
        for s in [x for x in got if isinstance(x, dict)][:m]:
            key = (s.get("en") or s.get("question") or s.get("heading") or "").strip()
            if key and key.lower() in (x.lower() for x in done): continue
            part.append(s); done.append(key)
        if progress and n > BATCH[k]: progress(f"✍️ {PART_TITLES[k]}: {len(part)}/{total_hint or n}")
    return part


class ScriptTooShort(RuntimeError):
    """AI की सीमा के कारण स्क्रिप्ट लक्ष्य से बहुत छोटी रही — अधूरा वीडियो अपलोड नहीं करते; लिखा हुआ सहेजा गया है।"""


def _oneshot_cache_name(topic):
    import hashlib
    return "oneshot_cache_" + hashlib.md5(topic.encode("utf-8")).hexdigest()[:12] + ".json"


def _cache_io(name, data=None):
    """Drive पर वन-शॉट का लिखा हुआ हिस्सा (अगली दौड़ वहीं से आगे लिखे)। data=None → पढ़ो।"""
    try:
        import gdrive
        if not gdrive.enabled(): return None
        if data is None: return gdrive.read_json(name)
        gdrive.write_json(name, data)
    except Exception as e:
        print("oneshot cache error", str(e)[:120])
    return None


def make_oneshot(ai, topic, level="SSC, Railway, Bihar University", sizes=None, progress=None, target_min=None):
    """लगभग 1.5 घंटे का one-shot: पहले तय गिनती लिखो, फिर अनुमानित लंबाई देखकर
    लक्ष्य (target_min, डिफ़ॉल्ट 90 मिनट) पूरा होने तक और हिंदी अर्थ / MCQ जोड़ते जाओ।"""
    import academy
    target_min = TARGET_MIN if target_min is None else target_min
    sizes = sizes or {"terms": 100, "mcq": 15, "short": 8, "long": 4}
    meta = {}
    try:
        meta = json.loads(ai(f'For the exam chapter "{topic}" return JSON {{"series": "<subject in Hindi> सीरीज़ (e.g. जीव विज्ञान सीरीज़)", '
                             '"chapter_no": number or null, "title": "<clean Hindi chapter name without number>", "en": "<English chapter name>"}', as_json=True))
    except Exception: pass
    m_ = re.search(r"(अध्याय|chapter|ch\.?)\s*(\d+)", topic, re.I)
    chno = (m_.group(2) if m_ else None) or meta.get("chapter_no")
    clean = meta.get("title") or re.sub(r"(अध्याय|chapter|ch\.?)\s*\d+\s*[:\-–|]?", "", topic, flags=re.I).strip() or topic
    label = f"अध्याय {chno} : {clean}" if chno else clean
    keys = [k for k in sizes if sizes[k]]
    intro = {"kind": "intro", "series": meta.get("series") or "सामान्य अध्ययन सीरीज़", "chapter_no": chno, "title": clean,
             "heading": clean, "points": [], "parts": [PARTS_CH[k] for k in keys],
             "narration": f"नमस्कार दोस्तों, स्मार्ट एग्ज़ाम एकेडमी में आपका स्वागत है। आज हम {clean} का पूरा वन शॉट रिवीजन करेंगे। "
                          "इस वीडियो की PDF का लिंक डिस्क्रिप्शन में है। इस वीडियो में हम ये भाग पढ़ेंगे।",
             "image_prompt": f"{meta.get('en') or 'education'}, main symbolic objects, 3D icons"}
    parts, done = {k: [] for k in keys}, {k: [] for k in keys}
    cname = _oneshot_cache_name(topic)
    old = _cache_io(cname) or {}
    if old.get("parts"):                                   # पिछली दौड़ का अधूरा लिखा — वहीं से आगे
        for k in keys:
            parts[k] = list(old["parts"].get(k, [])); done[k] = list(old.get("done", {}).get(k, []))
        if progress: progress("♻️ पिछली बार का लिखा हिस्सा मिला — " +
                              ", ".join(f"{PART_TITLES[k]} {len(parts[k])}" for k in keys) + " — आगे लिख रहा हूँ")
    save = lambda: _cache_io(cname, {"topic": topic, "parts": parts, "done": done, "ts": time.time()})
    t0 = time.time()
    # लिखने की समय-सीमा पूरे लेखन पर (पहले सिर्फ़ "और जोड़ो" वाले हिस्से पर थी — AI की सीमा ख़त्म होने पर
    # शुरुआती लेखन घंटों चलता रहा और GitHub job 355 मिनट पर बिना वीडियो के कट गया)
    budget = float(os.environ.get("ONESHOT_GEN_MIN", "150")) * 60     # लिखने का समय-सीमा: बाकी समय render+upload को
    deadline = t0 + budget
    for k in keys:
        if progress: progress(f"✍️ {PART_TITLES[k]} लिख रहा हूँ…")
        need = sizes[k] - len(parts[k])
        if need > 0:
            parts[k] += _gen_part(ai, k, need, topic, level, done[k], progress, deadline=deadline)
            save()
    if not any(parts.values()):
        raise RuntimeError("AI से वन-शॉट की कोई सामग्री नहीं बनी (सभी AI मॉडल की सीमा ख़त्म/विफल)")

    def est():
        return 90 + sum(academy.est_seconds(_shape(k, s, i)) for k in keys for i, s in enumerate(parts[k], 1))

    # लंबाई कम पड़े तो और सामग्री — बारी-बारी हिंदी अर्थ और MCQ (जो भाग चुने गए हों)
    extra = [k for k in ("terms", "mcq") if k in keys] or keys
    rounds, fails = 0, 0
    while target_min and est() < target_min * 60 and rounds < 40 and fails < 6 and time.time() < deadline:
        k = extra[rounds % len(extra)]; rounds += 1
        if progress: progress(f"⏱️ अभी लगभग {est() / 60:.0f} मिनट — {target_min} मिनट के लिए और {PART_TITLES[k]} जोड़ रहा हूँ…")
        more = _gen_part(ai, k, BATCH[k], topic, level, done[k], deadline=deadline)
        if more: parts[k] += more; save()
        else: fails += 1

    # गुणवत्ता की शर्त: लक्ष्य का कम-से-कम 85% (100 मिनट पर ~85 मिनट) न बने तो अधूरा वीडियो नहीं बनेगा —
    # लिखा हुआ Drive पर सहेजा है, अगली दौड़ वहीं से पूरा करेगी
    min_ok = float(os.environ.get("ONESHOT_MIN_OK", "0.85"))
    if target_min and est() < target_min * 60 * min_ok:
        save()
        raise ScriptTooShort(f"स्क्रिप्ट अभी लगभग {est() / 60:.0f} मिनट की है (लक्ष्य {target_min} मिनट) — "
                             "AI की आज की मुफ़्त सीमा ख़त्म; लिखा हुआ सहेज लिया, अगली दौड़ में पूरा करके ही वीडियो बनेगा")

    slides = [intro]
    for k in keys:
        slides.append({"heading": PARTS_CH[k], "points": [], "kind": "section",
                       "narration": f"तो चलिए अब शुरू करते हैं {PARTS_CH[k].replace(':', '—')}।",
                       "image_prompt": f"{meta.get('en') or 'education'}, " + {"terms": "open book with glowing icons", "mcq": "quiz question mark and checklist",
                                                                                  "short": "student writing answers in notebook", "long": "detailed study notes and books"}[k]})
        for qi, s in enumerate(parts[k], 1):
            slides.append(_shape(k, s, qi))
    slides.append({"kind": "bullets", "part": "", "heading": "रिवीजन पूरा!", "points": ["PDF लिंक डिस्क्रिप्शन में", "कमेंट में अपना स्कोर बताइए", "लाइक · शेयर · सब्सक्राइब"],
                   "narration": f"तो दोस्तों, आज हमने {clean} का पूरा रिवीजन कर लिया। MCQ में आपके कितने सही हुए, कमेंट में ज़रूर बताइए। "
                                "वीडियो अच्छा लगा हो तो लाइक, शेयर और चैनल को सब्सक्राइब कीजिए। धन्यवाद।",
                   "image_prompt": "happy Indian students celebrating success with books"})
    est_min = round(est() / 60)
    if progress: progress(f"📏 स्क्रिप्ट तैयार: लगभग {est_min} मिनट ({len(slides)} स्लाइड)")
    return {"title": f"{clean} | One Shot Revision | MCQ & Important Questions", "chapter_label": label,
            "slides": slides, "est_min": est_min}


SECTION_CSS = f"""@page {{ size:{W}px {H}px; margin:0 }} body {{ margin:0; width:{W}px; height:{H}px;
 background:linear-gradient(135deg,#ffd54f,#ff8f00); font-family:'Noto Sans Devanagari',sans-serif; color:#0b1d51;
 display:flex; align-items:center; justify-content:center; text-align:center }}
 h1 {{ font-size:72px; margin:0 }} .b {{ position:absolute; top:24px; left:40px; font-size:24px; font-weight:700 }}"""


def section_png(title, out_png):
    from weasyprint import HTML
    pdf = out_png[:-4] + ".pdf"
    HTML(string=f"<html><head><meta charset='utf-8'><style>{SECTION_CSS}</style></head><body>"
                f"<div class='b'>Smart Exam Academy</div><h1>{html.escape(title)}</h1></body></html>").write_pdf(pdf)
    run(["pdftoppm", "-png", "-singlefile", "-scale-to-x", str(OW), "-scale-to-y", str(OH), pdf, out_png[:-4]])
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
    run(["pdftoppm", "-png", "-singlefile", "-scale-to-x", str(OW), "-scale-to-y", str(P(120)), pdf, out_png[:-4]])
    return out_png


def story_clip(pic, cap, audio, out, idx):
    """full-screen picture with slow Ken-Burns zoom + caption strip"""
    d = duration(audio) + 0.6
    frames = int(d * 25)
    z = ("z='min(zoom+0.0006,1.18)'" if idx % 2 else "z='if(eq(on,0),1.18,max(zoom-0.0006,1.0))'")
    fc = (f"[0:v]scale={2*OW}:{2*OW}:force_original_aspect_ratio=increase,crop={2*OW}:{2*OH},"
          f"zoompan={z}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={OW}x{OH}:fps=25[bg];"
          f"[bg][1:v]overlay=0:{OH-P(120)}:shortest=1,format=yuv420p,fade=t=in:st=0:d=0.5,fade=t=out:st={d-0.5:.2f}:d=0.5[v]")
    run(["ffmpeg", "-y", "-loop", "1", "-t", f"{d:.2f}", "-i", pic, "-loop", "1", "-t", f"{d:.2f}", "-i", cap, "-i", audio,
         "-filter_complex", fc, "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", CRF,
         "-r", "25", "-c:a", "aac", "-b:a", "128k", "-af", "apad", "-t", f"{d:.2f}", out])
    return out


def section_clip(png, audio, out):
    d = duration(audio) + 0.8
    run(["ffmpeg", "-y", "-loop", "1", "-t", f"{d:.2f}", "-i", png, "-i", audio, "-vf",
         f"zoompan=z='min(zoom+0.0007,1.08)':d={int(d*25)}:s={OW}x{OH}:fps=25,format=yuv420p,fade=t=in:st=0:d=0.4",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", CRF, "-r", "25", "-c:a", "aac", "-b:a", "128k",
         "-af", "apad", "-t", f"{d:.2f}", out])
    return out


TG_LIMIT = 48 * 1024 * 1024   # Telegram bot की 50 MB सीमा


def _append_pcm(src, dur, fh, sr=44100):
    """आवाज़ को ठीक dur सेकंड (सैंपल तक सटीक) का बनाकर एक लंबी raw फ़ाइल में जोड़ो।"""
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-ar", str(sr), "-ac", "1", "-f", "s16le", "-"],
                       capture_output=True)
    if p.returncode: raise RuntimeError(p.stderr.decode(errors="ignore")[-500:])
    need = int(round(dur * sr)) * 2
    data = p.stdout[:need]
    fh.write(data + b"\x00" * (need - len(data)))


def split_for_telegram(path, limit=TG_LIMIT):
    """बड़ी फ़ाइल को Telegram लायक़ (हर भाग < 48 MB) हिस्सों में काटो, दोबारा encode किए बिना।"""
    size = os.path.getsize(path)
    if size <= limit: return [path]
    n = int(size / (limit * 0.85)) + 1
    seg = max(60, int(duration(path) / n))
    base = path[:-4]
    run(["ffmpeg", "-y", "-i", path, "-map", "0", "-c", "copy", "-f", "segment", "-segment_time", str(seg),
         "-reset_timestamps", "1", "-movflags", "+faststart", f"{base}_part%02d.mp4"])
    parts = sorted(f"{os.path.dirname(path)}/{f}" for f in os.listdir(os.path.dirname(path))
                   if f.startswith(os.path.basename(base) + "_part") and f.endswith(".mp4"))
    if any(os.path.getsize(p) > limit for p in parts) and seg > 60:   # कोई भाग फिर भी बड़ा → और छोटे टुकड़े
        for p in parts: os.remove(p)
        return split_for_telegram(path, int(limit * 0.8))
    return parts


TTS_WORKERS = int(os.environ.get("TTS_WORKERS", "3"))
IMG_WORKERS = int(os.environ.get("IMG_WORKERS", "3"))
CLIP_WORKERS = int(os.environ.get("CLIP_WORKERS", str(max(2, os.cpu_count() or 2))))


def _pool(fn, items, workers, progress=None, label="", every=50):
    """items को साथ-साथ चलाओ (ffmpeg/नेटवर्क वाले काम), क्रम बना रहे। एक बार फ़ेल हो तो दोबारा।"""
    from concurrent.futures import ThreadPoolExecutor, as_completed
    res, done = [None] * len(items), 0
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        futs = {ex.submit(fn, it): k for k, it in enumerate(items)}
        for f in as_completed(futs):
            k = futs[f]
            try: res[k] = f.result()
            except Exception as e:
                print(label, "retry", k, e); res[k] = fn(items[k])
            done += 1
            if progress and label and (done % every == 0): progress(f"{label} {done}/{len(items)}")
    return res


def _academy_video(script, wd, voice, rate, progress, rawfh):
    """चैनल-शैली वाला लंबा वीडियो, तेज़: आवाज़ें और तस्वीरें साथ-साथ, फिर हर कदम की क्लिप कई CPU पर।"""
    import academy, slidethemes
    slides, title = script["slides"], script.get("title", "")
    chap = script.get("chapter_label", title.split("|")[0].strip())
    theme = slidethemes.choose(script)                      # विषय के अनुसार थीम (पहले से तय हो तो वही)
    academy.set_wd_theme(wd, theme)
    for s in slides:
        if s.get("kind") not in ("intro", "section"): s.setdefault("part", script.get("part", ""))
        s["_theme"] = theme
    steps = [academy.steps(s) for s in slides]
    jobs = [(i, j, say) for i, st in enumerate(steps, 1) for j, (_, say, _) in enumerate(st)]
    if progress: progress(f"🎙 {len(jobs)} आवाज़-टुकड़े बन रहे हैं (Arjun)…")

    def say1(x):
        out = f"{wd}/a{x[0]}_{x[1]}.mp3"
        try: return tts(x[2], out, voice, rate)
        except Exception:
            if not script.get("allow_silent"): raise
            return silent_audio(x[2], out)                 # नमूना वीडियो: आवाज़ न बने तो चुप ऑडियो (समय वही)
    _pool(say1, jobs, TTS_WORKERS, progress, "🎙 आवाज़", 100)

    def pic(i):
        s = slides[i - 1]
        if s.get("pic_path") and os.path.exists(s["pic_path"]):
            src = s["pic_path"]                             # पहले से दी गई तस्वीर (नमूना वीडियो)
        else:
            src = slide_image(s, f"{wd}/p{i}.jpg", theme)       # प्रश्न-दृश्य: विषय की तस्वीर; न मिले तो थीम-चिह्न
        try: academy.ring_pic(src, f"{wd}/r{i}.png", theme)
        except Exception:                                    # टूटी फ़ाइल → थीम-चिह्न (वीडियो कभी न रुके)
            import slidethemes
            academy.ring_pic(slidethemes.emblem(theme, f"{wd}/e{i}.jpg"), f"{wd}/r{i}.png", theme)
        # उत्तर-दृश्य: सही उत्तर खुलते ही उत्तर की अपनी तस्वीर (जैसे राष्ट्रीय पशु → बाघ); वही तस्वीर हो तो बदलाव नहीं
        apath = s.get("pic_path_a") if s.get("pic_path_a") and os.path.exists(s.get("pic_path_a")) else None
        if not apath and not s.get("pic_path") and has_answer_view(s):
            try:
                apath = slide_image(s, f"{wd}/pa{i}.jpg", theme, view="a")
                if s.get("pic_source") == "emblem" or _same_file(apath, src): apath = None
            except Exception as e: print("answer pic err", str(e)[:120]); apath = None
        if apath:
            try: academy.ring_pic(apath, f"{wd}/ra{i}.png", theme)
            except Exception: pass
    need = [i for i, s in enumerate(slides, 1) if not (s.get("reuse_pic") and i > 1)]
    if progress: progress(f"🖼 {len(need)} तस्वीरें बन रही हैं…")
    _pool(pic, need, IMG_WORKERS, progress, "🖼 तस्वीर", 25)
    for i, s in enumerate(slides, 1):
        if s.get("reuse_pic") and i > 1:
            for a, b in ((f"r{i-1}.png", f"r{i}.png"), (f"r{i-1}_kb.jpg", f"r{i}_kb.jpg")):
                if os.path.exists(f"{wd}/{a}"): shutil.copy(f"{wd}/{a}", f"{wd}/{b}")
    mask = academy.kb_mask(theme, wd) if academy.PIC_ANIM else None

    if progress: progress("🎨 स्लाइडें बना रहा हूँ…")
    cjobs, t0 = [], 0.0
    script["slide_starts"] = [None] * len(slides)             # अध्याय (chapters) के लिए हर स्लाइड का असली शुरू-समय
    for i, (s, st) in enumerate(zip(slides, steps), 1):
        prev = None
        if st: script["slide_starts"][i - 1] = round(t0, 2)
        durs = [academy.frames_dur(duration(f"{wd}/a{i}_{j}.mp3") + pad + 0.1) for j, (_, _, pad) in enumerate(st)]
        ra = f"{wd}/ra{i}.png"
        views = ["a" if (rv.get("ans") and os.path.exists(ra)) else "q" for rv, _, _ in st]
        vstart = {}
        for j, (rv, say, pad) in enumerate(st):
            aj = f"{wd}/a{i}_{j}.mp3"
            dur = durs[j]
            cur = academy.render(s, chap, f"{wd}/s{i}_{j}.png", rv)
            dl = academy.delta(prev, cur, f"{wd}/d{i}_{j}.png") if prev else None
            v = views[j]
            rp = ra if v == "a" else f"{wd}/r{i}.png"
            j0 = vstart.setdefault(v, j)                         # इस दृश्य (प्रश्न/उत्तर) का पहला कदम
            ts = sum(durs[j0:j]); T = sum(d for d, vv in zip(durs[j0:], views[j0:]) if vv == v)
            kb = {"src": rp[:-4] + "_kb.jpg", "mask": mask, "ts": ts, "T": T, "idx": 2 * i + (v == "a"),
                  "fade": j == j0} if mask else None
            cjobs.append((prev or cur, dl, rp, aj, f"{wd}/c{i}_{j}.mp4", t0, dur, j == 0, j == len(st) - 1, kb))
            _append_pcm(aj, dur, rawfh)
            t0 += dur
            prev = cur
    academy.ticker_assets(wd)                                  # साझा फ़ाइलें पहले, ताकि threads में टकराव न हो
    if progress: progress(f"🎬 {len(cjobs)} क्लिप बन रही हैं ({academy.OW}x{academy.OH}, लगभग {t0 / 60:.0f} मिनट)…")
    _pool(lambda c: academy.seg_clip(c[0], c[1], c[2], c[3], c[4], c[5], wd, c[6], first=c[7], last=c[8], with_audio=False,
                                     kb=c[9]),
          cjobs, CLIP_WORKERS, progress, "🎬 क्लिप", 200)
    for f in os.listdir(wd):                                  # जगह बचाओ
        if re.match(r"^(a\d+_\d+\.mp3.*|s\d+_\d+\.png|d\d+_\d+\.png)$", f): os.remove(f"{wd}/{f}")
    return [c[4] for c in cjobs], t0


def silent_audio(text, out, wps=2.4):
    """बोलने जितनी लंबी चुप आवाज़ (TTS न चले तब नमूना वीडियो के लिए)।"""
    d = max(1.2, len(str(text).split()) / wps)
    run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", f"{d:.2f}", "-c:a", "libmp3lame", "-b:a", "64k", out])
    return out


def make_any_video(script, style="slides", voice="arjun", rate="+0%", progress=None, shrink=False):
    """style: 'slides' (channel-style text + ring picture) or 'story' (full-screen picture + caption).
    वीडियो असली 1080p (VIDEO_RES) में। लंबे (1.5 घंटे) वीडियो के लिए: आवाज़ें/तस्वीरें/क्लिप साथ-साथ बनती हैं,
    पूरी आवाज़ एक साथ सैंपल-सटीक जुड़ती है (sync नहीं बिगड़ता)।
    script['video_full'] = पूरा वीडियो (Drive/YouTube के लिए), script['video_parts'] = shrink=True पर Telegram लायक़ भाग।"""
    wd = tempfile.mkdtemp(prefix="vid_")
    slides, title = script["slides"], script.get("title", "")
    clips, t0 = [], 0.0
    script.setdefault("part", "फटाफट रिवीज़न")
    if style == "story": script["slide_starts"] = []
    raw = f"{wd}/voice.raw"
    rawfh = open(raw, "wb") if style != "story" else None
    started = time.time()
    if style != "story":
        try:
            import slidethemes, agent
            slidethemes.choose(script, ai=agent.simple)
            if progress: progress(f"🎨 स्लाइड थीम: {slidethemes.get(script['theme'])['name']} ({script.get('theme_why', '')})")
        except Exception: traceback.print_exc()
        clips, t0 = _academy_video(script, wd, voice, rate, progress, rawfh)
    for i, s in enumerate(slides if style == "story" else [], 1):
        if progress and (i == 1 or i % 20 == 0):
            progress(f"🎬 सीन {i}/{len(slides)} बन रहा है… ({(time.time() - started) / 60:.0f} मिनट लगे)")
        a = tts(s.get("narration", s.get("heading", "")), f"{wd}/a{i}.mp3", voice, rate)
        script["slide_starts"].append(round(t0, 2))
        t0 += duration(a) + (0.8 if s.get("kind") == "section" else 0.6)   # section_clip/story_clip की लंबाई
        if s.get("kind") == "section":
            clips.append(section_clip(section_png(s["heading"], f"{wd}/s{i}.png"), a, f"{wd}/c{i}.mp4")); continue
        pic = f"{wd}/p{i-1}.jpg" if s.get("reuse_pic") and os.path.exists(f"{wd}/p{i-1}.jpg") else \
            get_image(s.get("image_prompt", s.get("heading", "")), f"{wd}/p{i}.jpg")
        if s.get("reuse_pic"): run(["cp", pic, f"{wd}/p{i}.jpg"]); pic = f"{wd}/p{i}.jpg"
        clips.append(story_clip(pic, caption_png(s.get("heading", ""), f"{wd}/cap{i}.png"), a, f"{wd}/c{i}.mp4", i))
    lst = f"{wd}/list.txt"
    open(lst, "w").write("".join(f"file '{c}'\n" for c in clips))
    out = f"{wd}/video.mp4"
    if progress: progress(f"🧩 {len(clips)} टुकड़े जोड़ रहा हूँ… ({(time.time() - started) / 60:.0f} मिनट लगे)")
    if rawfh:
        rawfh.close()
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-f", "s16le", "-ar", "44100", "-ac", "1", "-i", raw,
             "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest",
             "-movflags", "+faststart", out])
        os.remove(raw)
        for c in clips:
            if os.path.exists(c): os.remove(c)
    else:
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out])
    script["video_full"] = out
    script["video_seconds"] = round(duration(out), 2)
    script["video_minutes"] = round(script["video_seconds"] / 60, 1)
    send = out
    if shrink and os.path.getsize(out) > TG_LIMIT:
        small = f"{wd}/video_small.mp4"
        run(["ffmpeg", "-y", "-i", out, "-vf", "scale=854:480", "-c:v", "libx264", "-crf", "30", "-preset", "veryfast",
             "-tune", "stillimage", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", small])
        send = small
    script["video_parts"] = split_for_telegram(send) if shrink else [send]
    out = script["video_parts"][0] if shrink else out
    full = "\n\n".join(f"[{i}] {s.get('heading') or s.get('question') or s.get('en','')}\n" +
                         " ".join(x[1] for x in __import__('academy').steps(s)) for i, s in enumerate(slides, 1))
    return out, full, wd


THUMB_CSS = f"""@page {{ size:{W}px {H}px; margin:0 }} body {{ margin:0; width:{W}px; height:{H}px; position:relative;
 font-family:'Noto Sans Devanagari',sans-serif; background:#0b1d51; overflow:hidden }}
 img {{ position:absolute; right:0; top:0; width:{H}px; height:{H}px; object-fit:cover }}
 .t {{ position:absolute; left:40px; top:90px; width:490px; font-size:62px; line-height:1.15; font-weight:800; color:#fff;
 text-shadow:4px 4px 0 #000 }} .y {{ color:#ffd54f }} .b {{ position:absolute; left:40px; bottom:40px; background:#e53935;
 color:#fff; font-size:34px; font-weight:800; padding:10px 24px; border-radius:10px }}"""


def _wide_bg(prompt, out):
    """थंबनेल के लिए 16:9 AI पृष्ठभूमि (बीच ख़ाली, अक्षर नहीं): FLUX gateway → pollinations (1280×720)।"""
    p = prompt + ", wide 16:9 panoramic composition, main subjects on far left and far right, centre kept open and softly lit"
    if _gw_image(p, out): return out
    for k in range(POLL_TRIES):
        try:
            if k: time.sleep(5)
            r = requests.get("https://image.pollinations.ai/prompt/" + urllib.parse.quote(p + IMG_STYLE)
                             + f"?width=1280&height=720&nologo=true&seed={random.randint(1, 99999)}", timeout=IMG_TIMEOUT * 2)
            if r.ok and r.headers.get("content-type", "").startswith("image") and _valid_img(r.content):
                open(out, "wb").write(r.content); return out
        except Exception: pass
    return None


def thumbnail_pro(ai, topic, title, wd, kind="oneshot", badge=None, theme=None, series=""):
    """प्रीमियम थंबनेल (चैनल के नमूनों जैसा): पूरी चौड़ाई की AI पृष्ठभूमि, सुनहरे रिबन, 3D सुनहरा शीर्षक,
    ▶ ONE SHOT बटन, किताबें/चेकलिस्ट, पीली परीक्षा-पट्टी। कोई गड़बड़ी हो तो पुराना thumb.make।"""
    import thumb
    info = {}
    try:
        info = json.loads(ai(f"YouTube thumbnail for Hindi exam-prep video on '{topic}' (series: '{series}'). Return JSON "
                             '{"en": short English title (max 28 chars), '
                             '"scene": English prompt for a cinematic background showing 2 iconic objects/places/people of this topic (one for far left, one for far right), '
                             '"left": English image prompt of the main subject, "right": English image prompt of a second related subject, '
                             '"subject": Hindi name of the school/college subject only, e.g. इतिहास / हिंदी साहित्य / जीव विज्ञान, '
                             '"course": course+subject in English if clear from series/topic e.g. "BA (History)", else "", '
                             '"points": 4 very short Hindi sub-topics covered (2-3 words each), '
                             '"books": 3 short book-spine labels (subject in English, subject in Hindi, an exam name)}',
                             as_json=True))
    except Exception: traceback.print_exc()
    m_ = re.search(r"(अध्याय|chapter|ch\.?|unit|इकाई)\s*[-–]?\s*(\d+)", topic + " " + series, re.I)
    clean = re.sub(r"(अध्याय|chapter|ch\.?|unit|इकाई)\s*[-–]?\s*\d+\s*[:\-–|]?", "", topic, flags=re.I).strip() or topic
    if os.environ.get("THUMB_STYLE", "premium") == "premium":
        try:
            import thumbpro
            bg = _wide_bg((info.get("scene") or info.get("left") or topic) + f", related to {info.get('en') or 'Indian exam topic'}", f"{wd}/thBG.jpg")
            pics = []
            if not bg:
                for nm, k in (("thL", "left"), ("thR", "right")):
                    p = get_image((info.get(k) or topic) + f", related to {info.get('en') or 'Indian exam topic'}", f"{wd}/{nm}.jpg", wiki=False)
                    if p: pics.append(p)
            unit = ""
            if m_:
                unit = (f"Unit – {m_.group(2)}" if re.match(r"unit|इकाई", m_.group(1), re.I) else f"अध्याय – {m_.group(2)}")
            ser = "Bihar University" if re.search(r"bihar university|बिहार विश्वविद्यालय|BRABU|\bBA\b|बीए|सेमेस्टर|semester", topic + " " + series, re.I) else "Smart Exam Academy"
            tag = {"story": "पूरी कहानी", "slides": "फटाफट रिवीज़न"}.get(kind, "ONE SHOT क्लास")
            books = [str(b)[:18] for b in (info.get("books") or []) if b][:3] or [info.get("subject") or "Smart Exam", "MCQ + Notes", "All Exams"]
            pts = [str(p)[:16] for p in (info.get("points") or []) if p][:4]
            kw = dict(title=clean, bg=bg, pics=pics, series=ser, subject=(info.get("course") or "")[:22],
                      unit=unit, en=(info.get("en") or "")[:32], tag=tag,
                      bottom="SSC, Railway, BPSC एवं सभी परीक्षाओं हेतु", book_labels=books,
                      points=pts if not bg else (), badge="")
            main = thumbpro.make(out=f"{wd}/thumb.jpg", **kw)
            if main and os.environ.get("THUMB_VARIANTS", "1") != "0":   # थंबनेल डिज़ाइनर: 2 और विकल्प (thumb2/3.jpg)
                try:
                    import team
                    team.thumb_variants(thumbpro.make, kw, wd)
                except Exception: traceback.print_exc()
            return main
        except Exception: traceback.print_exc()
    # पुराना डिज़ाइन (fallback)
    L = get_image((info.get("left") or topic) + f", related to {info.get('en') or 'Indian exam topic'}", f"{wd}/thL.jpg", wiki=False)
    R = get_image((info.get("right") or "Indian students studying with books") + f", related to {info.get('en') or 'Indian exam topic'}", f"{wd}/thR.jpg", wiki=False)
    if not L and R: shutil.copy(R, f"{wd}/thL.jpg"); L = f"{wd}/thL.jpg"
    if not R and L: shutil.copy(L, f"{wd}/thR.jpg"); R = f"{wd}/thR.jpg"
    pics = [p for p in (L, R) if p]
    opts = {"story": dict(band="पूरी कहानी हिंदी में", boxes=("STORY", "आसान भाषा|पूरा इतिहास")),
            "slides": dict(band="फटाफट रिवीज़न", boxes=("MCQ", "Important|Questions"))}.get(kind, {})
    badge = thumb.badge_text(topic, info.get("subject", "")) if badge is None else badge
    return thumb.make(clean, f"{wd}/thumb.jpg", en=(info.get("en") or "")[:40],
                      chapter=f"अध्याय {m_.group(2)}" if m_ else "", pics=pics, badge=badge, theme=theme, **opts)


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


def _hashtag(t):
    t = "".join(w[:1].upper() + w[1:] for w in re.sub(r"[^A-Za-z0-9 ]+", " ", t).split())
    return "#" + t if len(t) > 2 else ""


def youtube_meta(ai, title, topic, link=""):
    p = (f"For a Hindi YouTube video '{title}' on '{topic}' (channel Smart Exam Academy, Bihar exam prep) write JSON "
         "{\"title\": SEO title max 95 chars Hindi+English, \"description\": 120-200 word Hindi description of only what the topic covers, NO links, NO placeholders, NO hashtags, NO dates, NO years, NO prices, NO exam dates or claims you are not sure of, "
         "\"hashtags\": [5 hashtags in English letters only, no spaces, e.g. BharatvarshKiAvdharna], \"tags\": [15 tags]}")
    try:
        m = json.loads(ai(p, as_json=True))
    except Exception:
        m = {"title": title, "description": "", "tags": []}
    d = m.get("description", "")
    d = re.sub(r"#\S+", "", d)                                                         # टूटे हिंदी हैशटैग हटाओ
    d = "\n".join(l for l in d.splitlines() if not re.search(r"यहाँ लिंक|लिंक डालें|placeholder|\(link\)|लिंक:\s*$", l, re.I))
    d = re.sub(r"[^\n।.!?]*(यहाँ लिंक|लिंक डालें)[^\n।.!?]*[।.!?]?", "", d).strip()
    if link: d += f"\n\n📥 वीडियो/नोट्स: {link}"
    tags = [h for h in (_hashtag(x) for x in (m.get("hashtags") or [])) if h][:5] or ["#SmartExamAcademy", "#BiharExam", "#OneShotRevision"]
    if "#SmartExamAcademy" not in tags: tags.append("#SmartExamAcademy")
    m["description"] = d + "\n\n" + " ".join(tags)
    m["tags"] = [re.sub(r"[#\u200b-\u200d\u25cc]", "", t).strip() for t in m.get("tags", []) if t]
    return m
