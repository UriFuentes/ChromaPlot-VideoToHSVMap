"""Authenticated loopback-only HTTP application, including byte-range media."""
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import re
import secrets
import shutil
from urllib.parse import parse_qs, urlsplit
from plotly.offline import get_plotlyjs
from .dependencies import capabilities
from .jobs import Jobs
from .sampling import targets


def byte_range(value, size):
    if not value:
        return 0, size - 1, False
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", value)
    if not match or not any(match.groups()) or size <= 0:
        raise ValueError("Invalid byte range")
    first, last = match.groups()
    if not first:
        length = int(last)
        if length <= 0:
            raise ValueError("Invalid suffix range")
        return max(0, size - length), size - 1, True
    start, end = int(first), min(int(last), size - 1) if last else size - 1
    if start >= size or end < start:
        raise ValueError("Unsatisfiable byte range")
    return start, end, True


class AppServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port=0):
        self.jobs = Jobs()
        self.token = secrets.token_urlsafe(32)
        self.bootstrap = secrets.token_urlsafe(32)
        self.web = Path(__file__).with_name("web")
        self.plotly = get_plotlyjs().encode("utf-8")
        self.tools = capabilities()
        super().__init__(("127.0.0.1", port), Handler)
        self.origin = f"http://127.0.0.1:{self.server_port}"

    def server_close(self):
        super().server_close()
        self.jobs.close()


class Handler(BaseHTTPRequestHandler):
    server_version = "ChromaFrame"

    def log_message(self, *_args):
        pass  # Do not log bootstrap tokens, paths, or media request URLs.

    def setup(self):
        super().setup()
        self.connection.settimeout(30)

    def send_bytes(self, data, kind="application/json", status=200, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-eval'; "
                         "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
                         "media-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def json(self, data, status=200):
        self.send_bytes(json.dumps(data, allow_nan=False).encode(), status=status)

    def authorized(self):
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            return False
        origin = self.headers.get("Origin")
        if origin and origin != self.server.origin:
            return False
        cookie = SimpleCookie()
        cookie.load(self.headers.get("Cookie", ""))
        value = cookie.get("chromaframe")
        return bool(value and secrets.compare_digest(value.value, self.server.token))

    def body(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length < 0 or length > 65536:
            raise ValueError("Request is too large.")
        data = json.loads(self.rfile.read(length) or b"{}")
        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object.")
        return data

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        try:
            parsed = urlsplit(self.path)
            query = parse_qs(parsed.query)
            if parsed.path == "/" and "launch" in query:
                if (self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}"
                        or not secrets.compare_digest(query["launch"][0], self.server.bootstrap)):
                    self.json({"error": "Invalid launch token"}, 403)
                    return
                self.send_bytes(b"", status=303, extra={"Location": "/",
                    "Set-Cookie": f"chromaframe={self.server.token}; HttpOnly; SameSite=Strict; Path=/"})
                return
            if not self.authorized():
                self.json({"error": "Open the launch URL printed by ChromaFrame."}, 403)
                return
            if parsed.path == "/api/capabilities":
                self.json({"tools": self.server.tools, "request_token": self.server.token})
            elif parsed.path.startswith("/api/session/"):
                session = self.server.jobs.get(parsed.path.split("/")[-1])
                self.json(session.snapshot(max(0, int(query.get("after", [0])[0]))))
            elif parsed.path.startswith("/media/"):
                session = self.server.jobs.get(parsed.path.split("/")[-1])
                if not session.playback:
                    raise ValueError("Playable video is not ready.")
                self.media(session.playback)
            elif parsed.path.startswith("/export/"):
                session = self.server.jobs.get(parsed.path.split("/")[-1])
                if session.status != "ready":
                    raise ValueError("Analysis is not complete.")
                self.send_bytes((session.directory / "analysis.npz").read_bytes(),
                                "application/octet-stream", extra={"Content-Disposition": 'attachment; filename="chromaframe.npz"'})
            elif parsed.path == "/plotly.js":
                self.send_bytes(self.server.plotly, "text/javascript")
            else:
                name = "index.html" if parsed.path == "/" else parsed.path.lstrip("/")
                if name not in {"index.html", "styles.css", "app.js", "sync.js", "plot.js"}:
                    self.json({"error": "Not found"}, 404)
                    return
                kind = "text/javascript" if name.endswith(".js") else mimetypes.guess_type(name)[0]
                self.send_bytes((self.server.web / name).read_bytes(), kind or "text/plain")
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            self.json({"error": str(exc)}, 400)

    def media(self, path):
        with path.open("rb") as file:
            size = path.stat().st_size
            try:
                start, end, partial = byte_range(self.headers.get("Range"), size)
            except ValueError:
                self.send_bytes(b"", status=416, extra={"Content-Range": f"bytes */{size}"})
                return
            self.send_response(206 if partial else 200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(end - start + 1))
            self.send_header("Cache-Control", "private, no-store")
            if partial:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            if self.command == "HEAD":
                return
            file.seek(start)
            remaining = end - start + 1
            while remaining:
                block = file.read(min(1024 * 1024, remaining))
                if not block:
                    break
                self.wfile.write(block)
                remaining -= len(block)

    def do_POST(self):
        try:
            if not self.authorized() or not secrets.compare_digest(
                    self.headers.get("X-ChromaFrame-Token", ""), self.server.token):
                self.json({"error": "Unauthorized request"}, 403)
                return
            path = urlsplit(self.path).path
            if path == "/api/session":
                self.body()
                self.json({"id": self.server.jobs.new().id})
                return
            parts = path.strip("/").split("/")
            if len(parts) != 4 or parts[:2] != ["api", "session"]:
                raise ValueError("Unknown operation.")
            session = self.server.jobs.get(parts[2])
            action = parts[3]
            if action == "upload":
                self.upload(session)
                return
            data = self.body()
            if action == "cancel":
                session.cancel.set()
                session.progress("Cancelling")
                if session.status == "running":
                    session.status = "cancelling"
                else:
                    session.status = "cancelled"
                    partial = session.directory / "upload.partial"
                    partial.unlink(missing_ok=True)
            elif action == "metadata":
                self.server.jobs.fetch(session, str(data.get("url", "")))
            elif action == "load":
                cap = data.get("cap", 10000)
                targets(1, cap)  # Validate before accepting the job.
                source = session.directory / "upload.video" if data.get("uploaded") else data.get("path")
                if not source and not data.get("format"):
                    raise ValueError("Select a video file or enter its absolute path.")
                if source and not Path(source).is_absolute():
                    raise ValueError("Use an absolute local path.")
                self.server.jobs.load(session, source, cap, data.get("format"))
            else:
                raise ValueError("Unknown operation.")
            self.json({"accepted": True})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            self.json({"error": str(exc)}, 400)

    def upload(self, session):
        length = int(self.headers.get("Content-Length", "0"))
        offset = int(self.headers.get("X-Upload-Offset", "0"))
        total = int(self.headers.get("X-Upload-Total", "0"))
        if not 0 < length <= 8 * 1024 * 1024 or not 0 <= offset < total or offset + length > total:
            raise ValueError("Invalid upload chunk.")
        if session.cancel.is_set() or session.thread and session.thread.is_alive():
            raise ValueError("Upload cancelled or session busy.")
        if shutil.disk_usage(session.directory).free < length + 64 * 1024 * 1024:
            raise ValueError("Not enough temporary disk space. Use a local path instead.")
        destination = session.directory / "upload.partial"
        with session.lock:
            existing = destination.stat().st_size if destination.exists() else 0
            if offset != existing:
                raise ValueError("Upload chunk arrived out of order.")
            with destination.open("ab") as file:
                remaining = length
                while remaining:
                    if session.cancel.is_set() or session.retired:
                        raise ValueError("Upload cancelled.")
                    block = self.rfile.read(min(1024 * 1024, remaining))
                    if not block:
                        raise ValueError("Upload was interrupted.")
                    file.write(block)
                    remaining -= len(block)
            session.progress("Uploading local video", offset + length, total)
            if offset + length == total:
                destination.replace(session.directory / "upload.video")
        self.json({"received": offset + length})