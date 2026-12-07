"""Smart Exam Academy app (Firebase Realtime DB) में notes/test/notification (काम 12).
सुरक्षा: कुछ भी अपने-आप publish नहीं होता। पहले ड्राफ़्ट (सिर्फ़ Drive JSON में), फिर /academy publish N, फिर 'हाँ प्रकाशित' लिखने पर ही Firebase में।
कुछ मिटता/बदलता नहीं — सिर्फ़ नई प्रविष्टि जुड़ती है (materials_v3 / announcements_v3)। Admin पैनल में वही schema।
Secrets (कोई एक): FIREBASE_DB_SECRET (Realtime DB का legacy secret) या FIREBASE_SA_JSON (service account JSON, role: Firebase Realtime Database Admin)।
बिना secret के ड्राफ़्ट बनते हैं, publish पर सेटअप-संदेश।"""
import os, re, json, time, datetime, requests

DB_URL = os.environ.get("FIREBASE_DB_URL", "https://smart-exam-academy-b7101-default-rtdb.firebaseio.com").rstrip("/")
SECRET = os.environ.get("FIREBASE_DB_SECRET", "")
SA_JSON = os.environ.get("FIREBASE_SA_JSON", "")
DRAFT_FILE = "academy_drafts.json"
DRAFTS = {"loaded": False, "items": []}   # items: {id, kind, data, created}
CONFIRM = {}                               # chat -> draft id ('हाँ प्रकाशित' के इंतज़ार में)
COURSES = {"12th": "12th", "12": "12th", "class 12th": "12th", "10th": "10th", "10": "10th", "ba": "BA", "bsc": "BSC", "b.sc": "BSC",
           "bcom": "BCOM", "b.com": "BCOM", "competitive": "Competitive", "प्रतियोगी": "Competitive", "सभी": ""}
TYPES = {"note": "Notes", "notes": "Notes", "नोट्स": "Notes", "test": "Test", "टेस्ट": "Test", "mcq": "MCQ", "pdf": "PDF",
         "video": "Videos", "वीडियो": "Videos", "syllabus": "Syllabus", "book": "Books"}
_tok = {"v": "", "t": 0}

SETUP = ("🏫 Academy app से जोड़ने के लिए GitHub repo → Settings → Secrets → Actions में इनमें से एक जोड़िए:\n"
         "• FIREBASE_DB_SECRET (Firebase Console → Project settings → Service accounts → Database secrets)\n"
         "या • FIREBASE_SA_JSON (service account की पूरी JSON, Realtime Database Admin अनुमति)\n"
         "और bot.yml के env में उसकी पंक्ति जोड़िए। तब तक ड्राफ़्ट बनते रहेंगे, publish नहीं होगा।")

HELP = ("🏫 Academy app (notes / test / सूचना) — सब पहले ड्राफ़्ट, publish सिर्फ़ आपकी पुष्टि पर:\n"
        "• /academy note BA | इतिहास | अध्याय 1 नोट्स | https://drive.google.com/... [| chapter नाम] — नोट्स का ड्राफ़्ट\n"
        "• /academy test 12th | गणित | मॉक टेस्ट 1 | link — टेस्ट का ड्राफ़्ट\n"
        "• /academy notice BA | परीक्षा तिथि बदली | 15-12-2026 से शुरू [| link] — सूचना (course की जगह 'सभी')\n"
        "• /academy drafts — सारे ड्राफ़्ट · /academy publish 2 — पुष्टि माँगेगा, फिर 'हाँ प्रकाशित' · /academy discard 2\n"
        "• /academy subjects BA — app में उस course के subjects (पढ़ना)\n"
        "कुछ मिटता/बदलता नहीं, सिर्फ़ नई प्रविष्टि जुड़ती है। Hidden चाहिए तो 'हाँ छिपा के' लिखिए (admin पैनल से Live कर लें)।")

def enabled(): return bool(SECRET or SA_JSON)

def _auth_params():
    if SECRET: return {"auth": SECRET}
    if _tok["v"] and time.time() < _tok["t"]: return {"access_token": _tok["v"]}
    from google.oauth2 import service_account
    import google.auth.transport.requests as gr
    cr = service_account.Credentials.from_service_account_info(json.loads(SA_JSON), scopes=[
        "https://www.googleapis.com/auth/firebase.database", "https://www.googleapis.com/auth/userinfo.email"])
    cr.refresh(gr.Request()); _tok["v"] = cr.token; _tok["t"] = time.time() + 3000
    return {"access_token": cr.token}

def _db(method, path, **kw):
    p = _auth_params(); p.update(kw.pop("params", {}))
    r = requests.request(method, f"{DB_URL}/{path}.json", params=p, timeout=40, **kw)
    if r.status_code in (401, 403): raise RuntimeError("Firebase ने अनुमति नहीं दी — secret/rules जाँचिए")
    if r.status_code >= 300: raise RuntimeError(f"Firebase {r.status_code}: {r.text[:150]}")
    return r.json()

# ---------- ड्राफ़्ट (Drive JSON) ----------
def _load():
    if DRAFTS["loaded"]: return
    DRAFTS["loaded"] = True
    try:
        import gdrive
        d = gdrive.read_json(DRAFT_FILE)
        if isinstance(d, list): DRAFTS["items"] = d
    except Exception: pass

def _save():
    try:
        import gdrive; gdrive.write_json(DRAFT_FILE, DRAFTS["items"])
    except Exception: pass

def _today(): return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).strftime("%d %b %Y")
def _now(): return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

def norm_course(s):
    k = (s or "").strip().lower()
    if k in COURSES: return COURSES[k]
    for v in set(COURSES.values()):
        if v and v.lower() == k: return v
    return None

def clean_url(u):
    u = (u or "").strip()
    if not u: return ""
    if not re.match(r"^https?://", u, re.I): u = "https://" + u
    m = re.match(r"https://drive\.google\.com/file/d/([\w-]+)/", u)
    return u if not m else f"https://drive.google.com/file/d/{m.group(1)}/view"

def _check_url(u):
    return bool(re.match(r"^https?://[\w.-]+\.[a-z]{2,}(/|$)", u, re.I)) and not re.search(r"\s", u)

def make_draft(kind, arg):
    """('ok', draft) या ('err', संदेश)। kind: note/test/notice।"""
    parts = [p.strip() for p in arg.split("|")]
    if kind == "notice":
        if len(parts) < 3: return "err", "ऐसे लिखिए: /academy notice BA | शीर्षक | संदेश [| link]"
        course = norm_course(parts[0])
        if course is None: return "err", f"❓ course '{parts[0]}' नहीं समझा (BA, BSC, BCOM, 12th, 10th, Competitive, सभी)।"
        url = clean_url(parts[3]) if len(parts) > 3 else ""
        if url and not _check_url(url): return "err", "❓ link ठीक नहीं लग रहा।"
        d = {"title": parts[1][:120], "message": parts[2][:600], "priority": "normal", "active": True,
             "target": "course_specific" if course else "all", "date": _today()}
        if course: d["course"] = course
        if url: d["url"] = url
        return "ok", {"kind": "notice", "data": d}
    if len(parts) < 4: return "err", f"ऐसे लिखिए: /academy {kind} BA | विषय | शीर्षक | link [| chapter]"
    course = norm_course(parts[0])
    if not course: return "err", f"❓ course '{parts[0]}' नहीं समझा (BA, BSC, BCOM, 12th, 10th, Competitive)।"
    url = clean_url(parts[3])
    if not _check_url(url): return "err", "❓ link ठीक नहीं लग रहा (Drive/YouTube link चाहिए)।"
    if not parts[1] or not parts[2]: return "err", "❓ विषय और शीर्षक दोनों चाहिए।"
    d = {"courseId": course, "cat": course, "sub": parts[1], "chapterName": parts[4] if len(parts) > 4 else "",
         "type": TYPES.get(kind, "Notes"), "title": parts[2][:150], "tit": parts[2][:150], "url": url,
         "description": "", "desc": "", "priority": "normal", "accessLevel": "public", "access": "public"}
    return "ok", {"kind": kind, "data": d}

def add_draft(res):
    _load()
    n = max([x["id"] for x in DRAFTS["items"]] + [0]) + 1
    item = {"id": n, "kind": res["kind"], "data": res["data"], "created": _now()}
    DRAFTS["items"].append(item); _save(); return item

def show(item):
    d = item["data"]
    if item["kind"] == "notice":
        return (f"#{item['id']} 🔔 सूचना → {d.get('course') or 'सभी students'}\nशीर्षक: {d['title']}\nसंदेश: {d['message']}"
                + (f"\nलिंक: {d['url']}" if d.get("url") else ""))
    return (f"#{item['id']} {'📝 नोट्स' if d['type']=='Notes' else '🧪 ' + d['type']} → {d['courseId']} / {d['sub']}"
            + (f" / {d['chapterName']}" if d.get("chapterName") else "") + f"\nशीर्षक: {d['title']}\nलिंक: {d['url']}")

def _find_subject(course, name):
    """subjects_v3 से (id, सही नाम); न मिले तो (None, name)। नया subject कभी अपने-आप नहीं बनता।"""
    subs = _db("GET", "subjects_v3") or {}
    n = name.strip().lower()
    for k, v in subs.items():
        if isinstance(v, dict) and v.get("courseId") == course and (v.get("name") or "").strip().lower() == n:
            return k, v["name"]
    return None, name

def _find_chapter(subject_id, name):
    chs = _db("GET", "chapters_v3") or {}
    n = name.strip().lower()
    for k, v in chs.items():
        if isinstance(v, dict) and v.get("subjectId") == subject_id and n and n in ((v.get("name") or "").lower()):
            return k, f"{v.get('chapterNumber','')}. {v['name']}".strip(". ") if v.get("chapterNumber") else v["name"]
    return "", name

def publish(item, hidden=False):
    """Firebase में नई प्रविष्टि; लौटाता है (node, key)। हिदायत: सिर्फ़ पुष्टि के बाद बुलाएँ।"""
    d = dict(item["data"])
    if item["kind"] == "notice":
        d["timestamp"] = _now(); d["sentBy"] = "sahayak-bot"; d["active"] = not hidden
        r = _db("POST", "announcements_v3", json=d); return "announcements_v3", r["name"]
    sid, sname = _find_subject(d["courseId"], d["sub"])
    if not sid: raise RuntimeError(f"app में {d['courseId']} का subject '{d['sub']}' नहीं मिला। /academy subjects {d['courseId']} से सही नाम देखिए (नया subject bot नहीं बनाता)।")
    d["subjectId"], d["sub"] = sid, sname
    if d.get("chapterName"):
        d["chapterId"], d["chapterName"] = _find_chapter(sid, d["chapterName"])
    else: d["chapterId"] = ""
    # वही link उसी subject में पहले से हो तो दोबारा नहीं
    for k, v in (_db("GET", "materials_v3", params={"orderBy": '"subjectId"', "equalTo": json.dumps(sid)}) or {}).items():
        if isinstance(v, dict) and v.get("url") == d["url"]:
            raise RuntimeError("यही link इस subject में पहले से है — दोबारा नहीं जोड़ा।")
    d.update({"published": not hidden, "date": _today(), "uploadTime": _now(), "uploadedBy": "sahayak-bot", "plat": "bot"})
    r = _db("POST", "materials_v3", json=d); return "materials_v3", r["name"]

def subjects_of(course):
    subs = _db("GET", "subjects_v3") or {}
    return sorted((v["name"] for v in subs.values() if isinstance(v, dict) and v.get("courseId") == course and v.get("active") is not False))

CONFIRM_RE = re.compile(r"^\s*हाँ\s*(प्रकाशित|छिपा).*$|^\s*(haan|ha)\s+(publish|hidden)\s*$", re.I)
NO_RE = re.compile(r"^\s*(नहीं|nahi|no|रद्द|cancel|रोको)\s*$", re.I)

def handle(chat, text, send):
    """True अगर संदेश Academy का था।"""
    t = (text or "").strip()
    if chat in CONFIRM:
        if NO_RE.match(t): CONFIRM.pop(chat); send(chat, "ठीक है, publish नहीं किया (ड्राफ़्ट वैसा ही है)।"); return True
        m = CONFIRM_RE.match(t)
        if m:
            _load(); iid = CONFIRM.pop(chat)
            item = next((x for x in DRAFTS["items"] if x["id"] == iid), None)
            if not item: send(chat, "ड्राफ़्ट नहीं मिला।"); return True
            hidden = bool(re.search(r"छिपा|hidden", t, re.I))
            try: node, key = publish(item, hidden)
            except Exception as e: send(chat, f"⚠️ publish नहीं हुआ: {e}"); return True
            DRAFTS["items"] = [x for x in DRAFTS["items"] if x["id"] != iid]; _save()
            send(chat, f"✅ app में {'छिपा के (Hidden)' if hidden else 'Live'} जोड़ दिया: {item['data'].get('title')}\n({node}/{key})"); return True
    m = re.match(r"^/?(academy|एकेडमी|अकादमी)(?=\s|$)\s*(.*)$", t, re.I | re.S)
    if not m: return False
    arg = m.group(2).strip()
    sub = re.match(r"^(\S+)\s*(.*)$", arg, re.S)
    verb, rest = (sub.group(1).lower(), sub.group(2).strip()) if sub else ("", "")
    if not verb or verb in ("help", "मदद"): send(chat, HELP); return True
    if verb in ("note", "notes", "नोट्स", "नोट", "test", "टेस्ट", "notice", "सूचना", "नोटिस"):
        kind = "notice" if verb in ("notice", "सूचना", "नोटिस") else ("test" if verb in ("test", "टेस्ट") else "note")
        st, res = make_draft(kind, rest)
        if st == "err": send(chat, res); return True
        item = add_draft(res)
        send(chat, "📋 ड्राफ़्ट बना (app में अभी कुछ नहीं गया):\n" + show(item) + f"\n\nठीक हो तो: /academy publish {item['id']}"); return True
    _load()
    if verb in ("drafts", "draft", "ड्राफ़्ट", "list", "सूची"):
        send(chat, "📋 ड्राफ़्ट:\n" + "\n\n".join(show(x) for x in DRAFTS["items"]) if DRAFTS["items"] else "कोई ड्राफ़्ट नहीं।"); return True
    mm = re.match(r"^#?(\d+)$", rest)
    if verb in ("discard", "delete", "हटाओ", "रद्द"):
        if not mm: send(chat, "ऐसे: /academy discard 2"); return True
        n0 = len(DRAFTS["items"]); DRAFTS["items"] = [x for x in DRAFTS["items"] if x["id"] != int(mm.group(1))]; _save()
        send(chat, "🗑 ड्राफ़्ट हटा दिया (app को कुछ नहीं हुआ)।" if len(DRAFTS["items"]) < n0 else "वह ड्राफ़्ट नहीं मिला।"); return True
    if verb in ("publish", "प्रकाशित", "डालो"):
        if not mm: send(chat, "ऐसे: /academy publish 2"); return True
        item = next((x for x in DRAFTS["items"] if x["id"] == int(mm.group(1))), None)
        if not item: send(chat, "वह ड्राफ़्ट नहीं मिला। /academy drafts"); return True
        if not enabled(): send(chat, SETUP); return True
        CONFIRM[chat] = item["id"]
        send(chat, "⚠️ यह app में जाएगा:\n" + show(item) + "\n\nLive करने के लिए लिखिए: हाँ प्रकाशित\nछिपा के (Hidden) डालने के लिए: हाँ छिपा के\nरद्द: नहीं"); return True
    if verb in ("subjects", "subject", "विषय"):
        c = norm_course(rest)
        if not c: send(chat, "ऐसे: /academy subjects BA"); return True
        if not enabled(): send(chat, SETUP); return True
        try: names = subjects_of(c)
        except Exception as e: send(chat, f"⚠️ {e}"); return True
        send(chat, f"📚 {c} के subjects:\n" + ("\n".join("• " + n for n in names) or "(कोई नहीं)")); return True
    send(chat, HELP); return True
