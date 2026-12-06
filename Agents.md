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

## Wiki Notes

- `v4l2-ctl --list-devices` prints human-readable device names grouped by card.
- Each group may expose multiple `/dev/videoN` capture nodes and a media controller
  node `/dev/mediaN`.
- The interesting camera for the current stage is the one whose bus info contains
  `usb-0000:00:14.0-2` (HD USB Camera).
- Capture is performed through the video node `/dev/video2` (primary capture index).

## Stage Plan

- [ ] Stage 0 — this spec (Agents.md, raw output, wiki notes) — DONE
- [ ] Stage 1 — device detection and identification
- [ ] Stage 2 — required libraries installation
- [ ] Stage 3 — camera capture (OpenCV / VideoCapture on `/dev/video2`)
- [ ] Stage 4 — FastAPI server
- [ ] Stage 5 — WebRTC streaming with aiortc
- [ ] Stage 6 — run and final verification
