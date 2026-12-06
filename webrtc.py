import asyncio

from aiortc import RTCPeerConnection, RTCSessionDescription
from aiortc.mediastreams import VideoStreamTrack
from av import VideoFrame
from fastapi import WebSocket

from camera import CameraCapture

DEVICE = "/dev/video2"


class OpenCVVideoTrack(VideoStreamTrack):
    kind = "video"

    def __init__(self, capture: CameraCapture) -> None:
        super().__init__()
        self.capture = capture

    async def recv(self) -> VideoFrame:
        loop = asyncio.get_event_loop()
        frame = await loop.run_in_executor(None, self.capture.grab)
        av_frame = VideoFrame.from_ndarray(frame, format="bgr24")
        av_frame = av_frame.reformat(format="yuv420p")
        pts, time_base = await self.next_timestamp()
        av_frame.pts = pts
        av_frame.time_base = time_base
        return av_frame


async def run_signaling(
    websocket: WebSocket, pc: RTCPeerConnection, capture: CameraCapture
) -> None:
    sender = pc.addTrack(OpenCVVideoTrack(capture))

    @pc.on("icecandidate")
    def on_icecandidate(candidate) -> None:
        if candidate is None:
            return
        asyncio.ensure_future(websocket.send_json({"candidate": candidate}))

    offer = await pc.createOffer()
    await pc.setLocalDescription(offer)
    await websocket.send_json({"type": offer.type, "sdp": offer.sdp})

    async for message in websocket.iter_json():
        data = message
        if data.get("type") == "answer":
            await pc.setRemoteDescription(
                RTCSessionDescription(sdp=data["sdp"], type=data["type"])
            )
        elif data.get("type") == "candidate":
            candidate = data.get("candidate")
            if candidate is None:
                continue
            await pc.addIceCandidate(candidate)


async def handle_websocket(websocket: WebSocket, capture: CameraCapture) -> None:
    pc = RTCPeerConnection()

    await websocket.accept()
    try:
        await run_signaling(websocket, pc, capture)
    finally:
        await pc.close()
