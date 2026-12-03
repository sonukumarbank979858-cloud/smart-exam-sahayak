import os, sys, unittest, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import photoread
from PIL import Image, ImageDraw

class T(unittest.TestCase):
    def test_mode(self):
        d = photoread.detect_mode
        self.assertEqual(d("इसे हल करो"), "solve"); self.assertEqual(d("text पढ़ो"), "ocr")
        self.assertEqual(d("mcq बनाओ"), "mcq"); self.assertIsNone(d("")); self.assertIsNone(d("photo ssc"))
    def test_flow(self):
        p = tempfile.mktemp(suffix=".jpg"); im = Image.new("RGB", (3000, 2000), "white")
        ImageDraw.Draw(im).text((50, 50), "2+2=?", fill="black"); im.save(p)
        self.assertLessEqual(max(Image.open(__import__("io").BytesIO(photoread.prep(p))).size), 1800)
        sent = []
        calls = []
        def fake(m, vision=False, max_tokens=0): calls.append(vision); return "उत्तर 4", "x"
        self.assertTrue(photoread.handle(sent.append, fake, [p], "हल करो"))
        self.assertTrue(calls[0]); self.assertIn("उत्तर 4", " ".join(sent))
        self.assertFalse(photoread.handle(sent.append, fake, [p], ""))
if __name__ == "__main__": unittest.main()
