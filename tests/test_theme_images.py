"""प्रश्न के अनुसार दाएँ तस्वीर — सभी 8 थीम (16:9) + Shorts (9:16) के टेस्ट (नेटवर्क mock):
python3.12 -m unittest tests/test_theme_images.py"""
import io, json, os, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ.setdefault("VIDEO_RES", "720")
os.environ.setdefault("TELEGRAM_TOKEN", "x")
import requests
from PIL import Image, ImageStat
import slidethemes as st
import academy, media, shorts

MAG = (255, 0, 255)
LONG_Q = "निम्नलिखित में से किस मुग़ल शासक ने आगरा में यमुना नदी के किनारे ताजमहल का निर्माण अपनी पत्नी मुमताज़ महल की याद में करवाया था?"
OPTS = ["जलालुद्दीन मुहम्मद अकबर", "शाहजहाँ (ख़ुर्रम)", "ज़हीरुद्दीन मुहम्मद बाबर", "औरंगज़ेब आलमगीर"]


def png_bytes(color=MAG, size=(900, 700)):
    b = io.BytesIO(); Image.new("RGB", size, color).save(b, "PNG"); return b.getvalue()


def photo_bytes(color=MAG, size=(900, 700), seed=1):
    """असली फ़ोटो जैसी (बहुत रंग, शोर) — imgfind 'ग्राफ़िक/लोगो' समझकर न छोड़े।"""
    import random
    rnd = random.Random(seed)
    im = Image.new("RGB", size, color); px = im.load()
    for y in range(0, size[1], 2):
        for x in range(0, size[0], 2):
            px[x, y] = tuple(max(0, min(255, c + rnd.randint(-40, 40))) for c in color)
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


class Resp:
    def __init__(self, content=b"", js=None, ctype="image/png", ok=True):
        self.content, self._js, self.ok = content, js, ok
        self.status_code = 200 if ok else 500
        self.headers = {"content-type": ctype}
        self.text = ""
    def json(self): return self._js


class Net:
    """requests.get/post की जगह: calls गिनता है; mode = 'ai' | 'wiki' | 'down' | 'junk'"""
    def __init__(self, mode):
        self.mode, self.calls = mode, []
    def get(self, url, **kw):
        self.calls.append((url, kw.get("timeout")))
        if self.mode == "down": raise requests.ConnectionError("no network")
        if "pollinations" in url:
            if self.mode == "ai": return Resp(png_bytes())
            if self.mode == "junk": return Resp(b"<html>not an image</html>")
            return Resp(ok=False)
        if "wikipedia.org/w/api.php" in url and self.mode == "wiki":
            return Resp(js={"query": {"pages": {"1": {"index": 1, "title": "Taj Mahal", "thumbnail": {"source": "https://upload.example/taj.jpg"}}}}})
        if "upload.example" in url: return Resp(photo_bytes())
        if self.mode == "junk": return Resp(b"garbage", js={})
        return Resp(js={})
    def post(self, url, **kw):
        self.calls.append((url, kw.get("timeout")))
        if self.mode == "down": raise requests.ConnectionError("no network")
        return Resp(ok=False)


class NetCase(unittest.TestCase):
    mode = "ai"

    def setUp(self):
        self.net = Net(self.mode)
        self._old = (media.requests.get, media.requests.post, media.POLL_TRIES, media.IMG_CACHE, dict(media._img_cache))
        media.requests.get, media.requests.post = self.net.get, self.net.post
        media.POLL_TRIES = 1
        media.IMG_CACHE = tempfile.mkdtemp()
        media._img_cache.clear()
        self._sleep = media.time.sleep; media.time.sleep = lambda s: None
        import agent
        self._simple, self._tok = agent.simple, agent.GTOKEN
        agent.simple = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("AI बंद"))
        agent.GTOKEN = ""
        self.wd = tempfile.mkdtemp()

    def tearDown(self):
        media.requests.get, media.requests.post, media.POLL_TRIES, media.IMG_CACHE, cache = self._old
        media._img_cache.clear(); media._img_cache.update(cache)
        media.time.sleep = self._sleep
        import agent
        agent.simple, agent.GTOKEN = self._simple, self._tok

    def slide(self, k, **kw):
        s = {"kind": "mcq", "qno": 1, "question": LONG_Q, "options": OPTS, "answer_letter": "B", "_theme": k,
             "part": "इतिहास", "image_prompt": "Taj Mahal Agra", "explain": ["शाहजहाँ ने 1632 में निर्माण शुरू करवाया"],
             "remember": "ताजमहल = शाहजहाँ"}
        s.update(kw); return s


def magenta_mask(img):
    """लगभग मैजेंटा पिक्सेल (तस्वीर) कहाँ हैं — bbox और गिनती।"""
    r, g, b = img.convert("RGB").split()
    m = Image.eval(r, lambda v: 255 if v > 200 else 0)
    m = Image.composite(m, Image.new("L", img.size, 0), Image.eval(g, lambda v: 255 if v < 60 else 0))
    m = Image.composite(m, Image.new("L", img.size, 0), Image.eval(b, lambda v: 255 if v > 200 else 0))
    return m.getbbox(), m.histogram()[255]


class RightImageAllThemes(NetCase):
    mode = "ai"

    def test_every_theme_has_question_image_on_right(self):
        self.assertEqual(len(st.THEMES), 8)
        for k in st.THEMES:
            s = self.slide(k)
            src = media.slide_image(s, f"{self.wd}/{k}.jpg", k)
            self.assertIn(s["pic_source"], ("net", "cache"), k)
            r = academy.ring_pic(src, f"{self.wd}/{k}_r.png", k)
            for n, rv in enumerate(({"o": 4}, {"o": 4, "ans": 1, "n": 1, "rem": 1})):
                base = academy.render(s, "अध्याय | परीक्षण", f"{self.wd}/{k}_{n}.png", rv)
                f = academy.compose_frame(base, r, k, f"{self.wd}/{k}_{n}_f.png")
                bb, cnt = magenta_mask(Image.open(f))
                self.assertIsNotNone(bb, k)
                self.assertGreater(cnt, academy.P(120) ** 2, k)                          # तस्वीर सच में दिखी
                self.assertGreaterEqual(bb[0], int(academy.OW * 0.6), f"{k}: तस्वीर दाएँ नहीं")  # सिर्फ़ दाएँ हिस्से में
                self.assertLess(bb[3], academy.P(academy.BAR_Y), k)                       # नीचे की पट्टी पर नहीं

    def test_text_never_enters_picture_area(self):
        """लंबा प्रश्न/विकल्प/व्याख्या भी तस्वीर वाली जगह में न जाए (वहाँ बस थीम की पृष्ठभूमि)।"""
        for k in st.THEMES:
            t = st.get(k)
            x, y, size, _ = academy.pic_pos(t)
            box = tuple(academy.P(v) for v in (x + 4, max(y, 70) + 4, x + size - 4, y + size - 4))
            bg = academy._bg(t).convert("RGB").crop(box)
            for rv in ({"o": 4}, {"o": 4, "ans": 1, "n": 2, "rem": 1}):
                s = self.slide(k, explain=["बहुत लंबी व्याख्या " * 6, "दूसरी लंबी पंक्ति " * 6])
                out = academy.render(s, "बहुत लंबा अध्याय नाम " * 4, f"{self.wd}/{k}_t.png", rv)
                diff = ImageStat.Stat(Image.eval(Image.frombytes("RGB", bg.size, bytes(
                    abs(a - b) for a, b in zip(Image.open(out).convert("RGB").crop(box).tobytes(), bg.tobytes()))), lambda v: v))
                self.assertLess(max(diff.mean), 2.0, f"{k} {rv}: पाठ तस्वीर की जगह में")

    def test_layout_geometry(self):
        for k, t in st.THEMES.items():
            g = academy.geom(t)
            x, y, size, _ = academy.pic_pos(t)
            self.assertLess(g["x"] + g["w"] + 10, x, k)                                  # बायाँ पाठ < दाएँ तस्वीर
            self.assertGreater(x + size, academy.W * 0.85, k)

    def test_cache_second_time_no_network(self):
        s1, s2 = self.slide("itihas"), self.slide("rajniti")
        media.slide_image(s1, f"{self.wd}/a.jpg", "itihas")
        n = len(self.net.calls)
        media.slide_image(s2, f"{self.wd}/b.jpg", "rajniti")
        self.assertEqual(len(self.net.calls), n); self.assertEqual(s2["pic_source"], "cache")

    def test_timeouts_small(self):
        media.slide_image(self.slide("base"), f"{self.wd}/t.jpg", "base")
        self.assertTrue(self.net.calls)
        self.assertTrue(all(t is not None and t <= 30 for _, t in self.net.calls), self.net.calls)

    def test_no_answer_leak_and_english_subject(self):
        # image_prompt हिंदी/खाली + AI बंद → प्रश्न के अंग्रेज़ी शब्द या हिंदी Wikipedia; कभी "education books" जैसा बेमेल नहीं
        s = self.slide("vigyan", question="DNA की संरचना किसने खोजी?", image_prompt="")
        self.assertEqual(media.slide_subject(s), "DNA")


class WikiFallback(NetCase):
    mode = "wiki"

    def test_wikipedia_when_ai_image_fails(self):
        s = self.slide("itihas")
        out = media.slide_image(s, f"{self.wd}/w.jpg", "itihas")
        self.assertEqual(s["pic_source"], "net")
        self.assertTrue(any("wikipedia.org" in u for u, _ in self.net.calls))
        im = Image.open(out); self.assertEqual(im.size, (700, 700))                 # 900x700 → 700 वर्ग (कभी upscale नहीं)
        self.assertGreater(im.convert("RGB").resize((1, 1)).getpixel((0, 0))[0], 200)

    def test_hindi_wikipedia_title_must_match(self):
        js = {"query": {"pages": {"1": {"index": 1, "title": "फल", "thumbnail": {"source": "https://upload.example/x.jpg"}}}}}
        media.requests.get = lambda url, **kw: Resp(png_bytes()) if "upload.example" in url else Resp(js=js)
        self.assertIsNone(media._hiwiki_image("प्रकाश संश्लेषण किस अंग में होता है?", f"{self.wd}/h.jpg"))
        js["query"]["pages"]["1"]["title"] = "प्रकाश-संश्लेषण"
        self.assertTrue(media._hiwiki_image("प्रकाश संश्लेषण किस अंग में होता है?", f"{self.wd}/h.jpg"))


class Fallbacks(NetCase):
    mode = "down"

    def test_network_down_gives_theme_emblem_never_blank(self):
        for k in st.THEMES:
            s = self.slide(k)
            out = media.slide_image(s, f"{self.wd}/{k}.jpg", k)
            self.assertEqual(s["pic_source"], "emblem", k)
            im = Image.open(out).convert("RGB")
            self.assertGreater(max(ImageStat.Stat(im).stddev), 10, f"{k}: सादी/खाली तस्वीर")
            academy.ring_pic(out, f"{self.wd}/{k}_r.png", k)                    # टूटी नहीं

    def test_junk_bytes_fallback(self):
        self.net.mode = "junk"
        s = self.slide("ganit")
        out = media.slide_image(s, f"{self.wd}/j.jpg", "ganit")
        self.assertEqual(s["pic_source"], "emblem")
        Image.open(out).load()

    def test_academy_video_survives_image_failure(self):
        sv = {k: getattr(media, k) for k in ("tts", "duration", "_append_pcm")}
        sa = {k: getattr(academy, k) for k in ("render", "delta", "seg_clip", "ticker_assets")}
        pics = []
        try:
            media.tts = lambda text, out, *a, **k: out
            media.duration = lambda p: 1.0
            media._append_pcm = lambda *a, **k: None
            academy.render = lambda s, ch, out, rv=None: out
            academy.delta = lambda *a: None
            academy.seg_clip = lambda *a, **k: (pics.append(a[2]), a[4])[1]
            academy.ticker_assets = lambda wd: None
            st._pref = {"mode": "auto"}
            sc = {"title": "मुग़ल साम्राज्य | One Shot", "slides": [self.slide(None, qno=i) for i in (1, 2)]}
            for x in sc["slides"]: x.pop("_theme")
            wd = tempfile.mkdtemp()
            media._academy_video(sc, wd, "arjun", "+0%", None, None)
            self.assertEqual(sc["theme"], "itihas")
            self.assertTrue(pics and all(os.path.exists(p) for p in pics))
            self.assertEqual({x["pic_source"] for x in sc["slides"]}, {"emblem"})
        finally:
            for k, v in sv.items(): setattr(media, k, v)
            for k, v in sa.items(): setattr(academy, k, v)
            st._pref = None


class Shorts916(NetCase):
    mode = "ai"

    def test_short_card_image_top_right_all_themes(self):
        x, y, size = shorts.PIC_BOX
        for k in st.THEMES:
            th = shorts.theme_for(k)
            pic = media.slide_image(self.slide(k), f"{self.wd}/{k}.jpg", k)
            out = shorts.card("इतिहास", 1, 5, LONG_Q[:60], OPTS, None, f"{self.wd}/{k}_c.png", th, show=4, pic=pic)
            im = Image.open(out); self.assertEqual(im.size, (shorts.SW, shorts.SH))
            bb, cnt = magenta_mask(im)
            self.assertIsNotNone(bb, k); self.assertGreater(cnt, 250 ** 2, k)
            self.assertGreaterEqual(bb[0], shorts.SW // 2, f"{k}: तस्वीर दाएँ नहीं")
            self.assertLessEqual(bb[3], 430, f"{k}: तस्वीर प्रश्न/पट्टी पर")             # पट्टी 430 से शुरू
            ans = shorts.card("इतिहास", 1, 5, LONG_Q[:60], OPTS, 1, f"{self.wd}/{k}_a.png", th, pic=pic)
            self.assertIsNotNone(magenta_mask(Image.open(ans))[0], k)

    def test_short_card_without_pic_still_ok(self):
        out = shorts.card("GK", 1, 5, "प्रश्न?", ["a", "b", "c", "d"], None, f"{self.wd}/n.png", shorts.theme_for("vigyan"), pic=None)
        self.assertIsNone(magenta_mask(Image.open(out))[0])
        out = shorts.card("GK", 1, 5, "प्रश्न?", ["a", "b", "c", "d"], None, f"{self.wd}/m.png", shorts.theme_for("base"),
                          pic=f"{self.wd}/missing.jpg")
        self.assertTrue(os.path.exists(out))

    def test_pick_theme(self):
        st._pref = {"mode": "itihas"}
        try:
            self.assertEqual(shorts.pick_theme("कुछ भी")["key"], "itihas")
            st._pref = {"mode": "auto"}
            self.assertEqual(shorts.pick_theme("भारतीय संविधान")["key"], "rajniti")
            self.assertIn(shorts.pick_theme("आज की बातें"), shorts.THEMES)            # विषय न मिले → पुराने रंग
        finally:
            st._pref = None


class Previews(NetCase):
    mode = "ai"

    def test_preview_uses_question_image_for_question_frames(self):
        out = st.preview("rajniti", f"{self.wd}/p.jpg", wd=self.wd)
        im = Image.open(out).convert("RGB")
        self.assertIsNotNone(magenta_mask(im.crop((640, 0, 1280, 360)))[0])   # प्रश्न वाला फ़्रेम (ऊपर-दाएँ)
        self.assertIsNone(magenta_mask(im.crop((0, 0, 640, 360)))[0])        # शीर्षक फ़्रेम = विषय-चिह्न
        self.assertTrue(all(v.get("image_prompt") for v in [st.demo_script(k)["slides"][1] for k in st.THEMES]))


if __name__ == "__main__":
    unittest.main()
