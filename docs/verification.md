# Verification

## Recorded automated validation — September 18, 2026

- Windows x64, isolated CPython 3.13.7 runtime, dependencies in `requirements-lock.txt`.
- FFmpeg/ffprobe 9.0.1 essentials build, supplied through executable overrides.
- 26 Python tests passed with generated-media tests enabled (3.743 seconds).
- 13 JavaScript synchronization assertions passed using VS Code's bundled Node runtime.
- HTTP tests exercise a real loopback server, authentication, static assets, upload sequencing, and media ranges.
- Media tests cover complete job/export, CFR colors, VFR, nonzero timestamps, subsecond input, and silent player preparation.
- Live YouTube downloading, visual browser playback/WebGL, cross-platform behavior, and large-video performance have **not** been manually verified.

The ignored `.validation` directory contains the local validation runtime/tool downloads and logs; it is not application source or a bundled dependency.

Run from the repository root with Python 3.11+ and the package installed:

```powershell
python -m unittest discover -s tests -v
node tests/web/sync.test.mjs
```

Node is optional and only needed for the browser-logic test script. No npm packages are required.

Opt into generated-media integration tests with FFmpeg/ffprobe on PATH:

```powershell
$env:CHROMAFRAME_MEDIA_TESTS = '1'
python -m unittest discover -s tests -v
```

Fixtures are generated in a temporary directory and removed automatically. Tests cover CFR color sections, subsecond video, VFR, and nonzero timestamp offsets. Do not commit generated/downloaded media.

## Manual release checks

- Start with `python -m chromaframe`; verify authenticated loopback startup.
- Choose a local file; repeat with an absolute path containing spaces/non-ASCII characters.
- Confirm player seeking, source colors, aggregate values, and sample cap.
- Scrub rapidly; switch modes; seek backward in progressive mode; verify future samples stay gray.
- Move range handles; verify neither playback position nor aggregate changes.
- Load another video during upload, conversion, and analysis; no old result should appear.
- Cancel each long-running phase and inspect for remaining child processes.
- Try corrupt, empty, audio-only, HDR, and missing files; errors must appear in-app.
- Fetch a short public YouTube video's metadata, choose two different offered qualities in separate sessions, and verify the resulting player media has no audio.
- Try unavailable YouTube video, expired format, disconnected network, and missing yt-dlp.
- Quit with Ctrl+C; check removal of the printed temporary directory and preservation of original media.
- Test current Edge/Chrome on Windows; test Firefox/macOS/Linux before claiming verified support there.
- Test 10,000 points: target <150 ms seek-highlight latency, <=10 plot updates/second, no playback interruptions. Record hardware and measured results; these are targets, not established benchmarks.
- Test keyboard navigation, small viewport, browser zoom, and WebGL failure.

No automated test downloads YouTube media. Network checks are manual and require a public video the user has permission to download.