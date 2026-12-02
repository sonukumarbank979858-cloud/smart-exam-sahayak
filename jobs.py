"""नई भर्ती खुद ढूँढना: रोज़ वेब पर खोज, AI से नई भर्तियाँ निकालना, पहले से बताई हुई छोड़ना, मालिक को सूची भेजना।
वीडियो तभी बनेगा जब मालिक कहे: "भर्ती 2 वीडियो" """
import datetime as dt, json, re, traceback
import agent, gdrive

QUERIES = ["Bihar sarkari naukri new recruitment notification apply online this week",
           "BPSC BSSC Bihar Police new vacancy notification 2026",
           "new government job notification India apply online last date this week SSC railway bank"]
_st = None


def state():
    global _st
    if _st is None:
        _st = {"seen": [], "last": "", "time": "09:00", "on": True, "list": []}
        try:
            if gdrive.enabled():
                g = gdrive.read_json("jobs_state.json")
                if g: _st.update(g)
        except Exception: traceback.print_exc()
    return _st


def save():
    try:
        if gdrive.enabled(): gdrive.write_json("jobs_state.json", _st)
    except Exception: traceback.print_exc()


def key(j):
    return re.sub(r"\W+", "", (j.get("org", "") + j.get("post", "") + str(j.get("posts", ""))).lower())[:60]


def find():
    """नई भर्तियाँ (जो पहले नहीं बताई गईं) लौटाता है।"""
    st = state()
    raw = "\n\n".join(agent.web_search(q, 8) for q in QUERIES)
    today = (dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")
    prompt = f"""आज {today} है। नीचे खोज के नतीजे हैं। इनमें से सिर्फ़ असली, नई सरकारी भर्तियाँ निकालो जिनका आवेदन अभी खुला है या जल्द खुलेगा
(बिहार की भर्तियाँ पहले)। अनुमान मत लगाओ: जो बात नतीजों में नहीं लिखी, उसे "" छोड़ दो। परिणाम/एडमिट कार्ड नहीं, सिर्फ़ भर्ती।
JSON दो: {{"jobs": [{{"org": "संस्था (BPSC/SSC...)", "post": "पद का नाम हिंदी में", "posts": "कुल पद", "start": "आवेदन शुरू",
"last_date": "आखिरी तारीख", "eligibility": "योग्यता", "age": "आयु सीमा", "fee": "शुल्क", "salary": "वेतन",
"selection": "चयन प्रक्रिया", "url": "स्रोत लिंक"}}]}} अधिकतम 8।\n\n{raw[:14000]}"""
    try:
        jobs = agent.simple(prompt, as_json=True)
        if isinstance(jobs, str): jobs = json.loads(agent.extract_json(jobs, want_list_ok=True))
        jobs = jobs.get("jobs", []) if isinstance(jobs, dict) else jobs or []
    except Exception:
        traceback.print_exc(); return []
    new = [j for j in jobs if isinstance(j, dict) and j.get("post") and key(j) not in st["seen"]]
    return new


def fmt(jobs):
    out = ["🆕 नई भर्तियाँ मिलीं:"]
    for i, j in enumerate(jobs, 1):
        bits = [f"{i}. {j.get('org','')} — {j.get('post','')}" + (f" ({j['posts']} पद)" if j.get("posts") else "")]
        if j.get("last_date"): bits.append(f"   आखिरी तारीख: {j['last_date']}")
        if j.get("eligibility"): bits.append(f"   योग्यता: {j['eligibility']}")
        if j.get("url") and len(j["url"]) < 150: bits.append(f"   {j['url']}")
        out.append("\n".join(bits))
    out.append("\nवीडियो चाहिए तो लिखिए: भर्ती 1 वीडियो")
    return "\n\n".join(out)


def check(send, chat):
    st = state()
    jobs = find()
    if not jobs:
        send(chat, "आज कोई नई भर्ती नहीं मिली।"); return
    st["list"] = jobs
    st["seen"] = (st["seen"] + [key(j) for j in jobs])[-300:]
    save()
    send(chat, fmt(jobs))


def tick(send, owner):
    st = state()
    now = dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)
    today = now.strftime("%Y-%m-%d")
    if not st["on"] or st["last"] == today or now.strftime("%H:%M") < st["time"]: return
    st["last"] = today; save()
    check(send, owner)


def script(j):
    """भर्ती की जानकारी से चैनल-स्टाइल स्लाइड स्क्रिप्ट (सिर्फ़ मिली हुई बातें)।"""
    P = "पूरी जानकारी"
    name = f"{j.get('org','')} {j.get('post','')}".strip()
    def b(h, rows, img, rem=""):
        pts = [{"text": f"{a} : {v}", "say": f"{a} है {v}।"} for a, v in rows if v]
        return {"kind": "bullets", "part": P, "heading": h, "points": pts, "remember": rem, "image_prompt": img, "narration": h} if pts else None
    sl = [{"kind": "intro", "series": "सरकारी नौकरी अपडेट", "title": name + (f" : {j['posts']} पद" if j.get("posts") else ""),
           "heading": name, "points": [], "parts": ["मुख्य जानकारी और तारीखें", "योग्यता और आयु सीमा", "फ़ीस, वेतन और चयन"],
           "narration": f"नमस्कार दोस्तों, स्मार्ट एग्ज़ाम एकेडमी में आपका स्वागत है। {name} की नई भर्ती आई है। इस वीडियो में हम ये बातें जानेंगे।",
           "image_prompt": "Indian government office building with documents and graduation cap, illustration, no text"},
          b("मुख्य जानकारी और तारीखें", [("संस्था", j.get("org")), ("पद", j.get("post")), ("कुल पद", j.get("posts")),
             ("आवेदन शुरू", j.get("start")), ("आखिरी तारीख", j.get("last_date"))],
            "Calendar with deadline circled in red and alarm clock, illustration, no text", "आखिरी तारीख से पहले आवेदन करें"),
          b("योग्यता और आयु सीमा", [("योग्यता", j.get("eligibility")), ("आयु सीमा", j.get("age"))],
            "Graduate student holding degree certificate, illustration, no text"),
          b("फ़ीस, वेतन और चयन", [("आवेदन शुल्क", j.get("fee")), ("वेतन", j.get("salary")), ("चयन प्रक्रिया", j.get("selection"))],
            "Indian rupee coins and exam answer sheet, illustration, no text"),
          {"kind": "bullets", "part": "", "heading": "आज ही आवेदन करें!", "points": ["पूरी जानकारी आधिकारिक नोटिफिकेशन में देखें", "लाइक · शेयर · सब्सक्राइब"],
           "narration": "तो दोस्तों, आखिरी तारीख का इंतज़ार मत कीजिए। आवेदन से पहले आधिकारिक नोटिफिकेशन ज़रूर पढ़ें। वीडियो अच्छा लगा तो लाइक, शेयर और सब्सक्राइब कीजिए। धन्यवाद!",
           "image_prompt": "Happy Indian students celebrating with laptops, illustration, no text"}]
    return {"title": name, "chapter_label": name[:40], "slides": [s for s in sl if s]}


def enrich(j):
    """वीडियो से पहले स्रोत पेज पढ़कर खाली जानकारी भरो (सिर्फ़ पेज पर लिखी बातें)।"""
    try:
        page = agent.read_url(j["url"], 9000) if j.get("url") else ""
        if not page: return j
        p = f"""इस पेज से "{j.get('post','')}" ({j.get('org','')}) भर्ती की जानकारी निकालो। जो पेज पर नहीं लिखा, "" छोड़ो।
JSON: {{"posts":"","start":"","last_date":"","eligibility":"","age":"","fee":"","salary":"","selection":""}}\n\n{page}"""
        got = agent.simple(p, as_json=True)
        if isinstance(got, str): got = json.loads(agent.extract_json(got))
        for k, v in (got or {}).items():
            if v and not j.get(k): j[k] = v
    except Exception: traceback.print_exc()
    return j
