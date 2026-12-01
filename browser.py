"""Real headless Chromium (Playwright) the agent drives to fill forms."""
import os, re

_pw = _browser = _page = None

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
  document.querySelectorAll('input,select,textarea,button,a[href],[role=button],[onclick]').forEach(e => {
    if (!vis(e)) return; const type = (e.type || e.tagName).toLowerCase();
    if (type === 'hidden') return;
    n++; e.setAttribute('data-vy', n);
    const tag = e.tagName.toLowerCase();
    let d = {id: n, tag, type};
    if (tag === 'a' || tag === 'button' || e.getAttribute('role') === 'button' || type === 'submit')
      d.text = (e.innerText || e.value || '').replace(/\s+/g, ' ').trim().slice(0, 60);
    else d.label = labelOf(e);
    if (tag === 'select') d.options = [...e.options].map(o => o.text.trim()).slice(0, 40);
    if (tag === 'input' || tag === 'textarea') { d.value = (type === 'password') ? (e.value ? '***' : '') : (e.value || '').slice(0, 40); if (type==='checkbox'||type==='radio') d.checked = e.checked; }
    if (e.required) d.required = true;
    out.push(d);
  });
  return out.slice(0, 150);
}
"""


def page():
    global _pw, _browser, _page
    if _page is None or _page.is_closed():
        from playwright.sync_api import sync_playwright
        _pw = _pw or sync_playwright().start()
        _browser = _browser or _pw.chromium.launch(args=["--no-sandbox"])
        ctx = _browser.new_context(locale="hi-IN", viewport={"width": 1280, "height": 900}, ignore_https_errors=True,
                                   user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36")
        _page = ctx.new_page()
        _page.set_default_timeout(30000)
        _page.on("dialog", lambda d: d.accept())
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


def view():
    p = page()
    els = p.evaluate(TAG_JS)
    txt = p.inner_text("body")[:2500] if p.query_selector("body") else ""
    lines = []
    for e in els:
        d = f"[{e['id']}] {e['tag']}/{e['type']}"
        if e.get("text"): d += f" \"{e['text']}\""
        if e.get("label"): d += f" label=\"{e['label']}\""
        if e.get("value"): d += f" value=\"{e['value']}\""
        if "checked" in e: d += f" checked={e['checked']}"
        if e.get("options"): d += " options=" + "|".join(e["options"])
        if e.get("required"): d += " *ज़रूरी"
        lines.append(d)
    return f"URL: {p.url}\nTitle: {p.title()}\n--- पेज का text ---\n{txt}\n--- fields/buttons ---\n" + "\n".join(lines)


def _el(i):
    e = page().query_selector(f'[data-vy="{int(i)}"]')
    if not e: raise RuntimeError(f"[{i}] नहीं मिला, पहले browser_view करो")
    return e


def fill(i, value):
    e = _el(i); e.fill(str(value)); return "भर दिया"


def select(i, option):
    e = _el(i)
    try: e.select_option(label=str(option))
    except Exception:
        opts = e.evaluate("s => [...s.options].map(o => o.text.trim())")
        m = [o for o in opts if str(option).lower() in o.lower()]
        if not m: raise RuntimeError(f"विकल्प नहीं मिला। विकल्प: {opts[:30]}")
        e.select_option(label=m[0])
    return "चुन लिया"


def click_text(i):
    e = _el(i)
    return (e.inner_text() or e.get_attribute("value") or "").strip()


def click(i):
    p = page(); _el(i).click(); _settle(p); return "दबा दिया\n" + view()[:3500]


def upload(i, path):
    _el(i).set_input_files(path); return "फ़ाइल लगा दी"


def screenshot(path="/tmp/shot.png"):
    page().screenshot(path=path, full_page=False); return path
