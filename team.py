"""YouTube टीम (Adda247 'Grok bot से YouTube टीम' वीडियो से सीखा): हर कर्मचारी का एक ही काम, मैनेजर बाँटे।
पहले से थे: स्क्रिप्ट-लेखक (media), थंबनेल (thumbpro), एडिटर (academy/media), SEO विवरण+अध्याय (vidmeta),
विश्लेषक (autopilot.report), मैनेजर (factory)। यहाँ नए:
  1. रिसर्चर — हर सोमवार 09:00 IST: 10 वीडियो-आइडिया, हर एक का कारण + स्रोत लिंक (सिर्फ़ खोज में मिले असली लिंक)।
     /idea 3 → वह आइडिया अगले बैच में सबसे पहले (oneshot_pending.json)।
  2. SEO — 5 शीर्षक विकल्प + लोग असल में क्या खोजते हैं (YouTube सुझाव)। शीर्षक वही रहता है जो चैनल-शैली में बना;
     विकल्प मालिक को भेजे जाते हैं: 'शीर्षक बदलो 2'।
  3. पब्लिश बटन मालिक के हाथ में (/auto मंज़ूरी on): अपलोड Private, मालिक '/publish' लिखे तभी Public/तय समय।
कोई नई तारीख़/तथ्य अपनी तरफ़ से नहीं; स्रोत लिंक वही जो खोज-नतीजों में सच में आए।"""
import datetime as dt
import json
import re
import traceback
import urllib.parse

import requests

import gdrive

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
IDEAS_FILE = "ideas_week.json"
_UA = {"User-Agent": "Mozilla/5.0 (SmartExamSahayak team.py)"}
_done_wk = ""


def now():
    return dt.datetime.now(IST)


def _rd(name, default):
    try:
        v = gdrive.read_json(name) if gdrive.enabled() else None
        return v if v is not None else default
    except Exception:
        traceback.print_exc(); return default


def _wr(name, v):
    try:
        if gdrive.enabled(): gdrive.write_json(name, v)
    except Exception: traceback.print_exc()


# ---------------------------------------------------------------- लोग क्या खोजते हैं
def yt_suggest(q, n=8):
    """YouTube खोज-सुझाव (मुफ़्त, बिना key)। रुकावट हो तो [] — कभी fail नहीं।"""
    try:
        r = requests.get("https://suggestqueries.google.com/complete/search",
                         params={"client": "firefox", "ds": "yt", "hl": "hi", "gl": "IN", "q": q}, headers=_UA, timeout=8)
        if r.ok and r.text.lstrip().startswith("["):
            return [s for s in r.json()[1] if isinstance(s, str)][:n]
    except Exception as e:
        print("yt_suggest", str(e)[:100])
    return []


def demand(topic, extra=("one shot", "ba part 1", "mcq", "important question")):
    """टॉपिक + आम जोड़ों पर सुझाव इकट्ठे (दोहराव हटाकर)। जितने ज़्यादा सुझाव, उतनी खोज।"""
    seen, out = set(), []
    for q in [topic] + [f"{topic} {x}" for x in extra]:
        for s in yt_suggest(q):
            k = s.strip().lower()
            if k not in seen: seen.add(k); out.append(s.strip())
    return out[:25]


# ---------------------------------------------------------------- 1. रिसर्चर
URL_RE = re.compile(r"https?://[^\s)\]\"'<>]+")


def research(simple, web_search, done=(), channel_top=(), k=10, exam="BA पार्ट 1 (बिहार विश्वविद्यालय) + बिहार प्रतियोगी परीक्षाएँ"):
    """k आइडिया: [{topic, reason, source, searches}]। स्रोत सिर्फ़ खोज में मिले URL; नहीं तो खाली।"""
    d = now().strftime("%B %Y")
    found = ""
    for q in (f"BRABU BA Part 1 exam {d} syllabus", f"LNMU BA exam {d}", f"BPSC Bihar exam {d} notification",
              f"Bihar SSC exam {d}", f"BA Part 1 important questions {d} Hindi"):
        try: found += web_search(q, 5)[:2000] + "\n"
        except Exception: pass
    urls = set(u.rstrip(".,;") for u in URL_RE.findall(found))
    top = "\n".join(f"- {v.get('title', '')[:80]} ({v.get('views', 0)} views)" for v in list(channel_top)[:8])
    prompt = (f"तुम Smart Exam Academy (हिंदी YouTube, छात्र: {exam}) के रिसर्चर हो। आज {d}।\n"
              f"खोज-नतीजे (स्रोत सिर्फ़ इन्हीं में से लो):\n{found[:7000]}\n\n"
              f"चैनल के सबसे ज़्यादा देखे गए वीडियो:\n{top or '-'}\n\n"
              f"पहले बन चुके (दोहराना नहीं): {', '.join(list(done)[-60:])}\n\n"
              f"{k} नए वीडियो आइडिया दो। हर आइडिया: topic (छोटा हिंदी नाम), reason (एक लाइन, हिंदी: क्यों अभी चलेगा), "
              "source (ऊपर के नतीजों का एक URL ज्यों-का-त्यों, न हो तो खाली)।\n"
              'सिर्फ़ JSON: {"ideas": [{"topic": "...", "reason": "...", "source": "..."}]}')
    try:
        js = json.loads(simple(prompt, as_json=True))
        ideas = js.get("ideas", js) if isinstance(js, dict) else js
    except Exception:
        traceback.print_exc(); return []
    seen = {re.sub(r"\s+", "", t) for t in done}
    out = []
    for it in ideas if isinstance(ideas, list) else []:
        if not isinstance(it, dict): continue
        t = str(it.get("topic", "")).strip()[:60]
        if not t or re.sub(r"\s+", "", t) in seen: continue
        src = str(it.get("source", "")).strip().rstrip(".,;")
        if src not in urls: src = ""                       # बनाया हुआ लिंक नहीं चलेगा
        out.append({"topic": t, "reason": str(it.get("reason", "")).strip()[:160], "source": src,
                    "searches": len(demand(t, ()))})
        seen.add(re.sub(r"\s+", "", t))
        if len(out) >= k: break
    return out


def ideas_text(ideas, when=""):
    if not ideas: return "📋 इस हफ़्ते के आइडिया अभी नहीं बने। लिखिए: /ideas अभी"
    L = [f"🧠 रिसर्चर: इस हफ़्ते के {len(ideas)} वीडियो आइडिया" + (f" ({when})" if when else "")]
    for i, x in enumerate(ideas, 1):
        L.append(f"\n{i}. {x['topic']}" + (f"  🔎 {x['searches']} खोज-सुझाव" if x.get("searches") else ""))
        if x.get("reason"): L.append(f"   क्यों: {x['reason']}")
        if x.get("source"): L.append(f"   स्रोत: {x['source']}")
    L.append("\nकोई आइडिया अगले बैच में सबसे पहले बनवाना हो तो लिखिए: /idea 3")
    return "\n".join(L)


def research_tick(send, chat, simple, web_search, done_fn=lambda: [], force=False):
    """हर सोमवार 09:00 IST के बाद एक बार (force=True अभी)।"""
    global _done_wk
    n = now(); wk = n.strftime("%G-W%V")
    if not force:
        if n.weekday() != 0 or n.hour < 9 or _done_wk == wk: return     # Drive हर चक्कर में न पढ़ें
        _done_wk = wk
        if _rd(IDEAS_FILE, {}).get("week") == wk: return
    top = []
    try:
        import youtube
        if youtube.ready(): top = sorted(youtube.recent_videos(20), key=lambda v: v.get("views", 0), reverse=True)
    except Exception: traceback.print_exc()
    ideas = research(simple, web_search, done_fn(), top)
    try: learn_style(simple, top)                                  # लेखक की शैली भी हर हफ़्ते ताज़ा
    except Exception: traceback.print_exc()
    _wr(IDEAS_FILE, {"week": wk, "made": n.strftime("%Y-%m-%d %H:%M"), "ideas": ideas})
    txt = ideas_text(ideas, n.strftime("%Y-%m-%d"))
    for i in range(0, len(txt), 3900): send(chat, txt[i:i + 3900])


def pick_idea(send, chat, k):
    st = _rd(IDEAS_FILE, {}); ideas = st.get("ideas") or []
    if not 1 <= k <= len(ideas): return send(chat, f"आइडिया {k} नहीं मिला। सूची देखें: /ideas")
    t = ideas[k - 1]["topic"]
    try:
        import factory
        factory.pending_add({"topic": t, "level": ""})
        send(chat, f"✅ '{t}' अगले बैच में सबसे पहले बनेगा (one-shot)।")
    except Exception as e:
        traceback.print_exc(); send(chat, f"⚠️ जोड़ नहीं पाया: {str(e)[:200]}")


# ---------------------------------------------------------------- 2. SEO
def title_options(simple, title, topic="", k=5):
    """[मूल शीर्षक] + AI के विकल्प (कुल k), लोगों की असल खोज के शब्दों से। (options, खोज-शब्द)।"""
    base = re.sub(r"\s*#shorts\b", "", title, flags=re.I).strip()
    q = topic or base
    words = demand(q, ("one shot", "mcq", "ba part 1"))
    opts = [base]
    try:
        js = json.loads(simple(
            "YouTube SEO विशेषज्ञ बनो। हिंदी शिक्षा चैनल Smart Exam Academy के इस वीडियो के लिए "
            f"{k - 1} अलग-अलग तरह के शीर्षक दो (हर एक 70 अक्षर से कम; तथ्य वही जो मूल में है, कोई नई तारीख़/वादा नहीं; "
            "एक में सवाल, एक में संख्या, एक में परीक्षा का नाम, एक सीधा)।\n"
            f"मूल शीर्षक: {base}\nलोग YouTube पर ये खोजते हैं: {', '.join(words[:15]) or '-'}\n"
            'सिर्फ़ JSON: {"titles": ["..."]}', as_json=True))
        for t in (js.get("titles", []) if isinstance(js, dict) else js):
            t = str(t).strip().strip('"')[:95]
            if t and t not in opts: opts.append(t)
    except Exception: traceback.print_exc()
    return opts[:k], words


def seo_note(opts, words):
    L = ["🔤 SEO: शीर्षक के विकल्प (अभी 1 लगा है):"] + [f"{i}. {t}" for i, t in enumerate(opts, 1)]
    if words: L.append("🔎 लोग खोजते हैं: " + " · ".join(words[:8]))
    L.append("बदलना हो तो लिखिए: शीर्षक बदलो 2")
    return "\n".join(L)


def extra_tags(tags, words, n=8):
    t = list(tags or [])
    for w in words:
        if len(t) >= 30: break
        if w not in t and len(w) <= 60: t.append(w)
        n -= 1
        if n <= 0: break
    return t


# ---------------------------------------------------------------- 3. पब्लिश बटन मालिक के हाथ
def set_public(vid, publish_at=None):
    """Private वीडियो को अभी Public, या publish_at (RFC3339 UTC) पर अपने-आप Public।"""
    import youtube
    H = {"Authorization": f"Bearer {youtube._access()}", "Content-Type": "application/json; charset=UTF-8"}
    stt = {"privacyStatus": "private", "publishAt": publish_at} if publish_at else {"privacyStatus": "public"}
    stt["selfDeclaredMadeForKids"] = False
    r = requests.put("https://www.googleapis.com/youtube/v3/videos?part=status", headers=H,
                     data=json.dumps({"id": vid, "status": stt}), timeout=60)
    r.raise_for_status()
    return True


# ---------------------------------------------------------------- 4. लेखक: चैनल-शैली सबसे अच्छे 3 वीडियो से
STYLE_FILE = "style_guide.json"


def learn_style(simple, vids=None):
    """सबसे ज़्यादा देखे गए 3 वीडियो (शीर्षक + विवरण, जिसमें असली स्क्रिप्ट का सार और टॉपिक-सूची है) से
    5-6 लाइन की लिखने की शैली। Drive पर style_guide.json। कुछ न मिले तो None।"""
    try:
        if vids is None:
            import youtube
            if not youtube.ready(): return None
            vids = youtube.recent_videos(50)
        top = sorted([v for v in vids if v.get("privacy") == "public" and "#shorts" not in v.get("title", "").lower()],
                     key=lambda v: v.get("views", 0), reverse=True)[:3]
        if not top: return None
        samples = "\n\n".join(f"[{i}] {v['title']} ({v.get('views', 0)} views)\n{(v.get('description') or '')[:900]}"
                              for i, v in enumerate(top, 1))
        g = simple("ये Smart Exam Academy के सबसे ज़्यादा देखे गए 3 वीडियो हैं (शीर्षक + विवरण):\n" + samples +
                   "\n\nइनसे चैनल की लिखने-बोलने की शैली 5-6 छोटे निर्देशों में हिंदी में लिखो (शुरुआत कैसे, वाक्य कितने छोटे, "
                   "उदाहरण कैसे, संबोधन कैसा, अंत कैसे)। सिर्फ़ शैली — कोई तथ्य, तारीख़ या टॉपिक नहीं। हर निर्देश • से।")
        g = (g or "").strip()[:900]
        if not g: return None
        _wr(STYLE_FILE, {"made": now().strftime("%Y-%m-%d"), "from": [v["title"][:80] for v in top], "guide": g})
        return g
    except Exception:
        traceback.print_exc(); return None


def style_guide(simple=None, max_age_days=8):
    st = _rd(STYLE_FILE, {})
    g = st.get("guide")
    try: old = (now().date() - dt.date.fromisoformat(st.get("made", "2000-01-01"))).days > max_age_days
    except Exception: old = True
    if (not g or old) and simple: g = learn_style(simple) or g
    return g or ""


def styled(ai, guide):
    """लेखक को चैनल-शैली के साथ काम दो: हर स्क्रिप्ट-प्रॉम्प्ट के आगे शैली (नियम/JSON-ढाँचा वही रहता है)।"""
    if not guide: return ai
    pre = ("चैनल-शैली (सिर्फ़ भाषा और प्रस्तुति के लिए; नीचे के सारे नियम, लंबाई और JSON ढाँचा ज्यों-के-त्यों मानो):\n"
           + guide + "\n\n")
    def w(prompt, *a, **k): return ai(pre + prompt, *a, **k)
    return w


# ---------------------------------------------------------------- 5. थंबनेल डिज़ाइनर: 3 विकल्प
THUMB_VARIANTS = [
    {},                                                                            # 1: चैनल का मूल डिज़ाइन
    {"tag": "MCQ + प्रश्न-उत्तर", "bottom": "परीक्षा में बार-बार पूछे गए प्रश्न", "mirror": True},
    {"tag": "पूरा अध्याय एक वीडियो में", "bottom": "100% सिलेबस • आसान हिंदी में", "warm": True},
]


def thumb_variants(make_fn, base_kw, wd):
    """make_fn = thumbpro.make; base_kw = मूल थंबनेल के आर्ग्युमेंट। thumb2.jpg, thumb3.jpg बनाओ (मूल thumb.jpg पहला)।"""
    out = []
    try:
        from PIL import Image, ImageEnhance, ImageOps
    except Exception: return out
    for i, v in enumerate(THUMB_VARIANTS[1:], 2):
        try:
            kw = dict(base_kw)
            if v.get("tag"): kw["tag"] = v["tag"]
            if v.get("bottom"): kw["bottom"] = v["bottom"]
            bg = kw.get("bg")
            if bg and (v.get("mirror") or v.get("warm")):
                im = Image.open(bg).convert("RGB")
                if v.get("mirror"): im = ImageOps.mirror(im)
                if v.get("warm"):
                    im = ImageEnhance.Color(im).enhance(1.35); im = ImageEnhance.Contrast(im).enhance(1.12)
                nb = f"{wd}/thBG{i}.jpg"; im.save(nb, quality=92); kw["bg"] = nb
            p = make_fn(out=f"{wd}/thumb{i}.jpg", **kw)
            if p: out.append(p)
        except Exception: traceback.print_exc()
    return out


# ---------------------------------------------------------------- 6. मैनेजर: काम बाँटना + आख़िरी जाँच
ROLES = {"manager": "👔 मैनेजर", "research": "🧠 रिसर्चर", "writer": "✍️ लेखक", "editor": "🎬 एडिटर",
         "thumb": "🖼 थंबनेल डिज़ाइनर", "seo": "🔤 SEO", "upload": "⬆️ अपलोडर", "analyst": "📊 विश्लेषक"}


def stage(say, role, text):
    try: say(f"{ROLES.get(role, role)}: {text}")
    except Exception: traceback.print_exc()


def plan_msg(topic, kind):
    k = {"oneshot": "One-Shot", "story": "कहानी", "slides": "रिवीज़न"}.get(kind, kind)
    return (f"'{topic}' ({k}) का काम बाँट दिया —\n"
            "✍️ लेखक: स्क्रिप्ट (चैनल-शैली में) → 🎬 एडिटर: वीडियो → 🖼 थंबनेल: 3 विकल्प → "
            "🔤 SEO: शीर्षक, विवरण, अध्याय, टैग → ⬆️ अपलोडर → 👔 मैं आख़िर में जाँचकर बताऊँगा।")


def checklist(kind, sc, path, thumbs, chapters, uploaded, target_min=85):
    """आख़िरी जाँच: (ठीक?, संदेश)। सिर्फ़ असली चीज़ें जाँचें — कुछ गढ़ना नहीं।"""
    import os as _os
    secs = (sc or {}).get("video_seconds") or 0
    ok_v = bool(path) and _os.path.exists(path) if path and not str(path).startswith("http") else bool(path)
    rows = [("स्क्रिप्ट", bool((sc or {}).get("slides")), f"{len((sc or {}).get('slides', []))} स्लाइड"),
            ("वीडियो", ok_v, f"{secs / 60:.0f} मिनट" if secs else ""),
            ("थंबनेल", bool(thumbs), f"{len(thumbs)} विकल्प" if thumbs else ""),
            ("अध्याय", len(chapters or []) >= 3, f"{len(chapters or [])}"),
            ("YouTube", bool(uploaded), "डाला" if uploaded else "अभी नहीं")]
    if kind == "oneshot" and secs:
        rows.insert(2, ("लंबाई", secs >= target_min * 60, f"लक्ष्य {target_min}+ मिनट"))
    good = all(r[1] for r in rows if r[0] != "YouTube")
    txt = ("सब तैयार है, एक बार देख लीजिए ✅" if good else "कुछ कमी रह गई, देख लीजिए ⚠️") + "\n" + \
          "\n".join(f"{'✅' if r[1] else '❌'} {r[0]}" + (f" — {r[2]}" if r[2] else "") for r in rows)
    return good, txt
