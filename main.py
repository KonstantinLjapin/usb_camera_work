from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket

from camera import CameraCapture
from webrtc import handle_websocket

app = FastAPI(title="USB Camera Acquisition")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.capture = CameraCapture()
    yield
    app.state.capture.release()


app.router.lifespan_context = lifespan


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await handle_websocket(websocket, app.state.capture)
