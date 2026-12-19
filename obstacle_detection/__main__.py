"""Command line: python -m obstacle_detection

Press q to quit. Set NTFY_TOPIC to get warnings on your phone.
"""
from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

import cv2
from ultralytics import YOLO

from .fusion import Detection, Level, closest_obstacle, decide, walking_path
from .hardware import Camera, DistanceSensor, PhoneAlert, WarningLight

COLORS = {Level.CLEAR: (80, 200, 120), Level.WATCH: (0, 220, 255), Level.WARN: (60, 60, 230)}
GREY = (150, 150, 150)


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="obstacle_detection", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", help="default: the NCNN export if it exists, otherwise yolo11n.pt")
    p.add_argument("--imgsz", type=int, default=320, help="smaller is faster")
    p.add_argument("--conf", type=float, default=0.5)
    p.add_argument("--headless", action="store_true", help="no window, print warnings instead")
    return p.parse_args(argv)


def detect(model, frame, args) -> list[Detection]:
    boxes = model.predict(frame, imgsz=args.imgsz, conf=args.conf, verbose=False)[0].boxes
    return [Detection(model.names[int(c)], float(p), tuple(int(v) for v in xyxy))
            for c, p, xyxy in zip(boxes.cls, boxes.conf, boxes.xyxy.tolist())]


def put_text(frame, text, origin, color=(255, 255, 255)) -> None:
    for ink, thickness in (((0, 0, 0), 4), (color, 1)):
        cv2.putText(frame, text, origin, cv2.FONT_HERSHEY_SIMPLEX, 0.55, ink, thickness, cv2.LINE_AA)


def draw(frame, detections, obstacle, path, decision, header) -> None:
    color = COLORS[decision.level]
    cv2.rectangle(frame, path[:2], path[2:], (0, 220, 255), 1)
    for d in detections:
        chosen = d is obstacle
        cv2.rectangle(frame, d.box[:2], d.box[2:], color if chosen else GREY, 3 if chosen else 1)
        put_text(frame, f"{d.name} {d.confidence:.2f}", (d.box[0] + 3, max(d.box[1] - 6, 40)))
    put_text(frame, header, (10, 20))
    put_text(frame, f"{decision.level.value}: {decision.message}", (10, frame.shape[0] - 15), color)


def main() -> None:
    args = parse_args()
    exported = Path("yolo11n_ncnn_model")
    model = YOLO(args.model or (exported if exported.exists() else "yolo11n.pt"))
    camera, sensor, light = Camera(), DistanceSensor(), WarningLight()
    phone = PhoneAlert(os.getenv("NTFY_TOPIC"))
    fps, previous = 0.0, None

    try:
        while True:
            start = time.perf_counter()
            frame = camera.read()
            if frame is None:
                break
            height, width = frame.shape[:2]
            path = walking_path(width, height)
            detections = detect(model, frame, args)
            obstacle = closest_obstacle(detections, path)
            decision = decide(obstacle, sensor.read_cm(), (width, height))

            warn = decision.level is Level.WARN
            light.set(warn)
            if warn:
                phone.send(decision.message)
            seconds = time.perf_counter() - start
            fps = 1 / seconds if fps == 0 else 0.9 * fps + 0.1 / seconds

            if args.headless:
                if decision.level is not previous:
                    print(f"{decision.level.value}: {decision.message} ({fps:.1f} FPS)")
                previous = decision.level
            else:
                draw(frame, detections, obstacle, path, decision, f"{camera.name}  {fps:.1f} FPS")
                cv2.imshow("Obstacle detection", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    except KeyboardInterrupt:
        pass
    finally:
        camera.close()
        light.set(False)
        if not args.headless:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
