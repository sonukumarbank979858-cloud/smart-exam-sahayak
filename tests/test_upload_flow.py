"""अपलोड: सबसे नए 3 वीडियो दिखाना, नंबर चुनना, रीस्टार्ट के बाद भी याद। python3 -m unittest tests/test_upload_flow.py"""
import os, sys, tempfile, types, unittest, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("TELEGRAM_TOKEN", "x"); os.environ["DATA_DIR"] = tempfile.mkdtemp()
for name in ("media", "jobs", "notes", "news", "shorts", "youtube", "weasyprint", "edge_tts"):
    try: __import__(name)
    except Exception: sys.modules[name] = types.ModuleType(name)
import bot, vlib, gdrive

SENT, UPS = [], []
bot.tg = lambda method, **kw: (SENT.append(kw["data"]["text"]) if method == "sendMessage" else None) or {"ok": True}
gdrive.enabled = lambda: True
DRIVE = {"json": {}, "videos": [{"id": "OLDDRIVEID_aaaaaaaaaaaaaaa", "name": "video.mp4", "createdTime": "2026-12-01T10:00:00Z"}]}
gdrive.read_json = lambda n: DRIVE["json"].get(n)
gdrive.write_json = lambda n, d: DRIVE["json"].__setitem__(n, json.loads(json.dumps(d)))
gdrive.list_videos = lambda n=10: DRIVE["videos"]
def fake_dl(fid, out): open(out, "wb").write(b"v"); return out
gdrive.download = fake_dl
gdrive.upload = lambda *a, **k: ("THUMBID", "", "")
bot.youtube.ready = lambda: True
def fake_up(path, title, desc="", tags=None, privacy="private", thumb=None, shorts=False):
    UPS.append((path, title, privacy)); return "VID", "https://youtu.be/VID"
bot.youtube.upload = fake_up
bot.media.youtube_meta = lambda ai, t, topic, link="": {"title": t + " | One Shot", "description": "d", "tags": ["x"], "hashtags": ["a"]}
O = bot.OWNER
def say(text, reply=None):
    m = {"chat": {"id": O}, "from": {"id": O}, "text": text}
    if reply: m["reply_to_message"] = {"text": reply}
    bot.handle(m)

class T(unittest.TestCase):
    def test_flow(self):
        for i, t in enumerate(["भारतवर्ष की अवधारणा", "ध्वनि", "प्रकाश"]):
            p = f"/tmp/v{i}.mp4"; open(p, "wb").write(b"v")
            vlib.add(p, t, f"DRIVEID{i}_bbbbbbbbbbbbbbbbbb"); __import__("time").sleep(0.01)
        os.remove(vlib.FILE)                 # रीस्टार्ट: लोकल data गया, Drive से याद आए
        say("Upload")
        self.assertIn("कौन-सा वीडियो", SENT[-1]); self.assertIn("1. प्रकाश", SENT[-1])
        say("2")
        self.assertTrue(UPS[-1][1].startswith("ध्वनि")); self.assertIn("मैंने अपलोड कर दिया", SENT[-1])
        self.assertTrue(any(e.get("yt") for e in DRIVE["json"]["video_library.json"]))
        # पुराना वीडियो (लाइब्रेरी से पहले का) — उसके Drive-लिंक संदेश पर reply करके upload: सीधा अपलोड, उसी नाम से
        say("upload", reply="🎬 भारतीय ज्ञान परंपरा, कला एवं संस्कृति | One Shot\n📁 Google Drive: https://drive.google.com/file/d/OLDDRIVEID_aaaaaaaaaaaaaaa/view")
        self.assertEqual(UPS[-1][1], "भारतीय ज्ञान परंपरा, कला एवं संस्कृति | One Shot"); self.assertIn("मैंने अपलोड कर दिया", SENT[-1])
        self.assertTrue(UPS[-1][0].endswith("OLDDRIVEID_aaaaaaaaaaaaaaa.mp4")); self.assertEqual(UPS[-1][2], "private")
        # बिना नाम वाला पुराना वीडियो: शीर्षक पूछे, फिर उसी नाम से डाले
        DRIVE["videos"].append({"id": "NONAMEID_cccccccccccccccccc", "name": "video.mp4", "createdTime": "2026-12-03T10:00:00Z"})
        say("अपलोड"); self.assertIn("(बिना नाम का वीडियो)", SENT[-1])
        say("1"); self.assertIn("शीर्षक लिखिए", SENT[-1]); n = len(UPS)
        say("मानव रोग | One Shot"); self.assertEqual(UPS[-1][1], "मानव रोग | One Shot"); self.assertEqual(len(UPS), n + 1)
        TITLES = []
        bot.youtube.set_title = lambda vid, t, d="", tags=None: TITLES.append((vid, t)) or True
        bot.LAST_YT.clear()
        say("शीर्षक बदलो मानव रोग एवं स्वास्थ्य | One Shot")
        self.assertEqual(TITLES[-1], ("VID", "मानव रोग एवं स्वास्थ्य | One Shot")); self.assertIn("शीर्षक बदल दिया", SENT[-1])
        self.assertNotIn(O, bot.UP_WAIT)     # सूची खत्म — अगला '2' अपलोड नहीं करेगा
        self.assertFalse(bot.yt_pick(O, "2")); self.assertEqual(len(UPS), 3)

if __name__ == "__main__": unittest.main()
