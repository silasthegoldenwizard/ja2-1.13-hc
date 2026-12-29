"""Statische Prüfung der tatsächlich verlinkten Spieladapter im Gesamtvergleich."""

import json
import re
from pathlib import Path

from parity_cache import SWITCHES, require


ARCHIVES = {name: ("foundation/" if name not in ("kit", "tactical", "save", "event", "laptop", "map", "platform") else "") + f"libja2_{name}_ffi.a"
            for name in ("slf", "stci", "blit", "kit", "tactical", "text", "clock", "palette", "raster", "png", "ini", "input", "audio", "file", "save", "event", "laptop", "map", "platform")}
MEMBERS = {"NativeRuntime.cpp": "libp710_native_runtime.a",
           "NativeCinematicsBink.cpp": "libp710_movies.a",
           "NativeVideoDecoder.cpp": "libp710_movies.a",
           "NativeAudioDecoder.cpp": "foundation/libp710_audio_decoder.a",
           "NativeEncryptedText.cpp": "libp710_native_runtime.a",
           "NativeFontTranslation.cpp": "libp710_native_runtime.a",
           "NativeVideoObjectBridge.cpp": "libp710_vobject_bridge.a",
           "NativeFormat.cpp": "foundation/libp710_format.a",
           "NativeScroll.cpp": "foundation/libp710_scroll.a",
           "NativeText.cpp": "foundation/libp710_text.a",
           "vfs_slf_library.cpp": "foundation/vfs/lib/libbfVFS.a"}


SURFACE_ETRLE = {"ja2_blt_etrle_to_16", "ja2_blt_etrle_outline_to_16"}


def cpp_symbols(output, namespace, expected, source, direct=()):
    names = set(re.findall(r" U " + re.escape(namespace) + r"::(\w+)\(", output))
    abi = set(re.findall(r" U (ja2_\w+)$", output, re.M))
    require(names == expected and abi == set(direct),
            f"Falsche Adapteraufrufe in {source}")
    return sorted(names)


def provider(symbol):
    family = symbol.split("_")[1]
    key = {"game": "clock", "blt": "blit", "blt16": "blit"}.get(family, family)
    require(key in ARCHIVES, f"Unbekannter ABI-Anbieter {symbol}")
    return ARCHIVES[key]


def adapter_symbols(profile, source):
    return profile.get("symbols_by_adapter", {}).get(source, profile["symbols"])


def complete_exports(references):
    """Export closure for the one retained SAVE compatibility definition."""
    names = set(references)
    pair = {"ja2_save_strategic_ai_prefix_checked_187", "ja2_save_strategic_ai_prefix_recheck_187"}
    if pair <= names:
        names.add("ja2_save_strategic_ai_span_187")
    return names


SHARED_ADAPTERS = {"NativeRuntime.cpp": {"ini", "viewport", "platform"},
                   "Game Events.cpp": {"events", "save"},
                   "Game Clock.cpp": {"events", "save"},
                   "laptop.cpp": {"laptop", "save"},
                   "Strategic Status.cpp": {"events", "save"},
                   "environment.cpp": {"events", "audio"},
                   "files.cpp": {"save", "laptop"},
                   "email.cpp": {"save", "laptop"},
                   "Soldier Profile.cpp": {"save", "laptop"},
                   "Map Screen Interface Map.cpp": {"save", "map"},
                   "NativeMouseSystem.cpp": {"input", "font"},
                   "Map Screen Interface.cpp": {"events", "map", "save"},
                   "Merc Contract.cpp": {"laptop", "save"},
                   "Map Screen Interface Bottom.cpp": {"save", "map"}}


def shared_symbols(source, profiles, config, flags):
    symbols = set()
    for owner in SHARED_ADAPTERS[source]:
        profile = profiles[owner]
        define = "P710_RUST_" + profile["switch"]
        enabled = config[define] == "ON"
        require(("-D" + define in flags) == enabled, f"Falscher Schalter {define} bei {source}")
        if enabled:
            symbols.update(adapter_symbols(profile, source))
    return symbols


def all_adapters(profiles):
    def etrle(*names):
        return {f"ja2_blt_etrle_{name}to_16" for name in names}

    adapters = {
        "vfs_slf_library.cpp": {"ja2_slf_decode_header", "ja2_slf_decode_entry"},
        "STCI.cpp": {"ja2_stci_decode_header", "ja2_stci_decode_subimage",
                     "ja2_stci_decode_deflate", "ja2_stci_validate_deflate"},
        "NativeRawBlitters.cpp": {"ja2_blt16_to_16"},
        "NativeSurface.cpp": SURFACE_ETRLE.copy(),
        "NativeVideoObjectBridge.cpp": etrle("", "outline_shadow_"),
        "NativeWorldBlitters.cpp": etrle("palette_z_", "outline_z_"),
        "NativeShadowBlitters.cpp": etrle("trans_shadow_", "trans_shadow_alpha_"),
        "NativeTileBlitters.cpp": etrle("tile_z_"),
        "NativeEffectBlitters.cpp": etrle("land_gradient_", "obscured_z_", "outline_obscured_z_",
                                         "outline_shadow_", "pixelate_z_", "shadow_", "table_z_",
                                         "translucent_z_"),
        "Items.cpp": {"ja2_kit_consume_entry"},
        "Overhead.cpp": {"ja2_tactical_is_capable_enemy"},
        "LOS.cpp": {"ja2_tactical_adjust_counter_force_accuracy", "ja2_tactical_counter_force_finish",
                    "ja2_tactical_counter_force_plan"},
    }
    seen = {}
    for owner, profile in profiles.items():
        require(profile.get("symbols_by_adapter", {}).keys() <= set(profile["adapters"]),
                "Unbekannter Spieladapter in der ABI-Zuordnung")
        for source in profile["adapters"]:
            names = adapter_symbols(profile, source)
            if source in SHARED_ADAPTERS:
                owners = seen.setdefault(source, set())
                require(owner in SHARED_ADAPTERS[source] and owner not in owners
                        and names and adapters.get(source, set()).isdisjoint(names),
                        f"Mehrdeutige Spiel-ABI bei {source}")
                owners.add(owner)
                adapters.setdefault(source, set()).update(names)
            else:
                require(source not in adapters, f"Doppelter Spieladapter {source}")
                adapters[source] = names
    for source, owners in SHARED_ADAPTERS.items():
        require(owners.intersection(profiles) == seen.get(source, set()), f"Fehlender Spieladapter {source}")
    return adapters


def check_pair(cpp, rust, switch):
    changes = {"P710_RUST_" + s for s in (SWITCHES if switch == "ALL" else (switch,))}
    require({k for k in cpp.keys() | rust.keys() if cpp.get(k) != rust.get(k)} == changes
            and all(cpp.get(k) == "OFF" and rust.get(k) == "ON" for k in changes),
            "Die Spielbuilds haben unerwartete Schalter oder weitere Unterschiede")


def check_archives(inputs, build, enabled):
    paths = [p for p in inputs if isinstance(p, Path) and p.name.startswith("libja2_")]
    expected = {build / a for a in ARCHIVES.values()} if enabled else set()
    require(len(paths) == len(expected) and set(paths) == expected,
            f"Unerwartete Rust-Archive in {build.name}")


def caller_paths(inputs, build, adapters):
    linked = {p for p in inputs if isinstance(p, Path)}
    paths = {}
    for source, archive in MEMBERS.items():
        require(build / archive in linked, f"Spielarchiv fehlt {archive}")
        paths[f"{build / archive}({source}.o)"] = source
    for item in json.loads((build / "compile_commands.json").read_bytes()):
        file = Path(item["file"])
        if file.name not in adapters or file.name in MEMBERS:
            continue
        obj = Path(item["directory"]) / item["output"]
        if obj not in linked:
            continue
        require(file.is_relative_to(build.parent / "source")
                and (f"CMakeFiles/p710_engine_{file.parent.name}.dir/" in item["output"]
                     or item["output"].startswith("foundation/CMakeFiles/p710_")),
                f"Falsches Spielobjekt für {file.name}")
        paths[str(obj)] = file.name
    require(len(paths) == len(adapters) and set(paths.values()) == adapters.keys(),
            "Spieladapter nicht eindeutig im Link enthalten")
    return paths


def check_trace(output, adapters, build, paths, *, counter=None):
    references, definitions = {}, {}
    wrappers = set()
    for line in output.decode().splitlines():
        match = re.fullmatch(r".+?: (.+): (reference to|definition of) (__wrap_)?(ja2_\w+)", line)
        if not match:
            continue
        path, what, wrapper, symbol = match.groups()
        if what == "reference to":
            require(path in paths and bool(wrapper) == (counter is not None), f"Unbekannter ABI-Aufrufer {path}")
            references.setdefault(paths[path], set()).add(symbol)
        elif wrapper:
            require(Path(path) == counter and symbol not in wrappers,
                    f"Falscher Aufrufzähler bei {symbol}")
            wrappers.add(symbol)
        else:
            archive = build / provider(symbol)
            require(path.startswith(str(archive) + "(") and symbol not in definitions,
                    f"Falsche Definition von {symbol}")
            definitions[symbol] = archive
    require(references == adapters, "Die verlinkten Spieladapter weichen von der erwarteten ABI ab")
    require(set(definitions) == complete_exports(set().union(*adapters.values()))
            and set(definitions.values()) == {build / a for a in ARCHIVES.values()},
            "Unvollständige Definitionen in den Rust-Archiven")
    require(wrappers == (set(definitions) if counter is not None else set()), "Unvollständige Aufrufzähler im Testlink")
    return {name: sorted(values) for name, values in sorted(references.items())}
