"""रिमाइंडर / अलार्म — data/reminders.json में, और उसकी कॉपी Google Drive (reminders.json) पर।
Drive कॉपी से bot रीस्टार्ट / Actions cache छूटने पर भी रिमाइंडर नहीं खोते।
समय हमेशा Asia/Kolkata (IST)। पहले पक्का regex parser; वह न समझे तो AI से strict JSON।"""
import json, os, re, threading, time, traceback
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
DATA = os.environ.get("DATA_DIR", "data")
FILE = os.path.join(DATA, "reminders.json")
LOCK = threading.RLock()
LATE_SEC = 180          # इससे ज़्यादा देर हो तो "देर से" लिखो
RING_GAP = 60           # अलार्म: 3 संदेश, 1-1 मिनट पर

DAYS = ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"]
DAY_WORDS = [  # Monday=0
    r"सोमवार|somvar|monday|mon", r"मंगलवार|मंगल|mangalvar|tuesday|tue", r"बुधवार|बुध|budhvar|wednesday|wed",
    r"गुरुवार|बृहस्पतिवार|गुरु|guruvar|thursday|thu", r"शुक्रवार|शुक्र|shukravar|friday|fri",
    r"शनिवार|शनि|shanivar|saturday|sat", r"रविवार|इतवार|रवि|ravivar|sunday|sun"]
MONTHS = {"जनवरी": 1, "jan": 1, "फरवरी": 2, "फ़रवरी": 2, "feb": 2, "मार्च": 3, "mar": 3, "अप्रैल": 4, "apr": 4,
          "मई": 5, "may": 5, "जून": 6, "jun": 6, "जुलाई": 7, "jul": 7, "अगस्त": 8, "aug": 8, "सितंबर": 9, "सितम्बर": 9,
          "sep": 9, "अक्टूबर": 10, "अक्तूबर": 10, "oct": 10, "नवंबर": 11, "नवम्बर": 11, "nov": 11, "दिसंबर": 12,
          "दिसम्बर": 12, "dec": 12}
E = r"(?=[\s,.!।]|$)"   # Devanagari मात्राओं के बाद \b काम नहीं करता, इसलिए यह

TRIGGER = re.compile(r"^\s*/?(?:remind(?:er)?s?(?:\s+me)?|रिमाइंडर|याद\s*दिला(?:ना|ओ|इए|इये|ये|ना है|\s*देना|\s*दो|\s*दीजिए)?|अलार्म|alarm)" + E, re.I)
# वाक्य के बीच/अंत में भी: "कल 8 बजे याद दिलाना पढ़ाई", "30 मिनट बाद याद दिलाना", "in 10 min remind me tea"
TRIGGER_ANY = re.compile(r"(?:^|(?<=\s))/?(?:remind(?:er)?s?(?:\s+me)?|रिमाइंडर|याद\s*दिला(?:ना है|ना|ओ|इए|इये|ये|\s*देना|\s*दो|\s*दीजिए)?)" + E, re.I)
WHEN_HINT = re.compile(r"\d|आधे|आज|कल|परसों|हर|रोज|daily|every|tomorrow|today|सुबह|शाम|रात|दोपहर", re.I)
BARE = re.compile(r"^\s*(?:हर|रोज़|रोज|रोजाना|रोज़ाना|daily|every)\s|^\s*(?:\d+|आधे)\s*(?:मिनट|मिनिट|घंटे|घंटा|min|mins|minutes?|hours?|hrs?)\s*(?:बाद|में|later)", re.I)


def now_ist():
    return datetime.now(IST)


def _digits(s):
    return s.translate(str.maketrans("०१२३४५६७८९", "0123456789"))


def has_trigger(text):
    """'याद दिलाना/रिमाइंडर/अलार्म' कहीं भी लिखा है? (तब AI parser भी आज़माया जाता है)"""
    t = text or ""
    return bool(TRIGGER.match(t) or TRIGGER_ANY.search(t) or re.search(r"अलार्म|alarm", t, re.I))


def is_reminder(text):
    t = (text or "").strip()
    if not t or "?" in t or "\n" in t.strip(): return False
    if TRIGGER.match(t): return True
    t = _digits(t)
    if re.search(r"कैसे|क्या|क्यों|कब|कितन|how|what|why", t, re.I): return False
    if TRIGGER_ANY.search(t) and WHEN_HINT.search(t) and len(t) < 160: return True
    return bool(BARE.match(t)) and len(t) < 120 and bool(re.search(r"\d|आधे", t))


# ---------------- parsing ----------------
def _hour(h, pod, suf):
    """सुबह/दोपहर/शाम/रात/am/pm के हिसाब से 24 घंटे वाला घंटा। pod न हो तो None (बाद में अंदाज़ा)।"""
    pod = (pod or "").lower(); suf = (suf or "").lower().replace(".", "")
    if suf == "pm": return h + 12 if h < 12 else h, True
    if suf == "am": return 0 if h == 12 else h, True
    if pod in ("सुबह", "सवेरे", "morning"): return 0 if h == 12 else h, True
    if pod in ("दोपहर", "afternoon"): return h + 12 if 1 <= h <= 6 else h, True
    if pod in ("शाम", "evening"): return h + 12 if h < 12 else h, True
    if pod in ("रात", "night"):
        if h == 12: return 0, True
        return (h if h <= 4 else h + 12 if h < 12 else h), True
    return h, False


TIME_RE = re.compile(
    r"(?P<pod>सुबह|सवेरे|दोपहर|शाम|रात|morning|afternoon|evening|night)?\s*(?:के\s*)?(?:at\s*)?"
    r"(?P<frac>साढ़े|साढे|सवा|पौने|डेढ़|डेढ|ढाई)?\s*(?P<h>\d{1,2})?(?:[:.](?P<m>\d{2}))?\s*"
    r"(?P<suf>बजकर\s*\d{1,2}\s*मिनट|बजे|बज़े|बजें|baje|bje|am|pm|a\.m\.|p\.m\.|o'?clock)?", re.I)
POD_ANY = re.compile(r"(सुबह|सवेरे|दोपहर|शाम|रात|morning|afternoon|evening|night)", re.I)


def _find_time(s):
    """लौटाता है (hour, minute, explicit_pod, span) या None।"""
    for m in TIME_RE.finditer(s):
        if not (m.group("h") or m.group("frac") in ("डेढ़", "डेढ", "ढाई")): continue
        has_unit = m.group("suf") or m.group("m")
        if not (has_unit or m.group("pod") or m.group("frac")): continue
        after = s[m.end():m.end() + 8]
        if not has_unit and re.match(r"\s*(?:मिनट|मिनिट|घंटे|घंटा|min|hour|दिन|day|तारीख|kb|\w*बर|जन|फ़र|फर|मार्च|अप्रैल|मई|जून|जुलाई|अगस्त)", after, re.I):
            continue
        frac = m.group("frac") or ""
        if frac in ("डेढ़", "डेढ"): h, mi = 1, 30
        elif frac == "ढाई": h, mi = 2, 30
        else:
            h = int(m.group("h")); mi = int(m.group("m") or 0)
            suf = m.group("suf") or ""
            bk = re.search(r"बजकर\s*(\d{1,2})", suf)
            if bk: mi = int(bk.group(1))
            if frac in ("साढ़े", "साढे"): mi = 30
            elif frac == "सवा": mi = 15
            elif frac == "पौने": h, mi = (h - 1) % 12 or 12, 45
        if h > 23 or mi > 59: continue
        pod = m.group("pod")
        if not pod:
            p2 = POD_ANY.search(s[m.end():m.end() + 12]) or POD_ANY.search(s)
            pod = p2.group(1) if p2 else None
        suf = (m.group("suf") or "").lower().replace(".", "")
        hh, explicit = _hour(h, pod, suf if suf in ("am", "pm") else "")
        return hh % 24, mi, explicit, m.span()
    return None


def _weekdays(s):
    out = []
    for i, w in enumerate(DAY_WORDS):
        if re.search(r"(?:^|[\s,])(?:" + w + r")(?:को|के|ko)?" + E, s, re.I): out.append(i)
    return out


def _date(s, now):
    """5 दिसंबर / 5 dec / 05-12-2026 / 5/12 → date या None।"""
    m = re.search(r"(\d{1,2})\s*(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")[a-z]*\.?\s*(\d{4})?", s, re.I)
    if m:
        d, mo, y = int(m.group(1)), MONTHS[m.group(2).lower()], int(m.group(3) or now.year)
    else:
        m = re.search(r"(?<![\d:.])(\d{1,2})[-/](\d{1,2})(?:[-/](\d{2,4}))?(?![\d:])", s)
        if not m: return None
        d, mo = int(m.group(1)), int(m.group(2)); y = int(m.group(3) or now.year)
        if y < 100: y += 2000
    try:
        dt = datetime(y, mo, d, tzinfo=IST).date()
    except ValueError:
        return None
    if not m.groups()[-1] and dt < now.date():
        dt = dt.replace(year=dt.year + 1)
    return dt


FILLER = re.compile(r"(?:^|\s)(?:मुझे|मुझको|को|पर|बजे|के|का|की|कि|me|to|at|on|the|please|प्लीज़|प्लीज|ज़रा|जरा|ठीक)(?=\s|$)", re.I)


def _clean_text(s):
    s = re.sub(r"\s+", " ", s).strip(" ,.-:।")
    for _ in range(3):
        s = FILLER.sub(" ", " " + s + " ").strip()
    s = re.sub(r"\s+", " ", s).strip(" ,.-:।")
    return s or "रिमाइंडर"


def _at(date, h, mi):
    return datetime(date.year, date.month, date.day, h, mi, tzinfo=IST)


def next_due(rep, after, hm=None):
    """दोहराने वाले रिमाइंडर का अगला समय (after के बाद)।"""
    if rep["type"] == "interval":
        return after + timedelta(minutes=rep["minutes"])
    h, mi = map(int, (hm or rep["hm"]).split(":"))
    d = after.date()
    for k in range(0, 9):
        cand = _at(d + timedelta(days=k), h, mi)
        if cand <= after: continue
        if rep["type"] == "daily" or cand.weekday() in rep.get("days", []):
            return cand
    raise ValueError("अगला समय नहीं मिला")


def parse_regex(text, now=None, strict=False):
    """लौटाता है dict(text, due: datetime, repeat: None|dict, alarm, guessed) या None।"""
    now = now or now_ist()
    s = _digits(text or "").strip()
    s = TRIGGER.sub("", s, count=1).strip()
    s = TRIGGER_ANY.sub(" ", s).strip()
    alarm = bool(re.search(r"अलार्म|alarm", text or "", re.I))
    s = re.sub(r"अलार्म|alarm", " ", s, flags=re.I)
    rest = s
    guessed = ""

    def cut(span):
        nonlocal rest
        part = s[span[0]:span[1]]
        rest = rest.replace(part, " ", 1)

    # हर N मिनट / हर 2 घंटे
    m = re.search(r"(?:हर|every)\s*(\d+)?\s*(मिनट|मिनिट|min|mins|minutes?|घंटे|घंटा|hours?|hrs?)" + E, s, re.I)
    if m:
        n = int(m.group(1) or 1); n *= 60 if re.match(r"घंट|hour|hr", m.group(2), re.I) else 1
        if n < 5: return None
        cut(m.span())
        rep = {"type": "interval", "minutes": n}
        return {"text": _clean_text(rest), "due": now + timedelta(minutes=n), "repeat": rep, "alarm": alarm, "guessed": ""}
    # 30 मिनट बाद / 2 घंटे बाद / आधे घंटे बाद / in 10 min
    m = (re.search(r"(\d+|आधे|आधा|डेढ़|डेढ)\s*(मिनट|मिनिट|min|mins|minutes?|घंटे|घंटा|hours?|hrs?)\s*(?:बाद|में|later)" + E, s, re.I)
         or re.search(r"\bin\s*(\d+)\s*(min|mins|minutes?|hours?|hrs?)\b", s, re.I))
    if m and not re.search(r"बजकर\s*$", s[:m.start()]):
        n = {"आधे": .5, "आधा": .5, "डेढ़": 1.5, "डेढ": 1.5}.get(m.group(1)) or float(m.group(1))
        mins = n * 60 if re.match(r"घंट|hour|hr", m.group(2), re.I) else n
        if mins <= 0: return None
        cut(m.span())
        return {"text": _clean_text(rest), "due": now + timedelta(minutes=mins), "repeat": None, "alarm": alarm, "guessed": ""}

    t = _find_time(s)
    if t: cut(t[3])
    rep = None
    m = re.search(r"(?:हर\s*दिन|हर\s*रोज़?|रोज़ाना|रोजाना|रोज़|रोज|प्रतिदिन|daily|every\s*day)" + E, s, re.I)
    days = _weekdays(s)
    if m:
        rep = {"type": "daily"}; cut(m.span())
    elif re.search(r"(?:हर|every|प्रत्येक)\s", s, re.I) and days:
        rep = {"type": "weekly", "days": sorted(days)}
        rest = re.sub(r"(?:हर|every|प्रत्येक)\s", " ", rest, flags=re.I)
    for w in DAY_WORDS:
        rest = re.sub(r"(?:^|(?<=\s))(?:" + w + r")(?:को|के|ko)?" + E, " ", rest, flags=re.I)
    rest = POD_ANY.sub(" ", rest)

    if rep:
        if not t: return None
        h, mi = t[0], t[1]
        if not t[2] and rep["type"] == "daily": pass   # रोज़ 7 बजे = सुबह 7
        rep["hm"] = f"{h:02d}:{mi:02d}"
        return {"text": _clean_text(rest), "due": next_due(rep, now), "repeat": rep, "alarm": alarm, "guessed": guessed}

    day = None
    for pat, off in ((r"परसों|parso|day after tomorrow", 2), (r"कल|kal|tomorrow", 1), (r"आज|aaj|today", 0)):
        mm = re.search(r"(?:^|(?<=\s))(?:" + pat + r")" + E, s, re.I)
        if mm:
            day = now.date() + timedelta(days=off); rest = rest.replace(mm.group(0), " ", 1); break
    if day is None:
        dd = _date(s, now)
        if dd:
            day = dd
            mm = re.search(r"(\d{1,2})\s*(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")[a-z]*\.?\s*(\d{4})?|(?<![\d:.])\d{1,2}[-/]\d{1,2}(?:[-/]\d{2,4})?", rest, re.I)
            if mm: rest = rest.replace(mm.group(0), " ", 1)
    if day is None and days:
        k = (days[0] - now.weekday()) % 7
        day = now.date() + timedelta(days=k or (7 if t and _at(now.date(), t[0], t[1]) <= now else 0))
    if not t and day is None: return None
    if not t:
        if strict: return None      # समय नहीं मिला — पहले AI को मौका दो
        h, mi, explicit = 9, 0, True; guessed = "समय नहीं बताया था, इसलिए सुबह 9 बजे रखा"
    else:
        h, mi, explicit = t[0], t[1], t[2]
    if day is None:
        due = _at(now.date(), h, mi)
        if due <= now and not explicit and h < 12 and _at(now.date(), h + 12, mi) > now:
            due = _at(now.date(), h + 12, mi)
        elif due <= now:
            due += timedelta(days=1)
    else:
        due = _at(day, h, mi)
        if due <= now and not explicit and h < 12 and _at(day, h + 12, mi) > now:
            due = _at(day, h + 12, mi)
        if due <= now: return {"error": "यह समय बीत चुका है"}
    return {"text": _clean_text(rest), "due": due, "repeat": None, "alarm": alarm, "guessed": guessed}


AI_PROMPT = """तुम एक reminder parser हो। अभी का समय (Asia/Kolkata): {now} ({wd})।
यूज़र का संदेश: "{text}"
सिर्फ़ यह JSON लौटाओ:
{{"ok": true, "text": "किस बात की याद (छोटा, हिंदी)", "type": "once|daily|weekly|interval",
 "date": "YYYY-MM-DD या null", "time": "HH:MM (24 घंटे) या null", "weekdays": [0-6, सोमवार=0],
 "every_minutes": null, "after_minutes": null, "alarm": false}}
नियम: 'कल'=आने वाला कल, 'परसों'=2 दिन बाद, शाम 6 बजे=18:00, रात 10=22:00, सुबह 7=07:00।
'30 मिनट बाद' → type once, after_minutes 30। समझ न आए तो {{"ok": false}}।"""


def parse_ai(text, ask, now=None):
    """ask(prompt) -> JSON string (agent.simple(prompt, as_json=True))।"""
    now = now or now_ist()
    raw = ask(AI_PROMPT.format(now=now.strftime("%Y-%m-%d %H:%M"), wd=DAYS[now.weekday()], text=text.replace('"', "'")))
    o = json.loads(raw)
    if not isinstance(o, dict) or not o.get("ok"): return None
    typ = o.get("type") or "once"
    body = str(o.get("text") or "रिमाइंडर")[:200]
    alarm = bool(o.get("alarm")) or bool(re.search(r"अलार्म|alarm", text, re.I))
    if typ == "interval":
        n = int(o.get("every_minutes") or 0)
        if n < 5: return None
        return {"text": body, "due": now + timedelta(minutes=n), "repeat": {"type": "interval", "minutes": n}, "alarm": alarm, "guessed": ""}
    if o.get("after_minutes"):
        n = float(o["after_minutes"])
        if not 0 < n < 60 * 24 * 400: return None
        return {"text": body, "due": now + timedelta(minutes=n), "repeat": None, "alarm": alarm, "guessed": ""}
    tm = str(o.get("time") or "")
    if not re.fullmatch(r"\d{1,2}:\d{2}", tm): return None
    h, mi = map(int, tm.split(":"))
    if h > 23 or mi > 59: return None
    if typ in ("daily", "weekly"):
        rep = {"type": typ, "hm": f"{h:02d}:{mi:02d}"}
        if typ == "weekly":
            days = sorted({int(d) for d in (o.get("weekdays") or []) if 0 <= int(d) <= 6})
            if not days: return None
            rep["days"] = days
        return {"text": body, "due": next_due(rep, now), "repeat": rep, "alarm": alarm, "guessed": ""}
    if o.get("date"):
        d = datetime.strptime(o["date"], "%Y-%m-%d").date()
        due = _at(d, h, mi)
    else:
        due = _at(now.date(), h, mi)
        if due <= now: due += timedelta(days=1)
    if due <= now: return {"error": "यह समय बीत चुका है"}
    return {"text": body, "due": due, "repeat": None, "alarm": alarm, "guessed": ""}


def parse(text, ask=None, now=None):
    """पहले regex (पक्का, जाँचा हुआ); वह न समझे तो AI (strict JSON, Python में दोबारा जाँच)।"""
    try:
        r = parse_regex(text, now, strict=True)
        if r: return r
    except Exception as e: print("reminder regex fail", e)
    if ask:
        try:
            r = parse_ai(text, ask, now)
            if r: return r
        except Exception as e: print("reminder AI parse fail", e)
    try: return parse_regex(text, now)          # आख़िरी उपाय: दिन मिला पर समय नहीं → सुबह 9 बजे
    except Exception as e: print("reminder regex fail", e)
    return None


# ---------------- storage ----------------
DRIVE_NAME = "reminders.json"
_DRIVE_LOCK = threading.Lock()
_drive_mod = None


def _drive():
    """gdrive मॉड्यूल, अगर Drive जुड़ा है (टेस्ट में / बिना secrets के None)।"""
    global _drive_mod
    if _drive_mod is None:
        try:
            import gdrive; _drive_mod = gdrive
        except Exception:
            _drive_mod = False
    try: return _drive_mod if (_drive_mod and _drive_mod.enabled()) else None
    except Exception: return None


def load():
    try:
        with open(FILE, encoding="utf-8") as f: st = json.load(f)
        st.setdefault("items", []); st.setdefault("next_id", 1); return st
    except Exception:
        return {"items": [], "next_id": 1}


def _write_local(st):
    os.makedirs(os.path.dirname(FILE) or ".", exist_ok=True)
    tmp = FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(st, f, ensure_ascii=False, indent=1)
    os.replace(tmp, FILE)


def _push_drive():
    """सबसे ताज़ा फ़ाइल Drive पर (अलग thread में, ताकि chat/टिक धीमा न हो)।"""
    g = _drive()
    if not g: return
    with _DRIVE_LOCK:
        try: g.write_json(DRIVE_NAME, load())
        except Exception: traceback.print_exc()


def save(st, sync=True):
    st["saved_at"] = time.time()
    _write_local(st)
    if sync and _drive():
        threading.Thread(target=_push_drive, daemon=True).start()


def restore(remote=None):
    """bot शुरू होते समय: Drive वाली कॉपी लोकल से नई हो (या लोकल न हो) तो वही लो।
    remote दिया हो (टेस्ट) तो Drive नहीं पढ़ा जाता। लौटाता है 'drive' / 'local' / 'none'।"""
    if remote is None:
        g = _drive()
        if not g: return "local" if os.path.exists(FILE) else "none"
        try: remote = g.read_json(DRIVE_NAME)
        except Exception: traceback.print_exc(); remote = None
    with LOCK:
        local = load() if os.path.exists(FILE) else None
        if isinstance(remote, dict) and isinstance(remote.get("items"), list) and \
                (local is None or remote.get("saved_at", 0) > local.get("saved_at", 0)):
            remote.setdefault("next_id", 1)
            _write_local(remote); return "drive"
        if local is not None and _drive(): threading.Thread(target=_push_drive, daemon=True).start()
        return "local" if local is not None else "none"


def add(chat, r):
    with LOCK:
        st = load()
        it = {"id": st["next_id"], "chat": chat, "text": r["text"], "due": r["due"].timestamp(),
              "repeat": r.get("repeat"), "alarm": bool(r.get("alarm")), "created": time.time()}
        st["next_id"] += 1; st["items"].append(it); save(st)
        return it


def fmt_when(ts, now=None):
    now = now or now_ist()
    d = datetime.fromtimestamp(ts, IST)
    delta = (d.date() - now.date()).days
    day = {0: "आज", 1: "कल", 2: "परसों"}.get(delta, f"{DAYS[d.weekday()]} {d:%d-%m-%Y}")
    return f"{day} {d:%H:%M} ({_ampm(d.hour)})"


def _ampm(h):
    return "सुबह" if 4 <= h < 12 else "दोपहर" if 12 <= h < 16 else "शाम" if 16 <= h < 20 else "रात"


def fmt_repeat(rep):
    if not rep: return ""
    if rep["type"] == "daily": return f"🔁 रोज़ {rep['hm']}"
    if rep["type"] == "weekly": return "🔁 हर " + ", ".join(DAYS[d] for d in rep["days"]) + f" {rep['hm']}"
    if rep["type"] == "interval":
        n = rep["minutes"]; return f"🔁 हर {n // 60} घंटे" if n % 60 == 0 else f"🔁 हर {n} मिनट"
    return ""


def visible(chat, st=None):
    st = st or load()
    return sorted([i for i in st["items"] if i["chat"] == chat and not i.get("ring")], key=lambda i: i["due"])


def listing(chat, now=None):
    items = visible(chat)
    if not items: return "अभी कोई रिमाइंडर नहीं है।\nजोड़ने के लिए: याद दिलाना कल 10 बजे दवा लेना"
    lines = [f"{k}. {'⏰' if i.get('alarm') else '🔔'} {fmt_when(i['due'], now)} — {i['text']} {fmt_repeat(i.get('repeat'))}".rstrip()
             for k, i in enumerate(items, 1)]
    return "📋 आपके रिमाइंडर:\n" + "\n".join(lines) + "\n\nहटाने के लिए: /remind delete 2"


def delete(chat, n):
    with LOCK:
        st = load(); items = visible(chat, st)
        if not 1 <= n <= len(items): return None
        it = items[n - 1]
        st["items"] = [i for i in st["items"] if i["id"] != it["id"] and i.get("parent") != it["id"]]
        save(st); return it


def tick(send, voice=None, now_ts=None):
    """समय आ चुके रिमाइंडर भेजो। bot बंद रहा हो तो छूटे हुए तुरंत, 'देर से' लिखकर। लौटाता है भेजे गए संदेशों की सूची।"""
    now_ts = now_ts or time.time()
    out = []
    with LOCK:
        st = load()
        due = [i for i in st["items"] if i["due"] <= now_ts]
        if not due: return out
        keep = [i for i in st["items"] if i["due"] > now_ts]
        for it in due:
            late = now_ts - it["due"] > LATE_SEC
            when = datetime.fromtimestamp(it["due"], IST)
            if it.get("ring"):
                if now_ts - it["due"] > 15 * 60: continue          # बहुत पुरानी घंटी दोबारा नहीं
                out.append((it["chat"], f"⏰🔔 अलार्म ({it['ring']}/3): {it['text']}", False)); continue
            head = "⏰🔔 अलार्म!" if it.get("alarm") else "🔔 याद दिलाना:"
            msg = f"{head} {it['text']}\n🕒 {when:%H:%M} IST"
            if late:
                msg += f"\n⌛ (देर से) — असल समय {when:%d-%m %H:%M} था (उस वक़्त bot रीस्टार्ट हो रहा था)"
            if it.get("alarm"):
                msg += " · (1/3)"
                for k in (2, 3):
                    keep.append({"id": -it["id"] * 10 - k, "parent": it["id"], "chat": it["chat"], "text": it["text"],
                                 "ring": k, "due": now_ts + RING_GAP * (k - 1)})
            out.append((it["chat"], msg, bool(it.get("alarm"))))
            rep = it.get("repeat")
            if rep:
                nxt = next_due(rep, datetime.fromtimestamp(max(now_ts, it["due"]), IST))
                keep.append(dict(it, due=nxt.timestamp()))
        st["items"] = keep
        save(st)
    for chat, msg, is_alarm in out:      # फ़ाइल पहले सेव, फिर भेजो (रीस्टार्ट पर दोबारा न जाए)
        try: send(chat, msg)
        except Exception as e: print("reminder send fail", e)
        if is_alarm and voice:
            try: voice(chat, msg.split("\n")[0].replace("⏰🔔", "").strip())
            except Exception as e: print("alarm voice fail", e)
    return out


def loop(send, voice=None, every=15, stop=None):
    """अलग thread में चलता है, ताकि लंबा वीडियो बनते समय भी रिमाइंडर समय पर जाए।
    पहले Drive से ताज़ा कॉपी लो; फिर पहली tick में bot बंद रहते छूटे रिमाइंडर '(देर से)' लिखकर जाते हैं।"""
    try: restore()
    except Exception as e: print("reminder restore fail", e)
    while not (stop and stop.is_set()):
        try: tick(send, voice)
        except Exception as e: print("reminder tick fail", e)
        time.sleep(every)
