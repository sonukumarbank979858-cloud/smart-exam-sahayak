"""विषय के अनुसार स्लाइड थीम (दिन 10, अतिरिक्त काम)।

हर थीम एक पूरा डिज़ाइन है: पृष्ठभूमि, ऊपरी पट्टी, फ़ॉन्ट-रंग, प्रश्न/विकल्प/उत्तर के डिब्बे, नीचे की चलती पट्टी,
@SmartExamAcademy ब्रांडिंग, और थंबनेल के रंग। academy.py इन्हीं रंगों से हर स्लाइड बनाता है।

'base' (मूल) = Smart Exam Academy के अपने वीडियो (संख्या पद्धति, आधुनिक इतिहास) वाली शैली:
गहरा नीला, बाएँ बड़ा नीला पैनल, दाएँ तस्वीर-कार्ड + 'सोचिए… सही उत्तर क्या है?' डिब्बा, लाल प्रश्न-बटन,
पीले A/B/C/D, बोली जा रही लाइन पीली + लहरदार रेखा, अलग 'सही उत्तर' दृश्य, हरा 'ट्रिक/याद रखें' डिब्बा।

चुनाव: (1) यूज़र की तय थीम (/theme गणित) → (2) शीर्षक/टॉपिक/स्क्रिप्ट के शब्द → (3) AI → (4) मूल।
"""
import json, os, re, traceback

DATA = os.environ.get("DATA_DIR", "data")
PREF_FILE = "slide_theme.json"
DEMO_VERSION = "themes-v1"


def _c(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ------------------------------------------------------------------ थीमें
# layout: 'card' = चैनल वाला पैनल + दाएँ तस्वीर-कार्ड + टिप डिब्बा;  'ring' = ऊपर रंगीन पट्टी + गोल घेरे में तैरती तस्वीर
_COMMON = dict(brand_en="Smart Exam Academy", handle="@SmartExamAcademy", hl_wave=True)

THEMES = {
    "base": dict(
        name="मूल (चैनल शैली)", subject="सामान्य / GK", layout="card", pattern="dots",
        bg=("#0a1336", "#0d1a48"), panel="#1a2e7c", panel_line="#3552b8",
        brand="#ffb52e", chip_bg="#e0262f", chip_fg="#ffffff", sub="#9fb0d8", top="#ffffff",
        text="#ffffff", head="#ffffff", rule="#5c74c9", dot="#ffcf3f", hl="#ffd54f", wave="#ffcf3f",
        q_bg="#e0262f", q_fg="#ffffff", opt_bg="#17286e", opt_line="#3a56b5", opt_txt="#ffffff",
        let_bg="#ffcf3f", let_fg="#3a2400", cur_bg="#1c1606", cur_line="#ffcf3f", cur_txt="#ffd54f",
        ok_bg="#1f9d47", ok_line="#b8f5b0", ok_txt="#ffffff", dim_bg="#14215a", dim_line="#28397a", dim_txt="#7f8db0",
        ans_chip="#22a447", ans_big="#ffffff", tip_bg="#1a2e7c", tip_line="#3552b8", tip_txt="#ffffff",
        tip_ok="#22a447", rem_bg="#f7941d", rem_label="#5a1a00", rem_txt="#ffffff", frame="#3552b8",
        bar="#d32030", block="#ffcf3f", block_txt="#8b1a1a", tick_txt="#ffffff", ring="#5aa0dc", deco="#c8d7ff",
        thumb=("#08164a", "#123a8a", (40, 110, 255, 110), "#c8102e", "#d50000")),
    "sahitya": dict(
        name="हिंदी साहित्य (पांडुलिपि)", subject="हिंदी साहित्य / व्याकरण", layout="card", pattern="scroll",
        bg=("#3b0d12", "#5a1a1f"), panel="#f5e6c4", panel_line="#b8863b",
        brand="#ffd27a", chip_bg="#8e1b24", chip_fg="#fff3d6", sub="#e8c9a0", top="#fff3d6", series="#a8323a",
        text="#3a2210", head="#7a1420", rule="#b8863b", dot="#a8323a", hl="#9c1c28", wave="#c0392b",
        q_bg="#8e1b24", q_fg="#fff3d6", opt_bg="#efdcb2", opt_line="#c9a066", opt_txt="#3a2210",
        let_bg="#8e1b24", let_fg="#fff3d6", cur_bg="#fff7e3", cur_line="#9c1c28", cur_txt="#7a1420",
        ok_bg="#2e7d32", ok_line="#1b5e20", ok_txt="#ffffff", dim_bg="#ead9b4", dim_line="#d8c095", dim_txt="#9b8a6c",
        ans_chip="#2e7d32", ans_big="#7a1420", tip_bg="#f5e6c4", tip_line="#b8863b", tip_txt="#3a2210",
        tip_ok="#2e7d32", rem_bg="#8e1b24", rem_label="#ffd27a", rem_txt="#fff3d6", frame="#b8863b",
        bar="#7a1420", block="#ffd27a", block_txt="#5a1018", tick_txt="#fff3d6", ring="#b8863b", deco="#d9a95a",
        thumb=("#2a070b", "#6b1a22", (200, 120, 40, 90), "#8e1b24", "#a8323a")),
    "itihas": dict(
        name="इतिहास (धरोहर)", subject="इतिहास", layout="ring", pattern="heritage",
        bg=("#2b1608", "#4a2a12"), panel=None, panel_line=None,
        brand="#f3c969", chip_bg="#f3c969", chip_fg="#5a2a00", sub="#e9cfa1", top="#fff4dc",
        text="#fff4dc", head="#f3c969", rule="#c99a3c", dot="#f3c969", hl="#ffd98a", wave="#f3c969",
        q_bg="#a5482a", q_fg="#fff4dc", opt_bg="#5a3417", opt_line="#a87a3a", opt_txt="#fff4dc",
        let_bg="#f3c969", let_fg="#4a2200", cur_bg="#2a1505", cur_line="#f3c969", cur_txt="#ffd98a",
        ok_bg="#2f8a4c", ok_line="#c8f0c0", ok_txt="#ffffff", dim_bg="#3a220f", dim_line="#5a3a1e", dim_txt="#a8906e",
        ans_chip="#2f8a4c", ans_big="#ffffff", tip_bg="#5a3417", tip_line="#a87a3a", tip_txt="#fff4dc",
        tip_ok="#2f8a4c", rem_bg="#c0622b", rem_label="#3a1200", rem_txt="#ffffff", frame="#c99a3c",
        bar="#7d2e12", block="#f3c969", block_txt="#5a2a00", tick_txt="#fff4dc", ring="#c99a3c", deco="#e8b860",
        top_bar=("#6e2a10", "#f3c969"),
        thumb=("#1e0f05", "#5a3415", (230, 160, 60, 90), "#8a3a14", "#a5482a")),
    "rajniti": dict(
        name="राजनीति विज्ञान (संविधान)", subject="राजनीति विज्ञान / संविधान", layout="card", pattern="civic",
        bg=("#061c2e", "#0a2c47"), panel="#0f3a5c", panel_line="#2f7fb0",
        brand="#ff9f43", chip_bg="#ff8f1f", chip_fg="#1a1200", sub="#a9c8de", top="#ffffff",
        text="#ffffff", head="#ffffff", rule="#2f7fb0", dot="#ff9f43", hl="#ffc27a", wave="#ff9f43",
        q_bg="#138808", q_fg="#ffffff", opt_bg="#0c3150", opt_line="#2a6f9c", opt_txt="#ffffff",
        let_bg="#ffffff", let_fg="#0a2c80", cur_bg="#04121f", cur_line="#ff9f43", cur_txt="#ffc27a",
        ok_bg="#138808", ok_line="#c8f5b0", ok_txt="#ffffff", dim_bg="#0a2840", dim_line="#173f5e", dim_txt="#7895ad",
        ans_chip="#138808", ans_big="#ffffff", tip_bg="#0f3a5c", tip_line="#2f7fb0", tip_txt="#ffffff",
        tip_ok="#138808", rem_bg="#ff8f1f", rem_label="#3a1a00", rem_txt="#1a1200", frame="#ffffff",
        bar="#0a2c80", block="#ff9f43", block_txt="#1a1200", tick_txt="#ffffff", ring="#2f7fb0", deco="#4a8fc0",
        thumb=("#04152a", "#0c3a63", (40, 140, 220, 100), "#ff8f1f", "#138808")),
    "arth": dict(
        name="अर्थशास्त्र (चार्ट)", subject="अर्थशास्त्र / वाणिज्य", layout="card", pattern="chart",
        bg=("#0b1f1c", "#10302b"), panel="#123e37", panel_line="#2fae8f",
        brand="#ffd166", chip_bg="#2fae8f", chip_fg="#03241d", sub="#9ccfc2", top="#ffffff",
        text="#ffffff", head="#ffd166", rule="#2fae8f", dot="#ffd166", hl="#ffd166", wave="#ffd166",
        q_bg="#ef476f", q_fg="#ffffff", opt_bg="#0f332e", opt_line="#2a7d6c", opt_txt="#ffffff",
        let_bg="#ffd166", let_fg="#3a2a00", cur_bg="#06201b", cur_line="#ffd166", cur_txt="#ffd166",
        ok_bg="#1f9d6a", ok_line="#c8f5d8", ok_txt="#ffffff", dim_bg="#0d2a26", dim_line="#1d4a42", dim_txt="#7aa59b",
        ans_chip="#1f9d6a", ans_big="#ffffff", tip_bg="#123e37", tip_line="#2fae8f", tip_txt="#ffffff",
        tip_ok="#1f9d6a", rem_bg="#ef476f", rem_label="#3a0010", rem_txt="#ffffff", frame="#2fae8f",
        bar="#0e6b57", block="#ffd166", block_txt="#3a2a00", tick_txt="#ffffff", ring="#2fae8f", deco="#2fae8f",
        thumb=("#061714", "#0f4a3f", (40, 200, 150, 90), "#0e6b57", "#ef476f")),
    "ganit": dict(
        name="गणित / रीज़निंग (ब्लैकबोर्ड)", subject="गणित / रीज़निंग", layout="card", pattern="board",
        bg=("#13261c", "#183225"), panel="#1f3d2c", panel_line="#8a6a3f",
        brand="#ffe066", chip_bg="#e0262f", chip_fg="#ffffff", sub="#b8d0bf", top="#ffffff",
        text="#f4f7f2", head="#ffe066", rule="#6f8f78", dot="#ffe066", hl="#ffe066", wave="#ffe066",
        q_bg="#e0262f", q_fg="#ffffff", opt_bg="#1a3326", opt_line="#5d7d66", opt_txt="#f4f7f2",
        let_bg="#ffe066", let_fg="#2a2400", cur_bg="#0e1d15", cur_line="#ffe066", cur_txt="#ffe066",
        ok_bg="#2e9d4f", ok_line="#d0f7c8", ok_txt="#ffffff", dim_bg="#172c21", dim_line="#2b4536", dim_txt="#86a08e",
        ans_chip="#2e9d4f", ans_big="#ffffff", tip_bg="#1f3d2c", tip_line="#8a6a3f", tip_txt="#f4f7f2",
        tip_ok="#2e9d4f", rem_bg="#ffe066", rem_label="#3a2a00", rem_txt="#2a2400", frame="#8a6a3f",
        bar="#a3301c", block="#ffe066", block_txt="#5a1a00", tick_txt="#ffffff", ring="#8a6a3f", deco="#9fc0a8",
        thumb=("#0c1a12", "#1f4a32", (120, 220, 140, 80), "#a3301c", "#e0262f")),
    "vigyan": dict(
        name="विज्ञान / भूगोल (ताज़ा)", subject="विज्ञान / भूगोल", layout="ring", pattern="fresh",
        bg=("#f2fbf8", "#d9f1ea"), panel=None, panel_line=None,
        brand="#0b6e63", chip_bg="#ff7a45", chip_fg="#ffffff", sub="#2c5d57", top="#ffffff",
        text="#12313a", head="#0b6e63", rule="#5cc3b0", dot="#ff7a45", hl="#d1491b", wave="#ff7a45",
        q_bg="#ff7a45", q_fg="#ffffff", opt_bg="#ffffff", opt_line="#7fd1c1", opt_txt="#12313a",
        let_bg="#0b6e63", let_fg="#ffffff", cur_bg="#fff3ea", cur_line="#ff7a45", cur_txt="#b23c10",
        ok_bg="#18a058", ok_line="#0e6b3a", ok_txt="#ffffff", dim_bg="#eef6f4", dim_line="#cfe5e0", dim_txt="#8aa7a2",
        ans_chip="#18a058", ans_big="#0b6e63", tip_bg="#ffffff", tip_line="#7fd1c1", tip_txt="#12313a",
        tip_ok="#18a058", rem_bg="#0b6e63", rem_label="#bff3e8", rem_txt="#ffffff", frame="#5cc3b0",
        bar="#0b6e63", block="#ff7a45", block_txt="#ffffff", tick_txt="#ffffff", ring="#5cc3b0", deco="#7fd1c1",
        top_bar=("#0b6e63", "#ff7a45"),
        thumb=("#063d37", "#0b6e63", (120, 255, 220, 90), "#ff7a45", "#d1491b")),
    "classic": dict(
        name="क्लासिक लाल पट्टी (पुरानी शैली)", subject="पुरानी शैली", layout="ring", pattern="stars",
        bg=("#0e2048", "#14306a"), panel=None, panel_line=None,
        brand="#ffd54f", chip_bg="#ffcf3f", chip_fg="#8b1a1a", sub="#bbdefb", top="#ffffff",
        text="#ffffff", head="#ffd54f", rule="#ffcf3f", dot="#ffcf3f", hl="#ffd54f", wave="#ffcf3f",
        q_bg="#2b8be0", q_fg="#ffffff", opt_bg="#1d3466", opt_line="#3d5a99", opt_txt="#ffffff",
        let_bg="#c9a227", let_fg="#5a2a00", cur_bg="#0e1a36", cur_line="#ffcf3f", cur_txt="#ffd54f",
        ok_bg="#22a447", ok_line="#b8f5b0", ok_txt="#ffffff", dim_bg="#132447", dim_line="#2a3f6e", dim_txt="#7f8db0",
        ans_chip="#22a447", ans_big="#ffffff", tip_bg="#16336e", tip_line="#5aa9f0", tip_txt="#ffffff",
        tip_ok="#22a447", rem_bg="#f7941d", rem_label="#5a1a00", rem_txt="#ffffff", frame="#5aa0dc",
        bar="#d32030", block="#ffcf3f", block_txt="#8b1a1a", tick_txt="#ffffff", ring="#5aa0dc", deco="#bed7ff",
        top_bar=("#9b1b22", "#e8b923"), hl_wave=False,
        thumb=("#08164a", "#123a8a", (40, 110, 255, 110), "#c8102e", "#d50000")),
}


# ------------------------------------------------------------------ प्रीमियम (v2, 2026-12-10): हर विषय का अपना रंग
# layout 'split' = दाएँ आधे हिस्से में बड़ी तस्वीर जो बाएँ पैनल में घुल जाती है, बाएँ विषय-रंग की पट्टी,
# ऊपर पतला हेडर, 'याद रखें' स्टिकी-नोट, 2x2 विकल्प-टाइल। चैनल का डिफ़ॉल्ट अब यही (FORCE_THEME=premium)।
def _mix(a, b, k):
    a, b = _c(a), _c(b)
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def _premium(name, subject, bg1, bg2, acc, acc2, txt, sub, pic_bg):
    o = _mix(bg2, txt, 0.10)
    return dict(
        name=name, subject=subject, layout="split", pattern="split", bg=(bg1, bg2), panel=None, panel_line=None,
        acc=acc, acc2=acc2, pic_bg=pic_bg,
        brand=acc, chip_bg=acc, chip_fg="#161616", sub=sub, top="#ffffff", series=acc2,
        text=txt, head=acc, rule=acc2, dot=acc, hl=acc, wave=acc,
        q_bg=acc2, q_fg="#ffffff", opt_bg=o, opt_line=_mix(o, acc, 0.45), opt_txt=txt,
        let_bg=acc, let_fg="#161616", cur_bg=_mix(bg1, "#000000", 0.25), cur_line=acc, cur_txt=acc,
        ok_bg="#1fa65a", ok_line="#c9f7d8", ok_txt="#ffffff", dim_bg=_mix(bg1, o, 0.5), dim_line=_mix(o, "#808080", 0.2),
        dim_txt=_mix(sub, bg1, 0.45), ans_chip="#1fa65a", ans_big="#ffffff", tip_bg=o, tip_line=acc, tip_txt=txt,
        tip_ok="#1fa65a", rem_bg=acc, rem_label=_mix(acc, "#000000", 0.7), rem_txt="#161616", frame=acc,
        bar=_mix(bg1, "#000000", 0.55), block=acc, block_txt="#161616", tick_txt=txt, ring=acc, deco=acc,
        hl_wave=True, thumb=(bg1, bg2, _c(acc) + (90,), acc2, acc2))


PREMIUM = {
    "p_itihas":  _premium("इतिहास (प्रीमियम सुनहरा)", "इतिहास", "#1a0f07", "#2e1a0b", "#f3b23c", "#d9622b", "#fff4e0", "#e6c99a",
                          "plain solid very dark brown background (#1f1208)"),
    "p_rajniti": _premium("राजनीति विज्ञान (प्रीमियम केसरिया-नीला)", "राजनीति विज्ञान", "#06142a", "#0b2446", "#ff9933", "#22b07d",
                          "#f4f8ff", "#a9c3e3", "plain solid very dark navy background (#081a33)"),
    "p_bhugol":  _premium("भूगोल (प्रीमियम फ़िरोज़ी)", "भूगोल / पर्यावरण", "#04211f", "#073833", "#35e3c4", "#ff8a3d", "#effffb",
                          "#9fd9cc", "plain solid very dark teal background (#052b28)"),
    "p_arth":    _premium("अर्थशास्त्र (प्रीमियम हरा-सुनहरा)", "अर्थशास्त्र / वाणिज्य", "#05180f", "#0a2a1a", "#ffd166", "#3ddc84",
                          "#f2fff6", "#a6dcbc", "plain solid very dark green background (#072014)"),
    "p_hindi":   _premium("हिंदी (प्रीमियम मैरून)", "हिंदी साहित्य / व्याकरण", "#22060d", "#3d0c18", "#ffcf5c", "#ff5d73", "#fff3e6",
                          "#f0b9b9", "plain solid very dark maroon background (#2c0811)"),
    "p_vigyan":  _premium("विज्ञान (प्रीमियम बैंगनी)", "भौतिकी / रसायन / जीव विज्ञान", "#140a2e", "#26104a", "#ff7ad9", "#7c5cff",
                          "#f6f0ff", "#c9b8f0", "plain solid very dark purple background (#1a0d38)"),
    "p_ganit":   _premium("गणित / रीज़निंग (प्रीमियम नीला)", "गणित / रीज़निंग", "#071a33", "#0c2a52", "#4fc3ff", "#ffb020", "#f0f8ff",
                          "#a8c8e8", "plain solid very dark blue background (#0a1f3d)"),
    "p_gk":      _premium("सामान्य ज्ञान (प्रीमियम)", "सामान्य ज्ञान / अन्य", "#0e0f2a", "#1c1d48", "#ffc83d", "#ff5a5f", "#ffffff",
                          "#b9bde6", "plain solid very dark indigo background (#12133a)"),
}
THEMES.update(PREMIUM)
GEO = r"भूगोल|geograph|पृथ्वी|\bearth\b|सौरमंडल|solar|ग्रह|planet|जलवायु|climate|मानसून|monsoon|नदी|नदियाँ|river|पर्वत|mountain|" \
      r"मिट्टी|soil|पर्यावरण|environment|प्लेट|भूकंप|ज्वालामुखी|महाद्वीप|महासागर|वायुमंडल|अक्षांश|देशांतर|भू-आकृति|स्थलाकृति"
P_OF = {"ganit": "p_ganit", "sahitya": "p_hindi", "itihas": "p_itihas", "rajniti": "p_rajniti", "arth": "p_arth",
        "vigyan": "p_vigyan", "base": "p_gk", "classic": "p_gk"}


def premium_of(key, title="", text=""):
    if key in PREMIUM: return key
    if key == "vigyan" and re.search(GEO, f"{title} {text}", re.I): return "p_bhugol"
    return P_OF.get(key, "p_gk")

for _k, _t in THEMES.items():
    for _a, _b in _COMMON.items(): _t.setdefault(_a, _b)
    _t["key"] = _k

DEFAULT = "base"
ORDER = list(THEMES)

# विषय → थीम (शब्द-सूची)। हर मेल 1 अंक, शीर्षक/टॉपिक में मेल 3 अंक।
KEYWORDS = {
    "ganit": r"गणित|\bmaths?\b|mathemat|reasoning|रीज़निंग|रीजनिंग|तर्कशक्ति|मानसिक योग्यता|संख्या पद्धति|number system|बीजगणित|algebra|"
             r"ज्यामिति|geometry|त्रिकोणमिति|trigonometr|क्षेत्रमिति|प्रतिशत|percent|लाभ.हानि|profit|औसत|average|अनुपात|ratio|"
             r"साधारण ब्याज|चक्रवृद्धि|ब्याज|interest|समय और कार्य|समय.दूरी|चाल|लघुत्तम|महत्तम|\bl\.?c\.?m\b|\bh\.?c\.?f\b|लसप|मसप|"
             r"भिन्न|घातांक|वर्गमूल|घनमूल|समीकरण|equation|सांख्यिकी|statistics|कोडिंग.डिकोडिंग|रक्त संबंध|blood relation|"
             r"दिशा परीक्षण|घड़ी|कैलेंडर|श्रेणी|series completion|\bquant|arithmetic|aptitude|विभाज्यता|अभाज्य|गुणनखंड",
    "sahitya": r"हिंदी साहित्य|हिन्दी साहित्य|hindi literature|hindi sahitya|साहित्य|कविता|काव्य|कवि|कहानी|उपन्यास|नाटक|एकांकी|निबंध|"
               r"कबीर|तुलसी|सूरदास|मीरा|प्रेमचंद|निराला|प्रसाद|महादेवी|पंत|दिनकर|बिहारी|जायसी|रसखान|छायावाद|रीतिकाल|भक्तिकाल|"
               r"आदिकाल|दोहे|दोहा|चौपाई|अलंकार|छंद|\bरस\b|हिंदी व्याकरण|व्याकरण|संधि|समास|मुहावर|लोकोक्ति|पर्यायवाची|"
               r"english literature|poem|poet|novel|drama|grammar|kabir|dohe|premchand|tulsidas|surdas|nirala|vyakaran",
    "itihas": r"इतिहास|history|साम्राज्य|empire|मौर्य|मुग़ल|मुगल|गुप्त|सल्तनत|हड़प्पा|सिंधु घाटी|वैदिक|महाजनपद|अशोक|अकबर|"
              r"पुनर्जागरण|renaissance|क्रांति|revolution|आंदोलन|स्वतंत्रता संग्राम|freedom struggle|1857|कर्नाटक युद्ध|प्लासी|"
              r"बक्सर|यूरोपीय कंपनि|ईस्ट इंडिया|पुर्तगाली|राजवंश|dynasty|प्राचीन भारत|मध्यकालीन|आधुनिक भारत|गांधी|विश्व युद्ध|world war",
    "rajniti": r"राजनीति|political|polity|संविधान|constitution|लोकतंत्र|democracy|संसद|parliament|लोकसभा|राज्यसभा|अनुच्छेद|article \d|"
               r"मौलिक अधिकार|fundamental right|नीति निदेशक|राष्ट्रपति|प्रधानमंत्री|न्यायपालिका|सर्वोच्च न्यायालय|judiciary|चुनाव|"
               r"election|पंचायत|panchayat|संघवाद|federal|नागरिकता|citizenship|शासन|governance|प्रस्तावना|preamble|अंतरराष्ट्रीय संबंध",
    "arth": r"अर्थशास्त्र|अर्थव्यवस्था|econom|राष्ट्रीय आय|national income|\bgdp\b|जीडीपी|मुद्रास्फीति|inflation|मुद्रा|money|बैंकिंग|"
            r"banking|रिज़र्व बैंक|\brbi\b|बजट|budget|राजकोषीय|fiscal|मौद्रिक|monetary|मांग|demand|आपूर्ति|supply|बाज़ार|market|"
            r"कर प्रणाली|\bgst\b|tax|व्यापार|trade|वाणिज्य|commerce|लेखा|accountan|business|पंचवर्षीय|गरीबी|बेरोज़गारी|शेयर",
    "vigyan": r"विज्ञान|science|भौतिक|physics|रसायन|chemi|जीव विज्ञान|biolog|वनस्पति|प्राणी|कोशिका|\bcells?\b|रोग|disease|मानव शरीर|"
              r"human body|पाचन|हृदय|रक्त|विटामिन|vitamin|ध्वनि|\bsound\b|प्रकाश|\blight\b|विद्युत|electric|चुंबक|magnet|\bforce\b|"
              r"ऊर्जा|energy|रासायनिक तत्व|\belements?\b|अम्ल|क्षार|acid|परमाणु|\batom|भूगोल|geograph|पृथ्वी|\bearth\b|सौरमंडल|solar|ग्रह|planet|जलवायु|"
              r"climate|मानसून|monsoon|नदी|नदियाँ|river|पर्वत|mountain|मिट्टी|soil|वनों|वन्य|forest|पर्यावरण|environment|प्रदूषण|"
              r"कंप्यूटर|computer|तकनीक|technology|अंतरिक्ष|इसरो|\bisro\b",
}

ALIASES = {
    "base": ["base", "मूल", "default", "डिफ़ॉल्ट", "डिफॉल्ट", "सामान्य", "gk", "जीके", "सामान्य ज्ञान", "चैनल", "channel"],
    "sahitya": ["sahitya", "साहित्य", "हिंदी साहित्य", "हिन्दी साहित्य", "हिंदी", "हिन्दी", "hindi", "literature", "व्याकरण", "grammar"],
    "itihas": ["itihas", "इतिहास", "history", "heritage", "धरोहर"],
    "rajniti": ["rajniti", "राजनीति", "राजनीति विज्ञान", "polity", "political", "civics", "संविधान", "constitution"],
    "arth": ["arth", "अर्थशास्त्र", "अर्थ", "economics", "economy", "eco", "वाणिज्य", "commerce"],
    "ganit": ["ganit", "गणित", "math", "maths", "रीज़निंग", "रीजनिंग", "reasoning", "blackboard", "ब्लैकबोर्ड"],
    "vigyan": ["vigyan", "विज्ञान", "science", "भूगोल", "geography", "bhugol", "fresh", "ताज़ा"],
    "classic": ["classic", "क्लासिक", "पुरानी", "पुराना", "old", "लाल"],
}


ALIASES["p_bhugol"] = ["p_bhugol", "प्रीमियम भूगोल", "premium geography"]
ALIASES["p_gk"] = ALIASES.get("p_gk", []) + ["p_gk", "प्रीमियम", "premium"]


def get(key=None):
    return THEMES.get(key or DEFAULT) or THEMES[DEFAULT]


def resolve(name):
    """'गणित' / 'ganit' / 'math' → 'ganit'। न मिले तो None।"""
    n = re.sub(r"\s+", " ", str(name or "").strip().lower())
    if not n: return None
    if n in THEMES: return n
    for k, al in ALIASES.items():
        if n in [a.lower() for a in al]: return k
    for k, al in ALIASES.items():               # आंशिक: 'गणित थीम', 'हिंदी साहित्य वाली'
        if any(a.lower() in n for a in al if len(a) >= 3): return k
    return None


def scores(text, title=""):
    out = {}
    for k, rx in KEYWORDS.items():
        s = 3 * len(re.findall(rx, str(title or ""), re.I)) + len(re.findall(rx, str(text or ""), re.I))
        if s: out[k] = s
    return out


def script_text(script, limit=6000):
    parts = []
    for s in (script or {}).get("slides", [])[:60]:
        for f in ("heading", "question", "en", "hi", "series", "title"):
            if s.get(f): parts.append(str(s[f]))
        parts += [str(p.get("text", p) if isinstance(p, dict) else p) for p in (s.get("points") or [])[:3]]
    return " ".join(parts)[:limit]


def detect(title="", topic="", text="", ai=None):
    """विषय पहचानो → थीम key। पहले शब्द-सूची; पक्का न हो तो AI; फिर भी नहीं तो 'base'।"""
    head = f"{title} {topic}"
    sc = scores(text, head)
    th = scores("", head)                         # सिर्फ़ शीर्षक/टॉपिक के मेल
    if th:                                        # शीर्षक में विषय मिला तो वही जीतेगा (स्क्रिप्ट का शोर नहीं)
        return max(th, key=lambda k: (th[k], sc.get(k, 0), -ORDER.index(k)))
    if sc:
        best = max(sc.items(), key=lambda kv: (kv[1], -ORDER.index(kv[0])))
        if best[1] >= 3: return best[0]
    if ai:
        try:
            ans = ai("Classify the school/college SUBJECT of this Hindi exam-prep video. Reply with exactly one word from: "
                     "ganit (maths, reasoning), sahitya (Hindi/English literature or grammar), itihas (history), "
                     "rajniti (political science, constitution), arth (economics, commerce), vigyan (science, geography, environment), "
                     f"base (general knowledge / current affairs / other).\nTitle: {title}\nTopic: {topic}\nText: {str(text)[:800]}")
            m = re.search(r"\b(ganit|sahitya|itihas|rajniti|arth|vigyan|base)\b", str(ans or "").lower())
            if m: return m.group(1)
        except Exception: traceback.print_exc()
    if sc: return max(sc.items(), key=lambda kv: (kv[1], -ORDER.index(kv[0])))[0]
    return DEFAULT


# ------------------------------------------------------------------ यूज़र की पसंद (Drive पर)
_pref = None


def _gd():
    try:
        import gdrive
        return gdrive if gdrive.enabled() else None
    except Exception: return None


def pref():
    global _pref
    if _pref is None:
        _pref = {"mode": "auto", "demo_sent": ""}
        got = None
        try: got = json.load(open(os.path.join(DATA, PREF_FILE)))
        except Exception: pass
        if not got and _gd():
            try: got = _gd().read_json(PREF_FILE)
            except Exception: traceback.print_exc()
        if isinstance(got, dict): _pref.update(got)
    return _pref


def save_pref():
    p = pref()
    try:
        os.makedirs(DATA, exist_ok=True)
        json.dump(p, open(os.path.join(DATA, PREF_FILE), "w"), ensure_ascii=False)
    except Exception: traceback.print_exc()
    if _gd():
        try: _gd().write_json(PREF_FILE, p)
        except Exception: traceback.print_exc()


def set_mode(mode):
    pref()["mode"] = mode if mode in THEMES else "auto"
    save_pref()
    return pref()["mode"]


def choose(script, ai=None, topic=""):
    """स्क्रिप्ट के लिए थीम तय करो और script['theme'] में लिखो। पहले से हो तो वही।"""
    # चैनल की तय शैली (2026-12-10): 'premium' = हर विषय का अपना प्रीमियम रंग (अपने-आप)। किसी थीम का नाम = हमेशा वही।
    force = os.environ.get("FORCE_THEME", "premium")
    if force in THEMES:
        script["theme"], script["theme_why"] = force, "चैनल की तय शैली"
        return force
    if script.get("theme") in THEMES:
        if force == "premium" and script["theme"] not in PREMIUM:
            script["theme"] = premium_of(script["theme"], script.get("title", ""), script_text(script))
        return script["theme"]
    mode = pref().get("mode", "auto")
    head = f"{script.get('title', '')} {topic or script.get('chapter_label', '') or script.get('topic', '')}"
    if mode in THEMES and (force != "premium" or mode in PREMIUM):
        key, why = mode, "आपकी चुनी थीम"
    else:
        key = detect(script.get("title", ""), topic or script.get("chapter_label", "") or script.get("topic", ""),
                     script_text(script), ai)
        why = "विषय से अपने-आप"
    if force == "premium" and key not in PREMIUM:
        key = premium_of(key, head, script_text(script))
        why += " · प्रीमियम"
    script["theme"], script["theme_why"] = key, why
    return key


# ------------------------------------------------------------------ Telegram आदेश
CMD = re.compile(r"^\s*(?:/themes|/theme|थीम|themes|theme)(?=\s|$)\s*(.*)$", re.I | re.S)


def parse(text):
    """लौटाता है (action, arg) या None। action: status | list | auto | set | demo | bad"""
    m = CMD.match(str(text or ""))
    if not m: return None
    a = m.group(1).strip()
    al = a.lower()
    if not a or al in ("status", "स्थिति", "?"): return ("status", None)
    if al in ("list", "सूची", "लिस्ट", "सब", "preview", "दिखाओ", "सब दिखाओ"): return ("list", None)
    if al in ("auto", "ऑटो", "अपने-आप", "अपने आप", "स्वतः"): return ("auto", None)
    md = re.match(r"^(demo|नमूना|नमूने|डेमो|sample|samples)(?=\s|$)\s*(.*)$", a, re.I)
    if md:
        rest = md.group(2).strip()
        if not rest or rest.lower() in ("all", "सब", "सभी"): return ("demo", None)
        k = resolve(rest)
        return ("demo", k) if k else ("bad", rest)
    k = resolve(a)
    return ("set", k) if k else ("bad", a)


def names_text():
    return "\n".join(f"• {t['name']} — {t['subject']}  (/theme {k})" for k, t in THEMES.items())


def status_text():
    mode = pref().get("mode", "auto")
    now = "अपने-आप (विषय देखकर)" if mode not in THEMES else THEMES[mode]["name"]
    return (f"🎨 स्लाइड थीम अभी: {now}\n\n{names_text()}\n\n"
            "आदेश: /theme गणित (हमेशा यही) · /theme auto (विषय से अपने-आप) · /theme list (हर थीम की झलक) · "
            "/theme demo (हर थीम का छोटा नमूना वीडियो) · /theme demo गणित")


# ------------------------------------------------------------------ नमूना सामग्री
SAMPLES = {
    "base": ("सामान्य ज्ञान", "भारत के राष्ट्रीय प्रतीक", "भारत का राष्ट्रीय पशु कौन है?",
             ["शेर", "बाघ", "हाथी", "मोर"], "B", ["बाघ को 1973 में राष्ट्रीय पशु बनाया गया", "इसी साल प्रोजेक्ट टाइगर शुरू हुआ"],
             "राष्ट्रीय पक्षी: मोर · राष्ट्रीय पशु: बाघ"),
    "sahitya": ("हिंदी साहित्य", "प्रेमचंद और उनका कथा-साहित्य", "'गोदान' उपन्यास के लेखक कौन हैं?",
                ["सूर्यकांत त्रिपाठी निराला", "प्रेमचंद", "जयशंकर प्रसाद", "महादेवी वर्मा"], "B",
                ["गोदान (1936) प्रेमचंद का अंतिम पूर्ण उपन्यास है", "इसका नायक होरी एक ग़रीब किसान है"], "गोदान = प्रेमचंद · नायक होरी"),
    "itihas": ("आधुनिक इतिहास", "यूरोपीय कंपनियों का आगमन", "प्रथम कर्नाटक युद्ध कब हुआ?",
               ["1746–48", "1749–54", "1758–63", "1764"], "A",
               ["यह ऑस्ट्रिया के उत्तराधिकार युद्ध से जुड़ा था", "1746 में फ्रांसीसियों ने मद्रास जीता"], "अंत: एक्स-ला-शापेल संधि (1748)"),
    "rajniti": ("राजनीति विज्ञान", "मौलिक अधिकार", "कौन-सा अनुच्छेद 'संवैधानिक उपचारों का अधिकार' देता है?",
                ["अनुच्छेद 14", "अनुच्छेद 19", "अनुच्छेद 21", "अनुच्छेद 32"], "D",
                ["अनुच्छेद 32 से नागरिक सीधे सर्वोच्च न्यायालय जा सकते हैं", "अंबेडकर ने इसे संविधान का 'हृदय और आत्मा' कहा"],
                "अनुच्छेद 32 = संविधान का हृदय और आत्मा"),
    "arth": ("अर्थशास्त्र", "मुद्रा और बैंकिंग", "भारत में मौद्रिक नीति कौन बनाता है?",
             ["वित्त मंत्रालय", "नीति आयोग", "भारतीय रिज़र्व बैंक", "सेबी"], "C",
             ["RBI की मौद्रिक नीति समिति रेपो दर तय करती है", "रेपो दर बढ़े तो क़र्ज़ महँगा, महँगाई घटती है"],
             "मौद्रिक नीति = RBI · राजकोषीय नीति = सरकार"),
    "ganit": ("संपूर्ण गणित", "संख्या पद्धति: विभाज्यता", "72x463 को 9 से विभाज्य बनाने के लिए अंक x का मान क्या होगा?",
              ["4", "3", "6", "5"], "D", ["अंकों का योग: 7 + 2 + x + 4 + 6 + 3 = 22 + x", "22 + x = 27, अतः x = 5"],
              "9 से भाग: अंकों का योग 9 से विभाज्य"),
    "vigyan": ("सामान्य विज्ञान", "प्रकाश", "प्रकाश की चाल सबसे अधिक किसमें होती है?",
               ["जल", "काँच", "निर्वात", "हीरा"], "C", ["निर्वात में प्रकाश की चाल लगभग 3 लाख किमी प्रति सेकंड", "माध्यम जितना सघन, चाल उतनी कम"],
               "सबसे तेज़: निर्वात · सबसे धीमी: हीरा"),
    "classic": ("सामान्य ज्ञान", "भारत के राष्ट्रीय प्रतीक", "भारत का राष्ट्रीय पक्षी कौन है?",
                ["मोर", "तोता", "कबूतर", "हंस"], "A", ["मोर को 1963 में राष्ट्रीय पक्षी घोषित किया गया"], "राष्ट्रीय पक्षी: मोर"),
}


# नमूना प्रश्न की दाएँ वाली तस्वीर का English विषय (उत्तर न बताए)
SAMPLE_PICS = {"base": "Indian wildlife in forest", "sahitya": "old Hindi manuscript book", "itihas": "Fort St. George Chennai",
               "rajniti": "Constitution of India", "arth": "Indian rupee coins", "ganit": "number nine divisibility on chalkboard",
               "vigyan": "light beam through glass prism", "classic": "colorful birds of India"}


def demo_script(key):
    """एक थीम का छोटा नमूना: शीर्षक स्लाइड + 1 MCQ (विकल्प → उत्तर → व्याख्या)। लगभग 15-25 सेकंड।"""
    t = get(key)
    series, topic, q, opts, ans, explain, rem = SAMPLES.get(key, SAMPLES[DEFAULT])
    return {"title": f"{topic} | थीम नमूना", "chapter_label": f"{series} | {topic}", "theme": key, "theme_why": "नमूना",
            "part": series, "allow_silent": True, "slides": [
                {"kind": "intro", "series": series, "title": topic, "heading": topic, "parts": [],
                 "narration": f"यह {t['name'].split(' (')[0]} थीम का नमूना है।"},
                {"kind": "mcq", "qno": 1, "question": q, "options": opts, "answer_letter": ans, "part": series,
                 "image_prompt": SAMPLE_PICS.get(key, ""),
                 "explain": explain[:2] if key == "ganit" else explain[:1], "remember": rem, "no_countdown": True}]}


def emblem(key, out, size=768):
    """नमूने/झलक की तस्वीर (बिना इंटरनेट): थीम के रंग में विषय का बड़ा चिह्न।"""
    from PIL import Image, ImageDraw, ImageFilter
    import thumb
    t = get(key)
    sym = {"base": "GK", "sahitya": "अ", "itihas": "इ", "rajniti": "सं", "arth": "₹", "ganit": "√π",
           "vigyan": "E=mc²", "classic": "?"}.get(key, "S")
    img = Image.new("RGB", (size, size), t["bg"][0])
    d = ImageDraw.Draw(img)
    for r, c in ((size // 2, t["bg"][1]), (int(size * 0.39), t["frame"]), (int(size * 0.35), t["bg"][0])):
        d.ellipse((size // 2 - r, size // 2 - r, size // 2 + r, size // 2 + r), fill=c)
    f = thumb.font(int(size * 0.30), "hi")
    if not all(_has(ch) for ch in sym): sym = "S"
    w = d.textlength(sym, font=f)
    while w > size * 0.6:
        f = thumb.font(int(f.size * 0.85), "hi"); w = d.textlength(sym, font=f)
    d.text(((size - w) / 2, size / 2 - f.size * 0.62), sym, font=f, fill=t["hl"])
    img.filter(ImageFilter.SMOOTH).save(out, quality=92)
    return out


def _has(ch):
    """Baloo2 फ़ॉन्ट में यह अक्षर है? (न हो तो डिब्बा बनता है)"""
    global _CMAP
    if ch.isspace(): return True
    if _CMAP is None:
        try:
            from fontTools.ttLib import TTFont
            import thumb
            _CMAP = set(TTFont(os.path.join(thumb.FD, "Baloo2.ttf")).getBestCmap())
        except Exception: _CMAP = set()
    return not _CMAP or ord(ch) in _CMAP


_CMAP = None


def question_pic(slide, key, out, net=True):
    """प्रश्न के अनुसार दाएँ वाली तस्वीर (media.slide_image); net=False या कोई गड़बड़ → थीम-चिह्न।"""
    if net:
        try:
            import media
            return media.slide_image(slide, out, key)
        except Exception: traceback.print_exc()
    return emblem(key, out)


def preview(key, out, wd=None, net=True):
    """थीम की झलक: शीर्षक, प्रश्न (दाएँ प्रश्न की तस्वीर), सही उत्तर और व्याख्या — 2x2 (1280x720 JPG)।"""
    import tempfile
    from PIL import Image
    import academy
    wd = wd or tempfile.mkdtemp(prefix="th_")
    sc = demo_script(key)
    t1, mc = sc["slides"]
    for s in sc["slides"]: s["_theme"] = key
    pic = academy.ring_pic(emblem(key, f"{wd}/{key}_e.jpg"), f"{wd}/{key}_r.png", key)
    qpic = academy.ring_pic(question_pic(mc, key, f"{wd}/{key}_q.jpg", net), f"{wd}/{key}_qr.png", key)
    shots = [academy.render(t1, sc["chapter_label"], f"{wd}/{key}_1.png", {"n": 0}),
             academy.render(mc, sc["chapter_label"], f"{wd}/{key}_2.png", {"o": 4}),
             academy.render(mc, sc["chapter_label"], f"{wd}/{key}_3.png", {"o": 4, "ans": 1, "n": 2, "rem": 1})]
    shots = [academy.compose_frame(s, p, key, f"{s[:-4]}_f.png") for s, p in zip(shots, (pic, qpic, qpic))]
    g = Image.new("RGB", (1280, 720), get(key)["bg"][0])
    for i, s in enumerate(shots):
        g.paste(Image.open(s).convert("RGB").resize((640, 360), Image.LANCZOS), ((i % 2) * 640, (i // 2) * 360))
    _name_tile(g, key)
    g.save(out, quality=90)
    return out


def _name_tile(g, key):
    from PIL import ImageDraw
    import thumb
    t = get(key)
    d = ImageDraw.Draw(g)
    d.rectangle((640, 360, 1280, 720), fill=t["bg"][1])
    d.rounded_rectangle((670, 390, 1250, 690), 24, fill=t["panel"] or t["opt_bg"], outline=t["frame"], width=4)
    nm, sub = t["name"], "विषय: " + t["subject"]
    f = thumb.fit(d, nm, "hi", 540, 50, 26)
    d.text((960 - d.textlength(nm, font=f) / 2, 440), nm, font=f, fill=t["head"] if t["panel"] else t["opt_txt"])
    f2 = thumb.fit(d, sub, "hi", 540, 34, 20)
    d.text((960 - d.textlength(sub, font=f2) / 2, 530), sub, font=f2, fill=t["text"] if t["panel"] else t["opt_txt"])
    c = f"/theme {key}"
    f3 = thumb.font(30, "en")
    d.text((960 - d.textlength(c, font=f3) / 2, 610), c, font=f3, fill=t["hl"] if t["panel"] else t["cur_txt"])


def make_demo(key, voice="arjun", progress=None, rate="+20%"):
    """असली media.py pipeline से एक थीम का नमूना वीडियो। लौटाता है mp4 का पथ।"""
    import media
    sc = demo_script(key)
    wd_pic = __import__("tempfile").mkdtemp(prefix="demo_")
    intro, mc = sc["slides"]
    intro["pic_path"] = emblem(key, f"{wd_pic}/emblem.jpg")             # परिचय: विषय-चिह्न
    mc["pic_path"] = question_pic(mc, key, f"{wd_pic}/q.jpg")           # प्रश्न: उसी प्रश्न की तस्वीर
    out, _full, _wd = media.make_any_video(sc, style="slides", voice=voice, rate=rate, progress=progress, shrink=True)
    return out, sc
