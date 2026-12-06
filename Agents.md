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

- [x] Stage 0 — this spec (Agents.md, raw output, wiki notes) — DONE
- [ ] Stage 1 — device detection and identification
- [ ] Stage 2 — required libraries installation
- [ ] Stage 3 — camera capture (OpenCV / VideoCapture on `/dev/video2`)
- [ ] Stage 4 — FastAPI server
- [ ] Stage 5 — WebRTC streaming with aiortc
- [ ] Stage 6 — run and final verification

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

## References

- `v4l2-ctl --list-devices`
- `v4l2-ctl --list-formats-ext -d /dev/video2`
- `v4l2-ctl --all -d /dev/video2`
