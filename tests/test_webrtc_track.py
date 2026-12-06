import asyncio
import time

import numpy as np
from aiortc.mediastreams import VideoFrame

from camera import CameraError, CameraNotAvailable
from webrtc import (
    PLACEHOLDER_HEIGHT,
    PLACEHOLDER_WIDTH,
    OpenCVVideoTrack,
)

WHITE_FRAME = np.full((480, 640, 3), 255, dtype=np.uint8)


class StubCapture:
    def __init__(self, outcomes):
        self._outcomes = list(outcomes)

    def grab(self):
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class SlowCapture:
    def __init__(self, delay=0.4):
        self.delay = delay

    def grab(self):
        time.sleep(self.delay)
        return WHITE_FRAME


def recv_once(track):
    return asyncio.run(track.recv())


def test_track_returns_placeholder_when_camera_unavailable():
    track = OpenCVVideoTrack(StubCapture([CameraNotAvailable("gone")]))
    try:
        frame = recv_once(track)
    finally:
        track.stop()

    assert isinstance(frame, VideoFrame)
    assert frame.width == PLACEHOLDER_WIDTH
    assert frame.height == PLACEHOLDER_HEIGHT
    assert frame.to_ndarray(format="bgr24").mean() < 100


def test_track_recovers_when_camera_returns():
    track = OpenCVVideoTrack(
        StubCapture([CameraError("gone"), WHITE_FRAME])
    )
    try:
        placeholder = recv_once(track)
        recovered = recv_once(track)
    finally:
        track.stop()

    assert placeholder.to_ndarray(format="bgr24").mean() < 100
    assert recovered.to_ndarray(format="bgr24").mean() > 200


def test_track_grab_does_not_block_event_loop():
    track = OpenCVVideoTrack(SlowCapture(delay=0.4))
    ticks = 0

    async def scenario():
        nonlocal ticks

        async def ticker():
            nonlocal ticks
            while True:
                await asyncio.sleep(0.02)
                ticks += 1

        tick_task = asyncio.ensure_future(ticker())
        try:
            frame = await track.recv()
        finally:
            tick_task.cancel()
        return frame

    try:
        frame = asyncio.run(scenario())
    finally:
        track.stop()

    assert frame.width == 640
    assert ticks >= 5
