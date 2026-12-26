"""Restart the Presto if it freezes, and record what it was doing.

A hardware watchdog is fed from a timer for as long as the main loop is alive.
The last activity is kept in a watchdog scratch register, which survives the
restart and costs no flash wear.
"""
import time

import machine

_CTRL = 0x400d8000  # RP2350 watchdog
_SCRATCH = _CTRL + 0x0c
_MAGIC = 0x57694900
_UPTIME = _CTRL + 0x10  # seconds run, also a scratch register
NAMES = ("running", "drawing", "decoding art", "connecting", "scanning Wi-Fi",
         "finding WiiMs", "phone setup")
RUNNING, DRAWING, DECODING, CONNECTING, SCANNING, FINDING, SETUP = range(7)
STALL_MS = 30000  # longest the main loop may stop before we give up on it
LOG = "crash.log"

_started = _beat = time.ticks_ms()
_timer = None


def mark(what):
    machine.mem32[_SCRATCH] = _MAGIC | what


def beat():
    global _beat
    now = time.ticks_ms()
    machine.mem32[_UPTIME] = time.ticks_diff(now, _started) // 1000
    _beat = now


def _feed(watchdog):
    if time.ticks_diff(time.ticks_ms(), _beat) < STALL_MS:
        watchdog.feed()


def _report():
    last = machine.mem32[_SCRATCH]
    if machine.reset_cause() == machine.WDT_RESET and last & 0xFFFFFF00 == _MAGIC:
        line = "restarted after a freeze while %s, %d s after start\n" % (
            NAMES[last & 0xFF], machine.mem32[_UPTIME])
        print(line)
        try:
            with open(LOG) as handle:
                old = handle.read()[-1000:]
        except OSError:
            old = ""
        with open(LOG, "w") as handle:
            handle.write(old + line)


def start():
    global _timer
    _report()
    mark(RUNNING)
    beat()
    watchdog = machine.WDT(timeout=8000)
    _timer = machine.Timer(period=1000, callback=lambda _: _feed(watchdog))


def stop():
    """Turn the watchdog off, so the board can be worked on over USB."""
    machine.mem32[_CTRL] &= ~(1 << 30)
    if _timer:
        _timer.deinit()
    machine.mem32[_SCRATCH] = 0


def restart():
    """A deliberate restart, not to be reported as a freeze."""
    machine.mem32[_SCRATCH] = 0
    machine.reset()
