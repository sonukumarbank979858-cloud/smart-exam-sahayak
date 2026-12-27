#!/usr/bin/env python3
"""Inaya (Indus-Pocket-TTS) HTTP server for smartawaaz.me. Free, CPU only.
GET  /health          -> {"ok":true}
POST /tts {"text":..} -> audio/wav (24 kHz mono 16-bit)
"""
import io, json, os, sys, threading, time, wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.environ.get("MODEL_DIR", os.path.join(HERE, "model"))
sys.path.insert(0, MODEL_DIR)
from speak import load, stream, SAMPLE_RATE  # noqa: E402

MAX_CHARS = 1500
PORT = int(os.environ.get("PORT", "8765"))
THREADS = int(os.environ.get("TTS_THREADS", "1"))

print("loading model...", flush=True)
MODEL, VOICE = load(int8=True, threads=THREADS)
LOCK = threading.Lock()
WAITING = [0]
print("model ready", flush=True)


def synth(text):
    import torch
    chunks = list(stream(MODEL, VOICE, text))
    audio = torch.cat([c.flatten() for c in chunks]) if chunks else torch.zeros(1)
    pcm = (audio.clamp(-1, 1) * 32767).to(torch.int16).numpy().tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SAMPLE_RATE); w.writeframes(pcm)
    return buf.getvalue()


class H(BaseHTTPRequestHandler):
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _json(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_OPTIONS(self):
        self.send_response(204); self._cors(); self.end_headers()

    def do_GET(self):
        if self.path.startswith("/health"):
            return self._json(200, {"ok": True, "busy": WAITING[0]})
        self._json(404, {"error": "not found"})

    def do_POST(self):
        if not self.path.startswith("/tts"):
            return self._json(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n > 20000:
                return self._json(413, {"error": "too big"})
            text = (json.loads(self.rfile.read(n) or b"{}").get("text") or "").strip()
        except Exception:
            return self._json(400, {"error": "bad json"})
        if not text:
            return self._json(400, {"error": "text khali hai"})
        if len(text) > MAX_CHARS:
            return self._json(413, {"error": f"ek baar mein {MAX_CHARS} akshar tak"})
        if WAITING[0] >= 6:
            return self._json(503, {"error": "server vyast hai, thodi der mein phir dabayein"})
        WAITING[0] += 1
        try:
            with LOCK:
                t = time.time(); data = synth(text)
                print(f"tts {len(text)} chars in {time.time()-t:.1f}s", flush=True)
        except Exception as e:
            return self._json(500, {"error": "error: " + str(e)[:200]})
        finally:
            WAITING[0] -= 1
        self.send_response(200); self._cors()
        self.send_header("Content-Type", "audio/wav")
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
