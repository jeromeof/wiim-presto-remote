# WiiM Presto remote

A desk clock, weather display and WiiM remote for the Pimoroni Presto: album art and track
details, playback controls, presets, inputs and outputs. No phone, hub or cloud account.

| <img src="images/presto-art.png" width="240" alt="Album art"> | <img src="images/presto-controls.png" width="240" alt="Controls"> | <img src="images/presto-clock.png" width="240" alt="Clock, weather and presets"> |
| --- | --- | --- |

Prefer a round knob? See [WiiM circular remote](https://github.com/jeromeof/wiim-circular-remote).

## What to buy

- [Pimoroni Presto](https://shop.pimoroni.com/products/presto): 4" square 480x480 touch screen.
  About US$75 (December 2026).
- A USB data cable, and afterwards any USB charger of 1 A or more.
- A WiiM on the same network, and 2.4 GHz Wi-Fi.

## Load the app

The Presto comes with Pimoroni's MicroPython. If yours no longer has it, install it from
[Pimoroni's releases](https://github.com/pimoroni/presto/releases). Then:

```sh
pip install mpremote
git clone https://github.com/jeromeof/wiim-presto-remote
cd wiim-presto-remote
tools/deploy.sh
```

This replaces `main.py` on the Presto.

## Pairing: Wi-Fi and your WiiM

With no Wi-Fi saved, the screen shows a QR code. Scan it with your phone (or join the
hotspot with the password on screen), then fill in your network. It then searches for WiiMs,
so there are no IP addresses to type.

| Setup | Choose a WiiM |
| --- | --- |
| <img src="images/presto-pairing.png" width="240" alt="Setup screen with QR code"> | <img src="images/presto-choose-wiim.png" width="240" alt="List of WiiMs"> |

## Using it

| Clock and weather | New song: details | 10 seconds later |
| --- | --- | --- |
| <img src="images/presto-home.png" width="240" alt="Large clock and weather"> | <img src="images/presto-details.png" width="240" alt="Album art with track details"> | <img src="images/presto-art.png" width="240" alt="Album art only"> |

| Controls | Favourites | Choose a WiiM |
| --- | --- | --- |
| <img src="images/presto-controls.png" width="240" alt="Playback controls"> | <img src="images/presto-presets.png" width="240" alt="Favourites"> | <img src="images/presto-choose-wiim.png" width="240" alt="List of WiiMs"> |

| More | Input | Output |
| --- | --- | --- |
| <img src="images/presto-more.png" width="240" alt="More options"> | <img src="images/presto-inputs.png" width="240" alt="Inputs"> | <img src="images/presto-outputs.png" width="240" alt="Outputs"> |

| Sleep timer | Controls when nothing is playing |
| --- | --- |
| <img src="images/presto-timer.png" width="240" alt="Sleep timer"> | <img src="images/presto-clock.png" width="240" alt="Clock, weather and presets"> |

A new song shows its details for 10 seconds, then only the album art. Tap the art to bring the
details back, and tap again for playback controls, **Favourites** (the WiiM's presets),
**Switch WiiM** and **More** (mute, shuffle, repeat, input, output and sleep timer).
Swiping left or right also moves to the next WiiM.

## Weather and time

Weather comes from [Open-Meteo](https://open-meteo.com/) for the town you enter at setup.
Wi-Fi details are stored unencrypted on the device.
