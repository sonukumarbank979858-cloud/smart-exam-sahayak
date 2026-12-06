"""Drive/Sheets (काम 11): फ़ाइल खोजना, sheet पढ़ना, sheet में पंक्ति जोड़ना, नई sheet बनाना।
सुरक्षा: Drive में कुछ मिटता/बदलता नहीं; sheet में सिर्फ़ *नई पंक्ति जोड़ी* जाती है (पुराना कभी overwrite नहीं), वह भी पहले दिखाकर 'हाँ' पर।
Secrets: पहले GWS_CLIENT_ID/GWS_CLIENT_SECRET/GWS_REFRESH_TOKEN (scopes: drive.readonly + spreadsheets), न हों तो GDRIVE_* (अगर उसमें ये scopes हों)।"""
import os, re, time, requests

def _env(*names):
    for n in names:
        if os.environ.get(n): return os.environ[n]
    return ""

CID = _env("GWS_CLIENT_ID", "GDRIVE_CLIENT_ID")
CSEC = _env("GWS_CLIENT_SECRET", "GDRIVE_CLIENT_SECRET")
RTOK = _env("GWS_REFRESH_TOKEN", "GDRIVE_REFRESH_TOKEN")
DRIVE = "https://www.googleapis.com/drive/v3"
SHEETS = "https://sheets.googleapis.com/v4/spreadsheets"
PENDING = {}   # chat -> {"id","title","row"} ('हाँ' के इंतज़ार में)
_tok = {"v": "", "t": 0}

SETUP = ("📂 Drive/Sheets अभी जुड़ा नहीं है। GitHub repo → Settings → Secrets → Actions में जोड़िए:\n"
         "• GWS_CLIENT_ID\n• GWS_CLIENT_SECRET\n• GWS_REFRESH_TOKEN\n"
         "(Google Cloud में Drive API और Sheets API चालू करें; refresh token के scopes: drive.readonly और spreadsheets। "
         "bot.yml के env में तीनों की पंक्तियाँ भी जोड़ें।) बिना इनके पुराना GDRIVE token तभी चलेगा जब उसमें ये scopes हों।")

def enabled(): return bool(CID and CSEC and RTOK)

def _token():
    if _tok["v"] and time.time() < _tok["t"]: return _tok["v"]
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": CID, "client_secret": CSEC, "refresh_token": RTOK, "grant_type": "refresh_token"}, timeout=30)
    if r.status_code != 200: raise RuntimeError("Google login नहीं हुआ: " + r.text[:150])
    _tok["v"] = r.json()["access_token"]; _tok["t"] = time.time() + 3000
    return _tok["v"]

def _req(method, url, **kw):
    r = requests.request(method, url, headers={"Authorization": "Bearer " + _token()}, timeout=40, **kw)
    if r.status_code == 403 and "insufficient" in r.text.lower():
        raise RuntimeError("इस token में Drive/Sheets की अनुमति (scope) नहीं है — GWS_* secrets जोड़िए")
    if r.status_code >= 300: raise RuntimeError(f"Google {r.status_code}: {r.text[:150]}")
    return r.json()

def _q(s):  # Drive query के लिए quote सुरक्षित
    return s.replace("\\", "\\\\").replace("'", "\\'")

def search(term, n=10, sheets_only=False):
    """नाम या अंदर के शब्द से फ़ाइलें → [{id,name,mimeType,modifiedTime,webViewLink}] (सिर्फ़ पढ़ना)।"""
    q = f"(name contains '{_q(term)}' or fullText contains '{_q(term)}') and trashed=false"
    if sheets_only: q += " and mimeType='application/vnd.google-apps.spreadsheet'"
    r = _req("GET", DRIVE + "/files", params={"q": q, "pageSize": max(1, min(n, 15)), "orderBy": "modifiedTime desc",
             "fields": "files(id,name,mimeType,modifiedTime,webViewLink)"})
    return r.get("files", [])

def fmt_files(files):
    if not files: return "🔍 कोई फ़ाइल नहीं मिली।"
    out = []
    for i, f in enumerate(files, 1):
        kind = {"spreadsheet": "📊", "document": "📝", "presentation": "🖼", "folder": "📁", "pdf": "📕"}.get(
            f["mimeType"].split(".")[-1].split("/")[-1], "📄")
        out.append(f"{i}. {kind} {f['name']} · {f.get('modifiedTime','')[:10]}\n   {f.get('webViewLink','')}")
    return "\n".join(out)

def sheet_id(ref):
    """link, सीधा id, या नाम से spreadsheet id। नाम पर सबसे नई मिलती हुई sheet; न मिले तो None।"""
    ref = ref.strip()
    m = re.search(r"/spreadsheets/d/([\w-]{20,})", ref) or re.fullmatch(r"([\w-]{30,})", ref)
    if m: return m.group(1)
    fs = search(ref, 1, sheets_only=True)
    return fs[0]["id"] if fs else None

def read_sheet(sid, rng="A1:H20"):
    meta = _req("GET", f"{SHEETS}/{sid}", params={"fields": "properties.title"})
    vals = _req("GET", f"{SHEETS}/{sid}/values/{requests.utils.quote(rng, safe='!:')}").get("values", [])
    return meta["properties"]["title"], vals

def fmt_rows(vals, limit=20):
    if not vals: return "(खाली)"
    return "\n".join(f"{i}. " + " | ".join(str(c) for c in row) for i, row in enumerate(vals[:limit], 1))

def append_row(sid, row, rng="A1"):
    """हमेशा आख़िरी खाली पंक्ति के बाद जोड़ता है — पुराना डेटा नहीं बदलता।"""
    return _req("POST", f"{SHEETS}/{sid}/values/{rng}:append",
                params={"valueInputOption": "USER_ENTERED", "insertDataOption": "INSERT_ROWS"}, json={"values": [row]})

def create_sheet(title, header=None):
    r = _req("POST", SHEETS, json={"properties": {"title": title}})
    if header: append_row(r["spreadsheetId"], header)
    return r["spreadsheetId"], r.get("spreadsheetUrl", f"https://docs.google.com/spreadsheets/d/{r['spreadsheetId']}")

YES_RE = re.compile(r"^\s*(हाँ|हां|ha|haan|yes|y|ok|ठीक है)\s*$", re.I)
NO_RE = re.compile(r"^\s*(नहीं|nahi|no|n|रद्द|cancel|रोको)\s*$", re.I)
HELP = ("📂 Drive / Sheets:\n• /drive खोजो LNMU result — Drive में फ़ाइल खोजें (सिर्फ़ पढ़ना)\n"
        "• /sheet पढ़ो <नाम या link> [A1:D10] — sheet की पंक्तियाँ देखें\n"
        "• /sheet लिखो <नाम या link> | पंक्ति: राम, 12, पास — नीचे नई पंक्ति जोड़ना (पहले दिखाता है, 'हाँ' पर ही)\n"
        "• /sheet नई खर्च-हिसाब | तारीख़, विवरण, रक़म — नई sheet बनाएँ\n"
        "पुराना डेटा कभी मिटता/बदलता नहीं; कुछ भी 'हाँ' के बिना नहीं लिखा जाता।")

def handle(chat, text, send):
    """True अगर संदेश Drive/Sheets का था।"""
    t = (text or "").strip()
    if chat in PENDING and YES_RE.match(t):
        d = PENDING.pop(chat)
        try: append_row(d["id"], d["row"])
        except Exception as e: send(chat, f"⚠️ sheet में नहीं लिख पाया: {e}"); return True
        send(chat, f"✅ '{d['title']}' के नीचे नई पंक्ति जोड़ दी: " + " | ".join(d["row"])); return True
    if chat in PENDING and NO_RE.match(t):
        PENDING.pop(chat); send(chat, "ठीक है, कुछ नहीं लिखा।"); return True
    m = re.match(r"^/?(drive|ड्राइव|sheet|sheets|शीट)(?=\s|$)\s*(.*)$", t, re.I | re.S)
    if not m: return False
    cmd, arg = m.group(1).lower(), m.group(2).strip()
    is_drive = cmd in ("drive", "ड्राइव")
    if not arg or arg in ("help", "मदद"): send(chat, HELP); return True
    if not enabled(): send(chat, SETUP); return True
    try:
        if is_drive:
            term = re.sub(r"^(खोजो|खोजें|search|find|ढूँढो)\s+", "", arg, flags=re.I)
            send(chat, f"📂 '{term}':\n" + fmt_files(search(term))); return True
        sub = re.match(r"^(पढ़ो|पढो|read|देखो|लिखो|जोड़ो|add|write|नई|नयी|new|बनाओ)(?=\s|$)\s*(.*)$", arg, re.I | re.S)
        if not sub: send(chat, HELP); return True
        verb, rest = sub.group(1).lower(), sub.group(2).strip()
        if verb in ("नई", "नयी", "new", "बनाओ"):
            parts = [p.strip() for p in rest.split("|")]
            if not parts[0]: send(chat, "ऐसे लिखिए: /sheet नई खर्च-हिसाब | तारीख़, विवरण, रक़म"); return True
            hdr = [c.strip() for c in parts[1].split(",") if c.strip()] if len(parts) > 1 else None
            _, url = create_sheet(parts[0], hdr)
            send(chat, f"✅ नई sheet '{parts[0]}' बन गई:\n{url}"); return True
        if verb in ("पढ़ो", "पढो", "read", "देखो"):
            mm = re.match(r"^(.*?)(?:\s+([A-Za-z]+\d*:[A-Za-z]+\d*))?$", rest, re.S)
            ref, rng = mm.group(1).strip(), mm.group(2) or "A1:H20"
            sid = sheet_id(ref) if ref else None
            if not sid: send(chat, "❓ वह sheet नहीं मिली। नाम या link ठीक से लिखिए।"); return True
            title, vals = read_sheet(sid, rng)
            send(chat, f"📊 {title} ({rng}):\n{fmt_rows(vals)}"); return True
        # लिखो/जोड़ो
        parts = [p.strip() for p in rest.split("|", 1)]
        if len(parts) < 2 or not parts[1]:
            send(chat, "ऐसे लिखिए: /sheet लिखो खर्च-हिसाब | पंक्ति: 06-12-2026, चाय, 20"); return True
        sid = sheet_id(parts[0])
        if not sid: send(chat, "❓ वह sheet नहीं मिली। नाम या link ठीक से लिखिए।"); return True
        row = [c.strip() for c in re.sub(r"^(पंक्ति|row)\s*[:：]\s*", "", parts[1], flags=re.I).split(",")]
        title = read_sheet(sid, "A1:A1")[0]
        PENDING[chat] = {"id": sid, "title": title, "row": row}
        send(chat, f"✍️ '{title}' के नीचे यह पंक्ति जोड़नी है (अभी लिखा नहीं):\n" + " | ".join(row) +
                   "\n\nजोड़ दूँ? 'हाँ' या 'नहीं' लिखिए।")
    except Exception as e:
        send(chat, f"⚠️ Drive/Sheets में दिक़्क़त: {e}")
    return True
