"""One local editing session. No remote assets, user paths or multipart buffering."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import secrets
import shutil
import tempfile
import threading
import traceback
import webbrowser

from . import control
from .analysis import DENSITY
from .inputs import FORMATS
from .models import DownloadError
from .recut import ROOT


def waveform(path):
    """Return bounded, peak-normalized bins for the local output player."""
    import numpy as np
    import soundfile as sf
    peaks = []
    with sf.SoundFile(path) as audio:
        width = max(1, (audio.frames+1199)//1200)
        for block in audio.blocks(blocksize=width, dtype="float32"):
            peaks.append(float(np.max(np.abs(block), initial=0)))
    scale = max(peaks, default=0) or 1
    return [round(p/scale, 4) for p in peaks]


FULL = "The disk is full. Free some space and try again."


def explain(exc, folder):
    if shutil.disk_usage(folder).free < 100_000_000 or "No space left on device" in str(exc):
        return FULL
    if isinstance(exc, (ValueError, DownloadError)):
        return str(exc)
    return "Editing failed. See the log for details."


class Session:
    def __init__(self, root, editor, model):
        self.root, self.editor, self.model = root, editor, model
        self.lock = threading.Lock()
        self.jobs = {}
        self.prefix = "/" + secrets.token_urlsafe(24) + "/"

    def start(self, key, paths, options):
        control.reset()
        self.jobs[key] = {"stage":"asr", "index":1, "count":len(paths)}
        def progress(stage, i, n):
            control.check()
            self.jobs[key] = dict(stage=stage, index=i, count=n)

        def work():
            try:
                result = self.editor(paths, self.root/key, **options,
                                     asr_model=self.model, progress=progress)
                end = dict(stage="done", seconds=result["source"]["seconds"],
                                      output=result["output_seconds"], warning=result["warning"],
                                      peaks=waveform(self.root/key/result["files"][0]), files=result["files"], cuts=result["early_cuts"]+result["pause_cuts"],
                           protected=result["speech_protection"]["protected_seconds"])
            except control.Cancelled:
                end = dict(stage="cancelled")
            except Exception as exc:
                traceback.print_exc()
                end = dict(stage="error", message=explain(exc, self.root))
            for path in paths:
                path.unlink(missing_ok=True)
            self.lock.release()
            self.jobs[key] = end
        threading.Thread(target=work, daemon=True).start()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Do not log session URLs or filenames.

    def route(self):
        self.session = self.server.session
        host = "127.0.0.1:" + str(self.server.server_port)
        if (self.headers.get("Host") != host or not self.path.startswith(self.session.prefix)
                or self.headers.get("Origin", "http://"+host) != "http://"+host):
            self.send_error(403)
            return None
        return self.path[len(self.session.prefix):]

    def headers_for(self, status, mime, size):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; media-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'")

    def respond(self, payload, code=200):
        body = json.dumps(payload).encode()
        self.headers_for(code, "application/json", len(body))
        self.end_headers()
        self.wfile.write(body)

    def file(self, path, mime):
        total = path.stat().st_size
        first, last = 0, total-1
        part = self.headers.get("Range")
        if part:
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", part)
            if not match or not any(match.groups()):
                return self.send_error(416)
            a,b = match.groups()
            if not a:
                first = max(0,total-int(b))
            else:
                first = int(a)
                if b:
                    last = min(last,int(b))
            if first > last:
                return self.send_error(416)
        left = last-first+1
        self.headers_for(206 if part else 200, mime, left)
        self.send_header("Accept-Ranges", "bytes")
        if part:
            self.send_header("Content-Range", f"bytes {first}-{last}/{total}")
        self.end_headers()
        try:
            with path.open("rb") as f:
                f.seek(first)
                while left:
                    chunk = f.read(min(left,1024*1024))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        route = self.route()
        if route is None:
            return
        static = {"":("index.html","text/html; charset=utf-8"), "studio.css":("studio.css","text/css"),
                  "studio.js":("studio.js","application/javascript")}
        if route in static:
            name, mime = static[route]
            return self.file(Path(__file__).parent/"studio"/name, mime)
        sample = ROOT/"examples/tipik_ham.wav"
        if route == "sample" and sample.is_file():  # The downloadable app comes without it.
            return self.file(sample,"audio/wav")
        key, _, name = route.partition("/")
        job = self.session.jobs.get(key)
        if job and name == "status":
            return self.respond(dict(job, note=control.note))
        if job and job["stage"] == "done" and name in job["files"]:
            mime = {"wav":"audio/wav", "csv":"text/csv; charset=utf-8", "json":"application/json"}
            return self.file(self.session.root/key/name, mime[name.split(".")[-1]])
        self.send_error(404)

    def do_POST(self):
        route = self.route()
        if route is None:
            return
        if self.headers.get("X-Auto-Cut") != "1":
            return self.send_error(403)
        if route == "new":
            # The page shows one result at a time, so earlier copies can go.
            for old in [k for k, job in self.session.jobs.items() if job["stage"] in ("done", "error", "cancelled")]:
                self.session.jobs.pop(old)
                shutil.rmtree(self.session.root/old, ignore_errors=True)
            # The page estimates the space for the copy, the analysis files and the output.
            try:
                need = int(json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 1024)))["need"])
            except (TypeError, ValueError, KeyError):
                return self.send_error(400)
            if shutil.disk_usage(self.session.root).free < need + 200_000_000:
                return self.respond({"message":FULL}, 507)
            key = secrets.token_hex(16)
            (self.session.root/key).mkdir()
            self.session.jobs[key] = {"stage":"upload"}
            return self.respond({"key":key})
        key, _, action = route.partition("/")
        if action == "cancel" and key in self.session.jobs:
            control.stopping.set()
            return self.respond({"stopping":True})
        if self.session.jobs.get(key,{}).get("stage") != "upload":
            return self.send_error(404)
        folder = self.session.root/key
        size = self.headers.get("Content-Length","")
        if not size.isdecimal() or self.headers.get("Transfer-Encoding"):
            return self.send_error(411)
        left = int(size)
        if re.fullmatch(rf"input[0-9]+\.({'|'.join(FORMATS)})", action):
            path = folder/action
            with path.open("xb") as f:
                while left:
                    chunk = self.rfile.read(min(left,1024*1024))
                    if not chunk:
                        return self.send_error(400)
                    f.write(chunk)
                    left -= len(chunk)
            return self.respond({"saved":True})
        if action != "edit" or left > 1024:
            return self.send_error(400)
        try:
            options = json.loads(self.rfile.read(left))
            density = options["density"]
            paths = sorted(folder.glob("input*"), key=lambda p:int(p.stem[5:]))
            if not paths or density not in DENSITY or len(paths) != options["count"]:
                raise ValueError
        except (TypeError, ValueError, KeyError):
            return self.respond({"message":"Check the selected recordings and cut density."}, 400)
        if not self.session.lock.acquire(blocking=False):
            return self.respond({"message":"An edit is already in progress. Wait for it to finish."}, 409)
        self.session.start(key, paths, dict(density=density, stems=options.get("stems") is True,
                                            speech_protection=options.get("protect") is not False,
                                            trim_ends=options.get("trim") is True))
        self.respond({"started":True})


def serve(editor, model=None, open_browser=True):
    with tempfile.TemporaryDirectory(prefix="autocut-") as folder, ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        server.session = Session(Path(folder), editor, model)
        url = f"http://127.0.0.1:{server.server_port}{server.session.prefix}"
        print(url, flush=True)
        if open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Auto-Cut server stopped.")
