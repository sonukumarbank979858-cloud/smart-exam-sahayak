"""YouTube पर वीडियो अपलोड (YouTube Data API v3, OAuth refresh token)।
Secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN।
Google की unverified ऐप से अपलोड पहले Private रहता है; Studio में Public करें।"""
import os, json, re, requests

TOKEN_URL = "https://oauth2.googleapis.com/token"


def ready():
    return all(os.environ.get(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"))


def _access():
    r = requests.post(TOKEN_URL, timeout=30, data={
        "client_id": os.environ["YT_CLIENT_ID"].strip(), "client_secret": os.environ["YT_CLIENT_SECRET"].strip(),
        "refresh_token": os.environ["YT_REFRESH_TOKEN"].strip(), "grant_type": "refresh_token"})
    r.raise_for_status()
    return r.json()["access_token"]


class ScopeError(Exception):
    """refresh token में comments/analytics की अनुमति (youtube.force-ssl) नहीं है।"""


def _get(url, params):
    r = requests.get(url, headers={"Authorization": f"Bearer {_access()}"}, params=params, timeout=60)
    if r.status_code == 403 and re.search(r"insufficient|scope", r.text, re.I): raise ScopeError(r.text[:200])
    r.raise_for_status(); return r.json()


def fit_description(d, limit=4900):
    """YouTube विवरण: '<' '>' मना हैं, सीमा 5000 अक्षर। लंबा हो तो अध्याय (0:00 … वाली लाइनें) बचाकर ऊपर का हिस्सा छोटा करो,
    ताकि chapters कभी न कटें।"""
    d = (d or "").replace("<", "").replace(">", "")
    if len(d) <= limit: return d
    m = re.search(r"(?m)^(?:⏱[^\n]*\n)?0:00(?::00)? .*(?:\n\d+:\d{2}(?::\d{2})? .*)*", d)
    if not m: return d[:limit]
    ch = m.group(0); rest = (d[:m.start()] + d[m.end():]).strip()
    room = max(0, limit - len(ch) - 2)
    return (rest[:room].rstrip() + "\n\n" + ch).strip()[:limit]


def upload(path, title, description="", tags=None, privacy="private", thumb=None, shorts=False, publish_at=None):
    """वीडियो अपलोड करके (video_id, link) लौटाता है। publish_at (RFC3339 UTC) हो तो Private अपलोड होकर उस समय Public होता है।"""
    tok = _access(); H = {"Authorization": f"Bearer {tok}"}
    if shorts and "#shorts" not in (title + description).lower(): description = (description + "\n#Shorts").strip()
    meta = {"snippet": {"title": title[:100], "description": fit_description(description), "tags": (tags or [])[:30],
                        "categoryId": "27", "defaultLanguage": "hi", "defaultAudioLanguage": "hi"},
            "status": {"privacyStatus": "private" if publish_at else privacy, "selfDeclaredMadeForKids": False}}
    if publish_at: meta["status"]["publishAt"] = publish_at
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
                tr = requests.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}",
                                   headers={**H, "Content-Type": "image/jpeg"}, data=f, timeout=120)
            if tr.status_code >= 300:   # पूरा कारण छापो (403 = चैनल फ़ोन-verify नहीं: youtube.com/verify)
                print("thumbnail err", tr.status_code, tr.text[:500], "size", os.path.getsize(thumb), flush=True)
        except Exception as e:
            print("thumbnail err", e, flush=True)   # नए चैनल पर custom thumbnail के लिए फ़ोन-verify चाहिए
    link = f"https://youtube.com/shorts/{vid}" if shorts else f"https://youtu.be/{vid}"
    return vid, link


def set_title(vid, title, description="", tags=None):
    """पहले से डाले वीडियो का शीर्षक/विवरण बदलो।"""
    H = {"Authorization": f"Bearer {_access()}", "Content-Type": "application/json; charset=UTF-8"}
    body = {"id": vid, "snippet": {"title": title[:100], "description": fit_description(description), "tags": (tags or [])[:30],
                                   "categoryId": "27", "defaultLanguage": "hi", "defaultAudioLanguage": "hi"}}
    r = requests.put("https://www.googleapis.com/youtube/v3/videos?part=snippet", headers=H, data=json.dumps(body), timeout=60)
    r.raise_for_status()
    return True


API = "https://www.googleapis.com/youtube/v3/"


def my_channel():
    """(channel_id, uploads_playlist_id, title, subscribers)"""
    j = _get(API + "channels", {"part": "id,snippet,contentDetails,statistics", "mine": "true"})
    c = j["items"][0]
    return c["id"], c["contentDetails"]["relatedPlaylists"]["uploads"], c["snippet"]["title"], c["statistics"].get("subscriberCount", "?")


def recent_videos(n=15):
    """चैनल के नए वीडियो, आँकड़ों के साथ: [{id,title,published,views,likes,comments,privacy}]"""
    _, up, _, _ = my_channel()
    ids = [i["contentDetails"]["videoId"] for i in _get(API + "playlistItems", {"part": "contentDetails", "playlistId": up, "maxResults": min(n, 50)}).get("items", [])]
    if not ids: return []
    out = []
    for v in _get(API + "videos", {"part": "snippet,statistics,status", "id": ",".join(ids)}).get("items", []):
        st = v.get("statistics", {})
        out.append({"id": v["id"], "title": v["snippet"]["title"], "published": v["snippet"]["publishedAt"],
                    "views": int(st.get("viewCount", 0)), "likes": int(st.get("likeCount", 0)),
                    "comments": int(st.get("commentCount", 0)), "privacy": v.get("status", {}).get("privacyStatus", "")})
    return out


def new_comments(limit=30):
    """चैनल के ताज़ा top-level comments जिनका जवाब अभी नहीं दिया: [{id,video,author,text,published}]"""
    cid, _, _, _ = my_channel()
    j = _get(API + "commentThreads", {"part": "snippet", "allThreadsRelatedToChannelId": cid, "maxResults": min(limit, 100),
                                     "order": "time", "textFormat": "plainText"})
    out = []
    for t in j.get("items", []):
        sn = t["snippet"]; top = sn["topLevelComment"]["snippet"]
        if top.get("authorChannelId", {}).get("value") == cid: continue        # अपना comment
        if sn.get("totalReplyCount", 0) > 0: continue                          # पहले से जवाब (मान लो)
        out.append({"id": sn["topLevelComment"]["id"], "video": sn.get("videoId", ""), "author": top.get("authorDisplayName", ""),
                    "text": top.get("textDisplay", "")[:500], "published": top.get("publishedAt", "")})
    return out


def reply(parent_id, text):
    H = {"Authorization": f"Bearer {_access()}", "Content-Type": "application/json; charset=UTF-8"}
    r = requests.post(API + "comments?part=snippet", headers=H, timeout=60,
                      data=json.dumps({"snippet": {"parentId": parent_id, "textOriginal": text[:9000]}}))
    if r.status_code == 403 and re.search(r"insufficient|scope", r.text, re.I): raise ScopeError(r.text[:200])
    r.raise_for_status(); return r.json()["id"]
