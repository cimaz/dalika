# Dalika

Turns a tablet into a dashboard for Euro Truck Simulator 2. A small server runs on the PC, and the tablet opens its page in the browser.

The name comes from *νταλίκα* (dalika), the Greek word for an articulated lorry.

**Status:** gauges and buttons work on a simulated truck. Both the reading of the real game and the buttons are written, but nothing has been tried against the game itself yet. The Phase 1 tests are in [spike/README.md](spike/README.md).

## Getting started

All you need is Python 3.8 or newer. In the project folder:

```
py server\main.py --mock          (Windows, simulated truck)
python3 server/main.py --mock     (Linux, simulated truck)
py server\main.py                 (Windows, the real game)
```

On the tablet, open the address it prints, e.g. `http://192.168.1.20:8090/`. The PC and the tablet must be on the same network. If Windows Firewall asks about Python, allow it on private networks.

The simulated trip takes about two minutes, lights up every indicator, and then starts over. Without `--mock` the server reads the real game instead, which needs the plugin below; until the game sends anything, the page waits for it.

| Option | What it does |
| --- | --- |
| `--port 8090` | Use a different port |
| `--hz 20` | Updates per second |
| `--input trucktel` | Send the buttons to the game through TruckTel (see below) |
| `--trucktel-port 8091` | TruckTel's port |
| `--lang el` | Terminal messages in Greek |

## Controls

"Controls" at the bottom right switches the tablet between the gauges and a page of buttons: lights, indicators, hazard, beacon, wipers, cruise control, retarder, engine brake, park brake, diff lock, lift axle, trailer and horn. Each tablet remembers which view it was on.

- **The LED** at the top of a button lights when the truck reports that function as on, not when you tap it.
- **The horn** sounds for as long as you hold it.
- **A red border** means the game did not take the command.

With `--mock` alone, the buttons change the simulated truck until its trip starts over.

### Reading the real game

The gauges read the game through [scs-sdk-plugin](https://github.com/truckermudgeon/scs-sdk-plugin) (the truckermudgeon fork, v1.12.1), which writes its telemetry into shared memory:

1. Download the plugin from its [releases](https://github.com/truckermudgeon/scs-sdk-plugin/releases) and leave the zip in this folder.
2. Run `py tools\install_plugins.py`, which puts it where the game expects it. It shows what it will copy and asks first; `--dry-run` only shows.
3. Start the game and click OK on the SDK message, then run `py server\main.py`.

The server reads the memory 20 times a second and prints a line when the game appears or goes away. If the plugin is ever updated to a layout the server does not know, it says so and shows the truck as not connected, rather than printing wrong numbers.

### Driving the real game

The game takes commands only from a plugin. For now that is [TruckTel](https://github.com/jvanstraten/TruckTel):

1. Download `trucktel.zip` for v0.1.2 from its [releases](https://github.com/jvanstraten/TruckTel/releases), leave it in this folder, and run `py tools\install_plugins.py` again. It also copies `trucktel/dalika`, the list of inputs this project registers with the game.
2. Start the game, then run `py server\main.py --input trucktel`.

The details, and what to do when a plugin does not load, are in [spike/README.md](spike/README.md), test B.

Telemetry can only be read, so without `--input trucktel` the buttons are refused and show their red border.

Anyone on the same network who opens the page can press the buttons, so use it on your home network only.

## Language

Everything starts in English, with Greek as an option:

- **On the tablet:** the button at the bottom right of the page switches language. Each tablet remembers its own choice.
- **In the terminal:** add `--lang el`.

The page texts are in `web/i18n.js` and the terminal messages in `server/texts.py`. City and cargo names come from the game and are not translated.

## Structure

| File | Role |
| --- | --- |
| `server/main.py` | Startup and options |
| `server/httpd.py` | The page, `/api/state`, and a WebSocket at `/ws` |
| `server/texts.py` | Terminal messages in English and Greek |
| `server/controls.py` | The list of commands, and sending them to TruckTel |
| `server/mock.py` | Simulated truck. Its `snapshot()` defines the data format |
| `server/scs_bridge.py` | The real truck, read from scs-sdk-plugin's shared memory |
| `web/` | Connection, gauges, indicator lights, shared colours |
| `web/controls.js` | The buttons: tap, hold and release |
| `web/i18n.js` | Page texts in English and Greek |
| `panels/basic.html` | The gauges panel: what it shows and where, without JavaScript |
| `panels/controls.html` | The controls panel |
| `trucktel/dalika/` | TruckTel settings: the inputs it registers with the game |
| `tools/install_plugins.py` | Copies the plugins and these settings into the game's folder |

To add a new reading, put an element with the right `data-*` attribute in a panel. The options are explained at the top of `web/widgets.js` and `web/controls.js`. A new command also needs a line in `server/controls.py`, in `trucktel/dalika/config.yaml`, and in the mock.

This project is not affiliated with SCS Software. Truck brands are trademarks of their respective owners.
