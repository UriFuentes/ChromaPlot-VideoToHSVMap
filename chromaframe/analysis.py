"""Bounded seek-window extraction; actual PTS, not guessed frame numbers."""
import re
import numpy as np
from .colors import summarize_rgb
from .dependencies import executable
from .processes import run, Cancelled
from .sampling import targets, windows


def analyze(media, cap, cancel, publish, progress):
    times = targets(media["duration"], cap, media["frame_count"])
    width = min(160, media["width"])
    height = max(1, round(media["height"] * width / media["width"]))
    if height > 160:
        width = max(1, round(width * 160 / height))
        height = 160
    frame_bytes = width * height * 3
    previous = None
    index = 0
    completed = 0
    for group in windows(times):
        if cancel.is_set():
            raise Cancelled()
        # Compare against previous INPUT timestamp, selecting each threshold crossing.
        # One frame crossing several thresholds is deliberately emitted only once.
        absolute = [t + media["start"] for t in group]
        expression = "+".join(f"gte(t,{t:.9f})*if(isnan(prev_t),1,lt(prev_t,{t:.9f}))" for t in absolute)
        start = max(media["start"], absolute[0] - .25)
        length = min(media["start"] + media["duration"] - start, absolute[-1] - start + 1)
        progress("Extracting frames", completed, len(times))
        stamps = []

        def capture_stamp(line):
            match = re.search(r"\bn:\s*\d+\s+pts:\s*(-?\d+)\s+pts_time:([\d.eE+-]+)", line)
            if match:
                stamps.append(match.groups())

        raw, diagnostic = run([
            executable("ffmpeg"), "-hide_banner", "-nostdin", "-loglevel", "info", "-copyts",
            "-seek_timestamp", "1", "-ss", f"{start:.9f}", "-t", f"{length:.9f}",
            "-noautorotate", "-i", media["path"], "-map", f"0:{media['stream']}", "-an",
            "-vf", f"select='{expression}',scale={width}:{height}:flags=area,format=rgb24,showinfo",
            "-fps_mode", "passthrough", "-threads", "2", "-f", "rawvideo", "pipe:1"],
            cancel, timeout=180, on_stderr=capture_stamp, max_output=frame_bytes * (len(group) + 2))
        if len(raw) % frame_bytes or len(stamps) != len(raw) // frame_bytes:
            raise ValueError("Frame bytes and presentation timestamps did not match; video may be damaged.")
        progress("Calculating colors", completed, len(times))
        for position, (pts, timestamp) in enumerate(stamps):
            timestamp = max(0.0, float(timestamp) - media["start"])
            if previous is not None and timestamp <= previous + 1e-7:
                continue
            if index >= cap or timestamp > media["duration"] + .1:
                continue
            if cancel.is_set():
                raise Cancelled()
            rgb = np.frombuffer(raw[position * frame_bytes:(position + 1) * frame_bytes],
                                dtype=np.uint8).reshape(height, width, 3)
            sample = {"index": index, "target_timestamp_s": min(group, key=lambda t: abs(t - timestamp)),
                      "timestamp_s": timestamp, "source_pts": int(pts),
                      "source_time_base": media["time_base"], "source_frame_index": None,
                      **summarize_rgb(rgb)}
            publish(sample)
            previous = timestamp
            index += 1
        completed += len(group)
        progress("Extracting frames", completed, len(times))
    if not index:
        raise ValueError("No sampled frames could be decoded. The video may be damaged or too short.")