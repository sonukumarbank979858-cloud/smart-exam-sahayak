"""ख़ुद को सुधारना (काम 13): error आए तो traceback पढ़कर हिंदी में कारण बताना और सीख सहेजना।
- explain(tb): पहले जाने-पहचाने पैटर्न (नियम), फिर AI से 2-3 पंक्ति का कारण + सुझाव।
- सीख Drive की lessons.json में (Actions का disk हर बार मिटता है) — एक ही गड़बड़ी दोबारा नहीं जुड़ती, गिनती बढ़ती है।
- agent.skills_for() में हाल की सीख जुड़ती है, ताकि bot वही ग़लती न दोहराए। /lessons से देखें।
- bot कोड/secret अपने-आप नहीं बदलता; सिर्फ़ कारण बताता है और सीख लिखता है। Traceback से secret/token छिपाए जाते हैं।"""
import re, json, time, traceback, datetime

FILE = "lessons.json"
MAX = 60
_cache = (0, [])

KNOWN = [
    (r"401|403|invalid_grant|unauthorized|forbidden|Invalid API key",
     "किसी सेवा ने अनुमति नहीं दी (token/secret ग़लत, एक्सपायर या scope कम)।",
     "GitHub → Settings → Secrets में संबंधित secret दोबारा बनाकर जोड़ें।"),
    (r"429|rate limit|quota|RESOURCE_EXHAUSTED",
     "AI/API की रोज़ाना या प्रति-मिनट सीमा ख़त्म।",
     "कुछ देर बाद दोबारा करें; bot अगले मॉडल पर अपने-आप जाता है।"),
    (r"ReadTimeout|ConnectTimeout|timed out|Timeout",
     "नेटवर्क/साइट देर से जवाब दे रही है।",
     "थोड़ी देर बाद फिर कोशिश करें; timeout और retry रखें।"),
    (r"ConnectionError|Name or service not known|Max retries exceeded",
     "साइट/इंटरनेट तक पहुँच नहीं बनी।",
     "लिंक सही है या नहीं जाँचें; साइट बंद हो सकती है।"),
    (r"JSONDecodeError|Expecting value|Unterminated string",
     "AI या साइट से मिला जवाब टूटा हुआ JSON था।",
     "दोबारा चलाएँ; कोड में fix_json/json_repair इस्तेमाल करें।"),
    (r"KeyError",
     "डेटा में अपेक्षित कुंजी (key) नहीं मिली — जवाब का ढाँचा बदल गया।",
     "dict.get() और default इस्तेमाल करें।"),
    (r"IndexError|list index out of range",
     "सूची ख़ाली थी पर पहला/N-वाँ आइटम माँगा गया।",
     "लंबाई जाँचकर ही index लें।"),
    (r"FileNotFoundError|No such file",
     "फ़ाइल उस रास्ते पर नहीं थी (Actions में फ़ाइलें हर बार नई बनती हैं)।",
     "ज़रूरी फ़ाइल पहले बनाएँ या Drive से लाएँ।"),
    (r"UnicodeEncodeError|UnicodeDecodeError",
     "हिंदी/विशेष अक्षर पर encoding की ग़लती।",
     "open(..., encoding='utf-8') और ensure_ascii=False रखें।"),
    (r"message is too long|MESSAGE_TOO_LONG",
     "Telegram संदेश 4096 अक्षर से लंबा था।",
     "संदेश टुकड़ों में भेजें।"),
    (r"can't parse entities|Bad Request: can't parse",
     "Telegram को संदेश का HTML/Markdown समझ नहीं आया।",
     "html.escape करें या plain text भेजें।"),
    (r"ModuleNotFoundError|ImportError",
     "कोई Python library installed नहीं है।",
     "requirements.txt और bot.yml के pip install में नाम जोड़ें।"),
    (r"playwright|Executable doesn't exist|TargetClosedError",
     "ब्राउज़र खुला नहीं / बीच में बंद हो गया।",
     "bot.yml में playwright install chromium चलवाएँ।"),
]

_SECRET = re.compile(r"(bot\d{6,}:[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{20,}|sk-[A-Za-z0-9_-]{16,}|gsk_[A-Za-z0-9]{16,}|"
                     r"ghp_[A-Za-z0-9]{16,}|ya29\.[A-Za-z0-9._-]+|Bearer\s+[A-Za-z0-9._-]{12,}|"
                     r"(?i:(token|secret|key|password|pwd)=)[^&\s'\"]+)")


def clean(text):
    """traceback से secret/token छिपाओ।"""
    return _SECRET.sub("***", text or "")


def short_tb(tb, n=1500):
    return clean(tb)[-n:]


def signature(tb):
    """एक ही गड़बड़ी की पहचान: आख़िरी पंक्ति + आख़िरी file:line।"""
    lines = [l for l in (tb or "").strip().splitlines() if l.strip()]
    last = re.sub(r"\d+", "N", lines[-1])[:120] if lines else ""
    loc = ""
    for l in reversed(lines):
        m = re.search(r'File "([^"]+)", line (\d+), in (\w+)', l)
        if m:
            loc = f"{m.group(1).split('/')[-1]}:{m.group(3)}"; break
    return f"{loc}|{last}"


def rule_cause(tb):
    for pat, cause, fix in KNOWN:
        if re.search(pat, tb or "", re.I):
            return cause, fix
    return None


def explain(tb, ai=None, context=""):
    """(कारण, सुझाव) हिंदी में। ai = agent.simple जैसा फ़ंक्शन (नहीं हो तो सिर्फ़ नियम)।"""
    tb = clean(tb)
    r = rule_cause(tb)
    if r:
        return r
    if ai:
        try:
            out = ai("नीचे Python traceback है। हिंदी में ठीक 2 पंक्ति लिखो: "
                     "'कारण: ...' और 'सुझाव: ...'। आसान भाषा, कोड बदलने की कोई बात गढ़ना मत, "
                     "secret कभी मत लिखना।\n" + context[:200] + "\n" + tb[-1800:])
            c = re.search(r"कारण\s*[:：]\s*(.+)", out); s = re.search(r"सुझाव\s*[:：]\s*(.+)", out)
            if c:
                return c.group(1).strip()[:300], (s.group(1).strip()[:300] if s else "लॉग देखकर दोबारा कोशिश करें।")
        except Exception:
            pass
    last = [l for l in tb.strip().splitlines() if l.strip()]
    return ("अनजानी गड़बड़ी: " + (last[-1][:200] if last else "?")), "यही संदेश दोबारा भेजकर देखें; बनी रहे तो मुझे बताइए।"


def _load(store):
    try:
        d = store.read_json(FILE)
        return d if isinstance(d, list) else []
    except Exception:
        return []


def record(tb, cause, fix, store=None, where=""):
    """सीख सहेजो। नई हो तो जोड़ो, पुरानी हो तो गिनती बढ़ाओ। True = नई सीख।"""
    sig = signature(tb)
    items = _load(store) if store else []
    today = datetime.datetime.utcnow().strftime("%d-%m-%Y")
    for it in items:
        if it.get("sig") == sig:
            it["count"] = it.get("count", 1) + 1; it["last"] = today
            new = False; break
    else:
        items.append({"sig": sig, "date": today, "last": today, "count": 1, "where": where[:60],
                      "cause": cause, "fix": fix}); new = True
    items = items[-MAX:]
    if store:
        try: store.write_json(FILE, items)
        except Exception: traceback.print_exc()
    return new


def recent(store=None, n=8):
    """agent के नियमों में जोड़ने के लिए हाल की सीख का छोटा पाठ।"""
    global _cache
    if _cache[0] < time.time():
        _cache = (time.time() + 600, _load(store) if store else [])
    items = _cache[1]
    if not items: return ""
    rows = [f"- {i['cause']} → {i['fix']}" for i in items[-n:]]
    return "## हाल की गड़बड़ियों से सीख (दोहराना मत)\n" + "\n".join(rows)


def report(chat, send, exc, ai=None, store=None, where=""):
    """bot.py के except में: कारण बताओ + सीख सहेजो। यह ख़ुद कभी नहीं टूटता।"""
    try:
        tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        cause, fix = explain(tb, ai, where)
        new = record(tb, cause, fix, store, where)
        send(chat, f"⚠️ गड़बड़ी हुई।\n🔎 कारण: {cause}\n🛠 सुझाव: {fix}\n"
                   + ("📝 यह सीख सहेज ली।" if new else "📝 यह पहले भी हो चुकी है, गिनती बढ़ा दी।"))
        return True
    except Exception:
        traceback.print_exc()
        try: send(chat, f"⚠️ गड़बड़ी: {clean(str(exc))[:200]}")
        except Exception: pass
        return False


def lessons_text(store=None, n=10):
    items = _load(store) if store else []
    if not items:
        return "📚 अभी कोई सीख नहीं है। कोई गड़बड़ी आएगी तो कारण के साथ यहाँ जुड़ेगी।"
    out = ["📚 *गड़बड़ियों से सीख* (नई नीचे)"]
    for i in items[-n:]:
        out.append(f"• {i.get('last','')} ×{i.get('count',1)} — {i['cause']}\n   ↳ {i['fix']}")
    return "\n".join(out)


def handle(chat, text, send, ai=None, store=None):
    """'/lessons' — सीख दिखाओ · '/why' — आख़िरी गड़बड़ी का कारण फिर से।"""
    t = (text or "").strip()
    if re.match(r"^/?(lessons|सीख|सीखें)\b", t, re.I):
        send(chat, lessons_text(store)); return True
    return False
