"""Starts the server:  py server/main.py --mock"""

import argparse
import socket
import sys

from controls import TruckTelInput
from httpd import Server
from mock import MockBridge
from scs_bridge import ScsBridge
from texts import TEXTS, set_language, t


def lan_address():
    """The PC's address on the local network, or None if it cannot be found."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))  # UDP: sends nothing, only picks a network card
            return s.getsockname()[0]
        except OSError:
            return None


def main():
    for stream in (sys.stdout, sys.stderr):  # Greek also works in an old Windows console
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Dalika: a tablet dashboard for Euro Truck Simulator 2.")
    parser.add_argument("--mock", action="store_true", help="simulated truck, without the game")
    parser.add_argument("--port", type=int, default=8090, help="port (8090)")
    parser.add_argument("--hz", type=float, default=20, help="updates per second (20)")
    parser.add_argument("--input", choices=("trucktel",),
                        help="send the buttons to the game through TruckTel (default: the simulated truck with --mock, otherwise the buttons are refused)")
    parser.add_argument("--trucktel-port", type=int, default=8091, help="TruckTel's port (8091)")
    parser.add_argument("--lang", choices=TEXTS, default="en", help="language of the terminal messages (en)")
    args = parser.parse_args()
    set_language(args.lang)
    if args.hz <= 0:
        parser.error(t("bad_hz"))

    truck = MockBridge() if args.mock else ScsBridge()
    controls = TruckTelInput(args.trucktel_port) if args.input == "trucktel" else truck
    try:
        server = Server(args.port, truck, args.hz, controls)
    except OSError as error:
        print(t("port_failed", port=args.port, error=error))
        return 1

    print(t("mock" if args.mock else "game"))
    print("  " + t("this_pc", url=f"http://localhost:{args.port}/"))
    address = lan_address()
    if address:
        print("  " + t("tablet", url=f"http://{address}:{args.port}/"))
    if args.input != "trucktel" and not args.mock:
        print(t("input_none"))
    if args.input == "trucktel":
        print(t("input_trucktel", port=args.trucktel_port))
        missing = controls.missing_inputs()
        if missing is None:
            print(t("trucktel_silent", port=args.trucktel_port))
        elif missing:
            print(t("trucktel_missing", names=", ".join(missing)))
        else:
            print(t("trucktel_ready"))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
