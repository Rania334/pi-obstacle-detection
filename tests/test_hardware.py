from types import SimpleNamespace

import pytest

from obstacle_detection.hardware import DistanceSensor, PhoneAlert


def test_median_removes_a_spike():
    fake = SimpleNamespace(distance=1.0)
    sensor = DistanceSensor(fake)
    for metres in (1.0, 1.0, 0.02, 1.0):
        fake.distance = metres
        value = sensor.read_cm()
    assert value == pytest.approx(100)


def test_phone_alert_is_off_without_a_topic():
    assert PhoneAlert(None).send("hello") is False


def test_phone_alert_cooldown(monkeypatch):
    sent = []
    monkeypatch.setattr(PhoneAlert, "_post", lambda self, text: sent.append(text))
    alert = PhoneAlert("topic", cooldown=60)
    assert alert.send("one") is True
    assert alert.send("two") is False
