"""रोज़ का प्लान (2 लंबे + 1 Short): python3 -m unittest tests/test_factory_plan.py"""
import os, sys, tempfile, types, unittest, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("TELEGRAM_TOKEN", "x"); os.environ["DATA_DIR"] = tempfile.mkdtemp()
for name in ("media", "jobs", "notes", "news", "shorts", "weasyprint", "edge_tts", "vlib", "agent"):
    try: __import__(name)
    except Exception: sys.modules[name] = types.ModuleType(name)
import bot, gdrive, factory

SENT = []
bot.send = lambda chat, t, *a, **k: SENT.append(t)
gdrive.enabled = lambda: False
bot.save_daily = lambda: None
KEYS = ("LONG_COUNT", "LONG_TIMES", "SHORT_TIME", "BA1_SET", "REDO_LAST", "GITHUB_EVENT_NAME", "GITHUB_OUTPUT")


class Plan(unittest.TestCase):
    def setUp(self):
        for k in KEYS: os.environ.pop(k, None)
        bot._daily = {"on": True, "topics": [f"t{i}" for i in range(30)], "i": 0, "last": "",
                      "ba1": {"इतिहास": 0, "राजनीति विज्ञान": 0, "भूगोल": 0, "अर्थशास्त्र": 0, "हिंदी": 1}}
        bot.daily_state = lambda: bot._daily
        self.out = tempfile.mktemp(); os.environ["GITHUB_OUTPUT"] = self.out

    def jobs(self):
        line = [l for l in open(self.out, encoding="utf-8") if l.startswith("jobs=")][-1]
        return json.loads(line[5:])

    def test_default_two_long_one_short(self):
        factory.plan(); j = self.jobs()
        self.assertEqual([x["kind"] for x in j], ["oneshot", "oneshot", "short"])
        self.assertEqual([x["publish"] for x in j], ["17:00", "20:00", "12:30"])
        self.assertIn("इतिहास", j[0]["topic"]); self.assertIn("इकाई 1", j[0]["topic"])
        self.assertIn("राजनीति विज्ञान", j[1]["topic"])
        self.assertEqual(bot._daily["i"], 3)

    def test_rotation_next_day(self):
        factory.plan(); factory.plan(); j = self.jobs()
        self.assertIn("भूगोल", j[0]["topic"]); self.assertIn("अर्थशास्त्र", j[1]["topic"])
        factory.plan(); j = self.jobs()                    # अब सब इकाई 1 पर बराबर → फिर इतिहास इकाई 2
        self.assertIn("इतिहास", j[0]["topic"]); self.assertIn("इकाई 2", j[0]["topic"])

    def test_overrides(self):
        os.environ.update(LONG_TIMES="18:00, 20:30", SHORT_TIME="19:00", BA1_SET='{"इतिहास": 3, "हिंदी": 0}')
        factory.plan(); j = self.jobs()
        self.assertEqual([x["publish"] for x in j], ["18:00", "20:30", "19:00"])
        self.assertIn("राजनीति विज्ञान", j[0]["topic"]); self.assertIn("भूगोल", j[1]["topic"])

    def test_count_and_bad_subject(self):
        os.environ["LONG_COUNT"] = "3"; factory.plan(); self.assertEqual(len(self.jobs()), 4)
        os.environ["BA1_SET"] = '{"गणित": 0}'
        with self.assertRaises(ValueError): factory.plan()

    def test_push_inputs_from_run_file(self):
        os.environ["GITHUB_EVENT_NAME"] = "push"
        bot._daily["ba1"] = {}                               # फ़ाइल का ba1_set लागू हो
        factory.plan(); j = self.jobs()
        d = json.load(open(factory.RUN_FILE, encoding="utf-8"))
        self.assertEqual([x["publish"] for x in j][-1], d["short_time"])
        self.assertEqual(len(j), int(d["long_count"]) + 1)
        self.assertNotIn("हिंदी", j[0]["topic"] + j[1]["topic"])

    def test_schedule_guard(self):
        import time
        bot._daily["last_ts"] = time.time() - 3600; os.environ["GITHUB_EVENT_NAME"] = "schedule"
        factory.plan(); self.assertEqual(self.jobs(), [])


if __name__ == "__main__": unittest.main()
