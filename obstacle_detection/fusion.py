"""Decide when to warn, by combining what the camera sees with the measured distance.

No hardware or model code here, so every rule can be tested on any computer.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

OBSTACLES = frozenset({"person", "chair", "bottle", "cup", "backpack", "suitcase", "bench", "dog", "bicycle"})


@dataclass(frozen=True)
class Detection:
    name: str
    confidence: float
    box: tuple[int, int, int, int]  # x1, y1, x2, y2

    @property
    def height(self) -> int:
        return self.box[3] - self.box[1]


@dataclass(frozen=True)
class Limits:
    safety_net_cm: float = 40    # always warn this close, even if the camera sees nothing
    warn_cm: float = 150         # warn this close if the camera sees an obstacle
    near_ratio: float = 0.60     # box height / frame height that counts as near


class Level(Enum):
    CLEAR = "CLEAR"
    WATCH = "WATCH"
    WARN = "WARN"


@dataclass(frozen=True)
class Decision:
    level: Level
    message: str


def walking_path(width: int, height: int) -> tuple[int, int, int, int]:
    """Lower middle of the frame: roughly where someone would walk."""
    return width // 6, height // 3, 5 * width // 6, height - 1


def overlaps(a, b) -> bool:
    return not (a[2] < b[0] or a[0] > b[2] or a[3] < b[1] or a[1] > b[3])


def closest_obstacle(detections: list[Detection], path) -> Detection | None:
    """The tallest obstacle in the path. A taller box usually means a closer object."""
    inside = [d for d in detections if d.name in OBSTACLES and overlaps(d.box, path)]
    return max(inside, key=lambda d: d.height, default=None)


def zone(detection: Detection, width: int) -> str:
    center = (detection.box[0] + detection.box[2]) / 2
    return "left" if center < width / 3 else "right" if center > 2 * width / 3 else "centre"


def decide(obstacle: Detection | None, distance_cm: float | None, size: tuple[int, int],
           limits: Limits = Limits()) -> Decision:
    """Combine both sources. `distance_cm` is None when there is no working sensor.

    The sensor points straight ahead with a narrow beam, so a far reading only
    overrules the camera for objects in the centre, not for ones to the side.
    """
    width, height = size
    if distance_cm is not None and distance_cm < limits.safety_net_cm:
        return Decision(Level.WARN, f"something {distance_cm:.0f} cm ahead")
    if obstacle is None:
        return Decision(Level.CLEAR, "path is clear")

    side = zone(obstacle, width)
    looks_near = obstacle.height / height > limits.near_ratio
    if side == "centre" and distance_cm is not None:
        if distance_cm < limits.warn_cm:
            return Decision(Level.WARN, f"{obstacle.name} ahead, {distance_cm:.0f} cm")
        return Decision(Level.WATCH, f"{obstacle.name} ahead, still {distance_cm:.0f} cm away")
    if looks_near:
        where = "ahead" if side == "centre" else f"on the {side}"
        return Decision(Level.WARN, f"{obstacle.name} {where}, looks close")
    return Decision(Level.WATCH, f"{obstacle.name} in view ({side})")
