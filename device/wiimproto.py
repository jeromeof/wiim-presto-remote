"""Pure parsing of the WiiM / LinkPlay HTTP API (runs on CPython and MicroPython)."""
import binascii

# getPlayerStatus "mode" values
SOURCES = {1: "AirPlay", 2: "DLNA", 10: "Network", 31: "Spotify", 32: "TIDAL",
           40: "Line In", 41: "Bluetooth", 43: "Optical", 47: "Line In 2",
           49: "HDMI", 51: "USB", 54: "Phono"}
_EMPTY = ("unknow", "unknown", "un_known", "none", "null")


def clean(value):
    """The WiiM sends 'unknow' for empty fields."""
    text = str(value or "").strip()
    return "" if text.lower() in _EMPTY else text


def unhex(value):
    try:
        return clean(binascii.unhexlify(value).decode("utf-8"))
    except (ValueError, TypeError, UnicodeError):
        return clean(value)


def _int(value):
    try:
        return int(value)
    except (ValueError, TypeError):
        return 0


def _not_url(text):
    return "" if "://" in text else text


def parse_status(status, meta=None):
    """Merge getPlayerStatus and getMetaInfo['metaData'] into one dict."""
    meta = meta or {}
    title = _not_url(clean(meta.get("title")) or unhex(status.get("Title")))
    artist = clean(meta.get("artist")) or unhex(status.get("Artist"))
    album = clean(meta.get("album")) or unhex(status.get("Album"))
    art = clean(meta.get("albumArtURI"))
    mode = _int(status.get("mode"))
    return {
        "state": status.get("status", "stop"),
        "title": title,
        "artist": artist,
        "album": album,
        "art": art if art.startswith(("http://", "https://")) else "",
        "mute": _int(status.get("mute")) == 1,
        "loop": _int(status.get("loop", 4)),
        "input": input_of(mode),
        "source": SOURCES.get(mode, "Network" if 10 <= mode < 20 else ""),
        "volume": _int(status.get("vol")),
        "position": _int(status.get("curpos")),
        "length": _int(status.get("totlen")),
    }


def parse_presets(data):
    """Return [(number, name), ...] sorted by preset number."""
    out = []
    for item in (data or {}).get("preset_list", []):
        number = _int(item.get("number"))
        if number > 0:
            out.append((number, clean(item.get("name")) or "Preset %d" % number))
    return sorted(out)


# ---- shuffle and repeat share one "loop mode" number on WiiM

_LOOPS = {0: (False, "all"), 1: (False, "one"), 2: (True, "all"), 3: (True, "off"), 4: (False, "off")}


def loop_flags(mode):
    """-> (shuffle, "off" | "all" | "one")."""
    return _LOOPS.get(mode, (False, "off"))


def loop_mode(shuffle, repeat):
    if shuffle:
        return 3 if repeat == "off" else 2
    return {"off": 4, "all": 0, "one": 1}[repeat]


def next_repeat(repeat):
    return {"off": "all", "all": "one", "one": "off"}[repeat]


# ---- inputs and outputs, by model (the devices don't report them reliably)

INPUT_NAMES = {"wifi": "Wi-Fi", "bluetooth": "Bluetooth", "line-in": "Line In",
               "optical": "Optical", "HDMI": "HDMI", "phono": "Phono", "udisk": "USB"}
OUTPUT_NAMES = {2: "Line Out", 1: "Optical", 3: "Coax", 8: "USB", 4: "Headphones", 7: "HDMI"}

# first match wins: (part of the getStatusEx "project", inputs, outputs)
_MODELS = (
    ("amp_ultra", ("wifi", "bluetooth", "line-in", "optical", "HDMI", "udisk"), (2, 8, 7)),
    ("ultra", ("wifi", "bluetooth", "line-in", "optical", "HDMI", "phono", "udisk"), (2, 1, 3, 8, 4)),
    ("amp", ("wifi", "bluetooth", "line-in", "optical", "HDMI", "udisk"), (2, 8)),
    ("bar", ("wifi", "bluetooth", "line-in", "optical", "HDMI"), ()),
    ("sound", ("wifi", "bluetooth", "line-in"), ()),
    ("light", ("wifi", "bluetooth"), ()),
    ("pro", ("wifi", "bluetooth", "line-in", "optical"), (2, 1, 3)),
    ("mini", ("wifi", "bluetooth", "line-in"), (2, 1)),
)


def _model(project):
    text = project.lower().replace(" ", "_")
    for part, inputs, outputs in _MODELS:
        if part in text:
            return inputs, outputs
    return ("wifi", "bluetooth", "line-in", "optical"), ()


def inputs_for(project):
    return _model(project)[0]


def outputs_for(project):
    return _model(project)[1]


def input_of(mode):
    """The switchmode name matching a getPlayerStatus mode."""
    return {40: "line-in", 41: "bluetooth", 43: "optical", 49: "HDMI", 51: "udisk",
            54: "phono"}.get(mode, "wifi")


def parse_output(data):
    """getNewAudioOutputHardwareMode -> output number (4 also means Bluetooth)."""
    if str(data.get("source")) == "1":
        return 0
    return _int(data.get("hardware"))
