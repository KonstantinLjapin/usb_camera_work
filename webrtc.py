import asyncio

from aiortc import RTCPeerConnection, RTCSessionDescription
from aiortc.mediastreams import VideoStreamTrack
from aiortc.sdp import candidate_from_sdp
from av import VideoFrame
from fastapi import WebSocket

from camera import CameraCapture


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


def candidate_from_json(data: dict):
    candidate = candidate_from_sdp(data["candidate"].split(":", 1)[1])
    candidate.sdpMid = data.get("sdpMid")
    candidate.sdpMLineIndex = data.get("sdpMLineIndex")
    return candidate


async def run_signaling(
    websocket: WebSocket, pc: RTCPeerConnection, capture: CameraCapture
) -> None:
    pc.addTrack(OpenCVVideoTrack(capture))

    offer = await pc.createOffer()
    await pc.setLocalDescription(offer)
    local = pc.localDescription
    await websocket.send_json({"type": local.type, "sdp": local.sdp})

    async for message in websocket.iter_json():
        message_type = message.get("type")
        if message_type == "answer":
            await pc.setRemoteDescription(
                RTCSessionDescription(sdp=message["sdp"], type="answer")
            )
        elif message_type == "candidate" and message.get("candidate"):
            await pc.addIceCandidate(candidate_from_json(message["candidate"]))


async def handle_websocket(websocket: WebSocket, capture: CameraCapture) -> None:
    pc = RTCPeerConnection()

    await websocket.accept()
    try:
        await run_signaling(websocket, pc, capture)
    finally:
        await pc.close()
