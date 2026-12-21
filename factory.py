"""रोज़ के वीडियो (डिफ़ॉल्ट 2 लंबे + 1 Short) — हर वीडियो अलग GitHub runner पर बनता और YouTube पर अपलोड होता है।
(4 दिसंबर 2026 से 5 की जगह 2 लंबे: मुफ़्त AI की रोज़ की सीमा 5 वन-शॉट नहीं लिख पाती थी)
workflow: .github/workflows/daily6.yml
  python factory.py plan      → आज के काम (JSON) GITHUB_OUTPUT में; daily_state.json आगे बढ़ाता है
  env: LONG_COUNT (2), LONG_TIMES ("17:00,20:00"), SHORT_TIME ("12:30"), BA1_SET (JSON {"विषय": अगली-इकाई-index}), LONG_STAGGER_MIN
  python factory.py make JSON → एक वीडियो बनाओ, Drive + YouTube (तय समय पर Public)
"""
import json, os, sys, traceback
import datetime as dt
import bot, media, gdrive, youtube, autopilot, vlib, agent, shorts, newsshorts, explainer3d

DEFAULT_LONG_TIMES = ["17:00", "20:00", "21:00", "15:00", "13:00"]   # लंबे वीडियो किस समय Public हों (IST); बैच 06:10 IST पर शुरू
DEFAULT_SHORT_TIME = "12:30"


def _hhmm(t):
    h, m = map(int, t.strip().split(":")); assert 0 <= h < 24 and 0 <= m < 60
    return f"{h:02d}:{m:02d}"


def long_times():
    """LONG_COUNT (डिफ़ॉल्ट 2) लंबे वीडियो के Public-समय। LONG_TIMES="17:00,20:00" से बदल सकते हैं।"""
    n = max(0, min(5, int(os.environ.get("LONG_COUNT", "") or 2)))
    raw = [x for x in (os.environ.get("LONG_TIMES") or "").split(",") if x.strip()]
    times = [_hhmm(x) for x in raw] or list(DEFAULT_LONG_TIMES)
    for t in DEFAULT_LONG_TIMES:                                # कम दिए हों तो बाकी डिफ़ॉल्ट से
        if len(times) >= n: break
        if t not in times: times.append(t)
    return times[:n]


def short_time():
    return _hhmm(os.environ.get("SHORT_TIME") or DEFAULT_SHORT_TIME)


# रोज़ 4 अपडेट Shorts: नौकरी, स्कॉलरशिप, एडमिशन, मोटिवेशन (ताज़ा ख़बरों की तारीख़ों के साथ)। NEWS_SHORTS=0 → पुराना 1 क्विज़ Short
DEFAULT_NEWS_TIMES = ["08:00", "12:30", "16:00", "19:00"]
DEFAULT_X3D_TIMES = ["12:30", "19:00"]
def x3d_times():
    raw = [x for x in (os.environ.get("X3D_TIMES") or "").split(",") if x.strip()]
    t = [_hhmm(x) for x in raw] or list(DEFAULT_X3D_TIMES)
    return (t + DEFAULT_X3D_TIMES[len(t):])[:2]

def news_times():
    raw = [x for x in (os.environ.get("SHORT_TIMES") or "").split(",") if x.strip()]
    t = [_hhmm(x) for x in raw] or list(DEFAULT_NEWS_TIMES)
    return (t + DEFAULT_NEWS_TIMES[len(t):])[:4]

# BA सेमेस्टर-1 (बिहार के सभी विश्वविद्यालय, 4-वर्षीय CBCS) — सभी MJC-1 (मेजर) पेपर, इकाई 1 से अंत तक।
# रोज़ हर विषय की अगली एक इकाई का ~100 मिनट का वन-शॉट; जो विषय पूरा हो गया उसकी जगह सामान्य टॉपिक।
BA1 = [
    ("इतिहास", "MJC-1: Idea of Bharat (भारत की अवधारणा)", [
        "भारतवर्ष की अवधारणा — स्रोतों का सर्वेक्षण, भारतवर्ष की समझ, भारत के पर्यायवाची नामों की शाश्वतता, समय और स्थान की भारतीय अवधारणा, भारतीय साहित्य का गौरव (वेद, वेदांग, उपनिषद, महाकाव्य, जैन-बौद्ध साहित्य, स्मृति, पुराण)",
        "भारतीय ज्ञान परंपरा, कला और संस्कृति — लिपि और भाषा का विकास (ब्राह्मी, खरोष्ठी, संस्कृत, पालि, प्राकृत, अपभ्रंश), भारतीय कला-संस्कृति की विशेषताएँ, भारतीय शिक्षा व्यवस्था, नैतिकता और सामाजिक मूल्य व्यवस्था",
        "धर्म, दर्शन और वसुधैव कुटुंबकम — धर्म और दर्शन की भारतीय अवधारणा, वसुधैव कुटुंबकम (मनुष्य, परिवार, समाज, विश्व), राज्य-व्यवस्था और शासन: जनपद और स्थानीय प्रशासन (ग्राम स्वराज)",
        "विज्ञान, पर्यावरण और चिकित्सा विज्ञान — प्राचीन भारत में विज्ञान और प्रौद्योगिकी, पर्यावरण संरक्षण का भारतीय दृष्टिकोण, प्रारंभिक समाज में स्वास्थ्य चेतना: आयुर्वेद, योग और प्राकृतिक चिकित्सा",
        "भारतीय आर्थिक परंपराएँ — भारतीय आर्थिक चिंतन, भूमि, वन और कृषि की अवधारणा, उद्योग, आंतरिक व्यापार और वाणिज्य, समुद्री व्यापार",
    ]),
    ("राजनीति विज्ञान", "MJC-1: Understanding Political Theory (राजनीतिक सिद्धांत की समझ)", [
        "राजनीति क्या है — 'राजनीतिक' का सिद्धांतीकरण, राजनीति विज्ञान का अर्थ, प्रकृति और क्षेत्र, एक विषय के रूप में विकास: परंपरावाद, व्यवहारवाद और उत्तर-व्यवहारवाद, राजनीतिक सिद्धांत आज: पतन या पुनरुत्थान",
        "राजनीतिक सिद्धांत की विचारधाराएँ (उदारवादी, मार्क्सवादी, समाजवादी, अराजकतावादी) तथा राजनीतिक सिद्धांत के उपागम (आदर्शात्मक/मानकीय, ऐतिहासिक, कानूनी, संस्थागत और अनुभवजन्य)",
        "राज्य और संप्रभुता — राज्य के तत्व, उत्पत्ति और विकास, संप्रभुता: अर्थ और सिद्धांत (एकलवाद और बहुलवाद)",
        "स्वतंत्रता, समानता, न्याय, अधिकार और लोकतंत्र — लोकतंत्र का अर्थ, प्रकार (प्रत्यक्ष और अप्रत्यक्ष), सिद्धांत और संबंधित बहसें",
        "राजनीतिक सिद्धांत के आलोचनात्मक और समकालीन परिप्रेक्ष्य — नारीवाद, उत्तर-आधुनिकतावाद, पर्यावरणवाद और नव-उदारवाद",
    ]),
    ("भूगोल", "MJC-1: Geomorphology (भू-आकृति विज्ञान)", [
        "भू-आकृति विज्ञान की प्रकृति और क्षेत्र, पृथ्वी की उत्पत्ति: नीहारिका (Nebular), ज्वारीय (Tidal) और बिग बैंग सिद्धांत, पृथ्वी की आंतरिक संरचना",
        "भू-संतुलन (Isostasy): एयरी और प्रैट की अवधारणा, वेगनर का महाद्वीपीय विस्थापन सिद्धांत, प्लेट विवर्तनिकी (Plate Tectonics)",
        "पर्वत निर्माण: कोबर और होम्स के सिद्धांत, भूकंप और ज्वालामुखी",
        "भू-आकृतिक प्रक्रियाएँ: अपक्षय और अपरदन, अपरदन का सामान्य चक्र — डेविस और पेंक, स्थलरूपों का विकास: हिमनदीय, शुष्क (मरुस्थलीय) और कार्स्ट स्थलाकृति",
    ]),
    ("अर्थशास्त्र", "MJC-1: Introductory Microeconomics (परिचयात्मक व्यष्टि अर्थशास्त्र)", [
        "अर्थशास्त्र की विषय-वस्तु — अर्थशास्त्र की परिभाषा, आवश्यकता, क्षेत्र और पद्धतियाँ, प्रकृति और विषय-वस्तु, दुर्लभता और चयन की समस्या, अर्थव्यवस्था की केंद्रीय समस्याएँ",
        "माँग और पूर्ति — माँग के प्रकार और निर्धारक, माँग फलन, माँग का नियम और अपवाद, माँग-पूर्ति अनुसूची और वक्र, पूरक और स्थानापन्न वस्तुएँ, वक्रों का खिसकना, माँग-पूर्ति की लोच (निर्धारक, माप, उपयोग), उपभोक्ता की बचत; उपभोक्ता व्यवहार: गणनावाचक और क्रमवाचक उपयोगिता विश्लेषण (उदासीनता वक्र)",
        "फर्म और बाज़ार संरचना — फर्म की प्रकृति और उद्देश्य (लाभ अधिकतमकरण बनाम बिक्री अधिकतमकरण), फर्म और उद्योग का संतुलन (कुल और सीमांत विधि), लागत और आगम की अवधारणाएँ, बाज़ार का वर्गीकरण, समय तत्व, विभिन्न बाज़ार संरचनाओं की विशेषताएँ",
        "उत्पादन के साधनों का बाज़ार — श्रम बाज़ार, व्युत्पन्न माँग, सीमांत उत्पादकता, सीमांत आगम उत्पाद, श्रम की माँग, पीछे मुड़ता श्रम पूर्ति वक्र, कर नीति और श्रम पूर्ति, पूर्ण प्रतियोगी श्रम बाज़ार में मज़दूरी निर्धारण",
    ]),
    ("हिंदी", "MJC-1: हिंदी साहित्य का इतिहास — आदिकाल से रीतिकाल तक", [
        "हिंदी साहित्येतिहास दृष्टि: इतिहास और साहित्य का इतिहास, काल-विभाजन और नामकरण की समस्याएँ, आदिकालीन साहित्य: नामकरण और काल-निर्धारण, आदिकाल की राजनीतिक, सामाजिक, सांस्कृतिक और साहित्यिक पृष्ठभूमि",
        "आदिकालीन काव्य के विभिन्न रूप: सिद्ध-नाथ और जैन काव्य, रासो काव्य, लौकिक काव्य और अन्य काव्य; आदिकालीन काव्य की प्रमुख विशेषताएँ और प्रवृत्तियाँ",
        "भक्तिकालीन साहित्य की ऐतिहासिक पृष्ठभूमि, भक्तिकाव्य के दार्शनिक और सामाजिक आधार, हिंदी भक्तिकाव्य: अखिल भारतीय परिप्रेक्ष्य",
        "भक्तिकालीन काव्य की प्रमुख धाराएँ (संत, सूफ़ी, राम और कृष्ण भक्ति काव्य) और प्रवृत्तियाँ: उनके आपसी संबंध और वैशिष्ट्य",
        "रीतिकालीन काव्य: ऐतिहासिक पृष्ठभूमि, नामकरण और काल-निर्धारण, रीतिकाल की प्रमुख धाराएँ (रीतिबद्ध, रीतिसिद्ध, रीतिमुक्त) और प्रमुख कवि",
        "रीतिकालीन काव्य की भाषिक-साहित्यिक विशेषताएँ और प्रवृत्तियाँ, आदिकालीन और मध्यकालीन साहित्य का समग्र मूल्यांकन",
    ]),
]
BA1_LEVEL = "बिहार के विश्वविद्यालय (LNMU, BRABU, पटना, PPU आदि) — BA सेमेस्टर-1 मेजर (MJC-1) परीक्षा"


def ba1_topics(st, k, skip=()):
    """आज के लिए BA-1 के अधिकतम k वन-शॉट: बारी-बारी से — जिस विषय की सबसे कम इकाइयाँ बनी हैं वह पहले
    (बराबरी पर BA1 वाला क्रम); दिन में एक विषय की एक ही इकाई।"""
    pos = st.setdefault("ba1", {})
    st["ba1_prev"] = dict(pos)                                  # redo के लिए पिछली स्थिति
    left = [(pos.get(subj, 0), idx) for idx, (subj, _, units) in enumerate(BA1)
            if pos.get(subj, 0) < len(units) and subj not in skip]
    out = []
    for u, idx in sorted(left)[:k]:
        subj, paper, units = BA1[idx]
        out.append((f"BA सेमेस्टर-1 {subj} {paper} — इकाई {u + 1}: {units[u]}", BA1_LEVEL))
        pos[subj] = u + 1
    return out


def apply_ba1_set(st):
    """BA1_SET='{"इतिहास":0,"हिंदी":1}' — विषय की अगली इकाई (0 = इकाई 1) खुद तय करो (जो बना/नहीं बना उसके हिसाब से)।"""
    raw = (os.environ.get("BA1_SET") or "").strip()
    if not raw: return
    names = {s for s, _, _ in BA1}
    pos = st.setdefault("ba1", {})
    for subj, u in json.loads(raw).items():
        if subj not in names: raise ValueError(f"BA1_SET में अनजान विषय: {subj}")
        pos[subj] = max(0, int(u))


RUN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".github", "daily-run.json")


def push_inputs():
    """push से शुरू हुई दौड़: इनपुट .github/daily-run.json से (redo, long_count, long_times, short_time, ba1_set)।"""
    if os.environ.get("GITHUB_EVENT_NAME") != "push" or not os.path.exists(RUN_FILE): return
    d = json.load(open(RUN_FILE, encoding="utf-8"))
    for key, env in (("redo", "REDO_LAST"), ("long_count", "LONG_COUNT"), ("long_times", "LONG_TIMES"),
                     ("short_time", "SHORT_TIME"), ("short_times", "SHORT_TIMES"), ("x3d_times", "X3D_TIMES"), ("ba1_set", "BA1_SET")):
        v = d.get(key)
        if v in (None, ""): continue
        os.environ[env] = json.dumps(v, ensure_ascii=False) if isinstance(v, dict) else str(v)


def plan():
    push_inputs()
    st = bot.daily_state()
    today = (dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")
    LONG = long_times(); SHORT = short_time()
    SHORTS_ON = os.environ.get("SHORTS", "0") == "1"           # 2026-12-21 सोनू: अब Short नहीं, सिर्फ़ लंबे वीडियो (SHORTS=1 से वापस)
    need = len(LONG) + (1 if SHORTS_ON else 0)
    now = dt.datetime.utcnow().timestamp()
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule" and now - st.get("last_ts", 0) < 18 * 3600:
        print("पिछला बैच 18 घंटे के अंदर बना था (YouTube कोटा बचाने को यह दौड़ छोड़ी)")
        out = os.environ.get("GITHUB_OUTPUT")
        if out:
            with open(out, "a") as fh: fh.write("jobs=[]\n")
        return
    if os.environ.get("REDO_LAST", "no").lower() in ("yes", "1", "true", "haan", "हाँ"):
        st["i"] = max(0, st["i"] - need)                      # पिछली दौड़ के वही 6 टॉपिक दोबारा
        prev = st.get("ba1_prev")
        st["ba1"] = dict(prev) if prev is not None else {s: max(0, u - 1) for s, u in st.get("ba1", {}).items()}
    apply_ba1_set(st)
    if st["i"] + need > len(st["topics"]):                     # टॉपिक कम: नए खुद चुनो
        try:
            if not hasattr(autopilot, "new_topics"): raise RuntimeError("autopilot.new_topics नहीं है — पुराने टॉपिक दोहराएँगे")
            new = autopilot.new_topics(agent.simple, agent.web_search, done=st["topics"], k=max(10, need))
            if new: st["topics"] += new
        except Exception: traceback.print_exc()
    jobs = []
    # पिछली बार AI-सीमा से अधूरे रहे वन-शॉट पहले (उनका लिखा हिस्सा Drive पर है), फिर नई इकाइयाँ
    pend = pending_list()[:len(LONG)] if gdrive.enabled() else []
    ba = [(p["topic"], p.get("level") or BA1_LEVEL) for p in pend]
    if os.environ.get("BA1_SERIES", "1") == "1" and len(ba) < len(LONG):
        ba += ba1_topics(st, len(LONG) - len(ba), skip={p.get("subject") for p in pend})
    for k, (topic, level) in enumerate(ba):
        jobs.append({"n": k + 1, "kind": "oneshot", "topic": topic, "level": level, "publish": LONG[k]})
    for k, t in enumerate(LONG[len(ba):], len(ba)):
        i = st["i"] + k
        # सभी लंबे वीडियो ~90 मिनट के वन-शॉट (DAILY_STORY=1 हो तो हर तीसरा कहानी)
        kind = "story" if os.environ.get("DAILY_STORY") == "1" and (i + 1) % 3 == 0 else "oneshot"
        jobs.append({"n": k + 1, "kind": kind, "topic": st["topics"][i % len(st["topics"])], "publish": t})
    nx = int(os.environ.get("X3D_SHORTS", "2") or 0)
    if not SHORTS_ON:
        pass
    elif nx > 0:                                                 # रोज़ 1-2 3D-एनिमेशन वाले "कैसे/क्यों" Shorts (न्यूज़ Shorts की जगह)
        done = st.setdefault("x3d_done", [])
        for k, (topic, t) in enumerate(zip(explainer3d.pick_topics(agent.simple, done, min(nx, 2)), x3d_times())):
            done.append(topic)
            jobs.append({"n": len(LONG) + 1 + k, "kind": "x3d", "topic": topic, "publish": t})
    elif os.environ.get("NEWS_SHORTS", "0") == "1":
        for k, (cat, t) in enumerate(zip(newsshorts.ORDER, news_times())):
            jobs.append({"n": len(LONG) + 1 + k, "kind": "news", "cat": cat, "topic": newsshorts.CATS[cat]["label"], "publish": t})
    else:
        jobs.append({"n": need, "kind": "short", "topic": st["topics"][(st["i"] + len(LONG)) % len(st["topics"])],
                     "publish": SHORT})
    st["i"] += need; st["last"] = today; st["last_ts"] = now; bot.save_daily()
    if st.get("on", True):
        bot.send(bot.OWNER, f"⏰ आज ({today}) के {len(jobs)} वीडियो बन रहे हैं:\n" +
                 "\n".join(f"{j['n']}. {j['topic']} — {'3D Short' if j['kind'] == 'x3d' else 'Short' if j['kind'] in ('short', 'news') else 'कहानी' if j['kind']=='story' else 'वन-शॉट'} · {j['publish']} बजे Public" for j in jobs))
    else:
        jobs = []
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f: f.write("jobs=" + json.dumps(jobs, ensure_ascii=False) + "\n")
    print(json.dumps(jobs, ensure_ascii=False, indent=1))


PENDING_FILE = "oneshot_pending.json"


def _subj_of(topic):
    return next((s for s, _, _ in BA1 if f" {s} " in f" {topic} "), "")


def pending_list():
    try: return [p for p in (gdrive.read_json(PENDING_FILE) or []) if p.get("topic")]
    except Exception: traceback.print_exc(); return []


def pending_add(job):
    L = pending_list()
    if not any(p["topic"] == job["topic"] for p in L):
        L.append({"topic": job["topic"], "level": job.get("level", ""), "subject": _subj_of(job["topic"])})
        gdrive.write_json(PENDING_FILE, L)


def pending_remove(topic):
    L = pending_list()
    if any(p["topic"] == topic for p in L):
        gdrive.write_json(PENDING_FILE, [p for p in L if p["topic"] != topic])


def make(job):
    autopilot.state()["publish"] = job["publish"]            # सिर्फ़ इस runner के लिए (सहेजते नहीं)
    os.environ["JOB_N"] = str(job.get("n", ""))             # custom_thumbs/<तारीख>_<n>.jpg पहचानने को
    # लंबे वीडियो एक साथ AI पर न टूटें: दूसरा लंबा कुछ मिनट बाद शुरू (मिनट-वाली rate limit से बचाव)
    stag = float(os.environ.get("LONG_STAGGER_MIN", "0") or 0)
    if job["kind"] not in ("short", "news", "x3d") and stag > 0 and job.get("n", 1) > 1:
        import time; time.sleep(min(30, stag * (job["n"] - 1)) * 60)
    chat = bot.OWNER
    if job.get("level"):                                       # BA सिलेबस वाला स्तर make_oneshot तक पहुँचाओ
        _mo = media.make_oneshot
        media.make_oneshot = lambda ai, topic, **kw: _mo(ai, topic, **{"level": job["level"], **kw})
    if job["kind"] == "news":
        return make_news(job)
    if job["kind"] == "x3d":
        return make_x3d(job)
    if job["kind"] != "short":
        r = bot.produce(chat, job["kind"], job["topic"], auto=True)
        if job["kind"] == "oneshot":
            media._cache_io(media._oneshot_cache_name(job["topic"]), {})   # वीडियो बन गया — अधूरा-लिखा cache ख़ाली
            pending_remove(job["topic"])
        return r
    topic = job["topic"]
    bot.send(chat, f"📱 आज का Short: '{topic}'")
    out, sc, full = shorts.make(bot.gemini, topic)
    title = f"{sc['title']} #Shorts"
    desc = f"{topic} पर 5 सवालों का क्विज़। कितने सही हुए? कमेंट में बताइए।\n#SmartExamAcademy #GKQuiz #Shorts"
    tags = [topic, "Smart Exam Academy", "GK Quiz"]
    fid = bot.send_file(chat, out, "sendVideo", "video", f"📱 {title}"[:1000], always_drive=True, name=bot.vname(title))
    e = vlib.add(out, title, fid, desc, tags, shorts=True)
    if autopilot.state()["on"] and youtube.ready(): bot.do_upload(chat, e, auto=True)


def make_x3d(job):
    """3D-एनिमेशन Short: समय बीत चुका हो तो बनते ही Public।"""
    chat = bot.OWNER
    h, m = map(int, job["publish"].split(":"))
    n = autopilot.now(); t = n.replace(hour=h, minute=m, second=0, microsecond=0)
    if t - n < dt.timedelta(minutes=20): autopilot.state()["publish"] = ""
    bot.send(chat, f"🎬 आज का 3D Short: {job['topic']}")
    out, s = explainer3d.make(agent.simple, job["topic"], wd=f"/tmp/x3d_{job.get('n', 0)}")
    title, desc, tags = explainer3d.meta(s)
    fid = bot.send_file(chat, out, "sendVideo", "video", f"🎬 {title}"[:1000], always_drive=True, name=bot.vname(title))
    e = vlib.add(out, title, fid, desc, tags, shorts=True)
    if autopilot.state()["on"] and youtube.ready(): bot.do_upload(chat, e, auto=True)


def make_news(job):
    """अपडेट Short: समय बीत चुका हो (बैच देर से चला) तो अगले दिन नहीं — बनते ही Public, ताकि तारीख़ें ताज़ा रहें।"""
    chat = bot.OWNER
    h, m = map(int, job["publish"].split(":"))
    n = autopilot.now(); t = n.replace(hour=h, minute=m, second=0, microsecond=0)
    if t - n < dt.timedelta(minutes=20): autopilot.state()["publish"] = ""
    bot.send(chat, f"📱 आज का Short: {job['topic']}")
    out, s = newsshorts.make(bot.gemini, job["cat"])
    title, desc, tags = newsshorts.meta(s)
    fid = bot.send_file(chat, out, "sendVideo", "video", f"📱 {title}"[:1000], always_drive=True, name=bot.vname(title))
    e = vlib.add(out, title, fid, desc, tags, shorts=True)
    if autopilot.state()["on"] and youtube.ready(): bot.do_upload(chat, e, auto=True)


if __name__ == "__main__":
    if sys.argv[1] == "plan": plan()
    else:
        job = json.loads(sys.argv[2])
        try: make(job)
        except media.ScriptTooShort as e:
            try: pending_add(job)
            except Exception: traceback.print_exc()
            bot.send(bot.OWNER, f"⏸ वीडियो {job.get('n')} ({job.get('topic')}) अभी नहीं बनाया: {e}")
        except Exception as e:
            traceback.print_exc(); bot.send(bot.OWNER, f"⚠️ वीडियो {job.get('n')} ({job.get('topic')}) नहीं बना: {e}"); sys.exit(1)
