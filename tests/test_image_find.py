"""सही तस्वीर (उत्तर से खोज), high-res, Ken Burns — टेस्ट (नेटवर्क mock): python3.12 -m unittest tests/test_image_find.py"""
import io, json, os, random, shutil, subprocess, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ.setdefault("VIDEO_RES", "720")
os.environ.setdefault("TELEGRAM_TOKEN", "x")
import requests
from PIL import Image, ImageChops, ImageStat
import imgfind, academy, media, shorts
import slidethemes as st

HAS_FFMPEG = shutil.which("ffmpeg") is not None
TIGER_Q = {"kind": "mcq", "qno": 1, "question": "भारत का राष्ट्रीय पशु कौन है?", "options": ["शेर", "बाघ", "हाथी", "मोर"],
           "answer_letter": "B", "image_prompt": "Indian wildlife in forest", "_theme": "base"}


def photo(color=(200, 120, 60), size=(1400, 1000), seed=3, fmt="JPEG"):
    rnd = random.Random(seed)
    im = Image.new("RGB", size, color); px = im.load()
    for y in range(0, size[1], 3):
        for x in range(0, size[0], 3):
            px[x, y] = tuple(max(0, min(255, c + rnd.randint(-50, 50))) for c in color)
    b = io.BytesIO(); im.save(b, fmt); return b.getvalue()


def flat(size=(1200, 1200)):
    b = io.BytesIO(); Image.new("RGB", size, "white").save(b, "PNG"); return b.getvalue()


class R:
    def __init__(self, js=None, content=b"", status=200, ctype="application/json"):
        self._js, self.content, self.status_code = js, content, status
        self.ok = status < 400; self.headers = {"content-type": ctype}; self.text = ""
    def json(self):
        if self._js is None: raise ValueError("no json")
        return self._js


class FakeWiki:
    """छोटा नकली Wikipedia/Wikidata/Commons: pages = {(host, title): (en_title, img_url, w, h)}"""
    def __init__(self, pages=None, files=None, wikidata=None):
        self.pages, self.files, self.wikidata, self.calls = pages or {}, files or {}, wikidata or {}, []

    def get(self, url, params=None, **kw):
        p = params or {}
        self.calls.append((url, dict(p)))
        if "wikidata.org" in url:
            if p.get("action") == "wbsearchentities":
                q = self.wikidata.get(p.get("search"))
                return R({"search": [{"id": "Q1"}] if q else []})
            return R({"entities": {"Q1": {"sitelinks": {"enwiki": {"title": list(self.wikidata.values())[0]}}}}})
        if "wikipedia.org/w/api.php" in url:
            host = url.split("//")[1].split(".")[0]
            t = p.get("titles") or p.get("gsrsearch")
            hit = self.pages.get((host, t))
            if not hit: return R({"query": {"pages": {"-1": {"title": t, "missing": ""}}}})
            en, img, w, h = hit
            pg = {"index": 1, "title": t if host == "en" else t, "langlinks": [{"lang": "en", "*": en}] if en else []}
            if img: pg.update(thumbnail={"source": img, "width": w, "height": h}, original={"source": img, "width": w, "height": h})
            return R({"query": {"pages": {"5": pg}}})
        if "commons.wikimedia.org" in url or "openverse" in url:
            return R({"query": {"pages": {}}, "results": []})
        if url in self.files: return R(content=self.files[url], ctype="image/jpeg")
        if "pollinations" in url: return R(content=photo((10, 200, 10)), ctype="image/jpeg")
        return R(status=404)

    def post(self, url, **kw):
        self.calls.append((url, {})); return R(status=500)


class Base(unittest.TestCase):
    def setUp(self):
        self.old = (requests.get, requests.post, imgfind.GAP, dict(imgfind._MEMO))
        imgfind.GAP = 0; imgfind._MEMO.clear()
        import agent
        self._tok = agent.GTOKEN; agent.GTOKEN = ""
        self.wd = tempfile.mkdtemp()
        self._sleep = imgfind.time.sleep; imgfind.time.sleep = lambda s: None

    def tearDown(self):
        requests.get, requests.post, imgfind.GAP, memo = self.old
        imgfind._MEMO.clear(); imgfind._MEMO.update(memo)
        imgfind.time.sleep = self._sleep
        import agent
        agent.GTOKEN = self._tok

    def net(self, fw):
        requests.get, requests.post = fw.get, fw.post
        return fw


class QueryFromAnswer(Base):
    def test_answer_text_and_visual(self):
        self.assertEqual(imgfind.answer_text(TIGER_Q), "बाघ")
        self.assertEqual(imgfind.answer_text({"kind": "mcq", "options": ["(A) अकबर", "(B) शाहजहाँ (ख़ुर्रम)"], "answer_letter": "B"}), "शाहजहाँ")
        self.assertTrue(imgfind.is_visual("शाहजहाँ"))                       # 'हाँ' शब्द के अंदर है, अलग शब्द नहीं
        for a in ("दो", "180°", "इनमें से कोई नहीं", "सभी", "1947"): self.assertFalse(imgfind.is_visual(a), a)

    def test_ai_plan_uses_answer_entity(self):
        ai = lambda p, as_json=False: json.dumps({"topic": "Wildlife of India", "answer": "Bengal tiger",
                                                  "answer_photo": "Bengal tiger", "visual": "photo"})
        p = imgfind.plan(dict(TIGER_Q), ai)
        self.assertEqual(p["answer"][0], "Bengal tiger"); self.assertEqual(p["topic"][0], "Wildlife of India")
        self.assertEqual(p["how"], "ai")

    def test_answer_view_searches_answer_not_question(self):
        fw = self.net(FakeWiki(pages={("hi", "बाघ"): ("Tiger", None, 0, 0),
                                      ("en", "Tiger"): ("Tiger", "https://upload.wikimedia.org/wikipedia/commons/a/ab/Tiger.jpg", 1400, 1000)},
                               files={"https://upload.wikimedia.org/wikipedia/commons/a/ab/Tiger.jpg": photo()}))
        s = dict(TIGER_Q)
        info = imgfind.find(s, f"{self.wd}/a.jpg", "a", ai=False, cache=self.wd)
        self.assertEqual(info["entity"], "Tiger"); self.assertEqual(info["src"], "en")
        titles = [c[1].get("titles") for c in fw.calls if c[1].get("titles")]
        self.assertIn("बाघ", titles); self.assertIn("Tiger", titles)          # उत्तर → हिंदी पेज → English पेज
        self.assertEqual(Image.open(f"{self.wd}/a.jpg").size, (1000, 1000))

    def test_wikidata_when_no_langlink(self):
        fw = self.net(FakeWiki(pages={("hi", "गंगोत्री हिमनद"): (None, None, 0, 0),
                                      ("en", "Gangotri Glacier"): ("Gangotri Glacier", "https://upload.wikimedia.org/wikipedia/commons/d/db/G.jpg", 2000, 1300)},
                               files={"https://upload.wikimedia.org/wikipedia/commons/d/db/G.jpg": photo(size=(2000, 1300))},
                               wikidata={"गंगोत्री हिमनद": "Gangotri Glacier"}))
        s = {"kind": "mcq", "question": "गंगा नदी का उद्गम स्थल कौन-सा है?", "options": ["यमुनोत्री", "गंगोत्री हिमनद"], "answer_letter": "B"}
        info = imgfind.find(s, f"{self.wd}/g.jpg", "a", ai=False, cache=self.wd)
        self.assertEqual(info["entity"], "Gangotri Glacier")
        self.assertEqual(Image.open(f"{self.wd}/g.jpg").size, (1024, 1024))       # बड़ी → 1024 (LANCZOS)

    def test_non_visual_answer_uses_topic(self):
        p = imgfind.plan({"kind": "mcq", "question": "भारतीय संसद के कितने सदन हैं?", "options": ["एक", "दो"], "answer_letter": "B",
                          "image_prompt": "Parliament House New Delhi"}, ai=False)
        self.assertEqual(p["visual"], "none"); self.assertEqual(p["answer"], [])
        self.assertEqual(p["topic"][0], "Parliament House New Delhi")

    def test_question_view_does_not_leak_answer(self):
        c = {"name": "Bengal_tiger_in_forest.jpg", "page": "Wildlife of India", "url": "u"}
        self.assertTrue(imgfind.leaks(c, ("Tiger",)))
        self.assertFalse(imgfind.leaks({"name": "Forest.jpg", "page": "Wildlife"}, ("Tiger",)))


class SizeAndType(Base):
    def test_reject_small_and_graphic(self):
        self.assertFalse(imgfind.size_ok({"w": 500, "h": 900}))
        self.assertTrue(imgfind.size_ok({"w": 1200, "h": 800}))
        self.assertIsNone(imgfind.fit_square(photo(size=(500, 400)), f"{self.wd}/s.jpg"))   # छोटी
        self.assertIsNone(imgfind.fit_square(flat(), f"{self.wd}/f.jpg"))                  # सादा/लोगो जैसी
        self.assertTrue(imgfind.fit_square(flat(), f"{self.wd}/f2.jpg", allow_graphic=True))

    def test_never_upscale_and_lanczos_size(self):
        imgfind.fit_square(photo(size=(700, 900)), f"{self.wd}/u.jpg")
        self.assertEqual(Image.open(f"{self.wd}/u.jpg").size, (700, 700))
        imgfind.fit_square(photo(size=(3000, 2000)), f"{self.wd}/d.jpg")
        self.assertEqual(Image.open(f"{self.wd}/d.jpg").size, (1024, 1024))

    def test_type_filters(self):
        self.assertFalse(imgfind.name_ok({"name": "Seal_of_the_Reserve_Bank_of_India.svg"}))
        self.assertFalse(imgfind.name_ok({"name": "India_locator_map.png"}))
        self.assertFalse(imgfind.name_ok({"name": "Himalayas_annotated_with_rivers.jpg"}))
        self.assertTrue(imgfind.name_ok({"name": "Proof_coins_photographed_in_Mumbai.jpg"}))   # 'photographed' ≠ graph
        self.assertTrue(imgfind.name_ok({"name": "Flag_of_India.svg"}, {"flag"}))             # उत्तर ही झंडा हो
        self.assertTrue(imgfind.name_ok({"name": "Triangle_illustration.svg"}, {"diagram"}))

    def test_ganit_allows_diagram(self):
        p = imgfind.plan({"kind": "mcq", "question": "त्रिभुज के कोणों का योग?", "options": ["90°", "180°"], "answer_letter": "B",
                          "_theme": "ganit"}, ai=False)
        self.assertIn("diagram", p["allow"])

    def test_thumb_url(self):
        u = "https://upload.wikimedia.org/wikipedia/commons/c/cb/A%2CB.jpg?utm=x"
        self.assertEqual(imgfind.thumb_url(u), "https://upload.wikimedia.org/wikipedia/commons/thumb/c/cb/A%2CB.jpg/960px-A%2CB.jpg")


class Fallback(Base):
    def test_ai_generation_only_after_real_sources(self):
        fw = self.net(FakeWiki())
        s = dict(TIGER_Q)
        info = imgfind.find(s, f"{self.wd}/x.jpg", "a", ai=False, cache=self.wd)
        self.assertEqual(info["src"], "ai")
        urls = [u for u, _ in fw.calls]
        first_ai = next(i for i, u in enumerate(urls) if "pollinations" in u)
        self.assertTrue(any("wikipedia.org" in u for u in urls[:first_ai]))   # पहले असली स्रोत
        self.assertTrue(any("commons" in u for u in urls[:first_ai]))
        self.assertIn("realistic", urls[first_ai].lower())                    # ख़ास prompt

    def test_everything_down_gives_emblem(self):
        def down(*a, **k): raise requests.ConnectionError("no net")
        requests.get = requests.post = down
        old = media.IMG_CACHE; media.IMG_CACHE = tempfile.mkdtemp()
        try:
            s = dict(TIGER_Q)
            out = media.slide_image(s, f"{self.wd}/e.jpg", "base", view="a")
            self.assertEqual(s["pic_source"], "emblem"); Image.open(out).load()
        finally: media.IMG_CACHE = old

    def test_cache_hit_no_network(self):
        fw = self.net(FakeWiki(pages={("en", "Indian wildlife in forest"): ("x", "https://upload.wikimedia.org/wikipedia/commons/a/ab/F.jpg", 1400, 1000)},
                               files={"https://upload.wikimedia.org/wikipedia/commons/a/ab/F.jpg": photo()}))
        imgfind.find(dict(TIGER_Q), f"{self.wd}/1.jpg", "q", ai=False, cache=self.wd)
        n = len(fw.calls)
        info = imgfind.find(dict(TIGER_Q), f"{self.wd}/2.jpg", "q", ai=False, cache=self.wd)
        self.assertTrue(info.get("cached")); self.assertEqual(len(fw.calls), n)


class KenBurns(unittest.TestCase):
    def test_expr_modes_and_continuity(self):
        seen = set()
        for i in range(4):
            z, x, y = academy.kb_expr(1.0, 10.0, i)
            seen.add((z, x, y)); self.assertIn("on/25", z + x)                    # हर फ़्रेम बदलता
        self.assertEqual(len(seen), 4)
        self.assertIn("(1.000+on/25)/10.000", academy.kb_expr(1.0, 10.0, 0)[0])   # दृश्य में आगे से जारी
        f = academy.kb_filter(1, 6, 432, 0, 8, 0, True)
        for k in ("zoompan", "alphamerge", "s=432x432", "fade=t=in"): self.assertIn(k, f)
        self.assertNotIn("fade", academy.kb_filter(1, 6, 432, 2.0, 8, 0, False))
        self.assertLessEqual(academy.KB_ZOOM, 0.2)                                 # हल्का, आँखों को चुभे नहीं

    def test_ring_pic_writes_kb_source_2x(self):
        wd = tempfile.mkdtemp(); src = f"{wd}/p.jpg"; open(src, "wb").write(photo(size=(1100, 1100)))
        for k in ("base", "itihas"):
            r = academy.ring_pic(src, f"{wd}/r_{k}.png", k)
            q = Image.open(r).size[0]
            self.assertEqual(Image.open(f"{wd}/r_{k}_kb.jpg").size, (2 * q, 2 * q))
            self.assertEqual(Image.open(academy.kb_mask(k, wd)).size, (q, q))

    @unittest.skipUnless(HAS_FFMPEG, "ffmpeg नहीं")
    def test_picture_moves_text_does_not(self):
        wd = tempfile.mkdtemp(); k = "base"
        academy.set_wd_theme(wd, k)
        from PIL import ImageDraw
        im = Image.new("RGB", (1100, 1100), "#204060"); d = ImageDraw.Draw(im)
        for i in range(0, 1100, 60): d.line((i, 0, i, 1100), fill="#ffd040", width=14); d.line((0, i, 1100, i), fill="#e04040", width=8)
        src = f"{wd}/p.jpg"; im.save(src)                      # धारियाँ: ज़ूम साफ़ दिखे
        r = academy.ring_pic(src, f"{wd}/r.png", k)
        s = dict(TIGER_Q, explain=["एक"], remember="दो")
        b = academy.render(s, "परीक्षण", f"{wd}/s.png", {"o": 4})
        media.silent_audio("एक दो तीन", f"{wd}/a.mp3")
        kb = {"src": f"{wd}/r_kb.jpg", "mask": academy.kb_mask(k, wd), "ts": 0, "T": 3, "idx": 0, "fade": False}
        out = academy.seg_clip(b, None, r, f"{wd}/a.mp3", f"{wd}/c.mp4", 0, wd, 3.0, kb=kb)
        fr = []
        for t in (0.2, 2.8):
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(t), "-i", out, "-frames:v", "1", f"{wd}/f{t}.png"], check=True)
            fr.append(Image.open(f"{wd}/f{t}.png").convert("RGB"))
        x, y, size, _ = academy.pic_pos(st.get(k))
        box = tuple(academy.P(v) for v in (x + 10, y + 10, x + size - 10, y + size - 10))
        moved = max(ImageStat.Stat(ImageChops.difference(fr[0].crop(box), fr[1].crop(box))).mean)
        still = max(ImageStat.Stat(ImageChops.difference(fr[0].crop((0, academy.P(150), academy.P(800), academy.P(500))),
                                                         fr[1].crop((0, academy.P(150), academy.P(800), academy.P(500))))).mean)
        self.assertGreater(moved, 3.0)       # तस्वीर ज़ूम हुई
        self.assertLess(still, 1.0)          # बायाँ पाठ स्थिर

    def test_pic_anim_off_keeps_old_static_filter(self):
        old, orig = academy.PIC_ANIM, academy.run
        seen = {}
        academy.PIC_ANIM = False
        academy.run = lambda cmd: seen.setdefault("fc", cmd[cmd.index("-filter_complex") + 1])
        try:
            wd = tempfile.mkdtemp(); academy.set_wd_theme(wd, "base")
            academy._strip[wd] = ("t.png", "b.png", 100)
            academy.seg_clip("b.png", None, "p.png", "a.mp3", "o.mp4", 0, wd, 2.0, first=True,
                             kb={"src": __file__, "mask": __file__})
            self.assertNotIn("zoompan", seen["fc"]); self.assertIn("fade=t=in:st=0:d=0.5:alpha=1", seen["fc"])
        finally:
            academy.PIC_ANIM, academy.run = old, orig


class AcademyAnswerView(unittest.TestCase):
    def test_answer_steps_use_answer_picture_with_continuous_zoom(self):
        sv = {k: getattr(media, k) for k in ("tts", "duration", "_append_pcm", "slide_image")}
        sa = {k: getattr(academy, k) for k in ("render", "delta", "seg_clip", "ticker_assets")}
        jobs = []
        def fake_pic(s, out, theme=None, view=None):
            open(out, "wb").write(photo(color=(30, 160, 30) if view == "a" else (160, 30, 30), size=(800, 800)))
            s["pic_source"] = "net"; return out
        try:
            media.tts = lambda text, out, *a, **k: out
            media.duration = lambda p: 2.0
            media._append_pcm = lambda *a, **k: None
            media.slide_image = fake_pic
            academy.render = lambda s, ch, out, rv=None: out
            academy.delta = lambda *a: None
            academy.seg_clip = lambda *a, **k: (jobs.append((a, k)), a[4])[1]
            academy.ticker_assets = lambda wd: None
            st._pref = {"mode": "base"}
            sc = {"title": "GK | One Shot", "slides": [dict(TIGER_Q, explain=["एक", "दो"], remember="याद")]}
            wd = tempfile.mkdtemp()
            media._academy_video(sc, wd, "arjun", "+0%", None, None)
            pics = [a[2] for a, k in jobs]
            self.assertTrue(pics[0].endswith("/r1.png")); self.assertTrue(pics[-1].endswith("/ra1.png"))
            kbs = [k["kb"] for a, k in jobs]
            first_a = next(i for i, p in enumerate(pics) if p.endswith("ra1.png"))
            self.assertTrue(kbs[0]["fade"] and kbs[first_a]["fade"])                 # दोनों दृश्य धीरे उभरें
            self.assertFalse(kbs[1]["fade"])
            self.assertEqual(kbs[first_a]["ts"], 0)
            self.assertGreater(kbs[first_a - 1]["ts"], kbs[1]["ts"])                 # प्रश्न-दृश्य में ज़ूम लगातार
            self.assertAlmostEqual(kbs[0]["T"], sum(a[7] for a, _ in jobs[:first_a]), 2)
        finally:
            for k, v in sv.items(): setattr(media, k, v)
            for k, v in sa.items(): setattr(academy, k, v)
            st._pref = None


class ShortsKB(unittest.TestCase):
    def test_kb_assets_sizes(self):
        wd = tempfile.mkdtemp(); src = f"{wd}/p.jpg"; open(src, "wb").write(photo(size=(900, 1200)))
        q = shorts.PIC_BOX[2] - 16
        self.assertEqual(Image.open(shorts.kb_src(src, f"{wd}/k.jpg")).size, (2 * q, 2 * q))
        self.assertEqual(Image.open(shorts.kb_mask(wd)).size, (q, q))


if __name__ == "__main__":
    unittest.main()
