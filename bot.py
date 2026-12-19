"""Smart Exam Sahayak - Telegram AI agent (runs on GitHub Actions).
AI: Vyom Gateway के नए मॉडल (agent.py) — पुराने Gemini 2.5 / OpenRouter :free मॉडल हटा दिए गए।"""
import json, os, re, time, html, traceback, threading, subprocess, requests
import datetime as dt
import photoread, vidmeta, media, jobs, gdrive, vlib, agent, notes, news, shorts, youtube, formdocs, reminders, rtps, rtps_portal, privacy, autopilot, quiz, gmail_tool, gdrive_tool, academy_admin, selfheal
import slidethemes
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
        "• फ़ोटो पढ़ना (फ़ोटो भेजते समय caption में लिखिए):\n"
        "  'हल करो' → सवाल का कदम-दर-कदम हल · 'पढ़ो' → हिंदी/English text हूबहू · 'mcq बनाओ' → फ़ोटो से 5 MCQ\n"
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
        "• /vidinfo — आख़िरी वीडियो का YouTube विवरण + अध्याय (timestamps) देखें, थंबनेल भी (कुछ अपलोड नहीं होता)\n"
        "  हर नए वीडियो के साथ अपने-आप: बड़ा हिंदी थंबनेल (विषय/सेमेस्टर बैज), सारांश, टॉपिक सूची, अध्याय, हैशटैग\n"
        "• /auto — YouTube ऑटोपायलट: रोज़ का वीडियो अपने-आप अपलोड (तय समय पर Public), नए टॉपिक, comments के जवाब, हर रविवार रिपोर्ट\n"
        "• फ़ॉर्म के काग़ज़ (फ़ोटो के साथ caption में या पहले लिखकर):\n"
        "  फ़ोटो 20-50kb 200x230 · signature 10-20kb 140x60 · photo ssc · sign ssc · photo bpsc · photo ibps\n"
        "  pdf बनाओ (फिर फ़ोटो भेजिए, अंत में 'बस') · pdf छोटा 200kb · pdf जोड़ो (फिर PDF भेजिए, अंत में 'बस')\n"
        "• /quiz हिंदी साहित्य 10 — मॉक टेस्ट: Telegram quiz में एक-एक प्रश्न (अधिकतम 20), अंत में स्कोर कार्ड\n"
        "  /quiz video (पिछले वीडियो के MCQ) · /quiz score (पिछले स्कोर) · /quiz रोको\n"
        "• /mail — Gmail की नई मेल का सार · /mail खोजो from:xyz · /mail draft नाम@x.com | विषय | क्या लिखना है (सिर्फ़ Drafts में, भेजता नहीं)\n"
        "• /drive खोजो LNMU result — Drive में फ़ाइल खोजें · /sheet पढ़ो <नाम> · /sheet लिखो <नाम> | पंक्ति: राम, 12 (पहले दिखाकर 'हाँ' पर ही) · /sheet नई नाम | कॉलम1, कॉलम2\n"
        "• /academy note BA | इतिहास | शीर्षक | link — Academy app के लिए नोट्स/टेस्ट/सूचना का *ड्राफ़्ट* · /academy drafts · /academy publish 2 (फिर 'हाँ प्रकाशित') · /academy subjects BA\n"
        "• /lessons — गड़बड़ियों से bot ने क्या सीखा (हर error पर कारण + सुझाव अपने-आप आता है)\n"
        "• रिमाइंडर: कल 8 बजे याद दिलाना पढ़ाई · 30 मिनट बाद याद दिलाना पानी · हर रोज़ सुबह 6 बजे याद दिलाना उठना\n"
        "  अलार्म कल सुबह 5 बजे उठना · /remind list (सूची) · /remind delete 2 (हटाना)\n"
        "  (Drive पर सहेजे जाते हैं; bot रीस्टार्ट में छूटे तो वापस आते ही '(देर से)' लिखकर आते हैं)\n"
        "• RTPS बिहार (जाति/आय/निवास प्रमाण-पत्र, अंचल स्तर):\n"
        "  मेरी जानकारी (एक बार भरें) · मेरी जानकारी दिखाओ · बदलो मोबाइल 98xxxxxxxx · मेरी जानकारी मिटाओ\n"
        "  RTPS जाति प्रमाण पत्र बनाओ · RTPS आय प्रमाण पत्र बनाओ · RTPS निवास प्रमाण पत्र बनाओ · RTPS स्थिति <आवेदन संख्या>\n"
        "  (captcha/OTP आपसे पूछूँगा, अपलोड और final submit से पहले आपकी 'हाँ' लूँगा; काग़ज़ काम के बाद मिटा दूँगा)\n"
        "• स्लाइड थीम (विषय के अनुसार डिज़ाइन, अपने-आप): /theme (स्थिति) · /theme list (हर थीम की झलक)\n"
        "  /theme गणित · थीम इतिहास (हमेशा यही) · /theme auto (विषय देखकर) · /theme demo / थीम नमूना (हर थीम का छोटा वीडियो) · /theme demo गणित\n"
        "• /id — आपका Telegram ID")

def tg(method, **kw):
    """Telegram API. नेटवर्क झटके (connection reset) पर 3 बार कोशिश; सिर्फ़ संदेश हो तो विफल होने पर भी
    वीडियो बनाना न रुके ({"ok": False} लौटाओ)।"""
    for i in range(3):
        try:
            return requests.post(f"{TG}/{method}", timeout=70, **kw).json()
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
            if "files" in kw: raise
            print("tg retry", method, i + 1, str(e)[:120]); time.sleep(3 * (i + 1))
    return {"ok": False, "description": "telegram network error"}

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

def send_file(chat, path, method, field, caption="", always_drive=False, name=None):
    """Telegram for files up to ~48 MB; bigger (or when asked) go to Google Drive and the link is sent.
    Drive पर गई हो तो उसका file id लौटाता है (वीडियो लाइब्रेरी के लिए)।"""
    big = os.path.getsize(path) > 48 * 1024 * 1024
    fid = None
    if gdrive.enabled() and (big or always_drive):
        send(chat, "☁️ Google Drive पर अपलोड कर रहा हूँ…")
        try:
            fid, view, dl = gdrive.upload(path, name=name, mime="video/mp4" if path.endswith(".mp4") else "application/octet-stream")
            send(chat, f"{caption}\n📁 Google Drive: {view}\n⬇️ डाउनलोड: {dl}")
            if big: return fid
        except Exception as e:
            send(chat, f"⚠️ Drive अपलोड नहीं हुआ: {e}")
            if big: return
    with open(path, "rb") as f:
        r = tg(method, data={"chat_id": chat, "caption": caption[:1000]}, files={field: (os.path.basename(path), f)})
    if not r.get("ok"):
        with open(path, "rb") as f:
            tg("sendDocument", data={"chat_id": chat, "caption": caption[:1000]}, files={"document": (os.path.basename(path), f)})
    return fid

def vname(title):
    t = re.sub(r'[\\/:*?"<>|\n]+', " ", title or "video").strip()[:90]
    return (t or "video") + ".mp4"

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
    """लौटाता है Drive file id (हो तो)।"""
    """पूरा वीडियो Drive पर (लिंक Telegram पर)। Drive न हो तो 48 MB के भागों में Telegram पर।"""
    mins = sc.get("video_minutes")
    if mins: send(chat, f"✅ वीडियो तैयार: {mins} मिनट, {media.OW}x{media.OH}")
    parts = sc.get("video_parts") or [path]
    if gdrive.enabled() or len(parts) == 1:
        return send_file(chat, sc.get("video_full") if gdrive.enabled() and sc.get("video_full") else path,
                         "sendVideo", "video", caption, always_drive=True, name=vname(sc.get("title")))
    for k, p in enumerate(parts, 1):
        send_file(chat, p, "sendVideo", "video", f"{caption} (भाग {k}/{len(parts)})"[:1000])


def custom_thumb(wd):
    """रेपो के custom_thumbs/<आज की तारीख IST>_<JOB_N>.jpg|png (Hark AI Studio से बनाकर रखता है) → 1280×720 JPEG (<2 MB)।
    न मिले तो None (बॉट अपना थंबनेल लगाएगा)।"""
    n = os.environ.get("JOB_N")
    if not n: return None
    day = (dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")
    repo = os.environ.get("GITHUB_REPOSITORY", "sonukumarbank979858-cloud/smart-exam-sahayak")
    H = {"Accept": "application/vnd.github.raw"}
    if os.environ.get("GITHUB_TOKEN"): H["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    for ext in ("jpg", "png", "jpeg"):
        try:
            r = requests.get(f"https://api.github.com/repos/{repo}/contents/custom_thumbs/{day}_{n}.{ext}", headers=H, timeout=30)
            if not r.ok or len(r.content) < 5000: continue
            import io; from PIL import Image, ImageOps
            im = ImageOps.fit(Image.open(io.BytesIO(r.content)).convert("RGB"), (1280, 720), Image.LANCZOS)
            out = f"{wd}/thumb_custom.jpg"
            for q in (92, 85, 75):
                im.save(out, "JPEG", quality=q, optimize=True)
                if os.path.getsize(out) < 1_900_000: break
            print("custom thumb:", day, n, ext, flush=True)
            return out
        except Exception: traceback.print_exc()
    return None


def produce(chat, kind, topic, n=None, auto=False):
    """kind: story | oneshot | slides. Makes video + thumbnail + YouTube text, sends to Telegram/Drive."""
    say = lambda t: send(chat, t)
    left = time_left_min()
    if left < NEED_MIN.get(kind, 40):
        _pending({"chat": chat, "kind": kind, "topic": topic, "n": n})
        return say(f"⏳ इस run में सिर्फ़ {left:.0f} मिनट बचे हैं, और यह वीडियो बनने में लगभग {NEED_MIN.get(kind, 40)} मिनट लगते हैं। "
                   "बीच में न कटे, इसलिए अगला run शुरू होते ही (हर 6 घंटे) यह अपने-आप बनेगा और Drive लिंक यहीं आएगा।")
    _pending(clear=True)
    import team
    team.stage(say, "manager", team.plan_msg(topic, kind))
    gemini_w = gemini
    try:
        guide = team.style_guide(agent.simple)                    # लेखक: सबसे अच्छे 3 वीडियो से सीखी शैली
        if guide: gemini_w = team.styled(gemini, guide)
    except Exception: traceback.print_exc()
    if kind == "story":
        say(f"✍️ '{topic}' की कहानी लिख रहा हूँ…")
        sc = media.make_story(gemini_w, topic, min(n or 12, 20)); style, tag = "story", "पूरी कहानी"
    elif kind == "oneshot":
        sc = media.make_oneshot(gemini_w, topic, progress=say); style, tag = "slides", "ONE SHOT"
    else:
        sc = media.make_script(gemini_w, topic, min(n or 8, 20)); style, tag = "slides", "REVISION"
    team.stage(say, "writer", f"स्क्रिप्ट तैयार — {len(sc.get('slides', []))} स्लाइड। अब एडिटर को दी।")
    t_start = time.time()
    path, full, wd = media.make_any_video(sc, style=style, progress=say, shrink=not gdrive.enabled())
    title = sc.get("title", topic)
    team.stage(say, "editor", f"वीडियो तैयार — बनने में {(time.time() - t_start) / 60:.0f} मिनट लगे"
               + (f", लंबाई {(sc.get('video_seconds') or 0) / 60:.0f} मिनट।" if sc.get("video_seconds") else "।"))
    fid = deliver_video(chat, sc, path, f"🎬 {title}"[:1000])
    th = None; thumbs = []
    series = next((x.get("series", "") for x in sc.get("slides", []) if x.get("kind") == "intro"), "")
    try:
        badge = __import__("thumb").badge_text(topic, series) or None   # None = AI के बताए विषय से
        th = media.thumbnail_pro(gemini, topic, title, wd, kind, badge=badge, theme=sc.get("theme"), series=series)
        thumbs = [p for p in [th, f"{wd}/thumb2.jpg", f"{wd}/thumb3.jpg"] if p and os.path.exists(p)]
        ct = custom_thumb(wd)                       # Hark का AI Studio वाला थंबनेल (custom_thumbs/तारीख_n.jpg) हो तो वही पहला
        if ct: th = ct; thumbs = [ct] + thumbs[:2]
        send_thumbs(chat, thumbs)
    except Exception as e: say(f"थंबनेल नहीं बना: {e}")
    meta = media.youtube_meta(gemini, title, topic)
    chs = vidmeta.from_script(sc)                       # असली स्लाइड-समय से अध्याय (0:00, ≥3, हर एक ≥10 सेकंड)
    desc = vidmeta.description(meta.get("title") or title, sc, meta, chs)
    say(f"📺 YouTube शीर्षक:\n{meta.get('title','')}\n\n📝 विवरण:\n{desc}\n\n🏷 टैग: {', '.join(meta.get('tags', []))}"[:4000])
    e = None
    try:
        e = vlib.add(sc.get("video_full") or path, meta.get("title") or title, fid, thumb=th, tags=meta.get("tags", []),
                     description=desc)
        e["chapters"], e["seconds"] = chs, sc.get("video_seconds") or 0
        e["topics"] = vidmeta.topic_list(sc)
        e["topic"] = topic
        if len(thumbs) > 1 and gdrive.enabled():                  # बाक़ी थंबनेल विकल्प Drive पर (थंबनेल 2/3 के लिए)
            ids = [e.get("thumb_drive")]
            for p in thumbs[1:]:
                try: ids.append(gdrive.upload(p, name=f"{os.path.basename(wd)}_{os.path.basename(p)}", mime="image/jpeg", public=False)[0])
                except Exception: traceback.print_exc(); ids.append(None)
            e["thumbs_drive"] = ids
        vlib.update(e)
    except Exception: traceback.print_exc()
    team.stage(say, "seo", f"शीर्षक, विवरण, {len(chs)} अध्याय और {len(meta.get('tags', []))} टैग तैयार।")
    if auto and e and autopilot.state()["on"] and youtube.ready():
        do_upload(chat, e, auto=True)          # ऑटोपायलट: बिना पूछे YouTube पर (तय समय पर Public)
    else:
        say("⬆️ YouTube पर डालना हो तो लिखिए: अपलोड (मैं सबसे नए 3 वीडियो दिखाकर पूछूँगा)")
    try:
        _, txt = team.checklist(kind, sc, sc.get("video_full") or path, thumbs, chs, (e or {}).get("yt"))
        team.stage(say, "manager", txt + ("\nदूसरा थंबनेल लगाना हो: थंबनेल 2" if len(thumbs) > 1 else ""))
    except Exception: traceback.print_exc()
    remember_sc(chat, sc)
    LAST_SCRIPT[chat] = full      # स्क्रिप्ट अपने-आप नहीं भेजते; "स्क्रिप्ट" लिखने पर ही

LAST_SCRIPT = {}
LAST_SC = {}
LAST_UP = {}

UP_WAIT = {}   # chat -> सूची, जिसमें से यूज़र नंबर चुनेगा

def yt_upload(chat, reply_text=""):
    """सबसे नए 3 वीडियो दिखाओ, यूज़र से पूछो कौन-सा डालना है (वीडियो याद रहते हैं — रीस्टार्ट के बाद भी)।"""
    if not youtube.ready(): return send(chat, "YouTube अभी जुड़ा नहीं है (YT_* secrets नहीं मिले)।")
    items = vlib.latest(3, prefer_drive_id=vlib.drive_id_in(reply_text), prefer_title=vlib.title_from_reply(reply_text))
    if not items: return send(chat, "अभी तक कोई वीडियो नहीं मिला। पहले वीडियो या short बनवाइए।")
    UP_WAIT[chat] = (time.time(), items)
    rows = []
    for k, e in enumerate(items, 1):
        t = e.get("title") or "(बिना नाम का वीडियो)"
        rows.append(f"{k}. {t}\n   बना: {e.get('made','')}" + (" · ✅ पहले से YouTube पर" if e.get("yt") else ""))
    send(chat, "⬆️ कौन-सा वीडियो YouTube पर डालूँ? नंबर लिखिए (1/2/3), या 'रहने दो'।\n\n" + "\n".join(rows))

TITLE_WAIT = {}   # chat -> (समय, वीडियो) — बिना नाम वाले वीडियो का शीर्षक पूछा है
LAST_YT = {}      # chat -> आख़िरी अपलोड हुआ वीडियो (शीर्षक बदलने के लिए)

def _meta_for(e, title):
    try:
        meta = media.youtube_meta(gemini, title, title)
        e["title"] = title if title else (meta.get("title") or title)
        sc = {"title": e["title"], "slides": [{"heading": t} for t in e.get("topics") or []], "video_seconds": e.get("seconds") or 0}
        e["description"] = vidmeta.description(e["title"], sc, meta, [tuple(c) for c in e.get("chapters") or []])
        e["tags"] = meta.get("tags", [])
    except Exception:
        traceback.print_exc(); e["title"] = title

def yt_pick(chat, text):
    """UP_WAIT / TITLE_WAIT का जवाब। True लौटाता है अगर संदेश इसी का था।"""
    t = text.strip()
    tw = TITLE_WAIT.get(chat)
    if tw and time.time() - tw[0] < 1800:
        TITLE_WAIT.pop(chat, None)
        if t.lower() in ("रहने दो", "नहीं", "no", "cancel", "रद्द"):
            send(chat, "ठीक है, कुछ अपलोड नहीं किया।"); return True
        e = tw[1]; _meta_for(e, t[:100])
        do_upload(chat, e); return True
    m_t = re.match(r"^(?:शीर्षक|टाइटल|title|naam|नाम)\s*(?:बदलो|बदल दो|badlo|change)?\s*[:：-]?\s+(.{3,})$", t, re.I)
    m_n = re.match(r"^(?:शीर्षक|टाइटल|title|naam|नाम)\s*(?:बदलो|बदल दो|badlo|change)?\s*[:：-]?\s*(\d)$", t, re.I)
    if m_n:                                          # SEO विकल्प नंबर से (team.py)
        if not LAST_YT.get(chat):
            for x in vlib.load():
                if x.get("yt"):
                    x.setdefault("yt_id", re.split(r"[/=]", x["yt"])[-1]); LAST_YT[chat] = x; break
        e = LAST_YT.get(chat); opts = (e or {}).get("title_options") or []
        k = int(m_n.group(1))
        if not e or not 1 <= k <= len(opts):
            send(chat, "इस वीडियो के शीर्षक-विकल्प नहीं मिले। पूरा नया शीर्षक लिखिए: शीर्षक बदलो नया शीर्षक"); return True
        new_t = opts[k - 1] + (" #Shorts" if e.get("shorts") and "#shorts" not in opts[k - 1].lower() else "")
        try:
            e["title"] = new_t[:100]
            youtube.set_title(e["yt_id"], e["title"], e.get("description", ""), e.get("tags"))
            vlib.update(e)
            send(chat, f"✅ शीर्षक {k} लगा दिया: '{e['title']}'\n🔗 {e.get('yt')}")
        except Exception as ex:
            traceback.print_exc(); send(chat, f"⚠️ शीर्षक नहीं बदला: {str(ex)[:300]}")
        return True
    if m_t and not LAST_YT.get(chat):
        for x in vlib.load():                       # रीस्टार्ट के बाद: लाइब्रेरी में आख़िरी अपलोड
            if x.get("yt"):
                x.setdefault("yt_id", re.split(r"[/=]", x["yt"])[-1]); LAST_YT[chat] = x; break
    if m_t and LAST_YT.get(chat):
        e = LAST_YT[chat]; _meta_for(e, m_t.group(1).strip()[:100])
        try:
            youtube.set_title(e["yt_id"], e["title"], e.get("description", ""), e.get("tags"))
            vlib.update(e)
            send(chat, f"✅ मैंने शीर्षक बदल दिया है: '{e['title']}'\n🔗 {e.get('yt')}")
        except Exception as ex:
            traceback.print_exc(); send(chat, f"⚠️ शीर्षक नहीं बदला: {str(ex)[:300]}")
        return True
    w = UP_WAIT.get(chat)
    if not w: return False
    if time.time() - w[0] > 1800: UP_WAIT.pop(chat, None); return False   # 30 मिनट बाद सूची पुरानी
    items = w[1]
    tl = t.lower()
    if tl in ("रहने दो", "नहीं", "no", "cancel", "रद्द"):
        UP_WAIT.pop(chat, None); send(chat, "ठीक है, कुछ अपलोड नहीं किया।"); return True
    m = re.match(r"^(?:अपलोड\s*|upload\s*)?([1-9१-९])$", tl)
    if not m: return False
    k = int(m.group(1).translate(str.maketrans("१२३४५६७८९", "123456789")))
    if k > len(items): send(chat, f"1 से {len(items)} के बीच नंबर लिखिए।"); return True
    e = UP_WAIT.pop(chat)[1][k - 1]
    if not e.get("title"):
        TITLE_WAIT[chat] = (time.time(), e)
        send(chat, f"✏️ इस वीडियो (बना: {e.get('made','')}) का नाम मेरे पास नहीं है। YouTube शीर्षक लिखिए, "
                   "जैसे: भारतीय ज्ञान परंपरा, कला एवं संस्कृति | One Shot")
        return True
    if not e.get("description"): _meta_for(e, e["title"])
    do_upload(chat, e)
    return True

def yt_reply_upload(chat, rep):
    """जिस वीडियो/Drive-लिंक संदेश पर reply करके 'upload' लिखा, वही वीडियो सीधे अपलोड (सूची नहीं)।"""
    if not youtube.ready(): return send(chat, "YouTube अभी जुड़ा नहीं है (YT_* secrets नहीं मिले)।")
    txt = rep.get("text") or rep.get("caption") or ""
    did, title = vlib.drive_id_in(txt), vlib.title_from_reply(txt)
    title = re.sub(r"\s*\((?:भाग|part)\s*\d+/\d+\)$", "", title).strip()[:100]
    vobj = rep.get("video") or (rep.get("document") if str((rep.get("document") or {}).get("mime_type", "")).startswith("video") else None)
    e = None
    if did:
        e = next((x for x in vlib.load() if x.get("drive_id") == did), None) or \
            {"id": int(time.time() * 1000), "drive_id": did, "path": None, "title": "", "tags": [], "description": "", "shorts": "#shorts" in txt.lower(), "yt": None}
    elif vobj:
        if (vobj.get("file_size") or 0) > 20 * 1024 * 1024:
            return send(chat, "यह वीडियो Telegram से उठाने के लिए बड़ा है (20 MB से ज़्यादा)। इसके ऊपर वाले 'Google Drive' लिंक वाले संदेश पर reply करके upload लिखिए।")
        out = download(vobj["file_id"], f"/tmp/tg_{vobj.get('file_unique_id', int(time.time()))}.mp4")
        e = {"id": int(time.time() * 1000), "drive_id": None, "path": out, "title": "", "tags": [], "description": "", "shorts": "#shorts" in txt.lower(), "yt": None}
    else:
        return yt_upload(chat)            # reply किसी वीडियो पर नहीं — सबसे नए 3 दिखाओ
    if e.get("yt"):
        return send(chat, f"यह वीडियो पहले ही YouTube पर डाल चुका हूँ: {e['yt']}")
    if title and not e.get("title"): e["title"] = title
    if not e.get("title"):
        TITLE_WAIT[chat] = (time.time(), e)
        return send(chat, "✏️ इस वीडियो का नाम मेरे पास नहीं है। YouTube शीर्षक लिखिए।")
    if not e.get("description"): _meta_for(e, e["title"])
    return do_upload(chat, e)

def do_upload(chat, e, auto=False):
    title = e.get("title") or "Smart Exam Academy"
    send(chat, f"⬆️ '{title}' YouTube पर डाल रहा हूँ… (बड़ा वीडियो हो तो कुछ मिनट लगेंगे)")
    try:
        path = vlib.local_file(e)
        if not path: return send(chat, "⚠️ इस वीडियो की फ़ाइल नहीं मिली (न डिस्क पर, न Drive पर)।")
        pa = autopilot.publish_at() if auto else None
        approve = bool(auto and autopilot.state().get("approve"))      # पब्लिश बटन मालिक के हाथ
        kw = {"publish_at": pa[0]} if pa and not approve else {}
        desc = vidmeta.ensure_chapters(e.get("description", ""), e.get("chapters"), e.get("seconds") or 0)   # अध्याय कभी न छूटें
        seo = ""
        if auto:                                                       # SEO कर्मचारी: 5 शीर्षक + लोगों की खोज
            try:
                import team
                opts, words = team.title_options(agent.simple, title, e.get("topic", ""))
                e["title_options"] = opts
                if words: e["tags"] = team.extra_tags(e.get("tags"), words)
                if len(opts) > 1: seo = team.seo_note(opts, words)
            except Exception: traceback.print_exc()
        vid, link = youtube.upload(path, title, desc, e.get("tags"),
                                   "private" if approve else (autopilot.state()["privacy"] if auto else "private"),
                                   vlib.local_thumb(e), e.get("shorts"), **kw)
        e["yt"], e["yt_id"] = link, vid
        if approve:
            try:
                import team
                q = team._rd("approve_queue.json", [])
                q.append({"vid": vid, "title": title, "link": link, "slot": pa[0] if pa else "", "slot_txt": pa[1] if pa else ""})
                team._wr("approve_queue.json", q[-20:])
            except Exception: traceback.print_exc()
        LAST_YT[chat] = e
        try: vlib.update(e)
        except Exception: traceback.print_exc()
        when = (("🔒 Private है — आपकी मंज़ूरी का इंतज़ार। देखकर लिखिए: /publish (सूची) या /publish 1"
                 + (f" ({pa[1]} IST पर Public होगा)" if pa else "")) if approve else
                f"⏰ {pa[1]} IST पर अपने-आप Public होगा।" if pa else
                ("अभी Private है — YouTube Studio में देखकर Public कर दीजिए।" if not auto or autopilot.state()["privacy"] == "private" else "Public डाला।"))
        send(chat, f"✅ मैंने अपलोड कर दिया है: '{title}'\n🔗 {link}\n{when}\n"
                   "(Google की unverified ऐप हो तो YouTube इसे Private ही रखता है — तब Studio में Public करना होगा।)\n"
                   "शीर्षक बदलना हो तो लिखिए: शीर्षक बदलो नया शीर्षक")
        if seo: send(chat, seo)
    except Exception as ex:
        traceback.print_exc(); send(chat, f"⚠️ अपलोड नहीं हुआ: {str(ex)[:300]}")

def send_thumbs(chat, thumbs):
    """थंबनेल विकल्प एक साथ (album) — पहला YouTube पर लगेगा।"""
    if not thumbs: return
    if len(thumbs) == 1:
        with open(thumbs[0], "rb") as f:
            tg("sendPhoto", data={"chat_id": chat, "caption": "🖼 YouTube थंबनेल (1280×720)"}, files={"photo": ("thumb.jpg", f)})
        return
    files, media_ = {}, []
    for i, p in enumerate(thumbs, 1):
        files[f"t{i}"] = (f"thumb{i}.jpg", open(p, "rb"))
        media_.append({"type": "photo", "media": f"attach://t{i}",
                       **({"caption": f"🖼 थंबनेल डिज़ाइनर: {len(thumbs)} विकल्प। 1 लगेगा; बदलना हो तो लिखिए: थंबनेल 2"} if i == 1 else {})})
    try: tg("sendMediaGroup", data={"chat_id": chat, "media": json.dumps(media_, ensure_ascii=False)}, files=files)
    finally:
        for f in files.values(): f[1].close()

def thumb_pick(chat, text):
    m = re.match(r"^(?:थंबनेल|thumbnail|thumb)\s*(?:बदलो|badlo|change)?\s*(\d)$", text.strip(), re.I)
    if not m: return False
    k = int(m.group(1))
    e = LAST_YT.get(chat)
    if not e:
        for x in vlib.load():
            if x.get("yt"): x.setdefault("yt_id", re.split(r"[/=]", x["yt"])[-1]); e = LAST_YT[chat] = x; break
    ids = (e or {}).get("thumbs_drive") or []
    if not e or not 1 <= k <= len(ids) or not ids[k - 1]:
        send(chat, "इस वीडियो के थंबनेल-विकल्प नहीं मिले।"); return True
    try:
        p = gdrive.download(ids[k - 1], f"/tmp/thpick_{ids[k - 1]}.jpg")
        stt, why = youtube.set_thumbnail(e["yt_id"], p)
        if stt == "ok":
            e["thumb_drive"] = ids[k - 1]; vlib.update(e)
            send(chat, f"✅ थंबनेल {k} लगा दिया।\n🔗 {e.get('yt')}")
        else: send(chat, f"⚠️ थंबनेल नहीं लगा ({why or stt}). YouTube quota हो तो दोपहर 1:30 IST के बाद फिर लिखिए।")
    except Exception as ex:
        traceback.print_exc(); send(chat, f"⚠️ थंबनेल नहीं लगा: {str(ex)[:300]}")
    return True

def team_cmd(chat, text):
    """/ideas [अभी] · /idea N · /publish [N] [अभी] — YouTube टीम (team.py)।"""
    import team
    t = text.strip()
    if thumb_pick(chat, t): return True
    m = re.match(r"^/team\s+(.{3,})$", t, re.I)                 # एक लाइन → पूरी टीम (मैनेजर काम बाँटे)
    if m:
        produce(chat, "oneshot", m.group(1).strip()[:80], auto=True); return True
    if re.match(r"^/?(शैली|style)\s*(सीखो|learn|अभी)?$", t, re.I):
        g = team.learn_style(agent.simple)
        send(chat, ("✍️ लेखक ने सबसे ज़्यादा देखे गए 3 वीडियो से शैली सीखी:\n" + g) if g else "शैली सीखने के लिए अभी YouTube से आँकड़े नहीं मिले।")
        return True
    if re.match(r"^/?(ideas|आइडिया)\s*(अभी|now|abhi)$", t, re.I):
        send(chat, "🧠 रिसर्चर काम पर: 10 आइडिया, कारण और स्रोत के साथ… (2-3 मिनट)")
        team.research_tick(send, chat, agent.simple, agent.web_search,
                           lambda: daily_state()["topics"][:daily_state()["i"]], force=True); return True
    if re.match(r"^/?(ideas|आइडिया)$", t, re.I):
        st = team._rd(team.IDEAS_FILE, {})
        txt = team.ideas_text(st.get("ideas") or [], st.get("made", ""))
        for i in range(0, len(txt), 3900): send(chat, txt[i:i + 3900])
        return True
    m = re.match(r"^/?(?:idea|आइडिया)\s+(\d{1,2})$", t, re.I)
    if m:
        team.pick_idea(send, chat, int(m.group(1))); return True
    m = re.match(r"^/publish(?:\s+(\d{1,2}))?(?:\s+(अभी|now|abhi))?$", t, re.I)
    if m:
        q = team._rd("approve_queue.json", [])
        if not m.group(1):
            if not q: send(chat, "मंज़ूरी के लिए कोई वीडियो नहीं रुका है।"); return True
            send(chat, "🔒 मंज़ूरी का इंतज़ार:\n" + "\n".join(
                f"{i}. {x['title'][:70]}\n   {x['link']}" + (f"  (समय: {x['slot_txt']})" if x.get("slot_txt") else "")
                for i, x in enumerate(q, 1)) + "\n\nलिखिए: /publish 1 (तय समय पर) या /publish 1 अभी"); return True
        k = int(m.group(1))
        if not 1 <= k <= len(q): send(chat, "यह नंबर सूची में नहीं है। देखें: /publish"); return True
        x = q[k - 1]
        try:
            from datetime import datetime, timezone, timedelta
            slot = x.get("slot")
            later = bool(slot) and not m.group(2) and datetime.strptime(slot, "%Y-%m-%dT%H:%M:%S.000Z").replace(
                tzinfo=timezone.utc) > datetime.now(timezone.utc) + timedelta(minutes=5)
            team.set_public(x["vid"], slot if later else None)
            team._wr("approve_queue.json", [y for y in q if y["vid"] != x["vid"]])
            send(chat, f"✅ '{x['title'][:70]}' " + (f"{x['slot_txt']} IST पर Public होगा।" if later else "अभी Public कर दिया।") + f"\n🔗 {x['link']}")
        except Exception as ex:
            traceback.print_exc(); send(chat, f"⚠️ Public नहीं हुआ: {str(ex)[:300]}")
        return True
    return False

def vid_info(chat):
    """आख़िरी बने वीडियो का YouTube विवरण + अध्याय + थंबनेल — सिर्फ़ दिखाना, कुछ अपलोड/Public नहीं।"""
    lib = vlib.load()
    e = lib[0] if lib else None
    txt = vidmeta.preview(e)
    for k in range(0, len(txt), 3900): send(chat, txt[k:k + 3900])
    th = vlib.local_thumb(e) if e else None
    if th:
        try:
            with open(th, "rb") as f:
                tg("sendPhoto", data={"chat_id": chat, "caption": "🖼 YouTube थंबनेल (1280×720)"}, files={"photo": ("thumb.jpg", f)})
        except Exception: traceback.print_exc()
    if e and not e.get("yt"): send(chat, "⬆️ YouTube पर डालना हो तो लिखिए: अपलोड")

def remember_sc(chat, sc):
    """PDF नोट्स के लिए पिछले वीडियो की स्लाइड रखो (Drive पर भी, ताकि रीस्टार्ट के बाद मिले)।"""
    LAST_SC[chat] = sc
    try:
        if gdrive.enabled(): gdrive.write_json("last_script.json", sc)
    except Exception: traceback.print_exc()

def revoice(chat, name):
    """पिछली स्क्रिप्ट वही रखकर सिर्फ़ आवाज़ बदलकर वीडियो दोबारा बनाना (Supertonic की 10 आवाज़ें)।"""
    code = media.ST_NAMES.get(name)
    if not code:
        return send(chat, "🎙 किस आवाज़ में? लिखिए, जैसे: आवाज़ बदलो वीर\nआवाज़ें: " + media.ST_LIST)
    sc = LAST_SC.get(chat)
    if not sc and gdrive.enabled():
        try: sc = gdrive.read_json("last_script.json")
        except Exception: traceback.print_exc()
    media.ST_VOICE = code          # आगे के वीडियो भी इसी आवाज़ में (इस run तक)
    if not sc: return send(chat, f"✅ आवाज़ {name} चुनी। अभी कोई पिछली स्क्रिप्ट नहीं मिली — अगला वीडियो इसी आवाज़ में बनेगा।")
    say = lambda t: send(chat, t)
    say(f"🎙 वही स्क्रिप्ट ({len(sc.get('slides', []))} स्लाइड), नई आवाज़ {name} में वीडियो दोबारा बना रहा हूँ…")
    try:
        style = "story" if sc.get("style") == "story" else "slides"
        path, full, wd = media.make_any_video(sc, style=style, progress=say, shrink=not gdrive.enabled())
        deliver_video(chat, sc, path, f"🎬 {sc.get('title', '')} — आवाज़: {name}"[:1000])
    except Exception as e:
        traceback.print_exc(); say(f"⚠️ आवाज़ बदलकर वीडियो नहीं बना: {e}")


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
    if os.environ.get("DAILY_IN_BOT") != "1": return   # रोज़ के वीडियो (2 लंबे + 1 Short) अब factory.py / daily6.yml बनाता है
    st = daily_state()
    now = dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)
    today = now.strftime("%Y-%m-%d")
    if not st["on"] or st["last"] == today or now.strftime("%H:%M") < st["time"]: return
    if now.hour >= 20: return
    if st["i"] >= len(st["topics"]):                  # टॉपिक ख़त्म: ताज़ा परीक्षाओं के हिसाब से नए खुद चुनो
        new = autopilot.new_topics(agent.simple, agent.web_search, done=st["topics"])
        if new:
            st["topics"] += new; save_daily()
            send(OWNER, "📚 नए टॉपिक चुने: " + ", ".join(new))
    topic = st["topics"][st["i"] % len(st["topics"])]
    st["last"], st["i"] = today, st["i"] + 1; save_daily()
    kind = "story" if st["i"] % 3 == 0 else "oneshot"
    send(OWNER, f"⏰ आज का वीडियो ({today}): {topic} — {'कहानी' if kind=='story' else 'वन-शॉट'}")
    try: produce(OWNER, kind, topic, auto=True)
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


# ---------------- फ़ॉर्म के काग़ज़ (Day 2) ----------------
DOC_WAIT = {}       # chat -> spec: अगली फ़ोटो इस आकार में बदलनी है
COLLECT = {}        # chat -> {"mode": "images"|"merge", "files": [...], "clean": bool}
SHRINK_WAIT = {}    # chat -> target KB: अगली PDF छोटी करनी है
DONE_RE = re.compile(r"^\s*/?(बस|done|हो गया|हो गई|ho gaya|bas|finish|पूरा)\s*$", re.I)
CANCEL_RE = re.compile(r"^\s*/?(रद्द|cancel|रहने दो|छोड़ो)\s*$", re.I)
PDF_MAKE_RE = re.compile(r"^\s*/?(?:pdf|पीडीएफ)\s*(?:बनाओ|बनाइए|बना दो|banao|bana do|make)(?P<rest>.*)$", re.I)
PDF_SHRINK_RE = re.compile(r"^\s*/?(?:pdf|पीडीएफ)\s*(?:छोटा|छोटी|chhota|compress|kam|कम)(?P<rest>.*)$", re.I)
PDF_MERGE_RE = re.compile(r"^\s*/?(?:pdf|पीडीएफ)\s*(?:जोड़ो|जोड़ दो|जोडो|jodo|merge)(?P<rest>.*)$", re.I)
IMG_EXT = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff")


def msg_image(m):
    """संदेश (या जिस पर reply है) की फ़ोटो डाउनलोड करो। File की तरह भेजी फ़ोटो सबसे अच्छी (Telegram दबाता नहीं)।"""
    for x in (m, m.get("reply_to_message") or {}):
        if x.get("photo"):
            return download(x["photo"][-1]["file_id"], f"/tmp/img_{x['photo'][-1]['file_unique_id']}.jpg")
        d = x.get("document") or {}
        nm = (d.get("file_name") or "").lower()
        if d and ((d.get("mime_type") or "").startswith("image/") or nm.endswith(IMG_EXT)):
            return download(d["file_id"], f"/tmp/img_{d['file_unique_id']}{os.path.splitext(nm)[1] or '.jpg'}")
    return None


def msg_pdf(m):
    for x in (m, m.get("reply_to_message") or {}):
        d = x.get("document") or {}
        if d and ((d.get("mime_type") == "application/pdf") or (d.get("file_name") or "").lower().endswith(".pdf")):
            return download(d["file_id"], f"/tmp/in_{d['file_unique_id']}.pdf"), d.get("file_name") or "file.pdf"
    return None, None


def send_doc(chat, path, cap):
    """हमेशा document की तरह (photo की तरह भेजने पर Telegram उसे दबा देता है और KB बदल जाता है)।"""
    with open(path, "rb") as f:
        r = tg("sendDocument", data={"chat_id": chat, "caption": cap[:1000], "disable_content_type_detection": "true"},
               files={"document": (os.path.basename(path), f)})
    if not r.get("ok"): send(chat, "⚠️ फ़ाइल नहीं भेज पाया: " + str(r.get("description", ""))[:200])


def do_form_image(chat, src, spec):
    send(chat, "🖼 आकार बदल रहा हूँ…")
    path, info = formdocs.make_form_image(src, spec)
    send_doc(chat, path, formdocs.caption(info, spec))
    return path, info


def kb_of(p): return round(os.path.getsize(p) / 1024, 1)


def finish_collect(chat):
    c = COLLECT.pop(chat, None)
    if not c or not c["files"]: return send(chat, "कोई फ़ाइल नहीं मिली, इसलिए PDF नहीं बनी।")
    out = f"/tmp/{'scan' if c['mode'] == 'images' else 'merged'}_{int(time.time())}.pdf"
    if c["mode"] == "images":
        send(chat, f"📄 {len(c['files'])} फ़ोटो से PDF बना रहा हूँ…")
        formdocs.images_to_pdf(c["files"], out, clean=c.get("clean"))
        cap = f"✅ PDF: {len(c['files'])} पेज (A4) · {kb_of(out)} KB"
        if kb_of(out) > 200: cap += "\nछोटी चाहिए तो इस PDF पर reply करके लिखिए: pdf छोटा 200kb"
    else:
        if len(c["files"]) < 2: return send(chat, "जोड़ने के लिए कम से कम 2 PDF चाहिए।")
        formdocs.merge_pdfs(c["files"], out)
        cap = f"✅ {len(c['files'])} PDF जुड़ गईं · {kb_of(out)} KB"
    send_doc(chat, out, cap)


def do_shrink(chat, src, target):
    send(chat, f"🗜 PDF को {target:g} KB से छोटा कर रहा हूँ…")
    before = kb_of(src)
    out, kb, method, ok = formdocs.compress_pdf(src, f"/tmp/small_{int(time.time())}.pdf", target)
    cap = f"{'✅' if ok else '⚠️'} {before} KB → {kb} KB (लक्ष्य {target:g} KB) · तरीका: {method}"
    if not ok: cap += "\nइससे छोटा करने पर पढ़ना मुश्किल हो जाएगा। पेज कम कीजिए या लक्ष्य थोड़ा बढ़ाइए।"
    if "dpi" in method: cap += "\n(पेज तस्वीर बनाकर छोटे किए गए हैं, इसलिए text select नहीं होगा।)"
    send_doc(chat, out, cap)


def docs_handle(chat, msg, text):
    """फ़ॉर्म-काग़ज़ वाले संदेश संभालो। संभाल लिया तो True।"""
    has_file = bool(msg.get("photo") or msg.get("document"))
    if chat in COLLECT:
        c = COLLECT[chat]
        if DONE_RE.match(text): finish_collect(chat); return True
        if CANCEL_RE.match(text): COLLECT.pop(chat, None); send(chat, "ठीक है, रद्द कर दिया।"); return True
        if has_file:
            p = msg_image(msg) if c["mode"] == "images" else msg_pdf(msg)[0]
            if not p:
                send(chat, "यह " + ("फ़ोटो" if c["mode"] == "images" else "PDF") + " नहीं है। सही फ़ाइल भेजिए, या 'बस' लिखिए।"); return True
            c["files"].append(p)
            send(chat, f"✅ {len(c['files'])} जुड़ी। और भेजिए, या 'बस' लिखिए।"); return True
    m = PDF_MAKE_RE.match(text)
    if m and not re.search(r"नोट्स|notes", m.group("rest"), re.I):
        COLLECT[chat] = {"mode": "images", "files": [], "clean": bool(re.search(r"साफ़|साफ|clean|scan", m.group("rest"), re.I))}
        first = msg_image(msg) if has_file else None
        if first: COLLECT[chat]["files"].append(first)
        send(chat, "📷 अब फ़ोटो भेजिए (एक-एक या एक साथ)। पूरा होने पर 'बस' लिखिए।\n"
                   "हर फ़ोटो एक A4 पेज बनेगी। काग़ज़ को सफ़ेद-साफ़ करना हो तो 'pdf बनाओ साफ़' लिखिए।"
                   "\n(पिछले वीडियो के नोट्स चाहिए तो 'नोट्स' लिखिए।)" + (f"\n✅ 1 जुड़ी।" if first else ""))
        return True
    m = PDF_MERGE_RE.match(text)
    if m:
        COLLECT[chat] = {"mode": "merge", "files": [], "clean": False}
        p = msg_pdf(msg)[0] if has_file else None
        if p: COLLECT[chat]["files"].append(p)
        send(chat, "📎 अब PDF फ़ाइलें उसी क्रम में भेजिए जिसमें जोड़नी हैं। पूरा होने पर 'बस' लिखिए।"); return True
    m = PDF_SHRINK_RE.match(text)
    if m:
        target = formdocs.parse_kb(m.group("rest"))
        if not target: send(chat, "कितना छोटा? ऐसे लिखिए: pdf छोटा 200kb"); return True
        src, _ = msg_pdf(msg)
        if src: do_shrink(chat, src, target)
        else:
            SHRINK_WAIT[chat] = target; send(chat, f"📄 अब वह PDF भेजिए जिसे {target:g} KB से छोटा करना है।")
        return True
    if chat in SHRINK_WAIT and has_file:
        src, _ = msg_pdf(msg)
        if src: do_shrink(chat, src, SHRINK_WAIT.pop(chat)); return True
    spec = formdocs.parse_doc_command(text)
    if spec:
        src = msg_image(msg)
        if src: do_form_image(chat, src, spec)
        else:
            DOC_WAIT[chat] = spec
            send(chat, "📷 अब " + ("फ़ोटो" if spec["kind"] == "photo" else "हस्ताक्षर की फ़ोटो") +
                 " भेजिए। सबसे अच्छा: 📎 → File की तरह भेजें (Telegram फ़ोटो को दबाता नहीं)।")
        return True
    if chat in DOC_WAIT and has_file:
        src = msg_image(msg)
        if src: do_form_image(chat, src, DOC_WAIT.pop(chat)); return True
    return False


# ---------------- रिमाइंडर (Day 3) ----------------
REM_LIST_RE = re.compile(r"^\s*/?(?:reminders|रिमाइंडर सूची|मेरे रिमाइंडर|रिमाइंडर लिस्ट|remind\s*list|alarms|अलार्म सूची)\s*$", re.I)
REM_DEL_RE = re.compile(r"^\s*/?(?:remind|रिमाइंडर|reminder|अलार्म)\s*(?:हटाओ|हटा दो|delete|del|remove|rm|मिटाओ)\s*(\d+)\s*$", re.I)
REM_USAGE = ("⏰ ऐसे लिखिए:\n• याद दिलाना कल 10 बजे दवा लेना\n• हर दिन 7 बजे पढ़ाई\n• 30 मिनट बाद पानी\n"
             "• हर सोमवार शाम 6 बजे टेस्ट\n• अलार्म कल सुबह 5 बजे उठना (3 बार बजेगा + आवाज़)\n"
             "• /remind list — सूची · /remind delete 2 — हटाना")


def reminder_handle(chat, text):
    if REM_LIST_RE.match(text): send(chat, reminders.listing(chat)); return True
    m = REM_DEL_RE.match(text)
    if m:
        it = reminders.delete(chat, int(m.group(1)))
        send(chat, f"🗑 हटा दिया: {it['text']}" if it else "यह नंबर सूची में नहीं है। /reminders देखिए।"); return True
    if re.match(r"^\s*/?(remind|reminder|रिमाइंडर|अलार्म|alarm|याद दिलाना)\s*$", text, re.I):
        send(chat, REM_USAGE); return True
    if not reminders.is_reminder(text): return False
    if reminders.has_trigger(text):
        r = reminders.parse(text, ask=lambda p: agent.simple(p, as_json=True))
    else:   # 'याद दिलाना' नहीं लिखा: सिर्फ़ पक्का regex, वरना आम बातचीत की तरह
        r = reminders.parse_regex(text, strict=True)
        if not r: return False
    if not r: send(chat, "समय समझ नहीं आया। " + REM_USAGE); return True
    if r.get("error"): send(chat, f"⚠️ {r['error']}। कोई आगे का समय बताइए।"); return True
    it = reminders.add(chat, r)
    n = [i["id"] for i in reminders.visible(chat)].index(it["id"]) + 1
    msg = (f"✅ {'⏰ अलार्म' if it['alarm'] else '🔔 रिमाइंडर'} लगा दिया: {it['text']}\n"
           f"🕒 {reminders.fmt_when(it['due'])} IST {reminders.fmt_repeat(it.get('repeat'))}".rstrip())
    if r.get("guessed"): msg += f"\n(ℹ️ {r['guessed']})"
    if it["alarm"]: msg += "\n📢 उस समय 3 संदेश (1-1 मिनट पर) + आवाज़ आएगी। फ़ोन में इस bot की notification आवाज़ तेज़ रखिए।"
    msg += f"\nग़लत हो तो: /remind delete {n}"
    send(chat, msg); return True


def alarm_voice(chat, text):
    """अलार्म पर आवाज़ वाला संदेश (voice note) — फ़ोन पर ज़्यादा ध्यान खींचता है।"""
    mp3 = f"/tmp/alarm_{int(time.time())}.mp3"
    media.tts(f"अलार्म! {text}. अलार्म! {text}.", mp3, "arjun")
    ogg = mp3[:-4] + ".ogg"
    try:
        subprocess.run(["ffmpeg", "-y", "-i", mp3, "-c:a", "libopus", "-b:a", "48k", ogg], check=True, capture_output=True, timeout=120)
        with open(ogg, "rb") as f:
            r = tg("sendVoice", data={"chat_id": chat, "caption": "⏰ अलार्म"}, files={"voice": ("alarm.ogg", f)})
        if r.get("ok"): return
    except Exception: traceback.print_exc()
    with open(mp3, "rb") as f:
        tg("sendAudio", data={"chat_id": chat, "caption": "⏰ अलार्म"}, files={"audio": ("alarm.mp3", f)})


# ---------------- मॉक टेस्ट क्विज़ (Day 8) ----------------
def send_poll(data):
    return tg("sendPoll", data=data)


def last_script_for_quiz():
    sc = LAST_SC.get(OWNER) or next(iter(LAST_SC.values()), None)
    if not sc and gdrive.enabled():
        sc = gdrive.read_json("last_script.json")
    return sc


def quiz_handle(chat, text):
    return quiz.handle(chat, text, lambda p: agent.simple(p, as_json=True), send_poll, send, last_script_for_quiz,
                       typing=lambda: tg("sendChatAction", data={"chat_id": chat, "action": "typing"}))


def quiz_answer(pa):
    """poll_answer update (क्विज़ के जवाब) — सिर्फ़ मालिक के।"""
    if OWNER and (pa.get("user") or {}).get("id") != OWNER: return False
    try: return quiz.on_answer(pa, send_poll, send)
    except Exception: traceback.print_exc(); return False


# ---------------- RTPS बिहार (Day 4) ----------------
def rtps_handle(chat, text):
    """मेरी जानकारी / बदलो … / RTPS जाति|आय|निवास प्रमाण पत्र बनाओ / RTPS स्थिति … — संभाला तो True।"""
    if not rtps.command(text): return False
    tg("sendChatAction", data={"chat_id": chat, "action": "typing"})
    out = rtps.handle(IO(chat), text, rtps_portal.Portal, formdocs)
    if out: send(chat, out)
    return True


FORM_TASK = ("[फ़ॉर्म भरने का काम — skills/form-filling.md के नियम मानो]\n"
             "साइट: {url}\nकाम: {what}\n"
             "क़दम: 1) browser_open 2) browser_view + browser_missing 3) इस पेज की ज़रूरी जानकारी एक साथ ask_user से पूछो "
             "4) भरो 5) captcha पर browser_captcha, OTP पर ask_user 6) final submit से पहले confirm 7) शुल्क आए तो confirm में राशि बताकर हाँ लो, UPI/QR चुनो, payment_wait (यूज़र अपने ऐप से भरेगा); पासवर्ड/बैंक/PIN यूज़र खुद। "
             "9) अंत में रसीद/फ़ॉर्म browser_download या page_pdf से PDF भेजो। "
             "8) फ़ोटो/हस्ताक्षर/PDF अपलोड वाले field पर: पेज पर लिखा आकार (KB, px, JPG/PDF) यूज़र को बताओ, ask_user से फ़ाइल माँगो, "
             "आकार ग़लत हो तो doc_resize/pdf_shrink से ठीक करो, फिर browser_upload (system अपलोड से पहले यूज़र की हाँ लेगा)।")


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
    send(chat, "✅ शुरू कर रहा हूँ। हर ज़रूरी जानकारी आपसे पूछूँगा; captcha/OTP/final submit पर रुकूँगा। शुल्क आया तो QR/UPI आपको भेजूँगा, आप भरेंगे, फिर मैं आगे बढ़कर रसीद का PDF भेजूँगा। बीच में रोकना हो तो 'रोको' लिखिए।")
    tg("sendChatAction", data={"chat_id": chat, "action": "typing"})
    return send_html(chat, agent.run(io, FORM_TASK.format(url=url, what=what.strip() or "जो फ़ॉर्म पेज पर है"), chat, max_steps=60))


# ---------------- विषय के अनुसार स्लाइड थीम (दिन 10, अतिरिक्त) ----------------
_DEMO_LOCK = threading.Lock()


def send_theme_previews(chat):
    send(chat, "🖼 हर थीम की झलक भेज रहा हूँ (शीर्षक · प्रश्न · सही उत्तर)…")
    for k, t in slidethemes.THEMES.items():
        try:
            p = slidethemes.preview(k, f"/tmp/theme_{k}.jpg")
            with open(p, "rb") as f:
                tg("sendPhoto", data={"chat_id": chat, "caption": f"🎨 {t['name']} — {t['subject']}\n/theme {k}"},
                   files={"photo": (f"theme_{k}.jpg", f)})
        except Exception as e:
            traceback.print_exc(); send(chat, f"⚠️ {t['name']} की झलक नहीं बनी: {e}")


def theme_demos(chat, keys=None, auto=False):
    """असली वीडियो-pipeline (media.make_any_video) से हर थीम का छोटा नमूना वीडियो, एक-एक करके।"""
    if not _DEMO_LOCK.acquire(blocking=False):
        return send(chat, "⏳ थीम नमूने पहले से बन रहे हैं, पूरे होते ही यहीं आएँगे।")
    try:
        keys = keys or list(slidethemes.THEMES)
        send(chat, ("🎨 नई सुविधा: अब वीडियो की स्लाइडें विषय के अनुसार अलग डिज़ाइन में बनेंगी। " if auto else "") +
             f"🎬 {len(keys)} थीम के नमूना वीडियो बना रहा हूँ (हर एक लगभग 20 सेकंड)…")
        for i, k in enumerate(keys, 1):
            t = slidethemes.get(k)
            try:
                out, _sc = slidethemes.make_demo(k)
                send_file(chat, out, "sendVideo", "video", f"🎨 थीम {i}/{len(keys)}: {t['name']} — {t['subject']}\nचुनने के लिए: /theme {k}")
            except Exception as e:
                traceback.print_exc(); send(chat, f"⚠️ {t['name']} का नमूना नहीं बना: {e}")
        send(chat, "✅ नमूने पूरे। अपने-आप चुनाव के लिए: /theme auto · कोई एक तय करने के लिए: /theme गणित")
    finally:
        _DEMO_LOCK.release()


def theme_handle(chat, text):
    """/theme … या थीम … — संभाला तो True।"""
    cmd = slidethemes.parse(text)
    if not cmd: return False
    act, arg = cmd
    if act == "status": send(chat, slidethemes.status_text())
    elif act == "list": send_theme_previews(chat)
    elif act == "auto":
        slidethemes.set_mode("auto"); send(chat, "✅ थीम अब अपने-आप: हर वीडियो के विषय (शीर्षक/टॉपिक/स्क्रिप्ट) से चुनी जाएगी।")
    elif act == "set":
        slidethemes.set_mode(arg); t = slidethemes.get(arg)
        send(chat, f"✅ अब हर वीडियो इस थीम में बनेगा: {t['name']}\nवापस अपने-आप करने के लिए: /theme auto")
    elif act == "demo":
        threading.Thread(target=theme_demos, args=(chat, [arg] if arg else None), daemon=True).start()
    else:
        send(chat, f"'{arg}' नाम की थीम नहीं मिली।\n\n{slidethemes.names_text()}")
    return True


def theme_demo_once():
    """इस बदलाव के बाद पहली बार चालू होने पर नमूने OWNER को एक बार अपने-आप (Drive पर निशान, ताकि दोबारा नहीं)।"""
    if not gdrive.enabled(): return            # निशान सहेजने की जगह नहीं तो हर run में दोहराने का ख़तरा — छोड़ो
    p = slidethemes.pref()
    if p.get("demo_sent") == slidethemes.DEMO_VERSION: return
    p["demo_sent"] = slidethemes.DEMO_VERSION
    slidethemes.save_pref()                    # पहले निशान, फिर भेजो — बीच में रुके तब भी दोबारा नहीं
    theme_demos(OWNER, auto=True)


def handle(msg):
    chat = msg["chat"]["id"]; uid = msg["from"]["id"]; text = (msg.get("text") or "").strip()
    if re.match(r"^(daily|story|oneshot|mcq|video|audio|script|models|model|yaad|reset|help|form|vidinfo|theme|mail|gmail|drive|sheet)\b", text, re.I):
        text = "/" + text  # स्लैश भूल गए तो भी कमांड चले
    if text.startswith("/id"):
        return send(chat, f"आपका ID: {uid}")
    if OWNER and uid != OWNER:
        return send(chat, "माफ़ कीजिए, यह bot निजी है।")
    if text and yt_pick(chat, text):
        return
    if text and autopilot.comments_cmd(send, chat, text):
        return
    if re.match(r"^/?(auto|ऑटो|autopilot)\b", text, re.I):
        arg = re.sub(r"^/?(auto|ऑटो|autopilot)\s*", "", text, flags=re.I)
        tg("sendChatAction", data={"chat_id": chat, "action": "typing"})
        return autopilot.command(send, chat, arg, agent.simple, agent.web_search, daily_state())
    if team_cmd(chat, text):
        return
    if re.match(r"^/(vidinfo|ytinfo)\b", text, re.I) or text in ("विवरण दिखाओ", "वीडियो विवरण", "अध्याय दिखाओ"):
        return vid_info(chat)
    if text.startswith(("याद रखो", "yaad rakho", "Yaad rakho")):
        m = agent.load_mem(); m["facts"].append(text.split(maxsplit=2)[-1]); agent.save_mem(m)
        return send(chat, "✅ याद कर लिया।")
    if text in ("/start", "/help") or (not text and not msg.get("photo") and not msg.get("document")):
        return send(chat, HELP)
    if theme_handle(chat, text):
        return
    if quiz_handle(chat, text):
        return
    if rtps_handle(chat, text):
        return
    if docs_handle(chat, msg, msg.get("caption", "").strip() if (msg.get("photo") or msg.get("document")) and not text else text):
        return
    if reminder_handle(chat, text):
        return
    if text and gmail_tool.handle(chat, text, send, agent.simple):
        return
    if text and academy_admin.handle(chat, text, send):
        return
    if text and selfheal.handle(chat, text, send, agent.simple, gdrive):
        return
    if text and gdrive_tool.handle(chat, text, send):
        return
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
        fid = deliver_video(chat, sc, path, f"🎬 {sc.get('title','')}"[:1000])
        try: vlib.add(sc.get("video_full") or path, sc.get("title", ""), fid)
        except Exception: traceback.print_exc()
        return
    m_sh = re.match(r"^(?:/short|/shorts|short|shorts|शॉर्ट|शॉर्ट्स)\s+(.+)$", text.strip(), re.I)
    if m_sh:
        topic = m_sh.group(1).strip()
        send(chat, f"📱 '{topic}' का Short बना रहा हूँ (लगभग 1 मिनट का, खड़ा वीडियो)…")
        out, sc, full = shorts.make(gemini, topic)
        LAST_SCRIPT[chat] = full; remember_sc(chat, sc)
        LAST_UP[chat] = {"path": out, "title": f"{sc['title']} #Shorts", "thumb": None, "shorts": True, "tags": [topic, "Smart Exam Academy", "GK Quiz"],
                         "description": f"{topic} पर 5 सवालों का क्विज़। कितने सही हुए? कमेंट में बताइए।\n#SmartExamAcademy #GKQuiz #Shorts"}
        fid = send_file(chat, out, "sendVideo", "video", f"📱 {sc['title']} #Shorts"[:1000], always_drive=True, name=vname(sc['title'] + " #Shorts"))
        try: vlib.add(out, LAST_UP[chat]["title"], fid, LAST_UP[chat]["description"], LAST_UP[chat]["tags"], shorts=True)
        except Exception: traceback.print_exc()
        return send(chat, "⬆️ YouTube पर डालना हो तो लिखिए: अपलोड")
    if re.match(r"^(/upload|upload|अपलोड|youtube upload|यूट्यूब अपलोड|यूट्यूब पर डालो|youtube par dalo)(\s*(करो|कर दो|karo|kar do|कीजिए))?$", text.strip(), re.I):
        rep = msg.get("reply_to_message") or {}
        if rep: return yt_reply_upload(chat, rep)
        return yt_upload(chat)
    m_news = re.match(r"^(?:/news|news|न्यूज़|न्यूज|समाचार|खबर|ख़बर)\s*(.*)$", text.strip(), re.I)
    if m_news:
        send(chat, "📰 खबरें ला रहा हूँ…")
        return send(chat, news.digest(m_news.group(1).strip())[:4000])
    m_rv = re.match(r"^(?:/voice|voice|आवाज़|आवाज|awaaz|awaz)\s*(?:बदलो|badlo|change)?\s*(\S*)$", text.strip(), re.I)
    if m_rv:
        return revoice(chat, m_rv.group(1).strip().lower())
    if re.match(r"^(/pdf|pdf|नोट्स|/notes|pdf\s*(नोट्स|notes)|notes|नोट्स\s*(बनाओ|banao|pdf))$", text.strip(), re.I):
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
    if msg.get("photo") and photoread.detect_mode(msg.get("caption", "")):
        try:
            pp = [download(msg["photo"][-1]["file_id"], f"/tmp/pr_{int(time.time())}.jpg")]
            tg("sendChatAction", data={"chat_id": chat, "action": "typing"})
            if photoread.handle(lambda t: send(chat, t), agent.chat, pp, msg.get("caption", "")):
                return
        except Exception as e:
            print("photoread", e)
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
                if "poll_answer" in u: quiz_answer(u["poll_answer"]); continue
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
    def peek(self, wait=8):
        """भुगतान के इंतज़ार में: wait सेकंड में कोई संदेश आया तो उसका text, वरना None।"""
        global OFFSET
        r = tg("getUpdates", data={"timeout": wait, "offset": OFFSET})
        for u in r.get("result", []):
            OFFSET = u["update_id"] + 1
            if "poll_answer" in u: quiz_answer(u["poll_answer"]); continue
            m = u.get("message") or {}
            if m.get("chat", {}).get("id") == self.chat:
                return m.get("text") or m.get("caption") or ""
        return None


OFFSET = None


def selftest():
    print("GATEWAY token", "set" if agent.GTOKEN else "MISSING")
    try: print("SELFTEST", agent.chat([{"role": "user", "content": "नमस्ते, एक शब्द में उत्तर दो"}]))
    except Exception as e: print("SELFTEST FAIL", e)

def main():
    global OFFSET
    privacy.install()            # logs public हैं: आधार/मोबाइल/profile values '***' बनकर छपें
    rtps.load_profile()          # सहेजे नाम-पते filter में दर्ज
    rtps.cleanup(rtps.TMP_ROOT)  # पिछले run से बचा कोई काग़ज़ हो तो मिटाओ
    selftest()
    # रिमाइंडर अलग thread में: लंबा वीडियो बनते समय भी समय पर जाएँ; bot बंद रहते छूटे हुए अभी 'देर से' जाएँगे
    threading.Thread(target=reminders.loop, args=(send, alarm_voice), daemon=True).start()
    threading.Thread(target=theme_demo_once, daemon=True).start()   # थीम नमूने: सिर्फ़ एक बार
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
                if "poll_answer" in u:
                    quiz_answer(u["poll_answer"]); continue
                if "message" in u:
                    try: handle(u["message"])
                    except Exception as e:
                        traceback.print_exc(); selfheal.report(u["message"]["chat"]["id"], send, e, agent.simple, gdrive, (u["message"].get("text") or "")[:60])
        except Exception:
            traceback.print_exc(); time.sleep(5)
        try: daily_tick()
        except Exception: traceback.print_exc()
        try: jobs.tick(send, OWNER)
        except Exception: traceback.print_exc()
        try: autopilot.comments_tick(send, OWNER, agent.simple); autopilot.report(send, OWNER, agent.simple)
        except Exception: traceback.print_exc()
        try:                                          # रिसर्चर: हर सोमवार 09:00 IST
            import team
            team.research_tick(send, OWNER, agent.simple, agent.web_search,
                               lambda: daily_state()["topics"][:daily_state()["i"]])
        except Exception: traceback.print_exc()

if __name__ == "__main__":
    main()
