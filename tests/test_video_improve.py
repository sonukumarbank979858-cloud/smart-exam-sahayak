"""काम 6 वीडियो सुधार (नकली डेटा): थंबनेल, विवरण, अध्याय, /vidinfo, अपलोड में अध्याय।
python3 -m unittest tests/test_video_improve.py"""
import os, sys, re, tempfile, types, unittest, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("TELEGRAM_TOKEN", "x"); os.environ["DATA_DIR"] = tempfile.mkdtemp()
for name in ("media", "jobs", "notes", "news", "shorts", "weasyprint", "edge_tts"):
    try: __import__(name)
    except Exception: sys.modules[name] = types.ModuleType(name)
import bot, vidmeta, youtube, thumb, gdrive, vlib, autopilot
from PIL import Image

SENT, UPS, PHOTOS = [], [], []
def fake_tg(method, **kw):
    if method == "sendMessage": SENT.append(kw["data"]["text"])
    if method == "sendPhoto": PHOTOS.append(kw["data"]["caption"])
    return {"ok": True}
bot.tg = fake_tg
gdrive.enabled = lambda: False
youtube.ready = lambda: True
def fake_up(path, title, desc="", tags=None, privacy="private", thumb=None, shorts=False, publish_at=None):
    UPS.append({"title": title, "desc": desc, "privacy": privacy, "publish_at": publish_at, "thumb": thumb})
    return "VID", "https://youtu.be/VID"
youtube.upload = fake_up
O = bot.OWNER


def oneshot_script():
    """नकली one-shot: परिचय, 3 भाग (हिंदी अर्थ 40 शब्द, MCQ 12, लघु 4), समापन — हर आइटम 20-30 सेकंड।"""
    sl = [{"kind": "intro", "series": "इतिहास सीरीज़", "title": "मौर्य साम्राज्य", "heading": "मौर्य साम्राज्य"}]
    sl.append({"kind": "section", "heading": "भाग 1 : संपूर्ण हिंदी अर्थ"})
    sl += [{"kind": "term", "en": f"Term{i}", "hi": f"शब्द{i}"} for i in range(1, 41)]
    sl.append({"kind": "section", "heading": "भाग 2 : वस्तुनिष्ठ प्रश्न"})
    sl += [{"kind": "mcq", "qno": i, "question": f"प्रश्न {i}?", "options": ["क", "ख", "ग", "घ"], "answer_letter": "B"} for i in range(1, 13)]
    sl.append({"kind": "section", "heading": "भाग 3 : लघु उत्तरीय प्रश्न"})
    sl += [{"kind": "qa", "question": f"लघु प्रश्न {i}"} for i in range(1, 5)]
    sl.append({"kind": "bullets", "heading": "रिवीजन पूरा!", "points": ["PDF"]})
    starts, t = [], 0.0
    for s in sl:
        starts.append(round(t, 2)); t += {"intro": 40, "section": 6, "term": 22, "mcq": 30, "qa": 45, "bullets": 20}[s["kind"]]
    return {"title": "मौर्य साम्राज्य | One Shot Revision | MCQ & Important Questions", "slides": sl,
            "slide_starts": starts, "video_seconds": t}


META = {"title": "मौर्य साम्राज्य One Shot | BA History", "hashtags": ["MauryaSamrajya", "BAHistory", "मौर्य"],
        "description": "इस वीडियो में मौर्य साम्राज्य का पूरा रिवीजन है। परीक्षा 15 मार्च 2027 को है। फ़ीस ₹499 है। "
                       "चंद्रगुप्त और अशोक के प्रशासन को आसान भाषा में समझाया गया है। लिंक नीचे है।"}


class Chapters(unittest.TestCase):
    def check_rules(self, chs, total):
        self.assertGreaterEqual(len(chs), 3)
        self.assertEqual(chs[0][0], 0)
        for a, b in zip(chs, chs[1:] + [(int(total), "")]):
            self.assertGreaterEqual(b[0] - a[0], 10, (a, b))

    def test_oneshot_chapters_from_timings(self):
        sc = oneshot_script(); chs = vidmeta.from_script(sc)
        self.check_rules(chs, sc["video_seconds"])
        names = [n for _, n in chs]
        self.assertEqual(names[0], "परिचय")
        self.assertIn("भाग 2 : वस्तुनिष्ठ प्रश्न", names); self.assertIn("रिवीजन पूरा!", names)
        self.assertTrue(any(n.startswith("भाग 1 : संपूर्ण हिंदी अर्थ — 1–") for n in names))   # 14+ मिनट का भाग → उप-अध्याय
        i2 = sc["slides"].index(next(s for s in sc["slides"] if s.get("heading") == "भाग 2 : वस्तुनिष्ठ प्रश्न"))
        self.assertIn((int(sc["slide_starts"][i2]), "भाग 2 : वस्तुनिष्ठ प्रश्न"), chs)      # असली समय
        self.assertFalse(any("B" == n or "ख" in n for n in names))                          # उत्तर अध्याय-नाम में नहीं

    def test_short_video_and_merging(self):
        sl = [{"heading": f"स्लाइड {i}"} for i in range(1, 7)]
        chs = vidmeta.chapters(vidmeta.candidates(sl, [0, 30, 35, 60, 90, 120], 150), 150)
        self.check_rules(chs, 150)
        self.assertNotIn("स्लाइड 3", [n for _, n in chs])                                  # 5 सेकंड बाद वाला मिला दिया
        self.assertEqual(vidmeta.chapters([(0, "a"), (12, "b")], 30), [])                   # 3 से कम → कोई अध्याय नहीं
        self.assertEqual(vidmeta.chapters([(0, "a"), (12, "b"), (24, "c")], 30), [])        # आख़िरी 6 सेकंड → हटकर 2 बचे
        self.assertEqual(vidmeta.chapters([], 100), [])

    def test_max_and_timestamp_format(self):
        cands = [(i * 15, f"c{i}") for i in range(200)]
        chs = vidmeta.chapters(cands, 3001); self.check_rules(chs, 3001); self.assertLessEqual(len(chs), vidmeta.MAX_CH)
        self.assertEqual(vidmeta.ts(65), "1:05"); self.assertEqual(vidmeta.ts(3725), "1:02:05")
        self.assertEqual(vidmeta.ts(65, long=True), "0:01:05")
        blk = vidmeta.chapter_block([(0, "a"), (600, "b"), (3700, "c")], 4000)
        self.assertIn("0:00:00 a", blk); self.assertIn("1:01:40 c", blk)


class Pipeline(unittest.TestCase):
    def test_academy_video_records_real_starts(self):
        import media, academy
        if not hasattr(media, "_academy_video"): self.skipTest("media stubbed")
        sv = {k: getattr(media, k) for k in ("tts", "duration", "get_image", "_append_pcm", "slide_subject", "slide_image")}
        sa = {k: getattr(academy, k) for k in ("render", "delta", "seg_clip", "ring_pic", "ticker_assets")}
        try:
            media.tts = lambda text, out, *a, **k: out
            media.duration = lambda p: 2.0                                    # हर आवाज़-टुकड़ा 2 सेकंड
            media.get_image = lambda *a, **k: None; media.slide_subject = lambda s: "x"
            media.slide_image = lambda s, out, theme=None, view=None: out          # नेटवर्क नहीं
            media._append_pcm = lambda *a, **k: None
            academy.render = lambda s, ch, out, rv=None: out; academy.delta = lambda *a: None
            academy.seg_clip = lambda *a, **k: a[4]; academy.ring_pic = lambda *a: None; academy.ticker_assets = lambda wd: None
            sc = {"title": "ध्वनि", "slides": [{"kind": "bullets", "heading": "परिचय", "narration": "नमस्ते", "points": ["क", "ख"]},
                                               {"kind": "bullets", "heading": "ध्वनि क्या है", "points": ["ग"]},
                                               {"kind": "bullets", "heading": "", "narration": ""}]}
            clips, total = media._academy_video(sc, tempfile.mkdtemp(), "arjun", "+0%", None, None)
            st = sc["slide_starts"]
            self.assertEqual(st[0], 0.0); self.assertIsNone(st[2])            # खाली स्लाइड का समय नहीं
            self.assertAlmostEqual(st[1], sum(academy.frames_dur(2.0 + pad + 0.1) for _, _, pad in academy.steps(sc["slides"][0])), 2)
            self.assertAlmostEqual(total, st[1] + sum(academy.frames_dur(2.0 + pad + 0.1) for _, _, pad in academy.steps(sc["slides"][1])), 2)
        finally:
            for k, v in sv.items(): setattr(media, k, v)
            for k, v in sa.items(): setattr(academy, k, v)


class Description(unittest.TestCase):
    def test_description_parts_and_no_invented_facts(self):
        sc = oneshot_script(); d = vidmeta.description(META["title"], sc, META)
        self.assertLessEqual(len(d), 4900)
        self.assertIn("चंद्रगुप्त और अशोक", d)                         # सारांश (सुरक्षित वाक्य)
        for bad in ("2027", "₹", "फ़ीस", "मार्च", "लिंक नीचे"): self.assertNotIn(bad, d)
        self.assertIn("भाग 1 : संपूर्ण हिंदी अर्थ — 40 शब्द", d); self.assertIn("भाग 2 : वस्तुनिष्ठ प्रश्न — 12 प्रश्न", d)
        self.assertIn("मुख्य शब्द: शब्द1, शब्द2", d)
        self.assertTrue(re.search(r"(?m)^0:00 परिचय$", d)); self.assertIn(vidmeta.CH_HEAD, d)
        self.assertIn("Smart Exam Academy (@SmartExamAcademy)", d)
        self.assertIn("#MauryaSamrajya", d); self.assertIn("#SmartExamAcademy", d)
        self.assertNotIn("#मौर्य", d)                                    # हिंदी हैशटैग टूटते हैं
        self.assertNotRegex(d, r"https?://")

    def test_empty_ai_summary_falls_back(self):
        d = vidmeta.description("ध्वनि | Revision", {"slides": [{"heading": "ध्वनि क्या है"}]}, {"description": "2026 में ₹100"})
        self.assertIn("इस वीडियो में ध्वनि का आसान हिंदी में रिवीजन है।", d); self.assertIn("• ध्वनि क्या है", d)
        self.assertNotIn("0:00", d)

    def test_long_description_keeps_chapters(self):
        sc = oneshot_script()
        for s in sc["slides"]:
            if s.get("kind") == "term": s["hi"] = "बहुत लंबा शब्द " * 20
        d = vidmeta.description(META["title"], sc, dict(META, description="अच्छा वाक्य है यह। " * 400))
        self.assertLessEqual(len(d), 4900); self.assertTrue(vidmeta.has_chapters(d))
        long = "क" * 6000 + "\n\n" + vidmeta.chapter_block([(0, "a"), (30, "b"), (60, "c")])
        f = youtube.fit_description(long + "\n<b>")
        self.assertLessEqual(len(f), 4900); self.assertIn("0:00 a\n0:30 b\n1:00 c", f); self.assertNotIn("<", f)

    def test_ensure_chapters(self):
        d = vidmeta.ensure_chapters("पुराना विवरण", [[0, "a"], [20, "b"], [40, "c"]], 60)
        self.assertIn("0:00 a", d)
        self.assertEqual(vidmeta.ensure_chapters(d, [[0, "x"], [20, "y"], [40, "z"]]), d)   # दोबारा नहीं जोड़ता
        self.assertEqual(vidmeta.ensure_chapters("x", None), "x")


class Thumbnail(unittest.TestCase):
    def test_render(self):
        wd = tempfile.mkdtemp(); pic = os.path.join(wd, "p.jpg")
        Image.new("RGB", (900, 900), "#ffffff").save(pic)                 # सफ़ेद तस्वीर पर भी शीर्षक पढ़ने लायक़
        badge = thumb.badge_text("BA सेमेस्टर 2 MJC-4 कबीर के दोहे")
        self.assertEqual(badge, "हिंदी साहित्य • सेमेस्टर 2 • MJC-4")
        self.assertEqual(thumb.badge_text("मौर्य साम्राज्य", "इतिहास सीरीज़"), "इतिहास")
        self.assertEqual(thumb.badge_text("xyz"), "")                       # अंदाज़ा नहीं
        out = thumb.make("कबीर के दोहे", os.path.join(wd, "t.jpg"), en="Kabir ke Dohe", pics=[pic, pic], badge=badge)
        im = Image.open(out)
        self.assertEqual(im.size, (1280, 720)); self.assertEqual(im.format, "JPEG")
        self.assertLess(os.path.getsize(out), 2 * 1024 * 1024)
        px = im.convert("L").crop((40, 34, 300, 70))                        # बैज: सफ़ेद पर गहरे अक्षर
        self.assertGreater(px.getextrema()[1], 230); self.assertLess(px.getextrema()[0], 80)


class BotFlow(unittest.TestCase):
    def setUp(self):
        SENT.clear(); UPS.clear(); PHOTOS.clear(); autopilot._st = None
        try: os.remove(vlib.FILE)
        except Exception: pass
        try: os.remove(autopilot.FILE)
        except Exception: pass

    def add_video(self, desc="", chapters=None):
        p = os.path.join(tempfile.mkdtemp(), "v.mp4"); open(p, "wb").write(b"v")
        th = os.path.join(os.path.dirname(p), "thumb.jpg"); Image.new("RGB", (1280, 720)).save(th)
        e = vlib.add(p, "मौर्य साम्राज्य | One Shot", description=desc, thumb=th)
        if chapters is not None: e["chapters"], e["seconds"] = chapters, 700; vlib.update(e)
        return e

    def test_vidinfo_preview_only(self):
        sc = oneshot_script(); chs = vidmeta.from_script(sc)
        self.add_video(vidmeta.description(META["title"], sc, META, chs), chs)
        bot.handle({"chat": {"id": O}, "from": {"id": O}, "text": "/vidinfo"})
        allt = "\n".join(SENT)
        self.assertIn("मौर्य साम्राज्य | One Shot", allt); self.assertIn(f"{len(chs)} अध्याय", allt)
        self.assertIn("0:00 परिचय", allt); self.assertIn("अपलोड", SENT[-1])
        self.assertEqual(PHOTOS, ["🖼 YouTube थंबनेल (1280×720)"])
        self.assertEqual(UPS, [])                                             # सिर्फ़ दिखाना, कोई अपलोड नहीं
        SENT.clear(); bot.handle({"chat": {"id": O}, "from": {"id": O}, "text": "vidinfo"})   # बिना स्लैश भी
        self.assertTrue(SENT)

    def test_vidinfo_empty(self):
        bot.handle({"chat": {"id": O}, "from": {"id": O}, "text": "/vidinfo"})
        self.assertIn("अभी कोई वीडियो नहीं मिला", SENT[-1])

    def test_upload_adds_chapters_manual_and_autopilot(self):
        e = self.add_video("पुराना विवरण बिना अध्याय", [[0, "परिचय"], [120, "भाग 1"], [400, "भाग 2"]])
        bot.do_upload(O, e)                                                   # हाथ से: पहले जैसा Private
        self.assertEqual(UPS[-1]["privacy"], "private"); self.assertIsNone(UPS[-1]["publish_at"])
        self.assertIn("0:00 परिचय\n2:00 भाग 1\n6:40 भाग 2", UPS[-1]["desc"]); self.assertTrue(UPS[-1]["thumb"])
        bot.do_upload(O, e, auto=True)                                        # ऑटोपायलट: वही पुराना व्यवहार (तय समय पर Public)
        self.assertEqual(UPS[-1]["privacy"], "public"); self.assertTrue(UPS[-1]["publish_at"].endswith("Z"))
        self.assertIn("0:00 परिचय", UPS[-1]["desc"])

    def test_help_and_status(self):
        self.assertIn("/vidinfo", bot.HELP)
        self.assertIn("/vidinfo", autopilot.status())


if __name__ == "__main__":
    unittest.main()
