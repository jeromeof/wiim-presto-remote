"""Run the deployed app, perform steps and save screenshots as PNG.

usage: python tools/screenshot.py OUTDIR "wait:20" "shot:clock" "act:('menu',)" "eval:app.track"
"""
import ast
import base64
import os
import struct
import subprocess
import sys
import tempfile
import zlib


def png(path, raw, size=480):
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        for x in range(size):
            v = (raw[(y * size + x) * 2] << 8) | raw[(y * size + x) * 2 + 1]
            r, g, b = v >> 11, (v >> 5) & 63, v & 31
            rows += bytes((r * 255 // 31, g * 255 // 63, b * 255 // 31))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    with open(path, "wb") as out:
        out.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">2I5B", size, size, 8, 2, 0, 0, 0))
                  + chunk(b"IDAT", zlib.compress(bytes(rows))) + chunk(b"IEND", b""))


def main():
    outdir, steps = sys.argv[1], []
    for arg in sys.argv[2:]:
        kind, _, value = arg.partition(":")
        if kind == "wait":
            value = float(value)
        elif kind == "act":
            value = ast.literal_eval(value)
        steps.append((kind, value))
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(os.path.dirname(__file__), "device_shot.py")) as src:
        code = "STEPS = %r\n" % steps + src.read()
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as script:
        script.write(code)
    command = [os.environ.get("MPREMOTE", "mpremote")]
    if os.environ.get("PORT"):
        command += ["connect", os.environ["PORT"]]
    process = subprocess.Popen(command + ["run", script.name], stdout=subprocess.PIPE, text=True, errors="replace")
    name, chunks = None, []
    for line in process.stdout:
        line = line.rstrip("\r\n")
        if line.startswith("@@BEGIN"):
            name, chunks = line.split()[1], []
        elif line == "@@END":
            png(os.path.join(outdir, name + ".png"), b"".join(base64.b64decode(c) for c in chunks))
            print("saved", name)
            name = None
        elif name:
            chunks.append(line)
        else:
            print(line.replace("@@EVAL ", "= "))
    os.unlink(script.name)
    sys.exit(process.wait())


if __name__ == "__main__":
    main()
