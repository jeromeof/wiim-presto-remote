"""Settings stored on the device in config.json (never in the repository)."""
import json
import os

PATH = "config.json"
DEFAULTS = {"networks": [], "device": {}, "known": [], "city": "", "place": None, "units": "metric",
            "brightness": 0.5, "offset": 0}
MAX_NETWORKS = 5


def load(path=PATH):
    data = dict(DEFAULTS)
    data["networks"], data["device"], data["known"] = [], {}, []
    try:
        with open(path) as handle:
            data.update(json.load(handle))
    except (OSError, ValueError):
        _import_secrets(data)
    return data


def _import_secrets(data):
    """First run: take over an existing Presto secrets.py."""
    try:
        import secrets
    except ImportError:
        return
    ssid = getattr(secrets, "WIFI_SSID", "")
    if ssid:
        add_network(data, ssid, getattr(secrets, "WIFI_PASSWORD", ""))
    ip = getattr(secrets, "WIIM_IP", "")
    if ip:
        data["device"] = {"name": "", "ip": ip}


def save(data, path=PATH):
    with open(path + ".tmp", "w") as handle:
        json.dump(data, handle)
    os.rename(path + ".tmp", path)


def add_network(data, ssid, password):
    """Newest first; replaces an entry with the same name."""
    rest = [n for n in data["networks"] if n["ssid"] != ssid]
    data["networks"] = ([{"ssid": ssid, "password": password}] + rest)[:MAX_NETWORKS]
