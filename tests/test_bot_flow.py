"""bot.py के नए रास्ते (Telegram नकली): python3.12 -m unittest tests/test_bot_flow.py"""
import os, sys, tempfile, types, unittest, shutil
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("TELEGRAM_TOKEN", "x"); os.environ["DATA_DIR"] = tempfile.mkdtemp()
for name in ("media", "jobs", "gdrive", "notes", "news", "shorts", "youtube", "weasyprint", "edge_tts"):
    try: __import__(name)
    except Exception: sys.modules[name] = types.ModuleType(name)
import bot, reminders
from PIL import Image

SENT, DOCS = [], []
def fake_tg(method, **kw):
    if method == "sendMessage": SENT.append(kw["data"]["text"])
    if method == "sendDocument":
        f = kw["files"]["document"]; DOCS.append((f[0], kw["data"]["caption"]))
    return {"ok": True}
bot.tg = fake_tg
SRC = {}
def fake_download(fid, out): shutil.copy(SRC[fid], out); return out
bot.download = fake_download
OWNER = bot.OWNER

def msg(text=None, photo=None, doc=None, caption=None):
    m = {"chat": {"id": OWNER}, "from": {"id": OWNER}}
    if text is not None: m["text"] = text
    if caption: m["caption"] = caption
    if photo: SRC[photo] = photo; m["photo"] = [{"file_id": photo, "file_unique_id": os.path.basename(photo)}]
    if doc:
        SRC[doc] = doc; m["document"] = {"file_id": doc, "file_unique_id": os.path.basename(doc), "file_name": os.path.basename(doc),
                                          "mime_type": "application/pdf" if doc.endswith(".pdf") else "image/jpeg"}
    return m


class Flow(unittest.TestCase):
    def setUp(self):
        SENT.clear(); DOCS.clear(); reminders.FILE = os.path.join(tempfile.mkdtemp(), "r.json")
        self.d = tempfile.mkdtemp()
        self.img = os.path.join(self.d, "a.jpg"); Image.effect_noise((1500, 2000), 50).convert("RGB").save(self.img)

    def test_photo_caption(self):
        bot.handle(msg(photo=self.img, caption="फ़ोटो 20-50kb 200x230"))
        self.assertEqual(len(DOCS), 1); self.assertIn("200×230", DOCS[0][1])

    def test_command_then_photo(self):
        bot.handle(msg("sign ssc")); self.assertIn("भेजिए", SENT[-1])
        bot.handle(msg(doc=self.img)); self.assertIn("300×100", DOCS[-1][1]); self.assertIn("notice", DOCS[-1][1])

    def test_pdf_collect_and_shrink_and_merge(self):
        bot.handle(msg("pdf बनाओ"))
        bot.handle(msg(photo=self.img)); bot.handle(msg(doc=self.img))
        bot.handle(msg("बस"))
        name, cap = DOCS[-1]; self.assertIn("2 पेज", cap)
        pdf = os.path.join(self.d, "s.pdf"); bot.formdocs.images_to_pdf([self.img] * 3, pdf)
        bot.handle(msg(doc=pdf, caption="pdf छोटा 100kb")); self.assertIn("→", DOCS[-1][1])
        bot.handle(msg("pdf जोड़ो")); bot.handle(msg(doc=pdf)); bot.handle(msg(doc=pdf)); bot.handle(msg("done"))
        self.assertIn("2 PDF जुड़ गईं", DOCS[-1][1])

    def test_reminders(self):
        bot.handle(msg("याद दिलाना कल 10 बजे दवा लेना")); self.assertIn("✅", SENT[-1]); self.assertIn("दवा लेना", SENT[-1])
        bot.handle(msg("/reminders")); self.assertIn("1.", SENT[-1])
        bot.handle(msg("/remind हटाओ 1")); self.assertIn("हटा दिया", SENT[-1])
        bot.handle(msg("remind")); self.assertIn("ऐसे लिखिए", SENT[-1])


if __name__ == "__main__":
    unittest.main()
