"""The artwork levels, run on a computer with stand-ins for the Presto modules."""
import os
import sys
import time
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "device"))

clock = [1000]
time.ticks_ms = lambda: clock[0]
time.ticks_add = lambda a, b: a + b
time.ticks_diff = lambda a, b: a - b
stubs = {name: types.ModuleType(name) for name in
         ("ntptime", "qrcode", "presto", "guard", "http", "net", "portal", "settings", "ui", "weather", "wiim")}
stubs["presto"].Presto = object
for name, value in (("W", 480), ("H", 480), ("BG", 0), ("PANEL", 1), ("BUTTON", 2), ("WHITE", 3), ("SOFT", 4), ("ACCENT", 5)):
    setattr(stubs["ui"], name, value)
with mock.patch.dict(sys.modules, stubs):  # the other tests need the real modules
    import app as app_module
    import screens


class Canvas:
    def __init__(self):
        self.words, self.targets = [], []

    def text(self, text, *args, **kwargs):
        self.words.append(text)

    def box(self, *args):
        pass

    def degrees(self, *args):
        pass

    def button(self, x, y, w, h, action, label="", **kwargs):
        self.words.append(label)
        self.targets.append(action[0])

    def target(self, x, y, w, h, action):
        self.targets.append(action[0])


def make():
    a = app_module.App.__new__(app_module.App)
    a.track, a.art, a.dirty = {}, b"art", False
    a.controls_until = a.details_until = clock[0]
    a.config = {"device": {"name": "Kitchen"}, "offset": 0}
    a.weather = None
    a.draw_art = lambda full=False: True
    a.local_time = lambda: (2026, 1, 1, 10, 30, 0, 0, 1)
    return a


def track(**changes):
    t = {"state": "play", "title": "Song", "artist": "Band", "album": "Record", "art": "u", "volume": 20,
         "source": "Network", "mute": False, "loop": 4, "input": "wifi", "length": 1000, "position": 0}
    t.update(changes)
    return t


def draw(a):
    c = Canvas()
    a.position = lambda: 0
    screens.playing(c, a)
    return c


class Levels(unittest.TestCase):
    def setUp(self):
        self.a = make()
        self.a.screen = "message_test"
        self.a.update_track(track())

    def test_new_song_shows_details_then_only_art(self):
        self.assertEqual(self.a.level(), "details")
        self.assertIn("Record", " ".join(draw(self.a).words))
        clock[0] += app_module.DETAILS_MS + 1
        self.assertEqual(self.a.level(), "art")
        c = draw(self.a)
        self.assertEqual((c.words, c.targets), ([], ["reveal"]))

    def test_next_song_brings_details_back(self):
        clock[0] += app_module.DETAILS_MS + 1
        self.a.update_track(track(title="Another"))
        self.assertEqual(self.a.level(), "details")

    def test_same_song_polled_again_does_not(self):
        clock[0] += app_module.DETAILS_MS + 1
        self.a.update_track(track(volume=25, position=500))
        self.assertEqual(self.a.level(), "art")

    def test_tap_details_then_controls(self):
        clock[0] += app_module.DETAILS_MS + 1
        self.a.reveal()
        self.assertEqual(draw(self.a).targets, ["controls"])
        self.a.controls_until = clock[0] + app_module.CONTROLS_MS
        c = draw(self.a)
        self.assertTrue({"toggle", "presets", "devices", "menu"} <= set(c.targets))

    def test_paused_keeps_details(self):
        self.a.update_track(track(state="pause"))
        clock[0] += 60000
        self.assertEqual(self.a.level(), "details")


if __name__ == "__main__":
    unittest.main()
