# Runs on the Presto (via tools/screenshot.py): runs the app and dumps screens.
import asyncio
import binascii
import sys
import guard
from app import App

app = App()


def dump(name):
    data = memoryview(app.presto.display)
    print("@@BEGIN", name)
    for i in range(0, len(data), 3072):
        sys.stdout.write(binascii.b2a_base64(data[i:i + 3072]))
    print("@@END")


async def script():
    for step in STEPS:
        kind, value = step
        if kind == "wait":
            await asyncio.sleep(value)
        elif kind == "act":
            await app.act(value)
        elif kind == "shot":
            app.render()
            dump(value)
        elif kind == "await":
            await eval(value)
        elif kind == "eval":
            print("@@EVAL", eval(value))


async def main():
    task = asyncio.create_task(app.run())
    await script()
    task.cancel()
    guard.stop()  # nothing feeds the watchdog once the app stops


asyncio.run(main())
