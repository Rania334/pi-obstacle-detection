# Raspberry Pi obstacle detection

Warns about obstacles in a walking path in real time, by combining a camera with an ultrasonic distance sensor.
A warning can light an LED and send a message to your phone.

## How it works

1. **YOLO11n** detects objects in each camera frame.
2. Only obstacles inside the walking path count, and the tallest box is treated as the closest.
3. An **HC-SR04** sensor measures the real distance. The median of five readings removes spikes.
4. **Fusion rules** decide between `CLEAR`, `WATCH` and `WARN`:

| Situation | Decision |
|---|---|
| Anything closer than 40 cm, even if the camera sees nothing | WARN |
| Obstacle in the centre, closer than 150 cm | WARN |
| Obstacle in the centre, sensor says it is further | WATCH |
| Obstacle to the side that looks close (the sensor cannot see the sides) | WARN |
| No sensor connected | camera only |

## Run it

```
pip install -r requirements.txt
python -m obstacle_detection
```

It also runs on a laptop: it uses the webcam, and skips the sensor and the LED.

On a Raspberry Pi, create the virtual environment with `--system-site-packages` so it can use `picamera2`.
Export the model to NCNN, a format made for ARM processors:

```
yolo export model=yolo11n.pt format=ncnn imgsz=320
```

For phone alerts, install the [ntfy](https://ntfy.sh) app, subscribe to a topic that is hard to guess, and set
`NTFY_TOPIC` to that name. Add `--headless` to run without a screen.

## Wiring

| Part | GPIO |
|---|---|
| HC-SR04 trigger | 23 |
| HC-SR04 echo | 24, **through a 1k + 2k voltage divider** (echo is 5 V, the Pi accepts 3.3 V) |
| LED, with a resistor | 17 |

## Limits

This is a prototype, not a certified safety device. Box height is only a rough guide to distance.

## Tests

`python -m pytest` checks the decision rules, the spike filter and the alert cooldown without any hardware.

---

More of my work: [rania334.github.io/portfolio](https://rania334.github.io/portfolio/)
