"""Silent browser-compatible playback, independent of analysis source."""
from .dependencies import executable
from .processes import run


def prepare(media, directory, cancel, progress):
    destination = directory / "playback.mp4"
    # Normalize the player's zero to the source video stream's start. Always
    # produce a silent asset; originals (including audio) remain untouched.
    args = [executable("ffmpeg"), "-hide_banner", "-nostdin", "-y", "-v", "error",
            "-ss", str(media["start"]), "-seek_timestamp", "1", "-i", media["path"],
            "-map", f"0:{media['stream']}", "-an", "-sn", "-dn"]
    if media["codec"] == "h264" and media.get("pixel_format") == "yuv420p" and abs(media["start"]) < .001:
        args += ["-c:v", "copy"]
    else:
        args += ["-vf", "setpts=PTS-STARTPTS,scale=trunc(iw/2)*2:trunc(ih/2)*2",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                 "-fps_mode", "vfr", "-threads", "2"]

    def line(text):
        if text.startswith("out_time_us="):
            try:
                progress("Preparing playable video", int(text.split("=", 1)[1]) / 1e6, media["duration"])
            except ValueError:
                pass

    progress("Preparing playable video", 0, media["duration"])
    run(args + ["-movflags", "+faststart", "-progress", "pipe:1", str(destination)],
        cancel, timeout=14400, on_line=line)
    return destination