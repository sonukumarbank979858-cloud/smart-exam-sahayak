"""Upload big files to Google Drive and return a shareable link (no size limit like Telegram's 50 MB)."""
import os, json, requests

CID = os.environ.get("GDRIVE_CLIENT_ID", "")
CSEC = os.environ.get("GDRIVE_CLIENT_SECRET", "")
RTOK = os.environ.get("GDRIVE_REFRESH_TOKEN", "")
FOLDER_NAME = os.environ.get("GDRIVE_FOLDER", "Smart Exam Sahayak")
_folder = None


def enabled():
    return bool(CID and CSEC and RTOK)


def _token():
    r = requests.post("https://oauth2.googleapis.com/token", timeout=60, data={
        "client_id": CID, "client_secret": CSEC, "refresh_token": RTOK, "grant_type": "refresh_token"}).json()
    if "access_token" not in r:
        raise RuntimeError(f"Drive login विफल: {r}")
    return r["access_token"]


def _folder_id(h):
    global _folder
    if _folder: return _folder
    q = f"name='{FOLDER_NAME}' and mimeType='application/vnd.google-apps.folder' and trashed=false"
    r = requests.get("https://www.googleapis.com/drive/v3/files", headers=h, params={"q": q, "fields": "files(id)"}, timeout=60).json()
    if r.get("files"):
        _folder = r["files"][0]["id"]
    else:
        _folder = requests.post("https://www.googleapis.com/drive/v3/files", headers=h, timeout=60,
                                json={"name": FOLDER_NAME, "mimeType": "application/vnd.google-apps.folder"}).json()["id"]
    return _folder


def upload(path, name=None, mime="video/mp4", public=True):
    """Resumable upload; returns (file_id, view_link, download_link)."""
    h = {"Authorization": f"Bearer {_token()}"}
    meta = {"name": name or os.path.basename(path), "parents": [_folder_id(h)]}
    size = os.path.getsize(path)
    init = requests.post("https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable&fields=id",
                         headers={**h, "Content-Type": "application/json; charset=UTF-8",
                                  "X-Upload-Content-Type": mime, "X-Upload-Content-Length": str(size)},
                         data=json.dumps(meta), timeout=60)
    init.raise_for_status()
    url, chunk, pos, fid = init.headers["Location"], 16 * 1024 * 1024, 0, None
    with open(path, "rb") as f:
        while pos < size:
            data = f.read(chunk)
            end = pos + len(data) - 1
            r = requests.put(url, data=data, timeout=600,
                             headers={"Content-Length": str(len(data)), "Content-Range": f"bytes {pos}-{end}/{size}"})
            if r.status_code in (200, 201):
                fid = r.json()["id"]
            elif r.status_code != 308:
                raise RuntimeError(f"Drive upload विफल: {r.status_code} {r.text[:300]}")
            pos = end + 1
    if public:
        requests.post(f"https://www.googleapis.com/drive/v3/files/{fid}/permissions", headers=h, timeout=60,
                      json={"role": "reader", "type": "anyone"})
    return fid, f"https://drive.google.com/file/d/{fid}/view", f"https://drive.google.com/uc?id={fid}&export=download"


def _find(h, name):
    q = f"name='{name}' and '{_folder_id(h)}' in parents and trashed=false"
    f = requests.get("https://www.googleapis.com/drive/v3/files", headers=h, params={"q": q, "fields": "files(id)"}, timeout=60).json()
    return (f.get("files") or [{}])[0].get("id")


def read_json(name):
    h = {"Authorization": f"Bearer {_token()}"}
    fid = _find(h, name)
    if not fid: return None
    return requests.get(f"https://www.googleapis.com/drive/v3/files/{fid}?alt=media", headers=h, timeout=60).json()


def write_json(name, data):
    h = {"Authorization": f"Bearer {_token()}"}
    fid, body = _find(h, name), json.dumps(data, ensure_ascii=False).encode()
    if fid:
        requests.patch(f"https://www.googleapis.com/upload/drive/v3/files/{fid}?uploadType=media", headers=h, data=body, timeout=60)
    else:
        meta = {"name": name, "parents": [_folder_id(h)]}
        files = {"metadata": ("m", json.dumps(meta), "application/json"), "file": ("f", body, "application/json")}
        requests.post("https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart", headers=h, files=files, timeout=60)


def list_videos(n=10):
    """Drive फ़ोल्डर के सबसे नए mp4 (id, name, createdTime)।"""
    h = {"Authorization": f"Bearer {_token()}"}
    q = f"'{_folder_id(h)}' in parents and mimeType='video/mp4' and trashed=false"
    r = requests.get("https://www.googleapis.com/drive/v3/files", headers=h, timeout=60,
                     params={"q": q, "orderBy": "createdTime desc", "pageSize": n,
                             "fields": "files(id,name,createdTime,size)"}).json()
    return r.get("files", [])


def download(fid, out):
    """Drive फ़ाइल को डिस्क पर उतारो (बड़ी फ़ाइल भी, टुकड़ों में)।"""
    h = {"Authorization": f"Bearer {_token()}"}
    with requests.get(f"https://www.googleapis.com/drive/v3/files/{fid}?alt=media", headers=h, stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(out, "wb") as f:
            for c in r.iter_content(8 * 1024 * 1024): f.write(c)
    return out
