"""बने हुए वीडियो की सूची (रीस्टार्ट के बाद भी याद): data/video_library.json + Drive video_library.json।
'अपलोड' लिखने पर सबसे नए 3 वीडियो दिखते हैं, यूज़र नंबर चुनता है, bot YouTube पर डालकर बताता है।"""
import os, json, re, time, traceback
import gdrive

DATA = os.environ.get("DATA_DIR", "data")
FILE = os.path.join(DATA, "video_library.json")
KEEP = 25


def load():
    lib = None
    try: lib = json.load(open(FILE))
    except Exception: pass
    if not lib and gdrive.enabled():
        try: lib = gdrive.read_json("video_library.json")
        except Exception: traceback.print_exc()
    return lib if isinstance(lib, list) else []


def save(lib):
    lib = lib[:KEEP]
    os.makedirs(DATA, exist_ok=True)
    json.dump(lib, open(FILE, "w"), ensure_ascii=False)
    try:
        if gdrive.enabled(): gdrive.write_json("video_library.json", lib)
    except Exception: traceback.print_exc()


def add(path, title, drive_id=None, description="", tags=None, thumb=None, shorts=False, thumb_drive=None):
    lib = [e for e in load() if not (drive_id and e.get("drive_id") == drive_id)]
    if thumb and not thumb_drive and gdrive.enabled():
        try: thumb_drive = gdrive.upload(thumb, name=os.path.basename(thumb), mime="image/jpeg", public=False)[0]
        except Exception: traceback.print_exc()
    e = {"id": int(time.time() * 1000), "title": title, "path": path, "drive_id": drive_id, "description": description,
         "tags": tags or [], "thumb": thumb, "thumb_drive": thumb_drive, "shorts": shorts,
         "made": time.strftime("%d-%m-%Y %H:%M", time.gmtime(time.time() + 19800)), "yt": None}
    lib.insert(0, e); save(lib)
    return e


def update(e):
    lib = load()
    for i, x in enumerate(lib):
        if x.get("id") == e.get("id") or (e.get("drive_id") and x.get("drive_id") == e.get("drive_id")):
            lib[i] = e; break
    else:
        lib.insert(0, e)
    save(lib)


def drive_id_in(text):
    m = re.search(r"drive\.google\.com/(?:file/d/|uc\?id=)([\w-]{20,})", text or "")
    return m.group(1) if m else None


def title_from_reply(text):
    """'🎬 शीर्षक\n📁 Google Drive: …' जैसे संदेश से शीर्षक।"""
    first = (text or "").strip().split("\n")[0]
    return re.sub(r"^[🎬📱\s]+", "", first).strip()


def latest(n=3, prefer_drive_id=None, prefer_title=""):
    """सबसे नए n वीडियो। लाइब्रेरी से पहले के Drive वीडियो भी जोड़ते हैं (पुराने वीडियो न छूटें)।"""
    lib = load()
    known = {e.get("drive_id") for e in lib if e.get("drive_id")}
    if gdrive.enabled():
        try:
            for f in gdrive.list_videos(10):
                if f["id"] in known: continue
                try:
                    import datetime as _dt
                    ct = (_dt.datetime.strptime(f.get("createdTime", "")[:16], "%Y-%m-%dT%H:%M") + _dt.timedelta(hours=5, minutes=30)).strftime("%d-%m-%Y %H:%M")
                except Exception: ct = ""
                name = re.sub(r"\.mp4$", "", f.get("name", ""))
                lib.append({"id": abs(hash(f["id"])) % 10**12, "title": "" if name in ("video", "video_small") else name,
                            "path": None, "drive_id": f["id"], "made": ct, "created": f.get("createdTime", ""),
                            "yt": None, "shorts": False, "tags": [], "description": ""})
                known.add(f["id"])
        except Exception: traceback.print_exc()
    def key(e):
        c = e.get("created")
        if c: return c
        try: return time.strftime("%Y-%m-%dT%H:%M", time.gmtime(e["id"] / 1000))
        except Exception: return ""
    lib.sort(key=key, reverse=True)
    out = lib[:n]
    if prefer_drive_id and all(e.get("drive_id") != prefer_drive_id for e in out):
        hit = [e for e in lib if e.get("drive_id") == prefer_drive_id]
        if hit: out = hit[:1] + out[:n - 1]
    elif prefer_drive_id:
        out.sort(key=lambda e: e.get("drive_id") != prefer_drive_id)
    for e in out:
        if prefer_drive_id and e.get("drive_id") == prefer_drive_id and not e.get("title") and prefer_title:
            e["title"] = prefer_title
    return out


def local_file(e):
    if e.get("path") and os.path.exists(e["path"]): return e["path"]
    if e.get("drive_id") and gdrive.enabled():
        out = f"/tmp/yt_{e['drive_id']}.mp4"
        if not os.path.exists(out): gdrive.download(e["drive_id"], out)
        return out
    return None


def local_thumb(e):
    if e.get("thumb") and os.path.exists(e["thumb"]): return e["thumb"]
    if e.get("thumb_drive") and gdrive.enabled():
        try: return gdrive.download(e["thumb_drive"], f"/tmp/th_{e['thumb_drive']}.jpg")
        except Exception: traceback.print_exc()
    return None
