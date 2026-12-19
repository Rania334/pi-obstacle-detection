import pytest

from obstacle_detection.fusion import Detection, Level, closest_obstacle, decide, walking_path, zone

SIZE = (640, 480)
PATH = walking_path(*SIZE)


def thing(name="person", x=320, height=200, width=80):
    return Detection(name, 0.9, (x - width // 2, 470 - height, x + width // 2, 470))


@pytest.mark.parametrize("obstacle, distance, expected", [
    (None, None, Level.CLEAR),
    (None, 300, Level.CLEAR),
    (None, 20, Level.WARN),                             # camera misses it, sensor does not
    (thing(), 100, Level.WARN),
    (thing(), 300, Level.WATCH),                        # centre: the sensor knows better
    (thing(height=400), 300, Level.WATCH),
    (thing(x=100, height=400), 300, Level.WARN),        # side: outside the sensor beam
    (thing(x=100, height=100), 300, Level.WATCH),
    (thing(height=400), None, Level.WARN),              # no sensor: use the camera only
    (thing(height=100), None, Level.WATCH),
])
def test_decisions(obstacle, distance, expected):
    assert decide(obstacle, distance, SIZE).level is expected


def test_closest_is_the_tallest_obstacle_in_the_path():
    near, far = thing("chair", height=300), thing("person", height=100)
    assert closest_obstacle([far, near], PATH) is near


def test_other_objects_and_objects_outside_the_path_are_ignored():
    outside = Detection("person", 0.9, (0, 0, 40, 100))
    assert closest_obstacle([thing("clock"), outside], PATH) is None


@pytest.mark.parametrize("x, expected", [(50, "left"), (320, "centre"), (600, "right")])
def test_zones(x, expected):
    assert zone(thing(x=x), 640) == expected
