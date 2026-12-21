#!/usr/bin/env python3
"""Copies the two plugins and our TruckTel settings into the game's folder.

    py tools\\install_plugins.py                    (Windows)
    python3 tools/install_plugins.py               (Linux, native)
    python3 tools/install_plugins.py --dry-run     show what it would do, change nothing
    python3 tools/install_plugins.py --lang el     messages in Greek

It does not download anything: get scs-telemetry and TruckTel from their own releases, as
spike/README.md explains, and leave the files or their zips in the project's folder. The
script looks for them there, in a zip as well, and puts them where the game expects them:

    bin/<arch>/plugins/
      scs-telemetry.dll        the telemetry the gauges read
      trucktel.dll             the plugin the buttons go through
      trucktel/                TruckTel's own files, from its zip
        dalika/config.yaml     our inputs, from this project

Standard library only, and it runs on Python 3.8. The game must be closed, because
Windows keeps a loaded plugin's file locked.
"""

import argparse
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAME_FOLDER = "Euro Truck Simulator 2"

# arch: (folder under bin, telemetry plugin, TruckTel plugin)
ARCHITECTURES = {
    "win": ("win_x64", "scs-telemetry.dll", "trucktel.dll"),
    "linux": ("linux_x64", "libscs-telemetry.so", "libtrucktel.so"),
}

TEXTS = {
    "en": {
        "game_found": "Game:     {path}",
        "plugins": "Plugins:  {path}",
        "game_missing": "Could not find the game. Give its folder with --game, for example:\n"
                        "  --game \"C:\\Program Files (x86)\\Steam\\steamapps\\common\\{game}\"",
        "game_wrong": "{path} does not look like the game's folder: there is no bin folder in it.",
        "arch_missing": "The game has no bin/{folder} folder, so this build is not installed.",
        "proton_warning": "Note: this is the Windows build. Under Proton the telemetry stays inside Wine and "
                          "the server cannot read it. Turn Proton off for ETS2 so that Steam downloads the "
                          "native version.",
        "source_missing": "Not found: {name}. Download it as in spike/README.md and leave the file, or its "
                          "zip, in {folder}.",
        "plan": "To copy:",
        "line": "  {source}\n    -> {target}{note}",
        "replaces": "   (replaces the file that is there)",
        "confirm": "The game must be closed. Copy these files? [y/N] ",
        "cancelled": "Nothing was copied.",
        "dry_run": "Nothing was copied (--dry-run).",
        "done": "Copied {count} files.",
        "next": "Start the game, click OK on the SDK message, then run:  py server\\main.py --input trucktel",
        "failed": "Could not copy {target}: {error}",
        "unsafe": "{name} contains a file with a strange path and was not used: {member}",
    },
    "el": {
        "game_found": "Παιχνίδι: {path}",
        "plugins": "Plugins:  {path}",
        "game_missing": "Δεν βρέθηκε το παιχνίδι. Δώσε τον φάκελό του με το --game, για παράδειγμα:\n"
                        "  --game \"C:\\Program Files (x86)\\Steam\\steamapps\\common\\{game}\"",
        "game_wrong": "Ο φάκελος {path} δεν μοιάζει με του παιχνιδιού: δεν έχει φάκελο bin.",
        "arch_missing": "Το παιχνίδι δεν έχει φάκελο bin/{folder}, άρα αυτή η έκδοση δεν είναι εγκατεστημένη.",
        "proton_warning": "Προσοχή: αυτή είναι η έκδοση για Windows. Με Proton η τηλεμετρία μένει μέσα στο Wine "
                          "και ο server δεν μπορεί να τη διαβάσει. Κλείσε το Proton για το ETS2 ώστε το Steam "
                          "να κατεβάσει τη native έκδοση.",
        "source_missing": "Δεν βρέθηκε: {name}. Κατέβασέ το όπως λέει το spike/README.md και άφησε το αρχείο, ή "
                          "το zip του, στον φάκελο {folder}.",
        "plan": "Θα αντιγραφούν:",
        "line": "  {source}\n    -> {target}{note}",
        "replaces": "   (αντικαθιστά το αρχείο που υπάρχει)",
        "confirm": "Το παιχνίδι πρέπει να είναι κλειστό. Να αντιγραφούν; [y/N] ",
        "cancelled": "Δεν αντιγράφηκε τίποτα.",
        "dry_run": "Δεν αντιγράφηκε τίποτα (--dry-run).",
        "done": "Αντιγράφηκαν {count} αρχεία.",
        "next": "Ξεκίνα το παιχνίδι, πάτα ΟΚ στο μήνυμα του SDK, και μετά τρέξε:  py server\\main.py --input trucktel",
        "failed": "Δεν αντιγράφηκε το {target}: {error}",
        "unsafe": "Το {name} έχει αρχείο με περίεργη διαδρομή και δεν χρησιμοποιήθηκε: {member}",
    },
}


def steam_folders():
    """Every folder where Steam may keep its libraries, on this system."""
    folders = []
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
                folders.append(Path(winreg.QueryValueEx(key, "SteamPath")[0]))
        except (ImportError, OSError):
            pass
        for variable in ("ProgramFiles(x86)", "ProgramFiles"):
            root = os.environ.get(variable)
            if root:
                folders.append(Path(root) / "Steam")
    else:
        home = Path.home()
        folders += [home / ".steam/steam", home / ".local/share/Steam",
                    home / ".var/app/com.valvesoftware.Steam/data/Steam"]  # Flatpak
    return folders


def libraries(folders):
    """Steam's library folders, read from libraryfolders.vdf, plus the Steam folders themselves."""
    found = []
    for folder in folders:
        found.append(folder)
        try:
            text = (folder / "steamapps/libraryfolders.vdf").read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        # The file is Valve's own format; we only want its "path" lines.
        for path in re.findall(r'"path"\s*"([^"]+)"', text):
            found.append(Path(path.replace("\\\\", "\\")))
    return found


def find_game(given):
    """The game's folder: the one given, or the first Steam library that has it."""
    if given:
        return Path(given).expanduser()
    for library in libraries(steam_folders()):
        folder = library / "steamapps/common" / GAME_FOLDER
        if folder.is_dir():
            return folder
    return None


def pick_arch(game, given):
    """win or linux: what was asked for, or whichever build the game folder actually has."""
    if given:
        order = (given,)
    elif sys.platform == "win32":
        order = ("win", "linux")
    else:
        order = ("linux", "win")
    for arch in order:
        if (game / "bin" / ARCHITECTURES[arch][0]).is_dir():
            return arch, True
    return (given or order[0]), False


def safe_member(name):
    """True if a name from a zip stays inside the folder we extract into."""
    parts = Path(name.replace("\\", "/")).parts
    return bool(parts) and ".." not in parts and not Path(name).is_absolute()


class Source:
    """A file to copy: either a real file, or one member of a zip."""

    def __init__(self, archive, name, label):
        self.archive = archive   # None for a plain file
        self.name = name         # a path, or a member's name inside the archive
        self.label = label       # what to show in the plan

    def read(self):
        if self.archive is None:
            return Path(self.name).read_bytes()
        with zipfile.ZipFile(self.archive) as zf:
            return zf.read(self.name)


def search(folder, wanted, arch_folder, problems, texts):
    """Finds files named in `wanted` in the folder, loose or inside a zip.

    Returns {name: Source}. A zip whose layout we do not know is searched by file name, and
    the copy whose path mentions this architecture wins, so win_x64 and linux_x64 cannot mix.
    """
    found = {}
    for name in wanted:
        file = folder / name
        if file.is_file():
            found[name] = Source(None, file, name)
    for archive in sorted(folder.glob("*.zip")):
        try:
            with zipfile.ZipFile(archive) as zf:
                members = zf.namelist()
        except (OSError, zipfile.BadZipFile):
            continue
        for name in wanted:
            if name in found:
                continue
            matches = [m for m in members if m.replace("\\", "/").split("/")[-1] == name]
            if not matches:
                continue
            unsafe = [m for m in matches if not safe_member(m)]
            if unsafe:
                problems.append(texts["unsafe"].format(name=archive.name, member=unsafe[0]))
                continue
            matches.sort(key=lambda m: arch_folder not in m)  # the right architecture first
            found[name] = Source(archive, matches[0], "{}: {}".format(archive.name, matches[0]))
    return found


def trucktel_extras(source, plugins, plugin_names):
    """TruckTel's own files, which sit in a trucktel/ folder beside its plugin, such as its LICENCE.

    Its own dalika folder is not taken from here: ours, in this project, is copied afterwards.
    """
    jobs = []
    if source.archive is None:
        folder = Path(source.name).parent / "trucktel"
        files = sorted(folder.rglob("*")) if folder.is_dir() else []
        for file in files:
            if file.is_file() and file.name not in plugin_names:
                jobs.append((Source(None, file, str(file)),
                             plugins / "trucktel" / file.relative_to(folder)))
        return jobs

    with zipfile.ZipFile(source.archive) as zf:
        members = zf.namelist()
    for member in sorted(members):
        parts = member.replace("\\", "/").split("/")
        if member.endswith("/") or "trucktel" not in parts[:-1] or not safe_member(member):
            continue
        if parts[-1] in plugin_names:  # the plugin itself is copied on its own
            continue
        inside = parts[parts.index("trucktel") + 1:]
        jobs.append((Source(source.archive, member, "{}: {}".format(source.archive.name, member)),
                     plugins.joinpath("trucktel", *inside)))
    return jobs


def build_plan(game, arch, folder, texts):
    """Every copy to make, as (source, target), or None with the reason printed."""
    arch_folder, telemetry_name, trucktel_name = ARCHITECTURES[arch]
    plugins = game / "bin" / arch_folder / "plugins"
    print(texts["plugins"].format(path=plugins))

    problems = []
    found = search(folder, (telemetry_name, trucktel_name), arch_folder, problems, texts)
    for problem in problems:
        print(problem)
    missing = [name for name in (telemetry_name, trucktel_name) if name not in found]
    for name in missing:
        print(texts["source_missing"].format(name=name, folder=folder))
    if missing:
        return None

    jobs = [(found[telemetry_name], plugins / telemetry_name),
            (found[trucktel_name], plugins / trucktel_name)]
    jobs += trucktel_extras(found[trucktel_name], plugins, (telemetry_name, trucktel_name))
    # Our own TruckTel app, which is part of this project and not of any download.
    ours = ROOT / "trucktel" / "dalika"
    for file in sorted(ours.rglob("*")):
        if file.is_file():
            jobs.append((Source(None, file, str(file.relative_to(ROOT))),
                         plugins / "trucktel" / "dalika" / file.relative_to(ours)))
    return jobs


def copy(jobs, texts):
    """Writes every file. Returns how many were written."""
    count = 0
    for source, target in jobs:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            data = source.read()
            with open(target, "wb") as f:
                f.write(data)
            count += 1
        except (OSError, zipfile.BadZipFile, KeyError) as error:
            print(texts["failed"].format(target=target, error=error))
    return count


def main():
    for stream in (sys.stdout, sys.stderr):  # Greek also works in an old Windows console
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Copies scs-telemetry, TruckTel and our settings into the game's plugins folder.")
    parser.add_argument("--game", help="the game's folder, if it is not found by itself")
    parser.add_argument("--from", dest="folder", default=str(ROOT),
                        help="where the downloaded files or zips are (the project's folder)")
    parser.add_argument("--arch", choices=ARCHITECTURES, help="which build of the game to install into")
    parser.add_argument("--dry-run", action="store_true", help="show what would be copied, change nothing")
    parser.add_argument("--yes", action="store_true", help="do not ask before copying")
    parser.add_argument("--lang", choices=TEXTS, default="en", help="language of the messages (en)")
    args = parser.parse_args()
    texts = TEXTS[args.lang]

    game = find_game(args.game)
    if game is None:
        print(texts["game_missing"].format(game=GAME_FOLDER))
        return 1
    if not (game / "bin").is_dir():
        print(texts["game_wrong"].format(path=game))
        return 1
    print(texts["game_found"].format(path=game))

    arch, exists = pick_arch(game, args.arch)
    if not exists:
        print(texts["arch_missing"].format(folder=ARCHITECTURES[arch][0]))
        return 1
    if arch == "win" and sys.platform != "win32":
        print(texts["proton_warning"])

    jobs = build_plan(game, arch, Path(args.folder).expanduser(), texts)
    if jobs is None:
        return 1

    print(texts["plan"])
    for source, target in jobs:
        note = texts["replaces"] if target.exists() else ""
        print(texts["line"].format(source=source.label, target=target, note=note))

    if args.dry_run:
        print(texts["dry_run"])
        return 0
    if not args.yes:
        try:
            answer = input(texts["confirm"])
        except EOFError:
            answer = ""
        if answer.strip().lower() not in ("y", "yes", "ν", "ναι"):
            print(texts["cancelled"])
            return 1

    print(texts["done"].format(count=copy(jobs, texts)))
    print(texts["next"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
