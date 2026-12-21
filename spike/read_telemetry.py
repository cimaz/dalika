#!/usr/bin/env python3
"""Spike, Phase 1: speed, rpm and gear from the shared memory of scs-sdk-plugin.

Standard library only. Runs on the game's PC, on Windows or Linux:

    python read_telemetry.py              live reading, Ctrl+C to stop
    python read_telemetry.py --once       one reading, then exit (code 0 = OK)
    python read_telemetry.py --lang el    messages in Greek

The offsets belong to layout revision 12 (scs-sdk-plugin v1.12.1).
"""

import argparse
import mmap
import struct
import sys
import time

MAP_SIZE = 32 * 1024
WINDOWS_NAME = "Local\\SCSTelemetry"
LINUX_PATH = "/dev/shm/SCSTelemetry"
SUPPORTED_REVISION = 12
GAMES = {1: "ETS2", 2: "ATS"}
STALE_AFTER = 3.0  # seconds without a new frame

TEXTS = {
    "en": {
        "line": "gear {dashboard:>3} (gearbox {gearbox})",
        "connected": "Connected: {game}, telemetry {major}.{minor}, plugin revision {revision}",
        "unknown_game": "unknown game",
        "waiting": "Waiting for the game...",
        "not_found": "No active plugin found. Is the game running? Did you click OK on the SDK message?",
        "wrong_revision": "The plugin has revision {found}, but this script only knows {known}. "
                          "The numbers would be wrong, so it is stopping.",
        "paused": "PAUSED",
        "stale": "FROZEN DATA",
        "bad_hz": "--hz must be greater than 0",
    },
    "el": {
        "line": "σχέση {dashboard:>3} (κιβώτιο {gearbox})",
        "connected": "Συνδέθηκε: {game}, telemetry {major}.{minor}, plugin revision {revision}",
        "unknown_game": "άγνωστο παιχνίδι",
        "waiting": "Περιμένω το παιχνίδι...",
        "not_found": "Δεν βρέθηκε ενεργό plugin. Τρέχει το παιχνίδι; Πάτησες ΟΚ στο μήνυμα του SDK;",
        "wrong_revision": "Το plugin έχει revision {found}, το script ξέρει μόνο την {known}. "
                          "Τα νούμερα θα ήταν λάθος, σταματάω.",
        "paused": "ΠΑΥΣΗ",
        "stale": "ΠΑΓΩΜΕΝΑ ΔΕΔΟΜΕΝΑ",
        "bad_hz": "το --hz πρέπει να είναι μεγαλύτερο από 0",
    },
}

# name: (offset, struct type), all little-endian
FIELDS = {
    "sdk_active": (0, "<?"),
    "paused": (4, "<?"),
    "time": (8, "<Q"),
    "revision": (40, "<I"),
    "sdk_major": (44, "<I"),
    "sdk_minor": (48, "<I"),
    "game": (52, "<I"),
    "gear": (504, "<i"),            # gear in the gearbox
    "gear_dashboard": (508, "<i"),  # gear shown on the dashboard
    "rpm_max": (740, "<f"),
    "speed": (948, "<f"),           # m/s, negative in reverse
    "rpm": (952, "<f"),
}


def open_map():
    """Opens the memory, or returns None if it does not exist yet (Linux only)."""
    if sys.platform == "win32":
        # If the game is not running, Windows creates empty memory here and the plugin
        # attaches to it later. So it needs the full size and NOT ACCESS_READ: read-only
        # memory would stop the plugin from writing. We never write to it ourselves.
        return mmap.mmap(-1, MAP_SIZE, tagname=WINDOWS_NAME)
    try:
        with open(LINUX_PATH, "rb") as f:
            return mmap.mmap(f.fileno(), MAP_SIZE, access=mmap.ACCESS_READ)
    except (FileNotFoundError, ValueError):  # ValueError: the plugin has not set a size yet
        return None


def read(mem):
    return {name: struct.unpack_from(fmt, mem, offset)[0]
            for name, (offset, fmt) in FIELDS.items()}


def gear_text(gear):
    if gear == 0:
        return "N"
    return f"R{-gear}" if gear < 0 else str(gear)


def format_line(d, texts):
    return (f"{d['speed'] * 3.6:6.1f} km/h | {d['rpm']:5.0f} / {d['rpm_max']:.0f} rpm | "
            + texts["line"].format(dashboard=gear_text(d["gear_dashboard"]), gearbox=gear_text(d["gear"])))


def show(text):
    print("\r" + text.ljust(90), end="", flush=True)


def run(once, hz, texts):
    mem = None
    announced = False
    last_time, last_change = None, time.monotonic()
    try:
        while True:
            if mem is None:
                mem = open_map()
            data = read(mem) if mem is not None else None

            # The revision is written just after sdk_active, so 0 means "not ready yet".
            if data is None or not data["sdk_active"] or data["revision"] == 0:
                # On Linux every start of the game creates new memory, so we open it again.
                if mem is not None:
                    mem.close()
                    mem = None
                announced = False
                if once:
                    print(texts["not_found"])
                    return 1
                show(texts["waiting"])
                time.sleep(1)
                continue

            if data["revision"] != SUPPORTED_REVISION:
                print("\n" + texts["wrong_revision"].format(found=data["revision"], known=SUPPORTED_REVISION))
                return 2

            if not announced:
                print("\r" + texts["connected"].format(
                    game=GAMES.get(data["game"], texts["unknown_game"]), major=data["sdk_major"],
                    minor=data["sdk_minor"], revision=data["revision"]).ljust(90))
                announced = True

            now = time.monotonic()
            if data["time"] != last_time:
                last_time, last_change = data["time"], now

            line = format_line(data, texts)
            if data["paused"]:
                line += " | " + texts["paused"]
            elif now - last_change > STALE_AFTER:
                line += " | " + texts["stale"]

            if once:
                print(line)
                return 0
            show(line)
            time.sleep(1 / hz)
    except KeyboardInterrupt:
        print()
        return 0
    finally:
        if mem is not None:
            mem.close()


def main():
    for stream in (sys.stdout, sys.stderr):  # Greek also works in an old Windows console
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Speed, rpm and gear from ETS2.")
    parser.add_argument("--once", action="store_true", help="one reading, then exit")
    parser.add_argument("--hz", type=float, default=10, help="readings per second (10)")
    parser.add_argument("--lang", choices=TEXTS, default="en", help="language of the messages (en)")
    args = parser.parse_args()
    texts = TEXTS[args.lang]
    if args.hz <= 0:
        parser.error(texts["bad_hz"])
    return run(args.once, args.hz, texts)


if __name__ == "__main__":
    sys.exit(main())
