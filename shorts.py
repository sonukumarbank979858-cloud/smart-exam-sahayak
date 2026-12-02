"""YouTube Shorts (9:16, लगभग 60 सेकंड): हुक + 3 MCQ (प्रश्न, विकल्प, सीधे सही उत्तर — उलटी गिनती नहीं) + सब्सक्राइब।
वही अकादमी-स्लाइड वीडियो बनता है, फिर खड़े फ़्रेम (1080x1920) में: ऊपर शीर्षक पट्टी, बीच में स्लाइड, नीचे सब्सक्राइब पट्टी।"""
import json, os, re
from PIL import Image, ImageDraw
import media, thumb

SW, SH = 1080, 1920


def script(ai, topic):
    p = (f"हिंदी YouTube Shorts के लिए '{topic}' पर परीक्षा-उपयोगी सामग्री। JSON दो: "
         '{"title": "छोटा आकर्षक शीर्षक (25 अक्षर तक)", "hook": "पहली पंक्ति जो दर्शक को रोके (जैसे: 90% छात्र ये गलत करते हैं!)", '
         '"mcqs": [{"question": "", "options": ["", "", "", ""], "answer_letter": "A/B/C/D", "explain": ["एक पंक्ति व्याख्या"]}]} '
         "ठीक 3 MCQ, तथ्य बिल्कुल सही, विकल्प छोटे।")
    d = ai(p, as_json=True)
    d = json.loads(d) if isinstance(d, str) else d
    title = d.get("title") or topic
    sl = [{"kind": "bullets", "part": "Shorts", "heading": d.get("hook") or title,
           "points": [f"{topic} : 3 सवाल", "जवाब कमेंट में लिखिए"], "narration": f"{d.get('hook','')} {topic} पर तीन सवाल। कितने सही कर पाएँगे?",
           "image_prompt": f"{re.sub(r'[^A-Za-z ]', '', topic) or 'Indian exam'} study illustration, no text"}]
    for i, m in enumerate(d.get("mcqs", [])[:3], 1):
        sl.append(media._shape("mcq", m, i)); sl[-1]["part"] = "Shorts"; sl[-1]["no_countdown"] = True
    sl.append({"kind": "bullets", "part": "Shorts", "heading": "कितने सही हुए?", "points": ["कमेंट में स्कोर बताइए", "रोज़ ऐसे सवालों के लिए सब्सक्राइब करें"],
               "narration": "कितने सही हुए? कमेंट में बताइए, और रोज़ ऐसे सवालों के लिए सब्सक्राइब कीजिए।",
               "image_prompt": "Happy Indian students giving thumbs up, illustration, no text"})
    return {"title": title, "chapter_label": title[:30], "part": "Shorts", "slides": sl}


def _band(text, out, top=True):
    img = Image.new("RGBA", (SW, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if top:
        d.rounded_rectangle((40, 60, SW - 40, 250), 30, fill="#c62828", outline="#ffd54f", width=6)
        f = thumb.fit(d, text, "hi", SW - 140, 96, 48)
        thumb.ctext(img, SW // 2, 95, text, f, "#ffeb3b", stroke=4, stroke_fill="#3e0000")
    else:
        d.rounded_rectangle((120, 60, SW - 120, 220), 80, fill="#ffd600")
        f = thumb.fit(d, text, "hi", SW - 300, 80, 40)
        thumb.ctext(img, SW // 2, 85, text, f, "#b71c1c")
    img.save(out); return out


def vertical(src, title, out, wd):
    top = _band(title, f"{wd}/top.png", True)
    bot = _band("🔔 सब्सक्राइब करें".replace("🔔 ", ""), f"{wd}/bot.png", False)
    fc = (f"[0:v]scale={SW}:{SH}:force_original_aspect_ratio=increase,crop={SW}:{SH},boxblur=25:2,eq=brightness=-0.25[bg];"
          f"[0:v]scale={SW}:-2[fg];[bg][fg]overlay=0:(H-h)/2[v1];[v1][1:v]overlay=0:230[v2];[v2][2:v]overlay=0:H-480,format=yuv420p[v]")
    media.run(["ffmpeg", "-y", "-i", src, "-i", top, "-i", bot, "-filter_complex", fc, "-map", "[v]", "-map", "0:a",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out])
    return out


def make(ai, topic, progress=None):
    sc = script(ai, topic)
    src, full, wd = media.make_any_video(sc, style="slides", progress=progress)
    out = vertical(src, sc["title"], f"{wd}/short.mp4", wd)
    sc["video_full"] = out; sc["video_parts"] = [out]; sc["video_minutes"] = None
    return out, sc, full
