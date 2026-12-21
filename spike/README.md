# Phase 1: spike

Two tests on the PC that runs ETS2: reading the telemetry, first with a small script and then with the
server itself (A), and sending commands with TruckTel (B).

Both start in English. For Greek, add `--lang el` to the script or the server, and press «Ελληνικά» on the page.

## Which fork of scs-sdk-plugin

**[truckermudgeon/scs-sdk-plugin](https://github.com/truckermudgeon/scs-sdk-plugin), version v1.12.1** (checked on 15 December 2026, when the current ETS2 version was 1.62).

- ETS2LA, which has a separate package for 1.62, ships this fork for Windows and Linux. Its files for 1.62 are byte-for-byte identical to the ones for 1.59, so no change was needed.
- It has the same memory layout (revision 12) as RenCloud's original, plus a Linux build. The original has not changed since September 2023, and its compatibility table stops at 1.46.

It has not been tested in your own game yet. That is what test A is for.

## Where the plugins go

In Steam: right-click ETS2 → Manage → Browse local files. Then create a `plugins` folder if there isn't one:

| System | Folder | Telemetry | TruckTel |
| --- | --- | --- | --- |
| Windows | `bin\win_x64\plugins` | `scs-telemetry.dll` | `trucktel.dll` |
| Linux (native) | `bin/linux_x64/plugins` | `libscs-telemetry.so` | `libtrucktel.so` |

**Linux with Proton:** `read_telemetry.py` will not find the memory, because it stays inside Wine. Turn Proton off for ETS2 (Properties → Compatibility) so that Steam downloads the native version.

`tools/install_plugins.py` does this copying for you, once the downloads are in the project's folder: it finds the game through Steam, takes the files out of their zips, shows what it will write and asks before it does. The steps below are still worth reading, because they say what each file is for.

## Test A: the telemetry

Two parts. A1 confirms that the plugin loads and that the offsets are right; A2 then checks
every reading the dashboard shows, with the server reading the game for real.

### A1: speed, rpm, gear

1. Download the zip for your system from the [releases](https://github.com/truckermudgeon/scs-sdk-plugin/releases) and put the file named in the table into the `plugins` folder.
2. Start the game and click OK on the "advanced SDK features" message. It appears every time the game starts.
3. Load your profile and get in the truck.
4. In a terminal, inside the `spike` folder (needs Python 3.7 or newer):

   ```
   py read_telemetry.py         (Windows)
   python3 read_telemetry.py    (Linux)
   ```

Expected output (the numbers are an example):

```
Connected: ETS2, telemetry 1.19, plugin revision 12
  50.0 km/h |  1250 / 2400 rpm | gear   7 (gearbox 9)
```

`gear` is the one shown on the dashboard, and `gearbox` is the one in the gearbox.

**It passed if** the numbers match the dashboard, reverse shows `R`, and neutral shows `N`.

| Message | What it means |
| --- | --- |
| `Waiting for the game...` | The plugin did not load. Check the folder and the SDK message. With Steam from Flatpak, the memory is isolated: run `flatpak override --user --device=shm com.valvesoftware.Steam` and restart Steam. |
| `PAUSED` | The game is in a menu or paused. |
| `FROZEN DATA` | The game probably closed unexpectedly, and the last values were left behind. |
| `The plugin has revision ...` | A different fork is installed, with a different layout. |

### A2: the whole dashboard

`server/scs_bridge.py` reads the same memory as the script above, but all of it: about sixty
values. They are written from the plugin's layout and were only ever checked against a memory
image built by hand on Linux, so every one of them is still a guess until this test.

1. Leave the plugin in place, start the game and get in the truck.
2. In the project's main folder, **without** `--mock`:

   ```
   py server\main.py          (Windows)
   python3 server/main.py     (Linux, native, not Proton)
   ```

   It prints `Reading the game through scs-sdk-plugin.`, the two addresses, and then, as soon as
   the game sends its first frame, `The game is sending data: ETS2, telemetry 1.19, plugin revision 12.`

3. Open the dashboard on the tablet, at the printed address. The buttons are refused in this test
   (`The buttons are not connected to the game.`): that is test B's job.

Then compare, reading by reading. The game's own numbers are in the cab, in the route advisor,
and in the truck's service screen.

| # | On the page | Compare with | Result |
| --- | --- | --- | --- |
| 1 | Speed, rpm, gear | the cab's dials, as in A1 | |
| 2 | Speed limit, and the red arc on the speedometer | the sign in the route advisor | |
| 3 | Cruise control: the set speed, and the lamp going out when you brake | the cab | |
| 4 | Lights: parking, low, high, beacon, hazard, indicators | the cab's lamps, each one in turn | |
| 5 | Park brake, engine brake, retarder step, diff lock, lift axle, wipers, trailer | the cab's lamps and the stalks | |
| 6 | Fuel and AdBlue: litres, the bar, the warning lamp, the range | the gauges in the cab | |
| 7 | Average use, in L/100 km | **a guess:** the game reports litres per kilometre. 25 to 40 is plausible; 0.3 means the conversion is wrong | |
| 8 | Damage: engine, transmission, cabin, chassis, wheels | the percentages on the truck's service screen | |
| 9 | Odometer | the cab | |
| 10 | Time, with the day of the week | **a guess:** the game's clock. If the hour is right but the day is wrong, the clock does not count from a Monday | |
| 11 | Rest | the rest timer in the HUD. A profile without fatigue shows a dash | |
| 12 | The job: cargo, tonnes, cities, income, total distance | the job in the route advisor | |
| 13 | The job's bar and the arrival time | the distance and ETA in the route advisor, as you drive | |
| 14 | Deliver the job: the job panel disappears, and comes back with the next one | **a guess:** the game's own "job running" flag | |
| 15 | Press Esc: the page says the game is paused and keeps the last values | — | |
| 16 | Quit to the main menu, and then the game: the page waits for the game, and the terminal prints `The game stopped sending data.` | — | |

**It passed if** every number matches the game, and rows 7, 10 and 14 behave as described: those three
are the ones the code cannot get right by reasoning alone.

| Message | What it means |
| --- | --- |
| The page waits for the game, and nothing is printed | Same as `Waiting for the game...` in A1: the plugin did not load. |
| `The plugin has revision ...` | A plugin with a different layout. The server shows the truck as not connected on purpose: the numbers would be wrong. |
| `The game stopped sending data.` while you are driving | The memory froze for more than 3 seconds without the game being paused. If it keeps happening while the game runs, the cause is the plugin, not the server. |

## Test B: TruckTel, through the dashboard's buttons

The dashboard's Controls view sends its commands through our server to TruckTel, which passes them to the game. So this test also tries the real buttons.

### Installation

1. Download `trucktel.zip` (not `trucktel-examples.zip`) for v0.1.2 from the [releases](https://github.com/jvanstraten/TruckTel/releases) and unzip it inside the `plugins` folder. It works alongside scs-telemetry.
2. Copy the folder `trucktel/dalika`, from the project's main folder, into `plugins/trucktel`. The result:

   ```
   plugins/
     trucktel.dll  or  libtrucktel.so
     trucktel/
       LICENSE
       dalika/
         config.yaml
   ```

3. Start the game and click OK on the SDK message. TruckTel also opens a page in the browser (port 8079). Go back to the game.
4. In the project's main folder, start the server with the buttons going to TruckTel:

   ```
   py server\main.py --input trucktel          (Windows)
   python3 server/main.py --input trucktel     (Linux)
   ```

   It should print `TruckTel is answering, with every input the buttons need.`

### Running the test

Open the dashboard on the **tablet**, as in the main README, and press "Controls" at the bottom right. Do not use a browser on the same PC: the game loses focus, and TruckTel discards presses that have been waiting for more than 2 seconds.

After test A the gauges and the buttons' lights show the real truck, so a button's LED is the game's own answer to it. Add `--mock` instead if you want to try the buttons with the game closed; the page then shows the simulated truck and judges nothing.

| # | Action | Expected in the game | Result |
| --- | --- | --- | --- |
| 1 | Parked, engine running: "Lights" 3 times | parking lights → low beam → off | |
| 2 | With the low beam on: "High beam" | the high beam comes on | |
| 3 | At about 60 km/h: "Cruise" | cruise control holds the speed | |
| 4 | "Cruise +" and "Cruise −" | the set speed changes | |
| 5 | Brake, then "Resume" | it returns to the previous speed | |
| 6 | Indicators, hazard, beacon, wipers | each one switches on and off | |
| 7 | Retarder +/−, engine brake, park brake, diff lock, lift axle | each one changes in the game's dashboard | |
| 8 | Hold "Horn" | the horn sounds until you let go | |
| 9 | The keyboard keys for the same functions, such as L for the lights | they work as before | |

Number 9 matters: merely registering an input can change how the normal keys behave. If a key stops working, delete its line from `config.yaml` in the game's `plugins/trucktel/dalika` folder and restart the game. That button will then show a red border.

### If something doesn't work

- **The server prints `TruckTel is not answering`:** look at `plugins/trucktel/log.txt`. `Address family not supported` means that IPv6 is disabled on the PC, and TruckTel needs it.
- **The server prints `TruckTel is missing these inputs`:** TruckTel loaded a different `config.yaml`. Check that the `dalika` folder is in the right place.
- **Red border on every button, and nothing in the game:** the game rejected the list of inputs. `game.log.txt`, in the game's Documents folder, gives the number of the faulty one, and `log.txt` matches it to a name.
- **No red border, but nothing changes in the game:** search your profile's `controls.sii` for the input's name, e.g. `semantical.light`. If it is missing, this version of the game does not accept it.

Known pitfalls: a report on the [SCS forum](https://forum.scssoft.com/viewtopic.php?t=328756), for 1.49 and 1.50, says that with a semantical plugin the wipers cannot be turned off from the keyboard. And `engineelect`, which we do not use, changes the E key.

### The older test page

`spike/trucktel/ets-spike` is the first version of this test: a page of its own that also shows the game's real light state. It uses the same port as `dalika`, so install only one of the two. Its page is opened from the tablet at `http://<PC's IP address>:8091/`, and on Windows it may not open at all, because TruckTel listens only on IPv6. Our server avoids that by talking to TruckTel on the same PC.

## Decision at the end

| Result | Direction |
| --- | --- |
| Everything passes | TruckTel. It also provides telemetry, so it is worth checking whether we need scs-sdk-plugin at all. |
| The commands work, but keys break (6) or functions are missing | Our own plugin with a generic device |
| It doesn't load, or no command works | Our own plugin. Keyboard simulation remains the fallback. |
