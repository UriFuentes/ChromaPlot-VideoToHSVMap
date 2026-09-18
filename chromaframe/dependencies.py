"""External executable discovery. Nothing is installed automatically."""
import os
from pathlib import Path
import shutil
import subprocess


def _winget_executable(name):
    """Find current-user WinGet packages before a new terminal refreshes PATH."""
    root = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    if not root.is_dir():
        return None
    filename = name + (".exe" if os.name == "nt" and not name.endswith(".exe") else "")
    matches = sorted(root.glob(f"**/{filename}"), key=lambda path: len(path.parts))
    return str(matches[0]) if matches else None


def executable(name):
    override = os.environ.get("CHROMAFRAME_" + name.upper().replace("-", "_"))
    path = shutil.which(override or name)
    if not path and not override:
        path = _winget_executable(name)
    if not path:
        raise ValueError(f"Missing {name}. Install it and add its executable directory to PATH, "
                         f"or set CHROMAFRAME_{name.upper().replace('-', '_')}.")
    directory = str(Path(path).parent)
    entries = os.environ.get("PATH", "").split(os.pathsep)
    if directory.casefold() not in {entry.casefold() for entry in entries}:
        os.environ["PATH"] = directory + os.pathsep + os.environ.get("PATH", "")
    return path


def capabilities():
    result = {}
    for name in ("ffmpeg", "ffprobe", "yt-dlp", "deno"):
        try:
            path = executable(name)
            output = subprocess.run([path, "--version" if name in ("yt-dlp", "deno") else "-version"],
                                    capture_output=True, timeout=8, text=True,
                                    encoding="utf-8", errors="replace", check=True)
            result[name] = {"available": True, "path": path,
                            "version": output.stdout.splitlines()[0]}
        except (ValueError, OSError, subprocess.SubprocessError, IndexError) as exc:
            result[name] = {"available": False, "error": str(exc)}
    return result