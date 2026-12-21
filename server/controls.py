"""Commands from the tablet's buttons, and sending them to the game through TruckTel.

Each command has our own name, used by the page and the mock, and the name of the
semantical input that TruckTel registers with the game. The inputs must also be listed
in trucktel/dalika/config.yaml.
"""

import http.client
import json

COMMANDS = {
    "lights": "light",            # cycles: parking lights, low beam, off
    "high_beam": "hblight",
    "left": "lblinker",
    "right": "rblinker",
    "hazard": "flasher4way",
    "beacon": "beacon",
    "horn": "horn",
    "wipers": "wipers",
    "cruise": "cruiectrl",
    "cruise_up": "cruiectrlinc",
    "cruise_down": "cruiectrldec",
    "cruise_resume": "cruiectrlres",
    "retarder_up": "retarderup",
    "retarder_down": "retarderdown",
    "engine_brake": "engbraketog",
    "park_brake": "parkingbrake",
    "diff_lock": "diflock",
    "lift_axle": "liftaxle",
    "trailer": "attach",
}
# press: one tap. hold and release: for as long as a finger stays on the button.
ACTIONS = ("press", "hold", "release")


class TruckTelInput:
    """Sends commands to TruckTel's REST API on this PC."""

    name = "trucktel"

    def __init__(self, port):
        self.port = port

    def _get(self, path):
        # "localhost" and not 127.0.0.1: TruckTel may listen on IPv6 only, and
        # create_connection tries both addresses.
        connection = http.client.HTTPConnection("localhost", self.port, timeout=1.5)
        try:
            connection.request("GET", "/api/rest/" + path)
            return json.loads(connection.getresponse().read() or b"null")
        finally:
            connection.close()

    def command(self, name, action):
        """True if TruckTel queued the input for the game."""
        try:
            return self._get(f"input/{action}/{COMMANDS[name]}") is True
        except (OSError, ValueError, http.client.HTTPException):
            return False

    def missing_inputs(self):
        """TruckTel inputs that our commands need but are not registered, or None if TruckTel is not answering."""
        try:
            registered = self._get("input/list")
        except (OSError, ValueError, http.client.HTTPException):
            return None
        if not isinstance(registered, dict):
            return None
        return sorted(set(COMMANDS.values()) - set(registered))
