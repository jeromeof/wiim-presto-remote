"""Phone setup: a temporary hotspot with a settings page."""
import asyncio
import network
import os
import socket

import forms
import settings

IP = "192.168.4.1"
SSID = "Presto-Setup"


def new_password():
    letters = "abcdefghjkmnpqrstuvwxyz23456789"
    return "".join(letters[b % len(letters)] for b in os.urandom(10))


class Portal:
    def __init__(self, config, ssids, on_saved):
        self.config, self.ssids, self.on_saved = config, ssids, on_saved
        self.password = new_password()
        self.server = self.dns = None

    async def start(self):
        station = network.WLAN(network.STA_IF)
        station.disconnect()  # so the page is only reachable over the hotspot
        self.ap = network.WLAN(network.AP_IF)
        self.ap.config(essid=SSID, password=self.password)
        self.ap.active(True)
        self.server = await asyncio.start_server(self._serve, "0.0.0.0", 80)
        self.dns = asyncio.create_task(self._dns())

    async def _dns(self):
        """Answer every name with our address so phones open the page."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setblocking(False)
        sock.bind(("0.0.0.0", 53))
        try:
            while True:
                try:
                    query, sender = sock.recvfrom(512)
                    end = query.index(b"\0", 12) + 5
                    reply = (query[:2] + b"\x81\x80\x00\x01\x00\x01\x00\x00\x00\x00" + query[12:end]
                             + b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04"
                             + bytes(int(x) for x in IP.split(".")))
                    sock.sendto(reply, sender)
                except (OSError, ValueError):
                    await asyncio.sleep(0.1)
        finally:
            sock.close()

    async def _serve(self, reader, writer):
        try:
            await asyncio.wait_for(self._handle(reader, writer), 10)
        except Exception as error:
            print("portal:", error)
        finally:
            writer.close()
            await writer.wait_closed()  # this is what closes it on MicroPython

    async def _handle(self, reader, writer):
        request = (await reader.readline()).split()
        length, host = 0, ""
        while True:
            line = await reader.readline()
            if line in (b"\r\n", b""):
                break
            key, _, value = line.decode().partition(":")
            if key.lower() == "content-length":
                length = int(value)
            elif key.lower() == "host":
                host = value.strip()
        error, saved = "", False
        if len(request) > 1 and request[0] == b"POST" and host == IP and 0 < length < 2000:
            body = (await reader.readexactly(length)).decode()
            error = forms.apply(self.config, forms.parse_form(body))
            saved = not error
        if host != IP:  # captive-portal probe
            head, page = "302 Found\r\nLocation: http://%s/" % IP, ""
        elif saved:
            settings.save(self.config)
            head, page = "200 OK", "<meta name=viewport content='width=device-width'><h1>Saved</h1>Presto is restarting."
        else:
            head, page = "200 OK", forms.page(self.config, self.ssids, error)
        data = page.encode()
        writer.write(("HTTP/1.1 %s\r\nContent-Type: text/html; charset=utf-8\r\n"
                      "Content-Length: %d\r\nConnection: close\r\n\r\n" % (head, len(data))).encode() + data)
        await writer.drain()
        if saved:
            self.on_saved()
