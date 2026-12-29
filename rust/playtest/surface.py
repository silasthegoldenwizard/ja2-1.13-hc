"""Vollständige Pixel- und Statusvergleiche mit den Objekten der beiden Spielbuilds."""

import hashlib
import tempfile
from pathlib import Path

from game_probe import GameLink
from parity_cache import CACHE, require
from playtest.backends import complete_exports, all_adapters
from playtest.calls import parse
from playtest.drive import pool_host_counts


SHA256 = "d9d778d27ca9cf6f78cd083e91638c948f4f922940a02f60ef58450d9eff5b49"
EXPECTED = {
    "copy": (457, 0), "fill": (432, 0), "indexed": (56, 0), "scale": (370, 0),
    "shadow_image": (384, 0), "shadow_rect": (768, 162), "image": (0, 0), "smk": (0, 0), "movie": (0, 0),
}


def verify_counts(counts):
    observed = {name.removeprefix("ja2_blt_surface_"): (row["aufrufe"], row["status_abweichend"])
                for name, row in counts.items() if name.startswith("ja2_blt_surface_")}
    require(observed == EXPECTED, f"Unerwartete Rust-Flächenaufrufe {observed}")
    return observed


def compare_buffers(cpp, rust):
    require(len(cpp) == 2046464 and hashlib.sha256(cpp).hexdigest() == SHA256,
            "Ausgabe der C++-Flächenreferenz verändert")
    require(cpp == rust, "Abweichende Flächenbytes oder Rückgaben im Spielobjekt")
    return {"bytes": len(cpp), "sha256": SHA256, "faelle": 4864}


def surface_probe(run, profiles):
    with tempfile.TemporaryDirectory(dir=CACHE) as temporary:
        results = {}
        for side in ("cpp", "rust"):
            link = GameLink(run, CACHE / side, Path(temporary))
            main = link.one("/p710_native_game.dir/NativeMain.cpp.o")
            flags = ["-iquote", CACHE / "source/sgp"]
            counted = side == "rust"
            if counted:
                flags.append("-DP710_COUNT_SURFACE")
            probe = link.compile(main, "platform/linux/NativeMain.cpp", "surface", flags)
            link.inputs[link.inputs.index(main)] = probe
            adapters = all_adapters(profiles) if counted else None
            game = link.link([], adapters=adapters, counted=counted)
            run(side + "-flaechen", [game, link.work])
            results[side] = (link.work / "surface.bin").read_bytes()
            if counted:
                data = pool_host_counts((link.work / "rust-calls.dat").read_text(), game)
                counts = parse(data, complete_exports(set().union(*adapters.values())))
                run.info["flaechen_abi"] = verify_counts(counts)
        run.info["flaechen"] = compare_buffers(results["cpp"], results["rust"])
