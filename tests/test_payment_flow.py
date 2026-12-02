"""भुगतान flow का टेस्ट (असली headless Chromium, नकली gateway): python3 -m unittest tests/test_payment_flow.py"""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TMP = tempfile.mkdtemp(); os.environ["DATA_DIR"] = TMP
import agent, browser

FORM = """<html><body><h2>Scholarship Application</h2>
<label for=n>Name</label><input id=n name=name required>
<p>Application Fee: Rs. 250</p>
<a href="gateway.html"><button>Pay Now</button></a></body></html>"""
GATEWAY = """<html><body><h3>Payment Gateway</h3><p>Amount payable ₹ 250.00</p>
<button onclick="document.getElementById('q').style.display='block'">UPI / QR</button>
<button>Credit Card</button>
<label for=v>Enter UPI ID</label><input id=v>
<label for=pin>UPI PIN</label><input id=pin>
<div id=q style="display:none"><img class="upi-qr" alt="scan qr" width=200 height=200
 src="data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='200' height='200'><rect width='200' height='200' fill='black'/></svg>">
<a href="upi://pay?pa=college@sbi&am=250&cu=INR">pay</a></div>
<script>setTimeout(()=>{ if(window.PAYSOON) location.href='success.html' }, 50); window.go=()=>location.href='success.html'</script>
</body></html>"""
SUCCESS = """<html><body><h2>Payment Successful</h2><p>Transaction ID: TXN123456</p><p>Application No: SCH/2026/0099</p>
<a id=r href="receipt.pdf" download>Download Receipt</a></body></html>"""


class FakeIO:
    def __init__(self, answers, peeks=()):
        self.answers = list(answers); self.peeks = list(peeks); self.sent = []; self.photos = []; self.docs = []
    def send(self, t): self.sent.append(t)
    def typing(self): pass
    def photo(self, p, cap=""): self.photos.append(cap)
    def doc(self, p, cap=""): self.docs.append((p, cap))
    def ask(self, q, wait=900): self.sent.append("Q:" + q); return (self.answers.pop(0) if self.answers else "ना"), {}
    def peek(self, wait=8):
        if self.peeks:
            v = self.peeks.pop(0)
            if callable(v): v = v()
            return v
        return None


class Pay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.mkdtemp()
        for n, h in (("form.html", FORM), ("gateway.html", GATEWAY), ("success.html", SUCCESS)):
            open(os.path.join(d, n), "w").write(h)
        open(os.path.join(d, "receipt.pdf"), "wb").write(b"%PDF-1.4\n%fake\n")
        cls.d = d

    def els(self):
        return {(e.get("label") or e.get("text") or ""): e for e in browser.elements()}

    def test_kinds(self):
        browser.open_url("file://" + self.d + "/gateway.html")
        e = self.els()
        self.assertEqual(browser.kind_of(e["Enter UPI ID"]), "upi_id")
        self.assertEqual(browser.kind_of(e["UPI PIN"]), "secret")
        self.assertEqual(browser.kind_of(e["UPI / QR"]), "payment")
        self.assertEqual(browser.kind_of({"label": "Pin Code", "hint": "pincode"}), "field")

    def test_full_agent_flow(self):
        """fee confirm → Pay Now → UPI/QR → payment_wait (QR भेजा, साइट success) → download रसीद → final"""
        url = "file://" + self.d + "/form.html"
        browser.open_url(url)
        ids = lambda: self.els()
        script = []
        def nxt(msgs):
            return script.pop(0)()
        def J(**k): return lambda: json.dumps(k, ensure_ascii=False)
        script += [
            J(tool="browser_open", args={"url": url}),
            lambda: json.dumps({"tool": "browser_fill", "args": {"id": ids()["Name"]["id"], "value": "Sonu Kumar"}}),
            lambda: json.dumps({"tool": "browser_click", "args": {"id": ids()["Pay Now"]["id"]}}),     # बिना confirm → रुकना चाहिए
            J(tool="confirm", args={"summary": "₹250 आवेदन शुल्क — भुगतान पेज खोलूँ?"}),
            lambda: json.dumps({"tool": "browser_click", "args": {"id": ids()["Pay Now"]["id"]}}),
            lambda: json.dumps({"tool": "browser_click", "args": {"id": ids()["UPI / QR"]["id"]}}),    # pay_ok से बिना दोबारा पूछे
            lambda: json.dumps({"tool": "browser_fill", "args": {"id": ids()["UPI PIN"]["id"], "value": "1234"}}),  # कभी नहीं
            lambda: json.dumps({"tool": "browser_fill", "args": {"id": ids()["Enter UPI ID"]["id"], "value": "9800000000@ybl"}}),  # यूज़र ने नहीं बताया
            J(tool="payment_wait", args={}),
            lambda: json.dumps({"tool": "browser_download", "args": {"id": ids()["Download Receipt"]["id"]}}),
            J(tool="page_pdf", args={"name": "acknowledgement"}),
            J(final="आवेदन संख्या SCH/2026/0099, Transaction ID TXN123456"),
        ]
        results = []
        orig = agent.chat
        def fake_chat(msgs, **k):
            if msgs[-1]["role"] == "user" and msgs[-1]["content"].startswith("["): results.append(msgs[-1]["content"])
            return nxt(msgs), "fake"
        agent.chat = fake_chat
        io = FakeIO(answers=["हाँ"], peeks=[None, lambda: (browser.page().evaluate("window.go()"), "हो गया")[1]])
        try:
            out = agent.run(io, "/form scholarship — नाम Sonu Kumar", 1, max_steps=30)
        finally:
            agent.chat = orig
        R = "\n####\n".join(results)
        self.assertIn("रुको: यह भुगतान बटन है", results[2])
        self.assertIn("हाँ", results[3])
        self.assertIn("दबा दिया", results[4]); self.assertIn("दबा दिया", results[5])
        self.assertIn("⛔ यह पासवर्ड/बैंक/कार्ड", results[6])
        self.assertIn("⛔ UPI ID यूज़र से पूछो", results[7])
        self.assertTrue(results[8].startswith("[payment_wait का नतीजा]\nसफल"), results[8][:200])
        self.assertTrue(any("₹250" in s for s in io.sent), io.sent)
        self.assertIn("💳 भुगतान QR / पेज", io.photos)
        self.assertTrue(any("upi://pay" in s for s in io.sent))
        self.assertTrue(any("भुगतान सफल" in s for s in io.sent))
        self.assertTrue(io.docs[0][0].endswith("receipt.pdf"))
        self.assertTrue(io.docs[1][0].endswith("acknowledgement.pdf")); self.assertGreater(os.path.getsize(io.docs[1][0]), 1000)
        self.assertIn("SCH/2026/0099", out)
        self.assertEqual(browser.page().query_selector("#pin") and browser.page().eval_on_selector("#pin", "x=>x.value") if "gateway" in browser.page().url else "", "")

    def test_qr_crop_and_stop(self):
        browser.open_url("file://" + self.d + "/gateway.html")
        browser.page().evaluate("document.getElementById('q').style.display='block'")
        info = browser.pay_info()
        self.assertEqual(info["amount"], "250.00"); self.assertTrue(info["qr_found"]); self.assertIn("pa=college@sbi", info["upi"])
        from PIL import Image
        w, h = Image.open(info["shot"]).size; self.assertLess(w, 260); self.assertLess(h, 260)
        io = FakeIO([], peeks=["रोको"])
        self.assertEqual(agent.pay_wait(io, browser, wait=30, tick=0), "STOP")


if __name__ == "__main__":
    unittest.main()
