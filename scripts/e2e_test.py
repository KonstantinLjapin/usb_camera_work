import asyncio
import json
import os

import websockets
from aiortc import RTCPeerConnection, RTCSessionDescription
from aiortc.sdp import candidate_from_sdp

WS_URL = os.environ.get("WS_URL", "ws://127.0.0.1:8000/ws")


async def main() -> None:
    pc = RTCPeerConnection()
    frames = []
    done = asyncio.Event()

    @pc.on("track")
    def on_track(track) -> None:
        print(f"CLIENT: received {track.kind} track")

        async def read_frames() -> None:
            for _ in range(10):
                frame = await track.recv()
                frames.append(frame)
                print(
                    f"CLIENT: frame {frame.width}x{frame.height} "
                    f"{frame.format.name}"
                )
            done.set()

        asyncio.ensure_future(read_frames())

    async with websockets.connect(WS_URL) as ws:
        offer = json.loads(await ws.recv())
        assert offer["type"] == "offer", offer
        await pc.setRemoteDescription(
            RTCSessionDescription(sdp=offer["sdp"], type="offer")
        )
        answer = await pc.createAnswer()
        await pc.setLocalDescription(answer)
        await ws.send(
            json.dumps({"type": "answer", "sdp": pc.localDescription.sdp})
        )

        async def handle_messages() -> None:
            async for raw in ws:
                data = json.loads(raw)
                if data.get("type") == "candidate" and data.get("candidate"):
                    candidate = candidate_from_sdp(
                        data["candidate"]["candidate"].split(":", 1)[1]
                    )
                    candidate.sdpMid = data["candidate"].get("sdpMid")
                    candidate.sdpMLineIndex = data["candidate"].get(
                        "sdpMLineIndex"
                    )
                    await pc.addIceCandidate(candidate)

        messages_task = asyncio.ensure_future(handle_messages())
        try:
            await asyncio.wait_for(done.wait(), timeout=30)
        finally:
            messages_task.cancel()

    await pc.close()
    print(f"CLIENT: total frames received: {len(frames)}")
    assert frames, "E2E FAILED: no video frames received"
    print("E2E OK")


if __name__ == "__main__":
    asyncio.run(main())
