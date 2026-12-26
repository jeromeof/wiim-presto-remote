"""What each screen looks like. `app` supplies the state."""
import time

import wiimproto
from ui import W, H, BG, PANEL, BUTTON, WHITE, SOFT, ACCENT

DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December")


def home(c, app):
    """The resting screen: nothing but time and weather. Tap for controls."""
    date = big_time(c, app, 200)
    c.text(date, W // 2, 252, 38, SOFT, W, "center")
    weather = app.weather
    if weather:
        c.degrees(weather["temp"], 20, 388, 140, ACCENT)
        c.text(weather["text"], 228, 320, 40, WHITE, 244)
        c.text("High %d   Low %d" % (weather["high"], weather["low"]), 228, 358, 30, SOFT, 244)
        if weather["rain"] is not None:
            c.text("Rain %d%%" % weather["rain"], 228, 392, 30, SOFT, 244)
    else:
        c.text(app.weather_note, W // 2, 340, 24, SOFT, 460, "center")

    track = app.track
    if app.config["device"] and not app.online:
        line, color = (app.config["device"].get("name") or "WiiM") + " not reachable", ACCENT
    elif track.get("state") == "play":
        line = " - ".join(x for x in (track.get("title"), track.get("artist")) if x)
        line, color = line or track.get("source", ""), SOFT
    else:
        line, color = "", SOFT
    c.text(line, W // 2, 452, 26, color, 456, "center")
    c.target(0, 0, W, H, ("controls",))


def clock_text(app):
    t = app.local_time()
    return "%02d:%02d" % (t[3], t[4])


def transport(c, app, y, h):
    playing = app.track.get("state") == "play"
    for x, w, action, icon in ((8, 80, ("volume", -5), "quieter"), (96, 88, ("prev",), "prev"),
                               (192, 96, ("toggle",), "pause" if playing else "play"),
                               (296, 88, ("next",), "next"), (392, 80, ("volume", 5), "louder")):
        c.button(x, y, w, h, action, icon=icon)


def device_bar(c, app):
    name = app.config["device"].get("name") or "Choose a WiiM"
    c.text(name, 12, 28, 22, SOFT if app.online else ACCENT, 250)
    c.target(0, 0, 280, 42, ("devices",))
    c.button(392, 4, 82, 36, ("menu",), "More", size=20)
    if app.track.get("state") == "play":
        c.button(284, 4, 100, 36, ("show", "playing"), "Playing", size=20)


def big_time(c, app, baseline):
    t = app.local_time()
    text = clock_text(app) if app.time_ok else "--:--"
    size = 230
    while c.width(text, size) > 464:
        size -= 6
    c.text(text, W // 2, baseline, size, WHITE, W, "center")
    return "%s %d %s" % (DAYS[t[6]], t[2], MONTHS[t[1] - 1]) if app.time_ok else ""


def clock(c, app):
    device_bar(c, app)
    date = big_time(c, app, 182)
    c.text(date, W // 2, 218, 30, SOFT, W, "center")

    weather = app.weather
    if weather:
        c.degrees(weather["temp"], 12, 308, 116, ACCENT)
        c.text(weather["text"], 212, 260, 34, WHITE, 260)
        c.text("High %d   Low %d" % (weather["high"], weather["low"]), 212, 292, 27, SOFT, 260)
        rain = "" if weather["rain"] is None else "  Rain %d%%" % weather["rain"]
        c.text(app.config["place"]["name"] + rain, 212, 318, 22, SOFT, 260)
    else:
        c.text(app.weather_note, W // 2, 280, 24, SOFT, 460, "center")

    for index, (number, name) in enumerate(app.presets[:4]):
        x, y = 8 + (index % 2) * 236, 330 + (index // 2) * 48
        c.button(x, y, 228, 42, ("preset", number), name, size=22)
    transport(c, app, 428, 48)


def playing(c, app):
    track = app.track
    level = app.level()
    has_art = app.draw_art(level == "art")
    if has_art and level == "art":
        c.target(0, 0, W, H, ("reveal",))
        return
    title = track.get("title") or track.get("source") or "Playing"
    artist = track.get("artist", "")
    controls = level == "controls" or not has_art

    c.box(0, 0, W, 48, BG)
    c.text(clock_text(app), 10, 38, 44, WHITE, 140)
    if app.weather:
        c.degrees(app.weather["temp"], 146, 38, 44, ACCENT)
    c.text(app.config["device"].get("name", ""), 470, 30, 20, SOFT, 220, "right")
    if controls:
        c.target(0, 0, 230, 56, ("show", "home"))
        c.target(240, 0, 240, 56, ("devices",))

    if not has_art:
        c.text(title, W // 2, 190, 44, WHITE, 450, "center")
        c.text(artist, W // 2, 234, 30, SOFT, 450, "center")

    top = 300 if controls else 392
    c.box(0, top, W, H - top, PANEL)
    # without art the title is already in the middle of the screen
    c.text(title if has_art else track.get("source", ""), 12, top + 36, 34, WHITE, 456)
    line = artist if has_art else ""
    if has_art and track.get("album"):
        line = (artist + " - " if artist else "") + track["album"]
    c.text(line, 12, top + 66, 23, SOFT, 456)
    progress(c, app, top + 76)
    if controls:
        transport(c, app, top + 90, 54)
        c.button(8, top + 148, 142, 30, ("presets",), "Favourites", size=20)
        c.button(158, top + 148, 150, 30, ("devices",), "Switch WiiM", size=20)
        c.button(316, top + 148, 74, 30, ("menu",), "More", size=20)
        volume = "Muted" if track.get("mute") else "Vol %d" % track.get("volume", 0)
        c.text(volume, 472, top + 171, 20, SOFT, 76, "right")
    else:
        c.target(0, 0, W, H, ("controls",))


def progress(c, app, y):
    length = app.track.get("length", 0)
    c.box(12, y, 456, 6, BUTTON)
    if length > 0:
        c.box(12, y, max(1, min(456, 456 * app.position() // length)), 6, ACCENT)


def presets(c, app):
    c.text("Favourites", 12, 34, 30)
    c.button(372, 4, 100, 40, ("back",), "Back", size=22)
    if not app.presets:
        c.text("No presets saved on this WiiM", W // 2, 240, 26, SOFT, 460, "center")
    for index, (number, name) in enumerate(app.presets[:12]):
        x, y = 8 + (index % 2) * 236, 56 + (index // 2) * 70
        c.button(x, y, 228, 62, ("preset", number), name, size=22)


def heading(c, title, back):
    c.text(title, 12, 34, 30, WHITE, 340)
    c.button(372, 4, 100, 40, back, "Back", size=22)


def toggle(c, x, y, w, on, action, label):
    c.button(x, y, w, 58, action, label, size=24,
             color=ACCENT if on else BUTTON, ink=BG if on else WHITE)


def devices(c, app):
    heading(c, "Choose a WiiM", ("back",))
    for index, device in enumerate(app.found[:6]):
        y = 56 + index * 60
        current = device.get("uuid") == app.config["device"].get("uuid")
        c.button(8, y, 464, 54, ("select", device["ip"]), color=ACCENT if current else BUTTON)
        ink = BG if current else WHITE
        c.text(device["name"], 22, y + 36, 28, ink, 330)
        if device.get("playing"):
            c.text("Playing", 458, y + 35, 22, ink if current else ACCENT, 100, "right")
    if not app.found:
        c.text("Searching..." if app.searching else "No WiiM found on this network",
               W // 2, 220, 28, SOFT, 460, "center")
    c.button(8, 420, 464, 52, ("scan",), "Searching..." if app.searching else "Search again")


def menu(c, app):
    heading(c, app.config["device"].get("name") or "More", ("back",))
    track = app.track
    shuffle, repeat = wiimproto.loop_flags(track.get("loop", 4))
    toggle(c, 8, 56, 150, track.get("mute"), ("mute",), "Mute")
    toggle(c, 165, 56, 150, shuffle, ("shuffle",), "Shuffle")
    toggle(c, 322, 56, 150, repeat != "off", ("repeat",), "Repeat one" if repeat == "one" else "Repeat")

    y = 124
    model = app.config["device"].get("model", "")
    rows = [(("inputs",), "Input", wiimproto.INPUT_NAMES.get(track.get("input"), ""))]
    if wiimproto.outputs_for(model):
        rows.append((("outputs",), "Output", wiimproto.OUTPUT_NAMES.get(app.output, "Bluetooth" if app.output == 0 else "")))
    left = app.sleep_left
    rows.append((("timer",), "Sleep timer", "%d min" % ((left + 59) // 60) if left else "Off"))
    rows.append((("devices",), "Change WiiM", ""))
    rows.append((("setup",), "Wi-Fi and settings (phone)", ""))
    for action, label, value in rows:
        c.button(8, y, 464, 56, action)
        c.text(label, 22, y + 37, 26, WHITE, 300)
        c.text(value, 458, y + 37, 24, ACCENT, 140, "right")
        y += 62
    c.text("%s   %s" % (app.ssid or "No Wi-Fi", app.config["device"].get("ip", "")), W // 2, 472, 19, SOFT, 460, "center")


def chooser(c, app, title, action, items, current):
    heading(c, title, ("menu",))
    for index, (value, label) in enumerate(items):
        x, y = 8 + (index % 2) * 236, 60 + (index // 2) * 86
        toggle_on = value == current
        c.button(x, y, 228, 76, (action, value), label, size=28,
                 color=ACCENT if toggle_on else BUTTON, ink=BG if toggle_on else WHITE)


def inputs(c, app):
    model = app.config["device"].get("model", "")
    items = [(v, wiimproto.INPUT_NAMES[v]) for v in wiimproto.inputs_for(model)]
    chooser(c, app, "Input", "input", items, app.track.get("input"))


def outputs(c, app):
    model = app.config["device"].get("model", "")
    items = [(v, wiimproto.OUTPUT_NAMES[v]) for v in wiimproto.outputs_for(model)]
    chooser(c, app, "Output", "output", items, app.output)


def timer(c, app):
    items = [(0, "Off")] + [(m * 60, "%d min" % m) for m in (15, 30, 45, 60, 90)]
    chooser(c, app, "Sleep timer", "sleep", items, 0 if not app.sleep_left else None)


def setup(c, app):
    c.text("Set up with your phone", W // 2, 36, 30, WHITE, 470, "center")
    if not app.portal:
        c.text("Starting...", W // 2, 240, 28, SOFT, 400, "center")
        return
    app.draw_qr(130, 52, 220)
    c.text("1. Scan, or join Wi-Fi", 24, 308, 26, SOFT)
    c.text("Presto-Setup", 24, 340, 30, WHITE)
    c.text("Password: " + app.portal.password, 24, 374, 30, ACCENT)
    c.text("2. Open http://192.168.4.1", 24, 408, 26, SOFT)
    if app.config["networks"]:
        c.button(140, 424, 200, 48, ("cancel",), "Cancel")


def message(c, app):
    c.text(app.note, W // 2, 240, 30, WHITE, 460, "center")
