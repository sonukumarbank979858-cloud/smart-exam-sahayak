"""Smart Exam Sahayak - audio (Arjun voice) and video maker.

Pipeline (same as Smart Exam Academy videos):
  script (AI) -> Arjun voice per slide (edge-tts, hi-IN-ArjunNeural)
  -> slide image (left: heading + points, right: picture)
  -> right-side picture animated (slow zoom / pan) -> per-slide clip -> one MP4.
"""
import asyncio, json, os, re, subprocess, tempfile, time, html, urllib.parse, random
import requests

VOICES = {"arjun": "hi-IN-ArjunNeural", "madhur": "hi-IN-MadhurNeural",
          "swara": "hi-IN-SwaraNeural", "ananya": "hi-IN-AnanyaNeural"}
W, H = 1280, 720
IMG = 500  # right picture size


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr[-800:])
    return p.stdout


def duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                      "-of", "csv=p=0", path]).strip())


# ---------------- AUDIO ----------------
def _chunks(text, size=2500):
    parts, cur = [], ""
    for s in re.split(r"(?<=[।!?.\n])\s*", text):
        if len(cur) + len(s) > size and cur:
            parts.append(cur); cur = ""
        cur += s + " "
    if cur.strip():
        parts.append(cur)
    return parts


def tts(text, out, voice="arjun", rate="+0%", pitch="+0Hz", volume="+0%"):
    """Text -> MP3 in the chosen Hindi voice. Long text is split and joined."""
    import edge_tts
    v = VOICES.get(voice.lower(), voice)
    pieces = []
    for i, part in enumerate(_chunks(text)):
        p = f"{out}.{i}.mp3"
        for attempt in range(3):
            try:
                asyncio.run(edge_tts.Communicate(part, v, rate=rate, pitch=pitch, volume=volume).save(p))
                break
            except Exception:
                if attempt == 2: raise
                time.sleep(3)
        pieces.append(p)
    if len(pieces) == 1:
        os.replace(pieces[0], out)
    else:
        lst = out + ".txt"
        open(lst, "w").write("".join(f"file '{p}'\n" for p in pieces))
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out])
    return out


def edit_audio(src, out, speed=1.0, volume=1.0, trim=None, denoise=False, music=None, music_vol=0.12):
    """Audio editing: speed, volume, trim 'start-end' seconds, noise clean, background music."""
    f = []
    if denoise: f += ["highpass=f=80", "afftdn=nf=-25"]
    if speed != 1.0:
        s = speed
        while s > 2: f.append("atempo=2"); s /= 2
        while s < 0.5: f.append("atempo=0.5"); s /= 0.5
        f.append(f"atempo={s}")
    if volume != 1.0: f.append(f"volume={volume}")
    f.append("loudnorm=I=-16:TP=-1.5")
    cmd = ["ffmpeg", "-y"]
    if trim:
        a, b = trim
        cmd += ["-ss", str(a)] + (["-to", str(b)] if b else [])
    cmd += ["-i", src]
    if music:
        cmd += ["-stream_loop", "-1", "-i", music, "-filter_complex",
                f"[0:a]{','.join(f)}[v];[1:a]volume={music_vol}[m];[v][m]amix=inputs=2:duration=first[o]",
                "-map", "[o]"]
    else:
        cmd += ["-af", ",".join(f)]
    run(cmd + ["-b:a", "128k", out])
    return out


def parse_edit_args(text):
    """'speed 1.2 volume 1.5 trim 5-60 clean' -> kwargs"""
    kw = {}
    m = re.search(r"(speed|गति)\s*([\d.]+)", text);  kw["speed"] = float(m.group(2)) if m else 1.0
    m = re.search(r"(volume|आवाज़)\s*([\d.]+)", text); kw["volume"] = float(m.group(2)) if m else 1.0
    m = re.search(r"trim\s*([\d.]+)\s*-\s*([\d.]*)", text)
    if m: kw["trim"] = (float(m.group(1)), float(m.group(2)) if m.group(2) else None)
    kw["denoise"] = bool(re.search(r"clean|साफ", text))
    return kw


# ---------------- SCRIPT ----------------
SCRIPT_PROMPT = """You are the script writer for the YouTube channel "Smart Exam Academy" (Bihar university & competitive exam prep, Hindi).
Write a video script on: "{topic}". Make {n} slides. Style: teach like a story, simple Hindi (Devanagari), exam-focused,
friendly teacher voice ("दोस्तों"). Slide 1 = intro hook, last slide = summary + "चैनल को सब्सक्राइब करें".
Return JSON: {{"title": str, "slides": [{{"heading": str (max 8 words), "points": [3-4 short Hindi bullet points, max 10 words each],
"narration": str (what the teacher speaks for this slide, 60-110 Hindi words, natural spoken Hindi, numbers in words),
"image_prompt": str (English, a clear educational illustration for this slide, no text in image)}}]}}"""


def make_script(ai, topic, n=8):
    data = json.loads(ai(SCRIPT_PROMPT.format(topic=topic, n=n), as_json=True))
    if isinstance(data, list):
        data = {"title": topic, "slides": data}
    return data


def script_from_text(ai, text):
    """User gave own script -> split into slides with headings/points/image prompts."""
    prompt = ("Split this Hindi teaching script into video slides. Keep the narration text EXACTLY as given "
              "(only divide it). Return JSON {\"title\": str, \"slides\": [{\"heading\", \"points\" (3-4 short Hindi points), "
              "\"narration\", \"image_prompt\" (English)}]}.\nSCRIPT:\n" + text)
    return json.loads(ai(prompt, as_json=True))


# ---------------- PICTURES ----------------
def get_image(prompt, out):
    seed = random.randint(1, 99999)
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt + ", educational illustration, clean, vibrant")
           + f"?width=768&height=768&nologo=true&seed={seed}")
    for _ in range(3):
        try:
            r = requests.get(url, timeout=120)
            if r.ok and r.headers.get("content-type", "").startswith("image"):
                open(out, "wb").write(r.content); return out
        except Exception:
            pass
        time.sleep(4)
    # fallback: a real photo/diagram from Wikimedia Commons
    try:
        q = " ".join(prompt.split()[:4])
        r = requests.get("https://commons.wikimedia.org/w/api.php", timeout=30,
                         headers={"User-Agent": "SmartExamSahayak/1.0"},
                         params={"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
                                 "gsrsearch": q + " filetype:bitmap", "gsrlimit": 5, "prop": "imageinfo",
                                 "iiprop": "url", "iiurlwidth": 800}).json()
        for pg in (r.get("query", {}).get("pages", {}) or {}).values():
            u = pg["imageinfo"][0].get("thumburl")
            if u:
                img = requests.get(u, timeout=60, headers={"User-Agent": "SmartExamSahayak/1.0"})
                if img.ok:
                    open(out + ".src", "wb").write(img.content)
                    run(["ffmpeg", "-y", "-i", out + ".src", "-vf",
                         "scale=768:768:force_original_aspect_ratio=decrease,pad=768:768:(ow-iw)/2:(oh-ih)/2:white",
                         "-frames:v", "1", out])
                    return out
    except Exception:
        pass
    run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x1e88e5:s=768x768", "-frames:v", "1", out])
    return out


# ---------------- SLIDES ----------------
CSS = f"""@page {{ size: {W}px {H}px; margin: 0 }}
body {{ margin:0; width:{W}px; height:{H}px; font-family:'Noto Sans Devanagari','Noto Sans',sans-serif;
  background: linear-gradient(135deg,#0b1d51,#1565c0); color:#fff; position:relative; overflow:hidden }}
.brand {{ position:absolute; top:22px; left:40px; font-size:22px; color:#ffd54f; font-weight:700 }}
.no {{ position:absolute; top:22px; right:40px; font-size:20px; color:#bbdefb }}
.left {{ position:absolute; top:90px; left:40px; width:640px }}
h1 {{ font-size:42px; line-height:1.25; margin:0 0 24px; color:#fff; border-left:8px solid #ffd54f; padding-left:16px }}
li {{ font-size:29px; line-height:1.35; margin:0 0 16px; }}
ul {{ padding-left:30px; margin:0 }}
.frame {{ position:absolute; left:{W-IMG-50-10}px; top:{(H-IMG)//2-10}px; width:{IMG+20}px; height:{IMG+20}px;
  background:#ffd54f; border-radius:18px }}
.foot {{ position:absolute; bottom:0; left:0; right:0; height:46px; background:#ffd54f; color:#0b1d51;
  font-size:22px; font-weight:700; padding:8px 40px; box-sizing:border-box }}"""


def slide_png(slide, idx, total, title, out_png):
    from weasyprint import HTML
    pts = "".join(f"<li>{html.escape(p)}</li>" for p in slide.get("points", [])[:4])
    doc = (f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>"
           f"<div class='brand'>Smart Exam Academy</div><div class='no'>{idx}/{total}</div>"
           f"<div class='left'><h1>{html.escape(slide.get('heading',''))}</h1><ul>{pts}</ul></div>"
           f"<div class='frame'></div><div class='foot'>{html.escape(title)[:70]}</div></body></html>")
    pdf = out_png[:-4] + ".pdf"
    HTML(string=doc).write_pdf(pdf)
    run(["pdftoppm", "-png", "-singlefile", "-scale-to-x", str(W), "-scale-to-y", str(H), pdf, out_png[:-4]])
    return out_png


def slide_clip(bg, pic, audio, out, idx):
    d = duration(audio) + 0.6
    frames = int(d * 25)
    # alternate animation: zoom-in, zoom-out, pan
    if idx % 3 == 0:
        z = f"zoompan=z='min(zoom+0.0009,1.25)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
    elif idx % 3 == 1:
        z = f"zoompan=z='if(eq(on,0),1.25,max(zoom-0.0009,1.0))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
    else:
        z = f"zoompan=z=1.2:x='(iw-iw/zoom)*on/{frames}':y='ih/2-(ih/zoom/2)'"
    fc = (f"[1:v]scale=1500:1500,{z}:d={frames}:s={IMG}x{IMG}:fps=25,"
          f"format=yuva420p,fade=t=in:st=0:d=0.6:alpha=1[p];"
          f"[0:v][p]overlay={W-IMG-50}:{(H-IMG)//2}:shortest=1,format=yuv420p,"
          f"fade=t=in:st=0:d=0.3,fade=t=out:st={d-0.3:.2f}:d=0.3[v]")
    run(["ffmpeg", "-y", "-loop", "1", "-t", f"{d:.2f}", "-i", bg, "-i", pic, "-i", audio,
         "-filter_complex", fc, "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "27", "-r", "25", "-c:a", "aac", "-b:a", "128k", "-af", "apad", "-t", f"{d:.2f}", out])
    return out


def make_video(script, voice="arjun", rate="+0%", progress=None, workdir=None, shrink=True):
    wd = workdir or tempfile.mkdtemp(prefix="vid_")
    slides, title = script["slides"], script.get("title", "")
    clips = []
    for i, s in enumerate(slides, 1):
        if progress: progress(f"🎬 स्लाइड {i}/{len(slides)} बन रही है…")
        a = tts(s["narration"], f"{wd}/a{i}.mp3", voice, rate)
        bg = slide_png(s, i, len(slides), title, f"{wd}/s{i}.png")
        pic = get_image(s.get("image_prompt", s.get("heading", "")), f"{wd}/p{i}.jpg")
        clips.append(slide_clip(bg, pic, a, f"{wd}/c{i}.mp4", i))
    lst = f"{wd}/list.txt"
    open(lst, "w").write("".join(f"file '{c}'\n" for c in clips))
    out = f"{wd}/video.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out])
    # Telegram bot upload limit is 50 MB
    if shrink and os.path.getsize(out) > 48 * 1024 * 1024:
        small = f"{wd}/video_small.mp4"
        run(["ffmpeg", "-y", "-i", out, "-vf", "scale=854:480", "-c:v", "libx264", "-crf", "30",
             "-preset", "veryfast", "-c:a", "aac", "-b:a", "96k", small])
        out = small
    full_script = "\n\n".join(f"[{i}] {s['heading']}\n{s['narration']}" for i, s in enumerate(slides, 1))
    return out, full_script
