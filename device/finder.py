"""Keep track of the chosen WiiM even when its IP address changes."""


async def identify(ask, ip):
    """ask(ip) returns getStatusEx as a dict. -> {'ip','uuid','name'} or None."""
    try:
        info = await ask(ip)
        return {"ip": ip, "uuid": info.get("uuid", ""), "name": info.get("DeviceName", ""),
                "model": info.get("project", "")}
    except Exception:
        return None


def same(saved, found):
    """The uuid is permanent; the name is the fallback for older settings."""
    if saved.get("uuid"):
        return saved["uuid"] == found["uuid"]
    if saved.get("name"):
        return saved["name"] == found["name"]
    return saved.get("ip") == found["ip"]


async def locate(saved, ask, discover):
    """Where is the saved device now? Returns its identity or None."""
    if not saved:
        return None
    if saved.get("ip"):
        found = await identify(ask, saved["ip"])
        if found and same(saved, found):
            return found
    candidates = await discover()
    # likeliest first, so usually only one device has to be asked
    candidates.sort(key=lambda d: d["name"] != saved.get("name"))
    for device in candidates:
        found = await identify(ask, device["ip"])
        if found and same(saved, found):
            return found
    return None
