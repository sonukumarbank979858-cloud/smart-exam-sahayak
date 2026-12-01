"""Smart Exam Sahayak - Telegram AI agent (runs on GitHub Actions)."""
import json, os, time, html, traceback, requests
import datetime as dt
import media, gdrive
from datetime import datetime

TOKEN = os.environ["TELEGRAM_TOKEN"]
GEMINI = os.environ.get("GEMINI_API_KEY", "").strip()
OPENROUTER = os.environ.get("OPENROUTER_API_KEY", "").strip()
GROQ = os.environ.get("GROQ_API_KEY", "").strip()
OR_MODELS = os.environ.get("OPENROUTER_MODELS", "deepseek/deepseek-chat-v3-0324:free,meta-llama/llama-3.3-70b-instruct:free,qwen/qwen-2.5-72b-instruct:free").split(",")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
OWNER = int(os.environ.get("OWNER_ID") or "7413273768")
MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
RUN_SECONDS = int(os.environ.get("RUN_SECONDS", str(5 * 3600 + 40 * 60)))
TG = f"https://api.telegram.org/bot{TOKEN}"

HELP = ("नमस्ते! मैं Smart Exam Sahayak हूँ।\n\n"
        "• कुछ भी पूछिए — मैं हिंदी में जवाब दूँगा।\n"
        "• /mcq विषय | इकाई/टॉपिक | संख्या\n"
        "  उदाहरण: /mcq इतिहास MJC-4 | पुनर्जागरण | 25\n"
        "  → उत्तर व व्याख्या सहित PDF\n"
        "• /audio [arjun|madhur|swara|ananya] टेक्स्ट → उस आवाज़ में MP3 (डिफ़ॉल्ट Arjun)\n"
        "• किसी ऑडियो पर reply करके: /edit speed 1.1 volume 1.5 trim 5-60 clean\n"
        "• /script टॉपिक → वीडियो स्क्रिप्ट\n"
        "• /video टॉपिक | स्लाइड संख्या → Arjun आवाज़ + स्लाइड + दाईं ओर चलती तस्वीर वाला पूरा वीडियो\n"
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

def _gemini(prompt, as_json):
    body = {"contents": [{"parts": [{"text": prompt}]}]}
    if as_json:
        body["generationConfig"] = {"responseMimeType": "application/json"}
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
                      params={"key": GEMINI}, json=body, timeout=300).json()
    if "candidates" not in r: raise RuntimeError(str(r.get("error", r))[:200])
    return r["candidates"][0]["content"]["parts"][0]["text"]

def _openai_style(url, key, model, prompt, as_json):
    if as_json:
        prompt += "\nReturn ONLY valid JSON, no markdown."
    r = requests.post(url, headers={"Authorization": f"Bearer {key}"}, timeout=300,
                      json={"model": model, "messages": [{"role": "user", "content": prompt}]}).json()
    if "choices" not in r: raise RuntimeError(str(r.get("error", r))[:200])
    out = r["choices"][0]["message"]["content"].strip()
    if as_json and out.startswith("```"):
        out = out.strip("`").split("\n", 1)[1].rsplit("```", 1)[0]
    return out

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
    """AI call with automatic fallback: Gemini -> OpenRouter (free models) -> Groq."""
    chain = []
    if GEMINI: chain.append(("Gemini", lambda: _gemini(prompt, as_json)))
    if OPENROUTER:
        for m in OR_MODELS:
            chain.append((f"OpenRouter {m}", lambda m=m: _openai_style(
                "https://openrouter.ai/api/v1/chat/completions", OPENROUTER, m.strip(), prompt, as_json)))
    if GROQ: chain.append(("Groq", lambda: _openai_style(
        "https://api.groq.com/openai/v1/chat/completions", GROQ, GROQ_MODEL, prompt, as_json)))
    errs = []
    for name, fn in chain:
        try:
            out = fn()
            if as_json: json.loads(out)
            return out
        except Exception as e:
            errs.append(f"{name}: {e}"); print("fallback", name, e)
    raise RuntimeError("सभी AI सेवाएँ विफल: " + " | ".join(errs)[:500])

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

def produce(chat, kind, topic, n=None):
    """kind: story | oneshot | slides. Makes video + thumbnail + YouTube text, sends to Telegram/Drive."""
    say = lambda t: send(chat, t)
    if kind == "story":
        say(f"✍️ '{topic}' की कहानी लिख रहा हूँ…")
        sc = media.make_story(gemini, topic, min(n or 12, 20)); style, tag = "story", "पूरी कहानी"
    elif kind == "oneshot":
        sc = media.make_oneshot(gemini, topic, progress=say); style, tag = "slides", "ONE SHOT"
    else:
        sc = media.make_script(gemini, topic, min(n or 8, 20)); style, tag = "slides", "REVISION"
    path, full, wd = media.make_any_video(sc, style=style, progress=say, shrink=not gdrive.enabled())
    title = sc.get("title", topic)
    send_file(chat, path, "sendVideo", "video", f"🎬 {title}"[:1000], always_drive=True)
    try:
        th = media.thumbnail(title, media.get_image(topic + ", dramatic cover art", wd + "/th.jpg"), wd + "/thumb.png", tag)
        with open(th, "rb") as f:
            tg("sendPhoto", data={"chat_id": chat, "caption": "🖼 थंबनेल"}, files={"photo": ("thumb.png", f)})
    except Exception as e: say(f"थंबनेल नहीं बना: {e}")
    meta = media.youtube_meta(gemini, title, topic)
    say(f"📺 YouTube शीर्षक:\n{meta.get('title','')}\n\n📝 विवरण:\n{meta.get('description','')}\n\n🏷 टैग: {', '.join(meta.get('tags', []))}"[:4000])
    for i in range(0, len(full), 3900):
        say(("📜 स्क्रिप्ट:\n\n" if i == 0 else "") + full[i:i+3900])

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

def handle(msg):
    chat = msg["chat"]["id"]; uid = msg["from"]["id"]; text = (msg.get("text") or "").strip()
    if text.startswith("/id"):
        return send(chat, f"आपका ID: {uid}")
    if OWNER and uid != OWNER:
        return send(chat, "माफ़ कीजिए, यह bot निजी है।")
    if text in ("/start", "/help", ""):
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
    if text.startswith("/story"):
        parts = [p.strip() for p in text[6:].split("|")]
        if not parts[0]: return send(chat, "ऐसे लिखिए: /story कलिंग युद्ध और अशोक | 12")
        return produce(chat, "story", parts[0], int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 12)
    if text.startswith("/oneshot"):
        topic = text[8:].strip()
        if not topic: return send(chat, "ऐसे लिखिए: /oneshot मानव रोग एवं स्वास्थ्य")
        return produce(chat, "oneshot", topic)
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
        if not topic: return send(chat, "ऐसे लिखिए: /script ध्वनि अध्याय one shot")
        send(chat, "✍️ स्क्रिप्ट लिख रहा हूँ…")
        sc = media.make_script(gemini, topic)
        return send(chat, sc.get("title", "") + "\n\n" + "\n\n".join(
            f"[{i}] {s['heading']}\n{s['narration']}" for i, s in enumerate(sc["slides"], 1)))
    if text.startswith("/video"):
        body = text[6:].strip()
        if not body: return send(chat, "ऐसे लिखिए: /video ध्वनि अध्याय | 8")
        if "\n" in body and len(body) > 200:
            send(chat, "✍️ आपकी स्क्रिप्ट को स्लाइड में बाँट रहा हूँ…")
            sc = media.script_from_text(gemini, body)
        else:
            parts = [p.strip() for p in body.split("|")]
            n = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 8
            send(chat, f"✍️ '{parts[0]}' पर {min(n,20)} स्लाइड की स्क्रिप्ट बना रहा हूँ…")
            sc = media.make_script(gemini, parts[0], min(n, 20))
        path, full = media.make_video(sc, progress=lambda t: send(chat, t), shrink=not gdrive.enabled())
        send_file(chat, path, "sendVideo", "video", f"🎬 {sc.get('title','')}"[:1000], always_drive=True)
        return send(chat, "📜 स्क्रिप्ट:\n\n" + full)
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
    tg("sendChatAction", data={"chat_id": chat, "action": "typing"})
    send(chat, gemini("Reply in simple Hindi (Devanagari). You are Smart Exam Sahayak, helper for "
                      "Smart Exam Academy (Bihar university exam prep). User: " + text))

def selftest():
    def info(k): return f"len={len(k)} ascii={k.isascii()} start={k[:3]!r}"
    print("KEYS gemini", info(GEMINI), "openrouter", info(OPENROUTER), "groq", info(GROQ))
    for name, fn in [("Gemini", lambda: _gemini("नमस्ते, एक शब्द में उत्तर दो", False)),
                     ("Groq", lambda: _openai_style("https://api.groq.com/openai/v1/chat/completions", GROQ, GROQ_MODEL, "Say hi", False))]:
        try: print("SELFTEST", name, "OK", fn()[:40])
        except Exception as e: print("SELFTEST", name, "FAIL", e)

def main():
    selftest()
    end, offset = time.time() + RUN_SECONDS, None
    while time.time() < end:
        try:
            r = tg("getUpdates", data={"timeout": 50, "offset": offset})
            for u in r.get("result", []):
                offset = u["update_id"] + 1
                if "message" in u:
                    try: handle(u["message"])
                    except Exception as e:
                        traceback.print_exc(); send(u["message"]["chat"]["id"], f"⚠️ गड़बड़ी: {e}")
        except Exception:
            traceback.print_exc(); time.sleep(5)
        try: daily_tick()
        except Exception: traceback.print_exc()

if __name__ == "__main__":
    main()
