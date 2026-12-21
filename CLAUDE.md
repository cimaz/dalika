# Dalika

A tablet dashboard and switch panel for Euro Truck Simulator 2. A small Python server runs on the gaming PC; the tablet opens its page in a browser, with nothing to install on the tablet. The name comes from *νταλίκα*, the Greek word for an articulated lorry.

Repository: https://github.com/cimaz/dalika (branch `main`, MIT licence).

## Working with the owner

- The owner writes in Greek. Answer in Greek; keep code, comments, commit messages and READMEs in English.
- The owner plays ETS2 **only on Windows**. The development PC runs Linux Mint, where the game is not installed, so nothing here has run against the real game yet. Say so plainly when reporting what was tested.
- Commands in instructions for the owner: `py ...` for Windows, `python3 ...` for Linux.

## Hard rules

- **Server: Python standard library only.** No pip packages, no virtualenv needed. It must run on Python 3.8.
- **Page: plain HTML, CSS and JavaScript.** No frameworks, no build step, no npm. ES modules served as they are. Target tablet browsers from Chrome 89 and Safari 15 on (the page uses top-level `await`).
- **Written from scratch, MIT.** Do not copy code from the ETS2 Telemetry Server by Funbit (GPL-3.0); it may only serve as inspiration. Dependencies must stay MIT-compatible.
- **Ports:** 8090 for our server. Never 25555 (the Funbit server uses it). TruckTel runs on 8091.
- **Languages:** English by default, Greek as an option. Every text the user sees exists in both languages:
  - page texts in `web/i18n.js` (`data-i18n` / `data-i18n-label` in the panels),
  - terminal messages in `server/texts.py` (`--lang el`),
  - the standalone scripts in `spike/` and `tools/` carry their own `TEXTS` dict, because they do not import the server.
- The README keeps the disclaimer: not affiliated with SCS Software; truck brands are trademarks of their owners.

## Running it

```
py server\main.py --mock                      (Windows)
python3 server/main.py --mock                 (Linux)
python3 server/main.py --mock --input trucktel   buttons go to the real game through TruckTel
python3 server/main.py --mock --lang el          Greek terminal messages
py server\main.py                                the real game, gauges only
py server\main.py --input trucktel               the real game, gauges and buttons
```

Open `http://localhost:8090/` (or the LAN address it prints, on the tablet). Without `--mock` the server reads the shared memory of scs-sdk-plugin; it starts even with the game closed and the page waits for it.

There is no automated test suite. To check a change:

- `python3 -c "import ast; ast.parse(open(F).read(), feature_version=(3, 8))"` for every Python file you touch.
- Run the mock and open the page at 1280x800, 1024x700 and 800x1280 (portrait), in both languages. Check the Gauges and the Controls views, that nothing overflows, and that the page shows the lost-connection message when the server stops and recovers when it restarts.
- Pressing the buttons in mock mode changes the simulated truck until its two-minute trip starts over.

## How it fits together

```
ETS2 ── scs-sdk-plugin (shared memory) ──> server/scs_bridge.py
     └─ TruckTel plugin (REST, 8091) <──── server/controls.py
                                              │
server/httpd.py: page files, /api/state, WebSocket /ws ──> tablet (web/ + panels/)
server/mock.py: simulated truck, stands in for the game when run with --mock
```

| File | Role |
| --- | --- |
| `server/main.py` | Startup and options |
| `server/httpd.py` | HTTP server and a hand-written WebSocket (RFC 6455). Sends the state 20 times a second; receives `{"command", "action"}` and answers `{"result": {...}}` |
| `server/mock.py` | Simulated truck. **`snapshot()` defines the data format**: the real bridge must return exactly the same keys, all of which exist in scs-sdk-plugin |
| `server/scs_bridge.py` | The real truck: reads scs-sdk-plugin's shared memory and returns the same keys. `FIELDS` holds the offsets of layout revision 12; `command()` always refuses, because telemetry cannot press anything |
| `server/controls.py` | `COMMANDS`: our command names → TruckTel semantical input names. `TruckTelInput` sends them |
| `server/texts.py` | Terminal messages, English and Greek |
| `web/app.js` | Connection, reconnecting, views, language, notes |
| `web/widgets.js` | Binds a panel's `data-*` attributes to the state (gauges, lamps, bars, texts) |
| `web/controls.js` | Buttons: tap (`press`), or `data-hold` for hold and release (the horn) |
| `web/i18n.js` | Page texts |
| `web/style.css` | Shared colours and widgets; `.night` switches to night lighting when the parking lights are on |
| `panels/basic.html` | Gauges view. Pure HTML with `data-*`, styles scoped under `.basic` |
| `panels/controls.html` | Controls view, styles scoped under `.controls` |
| `trucktel/dalika/config.yaml` | TruckTel app: port and the inputs it registers with the game |
| `spike/` | Phase 1 tests: `read_telemetry.py` (shared memory reader) and the TruckTel test instructions |
| `tools/install_plugins.py` | Copies both plugins and `trucktel/dalika` into the game's `plugins` folder. Finds the game through Steam's `libraryfolders.vdf`, takes the files loose or out of their zips, shows the plan and asks before writing |

### Adding things

- **A new reading:** add the key to `MockBridge.snapshot()` (only if scs-sdk-plugin provides it), then an element with `data-text`, `data-lamp`, `data-bar`, `data-show` or `data-gauge` in a panel. The attributes are documented at the top of `web/widgets.js`.
- **A new button:** a line in `COMMANDS` in `server/controls.py`, the same input in `trucktel/dalika/config.yaml`, its effect in `MockBridge._command()`, a `<button data-command>` in `panels/controls.html`, and its label in both languages in `web/i18n.js`.
- A button's LED shows the state reported by the truck (`data-lamp`), never the tap itself.

## Facts learned so far

**Game:** ETS2 1.62 was the current version in December 2026.

**Telemetry: scs-sdk-plugin.** Use the truckermudgeon fork, v1.12.1, memory layout revision 12. ETS2LA ships the same build for 1.62. Shared memory is `Local\SCSTelemetry` on Windows and `/dev/shm/SCSTelemetry` on native Linux (not visible outside Wine under Proton), 32 KiB. The offsets used so far are in `spike/read_telemetry.py`; the full layout is in the fork's `scs-telemetry-common.hpp`. Check `sdkActive`, the revision number and that `time` keeps changing (stale data after a crash).

**Input: TruckTel v0.1.2.** It runs inside the game as a plugin and offers REST at `/api/rest/input/press|hold|release/<name>`, and `/api/rest/input/list`.
- It listens on IPv6 only, which on Windows probably means the tablet cannot reach it directly. That is why our server talks to it on the same PC, through `localhost`.
- Its `config.yaml` must contain `content-types`, even for an app without pages, or TruckTel rejects the whole file.
- Input display names allow only English letters, digits, underscore, space and dot.
- Registering an input can change how the game's own key behaves. Reported cases: `wipers` (cannot be switched off from the keyboard, ETS2 1.49/1.50) and `engineelect`.
- TruckTel drops presses that waited more than 2 seconds, for example while the game is not focused.
- It has no password: anyone on the LAN can press the buttons.

## Status and next steps

Done: gauges view, controls view (19 commands), mock truck, TruckTel input, English/Greek, `server/scs_bridge.py` (checked only against a hand-built memory image on Linux, never against the game).

Next:
1. The owner runs test A on Windows (`spike/README.md`): A1 confirms the plugin and the offsets, A2 checks every reading of `scs_bridge.py` against the dashboard in the cab.
2. Three readings are guesses until A2 says otherwise: that the game's clock counts minutes from a Monday (`time_min`), that `on_job` is enough to tell whether a job is running, and that `fuelAvgConsumption` is litres per kilometre.
3. Test B in the real game, then decide how commands are sent: TruckTel, our own C++ plugin, or keyboard simulation.

Still open: ETS2 only or ATS as well (mph, gallons), themes per truck brand, and an icon of its own (`web/icon.svg` is a placeholder).
