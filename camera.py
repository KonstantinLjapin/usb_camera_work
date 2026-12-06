import logging
import os
import threading
import time
from typing import Callable, Optional, Tuple

import cv2
import numpy as np

logger = logging.getLogger(__name__)

CAMERA_BY_ID = (
    "/dev/v4l/by-id/usb-HD_USB_Camera_HD_USB_Camera-video-index0"
)
FALLBACK_DEVICE = "/dev/video2"

CaptureFactory = Callable[[str], "cv2.VideoCapture"]


def resolve_device() -> str:
    """Return a stable path for the HD USB Camera.

    Priority: CAMERA_DEVICE env var, udev by-id symlink (stable across
    re-enumeration), then the legacy /dev/video2 fallback.
    """
    env_device = os.environ.get("CAMERA_DEVICE")
    if env_device:
        return env_device
    if os.path.exists(CAMERA_BY_ID):
        return CAMERA_BY_ID
    return FALLBACK_DEVICE


class CameraError(Exception):
    """Base class for camera errors."""


class CameraNotAvailable(CameraError):
    """The camera device cannot be opened (disconnected or busy)."""


class CameraTimeout(CameraError):
    """Reading a frame from the camera took too long."""


class CameraReadError(CameraError):
    """The camera returned an invalid frame."""


class CameraCapture:
    """Thread-safe V4L2 capture with read timeouts and auto-reconnect.

    The device is opened lazily on the first grab and reopened automatically
    after failures, which makes the application survive brief USB disconnects
    and contact bounce. The device path is re-resolved on every open attempt,
    so re-enumeration to a different /dev/videoN is handled as well.
    """

    def __init__(
        self,
        device: Optional[str] = None,
        read_timeout: float = 2.0,
        reopen_interval: float = 1.0,
        capture_factory: CaptureFactory = cv2.VideoCapture,
    ) -> None:
        self._device = device
        self.read_timeout = read_timeout
        self.reopen_interval = reopen_interval
        self._capture_factory = capture_factory
        self._cap: Optional["cv2.VideoCapture"] = None
        self._capture_id = 0
        self._last_open_attempt = 0.0
        self._closed = False
        self._state_lock = threading.Lock()
        self._grab_lock = threading.Lock()

    @property
    def device(self) -> str:
        return self._device or resolve_device()

    @property
    def available(self) -> bool:
        with self._state_lock:
            return self._cap is not None

    def grab(self) -> np.ndarray:
        with self._grab_lock:
            cap, capture_id = self._ensure_capture()

            outcome: dict = {}
            done = threading.Event()

            def read_worker() -> None:
                try:
                    outcome["result"] = cap.read()
                except BaseException as exc:  # pragma: no cover - defensive
                    outcome["error"] = exc
                finally:
                    done.set()

            worker = threading.Thread(
                target=read_worker, name="camera-read", daemon=True
            )
            worker.start()

            if not done.wait(self.read_timeout):
                self._invalidate(capture_id)
                threading.Thread(
                    target=self._reap,
                    args=(worker, cap),
                    name="camera-reaper",
                    daemon=True,
                ).start()
                raise CameraTimeout(
                    f"Camera read timed out after {self.read_timeout} s"
                )

            if "error" in outcome:
                self._invalidate(capture_id)
                self._release_capture(cap)
                raise CameraReadError(
                    f"Camera read failed: {outcome['error']!r}"
                ) from outcome["error"]

            ret, frame = outcome["result"]
            if not ret or frame is None:
                self._invalidate(capture_id)
                self._release_capture(cap)
                raise CameraReadError("Camera returned no frame")

            return frame

    def release(self) -> None:
        with self._grab_lock:
            with self._state_lock:
                self._closed = True
                cap = self._cap
                self._cap = None
                self._capture_id += 1
            if cap is not None:
                self._release_capture(cap)

    def _ensure_capture(self) -> Tuple["cv2.VideoCapture", int]:
        with self._state_lock:
            if self._closed:
                raise CameraNotAvailable("Camera capture is closed")
            if self._cap is not None:
                return self._cap, self._capture_id

            now = time.monotonic()
            if now - self._last_open_attempt < self.reopen_interval:
                raise CameraNotAvailable(
                    f"Camera {self.device} is not available"
                )
            self._last_open_attempt = now
            cap = self._capture_factory(self.device)
            if not cap.isOpened():
                self._release_capture(cap)
                raise CameraNotAvailable(
                    f"Failed to open camera device {self.device}"
                )
            self._cap = cap
            self._capture_id += 1
            return cap, self._capture_id

    def _invalidate(self, capture_id: int) -> None:
        with self._state_lock:
            if capture_id == self._capture_id:
                self._cap = None
                self._capture_id += 1

    @staticmethod
    def _reap(worker: threading.Thread, cap: "cv2.VideoCapture") -> None:
        worker.join()
        CameraCapture._release_capture(cap)

    @staticmethod
    def _release_capture(cap: "cv2.VideoCapture") -> None:
        try:
            cap.release()
        except Exception:  # pragma: no cover - defensive
            logger.exception("Failed to release camera capture")
