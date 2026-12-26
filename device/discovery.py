"""Find WiiM devices.

Some WiiMs only answer mDNS and others only SSDP, so both are asked.
"""
import struct

SERVICE = ("_linkplay", "_tcp", "local")
ADDRESS = ("224.0.0.251", 5353)
SSDP_ADDRESS = ("239.255.255.250", 1900)
SSDP_QUERY = (b'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: "ssdp:discover"\r\n'
              b"MX: 2\r\nST: urn:schemas-upnp-org:device:MediaRenderer:1\r\n\r\n")


def build_query():
    name = b"".join(bytes([len(p)]) + p.encode() for p in SERVICE) + b"\0"
    # One PTR question, asking for a unicast reply
    return struct.pack(">6H", 0, 0, 1, 0, 0, 0) + name + struct.pack(">2H", 12, 0x8001)


def _name(data, pos):
    """Read a DNS name. Returns (labels, position after the name)."""
    labels, end, jumps = [], None, 0
    while True:
        length = data[pos]
        if length & 0xC0 == 0xC0:
            jumps += 1
            if jumps > 10:
                raise ValueError("pointer loop")
            if end is None:
                end = pos + 2
            pos = ((length & 0x3F) << 8) | data[pos + 1]
            continue
        pos += 1
        if not length:
            break
        labels.append(data[pos:pos + length].decode("utf-8"))
        pos += length
    return labels, pos if end is None else end


def parse_instances(data):
    """Instance names (the device names) from PTR answers in a reply."""
    found = []
    try:
        _, _, questions, answers, authority, extra = struct.unpack(">6H", data[:12])
        pos = 12
        for _ in range(questions):
            pos = _name(data, pos)[1] + 4
        for _ in range(answers + authority + extra):
            owner, pos = _name(data, pos)
            kind, _, _, size = struct.unpack(">HHIH", data[pos:pos + 10])
            pos += 10
            if kind == 12 and tuple(x.lower() for x in owner) == SERVICE:
                target = _name(data, pos)[0]
                if target:
                    found.append(target[0])
            pos += size
    except (ValueError, IndexError, UnicodeError, struct.error):
        pass
    return found


async def _listen(seconds):
    """Ask both ways. Returns ({ip: name} from mDNS, {ip, ...} from SSDP)."""
    import asyncio
    import socket
    socks, named, other = [], {}, set()
    try:
        for address, query in ((ADDRESS, build_query()), (SSDP_ADDRESS, SSDP_QUERY)):
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setblocking(False)
            sock.bind(("0.0.0.0", 0))
            socks.append((sock, socket.getaddrinfo(*address)[0][-1], query))
        for step in range(int(seconds * 20)):
            for index, (sock, target, query) in enumerate(socks):
                if step % 25 == 0:  # ask again: some devices miss a query
                    sock.sendto(query, target)
                try:
                    while True:
                        data, sender = sock.recvfrom(1500)
                        if index:
                            other.add(sender[0])
                        else:
                            for name in parse_instances(data):
                                named[sender[0]] = name
                except OSError:
                    pass
            await asyncio.sleep(0.05)
    finally:
        for sock, _, _ in socks:
            sock.close()
    return named, other


async def discover(ask, seconds=3):
    """Return [{'name':..., 'ip':...}] sorted by name.

    ask(ip) returns getStatusEx; it filters out SSDP replies from TVs etc.
    """
    import asyncio
    named, other = await _listen(seconds)

    async def check(ip):
        try:
            named[ip] = (await ask(ip))["DeviceName"]
        except Exception:
            pass

    for ip in sorted(other):
        if ip not in named:  # one at a time: each TLS connection needs a lot of memory
            await check(ip)
    return sorted(({"name": n, "ip": i} for i, n in named.items()), key=lambda d: d["name"].lower())


async def describe(found, ask):
    """Add model and uuid, ask whether each is playing, and drop speakers that
    belong to another WiiM's group (surrounds, followers)."""
    devices = []
    for device in found:
        try:
            info = await ask(device["ip"], "getStatusEx")
            if str(info.get("group")) == "1":
                continue
            entry = {"name": device["name"], "ip": device["ip"], "uuid": info.get("uuid", ""),
                     "model": info.get("project", ""), "playing": False}
            status = await ask(device["ip"], "getPlayerStatus")
            entry["playing"] = status.get("status") == "play"
        except Exception:
            continue
        devices.append(entry)
    return devices


def neighbour(devices, uuid, step):
    """The next (step=1) or previous (step=-1) device after the current one."""
    if not devices:
        return None
    ids = [d.get("uuid") for d in devices]
    if uuid not in ids:
        return devices[0]
    if len(devices) == 1:
        return None
    return devices[(ids.index(uuid) + step) % len(devices)]
