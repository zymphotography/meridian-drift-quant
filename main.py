"""Sandbox entrypoint for the Meridian Drift Quant race entry.

The make.fun harness runs this file offline, twice, and expects a
byte-identical copy of the bind receipt at /output/PREDICTED.json.
All live trading happens outside the sandbox in bot.py; nothing here
touches the network or reads any secret.
"""

import os
import shutil
import sys


def locate_bind_file():
    # The harness mounts the repository at /bot, but a plain checkout
    # run should also work, so fall back to this file's directory.
    candidates = [
        "/bot/PREDICTED.json",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "PREDICTED.json"),
        os.path.join(os.getcwd(), "PREDICTED.json"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def main():
    source = locate_bind_file()
    if source is None:
        print("PREDICTED.json not found", file=sys.stderr)
        return 1
    os.makedirs("/output", exist_ok=True)
    shutil.copyfile(source, "/output/PREDICTED.json")
    print("bind receipt copied from", source)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
