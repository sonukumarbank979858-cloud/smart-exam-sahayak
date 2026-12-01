"""Smart Exam Sahayak - Telegram AI agent (runs on GitHub Actions)."""
import json, os, time, html, traceback, requests
from datetime import datetime

TOKEN = os.environ["TELEGRAM_TOKEN"]
GEMINI = os.environ["GEMINI_API_KEY"]
OWNER = int(os.environ.get("OWNER_ID") or "7413273768")
MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
RUN_SECONDS = int(os.environ.get("RUN_SECONDS", str(5 * 3600 + 40 * 60)))
TG = f"https://api.telegram.org/bot{TOKEN}"

HELP = ("नमस्ते! मैं Smart Exam Sahayak हूँ।\n\n"
        "• कुछ भी पूछिए — मैं हिंदी में जवाब दूँगा।\n"
        "• /mcq विषय | इकाई/टॉपिक | संख्या\n"
        "  उदाहरण: /mcq इतिहास MJC-4 | पुनर्जागरण | 25\n"
        "  → उत्तर व व्याख्या सहित PDF\n"
        "• /id — आपका Telegram ID")

def tg(method, **kw):
    return requests.post(f"{TG}/{method}", timeout=70, **kw).json()

def send(chat, text):
    for i in range(0, len(text), 4000):
        tg("sendMessage", data={"chat_id": chat, "text": text[i:i+4000]})

def gemini(prompt, as_json=False):
    body = {"contents": [{"parts": [{"text": prompt}]}]}
    if as_json:
        body["generationConfig"] = {"responseMimeType": "application/json"}
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
                      params={"key": GEMINI}, json=body, timeout=300).json()
    return r["candidates"][0]["content"]["parts"][0]["text"]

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

def handle(msg):
    chat = msg["chat"]["id"]; uid = msg["from"]["id"]; text = (msg.get("text") or "").strip()
    if text.startswith("/id"):
        return send(chat, f"आपका ID: {uid}")
    if OWNER and uid != OWNER:
        return send(chat, "माफ़ कीजिए, यह bot निजी है।")
    if text in ("/start", "/help", ""):
        return send(chat, HELP)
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

def main():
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

if __name__ == "__main__":
    main()
