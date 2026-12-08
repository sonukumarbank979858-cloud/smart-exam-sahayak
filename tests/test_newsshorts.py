import os, sys, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.modules.setdefault("edge_tts", types.ModuleType("edge_tts"))
import newsshorts


def test_four_categories():
    assert newsshorts.ORDER == ["job", "scholarship", "admission", "motivation"]
    assert all(k in newsshorts.CATS for k in newsshorts.ORDER)


def test_meta_has_date_and_shorts():
    s = {"cat": "job", "date": "8 दिसंबर 2026", "title": "नई भर्तियाँ", "hook": "h",
         "items": [{"head": "BPSC", "lines": ["अंतिम तिथि: 20 दिसंबर 2026"], "date": "2026-12-07"}], "end": "e"}
    title, desc, tags = newsshorts.meta(s)
    assert "8 दिसंबर 2026" in title and title.endswith("#Shorts")
    assert "20 दिसंबर 2026" in desc and "आधिकारिक" in desc
