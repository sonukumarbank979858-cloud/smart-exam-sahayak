"""काम 8 मॉक टेस्ट क्विज़ के टेस्ट (नकली AI/Telegram): python3.12 -m unittest tests/test_quiz.py"""
import json, os, sys, tempfile, types, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DATA_DIR"] = tempfile.mkdtemp()
import quiz

CHAT = 7413273768


def fake_ai(n_bad=0):
    """नकली AI: पहले कुछ ख़राब प्रश्न, फिर सही वाले।"""
    calls = []
    def ask(prompt):
        calls.append(prompt)
        qs = [{"q": "", "options": ["a", "b"], "answer": 0},                       # ख़ाली प्रश्न
              {"q": "दोहराए विकल्प?", "options": ["x", "x", "y", "z"], "answer": 1},   # एक जैसे विकल्प
              {"q": "ग़लत index?", "options": ["क", "ख", "ग", "घ"], "answer": 7}][:n_bad]
        base = len(calls) * 100
        qs += [{"q": f"प्रश्न {base + i}: 'गोदान' उपन्यास के लेखक कौन हैं? ({base + i})",
                "options": ["A) प्रेमचंद", "B) निराला", "C) प्रसाद", "D) महादेवी"], "answer": i % 4,
                "exp": "गोदान (1936) प्रेमचंद का अंतिम पूर्ण उपन्यास है।"} for i in range(12)]
        return json.dumps({"questions": qs}, ensure_ascii=False)
    ask.calls = calls
    return ask


class FakeTG:
    def __init__(self): self.polls, self.msgs, self.k = [], [], 0
    def send_poll(self, data):
        self.k += 1; self.polls.append(data)
        return {"ok": True, "result": {"poll": {"id": f"p{self.k}"}}}
    def send(self, chat, text): self.msgs.append(text)


class Parse(unittest.TestCase):
    def test_commands(self):
        self.assertEqual(quiz.parse_cmd("quiz हिंदी साहित्य 10"), ("topic", "हिंदी साहित्य", 10))
        self.assertEqual(quiz.parse_cmd("/quiz इतिहास"), ("topic", "इतिहास", 10))
        self.assertEqual(quiz.parse_cmd("मॉक टेस्ट भूगोल 50"), ("topic", "भूगोल", 20))     # अधिकतम 20
        self.assertEqual(quiz.parse_cmd("/quiz आधुनिक भारत | 15 प्रश्न"), ("topic", "आधुनिक भारत", 15))
        self.assertEqual(quiz.parse_cmd("/quiz भारत 1947")[1], "भारत 1947")                 # साल संख्या नहीं
        self.assertEqual(quiz.parse_cmd("/quiz score")[0], "score")
        self.assertEqual(quiz.parse_cmd("/quiz रोको")[0], "stop")
        self.assertEqual(quiz.parse_cmd("quiz video 5"), ("video", "", 5))
        self.assertEqual(quiz.parse_cmd("/quiz")[0], "help")
        self.assertFalse(quiz.is_cmd("quizzes are fun")); self.assertFalse(quiz.is_cmd("कल का टेस्ट कैसा था"))


class Limits(unittest.TestCase):
    def test_clip_and_payload(self):
        it = quiz.clean_item({"q": "क" * 500, "options": ["(A) " + "ख" * 150, "B. छोटा", "ग", "घ"], "answer_letter": "B",
                              "explain": ["व्याख्या " * 40, "दूसरा"]})
        self.assertEqual(it["answer"], 1)
        self.assertEqual(it["options"][1], "छोटा")                         # A/B. हटे
        d = quiz.poll_payload(CHAT, it, 3, 10)
        self.assertLessEqual(len(d["question"]), 300); self.assertTrue(d["question"].startswith("प्रश्न 3/10:"))
        self.assertTrue(all(len(o) <= 100 for o in json.loads(d["options"])))
        self.assertLessEqual(len(d["explanation"]), 200)
        self.assertEqual((d["type"], d["correct_option_id"], d["is_anonymous"]), ("quiz", 1, False))

    def test_bad_items(self):
        self.assertIsNone(quiz.clean_item({"q": "?", "options": ["a"], "answer": 0}))
        self.assertIsNone(quiz.clean_item({"q": "?", "options": ["a", "b"], "answer": 3}))
        self.assertIsNone(quiz.clean_item({"q": "?", "options": ["a", "a"], "answer": 0}))
        self.assertEqual(quiz.clean_item({"q": "?", "options": ["a", "b"], "answer": "B"})["answer"], 1)

    def test_generate_filters_and_caps(self):
        ask = fake_ai(n_bad=3)
        items = quiz.generate("हिंदी साहित्य", 20, ask)
        self.assertEqual(len(items), 20)                                  # कम मिले तो दोबारा माँगा
        self.assertGreaterEqual(len(ask.calls), 2)
        self.assertEqual(len({i["q"] for i in items}), 20)
        self.assertTrue(all(i["options"][0] == "प्रेमचंद" for i in items))

    def test_from_script(self):
        sc = {"title": "गोदान वन-शॉट", "slides": [
            {"kind": "term", "en": "x"},
            {"kind": "mcq", "question": "होरी किस उपन्यास का पात्र है?", "options": ["गोदान", "गबन", "निर्मला", "सेवासदन"],
             "answer_letter": "A", "explain": ["होरी गोदान का नायक है।"]},
            {"kind": "mcq", "question": "टूटा", "options": ["a", "b", "c", "d"], "answer_letter": ""}]}
        items = quiz.from_script(sc)
        self.assertEqual(len(items), 1); self.assertEqual(items[0]["answer"], 0)


class Flow(unittest.TestCase):
    def setUp(self):
        quiz.FILE = os.path.join(tempfile.mkdtemp(), "quiz.json"); quiz.reset(None)

    def test_full_quiz_and_score(self):
        tg = FakeTG()
        self.assertTrue(quiz.handle(CHAT, "quiz हिंदी साहित्य 4", fake_ai(), tg.send_poll, tg.send))
        self.assertEqual(len(tg.polls), 1)                                # एक-एक करके
        se = quiz.state()["active"][str(CHAT)]
        answers = []
        for k in range(4):
            correct = se["items"][k]["answer"]
            pick = correct if k < 3 else (correct + 1) % 4                # 3 सही, 1 ग़लत
            answers.append(pick)
            self.assertTrue(quiz.on_answer({"poll_id": f"p{k + 1}", "option_ids": [pick], "user": {"id": CHAT}}, tg.send_poll, tg.send))
        self.assertEqual(len(tg.polls), 4)
        card = tg.msgs[-1]
        self.assertIn("✅ सही: 3", card); self.assertIn("❌ ग़लत: 1", card); self.assertIn("75.0%", card)
        self.assertIn("सही उत्तर", card); self.assertIn("प्रेमचंद", card)
        self.assertNotIn(str(CHAT), quiz.state()["active"])
        # इतिहास फ़ाइल में और रीस्टार्ट (नई स्थिति पढ़ना) के बाद भी
        quiz.reset(None)
        quiz.handle(CHAT, "/quiz score", None, tg.send_poll, tg.send)
        self.assertIn("औसत 75.0%", tg.msgs[-1]); self.assertIn("3/4", tg.msgs[-1])

    def test_unknown_poll_and_duplicate_answer(self):
        tg = FakeTG()
        self.assertFalse(quiz.on_answer({"poll_id": "zzz", "option_ids": [0]}, tg.send_poll, tg.send))
        quiz.handle(CHAT, "/quiz इतिहास 2", fake_ai(), tg.send_poll, tg.send)
        quiz.on_answer({"poll_id": "p1", "option_ids": [0]}, tg.send_poll, tg.send)
        quiz.on_answer({"poll_id": "p1", "option_ids": [1]}, tg.send_poll, tg.send)   # दोबारा: अनदेखा
        self.assertEqual(len(tg.polls), 2)

    def test_resume_after_restart_and_stop(self):
        tg = FakeTG()
        quiz.handle(CHAT, "/quiz राजनीति विज्ञान 3", fake_ai(), tg.send_poll, tg.send)
        quiz.reset(None)                                                  # bot रीस्टार्ट: फ़ाइल से पढ़ो
        self.assertTrue(quiz.on_answer({"poll_id": "p1", "option_ids": [0]}, tg.send_poll, tg.send))
        self.assertEqual(len(tg.polls), 2)
        quiz.handle(CHAT, "/quiz रोको", None, tg.send_poll, tg.send)
        self.assertIn("रोका", tg.msgs[-1]); self.assertIn("छोड़े: 2", tg.msgs[-1])

    def test_video_quiz_and_empty(self):
        tg = FakeTG()
        sc = {"title": "मानव रोग", "slides": [{"kind": "mcq", "question": "मलेरिया किससे फैलता है?",
                                               "options": ["मादा एनोफ़िलीज़", "क्यूलेक्स", "एडीज़", "मक्खी"], "answer_letter": "A"}]}
        quiz.handle(CHAT, "/quiz video", None, tg.send_poll, tg.send, last_script=lambda: sc)
        self.assertEqual(len(tg.polls), 1); self.assertIn("मलेरिया", tg.polls[0]["question"])
        quiz.handle(CHAT, "/quiz video", None, tg.send_poll, tg.send, last_script=lambda: None)
        self.assertIn("MCQ नहीं मिले", tg.msgs[-1])

    def test_poll_send_failure_skips(self):
        tg = FakeTG(); bad = {"n": 0}
        def flaky(data):
            bad["n"] += 1
            if bad["n"] == 1: return {"ok": False, "description": "Bad Request"}
            return tg.send_poll(data)
        quiz.handle(CHAT, "/quiz भूगोल 2", fake_ai(), flaky, tg.send)
        self.assertTrue(any("नहीं भेज पाया" in m for m in tg.msgs)); self.assertEqual(len(tg.polls), 1)


if __name__ == "__main__":
    unittest.main()
