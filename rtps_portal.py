"""RTPS बिहार पोर्टल (serviceonline.bihar.gov.in) का Playwright driver — browser.py के उसी Chromium पर।

02-12-2026 को असली पोर्टल पर देखा (कुछ submit नहीं किया):
- बिना login सीधा आवेदन: /directApply.do?serviceId=465 (जाति), 464 (आय), 463 (निवास) — अंचल/RO स्तर।
  पहले होमपेज खोलना ज़रूरी, वरना "SESSION TIMED OUT"।
- हर फ़ॉर्म में field के id अलग हैं, इसलिए यहाँ सब कुछ label से पहचाना जाता है।
- ज़िला → अनुमंडल → प्रखंड → (ग्राम पंचायत चुनने पर) पंचायत: पीछे से (DWR) भरते हैं, इसलिए हर चुनाव के बाद इंतज़ार।
- विकल्प "BEGUSARAI/बेगूसराय" जैसे; फ़ोटो 20–350 KB; captcha img#captchaImage + #captchaAnswer; बटन #submit_btn "Proceed"।
Proceed के बाद के पेज (OTP, अनुलग्नक, final submit, पावती) असली पोर्टल पर नहीं देखे — state() उन्हें आम तरीक़े से पहचानता है।
"""
import os, re, time
import browser

BASE = "https://serviceonline.bihar.gov.in/"

CTRL_JS = r"""
() => { const out = []; let n = 0;
  const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const txt = x => ((x && x.innerText) || '').replace(/\s+/g, ' ').trim();
  document.querySelectorAll('input,select,textarea,button').forEach(e => {
    const type = (e.type || '').toLowerCase(); if (type === 'hidden') return;
    const v = vis(e); if (!v && type !== 'file') return;
    n++; e.setAttribute('data-rt', n);
    const base = (e.id || '').replace(/_txt$/, '').replace(/_\d+$/, '');
    let own = e.id ? txt(document.querySelector(`label[for="${CSS.escape(e.id)}"]`)) : '';
    let grp = (base && base !== e.id) ? txt(document.querySelector(`label[for="${CSS.escape(base)}"]`)) : '';
    if (!grp) { const td = e.closest('.tdata,.form-group,tr'); if (td) { const l = td.querySelector('label.lbl,label'); if (l && l.getAttribute('for') !== e.id) grp = txt(l); } }
    if (!own) own = grp;
    if (e.tagName === 'BUTTON' || type === 'submit' || type === 'button') own = txt(e) || e.value || '';
    out.push({n, tag: e.tagName.toLowerCase(), type, id: e.id, name: e.name || '', label: own.slice(0, 160), group: grp.slice(0, 160), vis: v,
      dtype: e.getAttribute('data-type') || '',
      options: e.tagName === 'SELECT' ? [...e.options].map(o => o.text.trim()) : null,
      value: e.tagName === 'SELECT' ? (e.options[e.selectedIndex] ? e.options[e.selectedIndex].text.trim() : '') : (type === 'password' ? '' : (e.value || '')),
      checked: !!e.checked, modal: !!e.closest('.modal'), disabled: !!e.disabled, ro: !!e.readOnly});
  });
  return out; }
"""

TEXT = {
    "name_en": r"^Name of Applicant", "name_hi": r"^आवेदक\s*/\s*आवेदिका का नाम",
    "father_en": r"^Name of Father", "father_hi": r"^पिता का नाम", "mother_en": r"^Name of Mother", "mother_hi": r"^माता का नाम",
    "husband_en": r"^Name of Husband", "husband_hi": r"^पति का नाम",
    "mobile": r"मोबाइल|Mobile", "email": r"ईमेल|Email", "ward": r"वार्ड|Ward", "village": r"ग्राम\s*\(Village\)|मोहल्ला",
    "post_office": r"डाक\s*घर|Post\s*office", "pin": r"पिन\s*कोड|Pin\s*Code|^पिन", "aadhaar": r"आधार\s*संख्या|Aadhaar\s*Number",
    "purpose": r"उद्देश्य|Purpose", "inc_govt": r"सरकारी सेवा से आय", "inc_agri": r"कृषि से आय", "inc_business": r"व्यवसायिक आय",
    "inc_other": r"अन्य स्रोतों से आय", "total": r"कुल आय|Total income",
}
SELECT = {
    "salutation": r"अभिवादन|Salutation", "state": r"राज्य|State", "district": r"जिला|District", "subdivision": r"अनुमंडल|Sub-Division",
    "block": r"प्रखंड|Block", "panchayat": r"ग्राम पंचायत|Village Panchayat", "police_station": r"थाना|Police Station",
    "profession": r"पेशा|Profession", "category": r"वर्ग\s*/\s*Category|Category", "caste": r"^जाति\s*/\s*Caste",
}
RADIO_GROUP = {
    "service_type": r"सेवा का प्रकार|Type of Service|Service Type", "gender": r"लिंग|Gender", "local_body": r"स्थानीय निकाय|Local Body",
    "caste_evidence": r"साक्ष्य", "res_type": r"निवास का प्रकार|Type of Residence", "res_evidence": r"साक्ष्य",
}
CHECK = {"same_as_above": r"ऊपर के जैसा|Same as above", "agree": r"I\s*Agree"}
PHOTO_RE = re.compile(r"स्वअभिप्रमाणित फोटो|Self attested photo", re.I)
PHOTO2_RE = re.compile(r"आवेदक का फोटो|Photograph of Applicant", re.I)
OTP_RE = re.compile(r"\botp\b|ओटीपी|one.?time", re.I)
ACK_WORDS = re.compile(r"acknowledg|पावती|successfully|सफलतापूर्वक|submitted|जमा हो", re.I)
REF_RE = re.compile(r"(?:Application\s*Ref(?:erence)?\.?\s*No\.?|आवेदन\s*(?:संदर्भ|क्रमांक)\s*संख्या)[^A-Z0-9\n]{0,15}([A-Z0-9][A-Z0-9/_-]{6,})|\b([A-Z]{3,8}/\d{4}/\d{4,})\b")
SUBMIT_RE = re.compile(r"^\s*(final\s*)?submit\s*$|^\s*सबमिट|अंतिम रूप से|जमा करें", re.I)
VERIFY_RE = re.compile(r"verify|validate|^\s*ok\s*$|submit|सत्यापित|पुष्टि|confirm", re.I)


def _captcha_png(frame, path):
    """captcha की तस्वीर: पहले element screenshot, न हो तो canvas से (popup iframe में screenshot अटकता है)।"""
    try:
        frame.locator("#captchaImage").screenshot(path=path, timeout=5000); return path
    except Exception:
        import base64
        data = frame.evaluate("() => { const i = document.querySelector('#captchaImage'); const c = document.createElement('canvas');"
                              " c.width = i.naturalWidth || 200; c.height = i.naturalHeight || 45; c.getContext('2d').drawImage(i, 0, 0);"
                              " return c.toDataURL('image/png'); }")
        open(path, "wb").write(base64.b64decode(data.split(",", 1)[1])); return path


class Portal:
    def __init__(self):
        self.form_url = None

    # ---------- बुनियादी ----------
    @property
    def pg(self): return browser.page()

    def _settle(self, ms=800):
        try: self.pg.wait_for_load_state("networkidle", timeout=15000)
        except Exception: pass
        self.pg.wait_for_timeout(ms)

    def ctrls(self): return self.pg.evaluate(CTRL_JS)

    def _el(self, c): return self.pg.locator(f'[data-rt="{c["n"]}"]').first

    def _find(self, rx, tags, types=None, field="label", vis=True):
        r = re.compile(rx, re.I)
        for c in self.ctrls():
            if c["tag"] not in tags or (types and c["type"] not in types) or (vis and not c["vis"]) or c["modal"]: continue
            if r.search(c[field] or ""): return c
        return None

    def open(self, service_id):
        browser.LAST_DIALOG["text"] = ""
        self.pg.goto(BASE, wait_until="domcontentloaded", timeout=60000); self.pg.wait_for_timeout(2000)
        self.pg.goto(f"{BASE}directApply.do?serviceId={service_id}", wait_until="domcontentloaded", timeout=60000)
        self._settle(1500)
        if "error.do" in self.pg.url or "SESSION TIMED OUT" in self.pg.inner_text("body")[:500]:
            raise RuntimeError("RTPS पोर्टल ने फ़ॉर्म नहीं खोला (session timeout) — थोड़ी देर बाद फिर कोशिश कीजिए")
        self.form_url = self.pg.url

    # ---------- भरना ----------
    def text(self, key, value):
        c = self._find(TEXT[key], ("input", "textarea"), ("text", "tel", "email", "number", "textarea", ""))
        if not c: raise RuntimeError(f"फ़ॉर्म में '{key}' वाला खाना नहीं मिला")
        el = self._el(c)
        if c.get("ro") or c.get("disabled"):          # जैसे 'कुल आय' — पोर्टल ख़ुद जोड़ता है
            got = (el.input_value() or "").replace(",", "").strip()
            if got and got.split(".")[0] != str(value).split(".")[0]:
                raise RuntimeError(f"पोर्टल ने '{key}' में {got} दिखाया, हमारा {value} — रुककर जाँचिए")
            return
        el.fill(str(value), timeout=8000)
        el.evaluate("x => { x.dispatchEvent(new Event('change', {bubbles:true})); x.dispatchEvent(new Event('blur', {bubbles:true})); }")
        self.pg.wait_for_timeout(400)

    def options(self, key, wait=12):
        end = time.time() + wait
        while True:
            c = self._find(SELECT[key], ("select",))
            opts = (c or {}).get("options") or []
            if len([o for o in opts if not re.match(r"please|select", o, re.I)]) or time.time() > end: return opts
            self.pg.wait_for_timeout(700)

    def select(self, key, label):
        c = self._find(SELECT[key], ("select",))
        if not c: raise RuntimeError(f"फ़ॉर्म में '{key}' वाली सूची नहीं मिली")
        if label not in (c["options"] or []):
            from rtps import match_option
            st, best, _ = match_option(label, c["options"] or [])
            if st != "ok": raise RuntimeError(f"'{key}' में यह विकल्प नहीं: {label}")
            label = best
        el = self._el(c); el.select_option(label=label)
        el.evaluate("x => { x.dispatchEvent(new Event('change', {bubbles:true})); x.focus(); x.blur(); }")   # प्रखंड के blur पर 'Apply to the Office' भरता है
        self._settle()

    def radio(self, key, value, optional=False):
        from rtps import match_option
        g = re.compile(RADIO_GROUP[key], re.I)
        radios = [c for c in self.ctrls() if c["type"] == "radio" and c["vis"] and not c["modal"]]
        # एक ही group (name) के radios; पहला मेल खाने वाला group (स्थायी पता पहले आता है)
        groups = {}
        for c in radios: groups.setdefault(c["name"], []).append(c)
        for name, items in groups.items():
            if items[0]["group"] and not g.search(items[0]["group"]) and key not in ("gender",) and not g.search(" ".join(i["label"] for i in items)):
                continue
            st, best, _ = match_option(value, [i["label"] for i in items])
            if st == "ok":
                el = self._el(next(i for i in items if i["label"] == best)); el.check(); self._settle(); return best
        if optional: return None
        raise RuntimeError(f"'{key}' में विकल्प '{value}' नहीं मिला")

    def check(self, key_or_label, on=True, optional=False):
        rx = CHECK.get(key_or_label) or re.escape(key_or_label).replace(r"\ ", r"\s*")
        c = self._find(rx, ("input",), ("checkbox",))
        if not c:
            if optional: return
            raise RuntimeError(f"'{key_or_label}' वाला टिक-बॉक्स नहीं मिला")
        el = self._el(c)
        if on and not c["checked"]: el.check()
        if not on and c["checked"]: el.uncheck()
        self._settle(400)

    def upload(self, which, path):
        files = [c for c in self.ctrls() if c["type"] == "file" and not c["modal"]]
        if which == "photo":
            c = next((f for f in files if PHOTO_RE.search(f["label"] + " " + f["group"])), None) or \
                next((f for f in files if PHOTO2_RE.search(f["label"] + " " + f["group"])), None)
        else:
            c = next((f for f in files if f["vis"] and not PHOTO_RE.search(f["label"] + f["group"])
                      and not PHOTO2_RE.search(f["label"] + f["group"]) and "काउंटर" not in f["label"]), None)
        if not c: raise RuntimeError("अपलोड वाला खाना नहीं मिला")
        browser.LAST_DIALOG["text"] = ""
        self._el(c).set_input_files(path); self._settle(1200)
        if browser.LAST_DIALOG["text"]:
            raise RuntimeError("पोर्टल ने फ़ाइल नहीं ली: " + browser.LAST_DIALOG["text"][:200])

    def upload_here(self, path):
        c = next((f for f in self.ctrls() if f["type"] == "file" and f["vis"] and not f["value"]), None)
        if not c: raise RuntimeError("अपलोड वाला खाना नहीं मिला")
        self._el(c).set_input_files(path); self._settle(1200)

    def office(self, block=""):
        """'Apply to the Office' — पोर्टल इसे प्रखंड से तय करता है (routeToLocation, प्रखंड के blur पर)।"""
        p = self.pg
        try:
            v = p.eval_on_selector("#applLoc", "e => e.value")
            if not v:
                p.evaluate("() => { if (typeof routeToLocation === 'function') routeToLocation(); }"); self._settle(800)
                v = p.eval_on_selector("#applLoc", "e => e.value")
            multi = p.locator("#appLocMultipleRoute")
            if not v and multi.count() and multi.first.is_visible():
                from rtps import match_option
                opts = multi.first.evaluate("s => [...s.options].map(o => o.text.trim())")
                st, best, _ = match_option(block.split("/")[0], opts)
                if st == "ok":
                    multi.first.select_option(label=best); v = best
            return v or ""
        except Exception:
            return ""

    # ---------- OTP / captcha ----------
    def _otp(self):
        for c in self.ctrls():
            if c["tag"] == "input" and c["vis"] and c["type"] in ("text", "tel", "number", "password") and not c["value"] \
                    and OTP_RE.search(" ".join([c["id"], c["name"], c["label"], c["group"]])):
                return c
        return None

    def otp_pending(self): return bool(self._otp())

    def fill_otp(self, code):
        c = self._otp()
        if not c: return
        self._el(c).fill(code)
        btns = [b for b in self.ctrls() if b["tag"] == "button" or b["type"] in ("button", "submit")]
        near = [b for b in btns if b["vis"] and b["modal"] == c["modal"] and VERIFY_RE.search(b["label"] or "")
                and not re.search(r"proceed|resend|cancel|close", b["label"] or "", re.I)]
        if near: self._el(near[0]).click()
        self._settle(1500)

    def captcha_image(self, path):
        loc = self.pg.locator("#captchaImage")
        if loc.count() == 0 or not loc.first.is_visible(): return None
        loc.first.screenshot(path=path); return path

    def fill_captcha(self, text):
        self.pg.fill("#captchaAnswer", text)

    # ---------- जाँच / आगे ----------
    def errors(self):
        out = []
        try:
            out = [t.strip() for t in self.pg.eval_on_selector_all("label.error", "ls => ls.filter(l => l.offsetParent && l.innerText.trim()).map(l => l.innerText)")]
        except Exception: pass
        if browser.LAST_DIALOG["text"]:
            out.append(browser.LAST_DIALOG["text"]); browser.LAST_DIALOG["text"] = ""
        return out

    def screenshot(self, path):
        masks = [self.pg.locator('[data-type="AadhaarNumber"], [data-datatype="AadhaarNumber"]')]
        self.pg.screenshot(path=path, full_page=True, mask=masks)
        return path

    def state(self):
        p = self.pg
        txt = p.inner_text("body")[:6000] if p.query_selector("body") else ""
        st = {"url": p.url}
        m = REF_RE.search(txt)
        if m and ACK_WORDS.search(txt): st["ack"] = (m.group(1) or m.group(2)).strip()
        err = [e for e in self.errors() if e]
        if err: st["error"] = " | ".join(err)
        if self.otp_pending(): st["otp"] = True
        cap = p.locator("#captchaImage")
        if cap.count() and cap.first.is_visible():
            try:
                if not p.eval_on_selector("#captchaAnswer", "e => e.value"): st["captcha"] = True
            except Exception: pass
        cs = self.ctrls()
        f = next((c for c in cs if c["type"] == "file" and c["vis"] and not c["value"]), None)
        if f and p.url != self.form_url: st["upload"] = f["label"] or f["group"] or "दस्तावेज़"
        sb = next((c for c in cs if c["vis"] and (c["tag"] == "button" or c["type"] in ("submit", "button"))
                   and SUBMIT_RE.search(c["label"] or "")), None)
        if sb and p.url != self.form_url: st["submit"] = sb["label"]; st["_submit_n"] = sb["n"]
        if p.url == self.form_url and not st.get("ack") and not st.get("error") and not st.get("otp"):
            st["error"] = st.get("error") or "पेज आगे नहीं बढ़ा — कोई खाना छूटा या captcha ग़लत हो सकता है"
            if self.captcha_image("/tmp/_c.png"): st["captcha"] = True
        return st

    def proceed(self):
        """यूज़र की 'हाँ' के बाद ही बुलाया जाता है।"""
        browser.ALLOW_CONFIRM = True
        try:
            self.pg.locator("#submit_btn").first.click(); self._settle(2500)
        finally:
            browser.ALLOW_CONFIRM = False
        return self.state()

    def submit(self):
        st = self.state()
        n = st.get("_submit_n")
        if not n: return st
        browser.ALLOW_CONFIRM = True
        try:
            self.pg.locator(f'[data-rt="{n}"]').first.click(); self._settle(3000)
        finally:
            browser.ALLOW_CONFIRM = False
        return self.state()

    def save_ack(self, path):
        try:
            self.pg.emulate_media(media="screen"); self.pg.pdf(path=path, format="A4", print_background=True); return path
        except Exception:
            try:
                from PIL import Image
                png = path[:-4] + ".png"; self.pg.screenshot(path=png, full_page=True)
                Image.open(png).convert("RGB").save(path, "PDF", resolution=110); return path
            except Exception: return None

    def close(self):
        """फ़ॉर्म का डेटा/कुकी ब्राउज़र में न रहे।"""
        try:
            if browser._page is not None and not browser._page.is_closed():
                ctx = browser._page.context
                ctx.clear_cookies(); ctx.close()
        except Exception: pass
        browser._page = None

    # ---------- स्थिति ----------
    def track(self, ref, date, ask_captcha, cap_path, cert="caste"):
        p = self.pg
        p.goto(BASE, wait_until="domcontentloaded", timeout=60000); self._settle(2000)
        p.evaluate("getPopupWindowEng('Track Application Status~citizenApplication.html')")
        fr = None
        for _ in range(20):
            fr = next((f for f in p.frames if f != p.main_frame and f.query_selector("#spdv_appl_ref_no")), None)
            if fr: break
            p.wait_for_timeout(700)
        if not fr: raise RuntimeError("स्थिति वाला पेज नहीं खुला")
        tick = "s => { const e = document.querySelector(s); if (!e) return; e.click(); e.checked = true;" \
               " e.dispatchEvent(new Event('change', {bubbles:true})); }"
        fr.evaluate(tick, "#AppRefNoOption"); p.wait_for_timeout(500)
        fr.evaluate("(v) => { const e = document.querySelector('#spdv_appl_ref_no'); e.value = v; e.dispatchEvent(new Event('change', {bubbles:true})); }", ref)
        fr.evaluate(tick, "#trackusing1"); p.wait_for_timeout(500)
        want = {"caste": "Issuance of Caste Certificate at RO level", "income": "Issuance of Income Certificate at RO level",
                "residence": "Issuance of Residence Certificate at RO level"}[cert]
        fr.evaluate("(t) => { const s = document.querySelector('#services'); if (!s) return;"
                    " const o = [...s.options].find(o => o.text.trim() === t); if (o) { s.value = o.value;"
                    " s.dispatchEvent(new Event('change', {bubbles:true})); } }", want)
        fr.evaluate("(v) => { const e = document.querySelector('#applyDate'); e.removeAttribute('readonly'); e.value = v;"
                    " e.dispatchEvent(new Event('change', {bubbles:true})); }", date)
        _captcha_png(fr, cap_path)
        ans = ask_captcha(cap_path).strip()
        fr.evaluate("(v) => { document.querySelector('#captchaAnswer').value = v; }", ans)
        browser.LAST_DIALOG["text"] = ""
        fr.evaluate("() => document.querySelector('#saveButton').click()"); p.wait_for_timeout(4000)
        txt = re.sub(r"\s+", " ", fr.inner_text("body"))
        i = txt.find("Application Status")
        out = {"text": (browser.LAST_DIALOG["text"] + " " if browser.LAST_DIALOG["text"] else "") + (txt[i:i + 1200] if i >= 0 else txt[:1200])}
        shot = os.path.join(os.path.dirname(cap_path), "status.png")
        p.screenshot(path=shot); out["shot"] = shot
        return out
