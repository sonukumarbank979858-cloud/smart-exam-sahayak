"""वीडियो सुधार (काम 6): YouTube विवरण + अध्याय (chapters/timestamps) — सब कुछ वीडियो की असली स्क्रिप्ट और
असली समय (pipeline में हर स्लाइड कब शुरू हुई) से। कोई तारीख़, क़ीमत या नया तथ्य अपनी तरफ़ से नहीं।
YouTube के नियम: पहला अध्याय 0:00 पर, कम-से-कम 3 अध्याय, हर अध्याय कम-से-कम 10 सेकंड।"""
import re

CHANNEL = ("📺 Smart Exam Academy (@SmartExamAcademy) — BA/BSc/BCom सेमेस्टर और प्रतियोगी परीक्षाओं की तैयारी, हिंदी में।\n"
           "🔔 नए वीडियो के लिए चैनल सब्सक्राइब करें, वीडियो अच्छा लगे तो लाइक और शेयर करें।")
CH_HEAD = "⏱ अध्याय (Timestamps):"
MIN_GAP = 10          # YouTube: हर अध्याय कम-से-कम 10 सेकंड
MAX_CH = 40           # बहुत ज़्यादा अध्याय पढ़ने में भारी
SUB_MIN = 600         # 10 मिनट से लंबे भाग को छोटे उप-अध्यायों (~5 मिनट) में बाँटो
SUB_TARGET = 300
DESC_MAX = 4900       # YouTube सीमा 5000 अक्षर


def ts(sec, long=False):
    """सेकंड → 'M:SS' या 'H:MM:SS' (long=True हो तो हमेशा घंटा भी)।"""
    s = max(0, int(sec))
    h, m, s = s // 3600, s % 3600 // 60, s % 60
    return f"{h}:{m:02d}:{s:02d}" if (h or long) else f"{m}:{s:02d}"


def _label(s, i):
    k = s.get("kind", "bullets")
    if k == "intro": return "परिचय"
    if k in ("mcq", "mcq_q", "mcq_a"): return f"प्रश्न {s.get('qno') or i}"     # उत्तर अध्याय-नाम में न दिखे
    if k == "term": return " = ".join(x for x in (s.get("en"), s.get("hi")) if x) or s.get("heading", "")
    if k == "qa": return s.get("question") or s.get("heading", "")
    return s.get("heading") or s.get("narration", "")


def _short(t, n=60):
    t = re.sub(r"[<>]", "", re.sub(r"\s+", " ", str(t))).strip(" -–:|")
    return t if len(t) <= n else t[:n - 1].rstrip() + "…"


def candidates(slides, starts, total):
    """स्लाइडों + उनके असली शुरू-समय (सेकंड) से अध्याय-उम्मीदवार [(sec, नाम)]।
    starts[i] = slides[i] कब शुरू हुई (None = स्लाइड में कुछ बोला नहीं गया)।"""
    rows = [(st, s, i) for i, (s, st) in enumerate(zip(slides, starts), 1) if st is not None]
    if not rows: return []
    secs = [r for r in rows if r[1].get("kind") == "section"]
    if not secs:                                            # छोटे /video, /story: हर स्लाइड का शीर्षक
        return [(st, _label(s, i)) for st, s, i in rows]
    out = []
    if rows[0][1].get("kind") != "section": out.append((rows[0][0], "परिचय"))
    for n, (st, s, i) in enumerate(secs):
        nxt = secs[n + 1][0] if n + 1 < len(secs) else None
        items = [r for r in rows if r[0] > st and (nxt is None or r[0] < nxt) and r[1].get("kind") not in ("section", "intro")]
        end_items = [r for r in items if r[1].get("kind") in ("term", "mcq", "mcq_q", "mcq_a", "qa")]
        head = _short(s.get("heading", ""), 45)
        out.append((st, head))
        end = nxt if nxt is not None else total
        if end_items and end - st > SUB_MIN:                # लंबा भाग → ~5 मिनट के उप-अध्याय (आइटम संख्या से)
            chunks, cur = [], [end_items[0]]
            for r in end_items[1:]:
                if r[0] - cur[0][0] >= SUB_TARGET: chunks.append(cur); cur = [r]
                else: cur.append(r)
            chunks.append(cur)
            if len(chunks) > 1:
                for n2, c in enumerate(chunks):
                    a, b = end_items.index(c[0]) + 1, end_items.index(c[-1]) + 1
                    lab = f"{head} — {a}–{b}" if a != b else f"{head} — {a}"
                    if n2 == 0: out[-1] = (st, lab)                 # पहला टुकड़ा भाग की शुरुआत से ही
                    else: out.append((c[0][0], lab))
    tail = [r for r in rows if r[1].get("kind") == "bullets" and secs and r[0] > secs[-1][0]]
    if tail: out.append((tail[-1][0], _short(tail[-1][1].get("heading") or "समापन", 40)))
    return sorted(out, key=lambda x: x[0])


def chapters(cands, total, max_n=MAX_CH):
    """YouTube-योग्य अध्याय [(sec, नाम)] या [] (शर्तें पूरी न हों तो)।"""
    if not cands or not total: return []
    c = sorted([(max(0.0, float(t)), _short(n)) for t, n in cands if n and str(n).strip()], key=lambda x: x[0])
    if not c: return []
    c[0] = (0.0, c[0][1])                                    # पहला हमेशा 0:00
    out = [c[0]]
    for t, n in c[1:]:
        if int(t) - int(out[-1][0]) >= MIN_GAP and t < total: out.append((t, n))
    while len(out) > 1 and total - out[-1][0] < MIN_GAP: out.pop()       # आख़िरी अध्याय भी ≥10 सेकंड
    if len(out) > max_n:                                     # बराबर-बराबर दूरी पर पतला करो
        step = len(out) / max_n
        keep = sorted({0} | {int(k * step) for k in range(max_n)})
        out = [out[k] for k in keep][:max_n]
    out = [(int(t), n) for t, n in out]
    for a, b in zip(out, out[1:] + [(int(total), "")]):
        if b[0] - a[0] < MIN_GAP: return []
    return out if len(out) >= 3 else []


def from_script(sc):
    """make_any_video ने sc['slide_starts'] और sc['video_seconds'] भरे हों तो अध्याय।"""
    total = sc.get("video_seconds") or 0
    return chapters(candidates(sc.get("slides", []), sc.get("slide_starts") or [], total), total)


def chapter_block(chs, total=0):
    if not chs: return ""
    long = total >= 3600 or chs[-1][0] >= 3600
    return CH_HEAD + "\n" + "\n".join(f"{ts(t, long)} {n}" for t, n in chs)


# ---------------- विवरण ----------------
_RISKY = re.compile(r"(₹|rs\.?\s*\d|रु(पये|पए)?\s*\d|\d+\s*(रुपये|रुपए)|क़ीमत|कीमत|शुल्क|फ़ीस|फीस|price|fee|"
                    r"\b(19|20)\d{2}\b|\d{1,2}\s*[/.-]\s*\d{1,2}\s*[/.-]\s*\d{2,4}|"
                    r"(जनवरी|फ़रवरी|फरवरी|मार्च|अप्रैल|मई|जून|जुलाई|अगस्त|सितंबर|अक्टूबर|नवंबर|दिसंबर)\s*\d|"
                    r"https?://|www\.|लिंक|link|गारंटी|guarantee|100%\s*(पास|सफल)|अंतिम तिथि|last date)", re.I)


def safe_summary(text, max_sent=3):
    """AI सारांश से वे वाक्य हटाओ जिनमें तारीख़, साल, क़ीमत, लिंक या वादा हो (अपनी तरफ़ से तथ्य नहीं)।"""
    text = re.sub(r"#\S+", "", str(text or ""))
    sents = [x.strip() for x in re.split(r"(?<=[।.!?])\s+|\n+", text) if x.strip()]
    keep = [x for x in sents if not _RISKY.search(x) and len(x) > 8]
    return " ".join(keep[:max_sent]).strip()


def topic_list(sc, max_items=12):
    """स्क्रिप्ट से सच्ची सूची: भाग (गिनती सहित) और मुख्य शब्द/स्लाइड-शीर्षक।"""
    slides = sc.get("slides", [])
    secs = [i for i, s in enumerate(slides) if s.get("kind") == "section"]
    out = []
    if secs:
        for n, i in enumerate(secs):
            j = secs[n + 1] if n + 1 < len(secs) else len(slides)
            body = [s for s in slides[i + 1:j] if s.get("kind") in ("term", "mcq", "mcq_q", "mcq_a", "qa")]
            k = body[0].get("kind") if body else ""
            unit = {"term": "शब्द", "qa": "प्रश्न"}.get(k, "प्रश्न")
            out.append(f"{_short(slides[i].get('heading', ''), 45)}" + (f" — {len(body)} {unit}" if body else ""))
        terms = [s.get("hi") or s.get("en") for s in slides if s.get("kind") == "term" and (s.get("hi") or s.get("en"))]
        if terms: out.append("मुख्य शब्द: " + ", ".join(_short(t, 25) for t in terms[:max_items]))
    else:
        for s in slides:
            if s.get("kind") in ("intro", "outro"): continue
            h = s.get("heading") or s.get("question") or ""
            if h and h not in out: out.append(_short(h, 60))
        out = out[:max_items]
    return out


def _tag(t):
    t = "".join(w[:1].upper() + w[1:] for w in re.sub(r"[^A-Za-z0-9 ]+", " ", str(t)).split())
    return "#" + t if 2 < len(t) <= 40 else ""


def hashtags(meta=None, extra=()):
    hs = []
    for h in list((meta or {}).get("hashtags") or []) + list(extra) + ["SmartExamAcademy", "HindiMedium", "ExamPreparation"]:
        x = _tag(h)
        if x and x.lower() not in {y.lower() for y in hs}: hs.append(x)
    return hs[:8]


def description(title, sc, meta=None, chs=None, link=""):
    """सारांश · विषय-सूची · अध्याय · चैनल लाइन · हैशटैग। 4900 अक्षर से ज़्यादा हो तो अध्याय बचाकर बाकी छोटा।"""
    meta = meta or {}
    chs = from_script(sc) if chs is None else chs
    clean = re.sub(r"\s*\|.*$", "", title or sc.get("title", "")).strip()
    summ = safe_summary(meta.get("description", ""))
    base = f"इस वीडियो में {clean} का आसान हिंदी में रिवीजन है।"
    summary = summ if summ else base
    topics = topic_list(sc)
    hs = " ".join(hashtags(meta))
    chb = chapter_block(chs, sc.get("video_seconds") or 0)

    def build(summary, topics):
        parts = [title.strip(), summary]
        if topics: parts.append("📚 इस वीडियो में:\n" + "\n".join("• " + t for t in topics))
        if chb: parts.append(chb)
        if link: parts.append(f"📥 वीडियो/नोट्स: {link}")
        parts += [CHANNEL, hs]
        return "\n\n".join(p for p in parts if p).replace("<", "").replace(">", "")

    d = build(summary, topics)
    while len(d) > DESC_MAX and len(topics) > 2: topics = topics[:-1]; d = build(summary, topics)
    if len(d) > DESC_MAX: d = build(base, topics[:2])
    if len(d) > DESC_MAX: d = d[:DESC_MAX]
    return d


def has_chapters(desc):
    return bool(re.search(r"(?m)^0:00\s", desc or "")) or bool(re.search(r"(?m)^0:00:00\s", desc or ""))


def ensure_chapters(desc, chs, total=0):
    """पुराने विवरण में अध्याय न हों और रखे हुए अध्याय हों तो जोड़ दो (अपलोड से ठीक पहले)।"""
    desc = desc or ""
    chs = [tuple(c) for c in (chs or [])]
    if not chs or has_chapters(desc): return desc
    blk = chapter_block(chs, total)
    if len(desc) + len(blk) + 2 > DESC_MAX: desc = desc[:DESC_MAX - len(blk) - 2].rstrip()
    return (desc + "\n\n" + blk).strip()


def preview(e):
    """Telegram संदेश: आख़िरी वीडियो का शीर्षक, विवरण, अध्याय।"""
    if not e: return "अभी कोई वीडियो नहीं मिला। पहले /video, /oneshot या /story से वीडियो बनवाइए।"
    chs = [tuple(c) for c in (e.get("chapters") or [])]
    desc = ensure_chapters(e.get("description", ""), chs, e.get("seconds") or 0)
    head = f"🎬 {e.get('title') or '(बिना नाम)'}\n🕒 बना: {e.get('made', '')}" + (f" · ✅ YouTube: {e['yt']}" if e.get("yt") else " · अभी YouTube पर नहीं")
    ch = (f"⏱ {len(chs)} अध्याय (YouTube में अपने-आप दिखेंगे)" if chs else
          "⏱ इस वीडियो के अध्याय नहीं बने (पुराना वीडियो, या 3 से कम हिस्से / 10 सेकंड से छोटे)।")
    return f"{head}\n{ch}\n\n📝 YouTube विवरण ({len(desc)} अक्षर):\n\n{desc}"
