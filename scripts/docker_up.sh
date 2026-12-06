#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

BY_ID="/dev/v4l/by-id/usb-HD_USB_Camera_HD_USB_Camera-video-index0"
HOST_DEVICE="${CAMERA_HOST_DEVICE:-}"

if [[ -z "$HOST_DEVICE" && -e "$BY_ID" ]]; then
  HOST_DEVICE="$(readlink -f "$BY_ID")"
fi

if [[ -z "$HOST_DEVICE" ]]; then
  HOST_DEVICE="/dev/video2"
fi

if [[ ! -e "$HOST_DEVICE" ]]; then
  echo "error: camera device not found: $HOST_DEVICE" >&2
  echo "hint: check 'v4l2-ctl --list-devices' or set CAMERA_HOST_DEVICE" >&2
  exit 1
fi

export CAMERA_HOST_DEVICE="$HOST_DEVICE"
echo "Host camera: $HOST_DEVICE -> container /dev/video2"
exec docker compose "$@"
