"""सही तस्वीर ढूँढना (हर प्रश्न/उत्तर के लिए) — high-res, असली फ़ोटो पहले, AI-चित्र आख़िर में।

सिखाया गया तरीका (skills/slide-themes.md में हिंदी में पूरा):
 1. खोज-शब्द प्रश्न से नहीं, *सही उत्तर* से बनता है: "राष्ट्रीय पशु?" → उत्तर "बाघ" → English Wikipedia "Tiger"।
    AI हो तो एक बार पूछो: {"topic", "answer", "answer_photo", "visual"} (असली English Wikipedia लेख-नाम)।
    AI न हो तो: उत्तर का हिंदी शब्द → हिंदी Wikipedia पेज → उसका English भाषा-लिंक (langlinks) → English पेज।
 2. प्रश्न वाला दृश्य = विषय की तस्वीर (उत्तर न खुले), उत्तर वाला दृश्य = उत्तर की तस्वीर।
    उत्तर संख्या/अमूर्त हो ("दो", "180°") तो उत्तर-दृश्य में भी विषय की तस्वीर।
 3. स्रोत क्रम: English Wikipedia लेख की मुख्य फ़ोटो (1600px) → Commons (नाम मिले, ≥600px) → हिंदी Wikipedia
    → Openverse (बड़ी) → आख़िर में AI-चित्र (FLUX/pollinations) बहुत ख़ास prompt से → (कुछ न मिले) None।
 4. जाँच: छोटी (<600px), SVG/लोगो/नक्शा/झंडा/चार्ट (जब तक उत्तर ही झंडा/नक्शा न हो), कम रंगों वाले ग्राफ़िक,
    नाम न मिलने वाली फ़ाइलें — सब अस्वीकार। AI vision (gateway) हो तो "क्या यह X है?" से पक्की जाँच।
 5. बनाना: EXIF घुमाव ठीक, वर्ग काट (पोर्ट्रेट में ऊपर का हिस्सा), LANCZOS से 1024px तक *छोटा* (कभी बड़ा नहीं),
    हल्का sharpen। हर नतीजा cache (data/img_cache/v2) में, साथ में .json (कौन-सी फ़ाइल, कहाँ से)।"""
import hashlib, io, json, os, random, re, time, urllib.parse
import requests

NET_TIMEOUT = float(os.environ.get("IMG_NET_TIMEOUT", "10"))
IMG_TIMEOUT = float(os.environ.get("IMG_TIMEOUT", "30"))
MIN_SIDE = int(os.environ.get("IMG_MIN_SIDE", "600"))        # इससे छोटी तस्वीर नहीं (धुंधली होगी)
OUT_SIDE = int(os.environ.get("IMG_OUT_SIDE", "1024"))       # सहेजी जाने वाली वर्ग तस्वीर (Ken Burns के लिए बड़ी)
THUMB = int(os.environ.get("IMG_THUMB", "1280"))         # Wikimedia की मानक thumbnail चौड़ाई (edge-cache, कम 429)
BUDGET = float(os.environ.get("IMG_BUDGET", "60"))       # एक तस्वीर पर अधिकतम सेकंड (फिर AI-चित्र/थीम-चिह्न)
VISION = os.environ.get("IMG_VISION", "1") != "0"
UA = {"User-Agent": "SmartExamSahayak/1.1 (Telegram education bot; github.com/sonukumarbank979858-cloud/smart-exam-sahayak)"}
MCQ = ("mcq", "mcq_q", "mcq_a")

BAD_NAME = re.compile(r"(?<![a-z])(chart|graph|plot|logo|flag|table|diagram|map|signature|icon|seal|emblem|locator|blank|cartoon"
                      r"|clipart|stamp|poster|banner|annotated|labell?ed|coat[_ ]of[_ ]arms)(?![a-z])|\.svg|\.pdf|\.djvu|\.tiff?|\.gif", re.I)
STOP = {"the", "of", "and", "a", "an", "in", "on", "with", "for", "to", "at", "by", "from", "photo", "picture", "image", "view",
        "illustration", "single", "subject", "isolated", "plain", "dark", "navy", "blue", "background", "centered", "india", "indian"}
NUM_WORDS = set("शून्य एक दो तीन चार पाँच पांच छह छः छ सात आठ नौ दस बारह सौ हज़ार हजार लाख करोड़ आधा दोगुना".split())
ABSTRACT = set("सभी उपर्युक्त उपरोक्त दोनों नहीं हाँ हां सत्य असत्य".split())   # पूरे शब्द (शाहजहाँ में 'हाँ' नहीं गिनना)
HI_STOP = set("का की के को में से है हैं था थी थे और या पर कौन कौन-सा कौन-सी कौनसा किस किसे किसने किसको क्या कब कहाँ कहां "
              "कैसे कितने कितना कितनी निम्न निम्नलिखित सबसे अधिक कम होता होती होते गया गई गए किया द्वारा लिए एक यह वह इस उस "
              "भारत भारतीय प्रश्न सही उत्तर बताइए देता देती देते जाता जाती जाते करने करता करती करते वाला वाली वाले बनाता बनाती "
              "बनवाया करवाया नाम स्थल स्थान मुख्य प्रमुख कहलाता कहते लेखक अपनाया बाद ने हुआ हुई हुए जो जिस जिसे".split())


# ---------------- 1. खोज-योजना (प्रश्न + सही उत्तर से) ----------------
def clean_opt(o):
    t = str(o.get("text", "") if isinstance(o, dict) else o)
    t = re.sub(r"^\(?[A-Da-d]\)?[\.\):]?\s+", "", t)
    return re.sub(r"\s*[\(\[].*?[\)\]]", "", t).strip(" .।")


def answer_text(s):
    """स्लाइड का सही उत्तर (हिंदी/English जैसा लिखा)।"""
    k = s.get("kind")
    if k in MCQ:
        L = str(s.get("answer_letter") or "").strip().upper()[:1]
        opts = s.get("options") or []
        i = "ABCD".find(L) if L else -1
        if 0 <= i < len(opts): return clean_opt(opts[i])
        return clean_opt(s.get("answer", "")) if s.get("answer") else ""
    if k == "term": return str(s.get("en") or s.get("hi") or "")
    return str(s.get("answer") or "")


def is_visual(ans):
    """क्या उत्तर की अपनी तस्वीर हो सकती है? संख्या/'दो'/'सभी'/लंबा वाक्य → नहीं (तब विषय की तस्वीर)।"""
    a = str(ans or "").strip()
    if not a or re.search(r"[0-9०-९°%=+×÷/<>]", a): return False
    ws = a.split()
    if any(w in ABSTRACT for w in ws) or "कोई नहीं" in a: return False
    if all(w in NUM_WORDS for w in ws): return False
    return len(ws) <= 6


def hi_keywords(text, n=4):
    ws = [w.strip("?।,.'\"‘’“”()") for w in re.findall(r"[\u0900-\u097F'‘’-]+", str(text or ""))]
    return [w for w in ws if w and w not in HI_STOP and len(w) > 1][:n]


def en_words(text):
    return [w for w in re.sub(r"[^A-Za-z0-9 ]", " ", str(text or "")).lower().split() if w not in STOP and len(w) > 2]


AI_PROMPT = """You choose the picture for a Hindi exam-video slide. Reply with JSON only:
{{"topic": "exact English Wikipedia article title for what the QUESTION is about, must NOT reveal the correct answer",
 "answer": "exact English Wikipedia article title of the CORRECT ANSWER itself (e.g. 'Bengal tiger', 'Shah Jahan', 'Gangotri Glacier')",
 "answer_photo": "a more photographable English phrase for the answer if its article is abstract (e.g. 'Reserve Bank of India headquarters Mumbai'), else same as answer",
 "visual": "photo | flag | map | diagram | none  (none = answer is a number/word/abstract; then the topic picture is used)"}}
Question: {q}
Options: {opts}
Correct answer: {ans}"""


def plan(s, ai=None):
    """लौटाता है {'topic': [..], 'answer': [..], 'visual': str, 'allow': set, 'hi_answer': str, 'hi_topic': [..]}.
    topic/answer = English खोज-नाम (पहला सबसे अच्छा)।"""
    q = s.get("question") or s.get("heading") or ""
    ans = answer_text(s)
    ip = str(s.get("image_prompt") or "")
    p = {"topic": [], "answer": [], "visual": "photo" if is_visual(ans) else "none", "allow": [], "hi_answer": ans,
         "hi_topic": hi_keywords(q), "how": "rules"}
    if s.get("kind") == "term" and s.get("en"):
        p["answer"].append(str(s["en"]))
    if ai is None:
        try:
            import agent
            ai = agent.simple if (agent.GTOKEN or agent.GEMINI or agent.GROQ or agent.OPENROUTER) else False
        except Exception: ai = False
    if ai and (q or ans):
        try:
            raw = ai(AI_PROMPT.format(q=q, opts=" | ".join(clean_opt(o) for o in (s.get("options") or [])), ans=ans), as_json=True)
            import agent
            j = json.loads(agent.extract_json(raw) if isinstance(raw, str) else json.dumps(raw))
            v = str(j.get("visual", "photo")).lower().strip()
            p["visual"] = v if v in ("photo", "flag", "map", "diagram", "none") else "photo"
            for k, dst in (("answer", "answer"), ("answer_photo", "answer"), ("topic", "topic")):
                t = re.sub(r"[^A-Za-z0-9 ,.'()-]", "", str(j.get(k) or "")).strip()[:90]
                if len(t) > 2 and t not in p[dst]: p[dst].append(t)
            p["how"] = "ai"
        except Exception as e:
            print("imgfind plan AI err", str(e)[:120])
    ip = str(s.get("image_prompt") or "")
    if len(re.findall(r"[A-Za-z]", ip)) >= 4:              # स्क्रिप्ट का English image_prompt = विषय का संकेत (उत्तर नहीं)
        t = " ".join(ip.split(",")[0].split()[:6])
        if t not in p["topic"]: p["topic"].append(t)
    if p["visual"] in ("flag", "map", "diagram"): p["allow"].append(p["visual"])
    if s.get("_theme") == "ganit" or re.search(r"(त्रिभुज|वृत्त|कोण|आयत|वर्ग|घन|बेलन|शंकु|ग्राफ|समीकरण|geometry|triangle|circle)", q + ip, re.I):
        if "diagram" not in p["allow"]: p["allow"].append("diagram")   # गणित/ज्यामिति: आरेख ही सही तस्वीर है
        p["topic_allow"] = ["diagram"]                      # (list — स्क्रिप्ट JSON में सहेजी जा सके)
    if p["visual"] == "none": p["answer"] = []
    return p


# ---------------- 2. स्रोत ----------------
import threading
_LOCK, _LAST = threading.Lock(), [0.0]
GAP = float(os.environ.get("IMG_API_GAP", "0.4"))      # Wikimedia पर लगातार तेज़ अनुरोध = 429; हल्का अंतर
_MEMO = {}


def _throttle():
    with _LOCK:
        w = _LAST[0] + GAP - time.time()
        if w > 0: time.sleep(w)
        _LAST[0] = time.time()


class _J:
    def __init__(self, js): self._js = js
    def json(self): return self._js


def _get(url, params=None, timeout=None, tries=4):
    """API GET: 429/टूटा JSON पर थोड़ा रुककर फिर (Wikimedia कभी-कभी सीमा लगाता है)। हमेशा .json() वाला object।"""
    mk = url + json.dumps(params or {}, sort_keys=True, ensure_ascii=False)
    if mk in _MEMO: return _J(_MEMO[mk])
    for k in range(tries):
        try:
            if "wiki" in url: _throttle()
            r = requests.get(url, params=params, timeout=timeout or NET_TIMEOUT, headers=UA)
            if getattr(r, "status_code", 200) == 429:
                ra = str((getattr(r, "headers", {}) or {}).get("retry-after", "") or "")
                if ra.isdigit() and k < tries - 1: time.sleep(min(10, int(ra)))
                raise ValueError("429")
            js = r.json()
            if js: _MEMO[mk] = js
            return _J(js)
        except requests.ConnectionError: raise
        except Exception as e:
            if k == tries - 1: print("imgfind api err", str(e)[:80]); return _J({})
            time.sleep(min(6, 1.5 * (k + 1)))


def _pages(js):
    return sorted(((js or {}).get("query", {}) or {}).get("pages", {}).values() if isinstance((js or {}).get("query"), dict) else [],
                  key=lambda p: p.get("index", 0))


def _title_ok(title, want, need=None):
    """फ़ाइल/पेज के नाम में खोज-नाम के ज़्यादातर मुख्य शब्द हों।"""
    t = re.sub(r"[_\-]", " ", str(title)).lower()
    ws = en_words(want)
    if not ws: return False
    hit = sum(w in t or (len(w) > 5 and w[:-1] in t) for w in ws)
    return hit >= (need or max(1, (len(ws) + 1) // 2))


def _lead(host, page):
    """पेज की मुख्य तस्वीर → उम्मीदवार (url, w, h, नाम) या None।"""
    th, og = page.get("thumbnail") or {}, page.get("original") or {}
    if not th.get("source"): return None
    name = og.get("source", th["source"]).split("/")[-1].split("?")[0]
    w, h = og.get("width") or th.get("width", 0), og.get("height") or th.get("height", 0)
    return {"url": th["source"], "w": th.get("width", w), "h": th.get("height", h), "ow": w, "oh": h,
            "name": urllib.parse.unquote(name), "page": page.get("title", ""), "src": host}


def wiki_lead(title, host="en", ctx=None):
    """Wikipedia लेख (सटीक नाम, redirect सहित) की मुख्य तस्वीर। लेख न मिले/बहुअर्थी हो तो खोज, पर नाम मिलना ज़रूरी।
    लौटाता है (candidate|None, en_title|None)।"""
    api = f"https://{host}.wikipedia.org/w/api.php"
    base = {"action": "query", "format": "json", "redirects": 1, "prop": "pageimages|pageprops|langlinks", "lllang": "en",
            "piprop": "original|thumbnail", "pithumbsize": THUMB, "ppprop": "disambiguation"}
    js = _get(api, dict(base, titles=title)).json()
    pg = [p for p in _pages(js) if "missing" not in p and "disambiguation" not in (p.get("pageprops") or {})]
    if not pg:
        for qq in ([f"{title} {ctx}"] if ctx else []) + [title]:
            js = _get(api, dict(base, generator="search", gsrsearch=qq, gsrlimit=5)).json()
            if host == "en":
                pg = [p for p in _pages(js) if _title_ok(p.get("title", ""), title)
                      and "disambiguation" not in (p.get("pageprops") or {})][:3]
            else:
                core = title.replace("-", " ")
                pg = [p for p in _pages(js) if core in p.get("title", "").replace("-", " ")
                      and "disambiguation" not in (p.get("pageprops") or {})][:1]
            if pg: break
    if not pg: return None, None
    p = pg[0]
    en = p.get("title") if host == "en" else ((p.get("langlinks") or [{}])[0].get("*"))
    c = _lead(host, p)
    if c is not None and len(pg) > 1: c["more"] = [x for x in (_lead(host, q) for q in pg[1:]) if x]   # खोज के अगले मेल खाते लेख
    return c, en


def wikidata_en(label, lang="hi"):
    """हिंदी नाम → Wikidata → English Wikipedia लेख-नाम (हिंदी पेज का English लिंक न हो तब)।"""
    js = _get("https://www.wikidata.org/w/api.php", {"action": "wbsearchentities", "format": "json", "search": label,
                                                     "language": lang, "uselang": lang, "limit": 3, "type": "item"}).json()
    ids = [x.get("id") for x in (js or {}).get("search") or [] if x.get("id")]
    if not ids: return None
    js = _get("https://www.wikidata.org/w/api.php", {"action": "wbgetentities", "format": "json", "ids": "|".join(ids),
                                                     "props": "sitelinks", "sitefilter": "enwiki"}).json()
    ents = (js or {}).get("entities") or {}
    for i in ids:
        t = (((ents.get(i) or {}).get("sitelinks") or {}).get("enwiki") or {}).get("title")
        if t: return t
    return None


def commons(query, want=None, n=12):
    """Commons फ़ाइल-खोज: बड़ी (≥MIN_SIDE) फ़ोटो जिनके नाम में खोज-नाम के शब्द हों।"""
    js = _get("https://commons.wikimedia.org/w/api.php",
              {"action": "query", "format": "json", "generator": "search", "gsrsearch": f"filetype:bitmap {query}",
               "gsrnamespace": 6, "gsrlimit": n, "prop": "imageinfo", "iiprop": "url|size|mime", "iiurlwidth": THUMB}).json()
    out = []
    for pg in _pages(js):
        ii = (pg.get("imageinfo") or [{}])[0]
        if not str(ii.get("mime", "")).startswith(("image/jpeg", "image/png", "image/webp")): continue
        if not _title_ok(pg.get("title", ""), want or query): continue
        out.append({"url": ii.get("thumburl") or ii.get("url"), "w": ii.get("thumbwidth") or ii.get("width", 0),
                    "h": ii.get("thumbheight") or ii.get("height", 0), "ow": ii.get("width", 0), "oh": ii.get("height", 0),
                    "name": pg.get("title", "").replace("File:", ""), "page": pg.get("title", ""), "src": "commons"})
    return out


def openverse(query, want=None):
    js = _get("https://api.openverse.org/v1/images/", {"q": query, "page_size": 10, "mature": "false", "size": "large"}).json()
    out = []
    for r in (js or {}).get("results") or []:
        if not _title_ok(r.get("title", ""), want or query): continue
        out.append({"url": r.get("url"), "w": r.get("width") or 0, "h": r.get("height") or 0, "ow": r.get("width") or 0,
                    "oh": r.get("height") or 0, "name": str(r.get("title", "")), "page": r.get("foreign_landing_url", ""),
                    "src": "openverse"})
    return out


def ai_image(entity, ctx=""):
    """आख़िरी रास्ता: बहुत ख़ास prompt से AI-चित्र (FLUX gateway → pollinations)। bytes या None।"""
    prompt = (f"realistic high resolution photograph of {entity}{', ' + ctx if ctx else ''}, accurate, documentary style, "
              "natural light, sharp focus, no text, no letters, no watermark")
    try:
        import agent
        if agent.GTOKEN:
            url = agent.GATEWAY.rsplit("/chat/completions", 1)[0] + "/images"
            r = requests.post(url, json={"prompt": prompt}, timeout=IMG_TIMEOUT, headers={"Authorization": f"Bearer {agent.GTOKEN}"})
            if r.ok and r.headers.get("content-type", "").startswith("image") and len(r.content) > 5000: return r.content
    except Exception as e: print("imgfind gw err", str(e)[:100])
    try:
        r = requests.get("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt)
                         + f"?width=1024&height=1024&nologo=true&seed={random.randint(1, 99999)}", timeout=IMG_TIMEOUT)
        if r.ok and r.headers.get("content-type", "").startswith("image"): return crop_edges(r.content, 0.07)   # नीचे का watermark हटे
    except Exception: pass
    return None


def crop_edges(b, f=0.07):
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(b)).convert("RGB"); w, h = im.size
        im = im.crop((int(w * f), int(h * f), int(w * (1 - f)), int(h * (1 - f))))
        o = io.BytesIO(); im.save(o, "JPEG", quality=95); return o.getvalue()
    except Exception: return b


# ---------------- 3. जाँच ----------------
def name_ok(c, allow=()):
    """नाम/URL से बेमेल प्रकार (SVG, लोगो, नक्शा, झंडा, चार्ट…) छोड़ो — जब तक उत्तर ही वही न हो (allow)।"""
    s = f"{c.get('name', '')} {c.get('url', '')}"
    m = {x.group(0).lower().replace(" ", "_") for x in BAD_NAME.finditer(s)}
    if not m: return True
    keep = {"flag": {"flag", ".svg"}, "map": {"map", "locator", "blank", ".svg"},
            "diagram": {"diagram", "chart", "graph", ".svg", "plot", "table"}}
    ok = set().union(*[keep.get(a, set()) for a in allow]) if allow else set()
    return m <= ok


def size_ok(c):
    w, h = c.get("w") or 0, c.get("h") or 0
    return not (w and h) or min(w, h) >= MIN_SIDE


def is_graphic(im):
    """कम रंग / ज़्यादातर सफ़ेद = लोगो/क्लिप-आर्ट/आरेख (फ़ोटो नहीं)।"""
    sm = im.convert("RGB").resize((64, 64), 0)          # NEAREST: नमूने, औसत नहीं
    cols = sm.getcolors(4096)
    if cols is None: return False                       # 4096 से ज़्यादा रंग = फ़ोटो
    white = sum(n for n, c in cols if min(c) > 235)
    return len(cols) < 180 or white > 0.55 * 4096


def vision_ok(img_bytes, entity):
    """AI vision (gateway) हो तो: क्या तस्वीर सच में entity दिखाती है? न हो/गड़बड़ हो → None (मतलब: नाम-जाँच ही काफ़ी)।"""
    if not VISION: return None
    try:
        import agent, base64
        if not agent.GTOKEN: return None
        from PIL import Image
        im = Image.open(io.BytesIO(img_bytes)).convert("RGB"); im.thumbnail((512, 512))
        b = io.BytesIO(); im.save(b, "JPEG", quality=80)
        out, _ = agent.chat([{"role": "user", "content": [
            {"type": "text", "text": f"Does this picture clearly show: {entity}? Reply only YES or NO."},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()}}]}],
            vision=True, max_tokens=5)
        t = str(out).strip().upper()
        return True if t.startswith("YES") else False if t.startswith("NO") else None
    except Exception as e:
        print("imgfind vision err", str(e)[:100]); return None


# ---------------- 4. high-res बनाना ----------------
def fit_square(b, out, size=None, min_side=None, allow_graphic=False):
    """bytes → वर्ग JPG (≤ size, कभी upscale नहीं), LANCZOS + हल्का sharpen। ग़लत/छोटी/ग्राफ़िक हो तो None।"""
    from PIL import Image, ImageFilter, ImageOps
    size, min_side = size or OUT_SIDE, MIN_SIDE if min_side is None else min_side
    try:
        im = Image.open(io.BytesIO(b)); im.load(); im = ImageOps.exif_transpose(im)
    except Exception: return None
    if min(im.size) < min_side: return None
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA"); bg = Image.new("RGBA", im.size, (255, 255, 255, 255)); bg.alpha_composite(im); im = bg
    im = im.convert("RGB")
    if not allow_graphic and is_graphic(im): return None
    s = min(im.size)
    x = (im.width - s) // 2
    y = int((im.height - s) * 0.15) if im.height > im.width else (im.height - s) // 2   # पोर्ट्रेट: चेहरा न कटे
    im = im.crop((x, y, x + s, y + s))
    side = min(size, s)
    if s != side:
        im = im.resize((side, side), Image.LANCZOS)
        if s / side > 1.25: im = im.filter(ImageFilter.UnsharpMask(radius=1.1, percent=55, threshold=3))
    im.save(out, "JPEG", quality=92, subsampling=0)
    return out


def thumb_url(url, width=960):
    """upload.wikimedia.org मूल फ़ाइल → उसी का मानक-चौड़ाई thumbnail (edge-cache से, मूल पर 429 आए तब)।"""
    m = re.match(r"https://upload\.wikimedia\.org/wikipedia/(commons|[a-z]+)/([0-9a-f])/([0-9a-f]{2})/([^?]+)", url or "")
    if not m or "/thumb/" in url: return None
    proj, a, ab, name = m.groups()
    return f"https://upload.wikimedia.org/wikipedia/{proj}/thumb/{a}/{ab}/{name}/{width}px-{name}"


def _download(url, tries=4):
    b = _download1(url, tries)
    if b is None and thumb_url(url):
        b = _download1(thumb_url(url), 2)
    return b


def _download1(url, tries=4):
    for k in range(tries):
        if "wiki" in url: _throttle()
        r = requests.get(url, timeout=NET_TIMEOUT * 2, headers=UA)
        if getattr(r, "status_code", 200) in (429, 503) and k < tries - 1:
            ra = str((getattr(r, "headers", {}) or {}).get("retry-after", "") or "")
            time.sleep(min(8, int(ra)) if ra.isdigit() else 2.0 * (k + 1)); continue
        return r.content if r.ok and len(r.content) > 3000 else None


def leaks(c, avoid):
    """प्रश्न-दृश्य में उत्तर न खुले: फ़ाइल/पेज के नाम में उत्तर का English नाम हो तो True।"""
    t = re.sub(r"[_\-]", " ", f"{c.get('name', '')} {c.get('page', '')}").lower()
    return any(w in t for a in (avoid or ()) for w in en_words(a))


def try_cands(cands, out, entity, allow=(), verify=False, log=None, avoid=()):
    """उम्मीदवार एक-एक करके: नाम/आकार/उत्तर-रिसाव जाँच → डाउनलोड → (vision) → fit_square। पहला सही → info dict।
    avoid = उत्तर के नाम (प्रश्न-दृश्य में ये दिखें तो छोड़ो)।"""
    for c in cands:
        if not c or not c.get("url"): continue
        why = None
        if avoid and leaks(c, avoid): why = "leak"
        elif not name_ok(c, allow): why = "type"
        elif not size_ok(c): why = f"small {c.get('w')}x{c.get('h')}"
        if why:
            if log is not None: log.append((c.get("src"), c.get("name"), why))
            continue
        try: b = _download(c["url"])
        except Exception as e: b = None; print("imgfind dl err", str(e)[:80])
        if not b:
            if log is not None: log.append((c.get("src"), c.get("name"), "download"))
            continue
        if verify and vision_ok(b, entity) is False:
            if log is not None: log.append((c.get("src"), c.get("name"), "vision-no"))
            continue
        if avoid and vision_ok(b, avoid[0]) is True:          # AI vision: तस्वीर में उत्तर ही दिख रहा → प्रश्न-दृश्य के लिए नहीं
            if log is not None: log.append((c.get("src"), c.get("name"), "vision-leak"))
            continue
        if fit_square(b, out, allow_graphic=bool(allow)):
            return dict(c, entity=entity, bytes=len(b))
        if log is not None: log.append((c.get("src"), c.get("name"), "small/graphic"))
    return None


ORG = re.compile(r"(?<![a-z])(logo|seal|emblem|coat[_ ]of[_ ]arms)(?![a-z])", re.I)


def search_entity(names, out, allow=(), hi=None, hi_ctx=None, log=None, ai_ok=True, budget=None, avoid=()):
    """English नामों (और हिंदी शब्द) के लिए सबसे अच्छी असली तस्वीर। info dict या None।
    संस्था (लेख की फ़ोटो = लोगो/मुहर) हो तो Commons में '<नाम> headquarters' / 'building' (जैसे RBI → मुख्यालय)।"""
    names = [n for n in names if n]
    end = time.time() + (budget or BUDGET)
    log = log if log is not None else []
    if hi:                                                   # हिंदी उत्तर → हिंदी Wikipedia → English नाम (AI के बिना)
        try:
            hc, en = wiki_lead(hi, "hi", hi_ctx)
            if not en: en = wikidata_en(hi)
            if en and en not in names: names.append(en)
        except Exception as e: hc = None; print("imgfind hi err", str(e)[:80])
    else: hc = None
    for nm in names:
        try:
            c, _ = wiki_lead(nm, "en")
            got = try_cands([c] + ((c or {}).get("more") or []), out, nm, allow, log=log, avoid=avoid)
            if got: return got
        except Exception as e: print("imgfind en err", str(e)[:80])
    for nm in names:
        if time.time() > end: break
        org = any(r[2] == "type" and ORG.search(str(r[1])) for r in log)
        for q in ((f"{nm} headquarters", f"{nm} building", nm) if org else (nm,)):
            if time.time() > end: break
            try:
                got = try_cands(commons(q, want=nm), out, nm, allow, verify=True, log=log, avoid=avoid)
                if got: return got
            except Exception as e: print("imgfind commons err", str(e)[:80])
    if hc:
        got = try_cands([hc], out, hi, allow, log=log, avoid=avoid)
        if got: return got
    for nm in names[:2]:
        if time.time() > end: break
        try:
            got = try_cands(openverse(nm), out, nm, allow, verify=True, log=log, avoid=avoid)
            if got: return got
        except Exception as e: print("imgfind openverse err", str(e)[:80])
    if ai_ok and names:
        b = ai_image(names[0])
        if b and vision_ok(b, names[0]) is not False and fit_square(b, out, min_side=512, allow_graphic=True):
            return {"src": "ai", "entity": names[0], "name": "AI image", "url": "", "page": ""}
    return None


# ---------------- 5. एक स्लाइड, एक दृश्य ----------------
def cache_dir():
    d = os.path.join(os.environ.get("DATA_DIR", "data"), "img_cache", "v2")
    os.makedirs(d, exist_ok=True); return d


def default_view(s):
    return "q" if s.get("kind") in ("mcq", "mcq_q") and answer_text(s) else "a"


def find(s, out, view=None, ai=None, cache=None):
    """s = स्लाइड, view 'q' (प्रश्न: विषय, उत्तर न खुले) या 'a' (उत्तर)। info dict (src, entity, name, page…) या None।"""
    import shutil
    view = view or default_view(s)
    p = s.get("_img_plan") or plan(s, ai)
    s["_img_plan"] = p
    if view == "a" and p["visual"] != "none" and (p["answer"] or p["hi_answer"]):
        names, hi, ctx = p["answer"], (p["hi_answer"] if p["how"] != "ai" else None), " ".join(p["hi_topic"][:2])
        allow = set(p["allow"])
    else:
        names, hi, ctx = p["topic"], (" ".join(p["hi_topic"][:2]) if p["how"] != "ai" else None), None
        allow = set(p.get("topic_allow") or ())
    key = hashlib.md5(json.dumps([names, hi, sorted(allow)], ensure_ascii=False).encode()).hexdigest()[:16]
    cd = cache or cache_dir()
    cp, cj = os.path.join(cd, key + ".jpg"), os.path.join(cd, key + ".json")
    if os.path.exists(cp) and os.path.getsize(cp) > 1000:
        shutil.copy(cp, out)
        try: info = json.load(open(cj))
        except Exception: info = {}
        info["cached"] = True; return info
    if not names and not hi: return None
    log = []
    avoid = ()
    if view == "q" and p["visual"] != "none":
        if not p["answer"] and p["hi_answer"] and "answer_en" not in p:
            try: p["answer_en"] = wikidata_en(p["hi_answer"])
            except Exception: p["answer_en"] = None
        avoid = tuple(x for x in list(p["answer"]) + [p.get("answer_en")] if x)
    info = search_entity(list(names), out, allow, hi=hi, hi_ctx=ctx, log=log, avoid=avoid)
    if not info and view == "a" and p["topic"]:              # उत्तर की तस्वीर न मिले → विषय की
        info = search_entity(list(p["topic"]), out, set(p.get("topic_allow") or ()), log=log)
    if not info: return None
    info = {k: v for k, v in info.items() if k != "bytes"}
    info.update(view=view, rejected=log[:8])
    try: shutil.copy(out, cp); json.dump(info, open(cj, "w"), ensure_ascii=False)
    except Exception: pass
    return info
