"""YouTube ऑटोपायलट (नकली YouTube/AI): python3 -m unittest tests/test_autopilot.py"""
import os, sys, tempfile, types, unittest, json
import datetime as dt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("TELEGRAM_TOKEN", "x"); os.environ["DATA_DIR"] = tempfile.mkdtemp()
for name in ("media", "jobs", "notes", "news", "shorts", "weasyprint", "edge_tts"):
    try: __import__(name)
    except Exception: sys.modules[name] = types.ModuleType(name)
import bot, autopilot, youtube, gdrive, vlib

SENT, UPS, REPLIES = [], [], []
send = lambda chat, t: SENT.append(t)
bot.tg = lambda method, **kw: (SENT.append(kw["data"]["text"]) if method == "sendMessage" else None) or {"ok": True}
gdrive.enabled = lambda: False
youtube.ready = lambda: True
def fake_up(path, title, desc="", tags=None, privacy="private", thumb=None, shorts=False, publish_at=None):
    UPS.append((title, privacy, publish_at)); return "VID", "https://youtu.be/VID"
youtube.upload = fake_up
youtube.my_channel = lambda: ("UCme", "UUme", "Smart Exam Academy", "1200")
COMMENTS = [{"id": "c1", "video": "v", "author": "राम", "text": "ध्वनि की चाल कितनी है?", "published": ""},
            {"id": "c2", "video": "v", "author": "spam", "text": "buy followers cheap", "published": ""}]
youtube.new_comments = lambda limit=30: list(COMMENTS)
youtube.reply = lambda pid, t: REPLIES.append((pid, t)) or "R"
now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
youtube.recent_videos = lambda n=15: [{"id": "a", "title": "प्रकाश One Shot", "published": now, "views": 500, "likes": 40, "comments": 3, "privacy": "public"},
                                      {"id": "b", "title": "ध्वनि", "published": "2026-01-01T00:00:00Z", "views": 90, "likes": 5, "comments": 0, "privacy": "private"}]
def fake_simple(prompt, as_json=False):
    if "content planner" in prompt: return json.dumps({"topics": ["प्रकाश", "बिहार की नदियाँ", "राष्ट्रीय आय"]})
    if "comments का जवाब" in prompt: return json.dumps({"replies": ["लगभग 343 मीटर/सेकंड (हवा में)।", "SKIP"]})
    return "• सुझाव"
O = bot.OWNER


class T(unittest.TestCase):
    def setUp(self):
        autopilot._st = None; SENT.clear(); UPS.clear(); REPLIES.clear()
        try: os.remove(autopilot.FILE)
        except Exception: pass

    def test_publish_time(self):
        IST = autopilot.IST
        utc, txt = autopilot.publish_at(dt.datetime(2026, 12, 2, 12, 10, tzinfo=IST))
        self.assertEqual(utc, "2026-12-02T12:30:00.000Z")
        utc, _ = autopilot.publish_at(dt.datetime(2026, 12, 2, 17, 50, tzinfo=IST))      # 20 मिनट से कम → कल
        self.assertEqual(utc, "2026-12-03T12:30:00.000Z")

    def test_auto_upload_scheduled(self):
        e = vlib.add("/tmp/x.mp4", "प्रकाश | One Shot")
        open("/tmp/x.mp4", "wb").write(b"v")
        bot.do_upload(O, e, auto=True)
        self.assertEqual(UPS[-1][1], "public"); self.assertTrue(UPS[-1][2].endswith("Z"))
        self.assertIn("अपने-आप Public होगा", SENT[-1])
        bot.do_upload(O, e)                                   # हाथ से 'अपलोड' — पहले जैसा Private
        self.assertEqual(UPS[-1][1:], ("private", None))

    def test_new_topics(self):
        t = autopilot.new_topics(fake_simple, lambda q, n=5: "news", done=["प्रकाश"])
        self.assertEqual(t, ["बिहार की नदियाँ", "राष्ट्रीय आय"])

    def test_comments_ask_then_send(self):
        autopilot.comments_tick(send, O, fake_simple, force=True)
        self.assertIn("343", SENT[-1]); self.assertIn("छोड़ें", SENT[-1]); self.assertEqual(REPLIES, [])
        self.assertTrue(autopilot.comments_cmd(send, O, "जवाब भेजो"))
        self.assertEqual(REPLIES, [("c1", "लगभग 343 मीटर/सेकंड (हवा में)।")])
        SENT.clear(); autopilot.comments_tick(send, O, fake_simple, force=True)
        self.assertIn("कोई नया comment नहीं", SENT[-1])          # दोबारा नहीं पूछता
        self.assertFalse(autopilot.comments_cmd(send, O, "जवाब भेजो"))

    def test_comments_custom_and_auto(self):
        autopilot.comments_tick(send, O, fake_simple, force=True)
        autopilot.comments_cmd(send, O, "जवाब 1: धन्यवाद! 343 m/s")
        self.assertEqual(REPLIES[-1], ("c1", "धन्यवाद! 343 m/s"))
        autopilot._st = None; os.remove(autopilot.FILE); REPLIES.clear()
        autopilot.command(send, O, "comments auto", fake_simple, None, {"topics": [], "i": 0})
        autopilot.comments_tick(send, O, fake_simple, force=True)
        self.assertEqual([r[0] for r in REPLIES], ["c1"])

    def test_scope_missing(self):
        def boom(limit=30): raise youtube.ScopeError("insufficient")
        old = youtube.new_comments; youtube.new_comments = boom
        try:
            autopilot.comments_tick(send, O, fake_simple, force=True)
            self.assertIn("youtube.force-ssl", SENT[-1]); n = len(SENT)
            autopilot.comments_tick(send, O, fake_simple, force=True); self.assertEqual(len(SENT), n)   # दिन में एक बार
        finally: youtube.new_comments = old

    def test_report_and_cmds(self):
        autopilot.report(send, O, fake_simple, force=True)
        r = SENT[-1]
        self.assertIn("1200", r); self.assertIn("नए वीडियो: 1", r); self.assertIn("प्रकाश One Shot — 👁 500", r); self.assertIn("Private", r)
        bot.handle({"chat": {"id": O}, "from": {"id": O}, "text": "/auto समय 19:30"})
        self.assertIn("19:30", SENT[-1]); self.assertEqual(autopilot.state()["publish"], "19:30")
        bot.handle({"chat": {"id": O}, "from": {"id": O}, "text": "auto"})
        self.assertIn("ऑटोपायलट: चालू", SENT[-1])


if __name__ == "__main__":
    unittest.main()
