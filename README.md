# ChromaFrame

Explore a video's **color DNA**: each sampled moment becomes a colored point in an interactive 3D HSV plot, synchronized with silent video playback.

## Features

- Local video chooser or zero-copy absolute-path loading.
- YouTube metadata, available SDR video-only quality choices, and recommended quality selection through yt-dlp.
- Integrated player with playback, seeking, and native timeline controls.
- Full plot, playback-window highlighting, and progressive formation modes.
- Range emphasis, active timestamp/HSV, circular-hue aggregate statistics.
- Background processing, progress, cancellation, in-app errors, and analysis export.
- No hosted backend or CDN; Python serves the UI only on loopback.

## Prerequisites

- Python **3.11+** with pip.
- FFmpeg and ffprobe from the same build, on PATH. A build with `libx264`, MP4 support, `select`, `scale`, and `showinfo` is needed.
- Optional: yt-dlp on PATH for YouTube. Follow yt-dlp's current YouTube setup requirements, including its required JavaScript runtime/support components.
- A current browser with HTML video and WebGL. Windows Edge/Chrome are the primary target; macOS/Linux code paths exist but need platform verification.

Tools are not bundled or automatically installed. The application displays missing executables in its diagnostics panel. Restart after changing PATH. Override detection with absolute executable paths:

```powershell
$env:CHROMAFRAME_FFMPEG = 'C:\Tools\ffmpeg\bin\ffmpeg.exe'
$env:CHROMAFRAME_FFPROBE = 'C:\Tools\ffmpeg\bin\ffprobe.exe'
$env:CHROMAFRAME_YT_DLP = 'C:\Tools\yt-dlp.exe'
$env:CHROMAFRAME_DENO = 'C:\Tools\deno.exe'
```

On Windows, ChromaFrame also discovers executables inside the current user's WinGet package directory, so a newly installed tool can work before the terminal's PATH is refreshed.

## Install and start

From the repository directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m chromaframe
```

On macOS/Linux use `.venv/bin/python` instead. Alternatively, after activating the environment, run `chromaframe`.

The browser opens automatically. `python -m chromaframe --no-browser` prints a launch URL; `--port 8765` selects a fixed port. Treat the launch URL as a password. Do not expose this development-style local server to a network. Press **Ctrl+C** in the terminal to stop it and clean temporary files.

## Workflow

1. Select a local video, or enter its absolute path to avoid copying large media. A filled path takes precedence over the file chooser.
2. Alternatively paste an HTTPS YouTube video URL, fetch metadata, and choose Automatic or an available resolution. Automatic prefers the highest resolution at or below 720p, then a compatible SDR format; if none is below 720p it selects the smallest larger resolution. Only video-only formats are eligible: audio is never downloaded.
3. Set the maximum sample count and load/download. Watch upload/download, probe, playback preparation, extraction, and color progress.
4. Playback becomes available after silent MP4 preparation; the plot fills as analysis proceeds.
5. Play or seek to inspect active samples. Switch visualization modes and move range handles.
6. Save completed analysis as `.npz`, or load another video without restarting.

Expired YouTube formats require fetching metadata again. Private/authenticated, DRM, live, and HDR media are not supported. Only download content you have permission to use.

## Sampling and colors

The maximum is a **cap**, not an FPS. Defaults: 10,000 samples, with a density ceiling of 10 targets/second. Targets span equal time bins across the full duration. Short videos produce fewer samples. One-sample videos use time zero. Repeated source timestamps are deduplicated, so actual count may be lower.

FFmpeg seeks through bounded windows rather than unconditionally decoding the entire source for sparse analysis. Accurate seeks still decode from earlier keyframes; dense sampling and playback conversion may decode most or all frames. Processing time depends on codec, keyframe spacing, dimensions, and conversion requirements.

Selected frames are downscaled to at most 160 pixels on the longest edge. Hue is a circular mean weighted by saturation×value; saturation/value use arithmetic means. Gray/ambiguous hue is labeled undefined. Aggregates use temporal coverage weights. Results intentionally differ from the old linear hue averaging, and are approximate sampled-color summaries—not colorimetric measurements.

## Synchronization controls

- **Full:** all analyzed points retain their colors; active point is outlined/enlarged.
- **Playback window:** the configured surrounding seconds or sample count is colored; other points remain gray.
- **Progressive:** only samples at or before current playback time are colored. Backward seeking rewinds formation; forward seeking reveals the available prefix. Future samples never receive an early active highlight.
- **Range:** adds emphasis only; does not seek, loop, filter analysis, or change aggregate statistics.

Synchronization uses actual presentation timestamps and binary search, not estimated frame ordinals. Before analysis reaches the player position, the UI says no sample is available. Native player controls support keyboard seeking; Space outside form controls toggles playback. Range handles are keyboard accessible.

## Temporary data and export

Original local files are never modified or deleted. ChromaFrame creates a per-launch temporary directory, printed on startup, for uploads, downloads, silent playback proxies, and analysis. Loading another video retires the previous session and removes owned files when work stops. Ctrl+C cleans the launch directory. A forced process kill or Windows file lock can leave temporary artifacts; remove the printed directory only after the application has stopped.

Completed export contains timestamps, HSV, RGB, and version metadata in numeric-only `.npz` form. Load with `numpy.load(path, allow_pickle=False)`. Persistent cross-session caching and in-app `.npz` reopening are not implemented yet.

## Legacy CLI

```powershell
python .\3d_plot.py 'C:\Videos\movie.mp4' --max-samples 10000
python .\3d_plot.py load 'C:\Analysis\movie.npy'
```

The compatibility CLI saves `.npy` HSV arrays and displays a standalone plot. Legacy `.npy` has no timestamps and cannot synchronize playback. Running the script without arguments starts the application.

## Tests and limitations

```powershell
python -m unittest discover -s tests -v
node tests/web/sync.test.mjs
```

Node is optional for testing only. See `docs/verification.md` for generated-media integration tests and manual acceptance checks, and `docs/architecture.md` for component contracts and current limitations.

No native installer, persistent cache, HDR tone mapping, authentication-cookie import, or hard-crash cleanup service is included. Silent MP4 preparation may consume substantial time and disk space. Browser playback, very large plots, and YouTube behavior need validation on the user's tool/browser versions.

## Acknowledgements

Inspired by Ahoy's *When Video Games were Brown*. MIT licensed; see `LICENSE`.