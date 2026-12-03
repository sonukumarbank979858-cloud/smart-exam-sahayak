"""रोज़ के 6 वीडियो (5 लंबे + 1 Short) — हर वीडियो अलग GitHub runner पर, साथ-साथ बनता और YouTube पर अपलोड होता है।
workflow: .github/workflows/daily6.yml
  python factory.py plan      → आज के 6 काम (JSON) GITHUB_OUTPUT में; daily_state.json आगे बढ़ाता है
  python factory.py make JSON → एक वीडियो बनाओ, Drive + YouTube (तय समय पर Public)
"""
import json, os, sys, traceback
import datetime as dt
import bot, media, gdrive, youtube, autopilot, vlib, agent, shorts

LONG_TIMES = ["08:00", "11:00", "14:00", "17:00", "20:00"]   # लंबे वीडियो किस समय Public हों (IST)
SHORT_TIME = "19:00"


def plan():
    st = bot.daily_state()
    today = (dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")
    need = len(LONG_TIMES) + 1
    if os.environ.get("REDO_LAST", "no").lower() in ("yes", "1", "true", "haan", "हाँ"):
        st["i"] = max(0, st["i"] - need)                      # पिछली दौड़ के वही 6 टॉपिक दोबारा
    if st["i"] + need > len(st["topics"]):                     # टॉपिक कम: नए खुद चुनो
        try:
            new = autopilot.new_topics(agent.simple, agent.web_search, done=st["topics"], k=max(10, need))
            if new: st["topics"] += new
        except Exception: traceback.print_exc()
    jobs = []
    for k, t in enumerate(LONG_TIMES):
        i = st["i"] + k
        # सभी 5 लंबे वीडियो ~90 मिनट के वन-शॉट (DAILY_STORY=1 हो तो हर तीसरा कहानी)
        kind = "story" if os.environ.get("DAILY_STORY") == "1" and (i + 1) % 3 == 0 else "oneshot"
        jobs.append({"n": k + 1, "kind": kind, "topic": st["topics"][i % len(st["topics"])], "publish": t})
    jobs.append({"n": need, "kind": "short", "topic": st["topics"][(st["i"] + len(LONG_TIMES)) % len(st["topics"])],
                 "publish": SHORT_TIME})
    st["i"] += need; st["last"] = today; bot.save_daily()
    if st.get("on", True):
        bot.send(bot.OWNER, f"⏰ आज ({today}) के {need} वीडियो बन रहे हैं:\n" +
                 "\n".join(f"{j['n']}. {j['topic']} — {'Short' if j['kind']=='short' else 'कहानी' if j['kind']=='story' else 'वन-शॉट'} · {j['publish']} बजे Public" for j in jobs))
    else:
        jobs = []
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f: f.write("jobs=" + json.dumps(jobs, ensure_ascii=False) + "\n")
    print(json.dumps(jobs, ensure_ascii=False, indent=1))


def make(job):
    autopilot.state()["publish"] = job["publish"]            # सिर्फ़ इस runner के लिए (सहेजते नहीं)
    chat = bot.OWNER
    if job["kind"] != "short":
        return bot.produce(chat, job["kind"], job["topic"], auto=True)
    topic = job["topic"]
    bot.send(chat, f"📱 आज का Short: '{topic}'")
    out, sc, full = shorts.make(bot.gemini, topic)
    title = f"{sc['title']} #Shorts"
    desc = f"{topic} पर 5 सवालों का क्विज़। कितने सही हुए? कमेंट में बताइए।\n#SmartExamAcademy #GKQuiz #Shorts"
    tags = [topic, "Smart Exam Academy", "GK Quiz"]
    fid = bot.send_file(chat, out, "sendVideo", "video", f"📱 {title}"[:1000], always_drive=True, name=bot.vname(title))
    e = vlib.add(out, title, fid, desc, tags, shorts=True)
    if autopilot.state()["on"] and youtube.ready(): bot.do_upload(chat, e, auto=True)


if __name__ == "__main__":
    if sys.argv[1] == "plan": plan()
    else:
        job = json.loads(sys.argv[2])
        try: make(job)
        except Exception as e:
            traceback.print_exc(); bot.send(bot.OWNER, f"⚠️ वीडियो {job.get('n')} ({job.get('topic')}) नहीं बना: {e}"); sys.exit(1)
