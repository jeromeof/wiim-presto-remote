"""Presto WiiM Remote: clock, weather, album art and playback control."""
import asyncio
import sys
import time

import guard

try:
    guard.start()
    from app import App
    application = App()
    asyncio.run(application.run())
except KeyboardInterrupt:
    guard.stop()
    raise
except Exception as error:
    sys.print_exception(error)
    time.sleep(5)
    guard.restart()
