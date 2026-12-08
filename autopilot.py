"""YouTube ऑटोपायलट: रोज़ का वीडियो अपने-आप YouTube पर (तय समय पर Public), टॉपिक ख़त्म हों तो नए ट्रेंडिंग टॉपिक,
comments के जवाब (यूज़र की हाँ से, या 'auto' पर खुद), हर रविवार views की रिपोर्ट।
/auto — स्थिति और आदेश।"""
import json, os, re, time, traceback
import datetime as dt
import gdrive, youtube

DATA = os.environ.get("DATA_DIR", "data")
FILE = os.path.join(DATA, "autopilot.json")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
DEFAULT = {"on": True, "publish": "18:00", "privacy": "public", "comments": "ask", "every_h": 3,
           "last_c": 0, "seen": [], "pending": [], "report_day": "", "scope_warned": "", "exam": "BA (LNMU), BPSC, SSC, बिहार पुलिस", "approve": False}
_st = None


def now():
    return dt.datetime.now(IST)


def state():
    global _st
    if _st is None:
        _st = dict(DEFAULT)
        got = None
        try: got = json.load(open(FILE))
        except Exception: pass
        if not got and gdrive.enabled():
            try: got = gdrive.read_json("autopilot.json")
            except Exception: traceback.print_exc()
        if isinstance(got, dict): _st.update(got)
    return _st


def save():
    os.makedirs(DATA, exist_ok=True)
    _st["seen"] = _st["seen"][-400:]
    json.dump(_st, open(FILE, "w"), ensure_ascii=False)
    try:
        if gdrive.enabled(): gdrive.write_json("autopilot.json", _st)
    except Exception: traceback.print_exc()


def publish_at(n=None):
    """अगला 'publish' समय (IST) → RFC3339 UTC। अभी से 20 मिनट से कम बचा हो तो अगले दिन।"""
    st = state(); n = n or now()
    if not st.get("publish"): return None
    h, m = map(int, st["publish"].split(":"))
    t = n.replace(hour=h, minute=m, second=0, microsecond=0)
    if t - n < dt.timedelta(minutes=20): t += dt.timedelta(days=1)
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"), t.strftime("%d-%m-%Y %I:%M %p")


# ---------------- टॉपिक ----------------
def new_topics(simple, web_search, done=(), k=10):
    """ताज़ा परीक्षाओं/ट्रेंड के हिसाब से k नए टॉपिक (पहले बने टॉपिक दोहराए नहीं)।"""
    st = state(); d = now().strftime("%B %Y")
    news = ""
    for q in (f"upcoming exams Bihar {d} BPSC SSC syllabus", f"LNMU BA exam {d}"):
        try: news += web_search(q, 5)[:2500] + "\n"
        except Exception: pass
    prompt = (f"तुम Smart Exam Academy (हिंदी YouTube, बिहार के छात्र: {st['exam']}) के content planner हो। आज {d}।\n"
              f"ताज़ा खबरें/परीक्षाएँ:\n{news[:5000]}\n\nपहले बन चुके टॉपिक (दोहराना नहीं): {', '.join(list(done)[-60:])}\n"
              f"आने वाली परीक्षाओं में पूछे जाने लायक, अभी ज़्यादा खोजे जा रहे {k} वीडियो टॉपिक दो — छोटे हिंदी नाम (जैसे 'मौर्य साम्राज्य', 'ध्वनि')। "
              'सिर्फ़ JSON: {"topics": ["...", "..."]}')
    try:
        out = json.loads(simple(prompt, as_json=True))
        got = out["topics"] if isinstance(out, dict) else out
        seen = {re.sub(r"\s+", "", t) for t in done}
        return [t.strip()[:60] for t in got if t and re.sub(r"\s+", "", t) not in seen][:k]
    except Exception:
        traceback.print_exc(); return []


# ---------------- comments ----------------
def draft_replies(simple, items):
    """हर comment का छोटा, विनम्र हिंदी जवाब (स्पैम/गाली पर 'SKIP')।"""
    txt = "\n".join(f"{i+1}. [{c['author']}] {c['text']}" for i, c in enumerate(items))
    prompt = ("तुम Smart Exam Academy YouTube चैनल (हिंदी, बिहार के छात्र) की ओर से comments का जवाब लिखते हो। "
              "हर comment का 1-2 लाइन का विनम्र, उपयोगी हिंदी जवाब दो; पढ़ाई का सवाल हो तो सही, छोटा उत्तर; पक्का पता न हो तो कहो कि अगले वीडियो/नोट्स में बताएँगे। "
              "कोई link, फ़ोन नंबर या वादा मत लिखो। स्पैम, गाली, या प्रचार हो तो जवाब 'SKIP'।\n\n" + txt +
              '\n\nसिर्फ़ JSON: {"replies": ["जवाब 1", "जवाब 2", ...]} (उसी क्रम में)')
    try:
        out = json.loads(simple(prompt, as_json=True))
        r = out["replies"] if isinstance(out, dict) else out
        return [str(x).strip() for x in r][:len(items)] + ["SKIP"] * max(0, len(items) - len(r))
    except Exception:
        traceback.print_exc(); return ["SKIP"] * len(items)


def scope_msg(send, chat):
    st = state(); today = now().strftime("%Y-%m-%d")
    if st.get("scope_warned") == today: return
    st["scope_warned"] = today; save()
    send(chat, "🔑 comments के जवाब और views रिपोर्ट के लिए YouTube की एक और अनुमति चाहिए। अभी का token सिर्फ़ अपलोड कर सकता है।\n"
               "नया YT_REFRESH_TOKEN बनाते समय scope में यह भी जोड़ें: https://www.googleapis.com/auth/youtube.force-ssl\n"
               "(अपलोड और रोज़ का वीडियो इसके बिना भी चलते रहेंगे।)")


def comments_tick(send, chat, simple, force=False):
    st = state()
    if not youtube.ready() or (st["comments"] == "off" and not force): return
    if not force and time.time() - st.get("last_c", 0) < st["every_h"] * 3600: return
    h = now().hour
    if not force and not (8 <= h < 22): return
    st["last_c"] = time.time(); save()
    try:
        items = [c for c in youtube.new_comments() if c["id"] not in st["seen"] and c["id"] not in {p["id"] for p in st["pending"]}][:10]
    except youtube.ScopeError:
        return scope_msg(send, chat)
    if not items:
        if force: send(chat, "💬 कोई नया comment नहीं जिसका जवाब बाकी हो।")
        return
    reps = draft_replies(simple, items)
    if st["comments"] == "auto":
        sent = 0
        for c, r in zip(items, reps):
            st["seen"].append(c["id"])
            if r.upper().startswith("SKIP"): continue
            try: youtube.reply(c["id"], r); sent += 1
            except youtube.ScopeError: save(); return scope_msg(send, chat)
            except Exception: traceback.print_exc()
        save(); return send(chat, f"💬 {sent} comments का जवाब दे दिया (auto)।")
    st["pending"] = [dict(c, reply=r) for c, r in zip(items, reps)]; save()
    rows = [f"{i}. 👤 {c['author']}: {c['text'][:200]}\n   ↪ {c['reply'] if not c['reply'].upper().startswith('SKIP') else '(छोड़ें — स्पैम/बेकार)'}"
            for i, c in enumerate(st["pending"], 1)]
    send(chat, "💬 नए comments और सुझाए जवाब:\n\n" + "\n\n".join(rows) +
         "\n\nलिखिए: 'जवाब भेजो' (सब), 'जवाब 1 3' (चुने हुए), 'जवाब 2: अपना जवाब', या 'जवाब छोड़ो'।")


def comments_cmd(send, chat, text):
    """'जवाब …' वाले संदेश। संभाला तो True।"""
    m = re.match(r"^\s*(?:जवाब|reply|jawab)\b\s*(.*)$", text, re.I | re.S)
    st = state()
    if not m or not st.get("pending"): return False
    arg = m.group(1).strip(); pend = st["pending"]
    if re.match(r"^(छोड़ो|छोड़ दो|chhodo|skip|रहने दो)", arg, re.I):
        st["seen"] += [p["id"] for p in pend]; st["pending"] = []; save()
        send(chat, "ठीक है, इन comments का जवाब नहीं भेजा।"); return True
    custom = re.match(r"^(\d+)\s*[:：-]\s*(.+)$", arg, re.S)
    if custom:
        i = int(custom.group(1)) - 1
        if 0 <= i < len(pend): pend[i]["reply"] = custom.group(2).strip(); pick = [i]
        else: send(chat, "यह नंबर सूची में नहीं है।"); return True
    elif re.match(r"^(भेजो|भेज दो|bhejo|send|सब)", arg, re.I) or not arg:
        pick = [i for i, p in enumerate(pend) if not p["reply"].upper().startswith("SKIP")]
    else:
        pick = [int(x) - 1 for x in re.findall(r"\d+", arg) if 0 < int(x) <= len(pend)]
    ok = 0
    for i in pick:
        p = pend[i]
        if p["reply"].upper().startswith("SKIP"): continue
        try: youtube.reply(p["id"], p["reply"]); ok += 1; p["done"] = True
        except youtube.ScopeError: scope_msg(send, chat); break
        except Exception as e: traceback.print_exc(); send(chat, f"⚠️ {i+1} का जवाब नहीं गया: {str(e)[:150]}")
    for p in pend:
        if p.get("done"): st["seen"].append(p["id"])
    st["pending"] = [p for p in pend if not p.get("done")] if custom else []
    if not custom: st["seen"] += [p["id"] for p in pend]
    save(); send(chat, f"✅ {ok} comments का जवाब YouTube पर भेज दिया।"); return True


# ---------------- हफ़्ते की रिपोर्ट ----------------
def report(send, chat, simple, force=False):
    st = state(); n = now()
    if not force and not (n.weekday() == 6 and n.hour >= 20 and st.get("report_day") != n.strftime("%Y-%m-%d")): return
    if not youtube.ready(): return
    st["report_day"] = n.strftime("%Y-%m-%d"); save()
    try:
        _, _, name, subs = youtube.my_channel()
        vids = youtube.recent_videos(20)
    except youtube.ScopeError:
        return scope_msg(send, chat)
    week = n - dt.timedelta(days=7)
    new = [v for v in vids if dt.datetime.fromisoformat(v["published"].replace("Z", "+00:00")) >= week]
    top = sorted(vids, key=lambda v: v["views"], reverse=True)[:5]
    lines = [f"📊 {name} — हफ़्ते की रिपोर्ट ({n.strftime('%d-%m-%Y')})", f"👥 सब्सक्राइबर: {subs}",
             f"🆕 इस हफ़्ते नए वीडियो: {len(new)}" + (f" (कुल views {sum(v['views'] for v in new)})" if new else ""), "", "🏆 सबसे ज़्यादा देखे गए (नए 20 में):"]
    lines += [f"{i}. {v['title'][:70]} — 👁 {v['views']} · 👍 {v['likes']} · 💬 {v['comments']}" + (" (Private)" if v["privacy"] == "private" else "")
              for i, v in enumerate(top, 1)]
    priv = [v for v in vids if v["privacy"] == "private"]
    if priv: lines.append(f"\n🔒 {len(priv)} वीडियो अभी Private हैं — Studio में Public करें तो views आएँगे।")
    try:
        tip = simple("इन YouTube आँकड़ों से हिंदी में 3 छोटे, ठोस सुझाव दो (अगले हफ़्ते कौन-से टॉपिक/कैसे शीर्षक), हर सुझाव एक लाइन, • से:\n"
                     + json.dumps(top, ensure_ascii=False))[:800]
        lines += ["", "💡 सुझाव:", tip.strip()]
    except Exception: traceback.print_exc()
    send(chat, "\n".join(lines))


def status():
    st = state()
    return ("🤖 YouTube ऑटोपायलट: " + ("चालू" if st["on"] else "बंद") + "\n"
            f"• रोज़ का वीडियो अपने-आप YouTube पर, {('Public होगा ' + st['publish'] + ' बजे IST') if st['publish'] else 'तुरंत (' + st['privacy'] + ')'}\n"
            f"• टॉपिक ख़त्म होने पर नए ट्रेंडिंग टॉपिक खुद चुनेगा\n"
            f"• हर अपलोड में थंबनेल + विवरण + अध्याय (timestamps) अपने-आप (/vidinfo से पहले देखें)\n"
            f"• comments: {'हर ' + str(st['every_h']) + ' घंटे, आपकी हाँ से' if st['comments'] == 'ask' else ('अपने-आप जवाब' if st['comments'] == 'auto' else 'बंद')}\n"
            f"• हर रविवार रात 8 बजे views रिपोर्ट\n"
            f"• हर सोमवार 9 बजे 10 नए आइडिया, कारण और स्रोत के साथ (/ideas, /idea 3)\n"
            f"• हर अपलोड पर 5 शीर्षक विकल्प + लोगों की खोज (शीर्षक बदलो 2)\n"
            f"• मंज़ूरी: {'चालू — आपकी /publish पर ही Public' if st.get('approve') else 'बंद — तय समय पर अपने-आप Public'}\n\n"
            "आदेश: /auto on | off · /auto मंज़ूरी on|off · /auto समय 18:00 · /auto तुरंत · /auto comments ask|auto|off · /auto comments (अभी देखो) · /auto report · /auto topics")


def command(send, chat, arg, simple, web_search, daily):
    st = state(); a = arg.strip()
    if not a: return send(chat, status())
    if a in ("on", "off", "चालू", "बंद"):
        st["on"] = a in ("on", "चालू"); save(); return send(chat, "ऑटोपायलट " + ("चालू ✅" if st["on"] else "बंद"))
    m = re.match(r"^(?:समय|time)\s*(\d{1,2})[:.](\d{2})$", a, re.I)
    if m:
        st["publish"] = f"{int(m.group(1)):02d}:{m.group(2)}"; save(); return send(chat, f"⏰ रोज़ का वीडियो {st['publish']} बजे IST Public होगा।")
    if a in ("तुरंत", "now-publish", "turant"):
        st["publish"] = ""; save(); return send(chat, "ठीक है, बनते ही अपलोड होगा।")
    m = re.match(r"^(?:मंज़ूरी|मंजूरी|manjuri|approve|approval)\s*(on|off|चालू|बंद)?$", a, re.I)
    if m:
        if m.group(1): st["approve"] = m.group(1).lower() in ("on", "चालू"); save()
        return send(chat, ("🔒 मंज़ूरी चालू: हर वीडियो Private अपलोड होगा, आप /publish लिखेंगे तभी Public।" if st.get("approve") else
                           "🔓 मंज़ूरी बंद: वीडियो तय समय पर अपने-आप Public होंगे।") + "\n(/auto मंज़ूरी on | off)")
    if a in ("public", "private", "unlisted"):
        st["privacy"] = a; save(); return send(chat, f"अपलोड: {a}")
    m = re.match(r"^comments?\s*(ask|auto|off)?$", a, re.I)
    if m:
        if m.group(1):
            st["comments"] = m.group(1).lower(); save(); return send(chat, f"💬 comments: {st['comments']}")
        return comments_tick(send, chat, simple, force=True)
    if a.startswith(("report", "रिपोर्ट")): return report(send, chat, simple, force=True)
    if a.startswith(("topics", "टॉपिक")):
        left = daily["topics"][daily["i"]:]
        return send(chat, "📚 आगे के टॉपिक:\n" + "\n".join(f"{i}. {t}" for i, t in enumerate(left[:15], 1)) if left else "टॉपिक ख़त्म — अगला वीडियो बनाते समय नए ट्रेंडिंग टॉपिक खुद चुनूँगा।")
    send(chat, status())
