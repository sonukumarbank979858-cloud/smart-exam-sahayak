"""मॉक टेस्ट क्विज़ (Day 8): Telegram quiz poll (type=quiz) एक-एक करके, जवाब poll_answer से, अंत में स्कोर कार्ड।
/quiz हिंदी साहित्य 10 · quiz इतिहास 15 · /quiz video (पिछले वीडियो के MCQ) · /quiz score · /quiz रोको
स्थिति और इतिहास data/quiz.json में, और उसकी कॉपी Google Drive (quiz_state.json) पर — रीस्टार्ट के बाद भी चलता क्विज़ जारी रहता है।"""
import json, os, re, threading, time, traceback
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
DATA = os.environ.get("DATA_DIR", "data")
FILE = os.path.join(DATA, "quiz.json")
DRIVE_NAME = "quiz_state.json"
LOCK = threading.RLock()
_DRIVE_LOCK = threading.Lock()

# Telegram sendPoll की सीमाएँ
Q_MAX, OPT_MAX, EXP_MAX = 300, 100, 200
DEFAULT_N, MAX_N = 10, 20
HISTORY_KEEP = 50

CMD = re.compile(r"^\s*/?(?:quiz|क्विज़|क्विज|क्वीज़|क्वीज|mock\s*test|मॉक\s*टेस्ट|मॉक टेस्ट|टेस्ट\s*लो)(?=\s|$)", re.I)
SCORE = re.compile(r"^(?:score|scores|स्कोर|रिज़ल्ट|रिजल्ट|result|history|मेरा स्कोर)$", re.I)
STOP = re.compile(r"^(?:stop|end|रोको|बंद|ख़त्म|खत्म|समाप्त|finish)$", re.I)
VIDEO = re.compile(r"^(?:video|वीडियो|last|पिछला|पिछले\s*वीडियो|पिछले\s*वीडियो\s*से|वीडियो\s*से|last\s*video)$", re.I)
LETTERS = "ABCD"

GEN_PROMPT = """तुम BA (LNMU) और प्रतियोगी परीक्षा (BPSC, SSC, बिहार पुलिस) के अनुभवी शिक्षक हो।
विषय: "{topic}"। इस पर {n} बहुविकल्पीय प्रश्न (MCQ) हिंदी (देवनागरी) में बनाओ — परीक्षा जैसे (PYQ-style), आसान/मध्यम/कठिन मिलाकर, तथ्य बिल्कुल सही।{avoid}
हर प्रश्न में ठीक 4 विकल्प, एक ही सही। सीमाएँ: प्रश्न 250 अक्षर तक, हर विकल्प 80 अक्षर तक, व्याख्या 1-2 छोटे वाक्य (150 अक्षर तक)।
विकल्पों के आगे A/B/क/ख न लिखो। सही विकल्प की जगह बदलते रहो।
JSON लौटाओ: {{"questions": [{{"q": "प्रश्न", "options": ["विकल्प1", "विकल्प2", "विकल्प3", "विकल्प4"], "answer": 0, "exp": "हिंदी में छोटी व्याख्या"}}]}}
answer = सही विकल्प का index (0-3)।"""


def now_ist():
    return datetime.now(IST)


# ---------------- सीमाएँ / सफ़ाई ----------------
def clip(s, n):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def clean_item(it):
    """AI/वीडियो का एक MCQ → {q, options[4], answer, exp} Telegram सीमाओं में; ख़राब हो तो None।"""
    if not isinstance(it, dict): return None
    q = it.get("q") or it.get("question") or ""
    opts = it.get("options") or []
    if not isinstance(opts, list): return None
    opts = [re.sub(r"^\s*\(?(?:[A-Da-d]|[कखगघ])\s*[\.\):]\s*", "", str(o)) for o in opts]
    opts = [clip(o, OPT_MAX) for o in opts if str(o).strip()]
    ans = it.get("answer", it.get("correct"))
    if ans is None and it.get("answer_letter"):
        L = str(it["answer_letter"]).strip().upper()[:1]
        ans = LETTERS.index(L) if L and L in LETTERS else None
    if isinstance(ans, str):
        a = ans.strip().upper()
        ans = LETTERS.index(a[0]) if a[:1] in LETTERS and len(a) <= 3 else (int(a) if a.isdigit() else None)
    exp = it.get("exp") or it.get("explanation") or it.get("explain") or ""
    if isinstance(exp, list): exp = " ".join(str(x) for x in exp)
    q = re.sub(r"^\s*(?:प्रश्न|Q)\s*\d*\s*[:：.)]\s*", "", str(q))
    if not q.strip() or len(opts) < 2 or len(opts) > 10 or not isinstance(ans, int) or not 0 <= ans < len(opts):
        return None
    if len(set(opts)) != len(opts): return None
    return {"q": clip(q, Q_MAX - 20), "options": opts, "answer": ans, "exp": clip(exp, EXP_MAX)}


def poll_payload(chat, item, k, total):
    """sendPoll के data (quiz mode, गैर-अनाम ताकि poll_answer आए)।"""
    q = clip(f"प्रश्न {k}/{total}: {item['q']}", Q_MAX)
    d = {"chat_id": chat, "question": q, "options": json.dumps([clip(o, OPT_MAX) for o in item["options"]], ensure_ascii=False),
         "type": "quiz", "correct_option_id": item["answer"], "is_anonymous": False}
    if item.get("exp"): d["explanation"] = clip(item["exp"], EXP_MAX)
    return d


# ---------------- आदेश समझना ----------------
def is_cmd(text):
    return bool(CMD.match(text or ""))


def parse_cmd(text):
    """('score'|'stop'|'video'|'help'|'topic', topic, n)"""
    rest = CMD.sub("", (text or "").strip(), count=1).strip(" :-|")
    rest = rest.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    if not rest: return ("help", "", 0)
    if SCORE.match(rest): return ("score", "", 0)
    if STOP.match(rest): return ("stop", "", 0)
    m = re.match(r"^(.*?)(?:^|[\s|,]+)(\d{1,2})\s*(?:प्रश्न|सवाल|questions?|q)?\s*$", rest, re.I)
    n = DEFAULT_N
    if m and m.group(1).strip():
        rest, n = m.group(1).strip(" |,"), int(m.group(2))
    elif m:
        return ("help", "", 0)
    n = max(1, min(MAX_N, n))
    if VIDEO.match(rest): return ("video", "", n)
    return ("topic", rest, n)


# ---------------- AI से प्रश्न ----------------
def generate(topic, n, ask):
    """ask(prompt) -> JSON string। n वैध प्रश्न (कम मिलें तो एक बार और माँगो)।"""
    out, seen = [], set()
    for attempt in range(3):
        need = n - len(out)
        if need <= 0: break
        avoid = ""
        if out: avoid = " ये प्रश्न दोबारा न दो: " + " | ".join(i["q"][:60] for i in out[-15:])
        try:
            raw = ask(GEN_PROMPT.format(topic=topic, n=need + (1 if attempt else 0), avoid=avoid))
            o = json.loads(raw)
        except Exception as e:
            print("quiz gen fail", e); continue
        lst = o.get("questions") if isinstance(o, dict) else o
        for it in lst or []:
            c = clean_item(it)
            if c and c["q"] not in seen:
                seen.add(c["q"]); out.append(c)
    return out[:n]


def from_script(sc, n=MAX_N):
    """पिछले वीडियो (last_script.json) की MCQ स्लाइड → क्विज़ प्रश्न।"""
    out = []
    for s in (sc or {}).get("slides", []):
        if s.get("kind") not in ("mcq", "mcq_q") and not s.get("answer_letter"): continue
        c = clean_item({"q": s.get("question"), "options": s.get("options"), "answer_letter": s.get("answer_letter"),
                        "exp": s.get("explain") or s.get("remember") or ""})
        if c: out.append(c)
        if len(out) >= n: break
    return out


# ---------------- स्थिति (लोकल + Drive) ----------------
_st = None
_drive_mod = None


def _drive():
    global _drive_mod
    if _drive_mod is None:
        try:
            import gdrive; _drive_mod = gdrive
        except Exception:
            _drive_mod = False
    try: return _drive_mod if (_drive_mod and _drive_mod.enabled()) else None
    except Exception: return None


def state():
    global _st
    with LOCK:
        if _st is None:
            _st = {"active": {}, "history": {}}
            got = None
            try:
                with open(FILE, encoding="utf-8") as f: got = json.load(f)
            except Exception: pass
            g = _drive()
            if g:
                try:
                    rem = g.read_json(DRIVE_NAME)
                    if isinstance(rem, dict) and (not got or rem.get("saved_at", 0) > got.get("saved_at", 0)): got = rem
                except Exception: traceback.print_exc()
            if isinstance(got, dict):
                _st["active"] = got.get("active") or {}; _st["history"] = got.get("history") or {}
                _st["saved_at"] = got.get("saved_at", 0)
        return _st


def reset(st=None):
    """टेस्ट के लिए: स्थिति दोबारा पढ़ो / बदलो।"""
    global _st
    _st = st


def _push():
    g = _drive()
    if not g: return
    with _DRIVE_LOCK:
        try:
            with LOCK: snap = json.loads(json.dumps(_st, ensure_ascii=False))
            g.write_json(DRIVE_NAME, snap)
        except Exception: traceback.print_exc()


def save():
    with LOCK:
        st = state(); st["saved_at"] = time.time()
        for k in list(st["history"]): st["history"][k] = st["history"][k][-HISTORY_KEEP:]
        os.makedirs(os.path.dirname(FILE) or ".", exist_ok=True)
        tmp = FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(st, f, ensure_ascii=False)
        os.replace(tmp, FILE)
    if _drive(): threading.Thread(target=_push, daemon=True).start()


# ---------------- क्विज़ चलाना ----------------
def start(chat, topic, items, send_poll, send, src="ai"):
    """नया क्विज़ शुरू करो (पुराना चल रहा हो तो वह बदल जाता है)।"""
    with LOCK:
        st = state()
        old = st["active"].pop(str(chat), None)
        st["active"][str(chat)] = {"topic": topic, "src": src, "items": items, "idx": 0, "answers": {},
                                   "polls": {}, "started": time.time()}
        save()
    if old: send(chat, f"ℹ️ पिछला क्विज़ ({old.get('topic')}) अधूरा छोड़कर नया शुरू किया।")
    send(chat, f"📝 मॉक टेस्ट: {topic} — {len(items)} प्रश्न\nहर प्रश्न का विकल्प चुनिए, अगला अपने-आप आएगा। बीच में रोकना हो तो: /quiz रोको")
    _send_current(chat, send_poll, send)


def _send_current(chat, send_poll, send):
    with LOCK:
        se = state()["active"].get(str(chat))
        if not se: return
        k = se["idx"]
        if k >= len(se["items"]): return
        data = poll_payload(chat, se["items"][k], k + 1, len(se["items"]))
    try:
        r = send_poll(data) or {}
        pid = ((r.get("result") or {}).get("poll") or {}).get("id")
        if not r.get("ok", True) or not pid:
            raise RuntimeError(r.get("description") or "poll id नहीं मिला")
    except Exception as e:
        traceback.print_exc()
        send(chat, f"⚠️ प्रश्न {k + 1} नहीं भेज पाया ({e}) — इसे छोड़कर आगे बढ़ रहा हूँ।")
        with LOCK:
            se = state()["active"].get(str(chat))
            if se: se["idx"] += 1; save()
        return _next_or_finish(chat, send_poll, send)
    with LOCK:
        se = state()["active"].get(str(chat))
        if se: se["polls"][pid] = k; save()


def _next_or_finish(chat, send_poll, send):
    with LOCK:
        se = state()["active"].get(str(chat))
        if not se: return
        done = se["idx"] >= len(se["items"])
    if done: finish(chat, send)
    else: _send_current(chat, send_poll, send)


def on_answer(pa, send_poll, send):
    """Telegram poll_answer update। हमारा क्विज़ था तो True।"""
    pid = pa.get("poll_id"); opts = pa.get("option_ids") or []
    with LOCK:
        st = state(); chat = se = None
        for c, s in st["active"].items():
            if pid in s.get("polls", {}): chat, se = c, s; break
        if not se: return False
        k = se["polls"][pid]
        if not opts or str(k) in se["answers"]: return True
        se["answers"][str(k)] = opts[0]
        if k == se["idx"]: se["idx"] += 1
        save()
    chat_id = int(chat) if str(chat).lstrip("-").isdigit() else chat
    _next_or_finish(chat_id, send_poll, send)
    return True


def score(se):
    """(सही, ग़लत, छोड़े, प्रतिशत, ग़लत प्रश्नों की सूची)"""
    items, ans = se["items"], se.get("answers", {})
    right, wrong_list, skipped = 0, [], 0
    for k, it in enumerate(items):
        a = ans.get(str(k))
        if a is None: skipped += 1
        elif a == it["answer"]: right += 1
        else: wrong_list.append((k, it, a))
    total = len(items)
    pct = round(100 * right / total, 1) if total else 0.0
    return right, len(wrong_list), skipped, pct, wrong_list


def grade(pct):
    return "🏆 शानदार!" if pct >= 90 else "👍 बहुत अच्छा" if pct >= 75 else "🙂 ठीक है, थोड़ा और अभ्यास" if pct >= 50 else "📖 दोबारा पढ़िए, फिर टेस्ट दीजिए"


def card(se):
    right, wrong, skipped, pct, wl = score(se)
    lines = [f"📊 स्कोर कार्ड — {se['topic']}",
             f"✅ सही: {right}   ❌ ग़लत: {wrong}" + (f"   ⏭ छोड़े: {skipped}" if skipped else ""),
             f"🎯 प्रतिशत: {pct}%  ({right}/{len(se['items'])})  {grade(pct)}"]
    if wl:
        lines.append("\n📌 ग़लत प्रश्नों के सही उत्तर:")
        for k, it, a in wl:
            lines.append(f"{k + 1}. {it['q']}\n   आपका: {it['options'][a] if 0 <= a < len(it['options']) else '?'}"
                         f"\n   ✔️ सही: {it['options'][it['answer']]}" + (f"\n   💡 {it['exp']}" if it.get("exp") else ""))
    return "\n".join(lines)


def finish(chat, send, stopped=False):
    with LOCK:
        st = state(); se = st["active"].pop(str(chat), None)
        if not se: return None
        right, wrong, skipped, pct, _ = score(se)
        st["history"].setdefault(str(chat), []).append({
            "date": now_ist().strftime("%d-%m-%Y %H:%M"), "topic": se["topic"], "n": len(se["items"]),
            "right": right, "wrong": wrong, "skipped": skipped, "pct": pct, "stopped": stopped})
        save()
    txt = card(se)
    if stopped: txt = "⏹ क्विज़ रोका गया (बचे प्रश्न 'छोड़े' में गिने)।\n" + txt
    for i in range(0, len(txt), 3900): send(chat, txt[i:i + 3900])
    return se


def history_text(chat):
    h = state()["history"].get(str(chat), [])
    if not h: return "अभी तक कोई क्विज़ नहीं दिया। शुरू करें: /quiz हिंदी साहित्य 10"
    last = h[-10:]
    avg = round(sum(x["pct"] for x in h) / len(h), 1); best = max(h, key=lambda x: x["pct"])
    lines = [f"📈 आपके क्विज़ (कुल {len(h)}) · औसत {avg}% · सबसे अच्छा {best['pct']}% ({best['topic']})", ""]
    for x in reversed(last):
        lines.append(f"• {x['date']} — {x['topic']}: {x['right']}/{x['n']} ({x['pct']}%)" + (" ⏹" if x.get("stopped") else ""))
    return "\n".join(lines)


USAGE = ("📝 मॉक टेस्ट क्विज़:\n• /quiz हिंदी साहित्य 10 (या: quiz इतिहास 15) — AI से प्रश्न, अधिकतम 20\n"
         "• /quiz video — पिछले बने वीडियो के MCQ से\n• /quiz score — पिछले स्कोर · /quiz रोको — बीच में ख़त्म")


def handle(chat, text, ask, send_poll, send, last_script=None, typing=None):
    """/quiz … आदेश। संभाला तो True। ask(prompt)->JSON, send_poll(data)->Telegram json, last_script()->dict।"""
    if not is_cmd(text): return False
    kind, topic, n = parse_cmd(text)
    if kind == "help": send(chat, USAGE); return True
    if kind == "score": send(chat, history_text(chat)); return True
    if kind == "stop":
        if not finish(chat, send, stopped=True): send(chat, "अभी कोई क्विज़ नहीं चल रहा।")
        return True
    if kind == "video":
        sc = None
        try: sc = last_script() if last_script else None
        except Exception: traceback.print_exc()
        items = from_script(sc, n)
        if not items:
            send(chat, "पिछले वीडियो में MCQ नहीं मिले। विषय बताइए: /quiz हिंदी साहित्य 10"); return True
        start(chat, "वीडियो: " + clip((sc or {}).get("title") or "पिछला वीडियो", 60), items, send_poll, send, src="video")
        return True
    if typing: typing()
    send(chat, f"⏳ '{topic}' पर {n} प्रश्न बना रहा हूँ…")
    items = generate(topic, n, ask)
    if not items:
        send(chat, "⚠️ अभी प्रश्न नहीं बन पाए (AI से जवाब ठीक नहीं आया)। थोड़ी देर बाद फिर लिखिए।"); return True
    if len(items) < n: send(chat, f"ℹ️ {n} में से {len(items)} पक्के प्रश्न बने, वही पूछ रहा हूँ।")
    start(chat, topic, items, send_poll, send)
    return True
