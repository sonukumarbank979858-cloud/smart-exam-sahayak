"""RTPS (Day 4) टेस्ट — असली पोर्टल/Telegram के बिना: python3.12 -m unittest tests/test_rtps.py"""
import io as _io, json, os, shutil, sys, tempfile, types, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("TELEGRAM_TOKEN", "x")
os.environ["DATA_DIR"] = tempfile.mkdtemp()
import rtps, privacy, formdocs
from PIL import Image

AADHAAR = "503621115596"          # Verhoeff से सही, नकली नंबर
TMP = tempfile.mkdtemp()


def img(name="p.jpg", size=(1600, 2000)):
    p = os.path.join(TMP, name); Image.effect_noise(size, 60).convert("RGB").save(p, quality=95); return p


class FakeIO:
    """script: हर ask का जवाब — str या (str, {नाम: path})।"""
    def __init__(self, script):
        self.script = list(script); self.asked, self.sent, self.photos, self.docs = [], [], [], []
    def ask(self, q, wait=900):
        self.asked.append(q)
        if not self.script: raise AssertionError("अनपेक्षित सवाल: " + q)
        a = self.script.pop(0)
        if isinstance(a, tuple):
            text, files = a
            out = {}
            for n, src in files.items():           # Telegram download जैसा: /tmp में नई कॉपी
                dst = os.path.join(TMP, "dl_" + n); shutil.copy(src, dst); out[n] = dst
            return text, out
        return a, {}
    def send(self, t): self.sent.append(t)
    def photo(self, p, c=""): self.photos.append((p, c)); assert os.path.exists(p)
    def doc(self, p, c=""): self.docs.append((p, c, os.path.getsize(p)))


MALE = ["SONU KUMAR", "सोनू कुमार", "पुरुष", "RAM KUMAR", "राम कुमार", "SITA DEVI", "सीता देवी", "9876543210", "नहीं",
        AADHAAR, "बेगूसराय", "पता नहीं", "डंडारी", "ग्राम पंचायत", "बांक", "5", "Bank", "Bank", "डंडारी", "851211", "छात्र"]


def full_profile():
    rtps.save_profile({"name_en": "SONU KUMAR", "name_hi": "सोनू कुमार", "gender": "पुरुष", "salutation": "श्री",
                       "father_en": "RAM KUMAR", "father_hi": "राम कुमार", "mother_en": "SITA DEVI", "mother_hi": "सीता देवी",
                       "mobile": "9876543210", "email": "", "aadhaar": AADHAAR, "district": "बेगूसराय", "subdivision": "",
                       "block": "डंडारी", "local_body": "ग्राम पंचायत", "panchayat": "बांक", "ward": "5", "village": "Bank",
                       "post_office": "Bank", "police_station": "डंडारी", "pin": "851211", "profession": "छात्र"})


class FakePortal:
    OPTS = {
        "salutation": ["Please Select", "श्री", "श्रीमती", "सुश्री", "कोई अभिवादन नहीं"],
        "district": ["Please Select", "BANKA/बांका", "BEGUSARAI/बेगूसराय", "BHAGALPUR/भागलपुर"],
        "subdivision": ["Please Select", "BAKHRI/बखरी", "BALIA/बलिया", "BEGUSARAI/बेगूसराय", "MANJHAUL/मंझौल", "TEGHRA/तेघरा"],
        "panchayat": ["Please Select", "BANK/बांक", "DANDARI/डंडारी", "KATHARI/कटहरी"],
        "police_station": ["Please Select", "BALIA PS/बलिया थाना", "DANDARI PS/डंडारी थाना", "TEGHRA PS/तेघरा थाना"],
        "profession": ["Please Select", "छात्र / Student", "किसान / Farmer"],
        "category": ["Please Select", "अत्यंत पिछड़ा वर्ग (अनुसूची-1)", "पिछड़ा वर्ग (अनुसूची-2)", "अनुसूचित जाति", "गैर आरक्षित"],
        "caste": ["Please Select", "Kurmi / कुर्मी", "Kushwaha (Koiri) / कुशवाहा (कोईरी)", "Yadav / यादव"],
    }
    BLOCKS = {"BALIA/बलिया": ["Please Select", "BALLIA/बलिया", "DANDARI/डंडारी", "SAHEBPUR KAMAL/साहेबपुरकमाल"],
              "BAKHRI/बखरी": ["Please Select", "BAKHRI/बखरी", "GADHPURA/गढ़पुरा"]}

    def __init__(self, after=None):
        self.calls, self.sel, self.uploads, self.after = [], {}, [], list(after or [])
        self.proceeded = self.submitted = self.closed = False
    def open(self, sid): self.calls.append(("open", sid))
    def text(self, k, v): self.calls.append(("text", k, v))
    def options(self, k, wait=12):
        if k == "block": return self.BLOCKS.get(self.sel.get("subdivision"), ["Please Select"])
        return self.OPTS.get(k, [])
    def select(self, k, v):
        assert v in self.options(k) or k == "state", (k, v)
        self.sel[k] = v; self.calls.append(("select", k, v))
    def radio(self, k, v, optional=False): self.calls.append(("radio", k, v))
    def check(self, k, on=True, optional=False): self.calls.append(("check", k, on))
    def office(self, block=""): return "DANDARI - Rural/Urban"
    def otp_pending(self): return False
    def upload(self, which, path):
        assert os.path.exists(path); self.uploads.append((which, os.path.getsize(path) / 1024))
    def upload_here(self, path): self.uploads.append(("here", os.path.getsize(path) / 1024))
    def errors(self): return []
    def captcha_image(self, path): Image.new("RGB", (200, 45), "white").save(path); return path
    def fill_captcha(self, t): self.calls.append(("captcha", t))
    def screenshot(self, path): Image.new("RGB", (100, 100)).save(path); return path
    def proceed(self): self.proceeded = True; return self.after.pop(0) if self.after else {"error": "x"}
    def state(self): return self.after.pop(0) if self.after else {}
    def submit(self): self.submitted = True; return self.after.pop(0)
    def save_ack(self, path): open(path, "wb").write(b"%PDF-1.4 ack"); return path
    def close(self): self.closed = True


def tmp_left():
    return os.path.isdir(rtps.TMP_ROOT) and any(os.scandir(rtps.TMP_ROOT))


class Profile(unittest.TestCase):
    def setUp(self): rtps.delete_profile()

    def test_one_question_at_a_time_male(self):
        io = FakeIO(MALE[:7] + ["123"] + MALE[7:])                     # पहले ग़लत मोबाइल '123'
        out = rtps.handle(io, "मेरी जानकारी", None, formdocs)
        self.assertIn("सहेज ली", out)
        p = json.load(open(rtps.PROFILE, encoding="utf-8"))
        self.assertEqual(p["salutation"], "श्री"); self.assertNotIn("husband_en", p)
        self.assertEqual(p["mobile"], "9876543210"); self.assertEqual(p["aadhaar"], AADHAAR); self.assertEqual(p["subdivision"], "")
        self.assertTrue(all(q.count("?") <= 2 for q in io.asked))       # हर बार एक ही सवाल
        self.assertTrue(any("10 अंकों" in s for s in io.sent))           # ग़लत मोबाइल पर दोबारा पूछा
        self.assertNotIn(AADHAAR, out); self.assertIn("XXXX XXXX 5596", out)
        self.assertNotIn("अभिवादन", " ".join(io.asked)); self.assertNotIn("पति", " ".join(io.asked))

    def test_female_asks_salutation_and_husband(self):
        script = ["RITA KUMARI", "रीता कुमारी", "स्त्री", "सुश्री", "RAM", "राम", "SITA", "सीता", "नहीं"] + MALE[7:]
        rtps.handle(FakeIO(script), "मेरी जानकारी", None, formdocs)
        p = rtps.load_profile()
        self.assertEqual(p["salutation"], "सुश्री"); self.assertEqual(p["husband_en"], ""); self.assertNotIn("husband_hi", p)

    def test_show_change_delete(self):
        full_profile()
        v = rtps.handle(FakeIO([]), "मेरी जानकारी दिखाओ", None, formdocs)
        self.assertIn("XXXX XXXX 5596", v); self.assertNotIn(AADHAAR, v)
        self.assertIn("✅", rtps.handle(FakeIO([]), "बदलो मोबाइल 9123456789", None, formdocs))
        self.assertEqual(rtps.load_profile()["mobile"], "9123456789")
        self.assertIn("⚠️", rtps.handle(FakeIO([]), "बदलो आधार 123412341234", None, formdocs))
        self.assertIn("✅", rtps.handle(FakeIO([]), "बदलो पिता का नाम SHYAM KUMAR", None, formdocs))
        self.assertEqual(rtps.load_profile()["father_en"], "SHYAM KUMAR")
        r = rtps.handle(FakeIO([]), "बदलो ज़िला पटना", None, formdocs)
        self.assertNotIn("block", rtps.load_profile()); self.assertIn("फिर पूछूँगा", r)
        self.assertIn("कुछ नहीं", rtps.handle(FakeIO(["नहीं"]), "मेरी जानकारी मिटाओ", None, formdocs))
        self.assertTrue(os.path.exists(rtps.PROFILE))
        rtps.handle(FakeIO(["हाँ"]), "मेरी जानकारी मिटाओ", None, formdocs)
        self.assertFalse(os.path.exists(rtps.PROFILE))

    def test_cancel_keeps_answers(self):
        out = rtps.handle(FakeIO(["SONU KUMAR", "रद्द"]), "मेरी जानकारी", None, formdocs)
        self.assertIn("रोक दिया", out); self.assertEqual(rtps.load_profile()["name_en"], "SONU KUMAR")


class Privacy(unittest.TestCase):
    def test_redact_stream(self):
        privacy.register("SONU KUMAR", "सोनू कुमार", "Village Bank")
        buf = _io.StringIO(); s = privacy.RedactStream(buf)
        s.write(f"name SONU KUMAR / sonu kumar / सोनू कुमार aadhaar {AADHAAR} 5036 2111 5596 mob 9876543210 +91 9876543210 ok 2026\n")
        out = buf.getvalue()
        for bad in ("SONU", "sonu", "सोनू", AADHAAR, "5036 2111", "9876543210"): self.assertNotIn(bad, out)
        self.assertIn("ok 2026", out)
        self.assertEqual(privacy.mask_aadhaar(AADHAAR), "XXXX XXXX 5596")

    def test_logging_filter(self):
        import logging
        rec = logging.LogRecord("x", 20, "f", 1, "aadhaar %s", (AADHAAR,), None)
        privacy.RedactFilter().filter(rec); self.assertNotIn(AADHAAR, rec.getMessage())


class Matching(unittest.TestCase):
    def test_options(self):
        F = FakePortal.OPTS
        self.assertEqual(rtps.match_option("begusarai", F["district"])[1], "BEGUSARAI/बेगूसराय")
        self.assertEqual(rtps.match_option("बेगुसराय", F["district"])[1], "BEGUSARAI/बेगूसराय")     # ु / ू फ़र्क
        self.assertEqual(rtps.match_option("dandari", FakePortal.BLOCKS["BALIA/बलिया"])[1], "DANDARI/डंडारी")
        self.assertEqual(rtps.match_option("बलिया", F["subdivision"])[1], "BALIA/बलिया")
        self.assertEqual(rtps.match_option("Balia", FakePortal.BLOCKS["BALIA/बलिया"])[1], "BALLIA/बलिया")  # ll/l
        self.assertEqual(rtps.match_option("डंडारी", F["police_station"])[1], "DANDARI PS/डंडारी थाना")
        self.assertEqual(rtps.match_option("yadav", F["caste"])[1], "Yadav / यादव")
        self.assertEqual(rtps.match_option("कोईरी", F["caste"])[1], "Kushwaha (Koiri) / कुशवाहा (कोईरी)")
        self.assertEqual(rtps.match_option("xyzabc", F["caste"])[0], "none")
        st, _, c = rtps.match_option("bank", ["BANKA/बांका", "BANK/बांक"]); self.assertEqual(st, "ok")

    def test_ambiguous_asks_user(self):
        io = FakeIO(["2"])
        got = rtps.choose(io, "प्रखंड", "ban", ["Please Select", "BANKA/बांका", "BANK/बांक", "BHAGALPUR/भागलपुर"])
        self.assertIn(got, ("BANKA/बांका", "BANK/बांक")); self.assertEqual(len(io.asked), 1)

    def test_choices_and_validation(self):
        self.assertEqual(rtps.validate("category", "choice", "obc")[0], "पिछड़ा वर्ग (अनुसूची-2)")
        self.assertEqual(rtps.validate("category", "choice", "ebc")[0], "अत्यंत पिछड़ा वर्ग (अनुसूची-1)")
        self.assertEqual(rtps.validate("gender", "choice", "male")[0], "पुरुष")
        self.assertIsNone(rtps.validate("pin", "pin", "8512")[0])
        self.assertEqual(rtps.parse_rupees("1.2 लाख"), 120000); self.assertEqual(rtps.parse_rupees("60,000"), 60000)
        self.assertEqual(rtps.command("RTPS जाति प्रमाण पत्र बनाओ"), ("apply", "caste"))
        self.assertEqual(rtps.command("rtps आय प्रमाण-पत्र बनाओ"), ("apply", "income"))
        self.assertEqual(rtps.command("निवास प्रमाण पत्र बनाओ"), ("apply", "residence"))
        self.assertEqual(rtps.command("RTPS स्थिति BCCCO/2026/12345 02/12/2026"), ("status", ("BCCCO/2026/12345", "02/12/2026")))
        self.assertIsNone(rtps.command("जाति क्या होती है?"))


class Docs(unittest.TestCase):
    def test_photo_to_portal_limits(self):
        wd = rtps.Workdir().__enter__()
        io = FakeIO([("", {"photo.jpg": img("big.jpg", (3000, 4000))})])
        path, info = rtps.make_photo(io, wd, formdocs)
        kb = os.path.getsize(path) / 1024
        self.assertTrue(20 <= kb <= 350, kb); self.assertEqual((info["w"], info["h"]), (350, 450))
        io = FakeIO([("", {"doc.jpg": img("doc.jpg", (2500, 3500))})])
        pdf = rtps.make_doc_pdf(io, wd, formdocs, "राशन कार्ड")
        self.assertTrue(pdf.endswith(".pdf")); self.assertLessEqual(os.path.getsize(pdf) / 1024, 1024)
        wd.__exit__(None, None, None); self.assertFalse(os.path.exists(wd.path))


class Flow(unittest.TestCase):
    def setUp(self):
        rtps.delete_profile(); full_profile()
        for f in (rtps.APPS,):
            if os.path.exists(f): os.remove(f)
        self.photo = img("me.jpg")

    def caste_script(self, final):
        return ["पिछड़ा वर्ग (अनुसूची-2)", "यादव", "1", ("", {"me.jpg": self.photo}), "हाँ", "123456", final]

    def test_stops_before_final_submit(self):
        portal = FakePortal()
        io = FakeIO(self.caste_script("नहीं"))
        out = rtps.apply(io, "caste", portal, formdocs)
        self.assertIn("रोक दिया", out); self.assertFalse(portal.proceeded); self.assertTrue(portal.closed)
        self.assertEqual(portal.uploads[0][0], "photo"); self.assertTrue(20 <= portal.uploads[0][1] <= 350)
        self.assertFalse(tmp_left()); self.assertFalse(os.path.exists(os.path.join(TMP, "dl_me.jpg")))
        self.assertTrue(any("XXXX XXXX 5596" in s for s in io.sent)); self.assertFalse(any(AADHAAR in s for s in io.sent))
        self.assertTrue(io.photos)                                        # screenshot + captcha
        p = rtps.load_profile()                                          # सही विकल्प सहेजे गए
        self.assertEqual(p["subdivision"], "BALIA/बलिया"); self.assertEqual(p["block"], "DANDARI/डंडारी")
        self.assertEqual(p["caste"], "Yadav / यादव"); self.assertEqual(p["police_station"], "DANDARI PS/डंडारी थाना")
        self.assertIn(("captcha", "123456"), portal.calls)
        self.assertIn(("radio", "caste_evidence", rtps.CASTE_EVIDENCE[0]), portal.calls)

    def test_no_upload_without_yes(self):
        portal = FakePortal()
        out = rtps.apply(FakeIO(["पिछड़ा वर्ग (अनुसूची-2)", "यादव", "1", ("", {"me.jpg": self.photo}), "नहीं"]), "caste", portal, formdocs)
        self.assertIn("अपलोड", out); self.assertEqual(portal.uploads, []); self.assertFalse(tmp_left())

    def test_full_with_ack(self):
        portal = FakePortal(after=[{"submit": "Submit", "_submit_n": 9}, {"ack": "BCCCO/2026/1234567"}])
        io = FakeIO(self.caste_script("हाँ") + ["हाँ"])
        out = rtps.apply(io, "caste", portal, formdocs)
        self.assertIn("BCCCO/2026/1234567", out); self.assertTrue(portal.submitted)
        self.assertEqual(rtps.load_apps()[0]["ref"], "BCCCO/2026/1234567")
        self.assertTrue(any("पावती" in d[1] for d in io.docs)); self.assertFalse(tmp_left())
        with open(rtps.PROFILE, encoding="utf-8") as f: self.assertNotIn(".jpg", f.read())

    def test_income_never_guesses(self):
        portal = FakePortal()
        io = FakeIO(["0", "60 हज़ार", "0", "abc", "5000", "हाँ", "3", "छात्रवृत्ति", ("", {"me.jpg": self.photo}), "हाँ", "1234", "नहीं"])
        rtps.apply(io, "income", portal, formdocs)
        self.assertIn(("text", "inc_agri", "60000"), portal.calls); self.assertIn(("text", "total", "65000"), portal.calls)
        self.assertIn(("check", "अन्यान्य अभिलेख", True), portal.calls); self.assertFalse(portal.proceeded)

    def test_residence(self):
        portal = FakePortal()
        io = FakeIO(["स्थायी", "6", "नहीं", ("", {"me.jpg": self.photo}), "हाँ", "1234", "नहीं"])
        rtps.apply(io, "residence", portal, formdocs)
        self.assertIn(("radio", "res_type", "स्थायी"), portal.calls); self.assertIn(("radio", "res_evidence", "राशन कार्ड"), portal.calls)
        self.assertFalse(tmp_left())

    def test_crash_still_cleans(self):
        class Boom(FakePortal):
            def open(self, sid): raise RuntimeError("पोर्टल बंद")
        with self.assertRaises(RuntimeError):
            rtps.apply(FakeIO(["पिछड़ा वर्ग (अनुसूची-2)", "यादव", "1", ("", {"me.jpg": self.photo})]), "caste", Boom(), formdocs)
        self.assertFalse(tmp_left())

    def test_nothing_private_on_stdout(self):
        old_o, old_e = sys.stdout, sys.stderr
        buf = _io.StringIO(); sys.stdout = sys.stderr = privacy.RedactStream(buf)
        try:
            rtps.load_profile()
            print("debug", json.load(open(rtps.PROFILE, encoding="utf-8")))     # ग़लती से छपे तब भी
            rtps.apply(FakeIO(self.caste_script("नहीं")), "caste", FakePortal(), formdocs)
        finally:
            sys.stdout, sys.stderr = old_o, old_e
        out = buf.getvalue()
        for bad in ("SONU KUMAR", "सोनू कुमार", "RAM KUMAR", "9876543210", AADHAAR, "851211"): self.assertNotIn(bad, out)

    def test_status_uses_saved_date(self):
        rtps.save_app("caste", "BCCCO/2026/1", "02/12/2026")
        class P(FakePortal):
            def track(s, ref, date, ask_captcha, cap, cert=None):
                assert cert == "caste"
                Image.new("RGB", (10, 10)).save(cap); s.got = (ref, date, ask_captcha(cap)); return {"text": "Under Process"}
        p = P(); out = rtps.handle(FakeIO(["AB12"]), "RTPS स्थिति BCCCO/2026/1", lambda: p, formdocs)
        self.assertEqual(p.got, ("BCCCO/2026/1", "02/12/2026", "AB12")); self.assertIn("Under Process", out)
        self.assertIn("BCCCO/2026/1", rtps.handle(FakeIO([]), "RTPS स्थिति", None, formdocs))


class BotWiring(unittest.TestCase):
    def test_bot_routes_rtps(self):
        for name in ("media", "jobs", "gdrive", "notes", "news", "shorts", "youtube", "weasyprint", "edge_tts"):
            try: __import__(name)
            except Exception: sys.modules[name] = types.ModuleType(name)
        import bot
        sent = []; old = bot.tg
        self.addCleanup(setattr, bot, "tg", old)
        bot.tg = lambda method, **kw: (sent.append(kw["data"].get("text", "")) if method == "sendMessage" else None) or {"ok": True}
        full_profile()
        bot.handle({"chat": {"id": bot.OWNER}, "from": {"id": bot.OWNER}, "text": "मेरी जानकारी दिखाओ"})
        self.assertTrue(any("XXXX XXXX 5596" in s for s in sent)); self.assertFalse(any(AADHAAR in s for s in sent))
        self.assertIn("RTPS", bot.HELP)


if __name__ == "__main__":
    unittest.main()
