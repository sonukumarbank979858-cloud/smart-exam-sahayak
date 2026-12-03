"""दिन 10 (अतिरिक्त) विषय के अनुसार स्लाइड थीम के टेस्ट: python3.12 -m unittest tests/test_slidethemes.py
(विषय पहचान, /theme आदेश, अपनी पसंद, हर थीम की स्लाइड, थंबनेल, नमूना वीडियो MP4)"""
import json, os, shutil, subprocess, sys, tempfile, threading, types, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ.setdefault("VIDEO_RES", "720")          # टेस्ट तेज़: 1280x720
os.environ.setdefault("TELEGRAM_TOKEN", "x")
import slidethemes as st
import academy
from PIL import Image

HAS_FFMPEG = shutil.which("ffmpeg") is not None


class Detect(unittest.TestCase):
    def test_keyword_subjects(self):
        cases = {"संख्या पद्धति | One Shot Revision": "ganit", "प्रतिशत और लाभ-हानि के प्रश्न": "ganit",
                 "रीज़निंग: रक्त संबंध": "ganit", "कबीर के दोहे | BA सेमेस्टर 2": "sahitya", "हिंदी व्याकरण संधि": "sahitya",
                 "मौर्य साम्राज्य": "itihas", "यूरोपीय कंपनियों का आगमन": "itihas", "भारतीय संविधान की प्रस्तावना": "rajniti",
                 "मौलिक अधिकार": "rajniti", "राष्ट्रीय आय और GDP": "arth", "मुद्रास्फीति": "arth",
                 "मानव रोग एवं स्वास्थ्य": "vigyan", "भारत की नदियाँ": "vigyan", "ध्वनि अध्याय": "vigyan"}
        for title, want in cases.items():
            self.assertEqual(st.detect(title), want, title)

    def test_title_beats_script_noise(self):
        # स्क्रिप्ट में इतिहास के शब्द हों, पर शीर्षक गणित का — शीर्षक जीते
        self.assertEqual(st.detect("औसत के प्रश्न", text="इतिहास इतिहास मुगल"), "ganit")

    def test_ai_fallback_and_default(self):
        calls = []
        def ai(p): calls.append(p); return "arth"
        self.assertEqual(st.detect("आज की खबरें", ai=ai), "arth"); self.assertEqual(len(calls), 1)
        self.assertEqual(st.detect("आज की खबरें", ai=lambda p: "मुझे नहीं पता"), "base")
        self.assertEqual(st.detect("आज की खबरें"), "base")
        def boom(p): raise RuntimeError("AI बंद")
        self.assertEqual(st.detect("आज की खबरें", ai=boom), "base")

    def test_script_text_used(self):
        sc = {"title": "वन-शॉट", "slides": [{"kind": "mcq", "question": "अनुच्छेद 32 क्या है? संविधान"},
                                           {"heading": "संसद और लोकसभा"}]}
        self.assertEqual(st.choose(dict(sc)), "rajniti")


class Commands(unittest.TestCase):
    def setUp(self):
        st._pref = None
        p = os.path.join(st.DATA, st.PREF_FILE)
        if os.path.exists(p): os.remove(p)

    def test_parse(self):
        P = st.parse
        self.assertIsNone(P("नमस्ते")); self.assertIsNone(P("/video ध्वनि"))
        self.assertEqual(P("/theme"), ("status", None)); self.assertEqual(P("थीम"), ("status", None))
        self.assertEqual(P("/theme list"), ("list", None)); self.assertEqual(P("थीम सूची"), ("list", None))
        self.assertEqual(P("/theme auto"), ("auto", None)); self.assertEqual(P("थीम ऑटो"), ("auto", None))
        self.assertEqual(P("थीम गणित"), ("set", "ganit")); self.assertEqual(P("/theme math"), ("set", "ganit"))
        self.assertEqual(P("/theme इतिहास"), ("set", "itihas")); self.assertEqual(P("थीम हिंदी साहित्य"), ("set", "sahitya"))
        self.assertEqual(P("/theme demo"), ("demo", None)); self.assertEqual(P("थीम नमूना"), ("demo", None))
        self.assertEqual(P("/theme demo गणित"), ("demo", "ganit")); self.assertEqual(P("थीम नमूना इतिहास"), ("demo", "itihas"))
        self.assertEqual(P("/theme xyz")[0], "bad")
        self.assertEqual(P("/themes"), ("status", None))

    def test_override_and_auto(self):
        sc = {"title": "संख्या पद्धति", "slides": []}
        self.assertEqual(st.choose(dict(sc)), "ganit")
        st.set_mode("itihas")
        s2 = dict(sc); self.assertEqual(st.choose(s2), "itihas"); self.assertEqual(s2["theme_why"], "आपकी चुनी थीम")
        saved = json.load(open(os.path.join(st.DATA, st.PREF_FILE)))
        self.assertEqual(saved["mode"], "itihas")
        st._pref = None                                  # रीस्टार्ट के बाद भी याद
        self.assertEqual(st.pref()["mode"], "itihas")
        st.set_mode("auto"); self.assertEqual(st.choose(dict(sc)), "ganit")
        self.assertEqual(st.choose({"title": "x", "theme": "arth", "slides": []}), "arth")   # पहले से तय हो तो वही

    def test_at_least_six_full_themes(self):
        self.assertGreaterEqual(len(st.THEMES), 6)
        need = {"bg", "text", "q_bg", "opt_bg", "ok_bg", "tip_bg", "bar", "block", "thumb", "layout", "handle"}
        for k, t in st.THEMES.items():
            self.assertTrue(need <= set(t), k); self.assertEqual(t["handle"], "@SmartExamAcademy")
            self.assertIn(k, st.SAMPLES); self.assertIn(k, st.ALIASES)


class Render(unittest.TestCase):
    def test_every_theme_renders_all_slide_types(self):
        wd = tempfile.mkdtemp()
        slides = [({"kind": "intro", "series": "गणित सीरीज़", "chapter_no": 1, "title": "संख्या पद्धति", "parts": ["भाग 1 : अर्थ", "भाग 2 : प्रश्न"]}, {"n": 2}),
                  ({"kind": "section", "heading": "भाग 2 : वस्तुनिष्ठ प्रश्न"}, {"n": 0}),
                  ({"kind": "term", "en": "Prime", "hi": "अभाज्य", "points": ["जिसके केवल दो गुणनखंड हों", "उदाहरण: 2, 3, 5"], "remember": "1 अभाज्य नहीं"}, {"n": 2, "rem": 1}),
                  ({"kind": "mcq", "qno": 3, "question": "सबसे छोटी अभाज्य संख्या कौन-सी है?", "options": ["0", "1", "2", "3"],
                    "answer_letter": "C", "explain": ["2 एकमात्र सम अभाज्य संख्या है"], "remember": "सम अभाज्य = 2"}, {"o": 4}),
                  (None, {"o": 4, "ans": 1, "n": 1, "rem": 1}),
                  ({"kind": "qa", "question": "अभाज्य संख्या क्या है?", "points": ["दो गुणनखंड"]}, {"n": 1}),
                  ({"kind": "bullets", "heading": "रिवीजन पूरा!", "points": ["लाइक · शेयर · सब्सक्राइब"]}, {"n": 1})]
        for k in st.THEMES:
            last = None
            outs = []
            for i, (s, rv) in enumerate(slides):
                s = dict(s or last); s["_theme"] = k; last = s
                o = academy.render(s, "संपूर्ण गणित | संख्या पद्धति", f"{wd}/{k}_{i}.png", rv)
                im = Image.open(o)
                self.assertEqual(im.size, (academy.OW, academy.OH), k)
                outs.append(im.convert("RGB"))
            self.assertNotEqual(outs[3].tobytes(), outs[4].tobytes(), k)      # उत्तर दिखा तो स्लाइड बदली
            px = outs[0].getpixel((academy.P(5), academy.P(300)))               # पृष्ठभूमि थीम का रंग
            bg = st._c(st.get(k)["bg"][0])
            self.assertLess(sum(abs(a - b) for a, b in zip(px, bg)), 120, k)

    def test_themes_look_different(self):
        wd = tempfile.mkdtemp()
        s = {"kind": "mcq", "qno": 1, "question": "प्रश्न?", "options": ["क", "ख", "ग", "घ"], "answer_letter": "A"}
        seen = set()
        for k in st.THEMES:
            o = academy.render(dict(s, _theme=k), "x", f"{wd}/{k}.png", {"o": 4})
            seen.add(Image.open(o).convert("RGB").resize((32, 18)).tobytes())
        self.assertEqual(len(seen), len(st.THEMES))

    def test_preview_and_picture_shapes(self):
        wd = tempfile.mkdtemp()
        for k in ("base", "itihas"):
            p = st.preview(k, f"{wd}/{k}.jpg", net=False)
            self.assertEqual(Image.open(p).size, (1280, 720))
        r = Image.open(academy.ring_pic(st.emblem("ganit", f"{wd}/e.jpg"), f"{wd}/r.png", "ganit"))
        self.assertEqual(r.size, (academy.P(academy.CARD[2]),) * 2)                      # card थीम: चौकोर कार्ड
        r = Image.open(academy.ring_pic(st.emblem("vigyan", f"{wd}/e2.jpg"), f"{wd}/r2.png", "vigyan"))
        self.assertEqual(r.size, (academy.P(academy.PIC),) * 2)

    def test_thumbnail_theme_colours(self):
        import thumb
        wd = tempfile.mkdtemp()
        a = thumb.make("संख्या पद्धति", f"{wd}/a.jpg", badge="गणित")
        b = thumb.make("संख्या पद्धति", f"{wd}/b.jpg", badge="गणित", theme="ganit")
        pa, pb = Image.open(a).convert("RGB").getpixel((640, 700 - 120)), Image.open(b).convert("RGB").getpixel((640, 700 - 120))
        self.assertTrue(os.path.getsize(b) < 2 * 1024 * 1024)
        self.assertNotEqual(Image.open(a).tobytes(), Image.open(b).tobytes())


class Pipeline(unittest.TestCase):
    def test_academy_video_uses_theme_and_keeps_starts(self):
        import media
        sv = {k: getattr(media, k) for k in ("tts", "duration", "get_image", "_append_pcm", "slide_subject", "slide_image")}
        sa = {k: getattr(academy, k) for k in ("render", "delta", "seg_clip", "ring_pic", "ticker_assets")}
        seen = {"render": set(), "ring": set()}
        try:
            media.tts = lambda text, out, *a, **k: out
            media.duration = lambda p: 2.0
            media.get_image = lambda *a, **k: None; media.slide_subject = lambda s: "x"
            media.slide_image = lambda s, out, theme=None, view=None: out          # नेटवर्क नहीं
            media._append_pcm = lambda *a, **k: None
            academy.render = lambda s, ch, out, rv=None: (seen["render"].add(s.get("_theme")), out)[1]
            academy.delta = lambda *a: None
            academy.seg_clip = lambda *a, **k: a[4]
            academy.ring_pic = lambda *a: seen["ring"].add(a[2] if len(a) > 2 else None)
            academy.ticker_assets = lambda wd: None
            st._pref = {"mode": "auto"}
            sc = {"title": "संख्या पद्धति | One Shot", "slides": [{"kind": "bullets", "heading": "परिचय", "narration": "नमस्ते", "points": ["क"]},
                                                                   {"kind": "mcq", "qno": 1, "question": "2+2?", "options": ["3", "4", "5", "6"], "answer_letter": "B"}]}
            wd = tempfile.mkdtemp()
            clips, total = media._academy_video(sc, wd, "arjun", "+0%", None, None)
            self.assertEqual(sc["theme"], "ganit"); self.assertEqual(seen["render"], {"ganit"}); self.assertEqual(seen["ring"], {"ganit"})
            self.assertEqual(academy._WD_THEME[wd], "ganit")
            self.assertEqual(sc["slide_starts"][0], 0.0); self.assertGreater(sc["slide_starts"][1], 0)   # अध्याय-समय बचे
        finally:
            for k, v in sv.items(): setattr(media, k, v)
            for k, v in sa.items(): setattr(academy, k, v)
            st._pref = None

    @unittest.skipUnless(HAS_FFMPEG, "ffmpeg नहीं")
    def test_demo_video_is_real_mp4(self):
        import media
        old, old_si = media.tts, media.slide_image
        media.tts = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no tts offline"))   # आवाज़ न बने → चुप ऑडियो
        media.slide_image = lambda s, out, theme=None, view=None: st.emblem(theme, out)                  # नेटवर्क नहीं
        try:
            out, sc = st.make_demo("ganit")
        finally:
            media.tts, media.slide_image = old, old_si
        self.assertTrue(os.path.exists(out))
        info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", out],
                                         capture_output=True, text=True).stdout)
        kinds = {s["codec_type"] for s in info["streams"]}
        self.assertEqual(kinds, {"video", "audio"})
        dur = float(info["format"]["duration"])
        self.assertGreater(dur, 10); self.assertLess(dur, 60)
        self.assertEqual(sc["theme"], "ganit"); self.assertEqual(len(sc["slide_starts"]), 2)


class Bot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for name in ("jobs", "gdrive", "notes", "news", "shorts", "youtube", "weasyprint", "edge_tts"):
            try: __import__(name)
            except Exception: sys.modules[name] = types.ModuleType(name)
        import bot
        cls.bot = bot
        cls.sent, cls.files = [], []
        bot.tg = lambda method, **kw: (cls.sent.append(kw.get("data", {}).get("text") or kw.get("data", {}).get("caption", "")), {"ok": True})[1]
        bot.send_file = lambda chat, path, method, field, caption="", **k: cls.files.append((path, caption))

    def setUp(self):
        self.sent.clear(); self.files.clear(); st._pref = None
        p = os.path.join(st.DATA, st.PREF_FILE)
        if os.path.exists(p): os.remove(p)

    def msg(self, text):
        return {"chat": {"id": self.bot.OWNER}, "from": {"id": self.bot.OWNER}, "text": text}

    def test_theme_commands(self):
        self.bot.handle(self.msg("थीम गणित"))
        self.assertEqual(st.pref()["mode"], "ganit"); self.assertIn("ब्लैकबोर्ड", self.sent[-1])
        self.bot.handle(self.msg("theme auto"))                   # स्लैश भूले तब भी
        self.assertEqual(st.pref()["mode"], "auto")
        self.bot.handle(self.msg("/theme"))
        self.assertIn("/theme demo", self.sent[-1])
        self.bot.handle(self.msg("/theme abcxyz"))
        self.assertIn("नहीं मिली", self.sent[-1])

    def test_demo_sends_each_theme_one_by_one(self):
        old = st.make_demo
        made = []
        def fake(k, **kw):
            p = os.path.join(tempfile.mkdtemp(), f"{k}.mp4"); open(p, "wb").write(b"x"); made.append(k); return p, {"theme": k}
        st.make_demo = fake
        try:
            self.bot.theme_demos(self.bot.OWNER)
            self.assertEqual(made, list(st.THEMES))
            self.assertEqual(len(self.files), len(st.THEMES))
            self.assertIn(st.THEMES["base"]["name"], self.files[0][1])
            self.files.clear(); made.clear()
            self.bot.theme_demos(self.bot.OWNER, ["itihas"])
            self.assertEqual(made, ["itihas"]); self.assertIn("इतिहास", self.files[0][1])
        finally:
            st.make_demo = old

    def test_demo_command_runs_in_background(self):
        got = threading.Event()
        old = self.bot.theme_demos
        self.bot.theme_demos = lambda chat, keys=None, auto=False: (got.set(), setattr(self, "keys", keys))
        try:
            self.bot.handle(self.msg("थीम नमूना गणित"))
            self.assertTrue(got.wait(3)); self.assertEqual(self.keys, ["ganit"])
        finally:
            self.bot.theme_demos = old

    def test_auto_demo_only_once(self):
        calls = []
        old_td, old_gd = self.bot.theme_demos, self.bot.gdrive
        fake = types.SimpleNamespace(enabled=lambda: True, read_json=lambda n: None, write_json=lambda n, d: calls.append(("w", dict(d))))
        self.bot.theme_demos = lambda chat, keys=None, auto=False: calls.append(("demo", auto))
        self.bot.gdrive = fake
        sys.modules["gdrive"], old_mod = fake, sys.modules.get("gdrive")
        try:
            self.bot.theme_demo_once(); self.bot.theme_demo_once()
            self.assertEqual([c for c in calls if c[0] == "demo"], [("demo", True)])
            self.assertEqual(st.pref()["demo_sent"], st.DEMO_VERSION)
            self.assertTrue(any(c[0] == "w" and c[1].get("demo_sent") == st.DEMO_VERSION for c in calls))   # Drive पर निशान
        finally:
            self.bot.theme_demos, self.bot.gdrive = old_td, old_gd
            if old_mod is not None: sys.modules["gdrive"] = old_mod


if __name__ == "__main__":
    unittest.main()
