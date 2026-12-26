"""Control one WiiM over its HTTPS API."""
import gc
import json
import http
import wiimproto


class Wiim:
    def __init__(self, ip=""):
        self.ip = ip
        self.link = http.Persistent()

    async def _raw(self, command):
        if not self.ip:
            raise OSError("no device")
        return await self.link.get(self.ip, "/httpapi.asp?command=" + command)

    async def _json(self, command):
        return json.loads(await self._raw(command))

    async def status(self):
        return await self._json("getPlayerStatus")

    async def meta(self):
        try:
            return (await self._json("getMetaInfo")).get("metaData") or {}
        except ValueError:  # some sources reply with plain text
            return {}

    async def presets(self):
        try:
            return wiimproto.parse_presets(await self._json("getPresetInfo"))
        except ValueError:
            return []

    async def name(self):
        return (await self._json("getStatusEx")).get("DeviceName", "")

    async def sleep_left(self):
        """Seconds until the sleep timer stops the device; 0 if off."""
        try:
            return max(0, int(await self._raw("getShutdown")))
        except ValueError:
            return 0

    async def output(self):
        try:
            return wiimproto.parse_output(await self._json("getNewAudioOutputHardwareMode"))
        except ValueError:
            return 0

    async def command(self, action, value=None):
        commands = {"toggle": "setPlayerCmd:onepause", "next": "setPlayerCmd:next",
                    "prev": "setPlayerCmd:prev", "volume": "setPlayerCmd:vol:%s",
                    "preset": "MCUKeyShortClick:%s", "mute": "setPlayerCmd:mute:%d",
                    "loop": "setPlayerCmd:loopmode:%d", "input": "setPlayerCmd:switchmode:%s",
                    "output": "setAudioOutputHardwareMode:%d", "sleep": "setShutdown:%d"}
        text = commands[action]
        await self._raw(text % value if value is not None else text)


async def ask(ip, command="getStatusEx"):
    """One request to any address, on a throwaway connection."""
    link = http.Persistent()
    try:
        return json.loads(await link.get(ip, "/httpapi.asp?command=" + command, 6))
    finally:
        link.close()
        gc.collect()  # free the TLS buffers before the next one
