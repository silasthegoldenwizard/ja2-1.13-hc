#!/usr/bin/env python3
"""Das lokale JA2-Spiel mit allen migrierten Rust-Gruppen bauen und den Link prüfen."""

import argparse
import json
import sys
import tempfile
from pathlib import Path

from game_probe import DISPLAY, GameLink, build_window, digest
from parity import PROFILES, Run, check_game, cmake_build
from parity_cache import CACHE, RUST, SWITCHES, engine_options, locked, require
from playtest.backends import complete_exports, all_adapters


MENU = "a4296f5f1b04cd699dff5f73f74a9ab3cad3eb3cf8d41b695b923018774afde0"


def build_game(run):
    run.prepare_source()
    build = CACHE / ("rust" if run.args.debug else "release-rust")
    options = engine_options("ALL", "rust") | {"CMAKE_BUILD_TYPE": "Debug" if run.args.debug else "Release"}
    cmake_build(run, build, CACHE / "source/platform/linux", options, ["p710_native_game"])
    game = build / "p710_native_game"
    symbols, _, _ = check_game(run, build)
    adapters = all_adapters(PROFILES)
    require(symbols == complete_exports(set().union(*adapters.values())), "Spiel-ABI ohne passenden Adapter")
    # Derselbe Link mit Diagnoseausgabe und ohne Beobachter muss dasselbe Programm ergeben.
    original = digest(game)
    with tempfile.TemporaryDirectory(dir=CACHE) as temporary:
        copy = GameLink(run, build, Path(temporary)).link([], adapters=adapters)
        require(digest(copy) == original == digest(game), "Spiel und geprüfter Link unterscheiden sich")
        if run.args.menu:
            window = build_window(run, Path(temporary))
            result = run.path / "menue.json"
            run("menue", ["xvfb-run", "-a", "-s", DISPLAY, sys.executable, "-B", RUST / "playtest/drive.py",
                          game, game, window, result, "--original-menu", MENU])
            run.info["menue"] = json.loads(result.read_bytes())
            require(run.info["menue"]["menu_rgb_sha256"] == MENU and digest(game) == original,
                    "Abweichendes Menü oder verändertes Spielprogramm")
    run.verify_source()
    run.info.update(spiel=str(game), sha256=original, variante=build.name, abi=len(symbols))
    return game


def report(info):
    lines = ["# JA2-Spiel mit Rust", "",
             f"**{info['status']}** · {info['sekunden']} s · {info['start_utc']}", "",
             f"Git {info.get('commit', 'unbekannt')} · [Arbeitsstand](status.log)", ""]
    if info["fehler"]:
        lines += [info["fehler"], ""]
    else:
        variant = info["variante"]
        lines += [info["spiel"], "", f"Spielprogramm SHA-256 {info['sha256']}",
                  f"Enginebaum SHA-256 {info['baum']['sha256']}", "",
                  f"Alle {len(SWITCHES)} Rust-Schalter aktiv. {info['objekte'][variant]} native Objekte aktualisiert.",
                  f"{len(info['adapter'][variant])} Spielobjekte verweisen auf {info['abi']} ABI-Funktionen.",
                  "Der zweite Link ist bytegleich. Hilfe und Profilprüfung bestanden.", ""]
        if "menue" in info:
            lines += ["Originalprogramm im privaten Xvfb regulär beendet.",
                      f"[Menü im frischen Profil](menue.json) · RGB SHA-256 {MENU}", ""]
        else:
            lines += ["Kein Spielstart.", ""]
    return "\n".join(lines + ["[Befehle, Konfiguration und Objektprüfung](bericht.json)", ""])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--debug", action="store_true", help="Debug-Build, standardmäßig Release")
    parser.add_argument("--menu", action="store_true", help="Originalprogramm im lokalen englischen Profil bis zum Menü starten")
    parser.add_argument("--jobs", type=int, default=6)
    parser.set_defaults(profile="gesamt", mode="spielbuild")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs muss positiv sein")
    with locked(CACHE):
        run = Run(args)
        try:
            game = build_game(run)
        except (Exception, KeyboardInterrupt, SystemExit) as exc:
            run.finish("fehlgeschlagen", str(exc) or type(exc).__name__, report)
            raise
        run.finish("bestanden", formatter=report)
        print(game)


if __name__ == "__main__":
    main()
