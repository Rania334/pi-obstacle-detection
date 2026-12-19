"""Camera, distance sensor, LED and phone alerts. Each one has a fallback for a laptop."""
from __future__ import annotations

import threading
import time
import urllib.request
from collections import deque
from statistics import median

import cv2


class Camera:
    """Raspberry Pi camera if there is one, otherwise the first webcam."""

    def __init__(self, width: int = 640, height: int = 480):
        self._pi = self._webcam = None
        try:
            from picamera2 import Picamera2

            self._pi = Picamera2()
            # picamera2 calls it RGB888, but the bytes arrive in the BGR order OpenCV expects
            self._pi.configure(self._pi.create_preview_configuration(
                main={"size": (width, height), "format": "RGB888"}))
            self._pi.start()
            self.name = "Pi camera"
        except Exception as error:
            print(f"Pi camera not available ({error}), using the webcam.")
            self._pi = None
            self._webcam = cv2.VideoCapture(0)
            self._webcam.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            self._webcam.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
            if not self._webcam.isOpened():
                raise RuntimeError("No camera found") from error
            self.name = "Webcam"

    def read(self):
        if self._pi is not None:
            return self._pi.capture_array()
        ok, frame = self._webcam.read()
        return frame if ok else None

    def close(self) -> None:
        if self._pi is not None:
            self._pi.stop()
        else:
            self._webcam.release()


class DistanceSensor:
    """HC-SR04 on GPIO 23 (trigger) and 24 (echo). The median of 5 readings removes spikes.

    The echo pin is 5 V: use a 1k + 2k voltage divider before GPIO 24.
    """

    def __init__(self, sensor=None):
        self._readings: deque[float] = deque(maxlen=5)
        self._sensor = sensor
        if sensor is None:
            try:
                from gpiozero import DistanceSensor as HCSR04

                self._sensor = HCSR04(echo=24, trigger=23, max_distance=4)
            except Exception as error:  # noqa: BLE001 - gpiozero raises many types off a Pi
                print(f"Distance sensor not available ({error}), using the camera only.")

    def read_cm(self) -> float | None:
        if self._sensor is None:
            return None
        self._readings.append(self._sensor.distance * 100)
        return median(self._readings)


class WarningLight:
    """LED on GPIO 17."""

    def __init__(self):
        try:
            from gpiozero import LED

            self._led = LED(17)
        except Exception as error:  # noqa: BLE001 - gpiozero raises many types off a Pi
            print(f"LED not available ({error}).")
            self._led = None

    def set(self, on: bool) -> None:
        if self._led is not None:
            self._led.value = on


class PhoneAlert:
    """Push message through ntfy.sh, at most one per `cooldown` seconds, off when no topic is set."""

    def __init__(self, topic: str | None, cooldown: float = 30):
        self.topic, self.cooldown = topic, cooldown
        self._last = float("-inf")

    def send(self, text: str) -> bool:
        now = time.monotonic()
        if not self.topic or now - self._last < self.cooldown:
            return False
        self._last = now
        threading.Thread(target=self._post, args=(text,), daemon=True).start()  # never block the camera
        return True

    def _post(self, text: str) -> None:
        request = urllib.request.Request(f"https://ntfy.sh/{self.topic}", data=text.encode(),
                                         headers={"Title": "Obstacle", "Priority": "high"})
        try:
            with urllib.request.urlopen(request, timeout=5):
                pass
        except OSError as error:
            print(f"Phone alert failed: {error}")
