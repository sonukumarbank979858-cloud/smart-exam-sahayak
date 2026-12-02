"""वीडियो की स्क्रिप्ट (स्लाइड) से साफ़ PDF नोट्स: अर्थ, MCQ (उत्तर + व्याख्या), लघु/दीर्घ उत्तरीय, याद रखें।"""
import html, os, datetime as dt
from academy import item

E = html.escape
FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
CSS = f"""@font-face{{font-family:'SESDev';src:url('file://{FD}/NotoSansDevanagari.ttf')}}
""" + """@page{size:A4;margin:16mm 14mm 18mm;@bottom-center{content:"Smart Exam Academy · पृष्ठ " counter(page);font-size:9pt;color:#777}}
body{font-family:'SESDev','Noto Sans Devanagari','Noto Sans',sans-serif;font-size:11pt;color:#222;line-height:1.5}
.cover{background:linear-gradient(135deg,#b71c1c,#0d47a1);color:#fff;padding:22px;border-radius:10px;text-align:center}
.cover h1{margin:6px 0;font-size:24pt;color:#ffeb3b}.cover .s{font-size:11pt;opacity:.9}
h2{background:#0d47a1;color:#fff;padding:6px 10px;border-radius:6px;font-size:14pt;margin:18px 0 8px;page-break-after:avoid}
.card{border:1px solid #cfd8dc;border-left:5px solid #1565c0;border-radius:6px;padding:7px 10px;margin:7px 0;page-break-inside:avoid}
.t{font-weight:700;color:#0d47a1}ul{margin:4px 0 2px;padding-left:20px}
.ok{color:#1b5e20;font-weight:700}.opt{list-style:none;padding-left:6px}
.ex{background:#e8f5e9;padding:4px 8px;border-radius:4px;font-size:10pt;margin-top:4px}
.rem{background:#fff3e0;border:1px solid #ff9800;padding:4px 8px;border-radius:4px;font-size:10pt;margin-top:4px}
.q{font-weight:700}"""


def _pts(s):
    return "".join(f"<li>{E(item(p)[0])}</li>" for p in s.get("points", []) if item(p)[0].strip())


def _rem(s):
    r = s.get("remember")
    return f"<div class='rem'>★ याद रखें: {E(item(r)[0])}</div>" if r and item(r)[0].strip() else ""


def build(sc, out):
    title = sc.get("title") or sc.get("chapter_label") or "नोट्स"
    body, part, recap = [], None, []
    for s in sc.get("slides", []):
        k = s.get("kind", "bullets")
        if k in ("intro", "section"): continue
        if s.get("part") and s["part"] != part:
            part = s["part"]; body.append(f"<h2>{E(part)}</h2>")
        if k == "term":
            head = f"{s.get('en','')} = {s.get('hi','')}".strip(" =")
            body.append(f"<div class='card'><span class='t'>{E(head)}</span><ul>{_pts(s)}</ul>{_rem(s)}</div>")
        elif k == "mcq":
            L = s.get("answer_letter", "")
            opts = "".join(f"<li class='{'ok' if 'ABCD'[j] == L else ''}'>({'ABCD'[j]}) {E(str(o))}{' ✔' if 'ABCD'[j] == L else ''}</li>"
                           for j, o in enumerate(s.get("options", [])[:4]))
            ex = " ".join(item(e)[0] for e in s.get("explain", []))
            body.append(f"<div class='card'><div class='q'>प्रश्न {s.get('qno','')}. {E(s.get('question',''))}</div><ul class='opt'>{opts}</ul>"
                        + (f"<div class='ex'>व्याख्या: {E(ex)}</div>" if ex else "") + f"{_rem(s)}</div>")
            if L: recap.append(f"{s.get('qno','')}-{L}")
        elif k == "qa":
            body.append(f"<div class='card'><div class='q'>प्रश्न: {E(s.get('question',''))}</div>उत्तर —<ul>{_pts(s)}</ul>{_rem(s)}</div>")
        else:
            if not s.get("points"): continue
            body.append(f"<div class='card'><span class='t'>{E(s.get('heading',''))}</span><ul>{_pts(s)}</ul>{_rem(s)}</div>")
    if recap:
        body.append("<h2>उत्तर-कुंजी (MCQ)</h2><div class='card'>" + " · ".join(recap) + "</div>")
    doc = (f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body><div class='cover'><div class='s'>Smart Exam Academy · PDF नोट्स</div>"
           f"<h1>{E(title)}</h1><div class='s'>SSC · Railway · Police · UPSC · BPSC · {dt.date.today():%d-%m-%Y}</div></div>{''.join(body)}</body></html>")
    from weasyprint import HTML
    from weasyprint.text.fonts import FontConfiguration
    fc = FontConfiguration()
    HTML(string=doc).write_pdf(out, font_config=fc)
    return out
