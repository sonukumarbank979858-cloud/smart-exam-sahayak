"""ताज़ा खबरें: Google News (हिंदी) से, परीक्षा/नौकरी/बिहार पर। "/news" = सामान्य, "/news BPSC" = किसी विषय पर।"""
import agent

DEFAULT = [("🏛 बिहार", "बिहार"), ("🇮🇳 देश", "भारत ताज़ा खबर"), ("📝 परीक्षा व भर्ती", "सरकारी नौकरी परीक्षा BPSC SSC")]


def digest(topic=""):
    groups = [("🔎 " + topic, topic)] if topic else DEFAULT
    out, seen = ["📰 आज की ताज़ा खबरें"], set()
    for head, q in groups:
        try: items = agent._gnews(q + " when:1d", 8)
        except Exception: items = []
        rows = []
        for t, u, d in items:
            k = t[:40]
            if k in seen: continue
            seen.add(k); rows.append(f"• {t}")
            if len(rows) == (8 if topic else 4): break
        if rows: out.append(head + "\n" + "\n".join(rows))
    return "\n\n".join(out) if len(out) > 1 else "अभी कोई खबर नहीं मिली।"
