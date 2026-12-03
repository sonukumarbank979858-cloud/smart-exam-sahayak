"""काम 9 रिमाइंडर के टेस्ट (IST, नकली Drive): python3.12 -m unittest tests/test_reminders.py"""
import json, os, sys, tempfile, unittest
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DATA_DIR"] = tempfile.mkdtemp()
import reminders

IST = reminders.IST
NOW = datetime(2026, 12, 3, 7, 13, tzinfo=IST)          # गुरुवार सुबह 7:13


def at(*a): return datetime(*a, tzinfo=IST)


class FakeDrive:
    def __init__(self, data=None): self.data, self.writes = data, 0
    def enabled(self): return True
    def read_json(self, name): return self.data
    def write_json(self, name, d): self.writes += 1; self.data = json.loads(json.dumps(d))


class Parse(unittest.TestCase):
    def p(self, t):
        self.assertTrue(reminders.is_reminder(t), t)
        r = reminders.parse(t, None, NOW); self.assertIsNotNone(r, t); self.assertNotIn("error", r, t); return r

    def test_examples_from_task(self):
        r = self.p("कल 8 बजे याद दिलाना पढ़ाई")
        self.assertEqual((r["due"], r["text"], r["repeat"]), (at(2026, 12, 4, 8, 0), "पढ़ाई", None))
        r = self.p("30 मिनट बाद याद दिलाना")
        self.assertEqual(r["due"], at(2026, 12, 3, 7, 43))
        r = self.p("हर रोज़ सुबह 6 बजे याद दिलाना")
        self.assertEqual((r["due"], r["repeat"]["type"], r["repeat"]["hm"]), (at(2026, 12, 4, 6, 0), "daily", "06:00"))

    def test_hinglish_english(self):
        r = self.p("remind me tomorrow at 9 pm to call didi")
        self.assertEqual((r["due"], r["text"]), (at(2026, 12, 4, 21, 0), "call didi"))
        r = self.p("in 10 minutes remind me tea"); self.assertEqual(r["due"], at(2026, 12, 3, 7, 23))
        r = self.p("कल शाम 5 बजे फॉर्म भरना याद दिलाना")
        self.assertEqual((r["due"], r["text"]), (at(2026, 12, 4, 17, 0), "फॉर्म भरना"))
        r = self.p("याद दिलाना परसों साढ़े 10 बजे परीक्षा")
        self.assertEqual(r["due"], at(2026, 12, 5, 10, 30))

    def test_ist_offset(self):
        r = self.p("कल 8 बजे याद दिलाना पढ़ाई")
        self.assertEqual(r["due"].utcoffset(), timedelta(hours=5, minutes=30))
        self.assertEqual(r["due"].timestamp(), datetime(2026, 12, 4, 2, 30, tzinfo=reminders.timezone.utc).timestamp())

    def test_not_reminders(self):
        for t in ("क्या तुम कल याद दिला सकते हो?", "मुझे याद है कल 5 बजे", "गोदान किसने लिखा"):
            self.assertFalse(reminders.is_reminder(t), t)

    def test_ai_fallback(self):
        ask = lambda p: json.dumps({"ok": True, "text": "दवा", "type": "once", "date": "2026-12-06", "time": "21:15"})
        r = reminders.parse("याद दिलाना शनिवार की रात सवा नौ के आसपास दवा", ask, NOW)
        self.assertEqual(r["due"], at(2026, 12, 6, 21, 15))


class Store(unittest.TestCase):
    def setUp(self):
        reminders.FILE = os.path.join(tempfile.mkdtemp(), "r.json")
        self.drive = FakeDrive(); reminders._drive_mod = self.drive

    def tearDown(self):
        reminders._drive_mod = None

    def test_list_delete_and_drive_copy(self):
        reminders.add(1, reminders.parse("कल 8 बजे याद दिलाना पढ़ाई", None, NOW))
        reminders.add(1, reminders.parse("हर रोज़ सुबह 6 बजे याद दिलाना उठना", None, NOW))
        reminders._push_drive()                                       # (thread के बिना पक्का)
        self.assertEqual(len(self.drive.data["items"]), 2)
        lst = reminders.listing(1, NOW)
        self.assertIn("1.", lst); self.assertIn("2.", lst); self.assertIn("🔁 रोज़ 06:00", lst)
        it = reminders.delete(1, 1); self.assertEqual(it["text"], "उठना")    # सबसे पहले वाला (6 बजे)
        self.assertIsNone(reminders.delete(1, 5))
        self.assertEqual(len(reminders.visible(1)), 1)

    def test_restore_from_drive_after_cache_loss_and_late_send(self):
        reminders.add(9, reminders.parse("कल 8 बजे याद दिलाना पढ़ाई", None, NOW))
        reminders._push_drive()
        os.remove(reminders.FILE)                                     # Actions cache खो गया
        self.assertEqual(reminders.restore(), "drive")
        self.assertEqual(len(reminders.load()["items"]), 1)
        back = at(2026, 12, 4, 8, 40).timestamp()                     # bot 8:40 पर वापस आया
        sent = []; reminders.tick(lambda c, m: sent.append((c, m)), now_ts=back)
        self.assertEqual(len(sent), 1); self.assertIn("(देर से)", sent[0][1]); self.assertIn("08:00", sent[0][1])
        sent.clear(); reminders.tick(lambda c, m: sent.append(m), now_ts=back + 20)
        self.assertEqual(sent, [])                                    # दोबारा नहीं

    def test_restore_prefers_newer(self):
        reminders.add(1, reminders.parse("कल 8 बजे याद दिलाना पढ़ाई", None, NOW))
        old = {"items": [], "next_id": 1, "saved_at": 1}
        self.assertEqual(reminders.restore(remote=old), "local")       # लोकल नई है
        self.assertEqual(len(reminders.load()["items"]), 1)
        newer = {"items": [], "next_id": 5, "saved_at": 9e12}
        self.assertEqual(reminders.restore(remote=newer), "drive")
        self.assertEqual(reminders.load()["next_id"], 5)

    def test_on_time_daily_repeats(self):
        r = reminders.parse("हर रोज़ सुबह 6 बजे याद दिलाना उठना", None, NOW); reminders.add(2, r)
        sent = []; reminders.tick(lambda c, m: sent.append(m), now_ts=at(2026, 12, 4, 6, 0, 10).timestamp())
        self.assertEqual(len(sent), 1); self.assertNotIn("देर से", sent[0])
        nxt = reminders.load()["items"][0]["due"]
        self.assertEqual(datetime.fromtimestamp(nxt, IST), at(2026, 12, 5, 6, 0))


if __name__ == "__main__":
    unittest.main()
