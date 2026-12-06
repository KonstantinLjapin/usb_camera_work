import threading
import time

import numpy as np
import pytest

import camera
from camera import (
    CameraCapture,
    CameraNotAvailable,
    CameraReadError,
    CameraTimeout,
)

FRAME = np.zeros((480, 640, 3), dtype=np.uint8)


class FakeCapture:
    def __init__(self, opened=True, results=None, read_hook=None):
        self.opened = opened
        self.released = False
        self.results = list(results or [])
        self.read_hook = read_hook
        self.read_calls = 0

    def isOpened(self):
        return self.opened

    def read(self):
        self.read_calls += 1
        if self.read_hook is not None:
            return self.read_hook(self)
        if self.results:
            return self.results.pop(0)
        return False, None

    def release(self):
        self.released = True


class FakeFactory:
    def __init__(self, captures):
        self._captures = list(captures)
        self.created = []
        self.calls = 0

    def __call__(self, device):
        self.calls += 1
        if self._captures:
            cap = self._captures.pop(0)
        else:
            cap = FakeCapture(opened=False)
        self.created.append(cap)
        return cap


def make_camera(factory, **kwargs):
    kwargs.setdefault("reopen_interval", 0.0)
    kwargs.setdefault("read_timeout", 0.5)
    return CameraCapture(
        device="fake", capture_factory=factory, **kwargs
    )


def wait_until(predicate, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_constructor_is_lazy():
    factory = FakeFactory([FakeCapture(results=[(True, FRAME)])])
    cam = make_camera(factory)

    assert factory.calls == 0
    assert not cam.available
    assert cam.device == "fake"


def test_grab_opens_device_and_returns_frame():
    factory = FakeFactory([FakeCapture(results=[(True, FRAME)])])
    cam = make_camera(factory)

    frame = cam.grab()

    assert frame is FRAME
    assert factory.calls == 1
    assert cam.available


def test_grab_raises_when_open_fails():
    factory = FakeFactory([FakeCapture(opened=False)])
    cam = make_camera(factory)

    with pytest.raises(CameraNotAvailable):
        cam.grab()

    assert factory.calls == 1
    assert factory.created[0].released
    assert not cam.available


def test_grab_read_failure_marks_unavailable_and_reopens():
    first = FakeCapture(results=[(False, None)])
    second = FakeCapture(results=[(True, FRAME)])
    factory = FakeFactory([first, second])
    cam = make_camera(factory)

    with pytest.raises(CameraReadError):
        cam.grab()

    assert first.released
    assert not cam.available

    frame = cam.grab()

    assert frame is FRAME
    assert factory.calls == 2
    assert cam.available


def test_grab_read_exception_marks_unavailable():
    first = FakeCapture(
        read_hook=lambda cap: (_ for _ in ()).throw(IOError("usb gone"))
    )
    factory = FakeFactory([first])
    cam = make_camera(factory)

    with pytest.raises(CameraReadError):
        cam.grab()

    assert first.released
    assert not cam.available


def test_reopen_backoff():
    factory = FakeFactory(
        [
            FakeCapture(opened=False),
            FakeCapture(results=[(True, FRAME)]),
        ]
    )
    cam = make_camera(factory, reopen_interval=0.3)

    with pytest.raises(CameraNotAvailable):
        cam.grab()
    with pytest.raises(CameraNotAvailable):
        cam.grab()

    assert factory.calls == 1

    time.sleep(0.35)
    frame = cam.grab()

    assert frame is FRAME
    assert factory.calls == 2


def test_grab_timeout_and_recovery():
    unblock = threading.Event()

    def blocking_read(cap):
        unblock.wait(5)
        return False, None

    first = FakeCapture(read_hook=blocking_read)
    second = FakeCapture(results=[(True, FRAME)])
    factory = FakeFactory([first, second])
    cam = make_camera(factory, read_timeout=0.1)

    started = time.monotonic()
    with pytest.raises(CameraTimeout):
        cam.grab()
    elapsed = time.monotonic() - started

    assert elapsed < 1.0
    assert not cam.available

    unblock.set()
    assert wait_until(lambda: first.released)

    frame = cam.grab()
    assert frame is FRAME
    assert factory.calls == 2


def test_release_closes_capture_and_forbids_grab():
    factory = FakeFactory([FakeCapture(results=[(True, FRAME)])])
    cam = make_camera(factory)
    cam.grab()
    cap = factory.created[0]

    cam.release()

    assert cap.released
    assert not cam.available
    with pytest.raises(CameraNotAvailable):
        cam.grab()


def test_resolve_device_env(monkeypatch):
    monkeypatch.setenv("CAMERA_DEVICE", "/dev/custom")
    assert camera.resolve_device() == "/dev/custom"


def test_resolve_device_by_id(monkeypatch):
    monkeypatch.delenv("CAMERA_DEVICE", raising=False)
    monkeypatch.setattr(
        camera.os.path,
        "exists",
        lambda path: path == camera.CAMERA_BY_ID,
    )
    assert camera.resolve_device() == camera.CAMERA_BY_ID


def test_resolve_device_fallback(monkeypatch):
    monkeypatch.delenv("CAMERA_DEVICE", raising=False)
    monkeypatch.setattr(camera.os.path, "exists", lambda path: False)
    assert camera.resolve_device() == camera.FALLBACK_DEVICE
