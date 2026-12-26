"""Wi-Fi: join whichever saved network is in range."""
import asyncio
import network

station = network.WLAN(network.STA_IF)


def connected():
    return station.isconnected()


def scan():
    """Visible network names, strongest first."""
    station.active(True)
    names = []
    for entry in sorted(station.scan(), key=lambda e: -e[3]):
        try:
            name = entry[0].decode("utf-8")
        except UnicodeError:
            continue
        if name and name not in names:
            names.append(name)
    return names


async def connect(networks, seconds=15):
    """Try each saved network, visible ones first. Returns the name joined, or ''."""
    station.active(True)
    try:
        station.config(pm=0xa11140)  # no power saving: far fewer dropouts
    except (OSError, ValueError):
        pass
    try:
        visible = scan()
    except OSError:
        visible = []
    # hidden networks don't show in a scan, so those are still tried, last
    ordered = sorted(networks, key=lambda n: visible.index(n["ssid"]) if n["ssid"] in visible else 999)
    for entry in ordered:
        station.disconnect()
        station.connect(entry["ssid"], entry["password"])
        for _ in range(seconds * 4):
            if station.isconnected():
                return entry["ssid"]
            if station.status() < 0:
                break
            await asyncio.sleep(0.25)
    station.disconnect()
    return ""
