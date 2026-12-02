"""Smart Exam Sahayak - Telegram AI agent (runs on GitHub Actions).
AI: Vyom Gateway के नए मॉडल (agent.py) — पुराने Gemini 2.5 / OpenRouter :free मॉडल हटा दिए गए।"""
import json, os, re, time, html, traceback, requests
import datetime as dt
import media, jobs, gdrive, agent, notes, news, shorts, youtube
from datetime import datetime

TOKEN = os.environ["TELEGRAM_TOKEN"].strip()
OWNER = int(os.environ.get("OWNER_ID") or "7413273768")
RUN_SECONDS = int(os.environ.get("RUN_SECONDS", str(5 * 3600 + 40 * 60)))
START = time.time()
JOB_LIMIT = int(os.environ.get("JOB_LIMIT_MIN", "350")) * 60      # GitHub Actions job की सीमा (timeout-minutes से थोड़ा कम)
NEED_MIN = {"oneshot": int(os.environ.get("ONESHOT_NEED_MIN", "150")), "story": 45, "slides": 40}
PENDING = "data/pending_video.json"
TG = f"https://api.telegram.org/bot{TOKEN}"

HELP = ("नमस्ते! मैं Smart Exam Sahayak हूँ — कई AI मॉडल से चलने वाला agent।\n\n"
        "• कुछ भी पूछिए — विस्तार से हिंदी में जवाब, ज़रूरत हो तो इंटरनेट पर खोजकर।\n"
        "• काम बताइए — जैसे 'इस साइट पर फ़ॉर्म भर दो'। captcha/OTP/final submit पर मैं आपसे पूछूँगा।\n"
        "• /form साइट-लिंक | कौन-सा फ़ॉर्म — कदम-दर-कदम फ़ॉर्म भरना (scholarship/admission/job)\n"
        "  उदाहरण: /form https://pmsonline.bih.nic.in | post-matric scholarship नया आवेदन\n"
        "  हर जानकारी आपसे पूछूँगा, screenshot भेजूँगा; captcha/OTP/final submit पर रुकूँगा, भुगतान और पासवर्ड/बैंक वाला हिस्सा आप खुद भरेंगे।\n"
        "• फोटो/PDF भेजिए — पढ़कर समझाऊँगा। कोड लिखवाइए — चलाकर जाँचूँगा।\n"
        "• /models, /model kimi (auto = अपने-आप) · याद रखो … · /yaad · /reset\n"
        "• /mcq विषय | इकाई/टॉपिक | संख्या\n"
        "  उदाहरण: /mcq इतिहास MJC-4 | पुनर्जागरण | 25\n"
        "  → उत्तर व व्याख्या सहित PDF\n"
        "• /audio [arjun|madhur|swara|ananya|aarav|kunal|rehaan|aarti|kavya] टेक्स्ट → MP3 (डिफ़ॉल्ट Arjun)\n"
        "• किसी ऑडियो पर reply करके: /edit speed 1.1 volume 1.5 trim 5-60 clean\n"
        "• /script टॉपिक → वीडियो स्क्रिप्ट\n"
        "• /video (अकेला) → मैं शीर्षक पूछूँगा, फिर पूरा वीडियो खुद बनाऊँगा\n• /video टॉपिक | स्लाइड संख्या → Arjun आवाज़ + स्लाइड + दाईं ओर चलती तस्वीर वाला पूरा वीडियो\n"
        "  या /video के बाद नई लाइन में अपनी पूरी स्क्रिप्ट\n"
        "• /drive (किसी फ़ाइल/वीडियो पर reply करके) → Google Drive पर डालकर लिंक\n"
        "• /story टॉपिक | सीन — कहानी/डॉक्यूमेंट्री वीडियो (अशोक वाले वीडियो जैसा)\n"
        "• /oneshot अध्याय — पूरा वन-शॉट: हिंदी अर्थ + MCQ + लघु + दीर्घ प्रश्न (मानव रोग वाले जैसा)\n"
        "• /daily — रोज़ 12:10 PM का वीडियो: /daily list, /daily add टॉपिक, /daily off, /daily on, /daily now\n"
        "• /id — आपका Telegram ID")

def tg(method, **kw):
    return requests.post(f"{TG}/{method}", timeout=70, **kw).json()

def send(chat, text):
    for i in range(0, len(text), 4000):
        tg("sendMessage", data={"chat_id": chat, "text": text[i:i+4000]})

def send_html(chat, text):
    """Agent answers: Telegram HTML (code blocks). Falls back to plain text if Telegram rejects it."""
    parts, cur = [], ""
    for block in re.split(r"(<pre>.*?</pre>)", text, flags=re.S):
        if len(cur) + len(block) > 3900 and cur:
            parts.append(cur); cur = ""
        cur += block
    if cur: parts.append(cur)
    for p in parts:
        r = tg("sendMessage", data={"chat_id": chat, "text": p, "parse_mode": "HTML"})
        if not r.get("ok"):
            send(chat, html.unescape(re.sub(r"<[^>]+>", "", p)))

def send_file(chat, path, method, field, caption="", always_drive=False):
    """Telegram for files up to ~48 MB; bigger (or when asked) go to Google Drive and the link is sent."""
    big = os.path.getsize(path) > 48 * 1024 * 1024
    if gdrive.enabled() and (big or always_drive):
        send(chat, "☁️ Google Drive पर अपलोड कर रहा हूँ…")
        try:
            fid, view, dl = gdrive.upload(path, mime="video/mp4" if path.endswith(".mp4") else "application/octet-stream")
            send(chat, f"{caption}\n📁 Google Drive: {view}\n⬇️ डाउनलोड: {dl}")
            if big: return
        except Exception as e:
            send(chat, f"⚠️ Drive अपलोड नहीं हुआ: {e}")
            if big: return
    with open(path, "rb") as f:
        r = tg(method, data={"chat_id": chat, "caption": caption[:1000]}, files={field: (os.path.basename(path), f)})
    if not r.get("ok"):
        with open(path, "rb") as f:
            tg("sendDocument", data={"chat_id": chat, "caption": caption[:1000]}, files={"document": (os.path.basename(path), f)})

def download(file_id, out):
    fp = tg("getFile", data={"file_id": file_id})["result"]["file_path"]
    open(out, "wb").write(requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{fp}", timeout=120).content)
    return out

def gemini(prompt, as_json=False):
    """सारे AI काम (MCQ, स्क्रिप्ट, वन-शॉट, कहानी) Vyom Gateway के नए मॉडल से, अपने-आप fallback।"""
    return agent.simple(prompt, as_json)

def make_mcq_pdf(subject, topic, n):
    prompt = (f"You are an expert Bihar university (LNMU) exam setter. Create exactly {n} high-quality "
              f"MCQs in pure Hindi (Devanagari) for: subject '{subject}', topic '{topic}'. "
              "Syllabus-based, exam style. Return JSON list of objects with keys: "
              "q (question), options (list of 4 strings), answer (index 0-3), explain (1-2 line Hindi explanation).")
    items = json.loads(gemini(prompt, as_json=True))
    rows = []
    for i, it in enumerate(items, 1):
        opts = "".join(f"<li class='{'ok' if j == it['answer'] else ''}'>{'(क)(ख)(ग)(घ)'[j*3:j*3+3]} {html.escape(o)}</li>"
                       for j, o in enumerate(it["options"][:4]))
        rows.append(f"<div class='q'><b>प्रश्न {i}.</b> {html.escape(it['q'])}<ul>{opts}</ul>"
                    f"<div class='ex'>✔ व्याख्या: {html.escape(it.get('explain',''))}</div></div>")
    doc = f"""<html><head><meta charset='utf-8'><style>
    body{{font-family:'Noto Sans Devanagari','Noto Sans';font-size:11pt}}
    h1{{background:#0d47a1;color:#fff;padding:10px;font-size:16pt}}
    .q{{border:1px solid #ccc;border-radius:6px;padding:8px;margin:8px 0;page-break-inside:avoid}}
    ul{{list-style:none;padding-left:10px;margin:4px 0}} .ok{{color:#1b5e20;font-weight:bold}}
    .ex{{background:#fff8e1;padding:4px 6px;font-size:10pt}}
    </style></head><body><h1>Smart Exam Academy · {html.escape(subject)}<br>{html.escape(topic)} — {len(items)} MCQ</h1>
    <p>PYQ-शैली · सिलेबस आधारित · {datetime.now():%d-%m-%Y}</p>{''.join(rows)}</body></html>"""
    from weasyprint import HTML
    path = f"/tmp/MCQ_{int(time.time())}.pdf"
    HTML(string=doc).write_pdf(path)
    return path, len(items)

DAILY_DEFAULT = ["मानव रोग एवं स्वास्थ्य", "ध्वनि", "प्रकाश", "विद्युत धारा", "चुंबकत्व", "मानव पाचन तंत्र", "कोशिका",
    "अम्ल क्षार एवं लवण", "धातु एवं अधातु", "मौर्य साम्राज्य", "गुप्त साम्राज्य", "1857 की क्रांति", "भारतीय संविधान की प्रस्तावना",
    "मौलिक अधिकार", "बिहार का भूगोल", "भारत की नदियाँ", "जलवायु परिवर्तन", "आपदा प्रबंधन", "पर्यावरण एवं पारिस्थितिकी", "कंप्यूटर की मूल बातें"]
_daily = None

def daily_state():
    global _daily
    if _daily is None:
        _daily = {"on": True, "time": "12:10", "topics": list(DAILY_DEFAULT), "i": 0, "last": ""}
        try:
            if gdrive.enabled():
                got = gdrive.read_json("daily_state.json")
                if got: _daily.update(got)
        except Exception: traceback.print_exc()
    return _daily

def save_daily():
    try:
        if gdrive.enabled(): gdrive.write_json("daily_state.json", _daily)
    except Exception: traceback.print_exc()

def _pending(job=None, clear=False):
    """जो वीडियो इस run में पूरा नहीं हो सकता, उसे अगले run के लिए रखो (data/ cache + Drive)।"""
    os.makedirs("data", exist_ok=True)
    if job is None and not clear:
        try: return json.load(open(PENDING))
        except Exception: pass
        try: return gdrive.read_json("pending_video.json") if gdrive.enabled() else None
        except Exception: return None
    val = {} if clear else job
    json.dump(val, open(PENDING, "w"), ensure_ascii=False)
    try:
        if gdrive.enabled(): gdrive.write_json("pending_video.json", val)
    except Exception: traceback.print_exc()


def time_left_min():
    return (JOB_LIMIT - (time.time() - START)) / 60


def deliver_video(chat, sc, path, caption):
    """पूरा वीडियो Drive पर (लिंक Telegram पर)। Drive न हो तो 48 MB के भागों में Telegram पर।"""
    mins = sc.get("video_minutes")
    if mins: send(chat, f"✅ वीडियो तैयार: {mins} मिनट, {media.OW}x{media.OH}")
    parts = sc.get("video_parts") or [path]
    if gdrive.enabled() or len(parts) == 1:
        return send_file(chat, sc.get("video_full") if gdrive.enabled() and sc.get("video_full") else path,
                         "sendVideo", "video", caption, always_drive=True)
    for k, p in enumerate(parts, 1):
        send_file(chat, p, "sendVideo", "video", f"{caption} (भाग {k}/{len(parts)})"[:1000])


def produce(chat, kind, topic, n=None):
    """kind: story | oneshot | slides. Makes video + thumbnail + YouTube text, sends to Telegram/Drive."""
    say = lambda t: send(chat, t)
    left = time_left_min()
    if left < NEED_MIN.get(kind, 40):
        _pending({"chat": chat, "kind": kind, "topic": topic, "n": n})
        return say(f"⏳ इस run में सिर्फ़ {left:.0f} मिनट बचे हैं, और यह वीडियो बनने में लगभग {NEED_MIN.get(kind, 40)} मिनट लगते हैं। "
                   "बीच में न कटे, इसलिए अगला run शुरू होते ही (हर 6 घंटे) यह अपने-आप बनेगा और Drive लिंक यहीं आएगा।")
    _pending(clear=True)
    if kind == "story":
        say(f"✍️ '{topic}' की कहानी लिख रहा हूँ…")
        sc = media.make_story(gemini, topic, min(n or 12, 20)); style, tag = "story", "पूरी कहानी"
    elif kind == "oneshot":
        sc = media.make_oneshot(gemini, topic, progress=say); style, tag = "slides", "ONE SHOT"
    else:
        sc = media.make_script(gemini, topic, min(n or 8, 20)); style, tag = "slides", "REVISION"
    t_start = time.time()
    path, full, wd = media.make_any_video(sc, style=style, progress=say, shrink=not gdrive.enabled())
    title = sc.get("title", topic)
    say(f"⏱ बनने में {(time.time() - t_start) / 60:.0f} मिनट लगे।")
    deliver_video(chat, sc, path, f"🎬 {title}"[:1000])
    th = None
    try:
        th = media.thumbnail_pro(gemini, topic, title, wd, kind)
        with open(th, "rb") as f:
            tg("sendPhoto", data={"chat_id": chat, "caption": "🖼 YouTube थंबनेल (1280×720)"}, files={"photo": ("thumb.jpg", f)})
    except Exception as e: say(f"थंबनेल नहीं बना: {e}")
    meta = media.youtube_meta(gemini, title, topic)
    say(f"📺 YouTube शीर्षक:\n{meta.get('title','')}\n\n📝 विवरण:\n{meta.get('description','')}\n\n🏷 टैग: {', '.join(meta.get('tags', []))}"[:4000])
    LAST_UP[chat] = {"path": path, "title": meta.get("title") or title, "thumb": th, "shorts": False,
                     "description": (meta.get("description", "") + "\n\n" + " ".join("#" + h for h in meta.get("hashtags", []))).strip(),
                     "tags": meta.get("tags", [])}
    say("⬆️ YouTube पर डालना हो तो लिखिए: अपलोड")
    remember_sc(chat, sc)
    LAST_SCRIPT[chat] = full      # स्क्रिप्ट अपने-आप नहीं भेजते; "स्क्रिप्ट" लिखने पर ही

LAST_SCRIPT = {}
LAST_SC = {}
LAST_UP = {}

def yt_upload(chat):
    """पिछला वीडियो/Short YouTube पर (पहले Private) — सिर्फ़ मालिक के कहने पर।"""
    u = LAST_UP.get(chat)
    if not youtube.ready(): return send(chat, "YouTube अभी जुड़ा नहीं है (YT_* secrets नहीं मिले)।")
    if not u or not os.path.exists(u["path"]): return send(chat, "अपलोड के लिए कोई ताज़ा वीडियो नहीं मिला। पहले वीडियो या short बनवाइए।")
    send(chat, "⬆️ YouTube पर अपलोड हो रहा है…")
    try:
        vid, link = youtube.upload(u["path"], u["title"], u.get("description", ""), u.get("tags"), "private", u.get("thumb"), u.get("shorts"))
        send(chat, f"✅ अपलोड हो गया (Private): {link}\nYouTube Studio में देखकर Public कर दीजिए।")
    except Exception as e:
        traceback.print_exc(); send(chat, f"अपलोड नहीं हुआ: {str(e)[:300]}")

def remember_sc(chat, sc):
    """PDF नोट्स के लिए पिछले वीडियो की स्लाइड रखो (Drive पर भी, ताकि रीस्टार्ट के बाद मिले)।"""
    LAST_SC[chat] = sc
    try:
        if gdrive.enabled(): gdrive.write_json("last_script.json", sc)
    except Exception: traceback.print_exc()

def notes_pdf(chat):
    sc = LAST_SC.get(chat)
    if not sc and gdrive.enabled():
        try: sc = gdrive.read_json("last_script.json")
        except Exception: traceback.print_exc()
    if not sc: return send(chat, "अभी कोई वीडियो नहीं है। पहले वीडियो बनवाइए, फिर PDF लिखिए।")
    send(chat, "📄 पिछले वीडियो से PDF नोट्स बना रहा हूँ…")
    out = f"/tmp/Notes_{int(time.time())}.pdf"
    notes.build(sc, out)
    send_file(chat, out, "sendDocument", "document", f"📄 {sc.get('title','')} — PDF नोट्स"[:1000])


def daily_tick():
    st = daily_state()
    now = dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)
    today = now.strftime("%Y-%m-%d")
    if not st["on"] or st["last"] == today or now.strftime("%H:%M") < st["time"]: return
    if now.hour >= 20: return
    topic = st["topics"][st["i"] % len(st["topics"])]
    st["last"], st["i"] = today, st["i"] + 1; save_daily()
    kind = "story" if st["i"] % 3 == 0 else "oneshot"
    send(OWNER, f"⏰ आज का वीडियो ({today}): {topic} — {'कहानी' if kind=='story' else 'वन-शॉट'}")
    try: produce(OWNER, kind, topic)
    except Exception as e: traceback.print_exc(); send(OWNER, f"⚠️ आज का वीडियो नहीं बना: {e}")

def video_wizard(chat):
    """पहले शीर्षक पूछो, फिर प्रकार — उसके बाद स्क्रिप्ट, Arjun आवाज़, एडिटिंग, वीडियो, थंबनेल, YouTube विवरण सब खुद।"""
    io = IO(chat)
    title, _ = io.ask("🎬 वीडियो का शीर्षक / टॉपिक लिखिए (जैसे: ध्वनि अध्याय, कलिंग युद्ध और अशोक)")
    title = title.strip()
    if not title or title.startswith("(यूज़र ने"): return send(chat, "ठीक है, वीडियो रोक दिया।")
    kind, _ = io.ask("किस तरह का वीडियो?\n1 = वन-शॉट (हिंदी अर्थ + MCQ + लघु + दीर्घ)\n2 = कहानी/डॉक्यूमेंट्री\n3 = छोटा रिवीज़न\n(कुछ न लिखें तो 1)", wait=300)
    k = {"2": "story", "3": "slides"}.get(kind.strip()[:1], "oneshot")
    send(chat, f"✅ शुरू: '{title}' — {'कहानी' if k=='story' else 'रिवीज़न' if k=='slides' else 'वन-शॉट'}। स्क्रिप्ट से लेकर आवाज़ की एडिटिंग और वीडियो तक सब मैं कर दूँगा।")
    return produce(chat, k, title)


FORM_TASK = ("[फ़ॉर्म भरने का काम — skills/form-filling.md के नियम मानो]\n"
             "साइट: {url}\nकाम: {what}\n"
             "क़दम: 1) browser_open 2) browser_view + browser_missing 3) इस पेज की ज़रूरी जानकारी एक साथ ask_user से पूछो "
             "4) भरो 5) captcha पर browser_captcha, OTP पर ask_user 6) final submit से पहले confirm 7) भुगतान/पासवर्ड/बैंक पर रुककर यूज़र को सौंपो।")


def form_task(chat, arg, msg=None):
    """/form लिंक | काम — agent को फ़ॉर्म-मोड में चलाओ (60 क़दम तक)।"""
    io = IO(chat)
    parts = [p.strip() for p in arg.split("|", 1)]
    url = parts[0] if parts and parts[0] else ""
    what = parts[1] if len(parts) > 1 else ""
    if not url:
        url, _ = io.ask("🌐 किस साइट पर फ़ॉर्म भरना है? लिंक भेजिए (जैसे https://scholarships.gov.in)")
        url = url.strip()
        if not url or url.startswith("(यूज़र ने"): return send(chat, "ठीक है, फ़ॉर्म रोक दिया।")
    if not what:
        what, _ = io.ask("📝 कौन-सा फ़ॉर्म? (जैसे: post-matric scholarship नया आवेदन / B.A. admission / job आवेदन)", wait=600)
    url = url.split()[0]
    send(chat, "✅ शुरू कर रहा हूँ। हर ज़रूरी जानकारी आपसे पूछूँगा; captcha/OTP/final submit पर रुकूँगा। बीच में रोकना हो तो 'रोको' लिखिए।")
    tg("sendChatAction", data={"chat_id": chat, "action": "typing"})
    return send_html(chat, agent.run(io, FORM_TASK.format(url=url, what=what.strip() or "जो फ़ॉर्म पेज पर है"), chat, max_steps=60))


def handle(msg):
    chat = msg["chat"]["id"]; uid = msg["from"]["id"]; text = (msg.get("text") or "").strip()
    if re.match(r"^(daily|story|oneshot|mcq|video|audio|script|models|model|yaad|reset|help|form)\b", text, re.I):
        text = "/" + text  # स्लैश भूल गए तो भी कमांड चले
    if text.startswith("/id"):
        return send(chat, f"आपका ID: {uid}")
    if OWNER and uid != OWNER:
        return send(chat, "माफ़ कीजिए, यह bot निजी है।")
    if text.startswith(("याद रखो", "yaad rakho", "Yaad rakho")):
        m = agent.load_mem(); m["facts"].append(text.split(maxsplit=2)[-1]); agent.save_mem(m)
        return send(chat, "✅ याद कर लिया।")
    if text in ("/start", "/help") or (not text and not msg.get("photo") and not msg.get("document")):
        return send(chat, HELP)
    if text.startswith("/audio"):
        body = text[6:].strip() or (msg.get("reply_to_message") or {}).get("text", "")
        voice = "arjun"
        first = body.split(maxsplit=1)
        if first and first[0].lower() in media.VOICES:
            voice, body = first[0].lower(), (first[1] if len(first) > 1 else "")
        if not body:
            return send(chat, "ऐसे लिखिए: /audio arjun आपका टेक्स्ट")
        tg("sendChatAction", data={"chat_id": chat, "action": "record_voice"})
        out = media.tts(body, f"/tmp/audio_{int(time.time())}.mp3", voice)
        return send_file(chat, out, "sendAudio", "audio", f"🎙 आवाज़: {voice}")
    if text.startswith("/edit"):
        rep = msg.get("reply_to_message") or {}
        fobj = rep.get("audio") or rep.get("voice") or rep.get("document")
        if not fobj:
            return send(chat, "किसी ऑडियो पर reply करके /edit लिखिए। जैसे: /edit speed 1.1 volume 1.4 trim 3-90 clean")
        src = download(fobj["file_id"], "/tmp/src_audio")
        out = media.edit_audio(src, f"/tmp/edited_{int(time.time())}.mp3", **media.parse_edit_args(text))
        return send_file(chat, out, "sendAudio", "audio", "✂️ एडिट किया हुआ ऑडियो")
    if text.startswith("/drive"):
        rep = msg.get("reply_to_message") or {}
        fobj = rep.get("video") or rep.get("document") or rep.get("audio") or rep.get("voice")
        if not fobj: return send(chat, "किसी फ़ाइल/वीडियो पर reply करके /drive लिखिए।")
        if not gdrive.enabled(): return send(chat, "Drive अभी जुड़ा नहीं है।")
        src = download(fobj["file_id"], "/tmp/" + (fobj.get("file_name") or f"file_{int(time.time())}"))
        fid, view, dl = gdrive.upload(src, mime=fobj.get("mime_type", "application/octet-stream"))
        return send(chat, f"📁 {view}\n⬇️ {dl}")
    if text.startswith("/form"):
        return form_task(chat, text[5:].strip(), msg)
    if text.startswith("/story"):
        parts = [p.strip() for p in text[6:].split("|")]
        if not parts[0]: return send(chat, "ऐसे लिखिए: /story कलिंग युद्ध और अशोक | 12")
        return produce(chat, "story", parts[0], int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 12)
    if text.startswith("/oneshot"):
        topic = text[8:].strip()
        if not topic: return send(chat, "ऐसे लिखिए: /oneshot मानव रोग एवं स्वास्थ्य")
        return produce(chat, "oneshot", topic)
    m_job = re.match(r"^(?:/job\s*|भर्ती\s*)(\d+)\s*(?:वीडियो|video)?$", text.strip())
    if m_job:
        lst = jobs.state().get("list", [])
        k = int(m_job.group(1))
        if not (1 <= k <= len(lst)): return send(chat, "यह नंबर सूची में नहीं है। पहले /jobs लिखिए।")
        j = lst[k - 1]
        send(chat, f"🎬 {j.get('post','')} का वीडियो बना रहा हूँ…")
        sc = jobs.script(jobs.enrich(j))
        out, full, wd = media.make_any_video(sc, style="slides", progress=lambda t: None)
        remember_sc(chat, sc)
        return deliver_video(chat, sc, out, sc["title"][:900])
    if text.strip() in ("/jobs", "भर्ती", "नई भर्ती"):
        send(chat, "🔎 नई भर्तियाँ ढूँढ रहा हूँ…")
        return jobs.check(send, chat)
    if text.startswith("/daily"):
        st, arg = daily_state(), text[6:].strip()
        if arg.startswith("add"):
            t = arg[3:].strip(); st["topics"].insert(st["i"] % max(1, len(st["topics"])), t); save_daily()
            return send(chat, f"✅ अगला दैनिक वीडियो: {t}")
        if arg in ("off", "on"):
            st["on"] = arg == "on"; save_daily(); return send(chat, f"दैनिक वीडियो {'चालू' if st['on'] else 'बंद'}")
        if arg.startswith("time"):
            st["time"] = arg[4:].strip() or "12:10"; save_daily(); return send(chat, f"⏰ समय: {st['time']} IST")
        if arg == "now":
            st["last"] = ""; st["time"] = "00:00"; daily_tick(); st["time"] = "12:10"; save_daily(); return
        nxt = [st["topics"][(st["i"] + k) % len(st["topics"])] for k in range(5)]
        return send(chat, f"⏰ रोज़ {st['time']} IST · {'चालू' if st['on'] else 'बंद'}\nअगले 5: " + ", ".join(nxt))
    if text.startswith("/script"):
        topic = text[7:].strip()
        if not topic and LAST_SCRIPT.get(chat):
            full = LAST_SCRIPT[chat]
            for i in range(0, len(full), 3900): send(chat, ("📜 पिछले वीडियो की स्क्रिप्ट:\n\n" if i == 0 else "") + full[i:i+3900])
            return
        if not topic: return send(chat, "ऐसे लिखिए: /script ध्वनि अध्याय one shot")
        send(chat, "✍️ स्क्रिप्ट लिख रहा हूँ…")
        sc = media.make_script(gemini, topic)
        return send(chat, sc.get("title", "") + "\n\n" + "\n\n".join(
            f"[{i}] {s['heading']}\n{s['narration']}" for i, s in enumerate(sc["slides"], 1)))
    if text.startswith("/video") and not text[6:].strip() or re.match(r"^(video|वीडियो)\s*(banao|banaiye|बनाओ|बनाइए|बनाना है)?\s*$", text, re.I):
        return video_wizard(chat)
    if text.startswith("/video"):
        body = text[6:].strip()
        if "\n" in body and len(body) > 200:
            send(chat, "✍️ आपकी स्क्रिप्ट को स्लाइड में बाँट रहा हूँ…")
            sc = media.script_from_text(gemini, body)
        else:
            parts = [p.strip() for p in body.split("|")]
            n = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 8
            send(chat, f"✍️ '{parts[0]}' पर {min(n,20)} स्लाइड की स्क्रिप्ट बना रहा हूँ…")
            sc = media.make_script(gemini, parts[0], min(n, 20))
        path, full, _wd = media.make_any_video(sc, style="slides", progress=lambda t: send(chat, t), shrink=not gdrive.enabled())
        LAST_SCRIPT[chat] = full; remember_sc(chat, sc)
        return deliver_video(chat, sc, path, f"🎬 {sc.get('title','')}"[:1000])
    m_sh = re.match(r"^(?:/short|/shorts|short|shorts|शॉर्ट|शॉर्ट्स)\s+(.+)$", text.strip(), re.I)
    if m_sh:
        topic = m_sh.group(1).strip()
        send(chat, f"📱 '{topic}' का Short बना रहा हूँ (लगभग 1 मिनट का, खड़ा वीडियो)…")
        out, sc, full = shorts.make(gemini, topic)
        LAST_SCRIPT[chat] = full; remember_sc(chat, sc)
        LAST_UP[chat] = {"path": out, "title": f"{sc['title']} #Shorts", "thumb": None, "shorts": True, "tags": [topic, "Smart Exam Academy", "GK Quiz"],
                         "description": f"{topic} पर 5 सवालों का क्विज़। कितने सही हुए? कमेंट में बताइए।\n#SmartExamAcademy #GKQuiz #Shorts"}
        send_file(chat, out, "sendVideo", "video", f"📱 {sc['title']} #Shorts"[:1000])
        return send(chat, "⬆️ YouTube पर डालना हो तो लिखिए: अपलोड")
    if text.strip().lower() in ("/upload", "upload", "अपलोड", "अपलोड करो", "youtube upload", "यूट्यूब अपलोड"):
        return yt_upload(chat)
    m_news = re.match(r"^(?:/news|news|न्यूज़|न्यूज|समाचार|खबर|ख़बर)\s*(.*)$", text.strip(), re.I)
    if m_news:
        send(chat, "📰 खबरें ला रहा हूँ…")
        return send(chat, news.digest(m_news.group(1).strip())[:4000])
    if re.match(r"^(/pdf|pdf|नोट्स|pdf\s*(banao|banaiye|बनाओ|बनाइए|नोट्स|notes)|notes)$", text.strip(), re.I):
        return notes_pdf(chat)
    if text.strip() in ("/script", "script", "स्क्रिप्ट", "स्क्रिप्ट भेजो", "स्क्रिप्ट दिखाओ"):
        full = LAST_SCRIPT.get(chat)
        if not full: return send(chat, "अभी कोई स्क्रिप्ट नहीं है। पहले वीडियो बनवाइए।")
        for i in range(0, len(full), 3900): send(chat, ("📜 स्क्रिप्ट:\n\n" if i == 0 else "") + full[i:i+3900])
        return
    if text.startswith("/mcq"):
        parts = [p.strip() for p in text[4:].split("|")]
        if len(parts) < 2:
            return send(chat, "ऐसे लिखिए: /mcq विषय | टॉपिक | संख्या")
        n = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 20
        send(chat, f"⏳ {n} MCQ का PDF बन रहा है…")
        path, k = make_mcq_pdf(parts[0], parts[1], min(n, 60))
        with open(path, "rb") as f:
            tg("sendDocument", data={"chat_id": chat, "caption": f"{parts[0]} · {parts[1]} · {k} MCQ"},
               files={"document": (os.path.basename(path), f, "application/pdf")})
        return
    if text.startswith("/models"):
        ms = agent.all_models(); cur = agent.load_mem().get("model", "auto")
        return send(chat, f"अभी: {cur}\n\n" + "\n".join(f"• {k} → {v}" for k, v in ms.items()) + "\n\nबदलें: /model kimi  (या /model auto)")
    if text.startswith("/model"):
        name = text[6:].strip() or "auto"
        if name != "auto" and name not in agent.all_models():
            return send(chat, "यह मॉडल सूची में नहीं है। /models देखें।")
        m = agent.load_mem(); m["model"] = name; agent.save_mem(m)
        return send(chat, f"✅ मॉडल: {name}")
    if text.startswith("/yaad"):
        f = agent.load_mem()["facts"]
        return send(chat, "\n".join(f"{i}. {x}" for i, x in enumerate(f, 1)) or "अभी कुछ याद नहीं है।")
    if text.startswith("/bhulo"):
        m = agent.load_mem(); m["facts"] = []; agent.save_mem(m); return send(chat, "सब याद मिटा दी।")
    if text.startswith("/reset"):
        m = agent.load_mem(); m["history"].pop(str(chat), None); agent.save_mem(m); return send(chat, "नई बातचीत शुरू।")
    images, files = [], {}
    if msg.get("photo"):
        images.append(open(download(msg["photo"][-1]["file_id"], f"/tmp/ph_{int(time.time())}.jpg"), "rb").read())
        text = msg.get("caption", "") or text
    if msg.get("document"):
        d = msg["document"]; name = d.get("file_name") or f"file_{int(time.time())}"
        p = download(d["file_id"], "/tmp/" + name); files[name] = p
        text = msg.get("caption", "") or text
        if name.lower().endswith(".pdf"):
            os.system(f"pdftotext -layout '{p}' /tmp/doc.txt")
            text += "\n[PDF का text]\n" + open("/tmp/doc.txt", errors="ignore").read()[:12000]
    tg("sendChatAction", data={"chat_id": chat, "action": "typing"})
    send_html(chat, agent.run(IO(chat), text, chat, images=images, files=files))


class IO:
    """What the agent can do in this Telegram chat."""
    def __init__(self, chat): self.chat = chat
    def send(self, t): send(self.chat, t)
    def typing(self): tg("sendChatAction", data={"chat_id": self.chat, "action": "typing"})
    def photo(self, path, cap=""):
        with open(path, "rb") as f: tg("sendPhoto", data={"chat_id": self.chat, "caption": cap[:1000]}, files={"photo": f})
    def doc(self, path, cap=""): send_file(self.chat, path, "sendDocument", "document", cap)
    def audio(self, path): send_file(self.chat, path, "sendAudio", "audio", "🎙")
    def video(self, path, cap=""): send_file(self.chat, path, "sendVideo", "video", f"🎬 {cap}"[:1000], always_drive=True)
    def mcq(self, subject, topic, n): return make_mcq_pdf(subject, topic, min(n, 60))
    def ask(self, question, wait=900):
        send(self.chat, "❓ " + question)
        global OFFSET
        end = time.time() + wait
        while time.time() < end:
            r = tg("getUpdates", data={"timeout": 50, "offset": OFFSET})
            for u in r.get("result", []):
                OFFSET = u["update_id"] + 1
                m = u.get("message") or {}
                if m.get("chat", {}).get("id") != self.chat: continue
                files = {}
                if m.get("document"):
                    d = m["document"]; nm = d.get("file_name") or f"file_{int(time.time())}"
                    files[nm] = download(d["file_id"], "/tmp/" + nm)
                if m.get("photo"):
                    nm = f"photo_{int(time.time())}.jpg"; files[nm] = download(m["photo"][-1]["file_id"], "/tmp/" + nm)
                return (m.get("text") or m.get("caption") or ""), files
        return "(यूज़र ने 15 मिनट में जवाब नहीं दिया — काम रोक दो)", {}


OFFSET = None


def selftest():
    print("GATEWAY token", "set" if agent.GTOKEN else "MISSING")
    try: print("SELFTEST", agent.chat([{"role": "user", "content": "नमस्ते, एक शब्द में उत्तर दो"}]))
    except Exception as e: print("SELFTEST FAIL", e)

def main():
    global OFFSET
    selftest()
    end = time.time() + RUN_SECONDS
    job = _pending()
    if job and job.get("topic"):                      # पिछले run से बचा वीडियो — सबसे पहले
        send(job["chat"], f"▶️ बचा हुआ वीडियो शुरू: {job['topic']}")
        try: produce(job["chat"], job["kind"], job["topic"], job.get("n"))
        except Exception as e: traceback.print_exc(); send(job["chat"], f"⚠️ वीडियो नहीं बना: {e}"); _pending(clear=True)
    while time.time() < end:
        try:
            r = tg("getUpdates", data={"timeout": 50, "offset": OFFSET})
            for u in r.get("result", []):
                OFFSET = u["update_id"] + 1
                if "message" in u:
                    try: handle(u["message"])
                    except Exception as e:
                        traceback.print_exc(); send(u["message"]["chat"]["id"], f"⚠️ गड़बड़ी: {e}")
        except Exception:
            traceback.print_exc(); time.sleep(5)
        try: daily_tick()
        except Exception: traceback.print_exc()
        try: jobs.tick(send, OWNER)
        except Exception: traceback.print_exc()

if __name__ == "__main__":
    main()
