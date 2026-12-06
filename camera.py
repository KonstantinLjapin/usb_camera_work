import os

import cv2
import numpy as np

DEFAULT_DEVICE = os.environ.get("CAMERA_DEVICE", "/dev/video2")


class CameraCapture:
    def __init__(self, device: str = DEFAULT_DEVICE):
        self.device = device
        self.cap = cv2.VideoCapture(device)
        if not self.cap.isOpened():
            raise RuntimeError(f"Failed to open camera device {device}")

    def grab(self) -> np.ndarray:
        ret, frame = self.cap.read()
        if not ret or frame is None:
            raise RuntimeError("Failed to grab frame from camera")
        return frame

    def release(self) -> None:
        self.cap.release()
