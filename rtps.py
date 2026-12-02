"""RTPS बिहार — जाति / आय / निवास प्रमाण-पत्र (अंचल/RO स्तर) का आवेदन, Sonu की सहेजी जानकारी से।

कमांड (bot.py → handle):
  मेरी जानकारी · मेरी जानकारी दिखाओ · बदलो <field> <value> · मेरी जानकारी मिटाओ
  RTPS जाति प्रमाण पत्र बनाओ · RTPS आय प्रमाण पत्र बनाओ · RTPS निवास प्रमाण पत्र बनाओ
  RTPS स्थिति <आवेदन संख्या> [DD/MM/YYYY]

नियम (skills/rtps-bihar.md): जाति/वर्ग/आय कभी अंदाज़े से नहीं; अपलोड से पहले हाँ; final से पहले screenshot+सार+हाँ;
captcha/OTP यूज़र से; आधार सिर्फ़ आख़िरी 4 अंक; काम ख़त्म/रद्द होते ही काग़ज़ और temp फ़ाइलें मिटाना;
कोई profile value stdout/log में नहीं (privacy.install)।
"""
import datetime as dt
import difflib, json, os, re, shutil, time, unicodedata
import privacy

DATA = os.environ.get("DATA_DIR", "data")
PROFILE = os.path.join(DATA, "profile.json")
APPS = os.path.join(DATA, "rtps_apps.json")
TMP_ROOT = os.path.join(DATA, "rtps_tmp")

CERTS = {
    "caste": {"hi": "जाति", "service": 465, "title": "जाति प्रमाण-पत्र (अंचल स्तर)"},
    "income": {"hi": "आय", "service": 464, "title": "आय प्रमाण-पत्र (अंचल स्तर)"},
    "residence": {"hi": "निवास", "service": 463, "title": "निवास प्रमाण-पत्र (अंचल स्तर)"},
}
# पोर्टल की फ़ोटो सीमा 20–350 KB (hidden minImageSize/maxImageSize, 02-12-2026 को देखा); होमपेज FAQ: <300 KB।
PHOTO_SPEC = {"kind": "photo", "min_kb": 30, "max_kb": 290, "w": 350, "h": 450, "mode": "crop",
              "note": "RTPS: फ़ोटो 20–350 KB (पोर्टल), JPG"}
DOC_MAX_KB = 1000          # निवास के साक्ष्य/अन्य दस्तावेज़: पोर्टल 20–1024 KB

_END = r"(?=[\s,.!।]|$)"
YES_RE = re.compile(r"^\s*(जी\s*हाँ|जी\s*हां|हाँ|हां|हा|जी|ha+n?|haa?n|yes|y|ok|okay|ठीक\s*है|सही\s*है)" + _END, re.I)
NO_RE = re.compile(r"^\s*(नहीं|नही|ना|no|n|nahi|nahin|गलत|ग़लत)" + _END, re.I)
CANCEL_RE = re.compile(r"^\s*/?(रद्द|रोको|रुको|cancel|stop|बंद करो|छोड़ो|छोडो)\s*$|^\(यूज़र ने \d+ मिनट", re.I)
SKIP_RE = re.compile(r"^\s*(नहीं|नही|नहीं है|नही है|no|none|na|n/a|-|छोड़ो|skip|पता नहीं|पता नही)\s*$", re.I)


class Cancelled(Exception):
    pass


# ---------------- जानकारी (profile) ----------------
CHOICES = {
    "gender": ["पुरुष", "स्त्री", "तृतीय लिंग"],
    "salutation": ["श्री", "श्रीमती", "सुश्री", "कोई अभिवादन नहीं"],
    "local_body": ["ग्राम पंचायत", "नगर निगम", "नगर परिषद", "नगर पंचायत"],
    "profession": ["छात्र", "सरकारी सेवा", "निजी सेवा", "व्यापार", "किसान", "गृहिणी", "अन्य"],
    "category": ["अत्यंत पिछड़ा वर्ग (अनुसूची-1)", "पिछड़ा वर्ग (अनुसूची-2)", "अनुसूचित जाति", "अनुसूचित जनजाति", "गैर आरक्षित"],
}
CHOICE_ALIASES = {
    "पुरुष": ["male", "m", "purush", "लड़का", "आदमी"], "स्त्री": ["female", "f", "महिला", "stri", "लड़की", "औरत"],
    "तृतीय लिंग": ["third", "third gender", "किन्नर"],
    "छात्र": ["student", "chhatra", "छात्रा", "विद्यार्थी", "पढ़ाई"], "किसान": ["farmer", "kisan", "खेती"],
    "व्यापार": ["business", "दुकान", "vyapar"], "निजी सेवा": ["private", "प्राइवेट", "private job", "नौकरी (प्राइवेट)"],
    "सरकारी सेवा": ["govt", "government", "सरकारी नौकरी"], "गृहिणी": ["housewife", "हाउसवाइफ"], "अन्य": ["other", "others"],
    "अत्यंत पिछड़ा वर्ग (अनुसूची-1)": ["ebc", "अति पिछड़ा", "अत्यंत पिछड़ा", "अनुसूची-1", "annexure 1", "अतिपिछड़ा"],
    "पिछड़ा वर्ग (अनुसूची-2)": ["bc", "obc", "पिछड़ा", "पिछड़ा वर्ग", "अनुसूची-2", "annexure 2"],
    "अनुसूचित जाति": ["sc", "एससी", "दलित"], "अनुसूचित जनजाति": ["st", "एसटी", "आदिवासी"],
    "गैर आरक्षित": ["general", "सामान्य", "gen", "ur", "unreserved", "सवर्ण"],
    "ग्राम पंचायत": ["गाँव", "गांव", "village", "panchayat", "पंचायत", "gram panchayat"],
    "नगर निगम": ["municipal corporation", "nagar nigam"], "नगर परिषद": ["municipality", "nagar parishad"],
    "नगर पंचायत": ["town panchayat", "nagar panchayat"],
}

# (key, नाम, सवाल, प्रकार) — इसी क्रम में एक-एक करके पूछा जाता है
FIELDS = [
    ("name_en", "नाम (English)", "आपका पूरा नाम English में? (जैसे: SONU KUMAR)", "en"),
    ("name_hi", "नाम (हिंदी)", "आपका नाम हिंदी में? (जैसे: सोनू कुमार)", "hi"),
    ("gender", "लिंग", "लिंग? पुरुष / स्त्री / तृतीय लिंग", "choice"),
    ("salutation", "अभिवादन", "अभिवादन? श्रीमती / सुश्री / कोई अभिवादन नहीं", "choice"),
    ("father_en", "पिता का नाम (English)", "पिता का नाम English में?", "en"),
    ("father_hi", "पिता का नाम (हिंदी)", "पिता का नाम हिंदी में?", "hi"),
    ("mother_en", "माता का नाम (English)", "माता का नाम English में?", "en"),
    ("mother_hi", "माता का नाम (हिंदी)", "माता का नाम हिंदी में?", "hi"),
    ("husband_en", "पति का नाम (English)", "पति का नाम English में? (शादी नहीं हुई है तो 'नहीं' लिखिए)", "en_opt"),
    ("husband_hi", "पति का नाम (हिंदी)", "पति का नाम हिंदी में?", "hi"),
    ("mobile", "मोबाइल", "मोबाइल नंबर (10 अंक)? इसी पर पोर्टल का OTP और प्रमाण-पत्र का SMS आएगा।", "mobile"),
    ("email", "ईमेल", "ईमेल? (नहीं देना तो 'नहीं')", "email_opt"),
    ("aadhaar", "आधार", "आधार नंबर (12 अंक)? इससे पोर्टल OTP से पहचान करता है; नहीं देना तो 'नहीं' लिखिए "
                        "(तब कोई पहचान-पत्र अपलोड करना होगा)। मैं इसे कहीं पूरा नहीं दिखाऊँगा।", "aadhaar_opt"),
    ("district", "ज़िला", "ज़िला? (जैसे: बेगूसराय)", "text"),
    ("subdivision", "अनुमंडल", "अनुमंडल? (पता नहीं तो 'पता नहीं' — मैं प्रखंड से खोज लूँगा)", "text_opt"),
    ("block", "प्रखंड", "प्रखंड / ब्लॉक?", "text"),
    ("local_body", "स्थानीय निकाय", "आप कहाँ रहते हैं? ग्राम पंचायत / नगर निगम / नगर परिषद / नगर पंचायत", "choice"),
    ("panchayat", "पंचायत", "ग्राम पंचायत का नाम?", "text"),
    ("ward", "वार्ड", "वार्ड संख्या?", "ward"),
    ("village", "गाँव/मोहल्ला", "गाँव / मोहल्ला का नाम?", "text"),
    ("post_office", "डाकघर", "डाकघर (Post Office)?", "text"),
    ("police_station", "थाना", "थाना?", "text"),
    ("pin", "पिन कोड", "पिन कोड (6 अंक)?", "pin"),
    ("profession", "पेशा", "पेशा? छात्र / सरकारी सेवा / निजी सेवा / व्यापार / किसान / गृहिणी / अन्य", "choice"),
]
EXTRA = {   # सिर्फ़ जाति प्रमाण-पत्र में; एक बार बताने पर सहेज लिए जाते हैं — कभी अंदाज़ा नहीं
    "category": ("वर्ग", "आपका वर्ग? अत्यंत पिछड़ा वर्ग (अनुसूची-1) / पिछड़ा वर्ग (अनुसूची-2) / अनुसूचित जाति / "
                         "अनुसूचित जनजाति / गैर आरक्षित", "choice"),
    "caste": ("जाति", "आपकी जाति? (जैसी प्रमाण-पत्र में चाहिए, जैसे: यादव / Kurmi)", "text"),
}
LABEL = {k: n for k, n, _, _ in FIELDS}
LABEL.update({k: v[0] for k, v in EXTRA.items()})
ALIASES = {
    "name_en": ["नाम english", "नाम अंग्रेजी", "name", "नाम"], "name_hi": ["नाम हिंदी", "हिंदी नाम"],
    "father_en": ["पिता english", "पिता का नाम english", "father", "पिता का नाम", "पिता"], "father_hi": ["पिता हिंदी", "पिता का नाम हिंदी"],
    "mother_en": ["माता english", "माता का नाम english", "mother", "माता का नाम", "माता", "माँ"], "mother_hi": ["माता हिंदी", "माता का नाम हिंदी"],
    "husband_en": ["पति english", "पति", "husband"], "husband_hi": ["पति हिंदी"],
    "mobile": ["मोबाइल", "mobile", "फ़ोन", "फोन"], "email": ["ईमेल", "email", "मेल"], "aadhaar": ["आधार", "aadhaar", "aadhar"],
    "district": ["ज़िला", "जिला", "district"], "subdivision": ["अनुमंडल", "subdivision"], "block": ["प्रखंड", "ब्लॉक", "block"],
    "local_body": ["स्थानीय निकाय", "निकाय"], "panchayat": ["पंचायत", "panchayat"], "ward": ["वार्ड", "ward"],
    "village": ["गाँव", "गांव", "मोहल्ला", "village"], "post_office": ["डाकघर", "डाक घर", "post office", "po"],
    "police_station": ["थाना", "police station", "ps"], "pin": ["पिन कोड", "पिन", "pin"], "profession": ["पेशा", "profession"],
    "gender": ["लिंग", "gender"], "salutation": ["अभिवादन"], "category": ["वर्ग", "category", "श्रेणी"], "caste": ["जाति", "caste"],
}
PRIVATE_KEYS = ("name_en", "name_hi", "father_en", "father_hi", "mother_en", "mother_hi", "husband_en", "husband_hi",
                "mobile", "email", "aadhaar", "panchayat", "village", "post_office", "pin", "caste")


def load_profile():
    try:
        p = json.load(open(PROFILE, encoding="utf-8"))
    except Exception:
        p = {}
    privacy.register(*[p.get(k) for k in PRIVATE_KEYS])
    return p


def save_profile(p):
    os.makedirs(DATA, exist_ok=True)
    p = {k: v for k, v in p.items() if not str(k).startswith("_") and not str(v).lower().endswith((".jpg", ".png", ".pdf"))}
    tmp = PROFILE + ".tmp"
    json.dump(p, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, PROFILE)
    privacy.register(*[p.get(k) for k in PRIVATE_KEYS])


def delete_profile():
    for f in (PROFILE, PROFILE + ".tmp"):
        if os.path.exists(f): os.remove(f)
    privacy.forget_all()


def needed(p, key):
    """यह field इस व्यक्ति के लिए पूछनी है या नहीं।"""
    if key == "salutation": return p.get("gender") in ("स्त्री", "तृतीय लिंग")
    if key in ("husband_en", "husband_hi"):
        if p.get("gender") != "स्त्री": return False
        if key == "husband_hi": return bool(p.get("husband_en"))
    if key == "panchayat": return p.get("local_body") == "ग्राम पंचायत"
    return True


def missing(p):
    return [k for k, *_ in FIELDS if needed(p, k) and k not in p]


def defaults(p):
    """जो portal पर बिना पूछे तय है (skills में लिखा): पुरुष → 'श्री'।"""
    if p.get("gender") == "पुरुष" and "salutation" not in p: p["salutation"] = "श्री"
    return p


VERHOEFF_D = [[0,1,2,3,4,5,6,7,8,9],[1,2,3,4,0,6,7,8,9,5],[2,3,4,0,1,7,8,9,5,6],[3,4,0,1,2,8,9,5,6,7],[4,0,1,2,3,9,5,6,7,8],
              [5,9,8,7,6,0,4,3,2,1],[6,5,9,8,7,1,0,4,3,2],[7,6,5,9,8,2,1,0,4,3],[8,7,6,5,9,3,2,1,0,4],[9,8,7,6,5,4,3,2,1,0]]
VERHOEFF_P = [[0,1,2,3,4,5,6,7,8,9],[1,5,7,6,2,8,3,0,9,4],[5,8,0,3,7,9,6,1,4,2],[8,9,1,6,0,4,3,5,2,7],[9,4,5,3,1,2,6,8,7,0],
              [4,2,8,6,5,7,3,9,0,1],[2,7,9,3,8,0,6,4,1,5],[7,0,4,6,9,1,3,2,5,8]]


def aadhaar_ok(num):
    d = re.sub(r"\D", "", num)
    if len(d) != 12 or d[0] in "01": return False
    c = 0
    for i, ch in enumerate(reversed(d)): c = VERHOEFF_D[c][VERHOEFF_P[i % 8][int(ch)]]
    return c == 0


def match_choice(value, choices):
    v = norm(value)
    for c in choices:
        if v == norm(c) or any(v == norm(a) for a in CHOICE_ALIASES.get(c, [])): return c
    hits = [c for c in choices if v and (v in norm(c) or any(v == norm(a) or (len(v) > 3 and v in norm(a)) for a in CHOICE_ALIASES.get(c, [])))]
    return hits[0] if len(hits) == 1 else None


def validate(key, kind, ans, p=None):
    """(value, error). value None = 'नहीं'/छोड़ा।"""
    a = (ans or "").strip()
    if kind.endswith("_opt") and SKIP_RE.match(a): return "", None
    if key == "subdivision" and SKIP_RE.match(a): return "", None
    if not a: return None, "खाली जवाब — फिर से बताइए।"
    base = kind.replace("_opt", "")
    if base == "en":
        if not re.fullmatch(r"[A-Za-z][A-Za-z .'-]{1,60}", a): return None, "सिर्फ़ English अक्षरों में लिखिए (जैसे: SONU KUMAR)।"
        return re.sub(r"\s+", " ", a).upper(), None
    if base == "hi":
        if not re.search(r"[\u0900-\u097F]", a): return None, "हिंदी (देवनागरी) में लिखिए।"
        return re.sub(r"\s+", " ", a), None
    if base == "mobile":
        d = re.sub(r"\D", "", a)[-10:]
        if not re.fullmatch(r"[6-9]\d{9}", d): return None, "10 अंकों का सही मोबाइल नंबर लिखिए।"
        return d, None
    if base == "email":
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}", a): return None, "सही ईमेल लिखिए, या 'नहीं'।"
        return a.lower(), None
    if base == "aadhaar":
        if not aadhaar_ok(a): return None, "यह आधार नंबर सही नहीं लगता (12 अंक जाँचिए), या 'नहीं' लिखिए।"
        return re.sub(r"\D", "", a), None
    if base == "pin":
        d = re.sub(r"\D", "", a)
        if not re.fullmatch(r"[1-9]\d{5}", d): return None, "6 अंकों का पिन कोड लिखिए।"
        return d, None
    if base == "ward":
        d = re.sub(r"\D", "", a)
        if not d or len(d) > 3: return None, "वार्ड संख्या अंकों में लिखिए (जैसे: 5)।"
        return str(int(d)), None
    if base == "choice":
        c = match_choice(a, CHOICES[key])
        if not c: return None, "इनमें से एक चुनिए: " + " / ".join(CHOICES[key])
        return c, None
    if len(a) > 80: return None, "बहुत लंबा है — छोटा लिखिए।"
    return re.sub(r"\s+", " ", a), None


def masked_view(p):
    lines = ["📋 आपकी सहेजी जानकारी:"]
    for k, n, *_ in FIELDS:
        if not needed(p, k) and k not in p: continue
        v = p.get(k)
        if k == "aadhaar": v = privacy.mask_aadhaar(v) if v else ("नहीं दिया" if k in p else None)
        if v == "": v = "नहीं"
        lines.append(f"• {n}: {v if v is not None else '— (बाकी)'}")
    for k in EXTRA:
        if p.get(k): lines.append(f"• {LABEL[k]}: {p[k]}")
    lines.append("\nबदलना हो: बदलो <field> <नई value>  (जैसे: बदलो मोबाइल 9876543210)\nसब मिटाना: मेरी जानकारी मिटाओ")
    return "\n".join(lines)


# ---------------- सवाल-जवाब ----------------
def ask(io, q, wait=900):
    text, files = io.ask(q, wait=wait)
    text = (text or "").strip()
    if CANCEL_RE.match(text): raise Cancelled()
    return text, files


def ask_field(io, p, key):
    if key in EXTRA: name, q, kind = EXTRA[key]
    else: _, name, q, kind = next(f for f in FIELDS if f[0] == key)
    for _ in range(3):
        ans, _f = ask(io, q)
        val, err = validate(key, kind, ans, p)
        if not err:
            p[key] = val; save_profile(p); return val
        io.send("⚠️ " + err)
    raise Cancelled("तीन बार सही जवाब नहीं मिला")


def fill_profile(io, p=None, keys=None):
    p = defaults(p if p is not None else load_profile())
    while True:
        todo = [k for k in (keys or missing(p)) if needed(p, k) and k not in p]
        if not todo: break
        ask_field(io, p, todo[0]); defaults(p)
    save_profile(p)
    return p


def change_field(text):
    """'बदलो <field> <value>' → (संदेश)।"""
    body = re.sub(r"^\s*/?(बदलो|बदल दो|change)\s+", "", text, flags=re.I).strip()
    best = None
    for key, al in ALIASES.items():
        for a in al + [LABEL.get(key, "")]:
            if a and body.lower().startswith(a.lower() + " ") and (not best or len(a) > len(best[1])): best = (key, a)
    if not best:
        return "कौन-सी जानकारी? ऐसे लिखिए: बदलो मोबाइल 9876543210 · बदलो पिता का नाम RAM KUMAR · बदलो पंचायत बांक"
    key, a = best
    value = body[len(a):].strip()
    kind = EXTRA[key][2] if key in EXTRA else next(f[3] for f in FIELDS if f[0] == key)
    p = load_profile()
    val, err = validate(key, kind, value, p)
    if err: return "⚠️ " + err
    p[key] = val
    if key == "district": p.pop("subdivision", None); p.pop("block", None); p.pop("panchayat", None); p.pop("police_station", None)
    if key in ("subdivision", "block"): p.pop("panchayat", None)
    if key == "category": p.pop("caste", None)
    save_profile(p)
    shown = privacy.mask_aadhaar(val) if key == "aadhaar" and val else (val or "नहीं")
    extra = " (ज़िला बदला, इसलिए अनुमंडल/प्रखंड/पंचायत/थाना फिर पूछूँगा)" if key == "district" else ""
    return f"✅ {LABEL.get(key, key)} बदल दिया: {shown}{extra}"


# ---------------- dropdown मिलान (हिंदी/English, fuzzy) ----------------
_HI_MAP = str.maketrans({"ँ": "ं", "ी": "ि", "ू": "ु", "ॉ": "ो", "ऑ": "ओ", "ई": "इ", "ऊ": "उ",
                         "श": "स", "ष": "स", "ण": "न", "ऋ": "रि", "ृ": "ि", "व": "ब"})
_DROP = re.compile(r"\b(ps|op|thana|block|prakhand|panchayat|gram|village|district|zila|jila)\b|थाना|ओपी|प्रखंड|पंचायत|ज़िला|जिला|ग्राम", re.I)


def norm(s):
    s = unicodedata.normalize("NFD", str(s or "")).lower()
    s = s.replace("\u093c", "").replace("्", "")
    s = s.translate(_HI_MAP)
    s = re.sub(r"[^\w\u0900-\u097F]+", "", s)
    return s


def _norm_en(s):
    s = norm(s)
    for a, b in (("aa", "a"), ("ee", "i"), ("oo", "u"), ("ph", "f"), ("sh", "s"), ("w", "v"), ("z", "j"), ("q", "k"),
                 ("kh", "k"), ("gh", "g"), ("bh", "b"), ("dh", "d"), ("th", "t"), ("y", "i")):
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", s)


def _parts(opt):
    return [x.strip() for x in re.split(r"\s*/\s*", opt) if x.strip()] + [opt]


def _score(user, opt):
    u = _DROP.sub(" ", user).strip() or user
    best = 0.0
    for part in _parts(opt):
        pc = _DROP.sub(" ", part).strip() or part
        a, b = norm(u), norm(pc)
        if not a or not b: continue
        if a == b: return 1.0
        if a.isascii() and b.isascii(): a, b = _norm_en(u), _norm_en(pc)
        if a == b: return 0.99
        r = difflib.SequenceMatcher(None, a, b).ratio()
        if len(a) >= 4 and (b.startswith(a) or a.startswith(b)): r = max(r, 0.9)
        elif len(a) >= 4 and a in b: r = max(r, 0.86)
        best = max(best, r)
    return best


def match_option(user, options):
    """→ ('ok', option, []) | ('ask', None, [उम्मीदवार]) | ('none', None, [])"""
    opts = [o for o in options if o and not re.match(r"^\s*(please\s*select|select|--|चुनें)", o, re.I)]
    if not opts or not str(user or "").strip(): return "none", None, []
    for o in opts:
        if o == user: return "ok", o, []
    scored = sorted(((_score(user, o), o) for o in opts), reverse=True)
    top, second = scored[0][0], (scored[1][0] if len(scored) > 1 else 0)
    if top >= 0.86 and top - second >= 0.06: return "ok", scored[0][1], []
    cands = [o for s, o in scored if s >= max(0.5, top - 0.25)][:6]
    return ("ask", None, cands) if cands else ("none", None, [])


def choose(io, what, user, options, allow_list=True):
    """dropdown में सही विकल्प — पक्का हो तो सीधे, वरना यूज़र से पूछकर।"""
    st, best, cands = match_option(user, options)
    if st == "ok": return best
    opts = [o for o in options if o and not re.match(r"^\s*(please\s*select|select)", o, re.I)]
    show = cands or (opts[:40] if allow_list else [])
    if not show: raise Cancelled(f"{what} की सूची खाली है")
    for _ in range(3):
        q = (f"{what} '{user}' पोर्टल की सूची में पक्का नहीं मिला। सही वाला नंबर भेजिए:\n" if user else f"{what} चुनिए (नंबर भेजिए):\n")
        q += "\n".join(f"{i}. {o}" for i, o in enumerate(show, 1))
        if cands and len(opts) > len(cands): q += f"\n0. इनमें नहीं है (पूरी सूची दिखाओ)"
        ans, _ = ask(io, q)
        if ans.strip() == "0" and cands:
            show, cands = opts[:60], []; continue
        if ans.strip().isdigit() and 1 <= int(ans) <= len(show): return show[int(ans) - 1]
        st, best, c2 = match_option(ans, show)
        if st == "ok": return best
        io.send("⚠️ सूची में से नंबर भेजिए।")
    raise Cancelled(f"{what} तय नहीं हो पाया")


# ---------------- आवेदन रिकॉर्ड (सिर्फ़ नंबर) ----------------
def load_apps():
    try: return json.load(open(APPS, encoding="utf-8"))
    except Exception: return []


def save_app(cert, ref, date):
    apps = load_apps()
    if not any(a.get("ref") == ref for a in apps):
        apps.append({"cert": cert, "ref": ref, "date": date})
    os.makedirs(DATA, exist_ok=True)
    json.dump(apps, open(APPS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def today_ist():
    return (dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)).strftime("%d/%m/%Y")


# ---------------- सफ़ाई ----------------
class Workdir:
    """एक आवेदन की सारी फ़ाइलें यहीं; with ख़त्म होते ही (सफल/रद्द/गड़बड़ी) सब मिटता है।"""
    def __init__(self):
        self.path = os.path.join(TMP_ROOT, str(int(time.time() * 1000)))
        self.extra = set()
    def __enter__(self):
        os.makedirs(self.path, exist_ok=True); return self
    def take(self, src):
        """यूज़र की भेजी फ़ाइल को workdir में ले आओ (मूल /tmp वाली मिटा दो)।"""
        dst = os.path.join(self.path, f"{int(time.time()*1000)}_{os.path.basename(src)}")
        shutil.move(src, dst); return dst
    def track(self, *paths):
        self.extra.update(p for p in paths if p)
    def file(self, name):
        return os.path.join(self.path, name)
    def __exit__(self, *exc):
        cleanup(self.path, self.extra); return False


def cleanup(path=None, extra=()):
    if path: shutil.rmtree(path, ignore_errors=True)
    for f in extra:
        try:
            if os.path.isfile(f): os.remove(f)
        except Exception: pass
    try:
        if os.path.isdir(TMP_ROOT) and not os.listdir(TMP_ROOT): os.rmdir(TMP_ROOT)
    except Exception: pass


# ---------------- आवेदन का क्रम ----------------
CASTE_EVIDENCE = ["राजस्व अभिलेख - खतियान", "राजस्व अभिलेख - दानपत्र", "राजस्व अभिलेख - भूमि संबंधी दस्तावेज",
                  "राजस्व अभिलेख - भूमिहीनों को आवंटित जमीन से संबंधित अभिलेख", "अन्य राजस्व अभिलेख",
                  "राजस्व अभिलेखों की अनुपलब्धता की स्थिति में स्थल निरीक्षण हेतु आग्रह"]
RES_EVIDENCE = CASTE_EVIDENCE[:5] + ["राशन कार्ड", "निर्वाचन पहचान पत्र", "विद्युत विपत्र", "दूरभाष विपत्र"]
INCOME_EVIDENCE = ["वेतन / पेंशन पर्ची", "आयकर रिटर्न", "अन्यान्य अभिलेख"]
INCOME_SRC = [("inc_govt", "सरकारी सेवा से आय"), ("inc_agri", "कृषि से आय"), ("inc_business", "व्यवसायिक आय"),
              ("inc_other", "अन्य स्रोतों से आय")]


def parse_rupees(a):
    a = a.replace(",", "").strip()
    if SKIP_RE.match(a) or a in ("0", "शून्य", "कुछ नहीं"): return 0
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(हज़ार|हजार|k|thousand|लाख|lakh|lac)?\s*(रुपये|रुपए|rs\.?|₹)?", a, re.I)
    if not m: return None
    n = float(m.group(1)); u = (m.group(2) or "").lower()
    if u in ("हज़ार", "हजार", "k", "thousand"): n *= 1000
    if u in ("लाख", "lakh", "lac"): n *= 100000
    return int(round(n))


def pick_one(io, q, options):
    for _ in range(3):
        ans, _ = ask(io, q + "\n" + "\n".join(f"{i}. {o}" for i, o in enumerate(options, 1)))
        if ans.isdigit() and 1 <= int(ans) <= len(options): return options[int(ans) - 1]
        st, best, _c = match_option(ans, options)
        if st == "ok": return best
        io.send("⚠️ नंबर भेजिए।")
    raise Cancelled("विकल्प तय नहीं हुआ")


def cert_answers(io, cert, p):
    """इस आवेदन के ख़ास सवाल (सहेजे नहीं जाते, सिवाय वर्ग/जाति)। कभी अंदाज़ा नहीं।"""
    a = {}
    if cert == "caste":
        for k in ("category", "caste"):
            if not p.get(k): ask_field(io, p, k)
        a["evidence"] = pick_one(io, "जाति के साक्ष्य के लिए पिता/पूर्वज का कौन-सा अभिलेख है? (नंबर भेजिए)", CASTE_EVIDENCE)
    elif cert == "income":
        io.send("💰 पूरे परिवार की सालाना आय हर स्रोत से अलग-अलग बताइए (रुपये में; नहीं है तो 0)।")
        for k, name in INCOME_SRC:
            for _ in range(3):
                ans, _ = ask(io, f"{name} (सालाना ₹)?")
                v = parse_rupees(ans)
                if v is not None: a[k] = v; break
                io.send("⚠️ सिर्फ़ रकम लिखिए, जैसे 60000 या 1.2 लाख या 0")
            else: raise Cancelled("आय समझ नहीं आई")
        a["total"] = sum(a[k] for k, _ in INCOME_SRC)
        if a["total"] <= 0: raise Cancelled("कुल आय 0 है — पोर्टल पर कुल आय ज़रूरी है")
        ans, _ = ask(io, f"कुल सालाना आय = ₹{a['total']:,} — सही है? (हाँ/नहीं)")
        if not YES_RE.match(ans): raise Cancelled("आय की पुष्टि नहीं हुई — फिर से 'RTPS आय प्रमाण पत्र बनाओ' लिखिए")
        ans, _ = ask(io, "आय के साक्ष्य में कौन-से अभिलेख हैं? नंबर भेजिए (एक से ज़्यादा हों तो 1,3):\n" +
                     "\n".join(f"{i}. {o}" for i, o in enumerate(INCOME_EVIDENCE, 1)))
        nums = sorted({int(x) for x in re.findall(r"\d", ans) if 1 <= int(x) <= len(INCOME_EVIDENCE)})
        a["evidence"] = [INCOME_EVIDENCE[n - 1] for n in nums] or [INCOME_EVIDENCE[2]]
        ans, _ = ask(io, "आवेदन का उद्देश्य? (जैसे: छात्रवृत्ति, नौकरी; छोड़ना हो तो 'नहीं')")
        a["purpose"] = "" if SKIP_RE.match(ans) else ans[:80]
    elif cert == "residence":
        a["res_type"] = pick_one(io, "निवास का प्रकार?", ["स्थायी", "अस्थायी"])
        a["evidence"] = pick_one(io, "निवास के साक्ष्य में कौन-सा अभिलेख देंगे? (नंबर भेजिए)", RES_EVIDENCE)
        ans, _ = ask(io, "आवेदन का उद्देश्य? (जैसे: छात्रवृत्ति, नौकरी; छोड़ना हो तो 'नहीं')")
        a["purpose"] = "" if SKIP_RE.match(ans) else ans[:80]
    return a


def get_file(io, wd, q, want="image"):
    """यूज़र से फ़ोटो/PDF माँगो → workdir में।"""
    for _ in range(3):
        _t, files = ask(io, q, wait=1200)
        for name, path in (files or {}).items():
            low = name.lower()
            if want == "image" and low.endswith((".jpg", ".jpeg", ".png", ".webp", ".heic", ".bmp")): return wd.take(path)
            if want == "any" and low.endswith((".jpg", ".jpeg", ".png", ".webp", ".pdf")): return wd.take(path)
            wd.track(path)
        io.send("⚠️ " + ("फ़ोटो" if want == "image" else "फ़ोटो या PDF") + " नहीं मिली — फिर भेजिए (या 'रद्द')।")
    raise Cancelled("फ़ाइल नहीं मिली")


def make_photo(io, wd, formdocs, label="आपकी पासपोर्ट फ़ोटो"):
    src = get_file(io, wd, f"📷 {label} भेजिए (सामने से, साफ़ पृष्ठभूमि; 📎 File की तरह भेजें तो बेहतर)।")
    path, info = formdocs.make_form_image(src, PHOTO_SPEC, out_dir=wd.path)
    if not (20 <= info["kb"] <= 350): raise Cancelled("फ़ोटो 20–350 KB में नहीं बन पाई")
    return path, info


def make_doc_pdf(io, wd, formdocs, what):
    src = get_file(io, wd, f"📄 {what} की साफ़ फ़ोटो या PDF भेजिए।", want="any")
    if src.lower().endswith(".pdf"): pdf = src
    else:
        pdf = wd.file("doc.pdf"); formdocs.images_to_pdf([src], pdf, clean=True)
    kb = os.path.getsize(pdf) / 1024
    if kb > DOC_MAX_KB:
        out, kb, _m, ok = formdocs.compress_pdf(pdf, wd.file("doc_small.pdf"), DOC_MAX_KB - 50)
        if not ok: raise Cancelled("दस्तावेज़ 1 MB से छोटा नहीं हो पाया")
        pdf = out
    if kb < 20: io.send("ℹ️ दस्तावेज़ 20 KB से छोटा है — पोर्टल मना करे तो ज़्यादा साफ़ फ़ोटो भेजिए।")
    return pdf


def summary(cert, p, a, photo_info=None):
    L = [f"📝 {CERTS[cert]['title']} — भरा गया सार:",
         f"नाम: {p.get('name_en')} / {p.get('name_hi')}  ({p.get('salutation', '')}, {p.get('gender')})",
         f"पिता: {p.get('father_en')} / {p.get('father_hi')}", f"माता: {p.get('mother_en')} / {p.get('mother_hi')}"]
    if p.get("husband_en"): L.append(f"पति: {p['husband_en']} / {p.get('husband_hi', '')}")
    L.append(f"मोबाइल: {p.get('mobile')}" + (f" · ईमेल: {p['email']}" if p.get("email") else ""))
    L.append(f"आधार: {privacy.mask_aadhaar(p['aadhaar']) if p.get('aadhaar') else 'नहीं दिया'}")
    L.append(f"पता: {p.get('village')}, वार्ड {p.get('ward')}, {p.get('local_body')}"
             + (f" {p.get('panchayat')}" if p.get("panchayat") else "")
             + f", डाकघर {p.get('post_office')}, थाना {p.get('police_station')}, प्रखंड {p.get('block')}, "
               f"अनुमंडल {p.get('subdivision')}, ज़िला {p.get('district')}, बिहार {p.get('pin', '')}")
    L.append(f"पेशा: {p.get('profession')}")
    if cert == "caste": L.append(f"वर्ग: {p.get('category')} · जाति: {p.get('caste')}\nसाक्ष्य: {a.get('evidence')}")
    if cert == "income":
        L.append(" · ".join(f"{n}: ₹{a[k]:,}" for k, n in INCOME_SRC) + f"\nकुल सालाना आय: ₹{a['total']:,}")
        L.append("साक्ष्य: " + ", ".join(a["evidence"]) + (f"\nउद्देश्य: {a['purpose']}" if a.get("purpose") else ""))
    if cert == "residence":
        L.append(f"निवास: {a['res_type']} · साक्ष्य: {a['evidence']}" + (f"\nउद्देश्य: {a['purpose']}" if a.get("purpose") else ""))
    if photo_info: L.append(f"फ़ोटो: {photo_info['w']}×{photo_info['h']} px, {photo_info['kb']} KB (पोर्टल: 20–350 KB)")
    L.append("स्व-घोषणा 'I Agree' पर टिक किया है।")
    return "\n".join(L)


def apply(io, cert, portal, formdocs):
    """पूरा आवेदन। portal = rtps_portal.Portal() (टेस्ट में नकली)। लौटाता है अंतिम संदेश।"""
    p = load_profile()
    if missing(defaults(p)):
        io.send(f"🙂 {CERTS[cert]['title']} के लिए पहले आपकी कुछ जानकारी चाहिए — एक-एक करके पूछूँगा, अगली बार नहीं पूछूँगा। "
                "बीच में रोकना हो तो 'रद्द' लिखिए।")
    with Workdir() as wd:
        try:
            p = fill_profile(io, p)
            a = cert_answers(io, cert, p)
            photo, pinfo = make_photo(io, wd, formdocs, "स्व-अभिप्रमाणित (अपना हस्ताक्षर किया हुआ) पासपोर्ट फ़ोटो" if cert == "residence" else "आपकी पासपोर्ट फ़ोटो")
            io.doc(photo, f"✅ फ़ोटो तैयार: {pinfo['w']}×{pinfo['h']} px · {pinfo['kb']} KB (पोर्टल 20–350 KB)")
            io.send("🌐 RTPS पोर्टल खोलकर फ़ॉर्म भर रहा हूँ…")
            portal.open(CERTS[cert]["service"])
            fill_form(io, cert, portal, p, a, wd)
            save_profile(p)
            ans, _ = ask(io, "📤 यह फ़ोटो पोर्टल पर अपलोड करूँ? (हाँ/नहीं)")
            if not YES_RE.match(ans): raise Cancelled("अपलोड की अनुमति नहीं मिली")
            portal.upload("photo", photo)
            return finish(io, cert, portal, p, a, pinfo, wd, formdocs)
        except Cancelled as e:
            portal.close()
            return "🛑 आवेदन रोक दिया" + (f" ({e})" if str(e) else "") + "। भेजे गए काग़ज़ और temp फ़ाइलें मिटा दीं।"
        except Exception:
            portal.close()
            raise


def fill_form(io, cert, portal, p, a, wd):
    """पोर्टल के fields — label से पहचानकर (हर फ़ॉर्म में id अलग हैं)।"""
    portal.radio("service_type", "सामान्य", optional=True)
    portal.radio("gender", p["gender"])
    portal.select("salutation", p["salutation"])
    for k in ("name_en", "name_hi", "father_en", "father_hi", "mother_en", "mother_hi"):
        portal.text(k, p[k])
    if p.get("husband_en"):
        portal.text("husband_en", p["husband_en"]); portal.text("husband_hi", p.get("husband_hi", ""))
    portal.text("mobile", p["mobile"]); otp_loop(io, portal, "मोबाइल")
    if p.get("email"): portal.text("email", p["email"])
    portal.select("state", "BIHAR")
    p["district"] = choose(io, "ज़िला", p["district"], portal.options("district")); portal.select("district", p["district"])
    if p.get("subdivision"):
        p["subdivision"] = choose(io, "अनुमंडल", p["subdivision"], portal.options("subdivision"))
        portal.select("subdivision", p["subdivision"])
        p["block"] = choose(io, "प्रखंड", p["block"], portal.options("block"))
    else:
        p["subdivision"], p["block"] = find_block(io, portal, p["block"])
    portal.select("block", p["block"])
    portal.radio("local_body", p["local_body"])
    if p["local_body"] == "ग्राम पंचायत":
        p["panchayat"] = choose(io, "पंचायत", p["panchayat"], portal.options("panchayat")); portal.select("panchayat", p["panchayat"])
    portal.text("ward", p["ward"]); portal.text("village", p["village"]); portal.text("post_office", p["post_office"])
    p["police_station"] = choose(io, "थाना", p["police_station"], portal.options("police_station"))
    portal.select("police_station", p["police_station"])
    portal.text("pin", p["pin"])
    if cert == "caste": portal.check("same_as_above", True, optional=True)
    if p.get("aadhaar"):
        portal.text("aadhaar", p["aadhaar"]); otp_loop(io, portal, "आधार")
    prof = portal.options("profession", wait=1)          # निवास फ़ॉर्म में पेशा नहीं होता
    if prof: portal.select("profession", choose(io, "पेशा", p["profession"], prof))
    if cert == "caste":
        cat = choose(io, "वर्ग", p["category"], portal.options("category")); portal.select("category", cat)
        p["caste"] = choose(io, "जाति", p["caste"], portal.options("caste"), allow_list=True); portal.select("caste", p["caste"])
        portal.radio("caste_evidence", a["evidence"])
    if cert == "income":
        if a.get("purpose"): portal.text("purpose", a["purpose"])
        for k, _n in INCOME_SRC: portal.text(k, str(a[k]))
        portal.text("total", str(a["total"]))
        for e in a["evidence"]: portal.check(e, True)
    if cert == "residence":
        portal.radio("res_type", a["res_type"])
        if a.get("purpose"): portal.text("purpose", a["purpose"])
        portal.radio("res_evidence", a["evidence"])
    portal.check("agree", True)
    office = portal.office(p.get("block", ""))
    if not office: io.send("ℹ️ 'Apply to the Office' अपने-आप नहीं भरा — final जाँच में देख लीजिए।")


def find_block(io, portal, block):
    """अनुमंडल पता नहीं: हर अनुमंडल में प्रखंड खोजो।"""
    hits = []
    for sd in [o for o in portal.options("subdivision") if not re.match(r"please|select", o, re.I)]:
        portal.select("subdivision", sd)
        st, best, cands = match_option(block, portal.options("block"))
        if st == "ok": hits.append((sd, best))
    if len(hits) == 1:
        portal.select("subdivision", hits[0][0]); return hits[0]
    if not hits:
        sd = choose(io, "अनुमंडल", "", portal.options("subdivision")); portal.select("subdivision", sd)
        return sd, choose(io, "प्रखंड", block, portal.options("block"))
    pick = pick_one(io, "प्रखंड कई अनुमंडलों में मिला — कौन-सा?", [f"{b} ({s})" for s, b in hits])
    sd, b = hits[[f"{b} ({s})" for s, b in hits].index(pick)]
    portal.select("subdivision", sd)
    return sd, b


def otp_loop(io, portal, what, tries=3):
    for _ in range(tries):
        if not portal.otp_pending(): return
        code, _ = ask(io, f"🔐 {what} पर OTP आया होगा — OTP भेजिए (कोई अंदाज़ा नहीं लगाऊँगा)।", wait=600)
        code = re.sub(r"\D", "", code)
        if code: portal.fill_otp(code)
    if portal.otp_pending(): raise Cancelled(f"{what} का OTP सत्यापित नहीं हुआ")


def captcha_loop(io, portal, wd):
    """captcha कभी अंदाज़े से नहीं — तस्वीर भेजकर यूज़र से।"""
    img = portal.captcha_image(wd.file("captcha.png"))
    if not img: return False
    io.photo(img, "🔤 यह captcha (Word verification) जैसा दिख रहा है वैसा ही लिखकर भेजिए।")
    ans, _ = ask(io, "captcha के अक्षर?", wait=600)
    portal.fill_captcha(ans.strip())
    return True


def finish(io, cert, portal, p, a, pinfo, wd, formdocs):
    errs = portal.errors()
    if errs:
        io.send("⚠️ पोर्टल ने ये कमियाँ बताईं:\n" + "\n".join("• " + e for e in errs[:8]))
    captcha_loop(io, portal, wd)
    shot = portal.screenshot(wd.file("form.png"))
    io.photo(shot, "🖼 भरा हुआ फ़ॉर्म (आधार छिपाया गया)")
    io.send(summary(cert, p, a, pinfo))
    ans, _ = ask(io, "✋ सब सही है? 'हाँ' लिखते ही मैं Proceed/Submit दबाऊँगा (इसके बाद आवेदन जमा हो सकता है)। "
                     "कुछ बदलना है तो 'नहीं' लिखिए।", wait=1200)
    if not YES_RE.match(ans):
        raise Cancelled("आपने हाँ नहीं कहा — कुछ जमा नहीं हुआ। जानकारी बदलने के लिए 'बदलो …' फिर दोबारा आवेदन")
    st = portal.proceed()
    for _ in range(8):                       # Proceed के बाद के पेज: OTP / captcha / अनुलग्नक / final submit / पावती
        if st.get("ack"): break
        if st.get("error"):
            io.send("⚠️ पोर्टल का संदेश: " + st["error"][:300])
            if st.get("captcha"): captcha_loop(io, portal, wd); st = portal.proceed(); continue
            raise Cancelled("पोर्टल ने आवेदन आगे नहीं बढ़ाया")
        if st.get("otp"): otp_loop(io, portal, "मोबाइल/आधार"); st = portal.state(); continue
        if st.get("upload"):
            hint = f" ({a['evidence']})" if cert == "residence" and isinstance(a.get("evidence"), str) else ""
            pdf = make_doc_pdf(io, wd, formdocs, f"पोर्टल माँग रहा है: '{st['upload']}'{hint} —")
            ans, _ = ask(io, f"📤 '{st['upload']}' यह PDF अपलोड करूँ? (हाँ/नहीं)")
            if not YES_RE.match(ans): raise Cancelled("अपलोड की अनुमति नहीं मिली")
            portal.upload_here(pdf); st = portal.state(); continue
        if st.get("captcha"): captcha_loop(io, portal, wd)
        if st.get("submit"):
            shot = portal.screenshot(wd.file("final.png"))
            io.photo(shot, "🖼 final पेज")
            ans, _ = ask(io, f"✋ अब '{st['submit']}' दबाकर आवेदन अंतिम रूप से जमा करूँ? (हाँ/नहीं)", wait=1200)
            if not YES_RE.match(ans): raise Cancelled("final submit की अनुमति नहीं मिली — आवेदन जमा नहीं हुआ")
            st = portal.submit(); continue
        break
    ref = st.get("ack")
    if not ref:
        shot = portal.screenshot(wd.file("end.png")); io.photo(shot, "पोर्टल का अभी का पेज")
        portal.close()
        return ("⚠️ पावती (आवेदन संख्या) पेज पर नहीं मिली। ऊपर की तस्वीर देखिए; ज़रूरत हो तो /form से हाथ से पूरा करें।"
                " काग़ज़ मिटा दिए गए।")
    date = today_ist()
    save_app(cert, ref, date)
    pdf = portal.save_ack(wd.file(f"RTPS_{cert}_ack.pdf"))
    if pdf: io.doc(pdf, f"🧾 पावती — {CERTS[cert]['title']}\nआवेदन संख्या: {ref}\nतारीख: {date}")
    portal.close()
    return (f"✅ आवेदन जमा हो गया!\nआवेदन संख्या: {ref}\nतारीख: {date}\n"
            f"स्थिति देखने के लिए लिखिए: RTPS स्थिति {ref}\n"
            "प्रमाण-पत्र तैयार होने पर SMS/ईमेल आएगा। भेजे गए काग़ज़ और temp फ़ाइलें मिटा दी गईं; सिर्फ़ आपकी जानकारी और आवेदन संख्या रखी है।")


def status(io, ref, date, portal):
    with Workdir() as wd:
        try:
            if not date:
                date = next((x["date"] for x in load_apps() if x.get("ref") == ref), None)
            if not date:
                for _ in range(3):
                    ans, _ = ask(io, "आवेदन की तारीख? (DD/MM/YYYY, जैसे 02/12/2026)")
                    m = re.search(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", ans)
                    if m: date = f"{int(m.group(1)):02d}/{int(m.group(2)):02d}/{m.group(3)}"; break
                else: raise Cancelled("तारीख नहीं मिली")
            cert = next((x["cert"] for x in load_apps() if x.get("ref") == ref), None)
            if not cert:
                hi = pick_one(io, "यह किस प्रमाण-पत्र का आवेदन है?", ["जाति", "आय", "निवास"])
                cert = {"जाति": "caste", "आय": "income", "निवास": "residence"}[hi]
            io.send("🔎 RTPS पोर्टल पर स्थिति देख रहा हूँ…")
            res = portal.track(ref, date, lambda img: (io.photo(img, "🔤 captcha लिखकर भेजिए"), ask(io, "captcha?", wait=600)[0])[1],
                               wd.file("captcha.png"), cert)
            if res.get("shot"): io.photo(res["shot"], f"RTPS स्थिति: {ref}")
            portal.close()
            return "📋 " + (res.get("text") or "स्थिति पढ़ी नहीं जा सकी — तस्वीर देखिए।")[:1500]
        except Cancelled as e:
            portal.close(); return "🛑 रोक दिया" + (f" ({e})" if str(e) else "")


# ---------------- Telegram कमांड पहचान ----------------
PROFILE_RE = re.compile(r"^\s*/?(मेरी\s*जानकारी|meri\s*jankari|/profile|profile)\s*(भरो|भरें|पूरी करो)?\s*$", re.I)
SHOW_RE = re.compile(r"^\s*/?(मेरी\s*जानकारी|meri\s*jankari|profile)\s*(दिखाओ|दिखाइए|देखो|dikhao|show)\s*$", re.I)
DELETE_RE = re.compile(r"^\s*/?(मेरी\s*जानकारी|meri\s*jankari|profile)\s*(मिटाओ|मिटा दो|हटाओ|delete|mitao)\s*$", re.I)
CHANGE_RE = re.compile(r"^\s*/?(बदलो|बदल दो)\s+\S", re.I)
APPLY_RE = re.compile(r"^\s*/?(?:rtps\s*)?(?P<c>जाति|caste|आय|income|निवास|आवास|residence)\s*(?:प्रमाण[\s-]*पत्र|certificate)\s*"
                      r"(?:बनाओ|बनाइए|बना दो|बनवाना है|apply|के लिए आवेदन)?\s*$|^\s*/?rtps\s+(?P<c2>जाति|caste|आय|income|निवास|आवास|residence)\b", re.I)
STATUS_RE = re.compile(r"^\s*/?rtps\s*(?:स्थिति|status|स्टेटस)\s*(?P<ref>[A-Za-z0-9/_-]{6,})?\s*(?P<date>\d{1,2}[/.-]\d{1,2}[/.-]\d{4})?\s*$", re.I)
CERT_OF = {"जाति": "caste", "caste": "caste", "आय": "income", "income": "income", "निवास": "residence", "आवास": "residence",
           "residence": "residence"}


def command(text):
    """→ (नाम, arg) या None। bot.handle इसे सबसे पहले देखता है।"""
    t = (text or "").strip()
    if SHOW_RE.match(t): return "show", None
    if DELETE_RE.match(t): return "delete", None
    if PROFILE_RE.match(t): return "profile", None
    if CHANGE_RE.match(t): return "change", t
    m = STATUS_RE.match(t)
    if m: return "status", (m.group("ref"), m.group("date"))
    m = APPLY_RE.match(t)
    if m: return "apply", CERT_OF[(m.group("c") or m.group("c2")).lower()]
    return None


def handle(io, text, make_portal, formdocs):
    cmd = command(text)
    if not cmd: return None
    name, arg = cmd
    try:
        if name == "show":
            p = load_profile()
            return masked_view(defaults(p)) if p else "अभी कोई जानकारी सहेजी नहीं है। 'मेरी जानकारी' लिखिए — मैं एक-एक करके पूछूँगा।"
        if name == "delete":
            ans, _ = ask(io, "🗑 आपकी सारी सहेजी जानकारी (नाम, पता, आधार…) मिटा दूँ? (हाँ/नहीं)")
            if not YES_RE.match(ans): return "ठीक है, कुछ नहीं मिटाया।"
            delete_profile(); cleanup(TMP_ROOT)
            return "✅ आपकी जानकारी मिटा दी। (आवेदन संख्याएँ स्थिति देखने के लिए रखी हैं।)"
        if name == "change": return change_field(arg)
        if name == "profile":
            p = defaults(load_profile())
            if not missing(p): return "✅ आपकी जानकारी पूरी है।\n\n" + masked_view(p)
            io.send("🙂 एक-एक करके पूछूँगा (बीच में रोकना हो तो 'रद्द')।")
            p = fill_profile(io, p)
            return "✅ जानकारी सहेज ली।\n\n" + masked_view(p)
        if name == "status":
            ref, date = arg
            if not ref:
                apps = load_apps()
                if not apps: return "आवेदन संख्या लिखिए: RTPS स्थिति <आवेदन संख्या>"
                return "📋 आपके आवेदन:\n" + "\n".join(f"• {CERTS[x['cert']]['hi']}: {x['ref']} ({x['date']})" for x in apps[-10:]) + \
                       "\nस्थिति: RTPS स्थिति <संख्या>"
            return status(io, ref, date, make_portal())
        if name == "apply":
            return apply(io, arg, make_portal(), formdocs)
    except Cancelled as e:
        cleanup(TMP_ROOT)
        return "🛑 रोक दिया" + (f" ({e})" if str(e) else "") + "। जो जवाब मिले थे वे सहेजे हैं; काग़ज़ मिटा दिए।"
