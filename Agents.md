# USB Camera Acquisition — Agent Spec

## Project Overview

Project for hands-on mastering of USB video camera usage on Linux via V4L2.

Primary goal (current stage): build a minimal Python FastAPI + WebRTC application
that captures video from the **HD USB Camera** over the local network and streams
it to a browser client.

Target device (stage under development):

- Name: `HD USB Camera: HD USB Camera` (interface descriptor string)
- Bus: `usb-0000:00:14.0-2`
- Device nodes: `/dev/video2`, `/dev/video3`, `/dev/media1`
- Subsystem: `usb`
- Class: camera (UVC)

## Environment & Tooling Decisions

- Python: managed by `uv` (>= 0.7), virtual environment at `.venv/`.
- Package and version control: `pyproject.toml` + committed `uv.lock`; no plain
  `requirements.txt` as source of truth.
- Run commands via `uv run ...` (auto-uses `.venv`).
- Docker: optional reproducible alternative (`Dockerfile` + `docker-compose.yml`),
  camera passed through with `--device /dev/video2`.
- `README.md` is user-facing documentation (Russian); `Agents.md` is agent-facing
  (English).

## Raw `v4l2-ctl --list-devices` Output

Command: `v4l2-ctl --list-devices`

```text
Synaptics RMI4 Touch Sensor (rmi4:rmi4-00.fn54):
	/dev/v4l-touch0

HD USB Camera: HD USB Camera (usb-0000:00:14.0-2):
	/dev/video2
	/dev/video3
	/dev/media1

Integrated Camera: Integrated C (usb-0000:00:14.0-8):
	/dev/video0
	/dev/video1
	/dev/media0
```

Additional topology lookups (informational):

```bash
v4l2-ctl --list-devices
ls -l /dev/v4l/by-id/
ls -l /dev/v4l/by-path/
```

```text
/dev/v4l/by-id:
usb-HD_USB_Camera_HD_USB_Camera-video-index0
usb-HD_USB_Camera_HD_USB_Camera-video-index1
usb-SunplusIT_Inc_Integrated_Camera-video-index0
usb-SunplusIT_Inc_Integrated_Camera-video-index1

/dev/v4l/by-path:
pci-0000:00:14.0-usb-0:2:1.0-video-index0
pci-0000:00:14.0-usb-0:2:1.0-video-index1
pci-0000:00:14.0-usb-0:8:1.0-video-index0
pci-0000:00:14.0-usb-0:8:1.0-video-index1
```

## Wiki Notes

- `v4l2-ctl --list-devices` prints human-readable device names grouped by card.
- Each group may expose multiple `/dev/videoN` capture nodes and a media controller
  node `/dev/mediaN`.
- The interesting camera for the current stage is the one whose bus info contains
  `usb-0000:00:14.0-2` (HD USB Camera).
- Capture is performed through the video node `/dev/video2` (primary capture index).

## Stage Plan

- [x] Stage 0 — this spec (Agents.md, raw output, wiki notes)
- [x] Stage 1 — device detection and identification
- [x] Stage 2 — required libraries installation (initial pip pass)
- [x] Stage 3 — camera capture (OpenCV / VideoCapture on `/dev/video2`)
- [x] Stage 4 — FastAPI server (`/health`, lifespan capture)
- [x] Stage 5 — WebRTC signaling with aiortc (`/ws`, OpenCV video track)
- [x] Stage 6 — migrate project to uv (pyproject.toml, uv.lock, .venv, .gitignore)
- [x] Stage 7 — WebRTC ICE serialization + browser frontend + end-to-end test
- [x] Stage 8 — Docker packaging (Dockerfile, docker-compose.yml)
- [x] Stage 9 — README.md for the user (Russian): description, quick start
- [x] Stage 10 — final verification, commit and push
- [x] Stage 11 — USB hot-unplug robustness (read timeout, auto-reconnect, by-id)
- [x] Stage 12 — pytest tests (fake VideoCapture, no hardware required)
- [x] Stage 13 — Docker device mapping fix (`CAMERA_HOST_DEVICE`, `docker_up.sh` in root)

All planned stages are complete. Only external verification remains: running the
Docker container with the physical camera (requires sudo on the host).

## Final Verification (Stage 10)

- `uv sync --frozen` — lock file consistent, environment up to date.
- `GET /health` -> `{"status": "ok"}`.
- `GET /` serves `static/index.html` (WebRTC browser client).
- `scripts/e2e_test.py` via WebSocket signaling: 10 frames 640x480 yuv420p
  received, result `E2E OK`.
- Docker build/run not executed locally (docker socket permission); files follow
  official uv image usage and are documented in README.md.

## Stage 1 — Device Detection and Identification (DONE)

Target device: `HD USB Camera: HD USB Camera` — bus `usb-0000:00:14.0-2`.

Commands executed:

```bash
v4l2-ctl -d /dev/video2 -D        # driver info (uvcvideo)
v4l2-ctl -d /dev/video2 --all    # full device info (driver/media/interface/caps)
v4l2-ctl -d /dev/video2 -l       # user controls list
```

Findings:

- Driver: `uvcvideo`
- Card type / model / entity name: `HD USB Camera: HD USB Camera`
- Bus info: `usb-0000:00:14.0-2`
- Interface: V4L Video (UVC), interface id `0x03000002`
- Video input: Camera 1: ok
- Default format: MJPG, 640x480, Full range, sRGB, Rec. 709
- Crop default: 640x480
- User controls: brightness, contrast, saturation, hue, white_balance_*, gamma, gain, power_line_frequency, sharpness, backlight_compensation
- Camera controls: auto_exposure, exposure_time_absolute, exposure_dynamic_framerate

## Implementation Notes

- `camera.py` — `CameraCapture` wrapper around `cv2.VideoCapture("/dev/video2")`.
- `main.py` — FastAPI app, lifespan opens camera once, `/health`, `/ws`.
- `webrtc.py` — `OpenCVVideoTrack` (BGR ndarray -> `av.VideoFrame` yuv420p) and
  WebSocket signaling: server creates offer, client answers, ICE candidates are
  exchanged.
- aiortc helpers `aiortc.sdp.candidate_from_sdp` / `candidate_to_sdp` must be used
  because `RTCIceCandidate` is not JSON-serializable as-is.
- Server must emit ICE candidates to the browser and parse browser candidates.

## References

- `v4l2-ctl --list-devices`
- `v4l2-ctl --list-formats-ext -d /dev/video2`
- `v4l2-ctl --all -d /dev/video2`
- uv docs: https://docs.astral.sh/uv/
- aiortc docs: https://aiortc.readthedocs.io/

## Troubleshooting (learned during Stage 7)

- aiortc does **not** emit an `icecandidate` event; it embeds gathered ICE
  candidates into the SDP inside `setLocalDescription()`. Always send
  `pc.localDescription.sdp` (after `setLocalDescription`) to the peer, not the
  SDP returned by `createOffer()` / `createAnswer()` (pre-gather, no candidates).
- Browsers use trickle ICE: they send candidates over the WebSocket, so the server
  must keep parsing `{"type": "candidate", "candidate": {...}}` messages.
- pyOpenSSL >= 26 breaks the aiortc DTLS handshake (tested with 26.5.1:
  `DTLS handling timeout`, ICE completes but connection stays `connecting`).
  Fix: pin `pyopenssl<26` (25.3.0 works) in `pyproject.toml`.
- E2E verification without a browser: `scripts/e2e_test.py` emulates the browser
  with a second aiortc peer (receives 640x480 yuv420p frames over WebRTC).

## Stage 8 — Docker Packaging (DONE)

- `Dockerfile`: based on `ghcr.io/astral-sh/uv:python3.10-bookworm-slim`,
  `uv sync --frozen --no-dev`, runs uvicorn on `0.0.0.0:8000`.
- `docker-compose.yml`: maps port 8000, passes `/dev/video2` into the container,
  sets `CAMERA_DEVICE=/dev/video2`.
- `camera.py` reads `CAMERA_DEVICE` env var (default `/dev/video2`).
- `.dockerignore` excludes `.venv`, caches, git and scripts.
- NOTE: local Docker build/run could not be verified in this environment
  (docker socket requires sudo password); configuration follows official uv image
  usage. User must be in the `docker` group or use `sudo docker`.

## Stage 11 — USB Hot-Unplug Robustness (bugfix)

Bug report: brief physical USB disconnect (including contact bounce) hangs the
application: `cv2.VideoCapture.read()` can block for a long time or return
`False`; the WebRTC sender then waits forever or its task dies, and the stream
never recovers after the camera is plugged back in.

Root causes:

- No read timeout around `VideoCapture.read()`.
- No automatic reopen of `/dev/video2` after a read failure.
- `OpenCVVideoTrack.recv()` propagates `RuntimeError`, killing the aiortc RTP
  sender loop permanently.

Fix plan:

- `camera.py`: lazy open, per-read timeout with a daemon worker thread, capture
  invalidation + delayed release (reaper), reopen with backoff (`reopen_interval`),
  custom exceptions `CameraNotAvailable` / `CameraTimeout` / `CameraReadError`.
- `webrtc.py`: `OpenCVVideoTrack.recv()` catches `CameraError`, returns a
  "CAMERA OFFLINE" placeholder frame (640x480) and keeps the RTP loop alive, so
  the stream recovers automatically when the camera returns.
- Logging throttled to avoid log spam during contact bounce.
- Tests: `pytest` unit tests with a fake `VideoCapture` factory (no hardware):
  open/read failures, timeouts, backoff, reopen, placeholder and recovery,
  non-blocking event loop.

## Stage 11/12 — Hot-Unplug Fix and Tests (DONE)

Observed during the fix: after a physical replug the camera node changed
`/dev/video2` -> `/dev/video3` (by-id symlink updated automatically). Hardcoded
`/dev/video2` therefore cannot survive re-enumeration; the default is now the
by-id path, re-resolved on every open attempt:

```text
/dev/v4l/by-id/usb-HD_USB_Camera_HD_USB_Camera-video-index0
```

Implementation:

- `camera.py`:
  - lazy open (application starts without a camera);
  - `grab()` runs `cap.read()` in a daemon worker thread and waits at most
    `read_timeout` (default 2 s);
  - on timeout/failure the capture is invalidated; a reaper thread releases the
    capture once a blocked read returns;
  - reopen attempts are throttled by `reopen_interval` (default 1 s);
  - exceptions: `CameraNotAvailable`, `CameraTimeout`, `CameraReadError`;
  - `available` property.
- `webrtc.py`:
  - `OpenCVVideoTrack.recv()` catches `CameraError`, returns a 640x480
    "CAMERA OFFLINE" placeholder and keeps the aiortc RTP loop alive;
  - warnings are throttled (5 s) to avoid log spam during contact bounce.
- Tests: `uv run pytest -q` -> 14 passed, no hardware required.

Verification:

- Live camera now at `/dev/video3`; by-id resolution works, `scripts/e2e_test.py`
  receives 10 frames 640x480, `E2E OK`.
- Unit tests cover: lazy open, open failure, read failure/exception, timeout,
  delayed release after unblock, backoff, release semantics, device resolution
  (env / by-id / fallback), placeholder frame, recovery, non-blocking event loop.

Additional verification: with `CAMERA_DEVICE=/dev/video99` (no camera) the app
still starts, `/health` returns `{"status": "ok"}`, and `scripts/e2e_test.py`
receives 10 placeholder frames (640x480) over WebRTC -> the stream does not hang.
`scripts/e2e_test.py` now accepts `WS_URL` env var for custom ports.

## Docker Device Mapping Fix (DONE)

Symptom: `sudo docker compose up --build` failed with
`error gathering device information while adding custom device "/dev/video2":
no such file or directory` after the camera re-enumerated to another node.

Fix:

- `docker-compose.yml`: host device is now
  `${CAMERA_HOST_DEVICE:-/dev/video2}`, always mapped to `/dev/video2` inside
  the container; `CAMERA_DEVICE=/dev/video2` stays fixed in the container env.
- `docker_up.sh`: resolves the by-id symlink
  (`...-video-index0`) to the current `/dev/videoN` and runs
  `docker compose "$@"`; exits with a hint if the node is missing.
- Verified with `docker compose config` (source `/dev/video3` -> target
  `/dev/video2`) and a fake `docker` binary. Actual container run requires sudo,
  which is not available non-interactively in this session.
- Note: the container device mapping is fixed at start; after camera
  re-enumeration restart the container
  (`sudo ./scripts/docker_up.sh up -d --build`).
