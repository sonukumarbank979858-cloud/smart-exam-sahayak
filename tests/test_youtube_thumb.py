import os, sys, json, unittest, tempfile
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import youtube


class R:
    def __init__(self, code, body=""): self.status_code, self.text = code, body


QUOTA = json.dumps({"error": {"code": 403, "errors": [{"domain": "youtube.quota", "reason": "quotaExceeded"}]}})


class ThumbTest(unittest.TestCase):
    def setUp(self):
        self.f = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False); self.f.write(b"x" * 100); self.f.close()
        self.calls = []; self._post = youtube.requests.post; self._sleep = youtube.time.sleep
        youtube.time.sleep = lambda s: None

    def tearDown(self):
        youtube.requests.post = self._post; youtube.time.sleep = self._sleep; os.unlink(self.f.name)

    def run_with(self, resps):
        def post(url, **kw): self.calls.append(url); return resps.pop(0)
        youtube.requests.post = post
        return youtube.set_thumbnail("VID", self.f.name, {"Authorization": "Bearer t"})

    def test_quota_is_detected_not_retried(self):
        self.assertEqual(self.run_with([R(403, QUOTA)]), ("quota", "quotaExceeded")); self.assertEqual(len(self.calls), 1)

    def test_5xx_retried_then_ok(self):
        self.assertEqual(self.run_with([R(500), R(200)])[0], "ok"); self.assertEqual(len(self.calls), 2)

    def test_forbidden_gives_up(self):
        body = json.dumps({"error": {"errors": [{"reason": "forbidden"}]}})
        self.assertEqual(self.run_with([R(403, body)]), ("err", "forbidden"))

    def test_reset_is_midnight_pacific(self):   # 4 Dec 13:09 IST → reset 13:30 IST = 21 मिनट
        now = datetime(2026, 12, 4, 13, 9, tzinfo=ZoneInfo("Asia/Kolkata"))
        self.assertEqual(youtube.secs_to_quota_reset(now), 21 * 60)


if __name__ == "__main__": unittest.main()
