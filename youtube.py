"""YouTube पर वीडियो अपलोड (YouTube Data API v3, OAuth refresh token)।
Secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN।
Google की unverified ऐप से अपलोड पहले Private रहता है; Studio में Public करें।"""
import os, json, requests

TOKEN_URL = "https://oauth2.googleapis.com/token"


def ready():
    return all(os.environ.get(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"))


def _access():
    r = requests.post(TOKEN_URL, timeout=30, data={
        "client_id": os.environ["YT_CLIENT_ID"].strip(), "client_secret": os.environ["YT_CLIENT_SECRET"].strip(),
        "refresh_token": os.environ["YT_REFRESH_TOKEN"].strip(), "grant_type": "refresh_token"})
    r.raise_for_status()
    return r.json()["access_token"]


def upload(path, title, description="", tags=None, privacy="private", thumb=None, shorts=False):
    """वीडियो अपलोड करके (video_id, link) लौटाता है।"""
    tok = _access(); H = {"Authorization": f"Bearer {tok}"}
    if shorts and "#shorts" not in (title + description).lower(): description = (description + "\n#Shorts").strip()
    meta = {"snippet": {"title": title[:100], "description": description[:4900], "tags": (tags or [])[:30],
                        "categoryId": "27", "defaultLanguage": "hi", "defaultAudioLanguage": "hi"},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}}
    size = os.path.getsize(path)
    r = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                      headers={**H, "Content-Type": "application/json; charset=UTF-8",
                               "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
                      data=json.dumps(meta), timeout=60)
    r.raise_for_status()
    loc = r.headers["Location"]
    with open(path, "rb") as f:
        r = requests.put(loc, headers={**H, "Content-Type": "video/mp4", "Content-Length": str(size)}, data=f, timeout=1800)
    r.raise_for_status()
    vid = r.json()["id"]
    if thumb and os.path.exists(thumb):
        try:
            with open(thumb, "rb") as f:
                requests.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}",
                              headers={**H, "Content-Type": "image/jpeg"}, data=f, timeout=120).raise_for_status()
        except Exception as e:
            print("thumbnail err", e)   # नए चैनल पर custom thumbnail के लिए फ़ोन-verify चाहिए
    link = f"https://youtube.com/shorts/{vid}" if shorts else f"https://youtu.be/{vid}"
    return vid, link


def set_title(vid, title, description="", tags=None):
    """पहले से डाले वीडियो का शीर्षक/विवरण बदलो।"""
    H = {"Authorization": f"Bearer {_access()}", "Content-Type": "application/json; charset=UTF-8"}
    body = {"id": vid, "snippet": {"title": title[:100], "description": description[:4900], "tags": (tags or [])[:30],
                                   "categoryId": "27", "defaultLanguage": "hi", "defaultAudioLanguage": "hi"}}
    r = requests.put("https://www.googleapis.com/youtube/v3/videos?part=snippet", headers=H, data=json.dumps(body), timeout=60)
    r.raise_for_status()
    return True
