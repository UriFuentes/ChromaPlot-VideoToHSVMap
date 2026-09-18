"""One current generation; old sessions cannot publish into a new one."""
from dataclasses import dataclass, field
from pathlib import Path
import shutil
import tempfile
import threading
import uuid
from . import youtube
from .analysis import analyze
from .colors import aggregate
from .playback import prepare
from .probe import probe
from .processes import Cancelled, safe_diagnostic
from .storage import save


@dataclass
class Session:
    id: str
    directory: Path
    cancel: threading.Event = field(default_factory=threading.Event)
    lock: threading.RLock = field(default_factory=threading.RLock)
    thread: threading.Thread | None = None
    status: str = "idle"
    phase: str = "Select a video"
    completed: float = 0
    total: float = 0
    error: str = ""
    title: str = ""
    metadata: dict | None = None
    media: dict | None = None
    playback: Path | None = None
    samples: list = field(default_factory=list)
    stats: dict | None = None
    retired: bool = False

    def progress(self, phase, completed=0, total=0):
        with self.lock:
            self.phase, self.completed, self.total = phase, completed, total

    def snapshot(self, after=0):
        with self.lock:
            return {"id": self.id, "status": self.status, "phase": self.phase,
                    "completed": self.completed, "total": self.total, "error": self.error,
                    "title": self.title, "metadata": self.metadata,
                    "duration": self.media["duration"] if self.media else None,
                    "playback": bool(self.playback), "samples": self.samples[after:after + 500],
                    "sample_count": len(self.samples), "aggregate": self.stats}


class Jobs:
    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="chromaframe-"))
        self.sessions = {}
        self.retired_sessions = []
        self.lock = threading.RLock()
        self.current = None

    def new(self):
        with self.lock:
            self.retired_sessions = [s for s in self.retired_sessions if s.thread and s.thread.is_alive()]
            if self.current:
                self.retire(self.sessions[self.current])
            identifier = uuid.uuid4().hex
            directory = self.root / identifier
            directory.mkdir()
            session = Session(identifier, directory)
            self.sessions[identifier] = session
            self.current = identifier
            return session

    def get(self, identifier):
        with self.lock:
            session = self.sessions.get(identifier)
            if not session or session.retired:
                raise ValueError("This video session has expired. Load the video again.")
            return session

    def retire(self, session):
        session.retired = True
        session.cancel.set()
        if not session.thread or not session.thread.is_alive():
            shutil.rmtree(session.directory, ignore_errors=True)
        self.sessions.pop(session.id, None)
        if session.thread and session.thread.is_alive():
            self.retired_sessions.append(session)

    def start(self, session, operation):
        with session.lock:
            if session.thread and session.thread.is_alive():
                raise ValueError("An operation is already running. Cancel it first.")
            if session.retired:
                raise ValueError("Session has expired.")
            session.cancel.clear()
            session.status, session.error = "running", ""

        def worker():
            try:
                operation()
                if session.cancel.is_set():
                    raise Cancelled()
                with session.lock:
                    session.status = "ready" if session.media else "awaiting_quality"
                    session.phase = "Ready" if session.media else "Choose a quality"
            except Cancelled:
                with session.lock:
                    session.status, session.phase = "cancelled", "Cancelled"
            except Exception as exc:
                with session.lock:
                    session.status, session.phase = "failed", "Failed"
                    session.error = safe_diagnostic(str(exc))
            finally:
                if session.retired:
                    shutil.rmtree(session.directory, ignore_errors=True)
                elif session.status in ("cancelled", "failed"):
                    # Only this generated directory is owned. Never touch source paths.
                    for path in session.directory.iterdir():
                        if path != session.playback:
                            try:
                                if path.is_file():
                                    path.unlink()
                            except OSError:
                                pass

        session.thread = threading.Thread(target=worker, name=f"video-{session.id[:8]}", daemon=True)
        session.thread.start()

    def fetch(self, session, url):
        def operation():
            session.progress("Retrieving YouTube metadata")
            result = youtube.metadata(url, session.cancel)
            with session.lock:
                session.metadata, session.title = result, result["title"]
        self.start(session, operation)

    def load(self, session, path, cap, format_id=None):
        def operation():
            source = path
            if format_id is not None:
                if not session.metadata:
                    raise ValueError("Fetch YouTube metadata first.")
                session.progress("Downloading")
                source = youtube.download(session.metadata, format_id, session.directory, session.cancel,
                                          lambda done, total: session.progress("Downloading", done, total))
            session.progress("Probing video")
            media = probe(source, session.cancel)
            if format_id is not None and media["has_audio"]:
                raise ValueError("Unexpected audio in the downloaded format; refusing this download.")
            with session.lock:
                session.media = media
                session.title = session.title or Path(source).name
            playback = prepare(media, session.directory, session.cancel, session.progress)
            with session.lock:
                session.playback = playback

            def publish(sample):
                with session.lock:
                    session.samples.append(sample)
            analyze(media, cap, session.cancel, publish, session.progress)
            session.progress("Preparing plot")
            with session.lock:
                session.stats = aggregate(session.samples, media["duration"])
            save(session.directory, media, session.samples)
        self.start(session, operation)

    def close(self):
        with self.lock:
            sessions = list(self.sessions.values()) + self.retired_sessions
            for session in sessions:
                session.cancel.set()
        for session in sessions:
            if session.thread:
                session.thread.join(timeout=12)
        if not any(s.thread and s.thread.is_alive() for s in sessions):
            shutil.rmtree(self.root, ignore_errors=True)