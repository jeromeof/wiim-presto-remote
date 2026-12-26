import asyncio
import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "device"))
sys.modules.pop("http", None)  # the device's http.py shadows the standard library's

import finder
import forms
import http
import discovery as mdns
import settings
import weather
import wiimproto


def hexed(text):
    return text.encode().hex()


class Parsing(unittest.TestCase):
    def test_unknow_is_empty(self):
        status = {"status": "play", "mode": "49", "Title": hexed("Unknown"), "Artist": hexed("Unknown")}
        track = wiimproto.parse_status(status, {"title": "unknow", "albumArtURI": "unknow"})
        self.assertEqual((track["title"], track["artist"], track["art"], track["source"]), ("", "", "", "HDMI"))

    def test_metadata_wins(self):
        track = wiimproto.parse_status({"mode": "41", "Title": hexed("Unknown")}, {"title": "A Song"})
        self.assertEqual(track["title"], "A Song")

    def test_stream_url_is_not_a_title(self):
        track = wiimproto.parse_status({"mode": "10", "Title": hexed("http://x/y.flac")}, {"title": "http://x/y.flac"})
        self.assertEqual(track["title"], "")

    def test_presets_sorted(self):
        data = {"preset_list": [{"number": 2, "name": "B"}, {"number": "1", "name": "A"}]}
        self.assertEqual(wiimproto.parse_presets(data), [(1, "A"), (2, "B")])


class Options(unittest.TestCase):
    def test_loop_modes_round_trip(self):
        for mode in range(5):
            self.assertEqual(wiimproto.loop_mode(*wiimproto.loop_flags(mode)), mode)

    def test_models(self):
        self.assertIn("phono", wiimproto.inputs_for("WiiM_Ultra"))
        self.assertNotIn("phono", wiimproto.inputs_for("WiiM_Amp_Ultra"))
        self.assertEqual(wiimproto.outputs_for("WiiM_Bar"), ())
        self.assertEqual(wiimproto.outputs_for("WiiM_Pro_with_gc4a"), (2, 1, 3))

    def test_bluetooth_output(self):
        self.assertEqual(wiimproto.parse_output({"hardware": "2", "source": "1"}), 0)

    def test_surround_speakers_are_hidden(self):
        async def ask(ip, command):
            return {"group": "1" if ip == "b" else "0", "status": "play", "uuid": ip}

        found = [{"name": "Bar", "ip": "a"}, {"name": "Rear", "ip": "b"}]
        devices = asyncio.run(mdns.describe(found, ask))
        self.assertEqual([(d["name"], d["playing"]) for d in devices], [("Bar", True)])

    def test_swipe_wraps(self):
        devices = [{"uuid": "1"}, {"uuid": "2"}]
        self.assertEqual(mdns.neighbour(devices, "2", 1), devices[0])
        self.assertIsNone(mdns.neighbour(devices[:1], "1", 1))


class Discovery(unittest.TestCase):
    def test_reply_with_compression(self):
        query = mdns.build_query()
        name = query[12:-4]
        target = b"\x07Kitchen\xc0\x0c"
        reply = (struct.pack(">6H", 0, 0x8400, 0, 1, 0, 0) + name
                 + struct.pack(">HHIH", 12, 1, 120, len(target)) + target)
        self.assertEqual(mdns.parse_instances(reply), ["Kitchen"])

    def test_junk(self):
        self.assertEqual(mdns.parse_instances(b"\x00" * 5), [])


class Finding(unittest.TestCase):
    network = {"10.0.0.9": {"uuid": "A", "DeviceName": "Study"},
               "10.0.0.5": {"uuid": "B", "DeviceName": "Bar"}}

    def locate(self, saved):
        async def ask(ip):
            return self.network[ip]

        async def discover():
            return [{"ip": ip, "name": d["DeviceName"]} for ip, d in self.network.items()]

        return asyncio.run(finder.locate(saved, ask, discover))

    def test_address_changed(self):
        self.assertEqual(self.locate({"ip": "10.0.0.2", "uuid": "A", "name": "Study"})["ip"], "10.0.0.9")

    def test_address_taken_by_another_device(self):
        self.assertEqual(self.locate({"ip": "10.0.0.5", "uuid": "A", "name": "Study"})["ip"], "10.0.0.9")

    def test_renamed(self):
        self.assertEqual(self.locate({"ip": "10.0.0.9", "uuid": "A", "name": "Old"})["name"], "Study")

    def test_imported_address_only(self):
        self.assertEqual(self.locate({"ip": "10.0.0.5", "name": ""})["uuid"], "B")
        self.assertIsNone(self.locate({"ip": "10.0.0.2", "name": ""}))


class Web(unittest.TestCase):
    def test_split(self):
        self.assertEqual(http.split_url("https://a.com/x?y=1"), (True, "a.com", 443, "/x?y=1"))
        self.assertEqual(http.split_url("http://a.com:81"), (False, "a.com", 81, "/"))
        with self.assertRaises(ValueError):
            http.split_url("unknow")

    def test_weather(self):
        data = {"current": {"temperature_2m": 8.6, "weather_code": 63}, "utc_offset_seconds": 3600,
                "daily": {"temperature_2m_max": [10.2], "temperature_2m_min": [3.8],
                          "precipitation_probability_max": [80]}}
        self.assertEqual(weather.parse(data), {"temp": 9, "text": "Rain", "high": 10, "low": 4,
                                               "rain": 80, "offset": 3600})


class Setup(unittest.TestCase):
    def config(self):
        return settings.load(os.path.join(tempfile.mkdtemp(), "none.json"))

    def test_form(self):
        config = self.config()
        fields = forms.parse_form("ssid=My+Net&password=p%26ss+word%C3%A9&city=Cork%2C+IE&brightness=500")
        self.assertEqual(forms.apply(config, fields), "")
        self.assertEqual(config["networks"][0], {"ssid": "My Net", "password": "p&ss wordé"})
        self.assertEqual((config["city"], config["brightness"]), ("Cork, IE", 1.0))

    def test_blank_password_keeps_saved(self):
        config = self.config()
        settings.add_network(config, "n", "longpassword")
        forms.apply(config, {"ssid": "n", "password": ""})
        self.assertEqual(config["networks"], [{"ssid": "n", "password": "longpassword"}])

    def test_short_password(self):
        self.assertTrue(forms.apply(self.config(), {"ssid": "n", "password": "123"}))

    def test_page_escapes_and_hides_passwords(self):
        config = self.config()
        settings.add_network(config, "n", "secretpassword")
        html = forms.page(config, ['"><script>'])
        self.assertNotIn("<script>", html)
        self.assertNotIn("secretpassword", html)


if __name__ == "__main__":
    unittest.main()
