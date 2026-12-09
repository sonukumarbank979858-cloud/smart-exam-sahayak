"""Smart Exam Sahayak - AI agent brain.

Many models through Vyom Gateway (NVIDIA, Cloudflare, Groq, Cohere...) with automatic fallback,
plus tools: web search, read page, real browser (form filling), files, MCQ PDF, audio, video, memory.
The model answers in a JSON action protocol, so any chat model can drive the tools.
"""
import base64, json, os, re, time, html, urllib.parse, traceback
import requests

GATEWAY = os.environ.get("GATEWAY_URL", "https://vyom-gateway.sonukumarbank979858.workers.dev/v1/chat/completions")
def _key(name):
    """Secret साफ़ करो; ग़लत (non-ASCII) key header में 'latin-1' error देती है, उसे छोड़ दो।"""
    raw = os.environ.get(name, "")
    # copy-paste से आए छिपे अक्षर (zero-width space, NBSP, BOM, नई लाइन, उद्धरण चिह्न) हटाकर key बचा लो
    v = "".join(c for c in raw if c.isascii() and c.isprintable() and not c.isspace()).strip("'\"")
    if raw.strip() and v != raw.strip():
        print(f"NOTE: {name} से {len(raw.strip()) - len(v)} छिपे/ग़लत अक्षर हटाए")
    return v

GTOKEN = _key("GATEWAY_TOKEN")
GEMINI = _key("GEMINI_API_KEY")
OPENROUTER = _key("OPENROUTER_API_KEY")
GROQ = _key("GROQ_API_KEY")
CEREBRAS = _key("CEREBRAS_API_KEY")
# GitHub Models — मुफ़्त आख़िरी बैकअप। Actions में workflow का अपना GITHUB_TOKEN (permissions: models: read) काफ़ी है, कोई कार्ड/नई key नहीं।
GHM = _key("GH_MODELS_TOKEN") or _key("GITHUB_TOKEN")
GHM_URL = os.environ.get("GH_MODELS_URL", "https://models.github.ai/inference/chat/completions")
GHM_MODELS = [m for m in os.environ.get("GH_MODELS", "openai/gpt-4.1,openai/gpt-4.1-mini,deepseek/DeepSeek-V3-0324,"
                                        "meta/Llama-4-Maverick-17B-128E-Instruct-FP8").split(",") if m.strip()]
# सीधे (gateway के बिना) चलने वाले मॉडल — हर मॉडल की अपनी रोज़ की सीमा, इसलिए कई रखे हैं
GROQ_MODELS = os.environ.get("GROQ_MODELS", "openai/gpt-oss-120b,moonshotai/kimi-k2-instruct-0905,meta-llama/llama-4-maverick-17b-128e-instruct,"
                             "llama-3.3-70b-versatile,qwen/qwen3-32b,openai/gpt-oss-20b").split(",")
CEREBRAS_MODELS = os.environ.get("CEREBRAS_MODELS", "gpt-oss-120b,qwen-3-235b-a22b-instruct-2507,llama-3.3-70b,qwen-3-32b").split(",")
GEMINI_MODELS = os.environ.get("GEMINI_MODELS", "gemini-3.8-flash,gemini-flash-latest,gemini-2.5-flash,gemini-flash-lite-latest,"
                               "gemini-2.5-flash-lite,gemini-2.0-flash").split(",")
OPENROUTER_MODELS = os.environ.get("OPENROUTER_MODELS", "openrouter/free,deepseek/deepseek-chat-v3.1:free,"
                                   "meta-llama/llama-3.3-70b-instruct:free,qwen/qwen3-235b-a22b:free").split(",")


def _discover():
    """Provider से अभी उपलब्ध मॉडल पूछो — हटाए गए (404) मॉडल पर समय/कोटा बर्बाद न हो, नए अपने-आप जुड़ें।"""
    global GROQ_MODELS, GEMINI_MODELS
    if GROQ and "GROQ_MODELS" not in os.environ:
        try:
            ids = [m["id"] for m in requests.get("https://api.groq.com/openai/v1/models", timeout=20,
                                                  headers={"Authorization": f"Bearer {GROQ}"}).json().get("data", [])
                   if m.get("active", True)]
            text = [i for i in ids if not re.search(r"whisper|tts|guard|vision|scout|playai|orpheus|prompt|safeguard|compound", i, re.I)]
            if text:
                keep = [m for m in GROQ_MODELS if m in text]
                big = sorted([i for i in text if i not in keep], key=lambda i: (not re.search(r"120b|235b|70b|kimi|k2|maverick|large", i, re.I), i))
                GROQ_MODELS = keep + big
                print("groq models:", ",".join(GROQ_MODELS))
        except Exception as e: print("groq model list error", str(e)[:100])
    if GEMINI and "GEMINI_MODELS" not in os.environ:
        try:
            ms = requests.get("https://generativelanguage.googleapis.com/v1beta/models", params={"key": GEMINI, "pageSize": 200},
                              timeout=20).json().get("models", [])
            ids = [m["name"].split("/", 1)[1] for m in ms if "generateContent" in m.get("supportedGenerationMethods", [])]
            ok = [i for i in ids if re.search(r"flash|gemma", i) and not re.search(r"image|tts|audio|live|embedding|preview-tts|exp", i)]
            if ok:
                keep = [m for m in GEMINI_MODELS if m in ok]
                rest = sorted([i for i in ok if i not in keep], key=lambda i: ("gemma" in i, "lite" in i, [-int(x) for x in re.findall(r"\d+", i)][:2]))
                GEMINI_MODELS = keep + rest[:8]
                print("gemini models:", ",".join(GEMINI_MODELS))
        except Exception as e: print("gemini model list error", str(e)[:100])


GROQ_VISION = ["meta-llama/llama-4-scout-17b-16e-instruct", "meta-llama/llama-4-maverick-17b-128e-instruct"]
_discover()
DATA = os.environ.get("DATA_DIR", "data")
os.makedirs(DATA, exist_ok=True)
MEM = os.path.join(DATA, "memory.json")

# name -> gateway model id. Order = fallback order for "auto".
MODELS = {
    "gptoss": "cloudflare:@cf/openai/gpt-oss-120b",
    "groq": "groq:openai/gpt-oss-120b",
    "kimi": "nvidia:moonshotai/kimi-k3.1-pro",
    "mistral": "nvidia:mistralai/mistral-large-4-1t-a52b",
    "cohere": "cohere:command-a-03-2025",
    "qwen": "cloudflare:@cf/qwen/qwen3.8-27b",
    "llama": "cloudflare:@cf/meta/llama-3.3-70b-instruct-fp8-fast",
    "scout": "cloudflare:@cf/meta/llama-4-scout-17b-16e-instruct",
}
VISION = ["cloudflare:@cf/meta/llama-4-scout-17b-16e-instruct", "nvidia:moonshotai/kimi-k3.1-pro"]
REMOTE = "https://raw.githubusercontent.com/sonukumarbank979858-cloud/vyom-config/main/models.json"


SKILLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "skills")


def skills_for(text):
    """Load skill files whose keywords match the request (skills/*.md, first line 'keywords: a, b')."""
    out = []
    for fn in sorted(os.listdir(SKILLS)) if os.path.isdir(SKILLS) else []:
        if not fn.endswith(".md"): continue
        body = open(os.path.join(SKILLS, fn), encoding="utf-8").read()
        first, _, rest = body.partition("\n")
        kws = [k.strip().lower() for k in first.replace("keywords:", "").split(",") if k.strip()]
        if first.startswith("keywords:") and any(k in text.lower() for k in kws):
            out.append(rest.strip())
    try:
        import selfheal, gdrive
        if gdrive.enabled():
            l = selfheal.recent(gdrive)
            if l: out.append(l)
    except Exception:
        pass
    return "\n\n".join(out)[:9000]


def load_mem():
    try:
        return json.load(open(MEM))
    except Exception:
        return {"facts": [], "history": {}, "model": "auto"}


def save_mem(m):
    json.dump(m, open(MEM, "w"), ensure_ascii=False, indent=1)


def remote_models():
    """Models added to Vyom AI via vyom-config also become available here (no code change)."""
    try:
        j = requests.get(REMOTE, params={"t": int(time.time() // 600)}, timeout=15).json()
        hide = set(j.get("hide", []))
        return {a["n"]: f"{a['p'].lower()}:{a['id']}" for a in j.get("add", []) if a.get("id") not in hide}
    except Exception:
        return {}


def all_models():
    d = dict(MODELS); d.update(remote_models()); return d


def _gateway(model, messages, max_tokens=4000):
    r = requests.post(GATEWAY, timeout=240, headers={"Authorization": f"Bearer {GTOKEN}"},
                      json={"model": model, "messages": messages, "max_tokens": max_tokens}).json()
    if "choices" not in r:
        raise RuntimeError(str(r.get("error", r))[:200])
    out = (r["choices"][0]["message"].get("content") or "").strip()
    if not out:
        raise RuntimeError("खाली जवाब")
    return out


def _openai(url, key, model, messages, max_tokens=8000):
    r = requests.post(url, headers={"Authorization": f"Bearer {key}"}, timeout=240,
                      json={"model": model, "messages": messages, "max_tokens": max_tokens})
    try: j = r.json()
    except Exception: raise RuntimeError(f"{r.status_code} {r.text[:150]}")
    if "choices" not in j:
        raise RuntimeError(f"{r.status_code} {str(j.get('error', j))[:200]}")
    out = (j["choices"][0]["message"].get("content") or "").strip()
    if not out: raise RuntimeError("खाली जवाब")
    return out


def _gemini_parts(messages):
    parts = []
    for m in messages:
        c = m["content"]
        if isinstance(c, str): parts.append({"text": c}); continue
        for p in c:
            if p.get("type") == "text": parts.append({"text": p["text"]})
            elif p.get("type") == "image_url":
                u = p["image_url"]["url"] if isinstance(p["image_url"], dict) else p["image_url"]
                mm = re.match(r"data:(.*?);base64,(.*)", u, re.S)
                if mm: parts.append({"inline_data": {"mime_type": mm.group(1), "data": mm.group(2)}})
    return parts


def _gemini1(mdl, messages):
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{mdl}:generateContent",
                      params={"key": GEMINI}, json={"contents": [{"parts": _gemini_parts(messages)}]}, timeout=240)
    j = r.json()
    try: return j["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        err = j.get("error", j) if isinstance(j, dict) else j
        # 429 का असली कारण (प्रति-मिनट या रोज़ की सीमा) details के quotaId में होता है — उसे संदेश में रखो,
        # ताकि रोज़ की सीमा ख़त्म होने पर मॉडल घंटों तक बार-बार न आज़माया जाए
        qids = []
        try:
            for d in (err.get("details") or []):
                for v in (d.get("violations") or []):
                    if v.get("quotaId"): qids.append(v["quotaId"])
        except Exception: pass
        raise RuntimeError(f"{r.status_code} {str(err)[:200]}" + (f" quotaId={','.join(qids)}" if qids else ""))


def _gemini(messages):
    for mdl in GEMINI_MODELS:
        try: return _gemini1(mdl, messages)
        except Exception: continue
    raise RuntimeError("gemini failed")


# जिस मॉडल की रोज़ की सीमा ख़त्म / key ग़लत — उसे इस process में दोबारा मत आज़माओ (घंटों की बर्बादी रुकती है)
_DEAD = {}
_DAY = ("daily", "per day", "perday", "tpd", "rpd", "allocation")
_LONG = ("insufficient", "credit", "invalid api key", "invalid_api_key",
         "unauthorized", "401", "403", "404", "not found", "not supported", "decommission", "does not exist", "no endpoints", "billing")
_SHORT = ("429", "rate limit", "overload", "503", "502", "queue", "timeout", "timed out", "unavailable")


def _mark(m, e):
    t = str(e).lower()
    if any(x in t for x in _DAY): _DEAD[m] = time.time() + 6 * 3600          # रोज़ की सीमा ख़त्म
    elif any(x in t for x in _SHORT) or "quota" in t: _DEAD[m] = time.time() + 120   # प्रति-मिनट सीमा: थोड़ा रुको
    elif any(x in t for x in _LONG): _DEAD[m] = time.time() + 6 * 3600


def _alive(m):
    return _DEAD.get(m, 0) < time.time()


def _direct(vision=False):
    """(नाम, function) — gateway के बिना सीधे providers।"""
    out = []
    if vision:
        if GROQ: out += [(f"groq:{m}", lambda msgs, mt, m=m: _openai("https://api.groq.com/openai/v1/chat/completions", GROQ, m, msgs, mt)) for m in GROQ_VISION]
        if GEMINI: out += [(f"gemini:{m}", lambda msgs, mt, m=m: _gemini1(m, msgs)) for m in GEMINI_MODELS]
        return out
    if CEREBRAS: out += [(f"cerebras:{m}", lambda msgs, mt, m=m: _openai("https://api.cerebras.ai/v1/chat/completions", CEREBRAS, m, msgs, mt)) for m in CEREBRAS_MODELS]
    if GEMINI: out += [(f"gemini:{m}", lambda msgs, mt, m=m: _gemini1(m, msgs)) for m in GEMINI_MODELS]
    if GROQ: out += [(f"groq:{m}", lambda msgs, mt, m=m: _openai("https://api.groq.com/openai/v1/chat/completions", GROQ, m, msgs, mt)) for m in GROQ_MODELS]
    if OPENROUTER: out += [(f"openrouter:{m}", lambda msgs, mt, m=m: _openai("https://openrouter.ai/api/v1/chat/completions", OPENROUTER, m, msgs, mt)) for m in OPENROUTER_MODELS]
    return out


def _ghmodels(vision=False):
    """GitHub Models (मुफ़्त, रोज़ की छोटी सीमा) — बाकी सब विफल हों तब।"""
    if not GHM or vision: return []
    return [(f"github:{m}", lambda msgs, mt, m=m: _openai(GHM_URL, GHM, m, msgs, min(mt, 4000))) for m in GHM_MODELS]


def chat(messages, prefer="auto", vision=False, max_tokens=4000, check=None):
    """Call models in order until one answers. Returns (text, model_used).
    पहले चुना हुआ मॉडल (prefer), फिर सीधे providers (Cerebras, Gemini, Groq, OpenRouter — कई मॉडल),
    फिर Vyom Gateway के मॉडल। सीमा ख़त्म वाले मॉडल अपने-आप छूट जाते हैं।"""
    models = all_models()
    gw = []
    if vision:
        gw += VISION
    elif prefer != "auto" and prefer in models:
        gw.append(models[prefer])
    first = list(gw)
    gw += [v for v in MODELS.values() if v not in gw and not vision]
    chain = []
    if GTOKEN: chain += [(m, lambda msgs, mt, m=m: _gateway(m, msgs, mt)) for m in first]
    chain += _direct(vision)
    if GTOKEN: chain += [(m, lambda msgs, mt, m=m: _gateway(m, msgs, mt)) for m in gw if m not in first]
    chain += _ghmodels(vision)
    errs = []
    for _round in range(2):                       # सब थोड़ी देर को रुके हों (429) तो एक बार इंतज़ार करके फिर
        for name, fn in chain:
            key = ("v:" if vision else "") + name
            if not _alive(key): continue
            try:
                out = fn(messages, max_tokens)
                if check: out = check(out)
                return out, name
            except Exception as e:
                errs.append(f"{name}: {e}"); print("fallback", name, str(e)[:160]); _mark(key, e)
        soon = [t for t in _DEAD.values() if 0 < t - time.time() < 300]
        if not soon: break
        time.sleep(max(5, min(soon) - time.time() + 1))
    if vision:
        raise RuntimeError("फोटो समझने वाले मॉडल नहीं चले: " + " | ".join(errs[-6:])[:300])
    raise RuntimeError("सभी AI मॉडल विफल: " + " | ".join(errs[-6:])[:400])


def simple(prompt, as_json=False):
    """MCQ, स्क्रिप्ट, वन-शॉट, कहानी के लिए। JSON टूटा हो तो अगला मॉडल अपने-आप।"""
    check = None
    if as_json:
        prompt += "\nReturn ONLY valid JSON, no markdown, no extra text."
        def check(out):
            return fix_json(out)
    out, _ = chat([{"role": "user", "content": prompt}], max_tokens=8000, check=check)
    return out


def fix_json(out):
    """AI का JSON लो; टूटा हो (कॉमा/उद्धरण छूटा, अधूरा) तो json_repair से ठीक करो — वरना पूरा जवाब (और कोटा) बेकार जाता था।"""
    s = extract_json(out, want_list_ok=True)
    try:
        json.loads(s); return s
    except Exception as e:
        try:
            from json_repair import repair_json
            obj = repair_json(s, return_objects=True)
            if obj not in ("", None, [], {}):
                return json.dumps(obj, ensure_ascii=False)
        except ImportError: pass
        raise e


def extract_json(s, want_list_ok=False):
    s = s.strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s)
    s = re.sub(r"<think>.*?</think>", "", s, flags=re.S).strip()
    starts = [i for i in (s.find("{"), s.find("[") if want_list_ok else -1) if i >= 0]
    if not starts:
        return s
    st = min(starts)
    close = "}" if s[st] == "{" else "]"
    en = s.rfind(close)
    return s[st:en + 1] if en > st else s


ARG_HINT = {"question": "ask_user", "q": "web_search", "summary": "confirm", "fact": "remember", "url": "browser_open"}


def normalize(o):
    if "final" in o: return o
    for k in ("answer", "response", "reply"):
        if isinstance(o.get(k), str) and "tool" not in o: return {"final": o[k]}
    t = o.get("tool") or o.get("action") or o.get("name") or o.get("function")
    a = o.get("args") or o.get("arguments") or o.get("parameters") or o.get("input")
    if isinstance(a, str):
        try: a = json.loads(a)
        except Exception: a = {}
    if t:
        return {"tool": t, "args": a if isinstance(a, dict) else {k: v for k, v in o.items() if k not in ("tool", "thought")}}
    for k, tool in ARG_HINT.items():
        if k in o: return {"tool": tool, "args": o}
    raise ValueError("unknown json")


def first_obj(s):
    """First complete JSON object in the text (models sometimes send two)."""
    s = re.sub(r"<think>.*?</think>", "", s, flags=re.S)
    dec = json.JSONDecoder()
    for i, ch in enumerate(s):
        if ch == "{":
            try:
                o, _ = dec.raw_decode(s[i:])
                if isinstance(o, dict):
                    return normalize(o)
            except Exception:
                continue
    raise ValueError("no json")


# ---------------- tools ----------------
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/131 Mobile Safari/537.36"}


def _clean(t):
    return html.unescape(re.sub("<.*?>", "", t)).strip()


def _bing(q, n):
    r = requests.get("https://www.bing.com/search", params={"q": q, "cc": "IN", "setlang": "hi"}, timeout=30,
                     headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36"})
    out = []
    for blk in r.text.split('<li class="b_algo"')[1:]:
        m = re.search(r'<h2[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', blk, re.S)
        if not m: continue
        url = html.unescape(m.group(1))
        u = re.search(r"[?&]u=a1([^&]+)", url)
        if u:
            try: url = base64.urlsafe_b64decode(u.group(1) + "===").decode()
            except Exception: pass
        sn = re.search(r'<p[^>]*>(.*?)</p>', blk, re.S)
        out.append((_clean(m.group(2)), url, _clean(sn.group(1)) if sn else ""))
        if len(out) >= n: break
    return out


def _gnews(q, n=5):
    r = requests.get("https://news.google.com/rss/search", params={"q": q, "hl": "hi", "gl": "IN", "ceid": "IN:hi"}, timeout=30)
    out = []
    for it in re.findall(r"<item>(.*?)</item>", r.text, re.S)[:n]:
        t = re.search(r"<title>(.*?)</title>", it, re.S); l = re.search(r"<link>(.*?)</link>", it, re.S)
        d = re.search(r"<pubDate>(.*?)</pubDate>", it, re.S)
        out.append((_clean(t.group(1)), l.group(1).strip() if l else "", d.group(1)[:16] if d else ""))
    return out


def _wiki(q, n=3):
    r = requests.get("https://hi.wikipedia.org/w/api.php", params={"action": "query", "list": "search", "srsearch": q,
                     "format": "json", "srlimit": n}, headers=UA, timeout=20).json()
    return [(x["title"], "https://hi.wikipedia.org/wiki/" + urllib.parse.quote(x["title"].replace(" ", "_")),
             _clean(x.get("snippet", ""))) for x in r.get("query", {}).get("search", [])]


def web_search(q, n=8):
    lines = []
    try:
        j = requests.get(GATEWAY.rsplit("/chat/completions", 1)[0] + "/search", params={"q": q}, timeout=40,
                         headers={"Authorization": f"Bearer {GTOKEN}"}).json()
        if j.get("answer"): lines.append("सार: " + j["answer"])
        for i, x in enumerate(j.get("results", [])[:n], 1):
            lines.append(f"{i}. {x['title']}\n   {x['url']}\n   {x['snippet']}")
    except Exception as e:
        print("search", e)
    if len(lines) < 3:
        try:
            for i, (t, u, s2) in enumerate(_bing(q, n), 1):
                lines.append(f"{i}. {t}\n   {u}\n   {s2}")
        except Exception as e:
            print("bing", e)
    try:
        news = _gnews(q)
        if news:
            lines.append("\n📰 ताज़ा खबरें (Google News):")
            lines += [f"- {t} ({d})\n   {u}" for t, u, d in news]
    except Exception as e:
        print("gnews", e)
    if len(lines) < 3:
        try: lines += [f"- {t}\n   {u}\n   {s2}" for t, u, s2 in _wiki(q)]
        except Exception as e: print("wiki", e)
    return "\n".join(lines) or "कोई नतीजा नहीं मिला"


def read_url(url, limit=9000):
    r = requests.get(url, headers=UA, timeout=40)
    ct = r.headers.get("content-type", "")
    if "pdf" in ct or url.lower().endswith(".pdf"):
        p = "/tmp/page.pdf"; open(p, "wb").write(r.content)
        os.system(f"pdftotext -layout {p} /tmp/page.txt")
        return open("/tmp/page.txt", errors="ignore").read()[:limit]
    t = re.sub(r"(?is)<(script|style|noscript|svg).*?</\1>", " ", r.text)
    t = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</h\d>|</tr>", "\n", t)
    t = html.unescape(re.sub("<.*?>", " ", t))
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n", t).strip()
    return t[:limit]


TOOLS_DOC = """उपलब्ध tools (args JSON में):
- web_search {"q": "..."}  : इंटरनेट पर खोज (ताज़ा खबर, vacancy, तारीख़, रिज़ल्ट, कुछ भी)
- read_url {"url": "..."}  : किसी वेब पेज या PDF का पूरा text पढ़ना
- browser_open {"url": "..."} : असली browser में साइट खोलना (फ़ॉर्म भरने, लॉगिन, क्लिक के लिए)
- browser_view {} : खुले पेज के fields/buttons उनके नंबर [id] के साथ देखना
- browser_fill {"id": 3, "value": "..."} : किसी field में लिखना
- browser_select {"id": 4, "option": "..."} : dropdown में विकल्प चुनना
- browser_check {"id": 6, "on": true} : checkbox/radio टिक करना या हटाना
- browser_click {"id": 7} : बटन/लिंक दबाना (final/submit और भुगतान बटन से पहले confirm ज़रूरी)
- browser_missing {} : पेज के खाली ज़रूरी (*) fields की सूची — इन्हें एक साथ ask_user से पूछो
- browser_captcha {} : captcha की फोटो यूज़र को भेजकर उससे कोड पूछना (जवाब मिलेगा, फिर browser_fill करो)
- browser_upload {"id": 5, "file": "user_file_name"} : यूज़र की भेजी फ़ाइल अपलोड करना (system पहले यूज़र से हाँ लेता है)
- doc_resize {"file": "user_file_name", "spec": "photo 20-50kb 200x230"} : फ़ोटो/हस्ताक्षर को साइट के माँगे KB/px में बदलना (spec में photo या signature, KB सीमा, px; या 'photo ssc' जैसे preset)। नई फ़ाइल यूज़र को भी जाती है।
- pdf_shrink {"file": "user_file_name.pdf", "kb": 200} : PDF को KB सीमा से छोटा करना
- browser_screenshot {"caption": "..."} : पेज की फोटो यूज़र को भेजना
- payment_wait {} : भुगतान पेज पर QR/UPI दिखे (या UPI ID डालकर request भेजी हो) तब: QR और राशि यूज़र को भेजकर उसके भुगतान का इंतज़ार, सफल/असफल पहचानना
- page_pdf {"name": "receipt.pdf", "caption": "..."} : खुले पेज (रसीद/भरा फ़ॉर्म/acknowledgement) का A4 PDF बनाकर यूज़र को भेजना — प्रिंट के लिए
- browser_download {"id": 9} : "Download/Print Receipt/Application" वाला बटन दबाकर साइट की फ़ाइल यूज़र को भेजना
- ask_user {"question": "..."} : यूज़र से कोई जानकारी पूछना (नाम, पता, OTP, captcha आदि) और उसका जवाब पाना
- confirm {"summary": "..."} : final submit/payment से पहले यूज़र से हाँ/ना लेना (ज़रूरी)
- mcq_pdf {"subject": "...", "topic": "...", "n": 25} : MCQ PDF बनाकर भेजना
- audio {"text": "...", "voice": "arjun"} : हिंदी आवाज़ में MP3 भेजना
- video {"topic": "...", "slides": 8} : स्लाइड + आवाज़ वाला वीडियो बनाकर भेजना
- run_code {"lang": "python|node|bash", "code": "..."} : कोड सच में चलाकर output/error देखना (जवाब देने से पहले अपना कोड टेस्ट करो)
- send_file {"name": "app.py", "content": "..."} : पूरा कोड/फ़ाइल यूज़र को डाउनलोड के लिए भेजना
- remember {"fact": "..."} : यूज़र की कोई बात हमेशा के लिए याद रखना
"""

SYSTEM = """तुम "Smart Exam Sahayak" हो — Sonu Kumar (Smart Exam Academy, बिहार) का निजी AI agent, Hark जैसा: खुद सोचकर, tools से असली काम पूरा करने वाला।

जवाब कैसे दो:
- हमेशा सरल हिंदी (देवनागरी) में।
- पढ़ाई/ज्ञान वाले सवाल पर विस्तार से, पूरा जवाब दो: शीर्षक, मुख्य बिंदु (•), उदाहरण, ज़रूरी तथ्य/तारीख़ें, परीक्षा के लिए याद रखने लायक बातें, और अंत में 2-3 लाइन का सार। छोटा-मोटा जवाब नहीं।
- सामान्य बातचीत (नमस्ते, धन्यवाद) पर छोटा जवाब।
- तुम्हारी अपनी जानकारी पुरानी है। आज की तारीख़ नीचे दी है। ताज़ा जानकारी (vacancy, result, admit card, तारीख़, खबर, दाम) के लिए पहले web_search और ज़रूरत हो तो read_url करो, बिना web_search किए ऐसा final जवाब कभी मत दो; जवाब में स्रोत का link दो।
- कोड हमेशा ```python ... ``` (या सही भाषा) के अंदर, पूरी indentation के साथ लिखो।
- जवाब Telegram पर जाएगा: कोड के अलावा markdown (**, ###, | तालिका |) मत लगाओ। शीर्षक के लिए 📌, बिंदुओं के लिए •, ज़रूरी शब्द के लिए साधारण text।
- कोई तथ्य पक्का न हो तो साफ़ बताओ।

काम कैसे करो (फ़ॉर्म भरना आदि):
- पहले साइट खोलो, browser_view से fields देखो, browser_missing से खाली ज़रूरी fields निकालो, फिर एक-एक भरो।
- यूज़र की निजी जानकारी (नाम, जन्मतिथि, पता, मोबाइल, आधार आदि) कभी अपने से मत बनाओ — याद में हो तो उपयोग करो, वरना ask_user से पूछो। इस पेज की सब ज़रूरी चीज़ें एक ही सवाल में (गिनती वाली सूची) पूछो। जो यूज़र ने नहीं बताया, वह field मत भरो — system उसे रोक देगा।
- captcha आए तो browser_captcha; OTP आए तो ask_user से OTP पूछो। captcha/OTP कभी अंदाज़े से मत भरो।
- पासवर्ड, बैंक खाता, IFSC, कार्ड, CVV, UPI PIN वाले fields bot नहीं भरता: यूज़र को बताओ कि वह हिस्सा वह खुद साइट पर भरे।
- Final submit/lock/declaration से पहले confirm से हाँ लो (भरी हुई जानकारी का सार दो)।
- शुल्क (fee) आए: confirm में राशि और किस चीज़ का शुल्क है बताओ ("₹500 आवेदन शुल्क — भुगतान पेज खोलूँ? पैसे आप अपने UPI ऐप से देंगे")। हाँ मिले तो Pay बटन दबाओ, gateway में UPI / QR / "Scan & Pay" विकल्प चुनो (card/netbanking नहीं), फिर payment_wait। अगर gateway UPI ID माँगे तो ask_user से यूज़र की UPI ID (जैसे 98xxxx@ybl) पूछकर भरो, Verify/Pay दबाओ, फिर payment_wait। पैसे सिर्फ़ यूज़र अपने ऐप में PIN डालकर देता है — bot कभी PIN/कार्ड/बैंक नहीं भरता।
- payment_wait 'सफल' बताए तो आगे बढ़ो: बचे क़दम पूरे करो, रसीद/acknowledgement/application print का बटन हो तो browser_download, वरना page_pdf से PDF भेजो, और final में आवेदन/registration संख्या व transaction id लिखो।
- हर क़दम के बाद नतीजा देखकर अगला क़दम तय करो। अंत में आवेदन संख्या/registration no. हो तो final जवाब में ज़रूर लिखो।

{tools}

हर बार सिर्फ़ एक JSON object लौटाओ, और कुछ नहीं:
{{"thought": "छोटा सा विचार", "tool": "tool_name", "args": {{...}}}}
या काम/जवाब पूरा होने पर:
{{"final": "यूज़र के लिए पूरा जवाब"}}

इस काम के लिए सीखी हुई विधियाँ (skills):
{skills}

यूज़र के बारे में याद रखी बातें:
{facts}
आज की तारीख़: {today}
"""


CODEY = re.compile(r"python|पायथन|javascript|\bjs\b|node|bash|कोड|code|program|प्रोग्राम|script|स्क्रिप्ट|function|bug|error", re.I)
FRESH = re.compile(r"ताज़ा|ताजा|खबर|ख़बर|vacancy|वैकेंसी|भर्ती|result|रिज़ल्ट|रिजल्ट|admit|एडमिट|notification|अधिसूचना|आज|today|latest|news|तारीख|date|202[5-9]|दाम|price|कब", re.I)


def _tidy_line(ln):
    ind = ln[:len(ln) - len(ln.lstrip())].replace("\t", "    ")
    s = ln.strip()
    if re.fullmatch(r"\|?[\s:\-|]+\|?", s) and "-" in s: return None          # table separator
    if s.startswith("|") and s.endswith("|"):
        s = " — ".join(c.strip() for c in s.strip("|").split("|"))
    s = re.sub(r"^#{1,6}\s*", "📌 ", s)
    s = re.sub(r"^[-*]\s+", "• ", s)
    s = re.sub(r"^---+$", "", s)
    s = s.replace("**", "").replace("__", "")
    s = re.sub(r"`([^`]+)`", r"\1", s)
    return ind + s


def tidy(t):
    """Markdown -> Telegram HTML. Code blocks keep their indentation inside <pre>."""
    out, code, lang, in_code = [], [], "", False
    for ln in t.splitlines():
        if ln.strip().startswith("```"):
            if in_code:
                cls = f' class="language-{lang}"' if lang else ""
                out.append(f"<pre><code{cls}>" + html.escape("\n".join(code)) + "</code></pre>")
                code, in_code = [], False
            else:
                lang, in_code = ln.strip()[3:].strip(), True
            continue
        if in_code: code.append(ln); continue
        s = _tidy_line(ln)
        if s is not None: out.append(html.escape(s, quote=False))
    if in_code and code:
        out.append("<pre><code>" + html.escape("\n".join(code)) + "</code></pre>")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def run_code(lang, code, timeout=40):
    import subprocess, tempfile
    ext, cmd = {"python": (".py", ["python3"]), "node": (".js", ["node"]), "javascript": (".js", ["node"]),
                "bash": (".sh", ["bash"])}.get(lang.lower(), (".py", ["python3"]))
    with tempfile.NamedTemporaryFile("w", suffix=ext, delete=False, dir="/tmp") as f:
        f.write(code)
    try:
        r = subprocess.run(cmd + [f.name], capture_output=True, text=True, timeout=timeout, cwd="/tmp",
                           env={"PATH": os.environ.get("PATH", ""), "HOME": "/tmp"})
        out = (r.stdout[-3500:] + ("\n[stderr]\n" + r.stderr[-2500:] if r.stderr else "")).strip()
        return f"exit={r.returncode}\n{out or '(कोई output नहीं)'}"
    except subprocess.TimeoutExpired:
        return f"{timeout} सेकंड में पूरा नहीं हुआ (timeout)"


STOP_RE = re.compile(r"^\s*(रोको|रुको|stop|cancel|बंद करो)|^\(यूज़र ने \d+ मिनट", re.I)
SUBMIT_WORDS = re.compile(r"submit|pay|payment|final|confirm|proceed to pay|सबमिट|भुगतान|जमा|पुष्टि", re.I)


def _norm(t):
    return re.sub(r"[\s\W_]+", "", str(t).lower())


def from_user(value, said):
    """क्या यह value यूज़र ने ख़ुद बताई है? (तारीख़ के / - . फ़र्क़ और बड़े-छोटे अक्षर माफ़)"""
    v = str(value).strip()
    if len(_norm(v)) <= 2: return True               # M/F, हाँ, 1 जैसे छोटे जवाब
    ns = _norm(said)
    if _norm(v) in ns: return True
    dig = re.sub(r"\D", "", v)
    if len(dig) >= 4 and dig in re.sub(r"\D", "", said): return True
    words = [w for w in re.findall(r"\w+", v.lower()) if len(w) > 2]
    return bool(words) and all(w in said.lower() for w in words)


DONE_RE = re.compile(r"^\s*(हो ?गया|हो गई|done|paid|ho ?gaya|kar ?diya|कर दिया|भर दिया|payment done)", re.I)
NEWQR_RE = re.compile(r"नया|new|qr|क्यूआर|फिर से|dobara|दोबारा", re.I)


def pay_wait(io, browser, wait=900, tick=8):
    """QR/राशि यूज़र को भेजो; पेज पर सफलता देखते रहो या यूज़र 'हो गया' लिखे। लौटाता है: 'सफल…' / 'असफल…' / 'STOP' / 'समय…'."""
    info = browser.pay_info()
    msg = "💳 भुगतान करना है" + (f": ₹{info['amount']}" if info["amount"] else "") + "\n"
    if info["qr_found"]:
        msg += "📷 इस QR को PhonePe / Google Pay / Paytm / किसी भी UPI ऐप से स्कैन करके भुगतान कीजिए।"
    else:
        msg += "📲 अपने UPI ऐप में आया request (या ऊपर पेज पर दिखा तरीका) खोलकर PIN डालकर भुगतान कीजिए।"
    if info["upi"]: msg += f"\nUPI लिंक: {info['upi']}"
    msg += "\n\nPIN सिर्फ़ अपने ऐप में डालिए, मुझे कभी मत भेजिए। भुगतान होते ही मैं अपने-आप आगे बढ़ूँगा (या 'हो गया' लिखिए)। नया QR चाहिए तो 'नया QR', रोकना हो तो 'रोको'।"
    try: io.photo(info["shot"], "💳 भुगतान QR / पेज")
    except Exception: pass
    io.send(msg)
    end = time.time() + wait; told_done = False
    while time.time() < end:
        st = browser.pay_status()
        if st == "success" or (st == "" and told_done and _recheck(browser)):
            try: io.photo(browser.screenshot(full=True), "✅ भुगतान सफल")
            except Exception: pass
            io.send("✅ भुगतान सफल! अब आगे का काम कर रहा हूँ…")
            return "सफल: साइट ने भुगतान सफल बताया।\n" + browser.view()[:4000] + "\nअब बचे क़दम पूरे करो, फिर रसीद/फ़ॉर्म browser_download या page_pdf से भेजो।"
        if st == "failed":
            try: io.photo(browser.screenshot(), "❌ भुगतान असफल")
            except Exception: pass
            io.send("❌ साइट भुगतान असफल बता रही है। अगर पैसे कटे हैं तो घबराइए नहीं, आम तौर पर 3-7 दिन में वापस आते हैं।")
            return "असफल: साइट ने भुगतान असफल बताया। यूज़र से ask_user में पूछो कि दोबारा कोशिश करें या रुकें।\n" + browser.view()[:3000]
        got = io.peek(tick) if hasattr(io, "peek") else None
        if got is None: continue
        if STOP_RE.search(got): return "STOP"
        if DONE_RE.search(got):
            told_done = True; io.send("⏳ जाँच रहा हूँ कि साइट पर भुगतान दर्ज हुआ या नहीं…"); continue
        if NEWQR_RE.search(got):
            info = browser.pay_info()
            try: io.photo(info["shot"], "💳 नया QR / पेज")
            except Exception: pass
    if told_done:
        try: io.photo(browser.screenshot(full=True), "⚠ भुगतान अभी पक्का नहीं दिखा")
        except Exception: pass
        return "समय: यूज़र ने 'हो गया' कहा पर साइट पर सफलता का संदेश नहीं मिला। browser_view से पेज देखो; रसीद/status का बटन हो तो देखो, वरना यूज़र को बताओ।"
    return "समय: 15 मिनट में भुगतान नहीं हुआ। यूज़र से ask_user में पूछो कि आगे क्या करें।"


def _recheck(browser):
    """यूज़र 'हो गया' कहे तो gateway अक्सर 'Check status'/'Continue' माँगता है — पेज ताज़ा करके दोबारा देखो।"""
    try:
        p = browser.page(); browser._settle(p)
        return browser.pay_status() == "success"
    except Exception:
        return False


def run(io, user_text, chat_id, images=None, files=None, max_steps=25):
    """Think -> use a tool -> look at result -> ... -> final answer. io gives send/photo/doc/ask."""
    import browser, media
    mem = load_mem()
    hist = mem["history"].setdefault(str(chat_id), [])
    facts = "\n".join("• " + f for f in mem["facts"][-40:]) or "(अभी कुछ नहीं)"
    sysmsg = SYSTEM.format(tools=TOOLS_DOC, facts=facts, today=time.strftime("%d-%m-%Y"),
                           skills=skills_for(user_text) or "(कोई ख़ास नहीं)")
    files = files or {}
    if files:
        user_text += "\n(यूज़र की भेजी फ़ाइलें: " + ", ".join(files) + ")"
    if images:
        desc, _ = chat([{"role": "user", "content": [
            {"type": "text", "text": "इस फोटो में जो भी लिखा/दिखा है उसे पूरा और सही-सही हिंदी में बताओ (सवाल हों तो सवाल हूबहू लिखो)।"}] +
            [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b).decode()}} for b in images]}],
            vision=True)
        user_text = f"[यूज़र ने फोटो भेजी। फोटो में: {desc}]\n{user_text or 'इस फोटो के बारे में मदद करो।'}"
    msgs = [{"role": "system", "content": sysmsg}] + hist[-12:] + [{"role": "user", "content": user_text}]
    approved = searched = tested = False
    pay_ok = False                                # यूज़र ने शुल्क की हाँ दी — gateway के क़दम (UPI चुनो, QR दिखाओ) बिना बार-बार पूछे
    fixes = 0
    final = None
    said = user_text + "\n" + facts           # यूज़र ने जो-जो बताया (फ़ॉर्म भरने की जाँच के लिए)
    codes = ""                                  # captcha/OTP के लिए यूज़र के जवाब
    step = 0
    while step < max_steps:
        step += 1
        out, used = chat(msgs, prefer=mem.get("model", "auto"))
        try:
            act = first_obj(out)
        except Exception:
            final = out; break   # model answered in plain text: treat as final
        if "final" in act:
            if not searched and FRESH.search(user_text) and step <= 2:
                msgs.append({"role": "assistant", "content": json.dumps(act, ensure_ascii=False)})
                msgs.append({"role": "user", "content": "यह ताज़ा जानकारी का सवाल है। पहले web_search करो, फिर जवाब दो। अगला JSON।"})
                searched = True; continue
            blk = re.search(r"```(python|py|javascript|js|node|bash|sh)\s*\n(.*?)```", act["final"], re.S | re.I)
            if blk and fixes < 2 and not re.search(r"input\(|prompt\(|readline|while True|app\.run|polling|serve_forever|listen\(", blk.group(2)):
                lang = {"py": "python", "js": "node", "javascript": "node", "sh": "bash"}.get(blk.group(1).lower(), blk.group(1).lower())
                res = run_code(lang, blk.group(2), timeout=20)
                if not res.startswith("exit=0"):
                    fixes += 1
                    msgs.append({"role": "assistant", "content": json.dumps(act, ensure_ascii=False)})
                    msgs.append({"role": "user", "content": f"तुम्हारा कोड चलाने पर यह error आया:\n{res[:2500]}\nकोड ठीक करो (run_code से जाँच सकते हो) और फिर पूरा final दो। अगला JSON।"})
                    continue
            final = act["final"]; break
        if act.get("tool") == "run_code": tested = True
        if act.get("tool") in ("web_search", "read_url", "browser_open"): searched = True
        tool, a = act.get("tool"), act.get("args") or {}
        if step and step % 4 == 0:
            io.typing()
        try:
            if tool == "web_search": res = web_search(a.get("q", ""))
            elif tool == "read_url": res = read_url(a["url"])
            elif tool == "browser_open":
                io.send(f"🌐 {a['url']} खोल रहा हूँ…"); res = browser.open_url(a["url"])[:6000]
                max_steps = max(max_steps, 60)        # फ़ॉर्म में कई क़दम लगते हैं
                try: io.photo(browser.screenshot(), "🌐 साइट खुल गई")
                except Exception: pass
            elif tool == "browser_view": res = browser.view()[:6000]
            elif tool == "browser_missing":
                miss = browser.missing()
                res = ("खाली ज़रूरी fields:\n" + "\n".join(
                    f"[{m['id']}] {m['label']} ({m['kind']})" + (" विकल्प: " + "|".join(m["options"]) if m["options"] else "")
                    for m in miss) + "\nइनमें से 'field' वाले यूज़र से एक साथ ask_user में पूछो; secret वाले यूज़र खुद भरे।") if miss else "कोई ज़रूरी field खाली नहीं।"
            elif tool == "browser_fill":
                k = browser.kind_of(browser.info(a["id"])); val = str(a.get("value", ""))
                if k == "secret":
                    res = "⛔ यह पासवर्ड/बैंक/कार्ड वाला field है — bot इसे नहीं भरता। यूज़र को बताओ कि यह वह खुद भरे; बाकी काम जारी रखो।"
                elif k == "upi_id" and not (re.match(r"^[\w.\-]{2,}@[a-zA-Z]{2,}$", val.strip()) and _norm(val) in _norm(said)):
                    res = "⛔ UPI ID यूज़र से पूछो (ask_user: 'आपकी UPI ID क्या है? जैसे 98xxxxxxxx@ybl'), फिर वही भरो।"
                elif k in ("captcha", "otp") and (not val or _norm(val) not in _norm(codes)):
                    res = f"⛔ {k.upper()} अंदाज़े से नहीं भरते। " + ("browser_captcha करो।" if k == "captcha" else "ask_user से OTP पूछो।")
                elif k == "field" and not from_user(val, said):
                    res = f"⛔ '{val[:40]}' यूज़र ने नहीं बताया। पहले ask_user से पूछो, फिर भरो।"
                else:
                    res = browser.fill(a["id"], val)
            elif tool == "browser_select":
                opt = str(a.get("option", ""))
                res = browser.select(a["id"], opt) if from_user(opt, said) or len(opt) < 15 else f"⛔ '{opt}' यूज़र से पूछकर चुनो (ask_user में विकल्प दिखाओ)।"
                if not res.startswith("⛔"):
                    res += "\n(पेज बदला हो सकता है — ज़रूरत हो तो browser_view)"
            elif tool == "browser_check": res = browser.check(a["id"], bool(a.get("on", True)))
            elif tool == "browser_captcha":
                cid = browser.captcha_image()
                try: io.photo(browser.shot_element(cid) if cid else browser.screenshot(), "🔐 captcha")
                except Exception: io.photo(browser.screenshot(), "🔐 captcha")
                ans, _ = io.ask("ऊपर फोटो में जो captcha कोड दिख रहा है, वह हूबहू लिखिए (नया चाहिए तो 'नया' लिखिए)।", wait=600)
                codes += "\n" + ans; said += "\n" + ans
                if STOP_RE.search(ans):
                    final = "ठीक है, काम यहीं रोक दिया।"; break
                res = f"यूज़र ने captcha बताया: {ans.strip()} — अब captcha field में browser_fill करो" if ans.strip() != "नया" else "यूज़र नया captcha चाहता है: refresh/reload वाला बटन दबाओ"
            elif tool == "browser_click":
                el = browser.info(a["id"]); k = browser.kind_of(el)
                label = browser.click_text(a["id"])
                if k == "payment" and not (approved or pay_ok):
                    res = "रुको: यह भुगतान बटन है। पहले confirm से यूज़र को शुल्क की राशि और किसका शुल्क है बताकर हाँ लो (पैसे वह अपने UPI ऐप से देगा)।"
                elif (k == "submit" or SUBMIT_WORDS.search(label)) and not (approved or pay_ok):
                    res = "रुको: यह final/submit बटन है। पहले confirm tool से यूज़र की हाँ लो।"
                else:
                    before = browser.page().url
                    browser.ALLOW_CONFIRM = approved
                    try: res = browser.click(a["id"])
                    finally: browser.ALLOW_CONFIRM = False
                    if approved and (k == "payment" or browser.alerts().count("payment")): pay_ok = True
                    approved = False
                    if browser.changed_page(before) or k == "submit":
                        try: io.photo(browser.screenshot(), "📸 " + (label[:60] or "अगला पेज"))
                        except Exception: pass
                    al = browser.alerts()
                    if al: res += "\n\n⚠ अब रुककर यूज़र से पूछो: " + ", ".join(al)
            elif tool == "browser_upload":
                fp = files.get(a.get("file")) or (list(files.values())[-1] if files else None)
                if not fp:
                    res = "यूज़र ने कोई फ़ाइल नहीं भेजी; ask_user से माँगो"
                else:
                    # कोई भी फ़ाइल साइट पर यूज़र की साफ़ 'हाँ' के बिना नहीं जाती
                    try: label = browser.info(a["id"]).get("label", "")
                    except Exception: label = ""
                    ans, _ = io.ask(f"📤 फ़ाइल '{os.path.basename(fp)}' ({os.path.getsize(fp) / 1024:.1f} KB) को साइट के "
                                    f"'{label or 'अपलोड'}' वाले हिस्से में अपलोड करूँ? (हाँ / ना)", wait=600)
                    said += "\n" + ans
                    if STOP_RE.search(ans):
                        final = "ठीक है, काम यहीं रोक दिया। फ़ाइल अपलोड नहीं हुई।"; break
                    if re.search(r"^\s*(हाँ|हां|han|haan|ha|yes|y|ok|ठीक)", ans, re.I):
                        res = browser.upload(a["id"], fp)
                    else:
                        res = f"यूज़र ने अपलोड से मना किया: {ans}. अपलोड मत करो; पूछो कि कौन-सी फ़ाइल चाहिए।"
            elif tool == "doc_resize":
                import formdocs
                src = files.get(a.get("file")) or (list(files.values())[-1] if files else None)
                spec = formdocs.parse_doc_command(str(a.get("spec", "")))
                if not src: res = "यूज़र ने फ़ोटो नहीं भेजी; ask_user से माँगो"
                elif not spec: res = "spec समझ नहीं आया। ऐसे दो: 'photo 20-50kb 200x230' या 'signature 10-20kb 140x60'"
                else:
                    out, info = formdocs.make_form_image(src, spec)
                    io.doc(out, formdocs.caption(info, spec))
                    files[os.path.basename(out)] = out
                    res = (f"तैयार: {os.path.basename(out)} — {info['w']}x{info['h']} px, {info['kb']} KB, सही={info['ok']}। "
                           f"अपलोड के लिए browser_upload में file: '{os.path.basename(out)}' दो।")
            elif tool == "pdf_shrink":
                import formdocs
                src = files.get(a.get("file")) or next((v for v in reversed(list(files.values())) if v.lower().endswith(".pdf")), None)
                if not src: res = "यूज़र ने PDF नहीं भेजी; ask_user से माँगो"
                else:
                    out, kb, method, ok = formdocs.compress_pdf(src, f"/tmp/small_{int(time.time())}.pdf", float(a.get("kb", 200)))
                    io.doc(out, f"{'✅' if ok else '⚠️'} PDF {kb} KB ({method})")
                    files[os.path.basename(out)] = out
                    res = f"तैयार: {os.path.basename(out)} — {kb} KB, लक्ष्य पूरा={ok}"
            elif tool == "browser_screenshot":
                io.photo(browser.screenshot(), a.get("caption", "")); res = "फोटो भेज दी"
            elif tool == "payment_wait":
                r = pay_wait(io, browser)
                if r.startswith("STOP"):
                    final = "ठीक है, भुगतान वाला काम रोक दिया। फ़ॉर्म आगे नहीं बढ़ा है।"; break
                if r.startswith("सफल"): pay_ok = False
                res = r
            elif tool == "page_pdf":
                nm = re.sub(r"[^\w.\-]+", "_", a.get("name") or "form.pdf")
                if not nm.lower().endswith(".pdf"): nm += ".pdf"
                path = browser.page_pdf("/tmp/" + nm)
                io.doc(path, a.get("caption") or "🖨 प्रिंट के लिए PDF"); res = "PDF यूज़र को भेज दिया"
            elif tool == "browser_download":
                path = browser.download(a["id"])
                io.doc(path, "🖨 " + os.path.basename(path)); res = f"फ़ाइल '{os.path.basename(path)}' यूज़र को भेज दी"
            elif tool == "ask_user":
                ans, newfiles = io.ask(a["question"])
                files.update(newfiles); said += "\n" + ans
                if STOP_RE.search(ans):
                    final = "ठीक है, काम यहीं रोक दिया। जो भरा गया था वह सबमिट नहीं हुआ है।"; break
                if re.search(r"otp|ओटीपी|captcha|कैप्चा|कोड", a["question"], re.I): codes += "\n" + ans
                res = f"यूज़र का जवाब: {ans}" + (f" (फ़ाइल: {', '.join(newfiles)})" if newfiles else "")
            elif tool == "confirm":
                try: io.photo(browser.screenshot(full=True), "📝 भरा हुआ फ़ॉर्म — ध्यान से जाँचिए")
                except Exception: pass
                ans, _ = io.ask("✅ " + a.get("summary", "") + "\n\nक्या मैं आगे बढ़ूँ? (हाँ / ना)")
                if STOP_RE.search(ans):
                    final = "ठीक है, final submit नहीं किया। काम रोक दिया।"; break
                approved = bool(re.search(r"^\s*(हाँ|हां|han|haan|ha|yes|y|ok|ठीक)", ans, re.I))
                res = "यूज़र ने हाँ कहा, अब final बटन दबा सकते हो" if approved else f"यूज़र ने मना किया: {ans}"
            elif tool == "mcq_pdf":
                io.send("⏳ MCQ PDF बन रहा है…")
                path, k = io.mcq(a.get("subject", ""), a.get("topic", ""), int(a.get("n", 20)))
                io.doc(path, f"{k} MCQ"); res = f"{k} MCQ का PDF भेज दिया"
            elif tool == "audio":
                p = media.tts(a["text"], f"/tmp/a_{int(time.time())}.mp3", a.get("voice", "arjun"))
                io.audio(p); res = "ऑडियो भेज दिया"
            elif tool == "video":
                sc = media.make_script(simple, a["topic"], min(int(a.get("slides", 8)), 20))
                path, full = media.make_video(sc, progress=io.send, shrink=True)
                io.video(path, sc.get("title", "")); res = "वीडियो भेज दिया"
            elif tool == "run_code":
                res = run_code(a.get("lang", "python"), a.get("code", ""))
            elif tool == "send_file":
                p = os.path.join("/tmp", os.path.basename(a.get("name", "code.txt")))
                open(p, "w", encoding="utf-8").write(a.get("content", "")); io.doc(p, a.get("name", "")); res = "फ़ाइल भेज दी"
            elif tool == "remember":
                mem["facts"].append(a["fact"]); save_mem(mem); res = "याद कर लिया"
            else:
                res = f"'{tool}' नाम का tool नहीं है।"
        except Exception as e:
            traceback.print_exc(); res = f"त्रुटि: {e}"
        msgs.append({"role": "assistant", "content": json.dumps(act, ensure_ascii=False)})
        msgs.append({"role": "user", "content": f"[{tool} का नतीजा]\n{str(res)[:7000]}\n\nअब अगला क़दम सिर्फ़ एक JSON में: {{\"tool\": \"...\", \"args\": {{...}}}} या {{\"final\": \"...\"}}"})
    if final is not None:
        final = tidy(final)
    if final is None:
        final = "काम पूरा नहीं हो पाया, बहुत क़दम लग गए। थोड़ा और साफ़ बताइए कि क्या करना है।"
    hist += [{"role": "user", "content": user_text[:2000]}, {"role": "assistant", "content": final[:3000]}]
    mem["history"][str(chat_id)] = hist[-20:]
    save_mem(mem)
    return final
