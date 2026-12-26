# WiiM Presto remote

**[Read the guide, with screenshots](index.md).**

A desk clock, weather display and WiiM remote for the
[Pimoroni Presto](https://shop.pimoroni.com/products/presto).

- Large clock, date and weather
- Album art, title, artist and progress for whatever the WiiM is playing
- Play/pause, previous, next, volume and your WiiM presets as Favourites
- Mute, shuffle, repeat, input, output and sleep timer (under **More**)
- Swipe left or right to switch to another WiiM
- Finds WiiM devices on your network and follows them if their IP address changes
- Set up Wi-Fi, town and brightness from your phone

This is an independent project, not affiliated with WiiM, Linkplay or Pimoroni.

## Install

You need a Presto running Pimoroni's MicroPython firmware and a USB cable.

```sh
pip install mpremote
./tools/deploy.sh          # or: PORT=/dev/cu.usbmodemXXXX ./tools/deploy.sh
```

This replaces `main.py` on the Presto.

## First run

The Presto shows a QR code. Scan it (or join the `Presto-Setup` network with the
password on screen), open <http://192.168.4.1>, and enter your Wi-Fi details and
town. After it restarts, pick your WiiM from the list.

An existing Presto `secrets.py` is imported on first run.

## Using it

The resting screen is a large clock with the weather. While music with artwork is
playing it shows the artwork instead:

1. A new song shows the title, artist, album and time for 10 seconds, then only the artwork.
2. Tap the artwork to bring those details back.
3. Tap again for the controls, which hide after 10 seconds.

| With the controls up | Tap |
| --- | --- |
| Your presets | **Favourites** |
| A different WiiM | **Switch WiiM**, or swipe left or right |
| Mute, shuffle, repeat, input, output, sleep timer | **More** |
| Wi-Fi, town or brightness | **More**, then **Wi-Fi and settings** |
| The big clock | the time, top left |

## Watchdog

A watchdog restarts the Presto if it ever stops responding, and notes what it was
doing in `crash.log` (`mpremote cat :crash.log`).
## Privacy

Settings, including Wi-Fi passwords, are stored unencrypted in `config.json` on
the Presto. Your town name is sent to [Open-Meteo](https://open-meteo.com/) to
get the weather and local time, and the time comes from NTP. WiiM devices use
self-signed certificates, so their HTTPS certificates are not verified.
The phone setup page is served only over the Presto's password-protected hotspot.

## Development

```sh
python3 -m unittest discover -s tests          # logic tests, no hardware needed
python3 tools/screenshot.py shots wait:30 shot:screen    # screenshot a connected Presto
```

## Credits

Weather data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0, free for
non-commercial use). `device/Roboto-Medium.af` is Roboto (Apache 2.0), converted
for PicoVector and distributed by [Pimoroni](https://github.com/pimoroni/presto).

## Licence

An independent project, not affiliated with WiiM, Linkplay or Pimoroni. MIT licence; see [third-party notices](THIRD_PARTY.md).
