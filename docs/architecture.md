# Architecture

Python owns source acquisition, subprocesses, bounded extraction, color calculation, and temporary files. A same-origin browser interface owns playback and plot synchronization. No hosted service, Node runtime, UI framework, or CDN is needed at runtime.

## Modules

- `dependencies`: environment/PATH resolution and bounded version checks.
- `processes`: argument-vector subprocesses, concurrent pipe draining, cancellation and timeouts.
- `youtube`: canonical single-video URLs, metadata normalization, SDR video-only format selection.
- `probe`: video stream selection, duration, dimensions, stream timeline, HDR rejection.
- `sampling` / `analysis`: capped targets, seek windows, actual frame timestamps, RGB extraction.
- `colors`: circular saturation/value-weighted hue and temporal aggregate weighting.
- `playback`: silent H.264 MP4 remux/transcode.
- `storage`: numeric-only compressed analysis export and legacy array validation.
- `jobs`: per-session workers, status snapshots, cancellation and owned-directory cleanup.
- `server`: loopback authentication, constrained static/API routing, chunked upload, media ranges.
- `web/sync.js`: binary-search nearest/window/progressive selection.
- `web/plot.js`: persistent traces and latest-update-wins scheduling.
- `web/app.js`: source workflow, polling, generation checks, player events and controls.

## Timing and sampling

Targets are equal-duration bin midpoints, capped by the requested maximum, 10 targets/second, and trustworthy frame count. A single target uses time zero so one-frame clips remain analyzable. Actual selected PTS are normalized by source stream start; source frame ordinals are not guessed. Nearby targets are batched into <=10-second seek windows. The first decoded frame crossing each target is selected and duplicate timestamps are removed.

Only selected frames cross the process boundary, scaled to <=160 pixels on their longest edge. Accurate seeks can still decode from an earlier keyframe. Dense targets and playback conversion can require full decoding. Final targets beyond the last presentation timestamp may be absent rather than fabricated.

Hue is the circular mean with saturation×value weights. Neutral/ambiguous hue is explicitly undefined. Completed-video aggregates use temporal coverage weights; the displayed color is reconstructed from representative HSV, not an exact original pixel.

## Lifecycle and safety

One current browser session uses a random ID; loading another retires and cancels the old session. Results belong to their session and the browser independently checks its generation. Original paths are never deletion targets. Only directories created beneath this launch's temporary root are removed. Windows uses `taskkill /T /F`; POSIX uses a separate process group. Windows Job Objects and hard-crash recovery remain follow-up hardening, not implemented guarantees.

The server binds 127.0.0.1 only, checks Host/Origin, establishes an HttpOnly SameSite cookie using a secret launch URL, and requires a mutation token. Static files and media are allowlisted/registry-based. It is not suitable for public deployment. Treat the printed launch URL as a password.

## API

- GET `/api/capabilities`: tools and mutation token.
- POST `/api/session`: retire previous session and create another.
- GET `/api/session/{id}?after=N`: bounded sample batch and status snapshot.
- POST `/api/session/{id}/metadata`: YouTube metadata request.
- POST `/api/session/{id}/upload`: <=8 MiB chunk, offset/total headers.
- POST `/api/session/{id}/load`: local path/upload or validated format, plus cap.
- POST `/api/session/{id}/cancel`: stop scheduling/work.
- GET/HEAD `/media/{id}`: silent MP4, single HTTP byte ranges.
- GET `/export/{id}`: completed numeric `.npz` result.

## Deliberate first-release limitations

No persistent cache, installer, authentication-cookie import, live streams, HDR tone mapping, manual codec selection, automatic dependency installation, or automatic format-refresh retry. Refresh metadata explicitly when a format expires. Playback conversion precedes analysis; playback becomes available while analysis proceeds. Browser callbacks use actual media time but proxy timestamp correctness still requires the generated-media and manual browser checks on supported builds.