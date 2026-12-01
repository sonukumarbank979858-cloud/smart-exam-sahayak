"""Real headless Chromium (Playwright) the agent drives to fill forms — कदम-दर-कदम, सुरक्षित तरीके से।

नियम (agent.py इन्हें लागू करता है):
- हर field की जानकारी यूज़र से (Telegram पर) पूछकर ही भरना।
- captcha / OTP / final submit / भुगतान पर हमेशा रुककर यूज़र से पूछना।
- पासवर्ड, बैंक खाता, कार्ड, CVV, UPI PIN जैसे field bot कभी नहीं भरता।
- हर बड़े क़दम पर screenshot।
"""
import os, re

_pw = _browser = _page = None
LAST_DIALOG = {"text": "", "kind": ""}
ALLOW_CONFIRM = False   # JS confirm("क्या submit करें?") सिर्फ़ यूज़र की हाँ के बाद accept होगा

TAG_JS = r"""
() => {
  const out = []; let n = 0;
  const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const labelOf = e => {
    let t = e.getAttribute('aria-label') || '';
    if (!t && e.id) { const l = document.querySelector(`label[for="${CSS.escape(e.id)}"]`); if (l) t = l.innerText; }
    if (!t) { const l = e.closest('label'); if (l) t = l.innerText; }
    if (!t) t = e.placeholder || e.name || e.title || '';
    if (!t) { const p = e.closest('td,div,li'); const prev = p && p.previousElementSibling; if (prev) t = prev.innerText; }
    return (t || '').replace(/\s+/g, ' ').trim().slice(0, 80);
  };
  document.querySelectorAll('input,select,textarea,button,a[href],[role=button],[onclick],img').forEach(e => {
    if (!vis(e)) return; const type = (e.type || e.tagName).toLowerCase();
    if (type === 'hidden') return;
    const tag = e.tagName.toLowerCase();
    const hint = [e.id, e.name, e.className, e.getAttribute('src'), e.getAttribute('alt'), e.placeholder].join(' ').toLowerCase();
    if (tag === 'img' && !/captcha|kaptcha|securimage|verif/.test(hint)) return;   // सिर्फ़ captcha वाली तस्वीर
    n++; e.setAttribute('data-vy', n);
    let d = {id: n, tag, type, hint: hint.slice(0, 120)};
    if (tag === 'a' || tag === 'button' || e.getAttribute('role') === 'button' || type === 'submit')
      d.text = (e.innerText || e.value || '').replace(/\s+/g, ' ').trim().slice(0, 60);
    else if (tag !== 'img') d.label = labelOf(e);
    if (tag === 'select') { d.options = [...e.options].map(o => o.text.trim()).slice(0, 40); d.value = e.options[e.selectedIndex] ? e.options[e.selectedIndex].text.trim() : ''; }
    if (tag === 'input' || tag === 'textarea') { d.value = (type === 'password') ? (e.value ? '***' : '') : (e.value || '').slice(0, 40); if (type==='checkbox'||type==='radio') d.checked = e.checked; }
    if (e.required || e.getAttribute('aria-required') === 'true') d.required = true;
    if (e.disabled || e.readOnly) d.locked = true;
    out.push(d);
  });
  return out.slice(0, 160);
}
"""

# field का प्रकार पहचानना (label + id/name/class से)
CAPTCHA_RE = re.compile(r"captcha|kaptcha|securimage|verification code|security code|कैप्चा|सुरक्षा कोड|image code|enter (the )?code shown", re.I)
OTP_RE = re.compile(r"\botp\b|one.?time|ओटीपी|verification otp|mobile code|sms code", re.I)
SECRET_RE = re.compile(r"password|passwd|\bpwd\b|पासवर्ड|\bpin\b(?!\s*code)|\bm-?pin\b|\bupi\b|\bcvv\b|\bcvc\b|card ?number|"
                       r"debit card|credit card|\batm\b|account ?(no|number)|a/?c ?no|खाता ?(सं|न)|bank ?account|net ?banking|\bifsc\b|"
                       r"बैंक खाता|यूपीआई", re.I)
PAY_RE = re.compile(r"pay ?now|make payment|proceed to pay|payment gateway|pay fee|भुगतान|शुल्क जमा|net ?banking|"
                    r"razorpay|paytm|billdesk|sbiepay|\bpayu\b|\bupi\b", re.I)
SUBMIT_RE = re.compile(r"submit|final|confirm|lock|declare|सबमिट|जमा करें|पुष्टि|अंतिम|घोषणा", re.I)


def kind_of(e):
    """captcha | otp | secret | payment | submit | field | button"""
    words = " ".join(str(e.get(k, "")) for k in ("label", "text", "hint"))
    if e.get("type") == "password" or SECRET_RE.search(words): return "secret"
    if CAPTCHA_RE.search(words): return "captcha"
    if OTP_RE.search(words): return "otp"
    if e.get("text") is not None or e.get("type") == "submit":
        if PAY_RE.search(words): return "payment"
        if SUBMIT_RE.search(words): return "submit"
        return "button"
    return "field"


def _on_dialog(d):
    LAST_DIALOG.update(text=d.message, kind=d.type)
    if d.type == "alert" or ALLOW_CONFIRM: d.accept()
    else: d.dismiss()          # बिना हाँ के कोई "क्या आप submit करना चाहते हैं?" accept नहीं


def page():
    global _pw, _browser, _page
    if _page is None or _page.is_closed():
        from playwright.sync_api import sync_playwright
        _pw = _pw or sync_playwright().start()
        _browser = _browser or _pw.chromium.launch(args=["--no-sandbox"])
        ctx = _browser.new_context(locale="hi-IN", viewport={"width": 1280, "height": 900}, ignore_https_errors=True,
                                   user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36")
        ctx.on("page", lambda p: p.on("dialog", _on_dialog))
        _page = ctx.new_page()
        _page.set_default_timeout(30000)
        _page.on("dialog", _on_dialog)
    return _page


def _settle(p):
    try: p.wait_for_load_state("networkidle", timeout=15000)
    except Exception: pass
    if len(p.context.pages) > 1:  # a click opened a new tab: follow it
        globals()["_page"] = p.context.pages[-1]


def open_url(url):
    if not re.match(r"^(https?|file)://", url): url = "https://" + url
    p = page(); p.goto(url, wait_until="domcontentloaded", timeout=45000); _settle(p)
    return view()


def elements():
    return page().evaluate(TAG_JS)


def describe(els):
    lines = []
    for e in els:
        k = kind_of(e)
        d = f"[{e['id']}] {e['tag']}/{e['type']}"
        if e.get("text"): d += f" \"{e['text']}\""
        if e.get("label"): d += f" label=\"{e['label']}\""
        if e.get("value"): d += f" value=\"{e['value']}\""
        if "checked" in e: d += f" checked={e['checked']}"
        if e.get("options"): d += " options=" + "|".join(e["options"])
        if e.get("required"): d += " *ज़रूरी"
        if e.get("locked"): d += " (बंद)"
        if k != "field" and k != "button":
            d += {"captcha": " ⚠CAPTCHA", "otp": " ⚠OTP", "secret": " ⛔पासवर्ड/बैंक-यूज़र खुद भरे",
                  "payment": " ⛔भुगतान", "submit": " ⚠FINAL/SUBMIT-पहले confirm"}[k]
        lines.append(d)
    return lines


def alerts(els=None, text=None):
    """पेज पर रुकने लायक चीज़ें: captcha, OTP, पासवर्ड/बैंक field, भुगतान।"""
    els = els if els is not None else elements()
    kinds = {kind_of(e) for e in els}
    try: text = text if text is not None else page().inner_text("body")[:4000]
    except Exception: text = text or ""
    out = []
    if "captcha" in kinds: out.append("captcha")
    if "otp" in kinds or re.search(r"otp (has been )?sent|ओटीपी भेजा", text, re.I): out.append("otp")
    if "secret" in kinds: out.append("secret")
    if "payment" in kinds or PAY_RE.search(page().url if _page else ""): out.append("payment")
    return out


def view():
    p = page()
    els = elements()
    txt = p.inner_text("body")[:2500] if p.query_selector("body") else ""
    al = alerts(els, txt)
    warn = ""
    if al:
        warn = "\n⚠ इस पेज पर: " + ", ".join({"captcha": "CAPTCHA (screenshot भेजकर ask_user)", "otp": "OTP (ask_user)",
                                              "secret": "पासवर्ड/बैंक field (खुद मत भरो)", "payment": "भुगतान (रुको, खुद मत करो)"}[a] for a in al)
    if LAST_DIALOG["text"]:
        warn += f"\n💬 साइट का संदेश ({LAST_DIALOG['kind']}): {LAST_DIALOG['text'][:300]}"; LAST_DIALOG["text"] = ""
    return (f"URL: {p.url}\nTitle: {p.title()}{warn}\n--- पेज का text ---\n{txt}\n--- fields/buttons ---\n"
            + "\n".join(describe(els)))


def missing():
    """खाली ज़रूरी fields की सूची — यूज़र से एक साथ पूछने के लिए।"""
    out = []
    for e in elements():
        if e["tag"] in ("input", "select", "textarea") and e.get("required") and not e.get("locked"):
            if e.get("type") in ("checkbox", "radio"):
                if e.get("checked"): continue
            elif e.get("value") and not re.match(r"^(--|select|चुनें)", str(e["value"]), re.I): continue
            out.append({"id": e["id"], "label": e.get("label", ""), "kind": kind_of(e), "options": e.get("options", [])[:15]})
    return out


def info(i):
    for e in elements():
        if e["id"] == int(i): return e
    raise RuntimeError(f"[{i}] नहीं मिला, पहले browser_view करो")


def _el(i):
    e = page().query_selector(f'[data-vy="{int(i)}"]')
    if not e: raise RuntimeError(f"[{i}] नहीं मिला, पहले browser_view करो")
    return e


def fill(i, value):
    e = _el(i); value = str(value)
    try:
        e.fill(value)
    except Exception:
        e.click(); e.press("Control+A"); e.type(value, delay=30)
    got = e.evaluate("x => x.value") or ""
    if got.strip() != value.strip():          # कुछ साइट (datepicker/mask) fill नहीं मानतीं
        e.evaluate("(x, v) => { x.value = v; x.dispatchEvent(new Event('input', {bubbles:true})); x.dispatchEvent(new Event('change', {bubbles:true})); }", value)
        got = e.evaluate("x => x.value") or ""
    return "भर दिया" if got.strip() == value.strip() else f"भरा, पर field में अब '{got[:40]}' है — जाँचो"


def select(i, option):
    e = _el(i)
    try: e.select_option(label=str(option))
    except Exception:
        opts = e.evaluate("s => [...s.options].map(o => o.text.trim())")
        m = [o for o in opts if str(option).lower() in o.lower()]
        if not m: raise RuntimeError(f"विकल्प नहीं मिला। विकल्प: {opts[:30]}")
        e.select_option(label=m[0])
    _settle(page())     # कई सरकारी साइट (ज़िला → प्रखंड) select के बाद पेज बदलती हैं
    return "चुन लिया"


def check(i, on=True):
    e = _el(i)
    if on: e.check()
    else: e.uncheck()
    return "टिक कर दिया" if on else "टिक हटा दिया"


def click_text(i):
    e = _el(i)
    return (e.inner_text() or e.get_attribute("value") or "").strip()


def click(i):
    p = page(); before = p.url
    _el(i).click(); _settle(p)
    v = view()
    return ("दबा दिया" + (" (नया पेज खुला)" if page().url != before else "")) + "\n" + v[:3500]


def changed_page(before_url):
    return _page is not None and page().url != before_url


def upload(i, path):
    _el(i).set_input_files(path); return "फ़ाइल लगा दी"


def screenshot(path="/tmp/shot.png", full=False):
    page().screenshot(path=path, full_page=full); return path


def shot_element(i, path="/tmp/captcha.png"):
    """सिर्फ़ captcha वाली तस्वीर/हिस्से की फोटो (साफ़ दिखे)।"""
    _el(i).screenshot(path=path); return path


def captcha_image():
    for e in elements():
        if e["tag"] == "img" and kind_of(e) == "captcha":
            return e["id"]
    return None
