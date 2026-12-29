"""Erneuert das separate Spiel für den Rust-Schnellstarter aus dem geprüften Release-Link."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from build import build_game, report
from game_probe import GameLink, compile_inputs, digest
from parity import Run
from parity_cache import BASE, CACHE, ENGINE, EXPECTED, ROOT, SWITCHES, input_hash, locked

OUT = CACHE.parent / "bug-recorder"
GAME = "p710_native_game"


def sources():
    ENGINE["verify_inputs"](BASE)
    return dict(rust=input_hash(), engine=EXPECTED[1], switches=list(SWITCHES),
                commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip())


def current(inputs):
    directory = OUT / "current"
    try:
        stamp = json.loads((directory / "build.json").read_bytes())
        return (stamp["inputs"] == inputs and digest(directory / GAME) == stamp["binary"]
                and all(digest(directory / "Fonts" / name) == value
                        for name, value in stamp["fonts"].items()))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False


def install(run, game, work):
    link = GameLink(run, game.parent, work, tag="recorder")
    meta = dict(commit=run.info["commit"], engine=run.info["baum"]["sha256"],
                original_sha256=digest(game), rust=list(SWITCHES),
                recorder=digest(HERE / "recorder.rs"), adapter=digest(HERE / "adapter.cpp"))
    archive = work / "recorder.a"
    subprocess.run(["rustc", "--edition=2021", "--crate-type=staticlib", "-O",
                    HERE / "recorder.rs", "-o", archive], check=True,
                   env=dict(os.environ, JA2_BUILD=json.dumps(meta)))
    args, _ = compile_inputs(game.parent, "sgp/SDLPresentation.cpp")
    obj = work / "adapter.o"
    run("adapter", [*args, "-o", obj, "-c", HERE / "adapter.cpp"])
    link.inputs.insert(0, obj)
    link.inputs.extend([archive, "-ldl", "-lpthread"])
    binary = link.link(["main", "SDL_PollEvent", "SDL_UpdateWindowSurface"])
    run("recorder-hilfe", [binary, "--bug-recorder", "--help"])
    run.info["rekorder_sha256"] = digest(binary)
    shutil.copytree(game.parent / "Fonts", binary.parent / "Fonts")
    run("rekorder-menue", [sys.executable, "-B", HERE / "smoke.py", "--candidate", binary])
    return binary


def update(only_if_needed):
    args = argparse.Namespace(debug=False, jobs=6, menu=False, profile="gesamt", mode="spielbuild")
    with locked(CACHE):
        inputs = sources()
        if only_if_needed and current(inputs):
            print("JA2 ist aktuell.")
            return
        run = Run(args)
        try:
            game = build_game(run)
            OUT.mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(dir=OUT) as work:
                work = Path(work)
                binary = install(run, game, work)
                if sources() != inputs or inputs["rust"] != run.info["rust_sha256"]:
                    raise RuntimeError("Quellen während des Builds geändert")
                fonts = {f.name: digest(f) for f in (binary.parent / "Fonts").iterdir() if f.is_file()}
                stamp = dict(inputs=inputs, binary=run.info["rekorder_sha256"], fonts=fonts)
                (binary.parent / "build.json").write_text(json.dumps(stamp))
                # Erst nach dem Menütest die inaktive Kopie ersetzen und atomar umschalten.
                active = OUT / "current"
                slot = OUT / ("slot-b" if active.resolve() == OUT / "slot-a" else "slot-a")
                if slot.exists():
                    slot.rename(work / "old")
                binary.parent.rename(slot)
                (work / "next").symlink_to(slot.name)
                (work / "next").replace(active)
        except (Exception, KeyboardInterrupt, SystemExit) as exc:
            run.finish("fehlgeschlagen", str(exc) or type(exc).__name__, report)
            raise
        run.finish("bestanden", formatter=report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-needed", action="store_true")
    try:
        update(parser.parse_args().if_needed)
    except RuntimeError as error:
        # parity_cache.locked suppresses the exception chain with "from None".
        if isinstance(error.__context__, BlockingIOError):
            print(error, file=sys.stderr)
            sys.exit(75)
        raise
