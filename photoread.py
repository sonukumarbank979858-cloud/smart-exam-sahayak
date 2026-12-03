"""फ़ोटो पढ़ना: सवाल की फ़ोटो से हल, हिंदी/English OCR, फ़ोटो से MCQ।
कोई secret यहाँ नहीं; models agent.chat(vision=True) से चलते हैं।
"""
import base64, io, re

MODES = [
    ("mcq",   re.compile(r"mcq|प्रश्न\s*बना|सवाल\s*बना|quiz|क्विज़?", re.I)),
    ("solve", re.compile(r"हल|solve|उत्तर|answer|जवाब|समझाओ|solution", re.I)),
    ("ocr",   re.compile(r"पढ़ो|पढ़|पढो|ocr|text|टेक्स्ट|लिखो|नकल|copy|ocr|लिख\s*दो", re.I)),
]

PROMPTS = {
    "ocr": ("इस फ़ोटो का पूरा text हूबहू लिखो — हिंदी (देवनागरी) और English दोनों जैसे लिखे हैं वैसे। "
            "अपनी तरफ़ से कुछ जोड़ो/बदलो मत। जो अक्षर साफ़ न दिखे उसकी जगह [अस्पष्ट] लिखो, अंदाज़ा मत लगाओ। "
            "तालिका हो तो पंक्तियों में सजाओ। सिर्फ़ text दो, भूमिका नहीं।"),
    "solve": ("फ़ोटो में जो सवाल हैं उन्हें पहले हूबहू लिखो, फिर हर सवाल का हल हिंदी में कदम-दर-कदम समझाओ। "
              "गणित/विज्ञान में सूत्र और गणना दिखाओ; MCQ हो तो सही विकल्प (A/B/C/D) साफ़ लिखो और एक पंक्ति में कारण। "
              "अगर फ़ोटो धुँधली है या सवाल अधूरा है तो साफ़ बताओ, अंदाज़े से हल मत दो। अंत में 'अंतिम उत्तर:' लिखो।"),
    "mcq": ("इस फ़ोटो की सामग्री पढ़कर उसी से 5 MCQ बनाओ (हर एक में 4 विकल्प A-D, सही उत्तर, 1 पंक्ति व्याख्या), हिंदी में। "
            "सिर्फ़ फ़ोटो में दी जानकारी से बनाओ; बाहर से तथ्य मत जोड़ो।"),
}


def detect_mode(caption):
    """caption से काम पहचानो। कुछ न लिखा हो तो None (पुराना सामान्य व्यवहार)।"""
    c = (caption or "").strip()
    if not c: return None
    for name, rx in MODES:
        if rx.search(c): return name
    return None


def prep(path, max_side=1800):
    """फ़ोटो बड़ी हो तो छोटी करो, EXIF घुमाव सीधा करो, JPEG bytes दो (मॉडल के लिए)।"""
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    if max(im.size) > max_side:
        im.thumbnail((max_side, max_side))
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=88)
    return buf.getvalue()


def blurry(path, thresh=40.0):
    """बहुत धुँधली फ़ोटो पहचानना (edge की variance)। (धुँधली?, score)"""
    from PIL import Image, ImageFilter, ImageStat, ImageOps
    im = ImageOps.exif_transpose(Image.open(path)).convert("L")
    im.thumbnail((800, 800))
    v = ImageStat.Stat(im.filter(ImageFilter.FIND_EDGES)).var[0]
    return v < thresh, round(v, 1)


def read(chat_fn, images, mode, extra=""):
    """images: JPEG bytes की सूची. chat_fn = agent.chat. नतीजा text."""
    parts = [{"type": "text", "text": PROMPTS[mode] + (f"\nयूज़र की अतिरिक्त बात: {extra}" if extra else "")}]
    for b in images:
        parts.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b).decode()}})
    out, _ = chat_fn([{"role": "user", "content": parts}], vision=True, max_tokens=4000)
    return out.strip()


def handle(send, chat_fn, paths, caption):
    """paths: डाउनलोड की गई फ़ोटो. True = हमने संभाल लिया."""
    mode = detect_mode(caption)
    if not mode or not paths:
        return False
    warn = []
    for p in paths:
        try:
            bl, sc = blurry(p)
            if bl: warn.append(sc)
        except Exception:
            pass
    if warn:
        send("⚠ फ़ोटो कुछ धुँधली लग रही है — पढ़ने में ग़लती हो सकती है। साफ़ रोशनी में दोबारा खींचें तो बेहतर।")
    label = {"ocr": "📝 फ़ोटो का text", "solve": "✅ हल", "mcq": "📋 फ़ोटो से MCQ"}[mode]
    try:
        out = read(chat_fn, [prep(p) for p in paths], mode, extra=re.sub(r"\s+", " ", caption)[:200])
    except Exception as e:
        send("❌ फ़ोटो नहीं पढ़ पाया: " + str(e)[:200] + "\nकुछ देर बाद फिर भेजिए।"); return True
    send(f"{label}\n\n{out}" if out else "फ़ोटो से कुछ पढ़ा नहीं गया — साफ़ फ़ोटो भेजिए।")
    if mode == "solve":
        send("ℹ जाँच ज़रूर लीजिए — AI का हल कभी-कभी ग़लत हो सकता है। किसी कदम पर शक हो तो उसका नाम लिखिए, फिर समझाऊँगा।")
    return True
