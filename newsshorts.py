"""रोज़ के 4 अपडेट Shorts (9:16): नौकरी, स्कॉलरशिप, एडमिशन, मोटिवेशन — ताज़ा ख़बरों और तारीख़ों के साथ।

हर Short: हुक-कार्ड → 3 अपडेट (नाम, अंतिम तिथि/तारीख़, योग्यता, कहाँ आवेदन) → अंत-कार्ड; हर कार्ड पर हिंदी आवाज़।
तथ्य सिर्फ़ Google News (पिछले कुछ दिनों) की ख़बरों से — AI को नई बात गढ़ने की मनाही; तारीख़ न मिले तो वह अपडेट छोड़ो।
"""
import datetime as dt, email.utils, json, os, re, tempfile
from PIL import Image, ImageDraw
import media, thumb, agent

SW, SH = 1080, 1920
MONTHS = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]
FRESH_DAYS = int(os.environ.get("NEWS_FRESH_DAYS", "4"))

CATS = {
    "job": {"label": "नौकरी अपडेट", "g1": (13, 71, 161), "g2": (0, 131, 143), "band": "#ffd600", "bandt": "#0d2b6b",
            "q": ["बिहार सरकारी नौकरी भर्ती आवेदन अंतिम तिथि {my}", "sarkari naukri vacancy apply last date {my}",
                  "BPSC SSC railway bharti notification {my}"]},
    "scholarship": {"label": "स्कॉलरशिप अपडेट", "g1": (106, 27, 154), "g2": (194, 24, 91), "band": "#ffeb3b", "bandt": "#4a0072",
                    "q": ["scholarship apply last date {my} students", "छात्रवृत्ति आवेदन अंतिम तिथि {my}",
                          "बिहार पोस्ट मैट्रिक स्कॉलरशिप {my}", "स्कॉलरशिप योजना आवेदन {my}", "scholarship 2026 apply online"]},
    "admission": {"label": "एडमिशन अपडेट", "g1": (27, 94, 32), "g2": (0, 105, 92), "band": "#ffca28", "bandt": "#1b3a1b",
                  "q": ["बिहार विश्वविद्यालय एडमिशन आवेदन अंतिम तिथि {my}", "admission form last date {my} university",
                        "LNMU Patna University BRABU admission {my}", "एडमिशन आवेदन शुरू {my}", "admission 2026 apply online last date"]},
    "motivation": {"label": "आज की प्रेरणा", "g1": (191, 54, 12), "g2": (120, 20, 60), "band": "#ffffff", "bandt": "#b71c1c", "q": []},
}
ORDER = ["job", "scholarship", "admission", "motivation"]


def today():
    return dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)


def hdate(d):
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def fresh_news(cat, n=12):
    """पिछले FRESH_DAYS दिनों की ख़बरें: [(शीर्षक, स्रोत-लिंक, 'YYYY-MM-DD')]।"""
    my = f"{MONTHS[today().month - 1]} {today().year}"
    seen, out = set(), []
    cut = today() - dt.timedelta(days=FRESH_DAYS)
    for q in CATS[cat]["q"]:
        try: items = agent._gnews(q.format(my=my), n)
        except Exception as e: print("gnews err", e); continue
        for t, link, pd in items:
            try: d = email.utils.parsedate_to_datetime(pd + " 00:00:00 +0000") if len(pd) <= 16 else email.utils.parsedate_to_datetime(pd)
            except Exception: d = None
            if d and d.replace(tzinfo=None) < cut: continue
            k = t[:60]
            if k in seen: continue
            seen.add(k); out.append((t, link, d.strftime("%Y-%m-%d") if d else ""))
    return out[:18]


def script(ai, cat):
    d0 = today(); ds = hdate(d0)
    c = CATS[cat]
    if cat == "motivation":
        p = (f"आज {ds} है। बिहार के प्रतियोगी परीक्षा/कॉलेज छात्रों के लिए 45 सेकंड का हिंदी मोटिवेशन Short। JSON दो: "
             '{"title": "छोटा शीर्षक (30 अक्षर तक)", "hook": "पहली पंक्ति जो रोके", '
             '"items": [{"head": "बिंदु का शीर्षक (25 अक्षर तक)", "lines": ["छोटी पंक्ति", "छोटी पंक्ति"], "say": "बोलने वाला वाक्य (2 वाक्य)"}], '
             '"end": "अंतिम प्रेरक पंक्ति"} ठीक 3 items। कोई झूठा आँकड़ा, नाम या उद्धरण मत गढ़ो; सच्ची, व्यावहारिक बातें (पढ़ाई की आदत, समय, हार न मानना)।')
        news = []
    else:
        news = fresh_news(cat)
        if not news: raise RuntimeError(f"{c['label']}: पिछले {FRESH_DAYS} दिनों की कोई ख़बर नहीं मिली")
        lst = "\n".join(f"{i}. [{dd}] {t}" for i, (t, _, dd) in enumerate(news, 1))
        p = (f"आज {ds} है। नीचे पिछले कुछ दिनों की ख़बरें हैं (बाएँ ख़बर की तारीख़):\n{lst}\n\n"
             f"इनमें से बिहार/हिंदी-भाषी छात्रों के सबसे काम के 3 '{c['label']}' चुनो और हिंदी Short बनाओ। JSON दो: "
             '{"title": "छोटा शीर्षक (30 अक्षर तक)", "hook": "पहली पंक्ति जो रोके", '
             '"items": [{"src": ख़बर-क्रमांक, "head": "नाम (25 अक्षर तक)", "lines": ["अंतिम तिथि: …", "योग्यता/पद: …", "आवेदन: … (आधिकारिक साइट का नाम)"], '
             '"say": "बोलने वाला 1-2 वाक्य, तारीख़ सहित"}], "end": "अंतिम पंक्ति"} '
             "नियम: सिर्फ़ ख़बर में लिखी बात; कोई तारीख़, संख्या या वेबसाइट मत गढ़ो। ख़बर में अंतिम तिथि न हो तो 'ख़बर: <ख़बर की तारीख़>' लिखो। "
             "जिसकी तारीख़ आज से पहले बीत चुकी, उसे मत चुनो। तारीख़ें हिंदी में (जैसे 20 दिसंबर 2026)।")
    d = ai(p, as_json=True)
    d = json.loads(d) if isinstance(d, str) else d
    items = [x for x in d.get("items", []) if x.get("head")][:3]
    if len(items) < 2: raise RuntimeError(f"{c['label']}: AI ने काम के अपडेट नहीं दिए")
    for x in items:
        k = x.get("src")
        if isinstance(k, int) and 1 <= k <= len(news): x["link"], x["date"] = news[k - 1][1], news[k - 1][2]
    return {"cat": cat, "date": ds, "title": d.get("title") or c["label"], "hook": d.get("hook") or c["label"],
            "items": items, "end": d.get("end") or "रोज़ ऐसे अपडेट के लिए सब्सक्राइब कीजिए।"}


def _wrap(draw, text, f, maxw):
    out, cur = [], ""
    for w in str(text).split():
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= maxw or not cur: cur = t
        else: out.append(cur); cur = w
    if cur: out.append(cur)
    return out


def card(c, date, head, lines, out, kicker=""):
    img = Image.new("RGB", (SW, SH)); px = img.load()
    for y in range(SH):
        k = y / SH; col = tuple(int(a + (b - a) * k) for a, b in zip(c["g1"], c["g2"]))
        for x in range(SW): px[x, y] = col
    img = img.convert("RGBA"); d = ImageDraw.Draw(img)
    d.rounded_rectangle((50, 90, SW - 50, 300), 36, fill=c["band"])
    thumb.ctext(img, SW // 2, 110, c["label"], thumb.fit(d, c["label"], "hi", SW - 160, 92, 50), c["bandt"])
    thumb.ctext(img, SW // 2, 215, date, thumb.font(54, "hi"), c["bandt"])
    y = 520
    if kicker:
        thumb.ctext(img, SW // 2, y, kicker, thumb.font(56, "hi"), "#ffeb3b", stroke=3, stroke_fill="#000"); y += 110
    fh = thumb.font(86, "hi")
    for ln in _wrap(d, head, fh, SW - 140)[:3]:
        thumb.ctext(img, SW // 2, y, ln, fh, "#ffffff", stroke=4, stroke_fill="#000"); y += 112
    y += 40
    fl = thumb.font(58, "hi", "Bold")
    for ln in lines[:4]:
        wl = _wrap(d, ln, fl, SW - 220)[:3]
        h = 82 * len(wl) + 40
        d.rounded_rectangle((70, y, SW - 70, y + h), 28, fill=(255, 255, 255, 235))
        yy = y + 20
        for w in wl:
            d.text((110, yy), w, font=fl, fill="#1a1a1a"); yy += 82
        y += h + 28
        if y > SH - 420: break
    d.rounded_rectangle((140, SH - 300, SW - 140, SH - 160), 70, fill="#ffd600")
    thumb.ctext(img, SW // 2, SH - 280, "सब्सक्राइब करें · Smart Exam Academy", thumb.fit(d, "सब्सक्राइब करें · Smart Exam Academy", "hi", SW - 340, 60, 34), "#b71c1c")
    img.convert("RGB").save(out); return out


def _seg(png, mp3, out, pad=0.35):
    tr = "silenceremove=start_periods=1:start_threshold=-45dB"
    media.run(["ffmpeg", "-y", "-loop", "1", "-i", png, "-i", mp3, "-filter_complex",
               f"[0:v]format=yuv420p[v];[1:a]{tr},areverse,{tr},areverse,apad=pad_dur={pad}[a]",
               "-map", "[v]", "-map", "[a]", "-shortest", "-r", "25", "-c:v", "libx264", "-preset", "veryfast",
               "-c:a", "aac", "-ar", "44100", "-ac", "2", out])
    return out


def make(ai, cat, voice="arjun"):
    s = script(ai, cat); c = CATS[cat]
    wd = tempfile.mkdtemp(prefix=f"news_{cat}_")
    segs = []
    def add(i, head, lines, say, kicker=""):
        png = card(c, s["date"], head, lines, f"{wd}/c{i}.png", kicker)
        mp3 = media.tts(say, f"{wd}/v{i}.mp3", voice) or f"{wd}/v{i}.mp3"
        segs.append(_seg(png, mp3, f"{wd}/g{i}.mp4"))
    add(0, s["hook"], [s["title"]], f"{s['hook']} आज {s['date']} के {c['label']}।")
    for i, x in enumerate(s["items"], 1):
        add(i, x["head"], [str(l) for l in x.get("lines", [])], x.get("say") or x["head"], kicker=f"{i}/{len(s['items'])}")
    add(9, s["end"], ["आवेदन से पहले आधिकारिक वेबसाइट पर ज़रूर जाँचें"] if cat != "motivation" else ["रोज़ नई प्रेरणा के लिए सब्सक्राइब करें"],
        f"{s['end']} " + ("आवेदन से पहले आधिकारिक वेबसाइट पर ज़रूर जाँच लीजिए। " if cat != "motivation" else "") + "ऐसे अपडेट रोज़ पाने के लिए सब्सक्राइब कीजिए।")
    open(f"{wd}/list.txt", "w").write("".join(f"file '{x}'\n" for x in segs))
    out = f"{wd}/short_{cat}.mp4"
    media.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", f"{wd}/list.txt", "-c", "copy", "-movflags", "+faststart", out])
    return out, s


def meta(s):
    """YouTube शीर्षक, विवरण, टैग।"""
    c = CATS[s["cat"]]
    title = f"{c['label']} {s['date']}: {s['title']}"[:90] + " #Shorts"
    lines = [f"{c['label']} — {s['date']}", ""]
    for i, x in enumerate(s["items"], 1):
        lines.append(f"{i}. {x['head']}")
        lines += [f"   {l}" for l in x.get("lines", [])]
        if x.get("date"): lines.append(f"   (ख़बर: {x['date']})")
    if s["cat"] != "motivation": lines += ["", "आवेदन से पहले आधिकारिक वेबसाइट/नोटिस ज़रूर जाँचें।"]
    lines += ["", "#SmartExamAcademy #BiharNews #Shorts"]
    tags = [c["label"], "Bihar", "Smart Exam Academy", "Sarkari Naukri" if s["cat"] == "job" else "Scholarship" if s["cat"] == "scholarship"
            else "Admission" if s["cat"] == "admission" else "Motivation"]
    return title, "\n".join(lines), tags
