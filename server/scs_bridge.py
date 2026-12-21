"""The real truck, read from the shared memory of scs-sdk-plugin.

The plugin runs inside the game and writes 32 KiB of telemetry; we only ever read it.
snapshot() returns exactly the keys of MockBridge.snapshot(), so the page cannot tell
the simulated truck and the real one apart.

The offsets belong to layout revision 12 (scs-sdk-plugin v1.12.1, truckermudgeon fork);
the full layout is in that fork's scs-telemetry-common.hpp. They are checked against the
revision number on every reading, so a plugin update cannot quietly give wrong numbers.

Telemetry is read-only: the buttons need TruckTel (--input trucktel), not this file.
"""

import mmap
import struct
import sys
import time

from texts import t

MAP_SIZE = 32 * 1024
WINDOWS_NAME = "Local\\SCSTelemetry"
LINUX_PATH = "/dev/shm/SCSTelemetry"  # the plugin's own name, "/SCSTelemetry"
SUPPORTED_REVISION = 12
GAMES = {1: "ets2", 2: "ats"}
STALE_AFTER = 3.0        # seconds without a new frame: the game is gone, not paused
WEEK_MINUTES = 7 * 24 * 60

# name: (offset, struct type), all little-endian. The comments give the zone of the
# layout each group belongs to, because the offsets only make sense inside their zone.
FIELDS = {
    # Zone 1, the handshake
    "sdk_active": (0, "<?"),
    "paused": (4, "<?"),
    "time": (8, "<Q"),            # only a counter of frames, not the game's clock
    # Zone 2, unsigned integers
    "revision": (40, "<I"),
    "sdk_major": (44, "<I"),
    "sdk_minor": (48, "<I"),
    "game": (52, "<I"),
    "time_abs": (64, "<I"),       # game time in minutes
    "retarder_steps": (76, "<I"),
    "planned_km": (100, "<I"),
    "retarder": (108, "<I"),
    # Zone 3, signed integers
    "rest_stop": (500, "<i"),     # minutes until the rest, -1 when the game has none
    "gear": (504, "<i"),
    "gear_dashboard": (508, "<i"),
    # Zone 4, floats
    "fuel_capacity": (704, "<f"),
    "adblue_capacity": (712, "<f"),
    "rpm_max": (740, "<f"),
    "cargo_mass": (748, "<f"),    # kg
    "speed": (948, "<f"),         # m/s, negative in reverse
    "rpm": (952, "<f"),
    "cruise_speed": (988, "<f"),  # m/s
    "fuel": (1000, "<f"),
    "fuel_average": (1004, "<f"),  # litres per km
    "fuel_range": (1008, "<f"),    # km
    "adblue": (1012, "<f"),
    "wear_engine": (1036, "<f"),
    "wear_transmission": (1040, "<f"),
    "wear_cabin": (1044, "<f"),
    "wear_chassis": (1048, "<f"),
    "wear_wheels": (1052, "<f"),
    "odometer": (1056, "<f"),      # km
    "route_distance": (1060, "<f"),  # metres left to the destination
    "route_time": (1064, "<f"),      # seconds left to the destination
    "speed_limit": (1068, "<f"),     # m/s, 0 where the game knows no limit
    # Zone 5, booleans
    "park_brake": (1566, "<?"),
    "motor_brake": (1567, "<?"),
    "fuel_warning": (1570, "<?"),
    "adblue_warning": (1571, "<?"),
    "electric": (1575, "<?"),
    "engine": (1576, "<?"),
    "wipers": (1577, "<?"),
    "blinker_left": (1578, "<?"),   # the lamp, already blinking
    "blinker_right": (1579, "<?"),
    "blinker_left_on": (1580, "<?"),  # the switch
    "blinker_right_on": (1581, "<?"),
    "lights_parking": (1582, "<?"),
    "lights_low": (1583, "<?"),
    "lights_high": (1584, "<?"),
    "lights_beacon": (1585, "<?"),
    "lights_hazard": (1588, "<?"),
    "cruise_control": (1589, "<?"),
    "diff_lock": (1608, "<?"),
    "lift_axle": (1609, "<?"),
    # Zone 9, strings of 64 bytes
    "truck_brand": (2364, "<64s"),
    "truck_model": (2492, "<64s"),
    "cargo": (2620, "<64s"),
    "city_to": (2748, "<64s"),
    "city_from": (3004, "<64s"),
    # Zone 10, the job's money
    "job_income": (4000, "<Q"),
    # Zone 12, what the game last announced
    "on_job": (4300, "<?"),
    "job_delivered": (4303, "<?"),
    # Zone 14, the first trailer
    "trailer_attached": (6080, "<?"),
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


def string(raw):
    """A fixed-size C string from the memory, up to its first zero byte."""
    return raw.split(b"\0", 1)[0].decode("utf-8", "replace")


class ScsBridge:
    """The truck as the game reports it. Same three methods as MockBridge.

    Only the server's feed thread calls step() and snapshot(), one after the other,
    so the readings need no lock.
    """

    name = "scs"

    def __init__(self):
        self.memory = None
        self.data = None          # the last reading, or None while the game is away
        self.live = False
        self.frame = None         # the plugin's frame counter, to notice frozen data
        self.frame_at = 0.0
        self.announced = False
        self.wrong_revision = None
        self.step(0)

    def command(self, name, action):
        """Telemetry cannot press anything in the game; the page shows this as refused."""
        return False

    def step(self, dt):
        """Takes one reading. The server calls it 20 times a second; dt is not used."""
        data = self._read()
        now = time.monotonic()
        if data is not None and data["time"] != self.frame:
            self.frame, self.frame_at = data["time"], now
        # While the game is paused it stops sending frames, and that is not a loss.
        self.data = data
        self.live = data is not None and (data["paused"] or now - self.frame_at <= STALE_AFTER)
        self._announce()

    def _read(self):
        if self.memory is None:
            self.memory = open_map()
            if self.memory is None:
                return None
        data = {name: struct.unpack_from(fmt, self.memory, offset)[0]
                for name, (offset, fmt) in FIELDS.items()}

        # The revision is written just after sdk_active, so 0 means "not ready yet".
        if not data["sdk_active"] or data["revision"] == 0:
            if sys.platform != "win32" and self.memory is not None:
                self.memory.close()  # on Linux every start of the game makes new memory
                self.memory = None
            return None

        if data["revision"] != SUPPORTED_REVISION:
            if self.wrong_revision != data["revision"]:
                self.wrong_revision = data["revision"]
                print(t("wrong_revision", found=data["revision"], known=SUPPORTED_REVISION))
            return None
        self.wrong_revision = None
        return data

    def _announce(self):
        """One line in the terminal when the game appears, and one when it goes away."""
        if not self.live:
            if self.announced:
                self.announced = False
                print(t("game_lost"))
        elif not self.announced:
            self.announced = True
            data = self.data
            print(t("game_found", game=GAMES.get(data["game"], "?").upper(),
                    major=data["sdk_major"], minor=data["sdk_minor"], revision=data["revision"]))

    def snapshot(self):
        """The state sent to the tablet. Metric units, None where there is no value."""
        if not self.live:
            # The page shows "waiting for the game" and a dash in every field.
            return {"source": self.name, "connected": False, "paused": False, "game": None,
                    "time_min": None, "truck": {}, "lights": {}, "fuel": {}, "damage": {},
                    "rest_min": None, "job": None}
        return self._snapshot(self.data)

    def _snapshot(self, d):
        time_min = d["time_abs"] % WEEK_MINUTES  # the game's clock starts on a Monday
        limit = d["speed_limit"] * 3.6
        cruise = d["cruise_speed"] * 3.6
        return {
            "source": self.name,
            "connected": True,
            "paused": bool(d["paused"]),
            "game": GAMES.get(d["game"]),
            "time_min": time_min,
            "truck": {
                "brand": string(d["truck_brand"]),
                "model": string(d["truck_model"]),
                "speed_kmh": round(d["speed"] * 3.6, 1),
                "rpm": round(d["rpm"]),
                "rpm_max": round(d["rpm_max"]),
                "gear": d["gear_dashboard"],   # 0 neutral, negative reverse
                "limit_kmh": round(limit) if limit >= 1 else None,
                "cruise_kmh": round(cruise) if d["cruise_control"] and cruise >= 1 else None,
                "odometer_km": round(d["odometer"]),
                "electric": bool(d["electric"]),
                "engine": bool(d["engine"]),
                "wipers": bool(d["wipers"]),
                "park_brake": bool(d["park_brake"]),
                "motor_brake": bool(d["motor_brake"]),
                "retarder": d["retarder"],
                # None, not 0: a truck without a retarder hides the field altogether.
                "retarder_steps": d["retarder_steps"] or None,
                "diff_lock": bool(d["diff_lock"]),
                "lift_axle": bool(d["lift_axle"]),
                "trailer": bool(d["trailer_attached"]),
            },
            "lights": {
                "parking": bool(d["lights_parking"]),
                "low": bool(d["lights_low"]),
                "high": bool(d["lights_high"]),
                "beacon": bool(d["lights_beacon"]),
                "hazard": bool(d["lights_hazard"]),
                "left": bool(d["blinker_left"]),        # the lamp, blinking
                "right": bool(d["blinker_right"]),
                "left_on": bool(d["blinker_left_on"]),  # the switch
                "right_on": bool(d["blinker_right_on"]),
            },
            "fuel": {
                "liters": round(d["fuel"], 1),
                "capacity": round(d["fuel_capacity"]),
                "low": bool(d["fuel_warning"]),
                "range_km": round(d["fuel_range"]),
                "average": round(d["fuel_average"] * 100, 1),  # the game counts per km
                "adblue_liters": round(d["adblue"], 1),
                "adblue_capacity": round(d["adblue_capacity"]),
                "adblue_low": bool(d["adblue_warning"]),
            },
            "damage": {
                "engine": round(d["wear_engine"], 3),
                "transmission": round(d["wear_transmission"], 3),
                "cabin": round(d["wear_cabin"], 3),
                "chassis": round(d["wear_chassis"], 3),
                "wheels": round(d["wear_wheels"], 3),
            },
            "rest_min": d["rest_stop"] if d["rest_stop"] >= 0 else None,
            "job": self._job(d, time_min),
        }

    def _job(self, d, time_min):
        # The job's texts stay in the memory after a delivery, so they are shown only
        # while the game says there is a job.
        cargo = string(d["cargo"])
        if not cargo or not d["on_job"] or d["job_delivered"]:
            return None
        distance = d["planned_km"]
        remaining = d["route_distance"] / 1000
        return {
            "cargo": cargo,
            "mass_t": round(d["cargo_mass"] / 1000, 1),
            "from": string(d["city_from"]),
            "to": string(d["city_to"]),
            "distance_km": distance,
            # The route can be longer than the planned distance, so the bar is kept inside it.
            "done_km": round(min(max(distance - remaining, 0), distance), 1),
            "remaining_km": round(remaining, 1),
            "arrival_min": int(time_min + d["route_time"] / 60),
            "income_eur": d["job_income"],
        }
