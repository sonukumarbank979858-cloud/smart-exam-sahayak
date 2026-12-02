"""Day 2/3 skills के टेस्ट: python3.12 -m unittest tests/test_new_skills.py"""
import json, os, random, sys, tempfile, unittest
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TMP = tempfile.mkdtemp(); os.environ["DATA_DIR"] = TMP
import formdocs, reminders
from PIL import Image, ImageDraw

IST = reminders.IST
NOW = datetime(2026, 12, 2, 10, 1, tzinfo=IST)          # बुधवार


def noisy(path, w, h, seed=1):
    random.seed(seed)
    im = Image.effect_noise((w, h), 60).convert("RGB")
    d = ImageDraw.Draw(im)
    for _ in range(200):
        x, y = random.randrange(w), random.randrange(h)
        d.ellipse([x, y, x + random.randrange(5, 200), y + random.randrange(5, 200)],
                  fill=tuple(random.randrange(256) for _ in range(3)))
    im.save(path, quality=95); return path


class FormDocs(unittest.TestCase):
    def test_parse(self):
        s = formdocs.parse_doc_command("फ़ोटो 20-50kb 200x230")
        self.assertEqual((s["kind"], s["min_kb"], s["max_kb"], s["w"], s["h"]), ("photo", 20, 50, 200, 230))
        s = formdocs.parse_doc_command("signature 10-20kb 140x60")
        self.assertEqual((s["kind"], s["w"], s["h"], s["mode"]), ("sign", 140, 60, "pad"))
        s = formdocs.parse_doc_command("photo ssc"); self.assertEqual((s["max_kb"], s["w"]), (50, 276))
        s = formdocs.parse_doc_command("sign bpsc"); self.assertEqual((s["max_kb"], s["w"], s["h"]), (15, 220, 100))
        s = formdocs.parse_doc_command("हस्ताक्षर 20 से 30 kb"); self.assertEqual((s["min_kb"], s["max_kb"], s["w"]), (20, 30, None))
        s = formdocs.parse_doc_command("फोटो 100kb 300×400 सफ़ेद"); self.assertEqual((s["max_kb"], s["w"], s["mode"]), (100, 300, "pad"))
        self.assertIsNone(formdocs.parse_doc_command("फ़ोटो"))
        self.assertIsNone(formdocs.parse_doc_command("फ़ोटो में क्या लिखा है"))

    def test_photo_target(self):
        src = noisy(os.path.join(TMP, "big.jpg"), 3000, 2000)
        for spec_txt in ("फ़ोटो 20-50kb 200x230", "photo ssc", "photo ibps"):
            spec = formdocs.parse_doc_command(spec_txt)
            p, info = formdocs.make_form_image(src, spec, TMP)
            im = Image.open(p); kb = os.path.getsize(p) / 1024
            self.assertEqual(im.size, (spec["w"], spec["h"])); self.assertEqual(im.format, "JPEG")
            self.assertTrue(spec["min_kb"] <= kb <= spec["max_kb"], (spec_txt, kb)); self.assertTrue(info["ok"])

    def test_signature_small_padded(self):
        src = os.path.join(TMP, "sig.png")
        im = Image.new("RGBA", (800, 300), (0, 0, 0, 0)); ImageDraw.Draw(im).line([(50, 200), (300, 80), (700, 220)], fill=(0, 0, 120, 255), width=8)
        im.save(src)
        spec = formdocs.parse_doc_command("signature 10-20kb 140x60")
        p, info = formdocs.make_form_image(src, spec, TMP)
        kb = os.path.getsize(p) / 1024; out = Image.open(p); out.load()
        self.assertEqual(out.size, (140, 60)); self.assertTrue(10 <= kb <= 20, kb)
        self.assertEqual(out.getpixel((2, 2)), (255, 255, 255))     # पारदर्शी → सफ़ेद

    def test_kb_only(self):
        src = noisy(os.path.join(TMP, "big2.jpg"), 4000, 3000, 2)
        spec = formdocs.parse_doc_command("फ़ोटो 100kb")
        p, info = formdocs.make_form_image(src, spec, TMP)
        self.assertLessEqual(os.path.getsize(p) / 1024, 100)

    def test_pdf_build_compress_merge(self):
        imgs = [noisy(os.path.join(TMP, f"pg{i}.jpg"), 2480, 3508, i) for i in range(3)]
        imgs.append(noisy(os.path.join(TMP, "land.jpg"), 3508, 2480, 9))
        pdf = formdocs.images_to_pdf(imgs, os.path.join(TMP, "scan.pdf"), clean=True)
        self.assertGreater(os.path.getsize(pdf), 0)
        import subprocess
        info = subprocess.run(["pdfinfo", "-f", "1", "-l", "4", pdf], capture_output=True, text=True).stdout
        self.assertRegex(info, r"Pages:\s+4\n")
        self.assertRegex(info, r"Page\s+4 size:\s+841\.\d+ x 595")           # चौड़ी फ़ोटो → आड़ा A4
        big = formdocs.images_to_pdf(imgs, os.path.join(TMP, "big.pdf"))
        out, kb, method, ok = formdocs.compress_pdf(big, os.path.join(TMP, "small.pdf"), 200)
        self.assertTrue(ok, (kb, method)); self.assertLessEqual(os.path.getsize(out) / 1024, 200)
        m = formdocs.merge_pdfs([pdf, out], os.path.join(TMP, "merged.pdf"))
        self.assertRegex(subprocess.run(["pdfinfo", m], capture_output=True, text=True).stdout, r"Pages:\s+8\n")

    def test_compress_without_ghostscript(self):
        imgs = [noisy(os.path.join(TMP, f"q{i}.jpg"), 2480, 3508, i + 20) for i in range(2)]
        big = formdocs.images_to_pdf(imgs, os.path.join(TMP, "big2.pdf"))
        real = formdocs._gs; formdocs._gs = lambda *a: False
        try: out, kb, method, ok = formdocs.compress_pdf(big, os.path.join(TMP, "small2.pdf"), 150)
        finally: formdocs._gs = real
        self.assertTrue(ok, (kb, method)); self.assertIn("dpi", method)

    def test_parse_kb(self):
        self.assertEqual(formdocs.parse_kb("pdf छोटा 200kb"), 200)
        self.assertEqual(formdocs.parse_kb("pdf छोटा 1 mb"), 1024)


class Parse(unittest.TestCase):
    def p(self, t):
        r = reminders.parse(t, None, NOW); self.assertIsNotNone(r, t); self.assertNotIn("error", r, t); return r

    def test_cases(self):
        cases = [
            ("याद दिलाना कल 10 बजे दवा लेना", datetime(2026, 12, 3, 10, 0), "दवा लेना", None),
            ("हर दिन 7 बजे पढ़ाई", datetime(2026, 12, 3, 7, 0), "पढ़ाई", "daily"),
            ("30 मिनट बाद पानी", datetime(2026, 12, 2, 10, 31), "पानी", None),
            ("याद दिलाना परसों शाम 6 बजे फ़ॉर्म भरना", datetime(2026, 12, 4, 18, 0), "फ़ॉर्म भरना", None),
            ("याद दिलाओ हर सोमवार सुबह 8 बजे टेस्ट", datetime(2026, 12, 7, 8, 0), "टेस्ट", "weekly"),
            ("/remind शाम 6 बजे क्रिकेट", datetime(2026, 12, 2, 18, 0), "क्रिकेट", None),
            ("याद दिलाना 6 बजे चाय", datetime(2026, 12, 2, 18, 0), "चाय", None),
            ("रिमाइंडर रात 10 बजे सोना", datetime(2026, 12, 2, 22, 0), "सोना", None),
            ("अलार्म कल सुबह 5 बजे उठना", datetime(2026, 12, 3, 5, 0), "उठना", None),
            ("/remind 5 दिसंबर 11:30 परीक्षा", datetime(2026, 12, 5, 11, 30), "परीक्षा", None),
            ("याद दिलाना साढ़े 9 बजे रात खाना", datetime(2026, 12, 2, 21, 30), "खाना", None),
            ("remind me tomorrow 7 pm call papa", datetime(2026, 12, 3, 19, 0), "call papa", None),
            ("याद दिलाना कल दोपहर 2 बजे बैंक जाना", datetime(2026, 12, 3, 14, 0), "बैंक जाना", None),
            ("याद दिलाना शुक्रवार को 4 बजे शाम फीस", datetime(2026, 12, 4, 16, 0), "फीस", None),
            ("2 घंटे बाद खाना", datetime(2026, 12, 2, 12, 1), "खाना", None),
            ("याद दिलाना कल १० बजे दवा", datetime(2026, 12, 3, 10, 0), "दवा", None),
            ("रोज़ रात 9 बजे revision", datetime(2026, 12, 2, 21, 0), "revision", "daily"),
            ("हर 2 घंटे पानी पीना", datetime(2026, 12, 2, 12, 1), "पानी पीना", "interval"),
        ]
        for t, want, txt, rep in cases:
            r = self.p(t)
            self.assertEqual(r["due"].replace(tzinfo=None), want, t)
            self.assertEqual(r["text"], txt, t)
            self.assertEqual((r["repeat"] or {}).get("type"), rep, t)
        self.assertTrue(self.p("अलार्म कल सुबह 5 बजे उठना")["alarm"])

    def test_past_and_unknown(self):
        self.assertIn("error", reminders.parse("याद दिलाना आज सुबह 8 बजे दवा", None, NOW))
        self.assertIsNone(reminders.parse("याद दिलाना कुछ भी", None, NOW))
        r = reminders.parse("याद दिलाना शनिवार फीस जमा", None, NOW)       # दिन है, समय नहीं, AI नहीं → सुबह 9
        self.assertEqual(r["due"].replace(tzinfo=None), datetime(2026, 12, 5, 9, 0)); self.assertTrue(r["guessed"])

    def test_detect(self):
        for t in ("याद दिलाना कल 10 बजे दवा लेना", "हर दिन 7 बजे पढ़ाई", "30 मिनट बाद पानी", "/remind कल 5 बजे", "अलार्म 5 बजे"):
            self.assertTrue(reminders.is_reminder(t), t)
        self.assertIsNone(reminders.parse_regex("हर दिन 2 घंटे पढ़ाई", NOW, strict=True))
        for t in ("कल 10 बजे क्या है?", "हर दिन पढ़ाई कैसे करें?", "हर दिन 2 घंटे पढ़ाई कैसे करें", "नमस्ते", "photo ssc"):
            self.assertFalse(reminders.is_reminder(t), t)

    def test_ai_parse(self):
        ask = lambda prompt: json.dumps({"ok": True, "text": "माँ को फ़ोन", "type": "once", "date": "2026-12-06", "time": "19:30",
                                         "weekdays": [], "every_minutes": None, "after_minutes": None, "alarm": False})
        r = reminders.parse("याद दिलाना इस शनिवार की शाम साढ़े सात माँ को फ़ोन", ask, NOW)
        self.assertEqual(r["due"].replace(tzinfo=None), datetime(2026, 12, 6, 19, 30))
        bad = lambda prompt: '{"ok": true, "time": "25:99", "type": "once"}'
        self.assertIsNone(reminders.parse_ai("x", bad, NOW))
        self.assertIsNone(reminders.parse("याद दिलाना कुछ गड़बड़", lambda p: "not json", NOW))


class Store(unittest.TestCase):
    def setUp(self):
        reminders.FILE = os.path.join(tempfile.mkdtemp(), "reminders.json")

    def test_missed_after_restart_and_repeat(self):
        t0 = NOW.timestamp()
        once = reminders.parse("याद दिलाना कल 10 बजे दवा लेना", None, NOW)
        daily = reminders.parse("हर दिन 7 बजे पढ़ाई", None, NOW)
        reminders.add(1, once); reminders.add(1, daily)
        self.assertIn("1.", reminders.listing(1, NOW)); self.assertIn("🔁 रोज़ 07:00", reminders.listing(1, NOW))
        # bot बंद रहा; 3 दिसंबर 10:25 पर वापस आया (फ़ाइल से दोबारा पढ़ता है = रीस्टार्ट)
        back = datetime(2026, 12, 3, 10, 25, tzinfo=IST).timestamp()
        sent = []
        reminders.tick(lambda c, m: sent.append(m), now_ts=back)
        self.assertEqual(len(sent), 2)
        self.assertTrue(all("देर से" in m for m in sent))
        st = reminders.load()
        self.assertEqual(len(st["items"]), 1)            # एक बार वाला हट गया
        self.assertEqual(datetime.fromtimestamp(st["items"][0]["due"], IST).replace(tzinfo=None), datetime(2026, 12, 4, 7, 0))
        sent.clear(); reminders.tick(lambda c, m: sent.append(m), now_ts=back + 5)
        self.assertEqual(sent, [])                        # दोबारा नहीं गया
        on_time = datetime(2026, 12, 4, 7, 0, 20, tzinfo=IST).timestamp()
        reminders.tick(lambda c, m: sent.append(m), now_ts=on_time)
        self.assertEqual(len(sent), 1); self.assertNotIn("देर से", sent[0])

    def test_alarm_rings_3(self):
        a = reminders.parse("अलार्म 30 मिनट बाद उठो", None, NOW); reminders.add(5, a)
        t = a["due"].timestamp(); sent, voices = [], []
        for k in range(4):
            reminders.tick(lambda c, m: sent.append(m), lambda c, m: voices.append(m), now_ts=t + 61 * k)
        self.assertEqual(len(sent), 3); self.assertEqual(len(voices), 1)
        self.assertIn("(1/3)", sent[0]); self.assertIn("(3/3)", sent[2])
        self.assertEqual(reminders.load()["items"], [])

    def test_delete(self):
        reminders.add(1, reminders.parse("याद दिलाना कल 10 बजे दवा", None, NOW))
        reminders.add(1, reminders.parse("याद दिलाना परसों 10 बजे फीस", None, NOW))
        it = reminders.delete(1, 2); self.assertEqual(it["text"], "फीस")
        self.assertIsNone(reminders.delete(1, 5)); self.assertEqual(len(reminders.visible(1)), 1)


if __name__ == "__main__":
    unittest.main()
