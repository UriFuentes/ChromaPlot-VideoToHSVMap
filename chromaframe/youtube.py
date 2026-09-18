"""Strict YouTube URL validation and video-only format selection."""
import json
import math
import re
from urllib.parse import urlparse, parse_qs
from .dependencies import executable
from .processes import run


def canonical_url(value):
    parsed = urlparse(value.strip())
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.port:
        raise ValueError("Enter an HTTPS YouTube video URL.")
    host = (parsed.hostname or "").lower()
    parts = parsed.path.strip("/").split("/")
    if host == "youtu.be":
        identifier = parts[0]
    elif host in ("youtube.com", "www.youtube.com", "m.youtube.com"):
        identifier = (parse_qs(parsed.query).get("v", [""])[0] if parsed.path == "/watch"
                      else parts[1] if len(parts) == 2 and parts[0] in ("shorts", "embed", "live") else "")
    else:
        identifier = ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", identifier):
        raise ValueError("Enter a single YouTube video URL, not a playlist or another website.")
    return "https://www.youtube.com/watch?v=" + identifier


def number(value, default=0):
    try:
        value = float(value)
        return value if math.isfinite(value) else default
    except (ValueError, TypeError):
        return default


def normalize_metadata(data):
    if not isinstance(data, dict) or data.get("_type", "video") != "video":
        raise ValueError("Metadata does not describe a single video.")
    duration = number(data.get("duration"))
    if data.get("is_live") or duration <= 0:
        raise ValueError("Live streams and videos without a finite duration are not supported.")
    formats = []
    for item in data.get("formats") or []:
        if not isinstance(item, dict):
            continue
        width, height = number(item.get("width")), number(item.get("height"))
        identifier = str(item.get("format_id", ""))
        if (not item.get("vcodec") or item["vcodec"] == "none" or item.get("acodec") != "none"
                or item.get("has_drm") or min(width, height) <= 0
                or not re.fullmatch(r"[\w.-]+", identifier)
                or item.get("dynamic_range") not in (None, "SDR")):
            continue
        formats.append({"id": identifier, "width": int(width), "height": int(height),
                        "resolution": int(min(width, height)), "fps": number(item.get("fps")),
                        "codec": item["vcodec"], "ext": item.get("ext", "unknown"),
                        "size": number(item.get("filesize") or item.get("filesize_approx")),
                        "bitrate": number(item.get("tbr"))})
    if not formats:
        raise ValueError("No usable SDR video-only formats are available. Audio will not be downloaded.")
    choices = []
    for resolution in sorted({f["resolution"] for f in formats}):
        choices.append(max((f for f in formats if f["resolution"] == resolution), key=lambda f: (
            f["codec"].startswith(("avc", "h264")) and f["ext"] == "mp4",
            f["fps"] <= 30, f["bitrate"], f["id"])))
    below = [f for f in choices if f["resolution"] <= 720]
    recommended = (below[-1] if below else choices[0])["id"]
    return {"title": str(data.get("title") or "YouTube video"), "duration": duration,
            "choices": choices, "recommended": recommended}


def metadata(url, cancel):
    url = canonical_url(url)
    output, _ = run([executable("yt-dlp"), "--ignore-config", "--no-playlist", "--skip-download",
                     "--dump-single-json", "--socket-timeout", "15", "--retries", "2", "--", url],
                    cancel, timeout=120)
    try:
        result = normalize_metadata(json.loads(output))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError("yt-dlp returned malformed metadata.") from exc
    result["url"] = url
    return result


def download(info, format_id, directory, cancel, progress):
    if format_id == "auto":
        format_id = info["recommended"]
    if format_id not in {f["id"] for f in info["choices"]}:
        raise ValueError("That quality is no longer available. Fetch metadata again.")

    def on_line(line):
        if line.startswith("CF:"):
            try:
                event = json.loads(line[3:])
                progress(number(event.get("downloaded_bytes")),
                         number(event.get("total_bytes") or event.get("total_bytes_estimate")))
            except (ValueError, TypeError):
                pass

    run([executable("yt-dlp"), "--ignore-config", "--no-playlist", "--no-colors", "--newline",
         "--ffmpeg-location", executable("ffmpeg"),
         "--progress", "--progress-template", "download:CF:%(progress)j", "--socket-timeout", "15",
         "--retries", "2", "--fragment-retries", "2", "-f", format_id,
         "-o", str(directory / "download.%(ext)s"), "--", info["url"]],
        cancel, timeout=7200, on_line=on_line)
    files = [p for p in directory.glob("download.*") if p.suffix not in (".part", ".ytdl", ".temp")]
    if len(files) != 1:
        raise ValueError("Download did not produce a complete video. Fetch metadata and retry.")
    return files[0]