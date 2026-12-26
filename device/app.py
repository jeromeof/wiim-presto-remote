"""State, background tasks and touch handling."""
import asyncio
import gc
import sys
import time

import ntptime
import qrcode
from presto import Presto

import discovery
import finder
import guard
import http
import net
import portal
import screens
import settings
import ui
import weather
import wiim
import wiimproto

CONTROLS_MS = 10000
DETAILS_MS = 10000  # track details stay over the artwork this long
ACTIVE_MS = 30000  # after a tap, how long before returning to the resting screen
OVERLAY_MS = 30000  # menus close themselves
PAUSE_TO_CLOCK_MS = 30000


def since(ticks):
    return time.ticks_diff(time.ticks_ms(), ticks)


def art_top(height, full=False):
    """Centre the art on the screen, or between the top bar and the track panel."""
    return 48 + (344 - height) // 2 if height <= 344 and not full else (480 - height) // 2


class App:
    def __init__(self):
        self.presto = Presto(full_res=True)
        self.canvas = ui.Canvas(self.presto)
        self.config = settings.load()
        self.presto.set_backlight(self.config["brightness"])
        self.player = wiim.Wiim(self.config["device"].get("ip", ""))
        self.jpeg = self.png = None

        self.screen, self.note = "message", "Connecting to Wi-Fi..."
        self.dirty = True
        self.track, self.presets = {}, []
        self.weather, self.weather_note = None, "Waiting for weather..."
        self.art_url, self.art = "", None
        self.found, self.searching = list(self.config["known"]), False
        self.sleep_left, self.output = 0, 0
        self.portal, self.ssid = None, ""
        self.online, self.time_ok = False, False
        self.touched = self.opened = self.stopped = self.position_at = time.ticks_ms()
        self.controls_until = self.active_until = self.details_until = self.touched
        self.wake = asyncio.Event()  # poll the WiiM now

    # ---- helpers the screens use

    def local_time(self):
        return time.localtime(time.time() + self.config["offset"])

    def controls_visible(self):
        return time.ticks_diff(self.controls_until, time.ticks_ms()) > 0

    def level(self):
        """How much to lay over the artwork: "art" (nothing), "details" or "controls"."""
        if self.controls_visible() or not self.art:
            return "controls"
        if self.track.get("state") != "play" or time.ticks_diff(self.details_until, time.ticks_ms()) > 0:
            return "details"
        return "art"

    def reveal(self):
        self.details_until = time.ticks_add(time.ticks_ms(), DETAILS_MS)
        self.dirty = True

    def position(self):
        position = self.track.get("position", 0)
        if self.track.get("state") == "play":
            position += since(self.position_at)
        return position

    def draw_art(self, full=False):
        if not self.art:
            return False
        guard.mark(guard.DECODING)
        try:
            if self.art[:4] == b"\x89PNG":
                import pngdec
                self.png = self.png or pngdec.PNG(self.presto.display)
                self.png.open_RAM(self.art)
                self.png.decode((480 - self.png.get_width()) // 2, art_top(self.png.get_height(), full))
            else:
                import jpegdec
                self.jpeg = self.jpeg or jpegdec.JPEG(self.presto.display)
                self.jpeg.open_RAM(self.art)
                w, h = self.jpeg.get_width(), self.jpeg.get_height()
                scale, div = jpegdec.JPEG_SCALE_FULL, 1
                for option, by in ((jpegdec.JPEG_SCALE_HALF, 2), (jpegdec.JPEG_SCALE_QUARTER, 4),
                                   (jpegdec.JPEG_SCALE_EIGHTH, 8)):
                    if max(w, h) // div > 640:
                        scale, div = option, by
                self.jpeg.decode((480 - w // div) // 2, art_top(h // div, full), scale)
            return True
        except Exception as error:
            print("art:", error)
            self.art = None
            return False

    def draw_qr(self, x, y, size):
        code = qrcode.QRCode()
        code.set_text("WIFI:T:WPA;S:%s;P:%s;;" % (portal.SSID, self.portal.password))
        count = code.get_size()[0]
        module = size // (count + 4)
        self.canvas.box(x, y, size, size, ui.WHITE)
        left = x + (size - count * module) // 2
        top = y + (size - count * module) // 2
        for i in range(count):
            for j in range(count):
                if code.get_module(i, j):
                    self.canvas.box(left + i * module, top + j * module, module, module, ui.BG)

    # ---- screen changes

    def show(self, screen):
        if screen != self.screen:
            self.screen = screen
            self.dirty = True
        self.opened = time.ticks_ms()

    def engaged(self):
        """True while the user is using the screen."""
        return time.ticks_diff(self.active_until, time.ticks_ms()) > 0

    def engage(self):
        self.active_until = time.ticks_add(time.ticks_ms(), ACTIVE_MS)

    def resting(self):
        """Album art while music plays, otherwise the big clock."""
        state = self.track.get("state")
        just_paused = state == "pause" and self.screen == "playing" and since(self.stopped) < PAUSE_TO_CLOCK_MS
        return "playing" if self.art and (state == "play" or just_paused) else "home"

    def home(self):
        """Pick the screen from what the player and the user are doing."""
        if not self.engaged():
            self.show(self.resting())
            return
        active = self.track.get("state") in ("play", "pause")
        if self.screen not in ("clock", "playing"):
            self.show("playing" if active else "clock")
        elif self.screen == "playing" and not active:
            self.show("clock")

    def open_controls(self):
        self.engage()
        self.controls_until = time.ticks_add(time.ticks_ms(), CONTROLS_MS)
        self.show("playing" if self.track.get("state") in ("play", "pause") else "clock")
        self.dirty = True

    def render(self):
        self.dirty = False
        guard.mark(guard.DRAWING)
        self.canvas.clear()
        getattr(screens, self.screen)(self.canvas, self)
        self.presto.update()
        guard.mark(guard.RUNNING)

    def flash(self, note):
        self.note = note
        self.show("message")
        self.render()

    # ---- actions

    async def act(self, action):
        name, value = action[0], action[1] if len(action) > 1 else None
        if name in ("toggle", "next", "prev", "volume", "preset", "mute", "shuffle",
                    "repeat", "input", "output", "sleep"):
            await self.control(name, value)
        elif name == "show":
            if value == "home":
                self.active_until = time.ticks_ms()
            self.show(value)
        elif name == "controls":
            self.open_controls()
        elif name == "reveal":
            self.reveal()
        elif name in ("presets", "inputs", "outputs", "timer"):
            self.show(name)
        elif name == "menu":
            self.show(name)
            asyncio.create_task(self.read_options())
        elif name == "swipe":
            await self.switch(value)
        elif name == "devices":
            self.show("devices")
            asyncio.create_task(self.scan_devices())
        elif name == "scan":
            asyncio.create_task(self.scan_devices())
        elif name == "select":
            await self.select(value)
        elif name == "back":
            self.engage()
            self.home()
        elif name == "setup":
            await self.start_setup()
        elif name == "cancel":
            guard.restart()

    async def read_options(self):
        try:
            self.sleep_left = await self.player.sleep_left()
            self.output = await self.player.output()
            self.dirty = True
        except Exception as error:
            print("options:", error)

    async def switch(self, step):
        """Swipe to the next or previous WiiM."""
        device = discovery.neighbour(self.found, self.config["device"].get("uuid"), step)
        if device:
            self.flash(device["name"])
            await self.select(device["ip"])

    async def control(self, name, value):
        command = name
        if name in ("shuffle", "repeat"):
            shuffle, repeat = wiimproto.loop_flags(self.track.get("loop", 4))
            if name == "shuffle":
                shuffle = not shuffle
            else:
                repeat = wiimproto.next_repeat(repeat)
            command, value = "loop", wiimproto.loop_mode(shuffle, repeat)
            self.track["loop"] = value
        elif name == "mute":
            self.track["mute"] = not self.track.get("mute")
            value = 1 if self.track["mute"] else 0
        elif name == "input":
            self.track["input"] = value
        elif name == "output":
            self.output = value
        elif name == "sleep":
            self.sleep_left = value
            value = value or -1  # -1 cancels
        if name == "volume":
            value = min(100, max(0, self.track.get("volume", 0) + value))
            self.track["volume"] = value
        elif name == "toggle":
            # show the result at once; the next poll corrects it if need be
            self.track["position"] = self.position()
            self.position_at = self.stopped = time.ticks_ms()
            self.track["state"] = "pause" if self.track.get("state") == "play" else "play"
        if self.screen == "playing":
            self.controls_until = time.ticks_add(time.ticks_ms(), CONTROLS_MS)
        self.dirty = True
        try:
            await self.player.command(command, value)
        except Exception as error:
            print("command:", error)
            self.online = False
        if name == "preset":
            self.flash("Starting preset...")
            await asyncio.sleep(2)
            self.track["state"] = "play"
            self.home()
        elif name in ("input", "output", "sleep"):
            self.show("menu")
        self.wake.set()

    async def discover(self):
        guard.mark(guard.FINDING)
        return await discovery.discover(wiim.ask)

    async def scan_devices(self):
        """Refresh the list; the previous one stays on screen meanwhile."""
        if self.searching:
            return
        self.searching = self.dirty = True
        try:
            devices = await discovery.describe(await self.discover(), wiim.ask)
            if devices:
                self.found = devices
                known = [{k: d[k] for k in ("name", "ip", "uuid", "model")} for d in devices]
                if known != self.config["known"]:
                    self.config["known"] = known
                    settings.save(self.config)
        except OSError as error:
            print("discovery:", error)
        self.searching = False
        self.dirty = True

    async def select(self, ip):
        identity = await finder.identify(wiim.ask, ip)
        if not identity:
            self.flash("That device did not answer")
            await asyncio.sleep(2)
            self.show("devices")
            return
        self.use(identity)
        self.track, self.presets, self.art, self.art_url = {}, [], None, ""
        self.sleep_left, self.output = 0, 0
        self.engage()
        self.show("clock")
        self.wake.set()

    def use(self, identity):
        if identity != self.config["device"]:
            self.config["device"] = identity
            settings.save(self.config)
        self.player.ip = identity["ip"]
        self.dirty = True

    async def start_setup(self):
        self.show("setup")
        self.render()
        guard.mark(guard.SETUP)
        try:
            ssids = net.scan()
        except OSError:
            ssids = []
        self.player.link.close()
        server = portal.Portal(self.config, ssids, lambda: asyncio.create_task(self.restart()))
        await server.start()
        self.portal = server
        self.dirty = True

    async def restart(self):
        await asyncio.sleep(2)
        guard.restart()

    # ---- background tasks

    async def wifi_task(self):
        failures = 0
        while True:
            if not self.portal and self.screen != "setup":
                if not self.config["networks"]:
                    await self.start_setup()
                elif not net.connected():
                    self.online = False
                    self.player.link.close()
                    guard.mark(guard.SCANNING)
                    self.ssid = await net.connect(self.config["networks"])
                    failures = 0 if self.ssid else failures + 1
                    if self.ssid:
                        self.wake.set()
                        if self.screen == "message":
                            self.show("home")
                    elif failures >= 2 and not self.time_ok:
                        # never connected since power-on: offer setup
                        await self.start_setup()
                    else:
                        self.show("home")
                elif not self.ssid:
                    self.ssid = net.station.config("ssid")
                    if self.screen == "message":
                        self.show("home")
            elif self.portal and self.config["networks"] and since(self.opened) > 600000:
                guard.restart()  # setup left open: try the saved networks again
            await asyncio.sleep(5)

    async def find_player(self):
        """Confirm the saved WiiM's address, searching for it if it moved."""
        identity = await finder.locate(self.config["device"], wiim.ask, self.discover)
        if identity:
            self.use(identity)
        return identity

    async def player_task(self):
        listed = False
        failures, verified, meta, meta_at, key, presets_at = 0, "", {}, 0, None, 0
        while True:
            self.wake.clear()
            try:
                if net.connected() and not self.portal:
                    if not self.config["device"]:
                        if self.screen == "home":
                            self.engage()
                            await self.act(("devices",))
                    else:
                        # check identity on first use and after trouble
                        if verified != self.player.ip or failures >= 3:
                            identity = await self.find_player()
                            if not identity:
                                raise OSError("WiiM not found")
                            verified, failures, presets_at, key = identity["ip"], 0, 0, None
                        status = await self.player.status()
                        new_key = (status.get("Title"), status.get("Artist"), status.get("status"))
                        if new_key != key or since(meta_at) > 6000:
                            meta, meta_at, key = await self.player.meta(), time.ticks_ms(), new_key
                        self.update_track(wiimproto.parse_status(status, meta))
                        if not presets_at or since(presets_at) > 600000:
                            self.presets = await self.player.presets()
                            presets_at, self.dirty = time.ticks_ms() or 1, True
                        failures, self.online = 0, True
                        if not listed:  # so that swiping works straight away
                            listed = True
                            asyncio.create_task(self.scan_devices())
                        await self.load_art()
            except Exception as error:
                print("player:", error)
                failures += 1
                if failures >= 3:
                    self.online, self.dirty = False, True
                    self.track = {}
                    if self.screen == "playing":
                        self.show("home")
            delay = 2 if failures < 3 else 15
            try:
                await asyncio.wait_for(self.wake.wait(), delay)
            except asyncio.TimeoutError:
                pass

    def update_track(self, track):
        old = self.track
        if track["state"] != "play" and old.get("state") == "play":
            self.stopped = time.ticks_ms()
        changed = any(track[k] != old.get(k) for k in ("state", "title", "artist", "album", "art", "volume", "source", "mute", "loop", "input"))
        self.track, self.position_at = track, time.ticks_ms()
        new_song = any(track[k] != old.get(k) for k in ("title", "artist"))
        if new_song or (track["state"] == "play" and old.get("state") != "play"):
            self.reveal()
        if changed:
            self.dirty = True
        if self.screen in ("home", "clock", "playing", "message"):
            self.home()

    async def load_art(self):
        url = self.track.get("art", "")
        if url == self.art_url:
            return
        self.art_url, self.art = url, None
        self.dirty = True
        if url:
            gc.collect()
            try:
                self.art = await http.fetch(url)
            except Exception as error:
                print("art:", error)
        if self.screen in ("home", "playing"):
            self.home()

    async def weather_task(self):
        synced = None
        while True:
            delay = 2  # until Wi-Fi is up
            if net.connected() and not self.portal:
                delay = 30
                if synced is None or since(synced) > 3600000:
                    try:
                        ntptime.settime()  # RTC stays on UTC; the offset is applied on display
                        synced, self.time_ok = time.ticks_ms(), True
                    except OSError as error:
                        print("ntp:", error)
                try:
                    if await self.update_weather():
                        delay = 900
                except Exception as error:
                    print("weather:", error)
                self.dirty = True
            await asyncio.sleep(delay)

    async def update_weather(self):
        config = self.config
        if not config["city"]:
            self.weather_note = "Set your town under Setup"
            return False
        before = (config["place"], config["offset"])
        place = config["place"] or await weather.locate(config["city"])
        if not place:
            self.weather_note = "Town not found: check Setup"
            return False
        self.weather = await weather.current(place, config["units"])
        config["place"], config["offset"] = place, self.weather["offset"]
        if (place, config["offset"]) != before:
            settings.save(config)  # only on change, to spare the flash
        return True

    async def touch_task(self):
        touch, start, last = self.presto.touch, None, None
        while True:
            touch.poll()
            if touch.state:
                last = (touch.x, touch.y)
                start = start or last
            elif start:
                dx, dy = last[0] - start[0], last[1] - start[1]
                action = self.canvas.hit(*start)
                start = None
                if abs(dx) > 120 and abs(dx) > 2 * abs(dy) and self.screen in ("home", "clock", "playing"):
                    action = ("swipe", 1 if dx < 0 else -1)
                if since(self.touched) > 150:
                    self.touched = self.opened = time.ticks_ms()
                    self.engage()
                    if action:
                        try:
                            await self.act(action)
                        except Exception as error:
                            sys.print_exception(error)
            await asyncio.sleep(0.02)

    async def screen_task(self):
        minute, second, level, report = None, 0, "", time.ticks_ms()
        while True:
            guard.beat()
            if since(report) > 60000:
                report = time.ticks_ms()
                gc.collect()
                print("alive: free", gc.mem_free(), self.screen, "online" if self.online else "offline")
            now = self.local_time()[4]
            if now != minute:
                minute, self.dirty = now, True
            if level != self.level():
                level, self.dirty = self.level(), True
            if self.screen in ("menu", "presets", "devices", "inputs", "outputs", "timer") and since(self.opened) > OVERLAY_MS:
                self.home()
            if self.screen in ("home", "clock", "playing") and not self.engaged():
                resting = self.resting()
                if resting != self.screen:
                    self.show(resting)
            if self.dirty:
                try:
                    self.render()
                except Exception as error:
                    sys.print_exception(error)
            elif self.screen == "playing" and level != "art" and since(second) > 1000:
                second = time.ticks_ms()
                top = 376 if level == "controls" else 468
                screens.progress(self.canvas, self, top)
                self.presto.partial_update(0, top, 480, 8)
            await asyncio.sleep(0.05)

    async def run(self):
        self.render()
        await asyncio.gather(self.touch_task(), self.screen_task(), self.wifi_task(),
                             self.player_task(), self.weather_task())
