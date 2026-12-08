import json, unittest
from unittest import mock
import team


class Team(unittest.TestCase):
    def test_research_drops_fake_links_and_dups(self):
        ws = lambda q, n=5: "1. BRABU exam\n   https://brabu.ac.in/notice.pdf\n   x"
        ai = lambda p, as_json=False: json.dumps({"ideas": [
            {"topic": "मौर्य साम्राज्य", "reason": "परीक्षा में", "source": "https://brabu.ac.in/notice.pdf"},
            {"topic": "गुप्त काल", "reason": "r", "source": "https://fake.example/x"},
            {"topic": "ध्वनि", "reason": "r", "source": ""}]})
        with mock.patch.object(team, "yt_suggest", return_value=[]):
            out = team.research(ai, ws, done=["ध्वनि"])
        self.assertEqual([x["topic"] for x in out], ["मौर्य साम्राज्य", "गुप्त काल"])
        self.assertEqual(out[0]["source"], "https://brabu.ac.in/notice.pdf")
        self.assertEqual(out[1]["source"], "")

    def test_title_options_keep_original_first(self):
        ai = lambda p, as_json=False: json.dumps({"titles": ["A नया", "B नया", "A नया"]})
        with mock.patch.object(team, "yt_suggest", return_value=["maurya samrajya one shot"]):
            opts, words = team.title_options(ai, "मौर्य साम्राज्य One Shot #Shorts", "मौर्य साम्राज्य")
        self.assertEqual(opts[0], "मौर्य साम्राज्य One Shot")
        self.assertEqual(opts[1:], ["A नया", "B नया"])
        self.assertIn("maurya samrajya one shot", words)
        self.assertIn("शीर्षक बदलो 2", team.seo_note(opts, words))

    def test_suggest_never_raises(self):
        with mock.patch.object(team.requests, "get", side_effect=Exception("blocked")):
            self.assertEqual(team.yt_suggest("x"), [])

    def test_research_tick_only_monday_after_9(self):
        sent = []
        with mock.patch.object(team, "now", return_value=team.dt.datetime(2026, 12, 8, 10, 0, tzinfo=team.IST)), \
             mock.patch.object(team, "research") as r:
            team.research_tick(lambda c, t: sent.append(t), 1, None, None)
            r.assert_not_called()          # 2026-12-08 मंगलवार
