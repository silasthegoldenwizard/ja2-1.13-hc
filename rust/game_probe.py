"""Private Testlinks aus den Originalobjekten eines geprüften Ninja-Spielbuilds."""

import hashlib
import json
import re
import shlex
import shutil
import tempfile
from pathlib import Path

from parity_cache import BASE, CACHE, ENGINE, RUST, require
from playtest.backends import complete_exports, caller_paths, check_archives, check_trace
from playtest.calls import compile_counters, INSERT_NATIVE, MAP_RECORD_NATIVE


DISPLAY = "-screen 0 1280x720x24 -nolisten tcp -noreset"


def build_window(run, work):
    window = work / "window"
    run("fenster", ["clang++-23", "-std=c++17", "-O2", "-Wall", "-Wextra",
                    RUST / "playtest/window.cpp", "-lX11", "-l:libXtst.so.6", "-o", window])
    return window


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def text_probe(run, name, test, source, first, after, sha, success, failure):
    base = ENGINE["CPP_COMMIT"] + ":" + source
    data = run(name + "-original", ["git", "-C", BASE, "show", base])
    start = data.index(first)
    original = data[start:data.index(after, start)]
    require(hashlib.sha256(original).hexdigest() == sha, f"Geänderte C++-Referenz in {source}")
    with tempfile.TemporaryDirectory(dir=CACHE) as temporary:
        work = Path(temporary)
        (work / "original.inc").write_bytes(original)
        executable = work / test
        library = CACHE / "rust/foundation"
        run(name + "-link", ["clang++-23", "-O2", "-std=c++17", "-I", work, "-I", library / "generated",
                             RUST / "playtest" / (test + ".cpp"), library / "libja2_text_ffi.a",
                             "-lm", "-lpthread", "-ldl", "-o", executable])
        require(run(name, [executable]) == success, f"Unvollständiger Vergleich mit {source}")
        control = run(name + "-gegenprobe", [executable, "--mutate"], expected=1)
        require(control == failure, f"Falsche Gegenprobe bei {source}")


def fixed_names_probe(run):
    text_probe(run, "namen", "fixed_names", "Tactical/native_profile101.h",
               b"inline unsigned unit", b"inline bool decode(",
               "c39c4ac1571a3c8d3a7dead77eff87fffc96ac29d21c70a6015c34a156938273",
               b"PASS fixed names cases=2752512 accepted=2486274 rejected=266238\n",
               b"FAIL fixed name width=10 case=3\n")
    run.info["namen"] = dict(faelle=2752512, angenommen=2486274, abgelehnt=266238)


def host_format_probe(run):
    text_probe(run, "formatierung", "host_format", "sgp/NativeFormat.cpp",
               b"template<typename C> bool digit", b"template<typename C> int fail",
               "57b2dfa05e0127a36e6c27be0970fe3c14fe2bb7d7633a8c8695f0e300c674c6",
               b"PASS host format cases=128066 accepted=14783 rejected=113283 short=14779\n",
               b"FAIL host format case=1 stage=bytes\n")
    run.info["formatierung"] = dict(faelle=128066, angenommen=14783, abgelehnt=113283, knapp=14779)


def link_inputs(command, build):
    words = shlex.split(command)
    require(words[:2] == [":", "&&"] and words[-2:] == ["&&", ":"], "Unbekannte Ninja-Linkzeile")
    compiler, *args = words[2:-2]
    for pair in (["-Xlinker", "--dependency-file=CMakeFiles/p710_native_game.dir/link.d"],
                 ["-o", "p710_native_game"]):
        require(args.count(pair[0]) == 1, "Unerwartete Anzahl Linkausgaben")
        pos = args.index(pair[0])
        require(args[pos:pos + 2] == pair, "Unbekannter Ausgabepfad beim Testlink")
        del args[pos:pos + 2]
    inputs = []
    for arg in args:
        if arg.startswith("-"):
            require(arg in ("-g", "-O3", "-DNDEBUG", "-rdynamic", "-Wl,--compress-debug-sections=zstd")
                    or arg.startswith(("-l", "-Wl,-rpath,")),
                    f"Unbekannte Linkoption {arg}")
            inputs.append(arg)
        else:
            path = build / arg
            require(path.is_file(), f"Fehlende Linkeingabe {path}")
            inputs.append(path)
    return compiler, inputs


def compile_inputs(build, source, original=None):
    database = json.loads((build / "compile_commands.json").read_bytes())
    entries = [e for e in database if Path(e["file"]) == CACHE / "source" / source
               and (original is None or Path(e["directory"]) / e["output"] == original)]
    require(len(entries) == 1, f"Kein eindeutiger Compileraufruf für {source}")
    entry = entries[0]
    args = shlex.split(entry["command"])
    require(args[-4:] == ["-o", entry["output"], "-c", entry["file"]],
            f"Unbekannter Compileraufruf für {source}")
    return args[:-4], Path(entry["directory"]) / entry["output"]


class GameLink:
    def __init__(self, run, build, temporary, *, tag="probe"):
        self.run = run
        self.build = build
        self.work = temporary / build.name
        self.work.mkdir()
        self.prefix = build.name + "-" + tag + "-"
        line = run(self.prefix + "ninja", ["ninja", "-C", build, "-t", "commands", "-s", "p710_native_game"])
        self.compiler, self.inputs = link_inputs(line.decode(), build)

    def one(self, suffix):
        matches = [p for p in self.inputs if isinstance(p, Path) and p.as_posix().endswith(suffix)]
        require(len(matches) == 1, f"Keine eindeutige Spiel-Linkeingabe für {suffix}")
        return matches[0]

    def compile(self, original, source, probe, extra=()):
        args, obj = compile_inputs(self.build, source, original)
        require(args[0] == self.compiler and obj == original, f"Falsches Spielobjekt für {source}")
        obj = self.work / (probe + ".o")
        self.run(self.prefix + probe, [*args, *extra, "-o", obj, "-c", RUST / "playtest" / (probe + ".cpp")])
        return obj

    def link(self, wrappers, *, adapters=None, counted=False, imp_page=False):
        executable = self.work / "p710_native_game"
        symbols = sorted(complete_exports(set().union(*(adapters or {}).values())))
        if adapters is not None:
            check_archives(self.inputs, self.build, bool(adapters))
        traced = symbols
        counter = None
        if counted:
            counter = compile_counters(self, set(symbols), imp_page=imp_page)
            wrappers = [*wrappers, *symbols]
            wrappers.extend(native for name, native in MAP_RECORD_NATIVE.items() if name in symbols)
            if "ja2_audio_button" in symbols:
                wrappers.extend(("_Z13PlayJA2Samplejjjjj", "_Z21PlayJA2SampleFromFilePKcjjjj"))
            traced = [*symbols, *("__wrap_" + name for name in symbols)]
        trace = self.run(self.prefix + "link", [self.compiler, *self.inputs,
                         *(f"-Wl,--wrap={name}" for name in wrappers),
                         *(f"-Wl,--trace-symbol={name}" for name in traced), "-o", executable])
        if adapters is not None:
            self.run.info["adapter"][self.build.name] = (
                check_trace(trace, adapters, self.build, caller_paths(self.inputs, self.build, adapters),
                            counter=counter) if adapters else {})
            check_exports(self.run, self.prefix + "symbole", executable, set(symbols))
        return executable


def check_exports(run, label, game, expected, *, optional_groups=()):
    expected = complete_exports(expected)
    output = run(label, ["nm", "-g", "--defined-only", game])
    symbols = set(re.findall(r"^[0-9a-f]+ T (ja2_\w+)$", output.decode(), re.M))
    for group in optional_groups:
        if symbols.isdisjoint(group):
            expected = expected - group
    require(symbols == expected, f"ABI-Abweichung in {game} {sorted(symbols ^ expected)}")
    return symbols


def relocations(data):
    # objcopy darf beim Verschieben eines Symbols dessen Tabellenindex ändern.
    result = []
    for line in data.decode().splitlines():
        parts = line.split()
        if line.startswith("Relocation section "):
            result.append((parts[2], parts[-2]))
        elif len(parts) >= 5 and parts[2].startswith("R_"):
            result.append((parts[0], parts[2], *parts[3:]))
    require(result, "Keine Relokationen im Timer-Objekt")
    return result


def timer_link(link):
    pulse = "_ZN12_GLOBAL__N_110ApplyPulseERKN3ja210game_timer13ConfigurationE"
    timer = link.one("/Utils/Timer_Control.cpp.o")
    main = link.one("/p710_native_game.dir/NativeMain.cpp.o")
    inputs = [timer, main, link.one("/Utils/native_game_timer.cpp.o"),
              link.one("/foundation/libja2_clock_ffi.a"), link.build / "p710_native_game"]
    before = {path: digest(path) for path in inputs}
    private = link.work / "timer-control.o"
    run, prefix = link.run, link.prefix
    run(prefix + "objcopy", ["objcopy", f"--globalize-symbol={pulse}", timer, private])
    for key, option in (("text", "--hex-dump=.text"), ("relocs", "--relocs")):
        original, copy = (run(prefix + key + label, ["readelf", "--wide", option, obj])
                          for label, obj in (("-original", timer), ("-kopie", private)))
        if key == "relocs":
            original, copy = relocations(original), relocations(copy)
        else:
            require(b"0x00000000" in original, "Leerer Timer-Maschinencode")
        require(original == copy, f"Geändertes Timer-Objekt bei {key}")
    symbols = run(prefix + "nm", ["nm", "-g", "--defined-only", private])
    require(b" T " + pulse.encode() + b"\n" in symbols, "ApplyPulse in privater Kopie nicht aufrufbar")
    link.inputs[link.inputs.index(timer)] = private
    link.inputs[link.inputs.index(main)] = link.compile(timer, "Utils/Timer Control.cpp", "timer")
    executable = link.link(["ja2_game_timer_" + name for name in
                            ("accepted_tick", "advance_clocks", "update_countdown")])
    require(all(digest(p) == value for p, value in before.items()), "Spielobjekt beim Testlink verändert")
    run.info.setdefault("spielobjekte", {})[link.build.name] = {str(p): h for p, h in before.items()}
    return executable


def timer_state(cpp, rust, control):
    require(cpp == rust and cpp.endswith(b"374 checks passed\n"), "ApplyPulse-Zustand weicht ab")
    sha = hashlib.sha256(cpp).hexdigest()
    require(sha == "8cae88792e04c06526b26ce9829372cc3262911ab62ef04e13c313fca27c8b38",
            "ApplyPulse-Zustand weicht von der geprüften Pulsfolge ab")
    require(b"CONTROL progress countdown 15 -> 16\n" in control and
            control.endswith(b"FAIL progress TOVERHEAD expected=15 actual=16\n"),
            "ApplyPulse-Gegenprobe scheiterte aus anderem Grund")
    return dict(sha256=sha, bytes=len(cpp), pruefungen=374, pulse=7)


def timer_probe(run):
    with tempfile.TemporaryDirectory(dir=CACHE) as temporary:
        states = {}
        for variant in ("cpp", "rust"):
            game = timer_link(GameLink(run, CACHE / variant, Path(temporary)))
            states[variant] = run(variant + "-pulse", [game, "--" + variant], separate=True)
        run("pulse-gegenprobe", [game, "--rust", "--mutate-countdown"], separate=True, expected=1)
        control = (run.path / "pulse-gegenprobe.stderr.log").read_bytes()
        run.info["pulse"] = timer_state(states["cpp"], states["rust"], control)


def timer_wait_result(output, control):
    require(output == b"PASS: 1300061 waits digest=0x9e12337bd6125529\n",
            "Abweichung bei NextWait oder unvollständige Grenzmatrix")
    if control is not None:
        require(control == (b"CONTROL previous unsigned distance\n"
                            b"FAIL wait=125 deadline=119 expected=10 next=4\n"),
                "NextWait-Gegenprobe scheiterte aus anderem Grund")
    return output.decode().strip()


def timer_wait_probe(run, variant):
    build = CACHE / variant
    flags, adapter = compile_inputs(build, "Utils/native_game_timer.cpp")
    extra = [] if variant == "cpp" else [
        build / "foundation/libja2_clock_ffi.a", "-Wl,--wrap=ja2_game_timer_next_wait",
    ]
    with tempfile.TemporaryDirectory(dir=CACHE) as temporary:
        executable = Path(temporary) / "wait"
        run(variant + "-wait-link", [*flags, RUST / "playtest/timer_wait.cpp", adapter, *extra,
                                     "-pthread", "-ldl", "-lm", "-o", executable], build)
        output = run(variant + "-wait", [executable], build)
        control = None
        if variant == "rust":
            run("wait-gegenprobe", [executable, "--mutate-wrap"], build, separate=True, expected=1)
            control = (run.path / "wait-gegenprobe.stderr.log").read_bytes()
        run.info.setdefault("wartezeit", {})[variant] = timer_wait_result(output, control)


def palette_probe(run):
    expected = b"PASS: 2 allocation failures, 7 isolated format fallbacks, 2 standard palettes and shared light\n"
    with tempfile.TemporaryDirectory(dir=CACHE) as temporary:
        for side in ("cpp", "rust"):
            flags, adapter = compile_inputs(CACHE / side, "sgp/ImagePalette.cpp")
            executable = Path(temporary) / side
            run(side + "-palette-link", [*flags, RUST / "playtest/palette.cpp", adapter,
                                        "-Wl,--wrap=malloc", "-Wl,--wrap=calloc", "-o", executable])
            result = run(side + "-palette-grenzen", [executable])
            require(result == expected, f"Fehlender Grenznachweis im Palettenadapter von {side}")
    run.info["palette"] = expected.decode().strip()


PRESENT = "_ZN3sgp15SDLPresentation10Present565EPKvmm"
OBSERVERS = ("main", "_Z8GameLoopv", PRESENT, "DequeueEvent", "DequeueSpecificEvent",
             "_Z20MainMenuScreenHandlev", "_Z27GameInitOptionsScreenHandlev",
             "_Z18LaptopScreenHandlev", "_Z15MapScreenHandlev",
             "_Z8SaveGameiPwm", "_Z13LoadSavedGamei", "_Z20HandleFadeInCallbackv",
             "_Z11DoQuickLoadv", "_Z20SaveLoadScreenHandlev", "_Z16UnLockPauseStatev", "_Z11UnPauseGamev")


def observer_link(run, build, temporary, *, adapters=None, counted=False, mail=False, sound=False, clock=False,
                  ledger=False, laptop_clip=False, imp_page=False, flower_gallery=False, sector_cross=False,
                  sector_scroll=False, xml_post=False, fade=False, audio_sources=False, late_load=False):
    link = GameLink(run, build, temporary)
    timer = link.one("/Utils/Timer_Control.cpp.o")
    flags = ["-DJA2_TEST_RUST_CALLS"] if counted else []
    wrappers = OBSERVERS
    if counted and INSERT_NATIVE.keys() <= complete_exports(set().union(*(adapters or {}).values())):
        flags.append("-DJA2_TEST_POOL_INSERT")
        wrappers += tuple(INSERT_NATIVE.values())
    loop_guards = ("_ZN3sgp35DispatchQueuedNativeGameMouseEventsEh", "_ZN3sgp21NativeInputTerminatedEv")
    if counted:
        wrappers += loop_guards + ("_Z8FileOpenPcjhS_", "_Z9FileClosej",
                                   "_Z46LoadCurrentSectorsInformationFromTempItemsFilev",
                                   "_Z41InitExitGameDialogBecauseFileHackDetectedv",
                                   "_Z32SetRelativeStartAndEndPercentagehttPw", "_Z6InitAIv", "_Z13PostSchedulesv")
    if fade:
        flags.append("-DJA2_TEST_FADE")
        wrappers += ("smk_open_memory", "smk_info_all", "smk_get_video", "smk_close", "_Z9SoundStopj")
        wrappers += ("smk_get_palette", "smk_info_video", "_Z16LockVideoSurfacejPj", "_Z18UnLockVideoSurfacej",
                     "_Z16InvalidateRegioniiii")
        wrappers += ("_ZN18NativeAudioDecoder10OpenMemoryEPKvjRNSt7__cxx1112basic_stringIcSt11char_traitsIcESaIcEEE",
                     "_ZN18NativeAudioDecoder10ReadFramesEPfj")
        wrappers += ("smk_info_audio", "smk_enable_all", "smk_first", "smk_next",
                     "smk_get_audio_size", "smk_get_audio", "_Z19SoundPlayFromBufferPKcPKvjP10SOUNDPARMS")
        wrappers += ("_Z13SmkInitializev", "_Z14BinkInitializePvjj",
                     "_Z11SmkPlayFlicPKcjjh", "_Z12BinkPlayFlicPKcjjj",
                     "_Z12SmkPollFlicsv", "_Z13BinkPollFlicsv", "_Z27NativeSoundGetStreamOutcomej",
                     "_Z12SmkCloseFlicP7SMKFLIC", "_Z13BinkCloseFlicP8BINKFLIC",
                     "_Z11SmkShutdownv", "_Z17BinkShutdownVideov")
        wrappers += ("_Z20InitializeMusicListsv", "_Z18ShutdownMusicListsv", "_Z15SoundFileExistsPKcPcm")
        wrappers += ("_Z19InitJA2SplashScreenv", "_Z26DisplaySirtechSplashScreenv", "_Z13RefreshScreenPv")
        wrappers += ("_Z16InitScreenHandlev", "_Z17IntroScreenHandlev", "_Z8LuaIntrohjaj",
                     "_Z12InitMainMenuv", "_Z14MSYS_AddRegionP13_MOUSE_REGION", "_Z17MSYS_RemoveRegionP13_MOUSE_REGION",
                     "_Z12RemoveButtoni", "_Z17UnloadButtonImagei", "_Z27RestoreExternBackgroundRectssss")
        wrappers += ("_Z16FadeScreenHandlev", "_Z15GetLoadScreenIDssa", "_Z23DisplayLoadScreenWithIDh",
                     "_Z10FileExistsPKc", "_Z23AddStandardVideoSurfaceP13VSURFACE_DESCPj",
                     "_Z22BltStretchVideoSurfacejjiijP7SGPRectS0_",
                     "_Z30CreateLoadingScreenProgressBarh", "_Z30RemoveLoadingScreenProgressBarv",
                     "_Z17RenderProgressBarhj", "_Z25ColorFillVideoSurfaceAreajiiiit", "_Z9MusicPollh",
                     "_Z20DisplayWrappedStringttthihPwhhj")
    if xml_post:
        flags.append("-DJA2_TEST_XML_POST")
        wrappers += ("_Z21ReadInSmallFacesStatsP21RPC_SMALL_FACE_VALUESPc",
                     "_Z19ReadInAimOldArchivePch", "_Z24ReadInDifficultySettingsPch")
    if ledger:
        flags.append("-DJA2_TEST_LEDGER")
        wrappers += ("_Z9HandleAIMv", "_Z13HandleAimSortv", "_Z20HandleAimFacialIndexv", "_Z16HandleAIMMembersv")
        wrappers += ("_Z28SaveSquadInfoToSavedGameFilej", "_Z30LoadSquadInfoFromSavedGameFilePPc",
                     "_Z37LoadMapScreenMessagesFromSaveGameFilePPc", "_Z20MainGameScreenHandlev",
                     "_Z17HandleEnricoEmailv", "_Z28RequestToggleTimeCompressionv",
                     "_Z33HandleDisplayOfSelectedMercArrowsv", "_Z18UpdateVideoOverlayP18VIDEO_OVERLAY_DESCjh",
                     "_Z14GetVideoObjectPP12TAG_HVOBJECTj", "_Z14BltVideoObjectjP12TAG_HVOBJECTtiijP6blt_fx")
        if counted:
            wrappers += ("_Z30SaveStrategicEventsToSavedGamej", "_Z32LoadStrategicEventsFromSavedGamePPc")
    if clock:
        flags.append("-DJA2_TEST_WORLD_CLOCK")
        wrappers += ("_Z11UpdateClockv",)
    if sound:
        flags.append("-DJA2_TEST_SOUND")
        wrappers += ("SDL_PutAudioStreamData",)
    if mail:
        flags.append("-DJA2_TEST_MAIL")
        wrappers += ("_Z11HandleEmailv", "_ZN3sgp27DequeueNativeGameMouseEventEP9InputAtom")
    if flower_gallery:
        flags.append("-DJA2_TEST_FLOWER_GALLERY")
    if imp_page:
        flags.append("-DJA2_TEST_IMP_PAGE")
        wrappers += ("_ZN3sgp18DrawNativeFontTextEiiPKwb",)
    if audio_sources:
        require(sector_scroll and fade, "Tonquellen brauchen den Sektorvergleich und den Ladepuffer")
        flags.append("-DJA2_TEST_AUDIO_SOURCES")
        wrappers += ("_Z9SoundPlayPcP10SOUNDPARMS", "_Z14SoundSetVolumejj", "_Z11SoundSetPanjj")
    if sector_scroll:
        flags.append("-DJA2_TEST_SECTOR_SCROLL")
        wrappers += ("_Z24BeginNativeOverlayScrollv", "_Z21RenderStaticWorldRectssssh",
                     "_Z25FinishNativeOverlayScrollii", "_Z22EndNativeOverlayScrollb")
    if sector_cross:
        flags.append("-DJA2_TEST_WARP")
        wrappers += ("SimulateMouseMovement", "SDL_WarpMouseInWindow",
                     "_ZN3sgp21NativeLogicalToWindowERKNS_26NativePresentationGeometryEddRdS3_")
    if laptop_clip:
        flags.append("-DJA2_TEST_LAPTOP_CLIP")
        wrappers += ("RestrictMouseCursor",)
    if mail or ledger:
        wrappers += ("_Z23IanDisplayWrappedStringttthihPwhhj",)
    if late_load:
        flags.append("-DJA2_TEST_LATE_LOAD_FAILURE")
        wrappers += ("_Z10TrashWorldv", "_Z16InitTacticalSaveh", "_Z16TrashAllSoldiersv",
                     "_Z17ShutdownNPCQuotesv", "_Z18EmptyDialogueQueuev",
                     "_Z18LoadDataFromBufferPvRPciS0_iPKc", "_Z18LoadDataFromBufferPvRPciPKc",
                     "_Z18SetFastForwardModeh",
                     "_Z19ToggleShowTownsModev", "_Z20SetClockSpeedPercentf",
                     "_Z21FreeGlobalMessageListv", "_Z21ZeroAnimSurfaceCountsv",
                     "_Z22ShutdownStrategicLayerv", "_Z29StopAnyCurrentlyTalkingSpeechv",
                     "_Z20ValidateDataInBufferPcS_ii")
    observer = link.compile(timer, "Utils/Timer Control.cpp", "observer", flags)
    if fade:
        # Der Beobachter referenziert die echten Bink-Dienste aus dem statischen Archiv.
        link.inputs.insert(link.inputs.index(link.one("/libp710_movies.a")), observer)
    else:
        link.inputs.append(observer)
    if late_load:
        link.inputs.append(link.compile(timer, "Utils/Timer Control.cpp", "late_load"))
    executable = link.link(wrappers, adapters=adapters, counted=counted, imp_page=imp_page)
    shutil.copytree(build / "Fonts", link.work / "Fonts")
    if counted:
        loop = run(link.prefix + "screen-cycle", ["objdump", "-d", "--disassemble=_Z8GameLoopv", executable])
        dispatch, terminal = (b"<__wrap_" + name.encode() + b">" for name in loop_guards)
        require(loop.count(dispatch) == loop.count(terminal) == 1 and loop.index(dispatch) < loop.index(terminal),
                "Mausereignisse und Abbruchprüfung sind nicht eindeutig an GameLoop gebunden")
    checks = [("_ZN3sgp18RefreshNativeVideoEv", "__wrap_" + PRESENT), ("__wrap_" + PRESENT, PRESENT)]
    if counted:
        checks.extend(("__wrap_" + name, name) for name in loop_guards)
    for symbol, target in checks:
        calls = run(link.prefix + symbol, ["objdump", "-d", "--disassemble=" + symbol, executable])
        require(b"<" + target.encode() + b">" in calls, f"Fehlender Aufruf von {target}")
    return executable
