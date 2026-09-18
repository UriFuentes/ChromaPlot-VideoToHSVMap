"""Probe a real video stream, retaining its presentation timeline."""
import json
import math
from pathlib import Path
from .dependencies import executable
from .processes import run


def probe(path, cancel):
    path = Path(path).expanduser().resolve(strict=True)
    if not path.is_file():
        raise ValueError("Select an existing regular video file.")
    output, _ = run([executable("ffprobe"), "-v", "error", "-show_format", "-show_streams",
                     "-of", "json", str(path)], cancel)
    data = json.loads(output)
    streams = [s for s in data.get("streams", []) if s.get("codec_type") == "video"
               and not s.get("disposition", {}).get("attached_pic")]
    if not streams:
        raise ValueError("The selected file has no video stream.")
    stream = max(streams, key=lambda s: s.get("disposition", {}).get("default", 0))
    duration = float(stream.get("duration") or data.get("format", {}).get("duration") or 0)
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Could not determine a finite video duration; live/unindexed media is unsupported.")
    if stream.get("color_transfer") in ("smpte2084", "arib-std-b67"):
        raise ValueError("HDR video is not yet supported. Convert to SDR first for meaningful colors.")
    width, height = int(stream.get("width", 0)), int(stream.get("height", 0))
    if min(width, height) <= 0:
        raise ValueError("Video dimensions are invalid.")
    return {"path": str(path), "duration": duration,
            "start": float(stream.get("start_time") or 0), "stream": int(stream["index"]),
            "width": width, "height": height, "codec": stream.get("codec_name"),
            "pixel_format": stream.get("pix_fmt"),
            "time_base": stream.get("time_base"),
            "frame_count": int(stream["nb_frames"]) if str(stream.get("nb_frames", "")).isdigit() else None,
            "has_audio": any(s.get("codec_type") == "audio" for s in data.get("streams", []))}