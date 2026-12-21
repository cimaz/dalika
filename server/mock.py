"""Simulated truck, for working without the game.

Repeats a trip of about two minutes that lights up every indicator on the panel.
snapshot() defines the format of the data the tablet receives. ScsBridge will return
exactly the same keys, and scs-sdk-plugin provides every one of them.

The tablet's buttons take over a function until the trip starts over.
"""

import threading

TIME_SCALE = 19  # game minutes per real minute, as in ETS2
GEARS = 12
RPM_IDLE = 550
RPM_MAX = 2300
FUEL_CAPACITY = 800
ADBLUE_CAPACITY = 80
RETARDER_STEPS = 3

# cargo, tonnes, origin, destination, kilometres, income in euros
JOBS = [
    ("Olive oil", 21.5, "Patras", "Thessaloniki", 470, 11840),
    ("Truck parts", 14.2, "Thessaloniki", "Sofia", 300, 7910),
    ("Machinery", 24.0, "Sofia", "Budapest", 780, 19650),
]

DEFAULTS = {
    "target": 0, "limit": None, "engine": True, "park": False, "cruise": None,
    "beams": 0,  # 0 off, 1 parking, 2 low, 3 high
    "left": False, "right": False, "hazard": False, "beacon": False, "wipers": False,
    "retarder": 0, "motor_brake": False, "diff_lock": False, "lift_axle": False,
    "trailer": True,
}
# (seconds, what differs from DEFAULTS)
PHASES = [
    (5, {"engine": False, "park": True}),
    (4, {"park": True}),
    (3, {"left": True, "limit": 50}),
    (14, {"target": 50, "limit": 50}),
    (16, {"target": 80, "limit": 80}),
    (8, {"target": 80, "limit": 80, "cruise": 80}),
    (3, {"target": 80, "limit": 80, "cruise": 80, "beams": 1}),
    (8, {"target": 80, "limit": 80, "cruise": 80, "beams": 2, "wipers": True}),
    (10, {"target": 88, "limit": 90, "beams": 3}),
    (5, {"target": 88, "limit": 60, "beams": 2}),
    (6, {"target": 58, "limit": 60, "beams": 2, "retarder": 2}),
    (5, {"target": 35, "limit": 60, "beams": 2, "motor_brake": True}),
    (7, {"target": 20, "limit": 30, "beams": 2, "hazard": True, "beacon": True}),
    (6, {"target": 10, "limit": 30, "beams": 2, "diff_lock": True, "lift_axle": True}),
    (6, {"target": 0, "limit": 30, "beams": 2, "right": True}),
    (7, {"target": -6, "beams": 2, "hazard": True}),
    (3, {"target": 0, "beams": 2}),
    (6, {"park": True, "beams": 1, "trailer": False}),
]


class MockBridge:
    name = "mock"

    def __init__(self):
        self.lock = threading.Lock()  # step() and command() run on different threads
        self.manual = {}              # what the buttons changed, on top of the trip
        self.last_cruise = None
        self.phase = 0
        self.phase_time = 0.0
        self.clock = 0.0             # real seconds, for the indicators
        self.game_minutes = 1 * 1440 + 14 * 60 + 20.0  # Tuesday 14:20
        self.speed = 0.0             # km/h, negative in reverse
        self.rpm = 0.0
        self.gear = 0
        self.fuel = 150.0
        self.adblue = 34.0
        self.consumption = 31.5      # litres per 100 km
        self.odometer = 184203.0
        self.rest_minutes = 190.0
        self.damage = {"engine": 0.012, "transmission": 0.008, "cabin": 0.021,
                       "chassis": 0.034, "wheels": 0.047}
        self.job_index = 0
        self.remaining = 70.0        # the first job is nearly done
        self.delivered = False

    @property
    def now(self):
        now = {**DEFAULTS, **PHASES[self.phase][1], **self.manual}
        if self.manual.get("cruise") and now["target"] > 0:
            now["target"] = now["cruise"]
        if now["park"] or not now["engine"]:
            now["target"] = 0
        return now

    def command(self, name, action):
        """A button on the tablet. Always accepted, like a key that the game ignores."""
        if action != "press":
            return True  # only the horn is held, and the mock has no horn
        with self.lock:
            self._command(name, self.now)
        return True

    def _command(self, name, now):
        manual = self.manual
        toggles = {"hazard": "hazard", "beacon": "beacon", "wipers": "wipers",
                   "engine_brake": "motor_brake", "park_brake": "park", "diff_lock": "diff_lock",
                   "lift_axle": "lift_axle", "trailer": "trailer"}
        if name in toggles:
            manual[toggles[name]] = not now[toggles[name]]
        elif name == "lights":  # parking lights, low beam, off, as in the game
            manual["beams"] = {0: 1, 1: 2}.get(min(now["beams"], 2), 0)
        elif name == "high_beam" and now["beams"] >= 2:  # only with the low beam on
            manual["beams"] = 2 if now["beams"] == 3 else 3
        elif name in ("left", "right"):
            other = "right" if name == "left" else "left"
            manual[name], manual[other] = not now[name], False
        elif name == "cruise":
            if now["cruise"]:
                self.last_cruise, manual["cruise"] = now["cruise"], None
            elif self.speed > 30:
                manual["cruise"] = round(self.speed)
        elif name == "cruise_resume" and not now["cruise"] and self.last_cruise:
            manual["cruise"] = self.last_cruise
        elif name in ("cruise_up", "cruise_down") and now["cruise"]:
            manual["cruise"] = now["cruise"] + (1 if name == "cruise_up" else -1)
        elif name in ("retarder_up", "retarder_down"):
            step = 1 if name == "retarder_up" else -1
            manual["retarder"] = min(RETARDER_STEPS, max(0, now["retarder"] + step))

    def step(self, dt):
        """Advances the simulation by dt seconds."""
        with self.lock:
            self._step(dt)

    def _step(self, dt):
        self.clock += dt
        self.phase_time += dt
        while self.phase_time >= PHASES[self.phase][0]:
            self.phase_time -= PHASES[self.phase][0]
            self.phase = (self.phase + 1) % len(PHASES)
            self._enter_phase()
        now = self.now
        self._drive(now, dt)
        self._travel(now, dt)

    def _enter_phase(self):
        now = self.now
        if not now["trailer"] and self.remaining <= 0:
            self.delivered = True
        if self.phase == 0:  # parked: new job, refuel and rest where needed; buttons let go
            self.manual.clear()
            if self.delivered:
                self.delivered = False
                self.job_index = (self.job_index + 1) % len(JOBS)
                self.remaining = float(JOBS[self.job_index][4])
            if self.fuel < 0.12 * FUEL_CAPACITY:
                self.fuel = float(FUEL_CAPACITY)
            if self.adblue < 0.12 * ADBLUE_CAPACITY:
                self.adblue = float(ADBLUE_CAPACITY)
            if self.rest_minutes < 45:
                self.rest_minutes = 11 * 60.0
        if now["diff_lock"]:
            for part in self.damage:
                self.damage[part] = min(0.25, self.damage[part] + 0.003)

    def _drive(self, now, dt):
        gap = now["target"] - self.speed
        braking = abs(now["target"]) < abs(self.speed)
        rate = 8.0 if braking else max(2.2, 5.0 - abs(self.speed) / 25)  # km/h per second
        self.speed += max(-rate * dt, min(rate * dt, gap))

        if now["park"] or not now["engine"]:
            self.gear = 0
        elif now["target"] < 0 or self.speed < -0.1:
            self.gear = -1
        else:
            self.gear = max(1, self.gear)
            if self._wheel_rpm() > 1350 and self.gear < GEARS:
                self.gear += 1
            elif self._wheel_rpm() < 950 and self.gear > 1:
                self.gear -= 1

        if not now["engine"]:
            wanted = 0
        else:
            wanted = max(RPM_IDLE, self._wheel_rpm())
        self.rpm += (wanted - self.rpm) * min(1, 6 * dt)

    def _wheel_rpm(self):
        if self.gear == 0:
            return 0
        step = 1 if self.gear < 0 else self.gear
        return abs(self.speed) * 13.5 * 1.28 ** (GEARS - step)

    def _travel(self, now, dt):
        game_hours = dt * TIME_SCALE / 3600
        km = abs(self.speed) * game_hours
        self.game_minutes += game_hours * 60
        self.rest_minutes = max(0, self.rest_minutes - game_hours * 60)
        self.odometer += km
        self.remaining = max(0, self.remaining - km)
        self.fuel = max(0, self.fuel - km * self.consumption / 100)
        self.adblue = max(0, self.adblue - km * 1.6 / 100)

    def snapshot(self):
        """The state sent to the tablet. Metric units, None where there is no value."""
        with self.lock:
            return self._snapshot()

    def _snapshot(self):
        now = self.now
        blink = self.clock % 0.8 < 0.4
        return {
            "source": self.name,
            "connected": True,       # False: the game is not running
            "paused": False,
            "game": "ets2",
            "time_min": int(self.game_minutes),  # minutes since Monday 00:00
            "truck": {
                "brand": "Scania", "model": "S",
                "speed_kmh": round(self.speed, 1),
                "rpm": round(self.rpm),
                "rpm_max": RPM_MAX,
                "gear": self.gear,   # 0 neutral, negative reverse
                "limit_kmh": now["limit"],
                "cruise_kmh": now["cruise"],
                "odometer_km": round(self.odometer),
                "electric": True,
                "engine": now["engine"],
                "wipers": now["wipers"],
                "park_brake": now["park"],
                "motor_brake": now["motor_brake"],
                "retarder": now["retarder"],
                "retarder_steps": RETARDER_STEPS,
                "diff_lock": now["diff_lock"],
                "lift_axle": now["lift_axle"],
                "trailer": now["trailer"],
            },
            "lights": {
                "parking": now["beams"] >= 1,
                "low": now["beams"] >= 2,
                "high": now["beams"] >= 3,
                "beacon": now["beacon"],
                "hazard": now["hazard"],
                "left": blink and (now["left"] or now["hazard"]),  # the lamp, blinking
                "right": blink and (now["right"] or now["hazard"]),
                "left_on": now["left"],                            # the switch
                "right_on": now["right"],
            },
            "fuel": {
                "liters": round(self.fuel, 1),
                "capacity": FUEL_CAPACITY,
                "low": self.fuel < 0.15 * FUEL_CAPACITY,
                "range_km": round(self.fuel / self.consumption * 100),
                "average": self.consumption,
                "adblue_liters": round(self.adblue, 1),
                "adblue_capacity": ADBLUE_CAPACITY,
                "adblue_low": self.adblue < 0.15 * ADBLUE_CAPACITY,
            },
            "damage": {part: round(value, 3) for part, value in self.damage.items()},
            "rest_min": int(self.rest_minutes),
            "job": self._job(),
        }

    def _job(self):
        if self.delivered:
            return None
        cargo, tonnes, source, destination, distance, income = JOBS[self.job_index]
        return {
            "cargo": cargo,
            "mass_t": tonnes,
            "from": source,
            "to": destination,
            "distance_km": distance,
            "done_km": round(distance - self.remaining, 1),
            "remaining_km": round(self.remaining, 1),
            "arrival_min": int(self.game_minutes + self.remaining / 62 * 60),
            "income_eur": income,
        }
