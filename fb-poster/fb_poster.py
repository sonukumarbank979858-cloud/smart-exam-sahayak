"""Smart Exam Academy - Facebook Page auto-poster with Telegram approval.

5 times a day it asks Gemini for an exam-prep post in Hindi, sends the draft to the
owner's private Telegram chat with buttons, and posts to the Facebook Page only
after the owner taps "✅ पोस्ट करो". Standard library only.

Credentials (files, mode 600, in $FB_CRED_DIR):
  TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, PAIR_CODE, GEMINI_API_KEY,
  FB_PAGE_ID, FB_PAGE_TOKEN, TOPIC (optional)
"""
import json, os, sqlite3, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

CRED = Path(os.environ.get("FB_CRED_DIR", str(Path.home() / "smart-exam-fb/credentials")))
DB = Path(os.environ.get("FB_DB", str(Path.home() / "smart-exam-fb/poster.sqlite")))
IST = timezone(timedelta(hours=5, minutes=30))
SLOTS = ["07:00", "10:00", "13:00", "17:00", "20:00"]   # IST post times
DRAFT_BEFORE = 60 * 60                                    # draft 1 hour before each slot
KINDS = [  # one kind per slot, in order
    "एक MCQ क्विज़ प्रश्न (4 विकल्प A-D), सही उत्तर और 1-2 लाइन की व्याख्या",
    "एक रोचक सामान्य ज्ञान तथ्य (Did you know) जो परीक्षा में पूछा जा सकता है",
    "3 छोटे One-liner GK प्रश्न-उत्तर",
    "परीक्षा की तैयारी का एक काम का टिप (टाइम मैनेजमेंट, रिवीजन आदि)",
    "एक प्रेरणादायक (motivational) संदेश विद्यार्थियों के लिए, छोटा और दमदार",
]


def secret(name, default=None):
    p = CRED / name
    return p.read_text(encoding="utf-8").strip() if p.exists() else default


def http(url, data=None, headers=None):
    headers = dict(headers or {})
    body = None
    if data is not None:
        if headers.get("Content-Type") == "application/json":
            body = json.dumps(data).encode()
        else:
            body = urllib.parse.urlencode(data).encode()
    with urllib.request.urlopen(urllib.request.Request(url, body, headers), timeout=90) as r:
        raw = r.read()
    return json.loads(raw) if raw else {}


def tg(method, **f):
    for k, v in list(f.items()):
        if isinstance(v, (dict, list)):
            f[k] = json.dumps(v, ensure_ascii=False)
    res = http(f"https://api.telegram.org/bot{secret('TELEGRAM_BOT_TOKEN')}/{method}", f)
    if not res.get("ok"):
        raise RuntimeError("telegram " + method)
    return res["result"]


def owner():
    return int(secret("TELEGRAM_CHAT_ID"))


# ---------- content ----------
def gemini(prompt):
    err = None
    for model in ("gemini-flash-latest", "gemini-2.5-flash", "gemini-2.0-flash"):
        url = (f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key="
               + urllib.parse.quote(secret("GEMINI_API_KEY")))
        try:
            res = http(url, {"contents": [{"parts": [{"text": prompt}]}]}, {"Content-Type": "application/json"})
            return res["candidates"][0]["content"]["parts"][0]["text"].strip()
        except urllib.error.HTTPError as e:
            err = e
    raise err


def make_post(slot_index, recent):
    topic = secret("TOPIC", "SSC, Railway, Bank, Police और राज्य स्तरीय प्रतियोगी परीक्षाएँ")
    prompt = (
        f"तुम 'Smart Exam Academy' नाम के Facebook Page के लिए पोस्ट लिखते हो। परीक्षाएँ: {topic}.\n"
        f"आज की पोस्ट का प्रकार: {KINDS[slot_index % len(KINDS)]}.\n"
        "नियम: सरल हिंदी (देवनागरी), 80-150 शब्द, 2-4 इमोजी, तथ्य बिल्कुल सही हों (शक हो तो वह तथ्य मत लो), "
        "अंत में एक छोटा सवाल या 'कमेंट में जवाब दें' जैसी लाइन, फिर 4-6 हैशटैग जैसे #SmartExamAcademy #GK. "
        "कोई markdown (** या #शीर्षक) नहीं। सिर्फ़ पोस्ट का टेक्स्ट लौटाओ.\n"
        "ये विषय हाल में हो चुके हैं, इन्हें दोहराना मत:\n" + "\n".join("- " + r[:80] for r in recent))
    return gemini(prompt)


def fb_post(text):
    res = http(f"https://graph.facebook.com/v21.0/{secret('FB_PAGE_ID')}/feed",
               {"message": text, "access_token": secret("FB_PAGE_TOKEN")})
    return res.get("id")


# ---------- approval flow ----------
def buttons(did):
    return {"inline_keyboard": [[{"text": "✅ पोस्ट करो", "callback_data": f"ok:{did}"},
                                 {"text": "🔄 नया लिखो", "callback_data": f"re:{did}"},
                                 {"text": "❌ नहीं", "callback_data": f"no:{did}"}]]}


def recent(db):
    return [r[0] for r in db.execute("SELECT text FROM drafts ORDER BY id DESC LIMIT 15")]


def send_draft(db, slot_key, idx):
    text = make_post(idx, recent(db))
    cur = db.execute("INSERT INTO drafts(slot, idx, text, state) VALUES(?,?,?,'waiting')", (slot_key, idx, text))
    db.commit()
    did = cur.lastrowid
    tg("sendMessage", chat_id=owner(), text=f"📝 {slot_key} IST की पोस्ट (Smart Exam Academy):\n\n{text}"[:4000],
       reply_markup=buttons(did))


def due_slots(now):
    for i, s in enumerate(SLOTS):
        h, m = map(int, s.split(":"))
        at = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if at - timedelta(seconds=DRAFT_BEFORE) <= now < at + timedelta(hours=2):
            yield f"{now:%Y-%m-%d} {s}", i


def tick(db):
    now = datetime.now(IST)
    for key, i in due_slots(now):
        if not db.execute("SELECT 1 FROM drafts WHERE slot=?", (key,)).fetchone():
            send_draft(db, key, i)
    # post approved drafts once their time has come
    for did, slot, text in db.execute("SELECT id, slot, text FROM drafts WHERE state='approved'").fetchall():
        if now >= datetime.strptime(slot, "%Y-%m-%d %H:%M").replace(tzinfo=IST):
            publish(db, did, text)


def publish(db, did, text):
    try:
        pid = fb_post(text)
        db.execute("UPDATE drafts SET state='posted' WHERE id=?", (did,))
        tg("sendMessage", chat_id=owner(), text=f"✅ Facebook पर पोस्ट हो गई ({pid}).")
    except urllib.error.HTTPError as e:
        db.execute("UPDATE drafts SET state='failed' WHERE id=?", (did,))
        tg("sendMessage", chat_id=owner(), text=f"⚠️ Facebook ने मना किया ({e.code}). टोकन/परमिशन जाँचें।")
    db.commit()


def handle(db, offset):
    for u in tg("getUpdates", offset=offset, timeout=50, allowed_updates=["callback_query"]):
        offset = u["update_id"] + 1
        q = u.get("callback_query")
        if not q or q["from"]["id"] != owner():
            continue
        action, did = q["data"].split(":")
        did = int(did)
        row = db.execute("SELECT slot, idx, text, state FROM drafts WHERE id=?", (did,)).fetchone()
        tg("answerCallbackQuery", callback_query_id=q["id"])
        if not row or row[3] != "waiting":
            tg("sendMessage", chat_id=owner(), text="यह पहले ही निपट चुका है।")
            continue
        slot, idx, text, _ = row
        if action == "ok":
            db.execute("UPDATE drafts SET state='approved' WHERE id=?", (did,))
            db.commit()
            if datetime.now(IST) >= datetime.strptime(slot, "%Y-%m-%d %H:%M").replace(tzinfo=IST):
                publish(db, did, text)
            else:
                tg("sendMessage", chat_id=owner(), text=f"👍 मंज़ूर। {slot[-5:]} बजे पोस्ट हो जाएगी।")
        elif action == "re":
            db.execute("UPDATE drafts SET state='replaced', slot=slot||'#'||id WHERE id=?", (did,))
            db.commit()
            send_draft(db, slot, idx)
        else:
            db.execute("UPDATE drafts SET state='skipped' WHERE id=?", (did,))
            db.commit()
            tg("sendMessage", chat_id=owner(), text="ठीक है, यह पोस्ट छोड़ दी।")
    return offset


def pair():
    code, offset = secret("PAIR_CODE"), 0
    while not (CRED / "TELEGRAM_CHAT_ID").exists():
        for u in tg("getUpdates", offset=offset, timeout=50, allowed_updates=["message"]):
            offset = u["update_id"] + 1
            m = u.get("message") or {}
            if m.get("chat", {}).get("type") == "private" and m.get("text", "").strip() == f"/fbpair {code}":
                (CRED / "TELEGRAM_CHAT_ID").write_text(str(m["chat"]["id"]))
                (CRED / "TELEGRAM_CHAT_ID").chmod(0o600)
                tg("sendMessage", chat_id=m["chat"]["id"],
                   text="✅ जुड़ गया! रोज़ 5 पोस्ट के ड्राफ़्ट यहीं आएँगे, आपकी हाँ के बाद ही पोस्ट होंगे।")
    tg("getUpdates", offset=offset, timeout=0)


def main():
    if "--test" in sys.argv:  # one sample draft, nothing posted
        print(make_post(0, []))
        return
    if not (CRED / "TELEGRAM_CHAT_ID").exists():
        pair()
    DB.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB)
    db.execute("CREATE TABLE IF NOT EXISTS drafts(id INTEGER PRIMARY KEY, slot TEXT, idx INT, text TEXT, state TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT)")
    row = db.execute("SELECT v FROM kv WHERE k='offset'").fetchone()
    offset = int(row[0]) if row else 0
    while True:
        try:
            tick(db)
            offset = handle(db, offset)
            db.execute("INSERT OR REPLACE INTO kv VALUES('offset', ?)", (str(offset),))
            db.commit()
        except Exception as e:  # never print secrets
            print("fb_poster error:", type(e).__name__, file=sys.stderr)
            time.sleep(60)


if __name__ == "__main__":
    main()
