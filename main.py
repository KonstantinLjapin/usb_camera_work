from contextlib import asynccontextmanager

from fastapi import FastAPI

from camera import CameraCapture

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
