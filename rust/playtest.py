#!/usr/bin/env python3
"""C++ und Rust in eigenen Xvfb-Profilen bis zur Karte oder zum erneuten Laden spielen."""

import argparse
import json
import os
import platform
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path
from statistics import median

from game_probe import DISPLAY, build_window, digest, observer_link
from parity import PROFILES, Run, check_adapter, check_game, cmake_build
from playtest.calls import check_block_visits, check_save_entry, check_load_slot, check_input_flow, check_header_flow, check_gate_steps, check_prefix_steps, check_chain_steps, check_handoff_steps, check_teardown, check_pool_routes, check_pool_steps, check_entry_visits, check_reinforce_visits, check_resume_visits
from parity_cache import CACHE, RUST, SWITCHES, directory, engine_options, locked, require, write_atomic
from playtest import bink, intro, late_load, levels, loading, menu, player, playlist, position, progress, smkaudio, smkplay, splash, xml_post
from playtest.backends import complete_exports, all_adapters, check_pair
from playtest.calls import check_pilot_visits, check_campaign_visits, check_final_visits, check_postload_visits, check_world_visits, check_mine_visits, check_schedule_visits, check_section_visits, check_transfer_visits
from playtest.calls import (check_sector_file_visits, check_knowledge_visits, check_quote_visits, check_table_visits, check_dealer_visits, check_general_visits, check_team_visits, check_option_visits, check_prefix_visits, check_embedded_visits, check_laptop_visits, check_profile_visits, check_soldier_visits, soldier_calls, LIGHTING, XML_LIST, XML_LOAD, XML_MAP, XML_PAIR, XML_RECORD, XML_TABLE, check_list_rows,
                            check_ambient_rows, check_audio_rows, check_cache_rows, check_voice_rows, check_music_rows,
                            check_decode_rows, check_media_rows, check_cursor_rows, check_font_rows, check_language_rows, check_load_rows, check_map_rows,
                            check_loop_rows, check_fade_rows, fade_sequence, check_main_rows, check_mount_rows, check_options_rows, check_platform_rows, check_screen_rows,
                            check_canvas_rows, check_caption_rows, check_control_rows, check_decor_rows, check_flow_rows,
                            check_help_rows, check_pair_rows, check_post_rows, check_pick_rows, check_picture_rows, check_record_rows,
                            check_confine_rows, check_coords_rows, check_parts_rows, check_style_rows, check_sweep_rows,
                            check_camera_rows, check_frame_rows, check_grid_rows, check_iso_rows, check_motion_rows, check_region_rows, check_registry_rows, check_world_rows,
                            check_xml_rows, field_cycles, inventory_attempts, parse as parse_calls)
from playtest.drive import ledger_options
from playtest.metrics import (comparable, compare, state_digest, summarize, verify_empty_messages,
                              verify_flower_gallery, verify_imp_page, verify_mail, verify_menu, verify_strip)


def build_pair(run, work):
    full = run.args.profile == "gesamt"
    switch = "ALL" if full else PROFILES[run.args.profile]["switch"]
    window = build_window(run, work)
    games = {}
    for side in ("cpp", "rust"):
        variant = "reference" if full and side == "cpp" else side
        if run.args.release:
            variant = "release-" + variant
        build = CACHE / variant
        opts = engine_options(switch, side) | {"CMAKE_BUILD_TYPE": run.info["build"]}
        cmake_build(run, build, CACHE / "source/platform/linux", opts, ["p710_native_game"])
        adapters = None
        if full:
            adapters = all_adapters(PROFILES) if side == "rust" else {}
            symbols, usage, check = check_game(run, build)
            require(symbols == complete_exports(set().union(*adapters.values())), "Spiel-ABI ohne passenden Adapter")
            if side == "cpp":
                reference = usage, check
            else:
                require(reference == (usage, check), "Hilfe oder Profilprüfung weicht ab")
        else:
            check_adapter(run, build, PROFILES[run.args.profile], side == "rust", game_only=True)
        original = build / "p710_native_game"
        game = observer_link(run, build, work, adapters=adapters, counted=run.args.rust_calls and side == "rust",
                             mail=run.args.mail, sound=run.args.sound, clock=run.args.world_clock,
                             ledger=run.args.ledger, laptop_clip=run.args.laptop_clip, imp_page=run.args.imp_page,
                             flower_gallery=run.args.flower_gallery, sector_cross=run.args.sector_cross,
                             sector_scroll=run.args.sector_scroll, xml_post=run.args.rust_calls,
                             audio_sources=run.args.audio_sources,
                             fade=run.args.rust_calls,
                             late_load=run.args.late_load_failure or run.args.late_reader_failure or
                             run.args.late_team_failure or run.args.late_clock_failure or
                             run.args.late_event_failure or run.args.late_laptop_failure or run.args.late_profile_failure)
        games[side] = (game, original, window)
        run.info["spiele"][side] = dict(original_sha256=digest(original), probe_sha256=digest(game),
                                       optionen=run.info["konfiguration"][variant])
    a, b = (run.info["spiele"][key]["optionen"] for key in ("cpp", "rust"))
    check_pair(a, b, switch)
    return games


def parse_regular_calls(data, expected, events):
    """Gezählte reguläre drive-Spuren: ein gemeldeter Ladebildschirm,
    tatsächliche Seitenwechsel und Schnellladeanforderungen. Keine Auswertung
    ungezählter Läufe oder privater Sondertreiber über diesen Einstieg.
    """
    counts = parse_calls(data, expected)
    def row(symbol, fields):
        item = counts.get(symbol, {})
        require(item.get("status_abweichend") == 0,
                f"Fehlender oder abweichender Suchbeleg: {symbol}")
        require(all(type(item.get(field)) is int and item[field] >= 0 for field in fields),
                f"Unvollständiger Suchbeleg: {symbol}")
        return item
    boot = row("ja2_platform_boot", ("menue",))
    frame = row("ja2_platform_menu_frame", ("eintritt",))
    menus = boot["menue"] + frame["eintritt"]
    require(menus > 0, "Kein belegter Menüeintritt für die Spielstandsuche")
    scans = row("ja2_save_scan", ("aufrufe", "liste", "existenz"))
    lists = menus + sum(event["name"] in ("quick_load", "load_screen", "save_page")
                        for event in events)
    require(scans["liste"] == lists and scans["existenz"] == menus and
            scans["aufrufe"] == lists + menus,
            "Unvollständige oder zusätzliche Spielstandsuchen je Suchmodus")
    if "ja2_save_read_header" in counts:
        heads = row("ja2_save_read_header", ("aufrufe", "validierungen", "erfolge"))
        if "ja2_save_slot" in counts:
            slots = row("ja2_save_slot", ("aufrufe",))
            require(heads["aufrufe"] == slots["aufrufe"], "Kopfleser und Slotprüfung ungleich")
        if "ja2_save_header" in counts:
            checked = row("ja2_save_header", ("aufrufe",))
            require(heads["validierungen"] == checked["aufrufe"], "Fehlende oder zusätzliche Stringprüfung")
        versions = row("ja2_save_version", ("aufrufe",))["aufrufe"] if "ja2_save_version" in counts else 0
        quick = sum(e["name"] == "quick_load" and e.get("rc") == 1 for e in events)
        manual = False
        pending_manual = False
        manual_attempts = manual_successes = 0
        for event in events:
            if event["name"] == "load_screen":
                manual = True
            elif event["name"] == "quick_load":
                manual = pending_manual = False
            elif manual and event["name"] == "load_before":
                manual_attempts += 1
                pending_manual = True
            elif manual and event["name"] == "load_return":
                if not pending_manual:
                    manual_attempts += 1
                if event.get("rc") == 1:
                    manual_successes += 1
                pending_manual = False
        require(heads["aufrufe"] >= manual_attempts, "Fehlender Kopflesepfad beim manuellen Ladeauftrag")
        if "ja2_save_version" in counts:
            require(versions >= manual_successes, "Fehlende Versionsprüfung beim erfolgreichen Laden über den Bildschirm")
        require(heads["erfolge"] >= quick + max(versions, manual_successes),
                "Fehlende gelesene und geprüfte Köpfe für Ladeaufträge")
    return counts


def launch(run, games, side, name, extra):
    raw = run.path / (name + ".json")
    counted = run.args.rust_calls and side == "rust"
    if run.args.mail:
        extra = [*extra, "--mail"]
    if run.args.sound:
        extra = [*extra, "--sound"]
    if run.args.late_load_failure:
        extra = [*extra, "--late-load-failure"]
    if run.args.late_reader_failure:
        extra = [*extra, "--late-reader-failure"]
    if run.args.late_team_failure:
        extra = [*extra, "--late-team-failure"]
    if run.args.late_event_failure:
        extra = [*extra, "--late-event-failure"]
    if run.args.late_profile_failure:
        extra = [*extra, "--late-profile-failure"]
    if run.args.late_laptop_failure:
        extra = [*extra, "--late-laptop-failure"]
    if run.args.late_clock_failure:
        extra = [*extra, "--late-clock-failure"]
    if run.args.laptop_clip:
        extra = [*extra, "--laptop-clip"]
    extra = [*extra, *ledger_options(run.args)]
    if run.args.world_clock:
        extra = [*extra, "--world-clock"]
        if run.args.midnight:
            extra = [*extra, "--midnight"]
        if run.args.player_pause:
            extra = [*extra, "--player-pause"]
    if run.args.rust_calls and "--seed" in extra:
        extra = [*extra, "--slot-arrow"]
    panel = run.args.mail_help and "--seed" not in extra
    if panel:
        extra = [*extra, "--mail-help"]
        if run.args.imp_page:
            extra = [*extra, "--imp-page"]
        if run.args.flower_gallery:
            extra = [*extra, "--flower-gallery"]
        if run.args.mail_delete:
            extra = [*extra, "--mail-delete"]
    if run.args.loading_stretch is not None:
        extra = [*extra, "--loading-stretch", str(run.args.loading_stretch)]
    if run.args.hint_mod:
        extra = [*extra, "--hint-mod"]
    if run.args.intro:
        extra = [*extra, "--intro"]
        if run.args.intro_end:
            extra = [*extra, "--intro-end"]
        if run.args.bink_mod:
            extra = [*extra, "--bink-mod"]
            if run.args.bink_audio:
                extra = [*extra, "--bink-audio"]
    if run.args.menu_layout:
        extra = [*extra, "--menu-layout"]
    if run.args.menu_click:
        extra = [*extra, "--menu-click"]
    if run.args.fixed_loading:
        extra = [*extra, "--fixed-loading"]
    if run.args.archive_mod:
        extra = [*extra, "--archive-mod"]
    if run.args.music_mod:
        extra = [*extra, "--music-mod"]
    if counted:
        extra = [*extra, "--rust-calls"]
    server, driver = [], []
    if run.args.cpus:
        game_cpu, server_cpu = run.args.cpus
        server = ["taskset", "-c", server_cpu]
        driver = ["taskset", "-c", game_cpu]
    command = [*server, "xvfb-run", "-a", "-s", DISPLAY, *driver, sys.executable, "-B",
               RUST / "playtest/drive.py", *games[side], raw, *extra]
    with ExitStack() as stack:
        def buffer(label):
            return stack.enter_context(os.fdopen(os.memfd_create(label), "w+b"))

        strip = buffer("ja2-a9-strip") if run.args.sector_scroll and "--seed" not in extra else None
        pictures = buffer("ja2-loading") if run.args.rust_calls else None
        tables = buffer("ja2-xml-post") if run.args.rust_calls else None
        late = buffer("ja2-late-load") if (run.args.late_load_failure or run.args.late_reader_failure or
                                             run.args.late_team_failure or run.args.late_clock_failure or
                                             run.args.late_event_failure or run.args.late_laptop_failure or run.args.late_profile_failure) else None
        if strip is not None:
            command.extend(("--sector-scroll", strip.fileno()))
            if run.args.audio_points:
                command.append("--audio-points")
            if run.args.audio_sources:
                command.append("--audio-sources")
        if tables is not None:
            command.extend(("--xml-post", tables.fileno()))
        if pictures is not None:
            command.extend(("--loading", pictures.fileno()))
        if late is not None:
            command.extend(("--late-load-fd", late.fileno()))
        run(name, command, pass_fds=tuple(f.fileno() for f in (strip, tables, pictures, late) if f is not None))
        trace = json.loads(raw.read_bytes())
        if late is not None:
            late.seek(0)
            data = late.read(4097)
            details = (late_load.verify_clock(data, trace["events"], trace["late_load"])
                       if run.args.late_clock_failure else
                       late_load.verify_event(data, trace["events"], trace["late_load"], laptop=run.args.late_laptop_failure,
                                              profile=run.args.late_profile_failure)
                       if run.args.late_event_failure or run.args.late_laptop_failure or run.args.late_profile_failure else
                       late_load.verify_team(data, trace["events"], trace["late_load"])
                       if run.args.late_team_failure else
                       late_load.verify_reader(data, trace["events"], trace["late_load"])
                       if run.args.late_reader_failure else
                       late_load.verify(data, trace["events"], trace["late_load"]))
            key = ("uhr_ladefehler" if run.args.late_clock_failure else
                   "ereignis_ladefehler" if run.args.late_event_failure else
                   "profil_ladefehler" if run.args.late_profile_failure else
                   "laptop_ladefehler" if run.args.late_laptop_failure else
                   "team_ladefehler" if run.args.late_team_failure else
                   "taktischer_ladefehler" if run.args.late_reader_failure else "spaeter_ladefehler")
            saved = {field: trace["late_load"][field] for field in ("bytes", "sha256")}
            if run.args.late_event_failure or run.args.late_laptop_failure or run.args.late_profile_failure:
                saved["ausgeblendete_pufferbytes"] = details.pop("ausgeblendete_pufferbytes")
            require(details == run.info.setdefault(key, details),
                    "Später Ladefehler weicht zwischen C++ und Rust ab")
            run.info.setdefault(key + "_dateien", {})[name] = saved
        if pictures is not None:
            pictures.seek(0)
            data = pictures.read(loading.LIMIT + 1)
            key = "kalt" if "--seed" in extra else "start"
            if not hasattr(run, "loading_data"):
                run.loading_data = {}
            picture_data, titles = playlist.verify(data, mod=run.args.music_mod)
            catalog = data[len(picture_data):]
            if not hasattr(run, "playlist_data"):
                run.playlist_data = catalog
            require(catalog == run.playlist_data, "Musiksuche und Listenbytes weichen ab")
            data = picture_data
            if run.args.audio_sources and strip is not None:
                data, run.source_packet, checked = position.verify(data, getattr(run, "source_packet", None))
                run.info["tonquellen"] = checked
            if run.args.audio_points and strip is not None:
                data, run.level_packet, checked = levels.verify(data, getattr(run, "level_packet", None))
                run.info["tonpunkte"] = checked
            require(titles == run.info.setdefault("titellisten", titles), "Abweichende Musiklisten")
            details = loading.verify(data, run.loading_data.get(key), sector=run.args.first_sector,
                                     cold=key == "kalt", fixed=run.args.fixed_loading,
                                     stretch=run.args.loading_stretch, hint_mod=run.args.hint_mod,
                                     intro=run.args.intro, natural=run.args.intro_end, bink=run.args.bink_mod)
            run.info.setdefault("ladebilder", {})[name] = details
            if run.args.intro and not run.args.bink_mod:
                smkaudio.check_profile(details["smk_ton"], cold=key == "kalt",
                                       sound=run.args.sound, natural=run.args.intro_end)
            run.loading_data.setdefault(key, data)
        if strip is not None:
            strip.seek(0)
            pixels = strip.read(1280 * 720 * 2 + 1)
            run.info["a9_streifen"] = verify_strip(trace["events"], pixels, getattr(run, "scroll_pixels", None))
            run.scroll_pixels = pixels
        if tables is not None:
            tables.seek(0)
            data = tables.read(xml_post.DATA_SIZE + 1)
            summary = xml_post.verify(data, getattr(run, "xml_tables", None), archive_mod=run.args.archive_mod)
            run.info.setdefault("xml_nachbereitung", {})[name] = summary
            if not hasattr(run, "xml_tables"):
                run.xml_tables = data
    if run.args.rust_calls:
        require("fades" in trace, "Beobachter der Bildübergänge fehlt")
        sequence = fade_sequence(trace["fades"], loading=any(e["name"] == "load_fade" for e in trace["events"]))
        key = "kalt" if "--seed" in extra else "start"
        startspur = trace.get("spielstart")
        intro_state = intro.verify(startspur, trace["events"], enabled=run.args.intro,
                                   cold=key == "kalt", natural=run.args.intro_end)
        run.info.setdefault("intro", {})[name] = intro_state
        player_rows = trace.get("videoplayer")
        player_state = player.verify(player_rows, startspur, intro_state, natural=run.args.intro_end,
                                     bink=run.args.bink_mod)
        run.info.setdefault("videoplayer", {})[name] = player_state
        bink_state = bink.verify(trace.get("bink_ablauf"), player_rows, player_state, mod=run.args.bink_mod)
        bink.verify_audio(trace.get("bink_ton"), trace["bink_ablauf"], bink_state, enabled=run.args.bink_audio)
        run.info.setdefault("bink_ablauf", {})[name] = bink_state
        smk_state = smkplay.verify(trace.get("smk_ablauf"), player_rows, player_state,
                                   sound=run.args.sound, natural=run.args.intro_end, bink=run.args.bink_mod)
        run.info.setdefault("smk_ablauf", {})[name] = smk_state
        stable = [row[:-1] for row in player_rows]
        require(stable == run.info.setdefault("videodienste", {}).setdefault(key, stable),
                "Abweichende Videodienste zwischen C++ und Rust")
        normal = [row[:-1] for row in startspur]
        require(startspur and normal == run.info.setdefault("spielstart", {}).setdefault(key, normal),
                "Abweichende Startfolge zwischen C++ und Rust")
        hauptmenue = menu.verify(trace.get("hauptmenue"), cold=key == "kalt", click=run.args.menu_click)
        menu_state = menu.stable(hauptmenue)
        widgets = menu.verify_widgets(trace.get("menueelemente"), hauptmenue, changed=run.args.menu_layout)
        menu_state["schaltflaechen"] = widgets
        require(menu_state == run.info.setdefault("menuezustand", {}).setdefault(key, menu_state),
                "Abweichender Hauptmenüzustand zwischen C++ und Rust")
        run.info.setdefault("hauptmenue", {})[name] = hauptmenue
        if not hasattr(run, "progress_data"):
            run.progress_data = {}
        bars, balken = progress.verify(trace.get("balken"), run.progress_data.get(key),
                                       sector=run.args.first_sector)
        run.progress_data.setdefault(key, bars)
        run.info.setdefault("fortschritt", {})[name] = balken
        require(sequence == run.info.setdefault("bilduebergaenge", {}).setdefault(key, sequence),
                "Abweichende Bildübergänge zwischen C++ und Rust")
    if run.args.sector_cross:
        key = "a9_zeiger_kalt" if "--seed" in extra else "a9_zeiger"
        require(trace["pointer_warps"] == run.info.setdefault(key, trace["pointer_warps"]),
                "Beim Versetzen in A9 weichen Fenstergeometrie oder SDL-Position ab")
    if run.args.laptop_clip and "--seed" not in extra:
        require(trace["laptop_clip"] == run.info.setdefault("laptop_maus", trace["laptop_clip"]),
                "Abweichende Mausbegrenzung am Laptop")
    if run.args.first_sector and "--seed" not in extra:
        steps = [(e["name"], e["slot"], e["rc"]) for e in trace["events"] if e["name"].startswith("sector_")]
        require(steps == run.info.setdefault("erster_sektor", steps), "Abweichender Einstieg in den ersten Sektor")
        if run.args.sector_cross:
            hired = [e["slot"] for e in trace["events"] if e["name"] == "booked"]
            require(len(hired) == 1 and hired[0] == run.info.setdefault("a9_profil", hired[0]),
                    "Profilkennung der Anwerbung weicht ab")
    if run.args.team:
        sequence = [(e["name"], e["slot"], e["rc"]) for e in trace["events"] if e["name"].startswith("team_")]
        require(len(sequence) == 30 and sequence == run.info.setdefault("teamsortierung", sequence),
                "Reihenfolge der Teamzeilen abweichend")
        nav = [(e["name"], e["slot"], e["rc"]) for e in trace["events"] if e["name"].startswith("nav_")]
        require(len(nav) in (14, 16) and nav == run.info.setdefault("teamnavigation", nav),
                "Profil oder Auswahlmarkierung zwischen Spielvarianten abweichend")
        team_marks = [(e["name"], e["slot"], e["rc"]) for e in trace["events"] if e["name"].startswith("panel_")]
        require(len(team_marks) == 9 and team_marks == run.info.setdefault("teamgruppen", team_marks),
                "Gruppenwahl oder Mausregionen zwischen Spielvarianten abweichend")
    if run.args.messages:
        rows = trace["message_rows"]
        require(len(rows) == 8 and rows == run.info.setdefault("meldungsbilder", rows),
                "Abweichende Bildausschnitte der Kartenmeldungen")
        positions = [(e["name"], e["slot"], e["rc"]) for e in trace["events"] if e["name"].startswith("msg_")]
        require(len(positions) == 24 and positions == run.info.setdefault("meldungsleiste", positions),
                "Meldungsring oder Position des Schiebereglers abweichend")
    if run.args.hire and run.args.save:
        require(trace["contract"] == run.info.setdefault("vertrag", trace["contract"]),
                "Vertrag, Termin oder Buchdateien zwischen Spielvarianten abweichend")
    if run.args.ledger and "--seed" not in extra:
        require(trace["ledger_rows"] == run.info.setdefault("laptopzeilen", trace["ledger_rows"]),
                "Abweichende Laptopbilder, Sortierschlüssel oder A.I.M.-Reihenfolgen")
    if run.args.world_clock:
        states = {e["name"]: e["rc"] for e in trace["events"] if e["name"].startswith("clock_")}
        require(states == run.info.setdefault("weltuhr", states), "Abweichung bei der Weltuhr")
    if run.args.sound:
        run.info.setdefault("audioausgabe", {})[name] = trace["audio"]
    if run.args.mail:
        verify_mail(trace["events"], cold="--seed" in extra, delete="--mail-delete" in extra)
    if panel:
        if run.args.imp_page:
            labels = verify_imp_page(trace)
            require(labels == run.info.setdefault("imp_beschriftungen", labels),
                    "Abweichung bei den vier I.M.P.-Beschriftungen")
        if run.args.flower_gallery:
            images = verify_flower_gallery(trace)
            require(images == run.info.setdefault("galeriebilder", images),
                    "Abweichung bei den Galeriepositionen oder Blumenbildern")
        letter = [[e["slot"], e["rc"]] for e in trace["events"]
                  if e["name"] in ("letter_text", "letter_bounds")]
        require(len(letter) == 2 and letter == run.info.setdefault("nachrichtentext", letter),
                "Nachrichtentext oder Platzierung weicht ab")
        orders = [(e["slot"], e["rc"]) for e in trace["events"] if e["name"] == "subject_order"]
        require(len(orders) == 2 and orders[0][0] != orders[1][0]
                and orders == run.info.setdefault("betreffsortierung", orders),
                "Abweichende Nachrichtenfolge bei der Betreffsortierung")
        rows = trace["subject_rows"]
        require(len(rows) == 2 and rows[0] != rows[1] and rows == run.info.setdefault("postzeilen", rows),
                "Abweichende Postfachzeilen nach Betreffsortierung")
        require(trace["mail_panel"] == run.info.setdefault("posthilfe", trace["mail_panel"]),
                "Abweichende Posthilfe oder abweichender Hintergrund")
    if counted:
        counts = parse_regular_calls(trace["rust_calls"], complete_exports(set().union(*all_adapters(PROFILES).values())),
                                     trace["events"])
        check_audio_rows(counts, trace.get("audio"))
        ambient = check_ambient_rows(counts, sector=run.args.first_sector,
                                     save=run.args.sector_save, cold="--seed" in extra)
        run.info.setdefault("umgebungsklaenge", {})[name] = ambient
        check_media_rows(counts, sound=run.args.sound, video=run.args.bink_mod)
        check_cache_rows(counts, run.args.sound, cold="--seed" in extra)
        check_voice_rows(counts, run.args.sound)
        check_music_rows(counts, run.args.sound)
        sources = run.args.audio_sources and "--seed" not in extra
        natural = position.check_calls(counts, sources=sources, sector=run.args.first_sector and "--seed" not in extra)
        run.info.setdefault("quellenregulaer", {})[name] = natural
        regular = levels.check_calls(counts, points=run.args.audio_points and "--seed" not in extra, sources=sources)
        run.info.setdefault("pegelregulaer", {})[name] = regular
        playlist.check_calls(counts)
        check_decode_rows(counts, run.args.sound)
        check_xml_rows(counts)
        check_pair_rows(counts)
        check_record_rows(counts, hint_mod=run.args.hint_mod)
        check_list_rows(counts)
        check_language_rows(counts)
        loading.check_calls(counts, details)
        menu.check_calls(counts, hauptmenue)
        menu.check_widgets(counts, hauptmenue)
        intro.check_calls(counts, intro_state, natural=run.args.intro_end)
        player.check_calls(counts, player_state, natural=run.args.intro_end, bink=run.args.bink_mod)
        bink.check_calls(counts, bink_state)
        bink.check_blits(counts, bink_state)
        bink.check_decoder(counts, bink_state)
        smkplay.check_calls(counts, smk_state, bink=run.args.bink_mod)
        smkplay.check_blits(counts, smk_state)
        smkaudio.check_calls(counts, details["smk_ton"])
        splash.check_calls(counts, details["startbilder"])
        progress.check_calls(counts, balken)
        progress.check_panel(counts, balken, details.get("hinweise"))
        check_fade_rows(counts, trace["fades"])
        screen_cycles = check_loop_rows(counts, trace["events"][-1]["loop"], trace["screen_cycles"])
        run.info.setdefault("bildschirmzyklen", {})[name] = screen_cycles
        check_main_rows(counts)
        check_platform_rows(counts, sound=run.args.sound)
        check_mount_rows(counts)
        check_options_rows(counts, sound=run.args.sound, document=run.args.document_mod)
        check_screen_rows(counts)
        check_load_rows(counts)
        check_post_rows(counts)
        check_map_rows(counts)
        check_font_rows(counts, panel=panel)
        check_region_rows(counts, panel=panel)
        check_help_rows(counts, panel=panel)
        check_pick_rows(counts, panel=panel)
        clips = trace["laptop_clip"][0] if run.args.laptop_clip and "--seed" not in extra else 0
        check_confine_rows(counts, clips=clips)
        if run.args.sector_cross:
            require(counts["ja2_input_window"]["versetzen"] == len(trace["pointer_warps"]) and
                    counts["ja2_blt_viewport_to_window"]["aufrufe"] >= len(trace["pointer_warps"]) and
                    not counts["ja2_blt_viewport_to_window"]["status_abweichend"],
                    "Fehlende oder fehlgeschlagene Rust-Projektion in A9")
        moved = run.args.sector_scroll and "--seed" not in extra
        check_world_rows(counts, moved=moved)
        check_motion_rows(counts, moved=moved)
        check_camera_rows(counts, moved=moved)
        check_iso_rows(counts, moved=moved)
        check_grid_rows(counts, moved=moved)
        check_frame_rows(counts, presents=trace["events"][-1]["presents"])
        if moved:
            flow = counts["ja2_blt_video_refresh"]
            scroll = counts["ja2_blt_scroll"]
            require(flow["erster"] > 0 and not scroll["status_abweichend"] and
                    scroll["aufrufe"] >= 2 * flow["plan"], "Fehlende Scrollplanung oder -ausgabe in A9")
        check_coords_rows(counts, clips=clips)
        check_parts_rows(counts, gallery=panel and run.args.flower_gallery)
        check_style_rows(counts, panel=panel)
        check_canvas_rows(counts, panel=panel)
        check_caption_rows(counts, panel=panel)
        if panel and run.args.imp_page:
            require(counts["ja2_input_gui_wrap"]["ausgabe"] >= 4 and counts["ja2_input_gui_wrap"]["messen"] > 0,
                    "Zeilenumbruch der I.M.P.-Beschriftungen fehlt in Rust")
        check_flow_rows(counts, panel=panel)
        check_sweep_rows(counts, panel=panel)
        check_picture_rows(counts, panel=panel)
        check_decor_rows(counts, panel=panel)
        check_control_rows(counts, panel=panel)
        check_registry_rows(counts, panel=panel)
        if run.args.mail_help:
            check_cursor_rows(counts)
        require(all(counts["ja2_text_xml_" + key]["aufrufe"] == 0 for key in ("start", "data", "end")),
                "Unerwarteter Briefingpfad ohne bekannte Kapazität")
        require(all(row["status_abweichend"] == 0 for key, row in counts.items() if key.startswith("ja2_map_")),
                "Unerwartete Antwort der Kartenfilter")
        require(all(row["status_abweichend"] == 0 for key, row in counts.items() if key.startswith("ja2_laptop_")),
                "Unerwartete Entscheidung bei einer Laptopaktion")
        require(all(row["status_abweichend"] == 0 for key, row in counts.items() if key.startswith("ja2_event_")),
                "Unerwartete Entscheidung bei der Ereignisplanung")
        require(all(row["status_abweichend"] == 0 for key, row in counts.items() if key.startswith("ja2_save_")),
                "Unerwartete Entscheidung zu einem Spielstand")
        require(all(row["status_abweichend"] == 0 for key, row in counts.items() if key.startswith("ja2_file_")),
                "Unerwartete FileMan-Entscheidung im Spiel")
        require(counts["ja2_input_key"]["status_abweichend"] == 0 and
                counts["ja2_input_bound"]["status_abweichend"] == 0,
                "Abweichung im Tastaturzustand oder bei einer Belegungsabfrage")
        require(counts["ja2_input_barrier"]["status_abweichend"] == 0,
                "Falsche Mausbegrenzung oder Rückfall auf C++ nach dem Rust-Aufruf")
        if run.args.laptop_clip and "--seed" not in extra:
            require(counts["ja2_input_barrier"]["aufrufe"] >= trace["laptop_clip"][0],
                    "Mausbegrenzung des Laptops fehlt in Rust")
        focus = counts["ja2_input_focus"]
        generation = counts["ja2_input_generation"]
        require(focus["status_abweichend"] == 0 and generation["status_abweichend"] == 0,
                "Falscher Fensterfokus oder Rücksetzzähler")
        require(focus["pruefen"] and focus["sichtbar"] + focus["verdeckt"] > 0,
                "Initialisierung oder Abfrage des Eingabefokus fehlt")
        require(generation["aufrufe"] == counts["ja2_input_release"]["aufrufe"] > 0,
                "Anzahl der Rücksetzungen stimmt nicht mit der Eingabefreigabe überein")
        queue = counts["ja2_input_queue"]
        require(queue["status_abweichend"] == 0 and counts["ja2_input_queue_pending"]["status_abweichend"] == 0,
                "Abweichung im Eingabering oder bei der Sicherung ausstehender Ereignisse")
        require(0 < queue["einreihen"] <= queue["platz"] and queue["leeren"] > 0,
                "Fehlende Platzprüfung, Einreihung oder Leerung des Eingaberings")
        require(counts["ja2_file_publish"]["eingetragen"] > 0, "Keine Dateikennung in Rust vergeben")
        search = counts["ja2_file_find"]
        require(search["oeffnen"] > 0 and search["kopieren"] > 0, "Fehlende VFS-Dateiaufzählung")
        sound = counts["ja2_file_sound_search"]
        require(sound["treffer"] + 3 * sound["ersatz"] <= sound["pruefen"] <= 3 * (sound["treffer"] + sound["ersatz"]),
                "Anzahl der geprüften Tonformate passt nicht zu den Suchergebnissen")
        if run.args.sound:
            require(sound["pruefen"] > 0, "Keine Suche nach Tondateien")
        actions = counts["ja2_file_query"]
        answers = counts["ja2_file_query_result"]
        require(actions["seek"] > 0 and actions["groesse"] > 0, "Fehlende Seek- oder Größenabfrage")
        require(all(actions[key] == answers[key] for key in ("position", "groesse", "ende", "zeile")),
                "Plan und Abschluss einer Dateiabfrage weichen voneinander ab")
        io = counts["ja2_file_begin_io"]
        require(io["lesen"] + io["schreiben"] == counts["ja2_file_finish_io"]["aufrufe"],
                "Geplante und abgeschlossene Dateiübertragungen weichen voneinander ab")
        require(io["lesen"] > 0, "Kein Lesezugriff über die Rust-Dateisteuerung")
        if "--save" in extra or (run.args.sector_save and "--seed" not in extra):
            require(io["schreiben"] > 0, "Kein Schreibzugriff über die Rust-Dateisteuerung")
        required = {"ja2_file_publish", "ja2_file_query", "ja2_file_query_result", "ja2_file_remove",
                    "ja2_file_open", "ja2_file_begin_io", "ja2_file_finish_io", "ja2_file_size",
                    "ja2_audio_scheme", "ja2_text_xml_map_event",
                    "ja2_text_utf8_to_native_wide", "ja2_text_host_format", "ja2_palette_rgb565_palette",
                    "ja2_blt_background_copy", "ja2_blt_surface_image", "ja2_blt_viewport_fit",
                    "ja2_blt_video_dimensions", "ja2_blt_video_regions", "ja2_blt_video_transfer",
                    "ja2_blt_video_refresh",
                    "ja2_text_font_measure", "ja2_text_font_height", "ja2_text_font_position",
                    "ja2_png_header", "ja2_png_offsets", "ja2_png_frame",
                    "ja2_ini_i32", "ja2_ini_boolean", "ja2_ini_text_len", "ja2_ini_override_prefix", "ja2_ini_layer",
                    "ja2_ini_split_array", "ja2_ini_numbers"}
        require(all(row["status_abweichend"] == 0 for key, row in counts.items() if key.startswith("ja2_ini_")),
                "Unerwartete Ablehnung eines INI-Aufrufs")
        require(counts["ja2_ini_split_array"]["aufrufe"] == counts["ja2_ini_numbers"]["aufrufe"],
                "Anzahl getrennter und umgewandelter INI-Listen weicht ab")
        rejected_ipq, fields = inventory_attempts(
            trace["rust_fields"], trace["events"], counts["ja2_save_inventory_load"]["aufrufe"],
            cold_sector="--seed" in extra and run.args.sector_save)
        names = counts["ja2_text_decode_fixed_utf16le_name"]
        expected_names = 340 if "--seed" in extra else 680
        if run.args.first_sector and "--seed" not in extra:
            expected_names += 10
        if run.args.sector_save:
            expected_names += 10 * (1 + rejected_ipq)
        require(names == {"aufrufe": expected_names, "status_abweichend": 0},
                "Unerwartete Profilnamen im englischen Spielstart")
        require(all(counts["ja2_laptop_paint_" + key]["status_abweichend"] == 0
                    for key in ("text", "rows", "shadow")), "Abweichende Textposition, Zeichenfolge oder Höhe")
        if panel:
            required.update(("ja2_laptop_paint_text", "ja2_laptop_paint_rows"))
            required.update(("ja2_laptop_post_scan", "ja2_laptop_post_header"))
            required.update(("ja2_laptop_controls_sort", "ja2_laptop_controls_pointer", "ja2_laptop_controls_button"))
            required.update(("ja2_laptop_envelope_row", "ja2_laptop_envelope_reduce"))
            required.update(("ja2_laptop_folio_append", "ja2_laptop_folio_get"))
            required.update(("ja2_laptop_origin_plan", "ja2_laptop_origin_row"))
            required.update(("ja2_laptop_wrap_run",))
            wrap = counts["ja2_laptop_wrap_run"]
            require(wrap["zeichnen"] and wrap["hoehe"], "Zeichnen oder Höhenmessung fehlt")
            required.update(("ja2_laptop_trim_strip",))
            if run.args.mail_delete:
                require(counts["ja2_laptop_post_remove"]["aufrufe"] == 1, "Entfernen einer Nachricht fehlt")
            required.update(("ja2_laptop_inbox_add", "ja2_laptop_inbox_clear", "ja2_laptop_inbox_page",
                             "ja2_laptop_mail_unread", "ja2_laptop_mail_notice",
                             "ja2_laptop_mail_begin", "ja2_laptop_mail_first"))
            required.update("ja2_laptop_letter_" + op for op in ("add", "get", "clear", "fits", "layout"))
            require(counts["ja2_laptop_mail_swap"]["aufrufe"] == 20,
                    "Zwei Sortiervorgänge für je fünf Nachrichten erwartet")
            require(counts["ja2_audio_button"]["samples"] > 0, "Kein Schaltflächenklang am Wiedergabedienst")
            require(counts["ja2_input_wheel"]["aufrufe"] == 2, "Erwartet je ein Radereignis pro Richtung")
            required.update(("ja2_blt_viewport_to_logical", "ja2_blt_viewport_contains",
                             "ja2_input_key", "ja2_input_bound", "ja2_input_button", "ja2_input_is_mouse",
                             "ja2_input_action", "ja2_input_replay", "ja2_input_motion", "ja2_input_queue",
                             "ja2_input_register", "ja2_input_mutate", "ja2_input_pick", "ja2_input_notice",
                             "ja2_input_help", "ja2_input_help_frame", "ja2_input_region", "ja2_input_region_button",
                             "ja2_input_gui_control", "ja2_input_gui_paint", "ja2_input_gui_place",
                             "ja2_input_gui_press", "ja2_input_gui_sound", "ja2_input_gui_cancel",
                             "ja2_input_gui_leave"))
        required.update(("ja2_event_clock", "ja2_event_minutes"))
        if "--seed" not in extra:
            require(counts["ja2_event_daylight_plan"]["aufrufe"] == 1,
                    "Genau ein Tagesplan pro neuer Kampagne erwartet")
            if run.args.first_sector:
                decisions = counts["ja2_event_sprite_power"]["aufrufe"]
                require(decisions >= 4096 and decisions % 4096 == 0,
                        "Unvollständige Prüfung der Lichtgruppen beim Sektoreintritt")
                required.update(("ja2_event_ambient_light", "ja2_event_weather_light", "ja2_event_forecast_day",
                                 "ja2_event_weather_sector", "ja2_event_weather_loop"))
        require(all(row["status_abweichend"] == 0 for key, row in counts.items()
                    if key.startswith("ja2_save_group_")), "Abweichende Gruppenkennung oder Belegungsmaske")
        if "--seed" not in extra:
            required.add("ja2_save_group_allocate")
        require(all(row["status_abweichend"] == 0 for key, row in counts.items()
                    if key.startswith("ja2_save_squad_")), "Truppzeile oder Reihenfolge abweichend")
        require(all(row["status_abweichend"] == 0 for key, row in counts.items()
                    if key.startswith("ja2_save_roster_")), "Truppabfrage oder Sektorzuordnung abweichend")
        if run.args.first_sector and "--seed" not in extra:
            required.add("ja2_save_roster_slots")
        require(all(row["status_abweichend"] == 0 for key, row in counts.items()
                    if key.startswith("ja2_save_vehicle_")), "Fahrzeugfelder im Spielstand abweichend")
        if "--save" in extra or "--seed" in extra or run.args.sector_save:
            cold = "--seed" in extra
            loads = 1 if cold or run.args.sector_save else 3
            if not cold:
                required.add("ja2_save_completion")
            finished = counts["ja2_save_completion"]
            require(finished["aufrufe"] == (0 if cold else loads) and finished["status_abweichend"] == 0,
                    "Pro Speicherung genau eine korrekte Abschlussmeldung und Markierung erwartet")
            for failure_symbol in ("ja2_save_retry_schedules", "ja2_save_failure_route"):
                require(counts[failure_symbol]["aufrufe"] == 0, "Unerwarteter Fehlerpfad bei regulärer Ladung")
            if not cold:
                required.add("ja2_save_quick_load")
            else:
                required.add("ja2_save_header_route")
            header_step = counts["ja2_save_header_route"]
            require(header_step["aufrufe"] == int(cold) and header_step["status_abweichend"] == 0,
                    "Kopfvergleich nur bei kalter Platzwahl, ohne Versionswarnung erwartet")
            quick_start = counts["ja2_save_quick_load"]
            require(quick_start["aufrufe"] == (0 if cold else loads) and quick_start["status_abweichend"] == 0,
                    "Schnellladen nur über das Tastenkürzel, nicht über die Platzwahl erwartet")
            required.add("ja2_save_fade_pause")
            pause_action = counts["ja2_save_fade_pause"]
            require(pause_action["aufrufe"] == loads and pause_action["status_abweichend"] == 0,
                    "Pro Ladung genau eine korrekte Pausenfolge beim Einblenden erwartet")
            # A late rejection has read the complete prefix but not the team.
            attempts = loads + rejected_ipq
            required.update(check_load_slot(counts, attempts))
            required.update(check_option_visits(counts, attempts))
            required.update(check_team_visits(counts, loads, rejected_ipq))
            required.update(check_prefix_visits(counts, attempts))
            required.add("ja2_save_opinion_columns")
            widths = counts["ja2_save_opinion_columns"]
            require(widths["aufrufe"] == 255 * attempts and widths["status_abweichend"] == 0,
                    "Pro aktuellem Profil genau eine korrekte Meinungsbreite erwartet")
            require(counts["ja2_save_expand_opinion"]["aufrufe"] == 0,
                    "Alte Meinungsfelder im aktuellen Profil erweitert")
            required.add("ja2_save_profile_item")
            require(counts["ja2_save_profile_item"]["status_abweichend"] == 0,
                    "Abweichung bei den Inventareinträgen der Söldnerprofile")
            required.update(check_profile_visits(counts, attempts))
            if run.args.sector_save and not cold:
                required.add("ja2_save_expand_npc_script")
                require(counts["ja2_save_expand_npc_script"]["aufrufe"] == 100,
                        "Beim A9-Start genau zwei alte NPC-Skripte mit je 50 Sätzen erwartet")
            scripts = counts["ja2_save_expand_npc_script"]
            require(scripts["aufrufe"] % 50 == 0 and scripts["status_abweichend"] == 0,
                    "Fehlerhafte oder unvollständige NPC-Skriptkonvertierung")
            required.update(check_postload_visits(counts, attempts))
            required.update(check_input_flow(counts, attempts))
            required.update(check_header_flow(counts, attempts))
            required.update(check_gate_steps(counts, attempts))
            required.update(check_prefix_steps(counts, attempts))
            required.update(check_chain_steps(counts, attempts))
            # inventory_attempts counts late rejections, after teardown was released.
            required.update(check_handoff_steps(counts, attempts, 0))
            required.update(check_pool_routes(counts, loads, rejected_ipq))
            required.update(check_teardown(counts, loads, rejected_ipq))
            required.update(check_pool_steps(counts, attempts))
            required.update(check_entry_visits(counts, attempts))
            required.update(check_world_visits(counts, attempts))
            required.update(check_pilot_visits(counts, attempts))
            phases = run.info["ladeabschluss_phasen"]
            required.update(check_resume_visits(counts, phases * attempts))
            required.update(check_reinforce_visits(counts, loads, rejected_ipq))
            required.update(check_final_visits(counts, attempts))
            required.update(check_campaign_visits(counts, attempts))
            required.add("ja2_save_leave_action")
            leave = counts["ja2_save_leave_action"]
            shells = counts["ja2_save_object_shell_read"]
            require(leave["aufrufe"] == 520 * attempts + shells["listen"] and leave["status_abweichend"] == 0,
                    "Je Ladung 260 Plätze und Eigentümer sowie eine Anzahl je belegter Liste erwartet")
            required.add("ja2_save_delivery_action")
            delivery = counts["ja2_save_delivery_action"]
            require(delivery["aufrufe"] == 8 * attempts and delivery["status_abweichend"] == 0,
                    "Pro Ladung acht Entscheidungen von Fahrzeugbewegung bis Post erwartet")
            required.update(check_section_visits(counts, attempts))
            required.update(check_mine_visits(counts, attempts))
            required.update(check_general_visits(counts, attempts))
            required.update(check_dealer_visits(counts, attempts))
            required.update(check_table_visits(counts, attempts))
            required.update(check_quote_visits(counts, attempts))
            required.update(check_knowledge_visits(counts, attempts, cold=cold))
            required.update(check_block_visits(counts, attempts))
            required.update(check_sector_file_visits(counts, attempts, cold=cold,
                                                      a9_three_items=run.args.expect_a9_three_items))
            if run.args.expect_a9_three_items:
                run.info.setdefault("a9_drei_gegenstaende", {})[name] = {
                    "kalt": cold, "versuche": attempts}
            required.update(check_embedded_visits(counts, attempts))
            required.update(check_transfer_visits(counts, attempts))
            slot_call, keys_call = soldier_calls(counts)
            required.add(slot_call)
            soldiers = counts[slot_call]
            keys = counts[keys_call]
            require(soldiers["aufrufe"] == 1284 * attempts and soldiers["status_abweichend"] == 0,
                    "Pro Ladung genau 1284 korrekte Soldatenplätze erwartet")
            minimum = (2 if run.args.team else 1) * attempts if run.args.hire else 0
            require(minimum <= keys["aufrufe"] <= soldiers["aufrufe"] and keys["status_abweichend"] == 0,
                    "Unerwartete Schlüsselbundprüfung beim Laden")
            check_soldier_visits(counts, attempts)
            required.update(check_save_entry(counts, 0 if cold else loads, active=keys["aufrufe"]))
            required.add("ja2_save_soldier_checked_prefix_187")
            if keys["aufrufe"]:
                required.add("ja2_save_soldier_target_187_checked")
            require(counts["ja2_save_file_mail_span_187"]["aufrufe"] == 0, "Keine alte Blockpräfix-ABI im Normalpfad erwartet")
            required.add("ja2_save_file_mail_prefix_checked_187")
            table = counts["ja2_save_file_mail_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung eine Datei- und Mailtabelle innerhalb der Puffergrenzen erwartet")
            require(counts["ja2_save_strategic_span_187"]["aufrufe"] == 0, "Keine alte Blockpräfix-ABI im Normalpfad erwartet")
            required.add("ja2_save_strategic_prefix_checked_187")
            table = counts["ja2_save_strategic_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung einen Strategieabschnitt innerhalb der Puffergrenzen erwartet")
            required.add("ja2_save_map_knowledge_prefix_checked_187")
            table = counts["ja2_save_map_knowledge_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung Kartenblöcke und Spielwissen innerhalb der Puffergrenzen erwartet")
            require(counts["ja2_save_dialogue_span_187"]["aufrufe"] == 0, "Keine alte Blockpräfix-ABI im Normalpfad erwartet")
            required.add("ja2_save_dialogue_prefix_checked_187")
            table = counts["ja2_save_dialogue_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung Meldungen bis Zufallstabelle innerhalb der Puffergrenzen erwartet")
            require(counts["ja2_save_dealer_span_187"]["aufrufe"] == 0, "Keine alte Objektpräfix-ABI im Normalpfad erwartet")
            required.add("ja2_save_dealer_prefix_checked_187")
            table = counts["ja2_save_dealer_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung Händlerstatus und Inventarlisten innerhalb der Puffergrenzen erwartet")
            require(counts["ja2_save_general_span_187"]["aufrufe"] == 0, "Keine alte Blockpräfix-ABI im Normalpfad erwartet")
            required.add("ja2_save_general_prefix_checked_187")
            table = counts["ja2_save_general_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung allgemeine Daten bis Milizbewegung innerhalb der Puffergrenzen erwartet")
            required.add("ja2_save_physics_step")
            physics = counts["ja2_save_physics_step"]
            require(physics["aufrufe"] == attempts + shells["physikplaetze"] and physics["status_abweichend"] == 0,
                    "Pro Ladung einen vollständigen Aufbau der Physiktabelle erwartet")
            require(counts["ja2_save_flight_span_187"]["aufrufe"] == 0, "Keine alte Objektpräfix-ABI im Normalpfad erwartet")
            required.add("ja2_save_flight_prefix_checked_187")
            table = counts["ja2_save_flight_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung Geschosse und Physikobjekte innerhalb der Puffergrenzen erwartet")
            require(counts["ja2_save_turn_span_187"]["aufrufe"] == 0, "Keine alte Blockpräfix-ABI im Normalpfad erwartet")
            required.add("ja2_save_turn_prefix_checked_187")
            table = counts["ja2_save_turn_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung Luftangriff und Unterbrechungsfolge innerhalb der Puffergrenzen erwartet")
            require(counts["ja2_save_explosion_span_187"]["aufrufe"] == 0, "Keine alte Blockpräfix-ABI im Normalpfad erwartet")
            required.add("ja2_save_explosion_prefix_checked_187")
            table = counts["ja2_save_explosion_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung Explosionswarteschlange und laufende Explosionen innerhalb der Puffergrenzen erwartet")
            require(counts["ja2_save_garrison_links"]["aufrufe"] == 0, "Keine alte Verweis-ABI im Normalpfad")
            required.add("ja2_save_garrison_links_checked")
            links = counts["ja2_save_garrison_links_checked"]
            require(links["aufrufe"] == 2 * attempts and links["status_abweichend"] == 0,
                    "Pro Ladung gültige Garnisonsverweise in Vorprüfung und Leser erwartet")
            require(counts["ja2_save_garrison_count"]["aufrufe"] == 0, "Keine alte Zähl-ABI im Normalpfad")
            required.add("ja2_save_garrison_count_checked")
            rows = counts["ja2_save_garrison_count_checked"]
            require(rows["aufrufe"] == attempts and rows["status_abweichend"] == 0,
                    "Pro Ladung eine gültige Garnisonszahl im späteren Leser erwartet")
            for legacy in ("ja2_save_strategic_ai_span_187", "ja2_save_strategic_ai_prefix_recheck_187"):
                require(counts[legacy]["aufrufe"] == 0, "Keine alte KI-Umfangs-ABI oder Nachprüfung im Normalpfad erwartet")
            required.add("ja2_save_strategic_ai_prefix_checked_187")
            table = counts["ja2_save_strategic_ai_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung geschütztes Paar aus KI-Umfang und Garnisonszahl erwartet")
            required.add("ja2_save_cursor_source")
            cursor = counts["ja2_save_cursor_source"]
            require(cursor["aufrufe"] == attempts and cursor["status_abweichend"] == 0,
                    "Pro Ladung eine gültige Herkunft des Gegenstands am Mauszeiger erwartet")
            require(counts["ja2_save_cursor_span_187"]["aufrufe"] == 0, "Keine alte Objektpräfix-ABI im Normalpfad erwartet")
            required.add("ja2_save_cursor_prefix_checked_187")
            table = counts["ja2_save_cursor_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung Beobachtungsfelder, Gegenstand am Mauszeiger und Zivilistenzitate innerhalb der Puffergrenzen erwartet")
            required.add("ja2_save_backup_prefix_checked_187")
            table = counts["ja2_save_backup_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung NPC-Sicherungen, Zwischenszenen und Zeitpläne innerhalb der Puffergrenzen erwartet")
            require(counts["ja2_save_order_bytes"]["aufrufe"] == 0, "Keine Nachprüfung im regulären Leser erwartet")
            required.add("ja2_save_order_bytes_checked")
            rows = counts["ja2_save_order_bytes_checked"]
            require(rows["aufrufe"] == attempts and rows["status_abweichend"] == 0,
                    "Pro Ladung gültige Bestellgröße im Leser erwartet")
            require(counts["ja2_save_renewal_count"]["aufrufe"] == 0, "Keine Nachprüfung im regulären Leser erwartet")
            required.add("ja2_save_renewal_count_checked")
            rows = counts["ja2_save_renewal_count_checked"]
            require(rows["aufrufe"] == attempts and rows["status_abweichend"] == 0,
                    "Pro Ladung gültige Vertragsanzahl im Leser erwartet")
            require(counts["ja2_save_delivery_span_187"]["aufrufe"] == 0, "Keine alte Objektpräfix-ABI im Normalpfad erwartet")
            required.add("ja2_save_delivery_prefix_checked_187")
            table = counts["ja2_save_delivery_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung Fahrzeuggruppen bis Bestellungen innerhalb der Puffergrenzen erwartet")
            required.add("ja2_save_postal_prefix_checked_187")
            table = counts["ja2_save_postal_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung Postsendungen innerhalb der Puffergrenzen erwartet")
            required.add("ja2_save_campaign_prefix_checked_187")
            table = counts["ja2_save_campaign_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung MERC bis Enzyklopädie innerhalb der Puffergrenzen erwartet")
            require(counts["ja2_save_history_span_187"]["aufrufe"] == 0, "Keine alte Blockpräfix-ABI im Normalpfad erwartet")
            required.add("ja2_save_history_prefix_checked_187")
            table = counts["ja2_save_history_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung Statistik bis PMC innerhalb der Puffergrenzen erwartet")
            require(counts["ja2_save_division_span_187"]["aufrufe"] == 0, "Keine alte Blockpräfix-ABI im Normalpfad erwartet")
            required.add("ja2_save_division_prefix_checked_187")
            table = counts["ja2_save_division_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung ASD-Hubschrauber innerhalb der Puffergrenzen erwartet")
            require(counts["ja2_save_militia_span_187"]["aufrufe"] == 0, "Keine alte Blockpräfix-ABI im Normalpfad erwartet")
            required.add("ja2_save_militia_prefix_checked_187")
            table = counts["ja2_save_militia_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung Miliz und Chroniken innerhalb der Puffergrenzen erwartet")
            require(counts["ja2_save_rebel_events_187"]["aufrufe"] == 0, "Keine reguläre Rebel-Nachprüfung erwartet")
            required.add("ja2_save_rebel_events_prefix_checked_187")
            table = counts["ja2_save_rebel_events_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung eine vollständige Prüfung der Missionsereignisse erwartet")
            require(counts["ja2_save_rebel_span_187"]["aufrufe"] == 0, "Keine reguläre Rebel-Nachprüfung erwartet")
            required.add("ja2_save_rebel_prefix_checked_187")
            table = counts["ja2_save_rebel_prefix_checked_187"]
            require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
                    "Pro Ladung Rebel Command innerhalb der Puffergrenzen erwartet")
            paths = counts["ja2_save_soldier_path_count"]
            require(paths["aufrufe"] == keys["aufrufe"] and paths["status_abweichend"] == 0 and
                    counts["ja2_save_soldier_waypoint"]["status_abweichend"] == 0,
                    "Fehlende oder falsche Wegpunkte beim Laden der Soldaten")
            nested = counts["ja2_save_nested_minimum"]
            require(nested["aufrufe"] >= keys["aufrufe"] and nested["status_abweichend"] == 0,
                    "Fehlende oder falsche Mengenprüfung beim Laden der Inventare")
            for legacy in ("ja2_save_profile_prefix", "ja2_save_profile_span"):
                require(counts[legacy]["aufrufe"] == 0, f"Unerwarteter Profil-Altaufruf: {legacy}")
            for profile_symbol, per_load in (("ja2_save_profile_prefix_checked", 1), ("ja2_save_profile_span_checked", 255),
                                             ("ja2_save_profile_checksum_187", 255)):
                required.add(profile_symbol)
                require(counts[profile_symbol]["aufrufe"] == per_load * attempts and counts[profile_symbol]["status_abweichend"] == 0,
                        f"Unvollständige Profilvorprüfung beim Laden: {profile_symbol}")
            required.add(check_laptop_visits(counts, attempts))
            require(all(row["status_abweichend"] == 0 for key, row in counts.items()
                        if key.startswith("ja2_save_schedule_")), "Tagesplanfelder abweichend")
            require(counts["ja2_save_sector_encode"]["aufrufe"] == (0 if cold else attempts)
                    and counts["ja2_save_sector_decode"]["aufrufe"] == attempts,
                    "Anzahl unterirdischer Sektortabellen abweichend")
            required.update(check_schedule_visits(counts, attempts))
            require(counts["ja2_save_schedule_write"]["aufrufe"] == (0 if cold else attempts),
                    "Anzahl gespeicherter Tagesplantabellen abweichend")
            require(counts["ja2_save_cursor_write"]["aufrufe"] == (0 if cold else attempts),
                    "Anzahl gespeicherter Gegenstandscursor abweichend")
            require(all(row["status_abweichend"] == 0 for key, row in counts.items()
                        if key.startswith("ja2_save_patrol_")), "Patrouillenfelder abweichend")
            # Separate count and late group encodings for every written slot.
            for suffix, total in (("slots", attempts if cold else attempts * 2),
                                  ("encode", 0 if cold else attempts * 30 * 2),
                                  ("count", attempts * 30), ("group", attempts * 30)):
                require(counts["ja2_save_patrol_" + suffix]["aufrufe"] == total,
                        "Anzahl Patrouillenfelder abweichend für " + suffix)
            require(counts["ja2_save_vehicle_count"]["aufrufe"] == attempts and
                    counts["ja2_save_vehicle_write"]["aufrufe"] == (0 if cold else attempts) and
                    counts["ja2_save_vehicle_movement_write"]["aufrufe"] == (0 if cold else attempts) and
                    counts["ja2_save_vehicle_groups"]["aufrufe"] == (attempts if cold else attempts * 2),
                    "Unerwartete Anzahl Fahrzeuglisten oder Bewegungsgruppen")
            if not cold:
                require(counts["ja2_save_vehicle_encode"]["aufrufe"] ==
                        counts["ja2_save_vehicle_decode"]["aufrufe"], "Anzahl geladener Sitzlisten weicht ab")
        display = counts["ja2_save_message_display"]
        require(display["status_abweichend"] == 0, "Abweichende Zeichenfolge für Kartenmeldungen")
        for op in ("age_line", "start_y", "count_begin", "line_y", "resume", "quote_expired"):
            require(counts["ja2_save_message_" + op]["status_abweichend"] == 0,
                    "Taktische Meldungsanzeige weicht ab bei " + op)
        require(counts["ja2_save_message_plan"]["status_abweichend"] == 0,
                "Falsche Priorität, Filterentscheidung oder Farbe im Meldungsplan")
        if run.args.messages:
            required.update(("ja2_save_message_plan", "ja2_save_message_display"))
            require(display["zeilen"] >= 72, "Weniger als acht vollständige Kartenanzeigen")
            require(counts["ja2_save_message_plan"]["wege"] == 63,
                    "Mindestens ein Bildschirm-, Taktik- oder Kartenaufruf fehlt")
            required.update(("ja2_map_message_bar", "ja2_map_message_target", "ja2_map_message_button",
                             "ja2_save_message_push", "ja2_save_message_scroll"))
            required.add("ja2_laptop_flow_lines")
            lines = counts["ja2_laptop_flow_lines"]
            require(lines["umbruch"] == 1 and lines["kurz"] == 260, "Testmeldungen vor dem Umbruch unvollständig")
            require(counts["ja2_save_message_push"]["aufrufe"] >= 265 and
                    counts["ja2_map_message_button"]["aufrufe"] >= 8 and
                    counts["ja2_map_message_target"]["aufrufe"] >= 3, "Meldungssteuerung unvollständig")
        if run.args.ledger and "--seed" not in extra:
            required.update(("ja2_laptop_bookmarks", "ja2_laptop_queue_init", "ja2_laptop_queue_open",
                             "ja2_laptop_queue_last", "ja2_laptop_restore", "ja2_laptop_tab",
                             "ja2_laptop_visit", "ja2_laptop_subpage", "ja2_laptop_show",
                             "ja2_laptop_hint", "ja2_laptop_load", "ja2_laptop_title",
                             "ja2_laptop_disk", "ja2_laptop_exit", "ja2_laptop_sort_init",
                             "ja2_laptop_select", "ja2_laptop_sort", "ja2_laptop_aim_key",
                             "ja2_laptop_page", "ja2_laptop_page_label", "ja2_laptop_face",
                             "ja2_laptop_member_move", "ja2_laptop_member_contact", "ja2_laptop_member_color",
                             "ja2_laptop_video_title", "ja2_laptop_video_frame", "ja2_laptop_video_speech",
                             "ja2_laptop_noise_tick", "ja2_laptop_noise_sample",
                             "ja2_laptop_availability", "ja2_laptop_consent",
                             "ja2_laptop_price", "ja2_laptop_lights", "ja2_laptop_terms"))
            if run.args.hire:
                hires = 2 if run.args.team else 1
                deadlines = hires + int(run.args.first_sector)
                postings = trace["ledger_rows"]["buchungen"]
                if run.args.team:
                    postings += trace["ledger_rows"]["zweiter_vertrag"]["buchungen"]
                    required.update(("ja2_map_sort_pair", "ja2_map_sort_expiry", "ja2_map_sort_location",
                                     "ja2_map_select", "ja2_map_counts", "ja2_map_walk",
                                     "ja2_map_rows", "ja2_map_scroll", "ja2_map_modifier", "ja2_map_group",
                                     "ja2_map_highlight", "ja2_map_refresh", "ja2_map_arrow_origin",
                                     "ja2_map_arrow_row", "ja2_map_arrow_y"))
                    require(counts["ja2_map_modifier"]["aufrufe"] == 6 and
                            counts["ja2_map_group"]["aufrufe"] == 2, "Einzel- oder Gruppenauswahl fehlt")
                    require(counts["ja2_map_walk"]["aufrufe"] == len(run.info["teamnavigation"]) // 2 - 1,
                            "Teamnavigation und Tastendrücke weichen ab")
                    require(counts["ja2_map_sort_mode"]["aufrufe"] == 10, "Zehn Sortierbefehle erwartet")
                for suffix, expected in (("contract", hires), ("outcome", hires), ("booking", postings),
                                         ("first_arrival", hires), ("contract_days", deadlines),
                                         ("contract_end", deadlines), ("employment", hires)):
                    require(counts["ja2_laptop_" + suffix]["aufrufe"] == expected,
                            f"Unerwartete Aufrufzahl beim Vertragsabschluss für {suffix}")
                required.update(("ja2_laptop_arrival", "ja2_laptop_due_hour", "ja2_save_posting", "ja2_save_cash_pack",
                                 "ja2_save_cash_unpack"))
            require(counts["ja2_laptop_video_title"]["aufrufe"] == (66 if run.args.team else 33), "Titelschritte im Kontaktfenster fehlen")
            required.update(("ja2_save_history_encode", "ja2_save_history_decode",
                             "ja2_save_finance_encode", "ja2_save_finance_decode",
                             "ja2_save_history_page", "ja2_save_finance_page",
                             "ja2_save_ledger_count", "ja2_save_ledger_last",
                             "ja2_save_finance_scan", "ja2_save_finance_debits",
                             "ja2_save_dossier_encode", "ja2_save_dossier_decode", "ja2_save_dossier_unread",
                             "ja2_laptop_reader_select", "ja2_laptop_reader_turn", "ja2_laptop_reader_buttons",
                             "ja2_laptop_paper_adjust", "ja2_laptop_paper_measure"))
            required.update("ja2_laptop_document_" + op for op in ("add", "read", "clear", "head", "next"))
            required.update(("ja2_laptop_archive_insert", "ja2_laptop_archive_row", "ja2_laptop_archive_region"))
            regions = counts["ja2_laptop_archive_region"]["aufrufe"]
            require(regions >= 56 and regions % 28 == 0, "Unvollständige Mausbereiche der Dokumentenliste")
            if run.args.document_mod:
                required.update(("ja2_laptop_catalog_event", "ja2_laptop_catalog_valid"))
                files = counts["ja2_laptop_catalog_valid"]["aufrufe"]
                require(files >= 3 and files % 3 == 0 and
                        counts["ja2_laptop_catalog_event"]["aufrufe"] >= 44 * (files // 3),
                        "XML-Ereignisse oder Gültigkeitsprüfungen im Zusatzkatalog fehlen")
                required.update("ja2_laptop_shelf_" + op for op in ("push", "find", "initial", "clear"))
                require(counts["ja2_laptop_shelf_push"]["aufrufe"] == 2 * (files // 3) and
                        counts["ja2_laptop_shelf_initial"]["aufrufe"] >= 2,
                        "Katalogeinträge oder Startauswahl fehlen")
        if run.args.world_clock:
            required.update(("ja2_event_tick", "ja2_event_finish", "ja2_event_rate", "ja2_event_resolution",
                             "ja2_event_pause", "ja2_event_due", "ja2_event_follow", "ja2_event_minute_of_day",
                             "ja2_event_step", "ja2_event_tail", "ja2_event_begin", "ja2_event_commit"))
        if run.args.first_sector and "--seed" not in extra:
            required.update(("ja2_event_time_request", "ja2_event_compression", "ja2_event_level"))
            for suffix in ("notice", "complaint", "carry_visits", "patience"):
                require(counts["ja2_event_" + suffix]["aufrufe"] == 1,
                        "Unerwartete Aufrufe bei der täglichen Fortschrittsprüfung für " + suffix)
            if run.args.sector_save:
                required.update("ja2_save_message_" + op for op in ("age_line", "start_y", "line_y", "count_begin"))
                required.update(("ja2_save_movement_encode", "ja2_save_movement_decode",
                                 "ja2_save_movement_layout", "ja2_save_group_mark",
                                 "ja2_event_record_encode", "ja2_event_record_decode",
                                 "ja2_event_clock_encode", "ja2_event_clock_decode"))
                require(counts["ja2_save_squad_decode"]["aufrufe"] == 40 and
                        counts["ja2_save_squad_encode"]["aufrufe"] == 40, "Fehlende Truppzeilen in A9")
                require(counts["ja2_save_movement_encode"]["aufrufe"] ==
                        counts["ja2_save_movement_decode"]["aufrufe"], "Gruppenfelder in A9 unvollständig")
                require(all(row["status_abweichend"] == 0 for key, row in counts.items()
                            if key.startswith("ja2_save_movement_")), "Gruppenformat in A9 abweichend")
            if run.args.time_button:
                required.update(("ja2_map_time_click", "ja2_map_time_guard", "ja2_map_time_enabled",
                                 "ja2_map_time_mask", "ja2_map_time_flash"))
                require(counts["ja2_map_time_guard"]["aufrufe"] >= 1, "Klickprüfung der Kartenuhr fehlt")
            require(counts["ja2_event_time_request"]["aufrufe"] == 1, "Ein Zeitstufenbefehl erwartet")
        if run.args.player_pause:
            required.update(("ja2_event_player_pause", "ja2_event_clock_rect", "ja2_event_pause_mask"))
            require(counts["ja2_event_player_pause"]["aufrufe"] >= 2, "Spielerpause nicht zweimal ausgelöst")
        if "--seed" not in extra:
            required.update(("ja2_event_schedule", "ja2_event_allowed"))
        if "--save" in extra:
            required.update(("ja2_map_filters", "ja2_map_items", "ja2_map_display", "ja2_map_air_action",
                             "ja2_map_view", "ja2_map_border", "ja2_map_hit", "ja2_map_screen"))
            require(counts["ja2_map_sort_mode"]["aufrufe"] == 8, "Acht Sortierbefehle erwartet")
            require(counts["ja2_map_air_action"]["aufrufe"] >= 3, "Drei Luftraumschritte erwartet")
            require(counts["ja2_map_items"]["aufrufe"] >= 1, "Gegenstandsfilter nicht eingeschaltet")
            required.update(("ja2_text_native_wide_to_utf16le", "ja2_event_record_encode"))
        require(counts["ja2_save_layout"]["aufrufe"] == 1, "Genau eine Spielstandansicht beim Start erwartet")
        require(counts["ja2_save_layout"]["status_abweichend"] == 0, "Abweichende Spielstandansicht")
        selections = counts["ja2_save_select"]
        require(selections["status_abweichend"] == 0, "Abweichende Spielstandauswahl")
        turns = counts["ja2_save_turn"]
        require(turns["status_abweichend"] == 0, "Abweichender Seitenwechsel beim Laden")
        shortcuts = counts["ja2_save_shortcut"]
        require(shortcuts["status_abweichend"] == 0, "Abweichendes Spielstandkürzel")
        arrows = counts["ja2_save_navigate"]
        require(arrows["status_abweichend"] == 0, "Abweichendes Ziel der Slotnavigation")
        hints = counts["ja2_save_hint"]
        require(hints["status_abweichend"] == 0, "Abweichender Spielstandhinweis")
        if "--seed" in extra:
            require(selections["aufrufe"] == 2, "Zwei Auswahlversuche beim Kaltladen erwartet")
            require(turns["aufrufe"] == 2, "Zwei Seitenwechsel beim Kaltladen erwartet")
            require(shortcuts["aufrufe"] == 5, "Kürzelprüfung für Rechts, Links, 2, Pfeil ab und Eingabe erwartet")
            require(arrows["aufrufe"] == 1, "Genau ein Pfeiltastenziel beim Kaltladen erwartet")
            require(hints["aufrufe"] == 57, "57 Spielstandhinweise beim Kaltladen erwartet")
        if "--seed" in extra and run.args.sector_save:
            required.update(("ja2_save_movement_decode", "ja2_save_movement_layout", "ja2_save_group_mark",
                             "ja2_event_record_decode", "ja2_event_clock_decode",
                             "ja2_save_input_capacity", "ja2_save_input_length",
                             "ja2_save_read", "ja2_save_field", "ja2_text_utf16le_to_native_wide"))
            require(counts["ja2_save_squad_decode"]["aufrufe"] == 40 * attempts and
                    counts["ja2_save_squad_encode"]["aufrufe"] == 0, "Falsche Truppzeilenzahl beim Kaltladen in A9")
            require(all(row["status_abweichend"] == 0 for key, row in counts.items()
                        if key.startswith("ja2_save_movement_")), "Gruppenformat beim Kaltladen in A9 abweichend")
        elif "--save" in extra or "--seed" in extra:
            required.update(("ja2_event_clock_encode", "ja2_event_clock_decode", "ja2_event_record_decode",
                             "ja2_save_group_mark", "ja2_save_movement_decode", "ja2_save_movement_layout"))
            cold = "--seed" in extra
            require(counts["ja2_save_squad_decode"]["aufrufe"] == (40 if cold else 120) and
                    counts["ja2_save_squad_encode"]["aufrufe"] == (0 if cold else 120),
                    "Erwartet 40 Truppzeilen je Speicherung oder Ladevorgang")
            require(all(row["status_abweichend"] == 0 for key, row in counts.items()
                        if key.startswith("ja2_save_movement_")), "Abweichendes Gruppenformat")
            if "--save" in extra:
                required.add("ja2_save_movement_encode")
                require(counts["ja2_save_movement_encode"]["aufrufe"] ==
                        counts["ja2_save_movement_decode"]["aufrufe"], "Anzahl geladener Gruppenfelder weicht ab")
            if run.args.hire:
                loads = 1 if "--seed" in extra else 3
                require(counts["ja2_save_movement_layout"]["aufrufe"] == trace["contract"]["gruppen"] * loads,
                        "Anzahl gelesener Gruppenköpfe weicht ab")
            required.update(("ja2_save_filename", "ja2_save_input_capacity", "ja2_save_input_length",
                             "ja2_save_read", "ja2_save_field", "ja2_text_utf16le_to_native_wide",
                             "ja2_save_mail_count", "ja2_save_mail_subject", "ja2_save_mail_decode",
                             "ja2_save_message_length", "ja2_save_message_range",
                             "ja2_save_message_scroll"))
            if run.args.hire:
                verify_empty_messages(trace["events"], counts, "--seed" in extra)
            else:
                required.add("ja2_save_message_decode")
            require(counts["ja2_save_mail_subject"]["aufrufe"] == counts["ja2_save_mail_decode"]["aufrufe"],
                    "Unvollständige E-Mail-Dekodierung im Spielstand")
        for symbol in required:
            item = counts[symbol]
            require(item["aufrufe"] > (item["status_abweichend"] or 0), f"Kein regulärer Aufruf von {symbol}")
        by_run = run.info.setdefault("rust_aufrufe", {})
        require(name not in by_run, f"Doppelter Zählerbericht für {name}")
        by_run[name] = counts
        cycles = field_cycles(fields, rejected_ipq=rejected_ipq, save="--save" in extra, cold="--seed" in extra,
                              sector_save=run.args.sector_save, empty_messages=run.args.hire and not run.args.sector_save)
        for action, symbol in (("save", "encode"), ("load", "decode")):
            total = sum(rows for op, _, rows in cycles if action == op)
            require(counts["ja2_save_message_" + symbol]["aufrufe"] == total,
                    "Unvollständige Zuordnung der Kartenmeldungen zu den Spielstandzyklen")
        messages = counts["ja2_save_message_decode"]
        require(messages["zeit_ungleich_null"] == 0 and messages["fuellbytes_ungleich_null"] == 0,
                "Unerwartete Meldungsdaten im frisch erzeugten Spielstand")
        run.info.setdefault("rust_felder", {})[name] = [(op, fields) for op, fields, _ in cycles]
        run.info.setdefault("rust_meldungen", {})[name] = [(op, rows) for op, _, rows in cycles]
        run.info.setdefault("rust_dateipraefixe", {})[name] = [
            list(map(int, line.split()[3:])) for line in fields.splitlines() if line.startswith("load ")]
    require(trace["profile_sha256"] == run.info.setdefault("profile_sha256", trace["profile_sha256"]),
            "Unterschiedliche INI-Vorlagen")
    verify_menu(run.info.setdefault("menu_rgb_sha256", {}), "--seed" in extra, name,
                trace["menu_rgb_sha256"])
    return trace


def round_trip(run, games, side, trial, measure):
    name = f"{trial:02}-{side}" + ("" if measure else "-ohne")
    extra = ["--measure"] if measure else []
    if run.args.save:
        extra.append("--save")
    if run.args.save or run.args.sector_cross:
        if trial == 1 and measure == run.args.measure:
            extra.extend(["--export", games[side][0].parent / "second.sav"])
    trace = launch(run, games, side, name, extra)
    metrics = summarize(trace, measure, run.args.save, sector_save=run.args.sector_save,
                        late_load="destructive" if run.args.late_clock_failure else
                        run.args.late_load_failure or run.args.late_reader_failure or
                        run.args.late_team_failure or run.args.late_event_failure or run.args.late_laptop_failure or run.args.late_profile_failure)
    info = run.info
    entry = dict(name=name, seite=side, paar=trial, messung=measure, **metrics)
    info["laeufe"].append(entry)
    require(metrics["state_sha256"] == info["laeufe"][0]["state_sha256"],
            f"Abweichende Zustandsfolge in {name}")
    return entry


def cross_load(run, games):
    results = {}
    if run.args.sector_cross:
        baseline = (games["cpp"][0].parent / "second.squad").read_bytes()
    for source, target in (("cpp", "rust"), ("rust", "cpp")):
        seed = games[source][0].parent / "second.sav"
        before = digest(seed)
        if run.args.sector_cross:
            table = seed.with_suffix(".squad")
            data = table.read_bytes()
            require(len(data) == 841 and data[-1] == run.info["a9_profil"] and data == baseline,
                    "Abweichende Profilkennung, Truppkennung oder Bewegungsgruppe in A9")
            run.info["a9_trupp_sha256"] = digest(table)
        name = f"kalt-{source}-{target}"
        trace = launch(run, games, target, name, ["--seed", seed])
        require(before == digest(seed), "Austauschdatei beim Kaltladen verändert")
        if run.args.sector_cross:
            require(table.read_bytes() == baseline, "Die Referenztabelle von A9 wurde beim Laden verändert")
        results[name] = state_digest(trace["events"])
    require(len(set(results.values())) == 1, "Abweichende Zustandsfolgen beim Kaltladen")
    run.info["kaltladen"] = results


def write_history(run):
    info = run.info
    history = directory(CACHE / "performance")
    metadata = {k: info[k] for k in ("commit", "arbeitsstand", "rust_sha256", "profil", "build",
                                     "baum", "szene", "umgebung", "start_utc", "profile_sha256")}
    key = "-".join((info["start_utc"], info["commit"][:12], info["profil"], info["build"], info["szene"]))
    data = dict(schema=2, **metadata, menu_rgb_sha256=info["menu_rgb_sha256"],
                spiele=info["spiele"], laeufe=info["laeufe"],
                kaltladen=info.get("kaltladen"),
                vergleich=info.get("vergleich"), eigenaufwand=info.get("eigenaufwand"),
                bericht=str(run.path.relative_to(history.parent)))
    output = history / (key + ".json")
    write_atomic(output, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    info["historie"] = str(output)


def execute(run):
    args, info = run.args, run.info
    scene = ("late-clock-failure" if args.late_clock_failure else
             "late-event-failure" if args.late_event_failure else
             "late-profile-failure" if args.late_profile_failure else
             "late-laptop-failure" if args.late_laptop_failure else
             "late-team-failure" if args.late_team_failure else
             "late-reader-failure" if args.late_reader_failure else
             "late-load-failure" if args.late_load_failure else "world-clock" if args.world_clock else
             "mail" if args.mail else "save" if args.save else "map")
    if args.midnight:
        scene = "midnight"
    if args.player_pause:
        scene = "player-pause+" + scene
    if args.ledger:
        scene = ("arrival-delay+" if args.arrival_delay else "hire+" if args.hire else "ledger+") + scene
    if args.team:
        scene = "team"
    if args.messages:
        scene = "messages"
    if args.first_sector:
        scene = "time-button" if args.time_button else "first-sector"
        if args.sector_save:
            scene += "+cross" if args.sector_cross else "+save"
        if args.sector_scroll:
            scene += "+scroll"
        if args.audio_points:
            scene += "+audio-points"
        if args.audio_sources:
            scene += "+audio-sources"
    if args.document_mod:
        scene += "+document-mod"
    if args.imp_page:
        scene = "imp-page"
    if args.flower_gallery:
        scene = "flower-gallery"
    if args.mail_delete:
        scene = "mail-delete"
    if args.loading_stretch is not None:
        scene += f"+stretch-{args.loading_stretch}"
    if args.hint_mod:
        scene += "+hint-mod"
    if args.intro:
        scene += ("+bink-audio" if args.bink_audio else "+bink-mod" if args.bink_mod else
                  "+intro-end" if args.intro_end else "+intro")
    if args.menu_click:
        scene += "+menu-click"
    if args.menu_layout:
        scene += "+menu-layout"
    if args.fixed_loading:
        scene += "+fixed-loading"
    if args.archive_mod:
        scene += "+archive-mod"
    if args.music_mod:
        scene += "+music-mod"
    info.update(build="Release" if args.release else "Debug", szene=scene,
                spiele={}, laeufe=[], messung=args.measure)
    run.prepare_source()
    model = next((s.split(":", 1)[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines()
                  if s.startswith("model name") and ":" in s), "unbekannt")
    info["umgebung"] = dict(system=platform.system(), kernel=platform.release(), arch=platform.machine(),
                            cpu_model=model, affinity=sorted(os.sched_getaffinity(0)), game_xvfb_cpus=args.cpus,
                            display="Xvfb " + DISPLAY, video="x11",
                            audio="dummy", software=True, sound=args.sound,
                            clang=run("clang", ["clang++-23", "--version"]).decode().splitlines()[0],
                            rustc=run("rustc", ["rustc", "--version"]).decode().strip())
    pairs, overhead = [], []
    with tempfile.TemporaryDirectory(dir=CACHE) as temporary:
        games = build_pair(run, Path(temporary))
        for i in range(1, args.repeat + 1):
            results = {}
            for side in (("cpp", "rust") if i % 2 else ("rust", "cpp")):
                if args.overhead and side == "rust" and i % 2 == 0:
                    off = round_trip(run, games, side, i, False)
                results[side] = round_trip(run, games, side, i, args.measure)
                if args.overhead and side == "rust":
                    if i % 2:
                        off = round_trip(run, games, side, i, False)
                    overhead.append((off["external_ms"], results[side]["external_ms"]))
            if args.measure:
                pairs.append((comparable(results["cpp"]), comparable(results["rust"])))
        if args.save or args.sector_cross:
            cross_load(run, games)
        for side, (probe, original, _) in games.items():
            require(digest(original) == info["spiele"][side]["original_sha256"], "Spielprogramm verändert")
            require(digest(probe) == info["spiele"][side]["probe_sha256"], "Testprogramm verändert")
    run.verify_source()
    if pairs:
        info["vergleich"] = compare(pairs)
        if overhead:
            info["eigenaufwand"] = compare(overhead)
        write_history(run)


def report(info):
    lines = [f"# JA2-Spieltest für {info['profil']}", "",
             f"**{info['status']}** · {info['build']} · Xvfb · {info['szene']} · {info['sekunden']} s",
             "", f"Git {info.get('commit', 'unbekannt')} · [Arbeitsstand](status.log)", ""]
    if info["fehler"]:
        lines += [info["fehler"], ""]
    if "tonquellen" in info:
        source = info["tonquellen"]
        lines += [f"Gesonderte A9-Tonquellen · {source['auftraege']} Aufträge · {source['bytes']} Bytes · "
                  f"Pegel {source['pegel']}", ""]
    for mode, counts in info.get("umgebungsklaenge", {}).items():
        lines += [f"Umgebungsklänge {mode} · " + " · ".join(f"{k} {v}" for k, v in counts.items()), ""]
    for mode, counts in info.get("quellenregulaer", {}).items():
        lines += [f"Reguläre Quellenaufrufe {mode} · " + " · ".join(f"{k} {v}" for k, v in counts.items()), ""]
    if "tonpunkte" in info:
        spatial = info["tonpunkte"]
        lines += [f"Gesonderte A9-Tonprobe · {spatial['punkte']} Kacheln · {spatial['bytes']} Bytes · "
                  f"Panorama {spatial['panorama']} · Pegel {spatial['pegel']}", ""]
    for mode, counts in info.get("pegelregulaer", {}).items():
        lines += [f"Reguläre Pegelaufrufe {mode} · " + " · ".join(f"{k} {v}" for k, v in counts.items()), ""]
    if "titellisten" in info:
        songs = info["titellisten"]
        lines += [f"Titellisten · {songs['suchen']} Suchen · {songs['vorgaben']} Vorgaben · "
                  f"{songs['nummeriert']} nummerierte Titel · {songs['listenbytes']} Listenbytes", ""]
    for mode, loads in info.get("ladebilder", {}).items():
        lines += [f"Ladebilder {mode} · {loads['abfragen']} ID-Abfragen · {loads['bilder']} Bilder · "
                  f"{loads['dateien']} Dateiprüfungen · {loads['sichtbar']} sichtbare Bytes · "
                  f"Modi {loads['modi']} · linke Kanten {loads['links']}", ""]
        if "startbilder" in loads:
            frames = loads["startbilder"]
            lines += [f"Startbilder {mode} · eine schwarze Fläche · {frames['logos']} Logoausgaben · "
                      f"{frames['bytes']} Prüfbytes einschließlich {frames['padding']} Paddingbytes", ""]
        if "hinweise" in loads:
            lines += [f"Ladehinweise {mode} · {loads['hinweise']} Aufrufe · "
                      f"{loads['hinweispixel']} geänderte Pixel bei der ersten Ausgabe", ""]
    for mode, bars in info.get("fortschritt", {}).items():
        lines += [f"Ladebalken {mode} · {bars['erzeugt']} erzeugt · {bars['zeichnen']} Füllaufrufe · "
                  f"{bars['bytes']} geprüfte Bytes · {bars['musik']} Musikabfragen · "
                  f"linke Kanten {bars['links']}", ""]
    for mode, fades in info.get("bilduebergaenge", {}).items():
        incoming = sum(row[0] == 12 for row in fades)
        lines += [f"Bildübergänge {mode} · {incoming} Einblendungen und {len(fades) - incoming} Ausblendungen · "
                  f"{sum(row[3] for row in fades)} sichtbare Abschlussbytes und "
                  f"{sum(row[4] for row in fades)} unveränderte Paddingbytes je Variante", ""]
    if "laptopzeilen" in info:
        lines += ["Erste Seite im Logbuch und Finanzbuch über Schaltflächen geöffnet.",
                  "SHA-256 der Bildausschnitte. Im privaten Profil sind Startlohn und anfängliche Verfügbarkeit fest.",
                  "Preise und Namen zeigen Anzahl und 64-Bit-Prüfwerte der Eingabe und der sortierten Liste.", ""]
        if "buchungen" in info["laptopzeilen"]:
            lines += ["Die Buchungen stimmen mit Vertrag und Saldo überein. Je Datei sind die "
                      "SHA-256-Werte vor und nach dem Abschluss angegeben.", ""]
        lines += [f"- {key} `{value}`" for key, value in info["laptopzeilen"].items()] + [""]
    if "vertrag" in info:
        values = info["vertrag"]
        lines += [f"Erste Anreise nach {values['verzoegerung']} Sekunden. "
                  f"Am Teammitglied stehen Minute {values['ankunft']} und die Freigabe ab "
                  f"Minute {values['freigabe']}.", ""]
        lines += [f"Wochenvertrag in Anreise mit Saldo {values['saldo']}, geplantem Eintreffen in "
                  f"Minute {values['termin']} und Ende in Minute {values['frist']}. "
                  "Alle geprüften Vertragsdaten und Buchdateien stimmen überein.", ""]
    if "erster_sektor" in info:
        key = "Die Zeittaste" if info["szene"].startswith("time-button") else "Die Leertaste"
        lines += [key + " startete die Zeitbeschleunigung. Die erste Anreise führte zum "
                  "geladenen Startsektor und zum ersten dargestellten taktischen Bildschirm.", ""]
    if "a9_trupp_sha256" in info and "kaltladen" in info:
        lines += ["Beide Varianten haben den A9-Spielstand der jeweils anderen Variante im "
                  "Hauptmenü geladen. Alle 400 Plätze und 40 Bewegungsgruppen stimmen vor dem "
                  "Speichern, im Ladepuffer und im angezeigten Sektor überein. "
                  "SHA-256 der 841 Vergleichsbytes einschließlich Profilkennung `" + info["a9_trupp_sha256"] + "`.", ""]
    if "ereignis_ladefehler" in info:
        values = info["ereignis_ladefehler"]
        lines += ["## Ereignisblock vor dem Zustandsabbau", "",
                  f"Der Ereignisblock begann bei Byte {values['ereignisoffset']}. Im ersten Versuch endete "
                  f"der sichtbare Puffer {values['fehlende_ereignisbytes']} Byte vor dem Ende des Blocks; "
                  "auch alle folgenden Abschnitte lagen außerhalb der sichtbaren Grenze. Die Prüfung lehnte "
                  "den gekürzten privaten Lesepuffer "
                  "vor dem ersten Abbau ab. Nach dem Dialog blieb die Karte bedienbar. "
                  "Der zweite Versuch las den Ereigniszähler aus dem unveränderten Slot und lud erfolgreich.", ""]
        for name, saved in info["ereignis_ladefehler_dateien"].items():
            lines += [f"- {name}: {saved['ausgeblendete_pufferbytes']} ausgeblendete Pufferbytes · "
                      f"unveränderte Datei {saved['bytes']} Bytes · SHA-256 `{saved['sha256']}`"]
        lines += [""]
    if "laptop_ladefehler" in info:
        values = info["laptop_ladefehler"]
        lines += ["## Laptop-Kopf vor dem Zustandsabbau", "",
                  f"Der Laptop-Kopf begann bei Byte {values['laptopoffset']} und umfasst "
                  f"{values['laptopkopfbytes']} Bytes. Nur im ersten Versuch endete der sichtbare "
                  f"private Puffer {values['fehlende_laptopbytes']} Byte vor dem Ende des Kopfes. "
                  "Die Vorprüfung lehnte vor dem ersten Abbau ab. Die Karte blieb bedienbar. "
                  "Beim zweiten Versuch las der echte Laptop-Leser den vollständigen Kopf "
                  "an der ursprünglichen Position; derselbe Slot lud erfolgreich.", ""]
        for name, saved in info["laptop_ladefehler_dateien"].items():
            lines += [f"- {name}: {saved['ausgeblendete_pufferbytes']} ausgeblendete Pufferbytes · "
                      f"unveränderte Datei {saved['bytes']} Bytes · SHA-256 `{saved['sha256']}`"]
        lines += [""]
    if "profil_ladefehler" in info:
        values = info["profil_ladefehler"]
        lines += ["## Profiltabelle vor dem Zustandsabbau", "",
                  f"Die Tabelle begann bei Byte {values['profiloffset']}. Beim ersten Versuch fehlte "
                  f"{values['fehlende_profilbytes']} Byte am Ende des letzten Profils. "
                  f"Abbauaufrufe vor der Ablehnung: {values['abbauten_vor_fehler']}. "
                  "Nach dem Dialog reagierte die Karte auf den Stadtfilter. Der zweite Versuch lud "
                  f"denselben Slot im selben Prozess erfolgreich. Der Leser erreichte alle "
                  f"{values['profile']} Profilenden an den erwarteten Positionen.", ""]
        for name, saved in info["profil_ladefehler_dateien"].items():
            hidden = saved["ausgeblendete_pufferbytes"]
            lines += [f"- {name}: sichtbare Grenze {saved['bytes'] - hidden} Bytes · "
                      f"{hidden} ausgeblendete Pufferbytes · unveränderte Datei {saved['bytes']} Bytes · "
                      f"SHA-256 `{saved['sha256']}`"]
        lines += [""]
    if "spaeter_ladefehler" in info:
        values = info["spaeter_ladefehler"]
        lines += ["## Semantisch abgelehnter Ladeversuch", "",
                  f"Der echte Leser übernahm nach einer geprüften Kopfkopie von {values['kopfbytes']} Bytes "
                  f"alle {values['optionsbytes']} `gGameOptions`-Bytes in einen lokalen Kandidaten. "
                  "Nur beim ersten Versuch wurde darin die unzulässige Kombination aus altem Inventar und "
                  "neuem Anhangsystem gesetzt; die semantische Vorprüfung lehnte sie vor dem Zustandsabbau ab. "
                  "Die vollständige Länge jedes getrennt erzeugten Spielstands stimmte mit dem "
                  "jeweiligen Ladepuffer überein.", "",
                  "Die erste Folgeeingabe erreichte nur den Fehlerdialog. Danach blendete das Spiel in die "
                  "unveränderte laufende Partie zurück; ein zweiter echter Stadtfilter-Handler änderte dort "
                  "den erwarteten Kartenstatus. Derselbe unveränderte Slot ließ sich anschließend im selben "
                  "Prozess erneut laden. Damit ist auch diese semantische F02-Grenze geschützt; spätere Leser bleiben "
                  "gesondert zu prüfen.", ""]
        for name, saved in info["spaeter_ladefehler_dateien"].items():
            lines += [f"- {name}: {saved['bytes']} Bytes · SHA-256 `{saved['sha256']}`"]
        lines += [""]
    if "weltuhr" in info:
        values = info["weltuhr"]
        if info["szene"].startswith("player-pause+"):
            lines += ["Die Pausentaste setzte und entfernte die Bildschirmmaske. "
                      "Die Spieluhr blieb bei weiterlaufender Echtzeituhr stehen.", ""]
        if info["szene"].endswith("midnight"):
            lines += ["Privates Startprofil mit GAME_STARTING_TIME = 86399. "
                      "Geprüft wurde der Tageswechsel in der echten Spielschleife.", ""]
        lines += [f"Weltuhr auf der Karte von {values['clock_start']} auf {values['clock_step']} Sekunden. "
                  f"Nach der Pause weiterhin {values['clock_paused']} Sekunden.",
                  "Private Spielprobe mit gesetzter Zeitstufe und regulären Spielschleifen.", ""]
    if "a9_streifen" in info and info["status"] == "bestanden":
        strip = info["a9_streifen"]
        lines += [f"Erster Scrollstreifen in A9 · {strip['breite']} × {strip['hoehe']} Pixel · "
                  f"{strip['bytes']} bytegleiche RGB565-Bytes · SHA-256 `{strip['sha256']}`", ""]
    if info.get("umgebung", {}).get("sound"):
        lines += ["Spielton über den SDL-Dummy-Treiber aktiviert.", ""]
        for name, row in info.get("audioausgabe", {}).items():
            lines += [f"{name} · {row['signal']} von {row['bloecke']} Stereoblöcken mit Signal, "
                      f"{row['fehler']} fehlerhaft.", ""]
    if info.get("umgebung", {}).get("game_xvfb_cpus"):
        game, server = info["umgebung"]["game_xvfb_cpus"]
        lines += [f"Spiel und Steuerung auf vCPU {game}, Xvfb auf vCPU {server}.", ""]
    if info["status"] == "bestanden":
        if info["profil"] == "gesamt":
            adapters = info["adapter"][next(k for k in info["adapter"] if k.endswith("rust"))]
            count = len(set().union(*adapters.values()))
            exports = len(complete_exports(set().union(*adapters.values())))
            lines += [f"Alle {len(SWITCHES)} Schalter in C++ aus und in Rust an. "
                      f"{len(adapters)} verlinkte Produktionsobjekte verweisen auf {count} Rust-Aufruferziele; {exports} vollständige Rust-Exporte.", ""]
            if "rust_aufrufe" not in info:
                lines += ["Die Linkprüfung erfasst keine Laufzeitaufrufe.", ""]
        lines += [f"{len(info['laeufe'])} gleiche Zustandsfolgen vom Hauptmenü bis zur Karte. "
                  "Jede Variante hat sich regulär beendet.", ""]
        lines += ["Das Hauptmenü stimmt je Profilzustand überein. "
                  "SHA-256 über jeweils 2.764.800 RGB-Bytes", ""]
        for scene, value in info["menu_rgb_sha256"].items():
            lines.append(f"- {scene} · `{value}`")
        lines += [""]
        if info["szene"] in ("save", "mail"):
            lines += ["Drei Speicher- und Ladezyklen je Lauf mit unterschiedlichen Kartenfiltern "
                      "im selben Schnellslot. Zusätzlich bestätigen zwei neue Prozesse den zweiten "
                      "Spielstand des jeweils anderen Backends nach dem Lade-Fade.", ""]
        if info["szene"] == "mail":
            lines += ["Ein Klick auf das Laptop-Symbol öffnete die einzige ungelesene Nachricht. "
                      "Nach Laden des ersten Spielstands war sie wieder ungelesen. "
                      "Nach erneutem Öffnen waren alle fünf Nachrichten gelesen. "
                      "Beim Verlassen des Postfachs verschwand ihre Neu-Markierung. "
                      "Beide Kaltstarts bestätigten diesen Zustand.", ""]
            if "posthilfe" in info:
                panel = info["posthilfe"]
                lines += [f"Posthilfe im Rechteck {panel['rechteck']} mit {panel['bytes']} RGB-Bytes. "
                          f"Bild SHA-256 `{panel['bild']}`. Der wiederhergestellte Hintergrund hat "
                          f"SHA-256 `{panel['hintergrund']}`.", ""]
    for key, title, labels in (("vergleich", "Leistung", ("C++", "Rust")),
                               ("eigenaufwand", "Messaufwand in Rust, externe Zeit in ms", ("Aus", "An"))):
        if key not in info:
            continue
        lines += [f"## {title}", "", f"| Kennzahl | {labels[0]} | {labels[1]} | Änderung | Schlechter um >10 % |",
                  "| --- | ---: | ---: | ---: | ---: |"]
        for metric, row in info[key].items():
            warning = " **Warnung**" if row["warning"] else ""
            lines.append(f"| {metric} | {row['reference']:.3f} | {row['candidate']:.3f} | "
                         f"{row['change_pct']:+.2f} % | {row['over_10']}{warning} |")
        lines += [""]
    if "vergleich" in info:
        runs = {side: [r for r in info["laeufe"] if r["seite"] == side and r["messung"]]
                for side in ("cpp", "rust")}
        lines += ["## Einordnung", "", "Höhere FPS sind günstiger. Mehr CPU-Zeit oder RAM bedeutet "
                  "höheren Verbrauch. Die aktive Zeit bis zur Karte summiert vier Übergänge ohne "
                  "Skriptpausen. Die folgenden Gesamtzeiten enthalten die Bildmessfenster.", "",
                  "| Kennzahl | C++ | Rust |", "| --- | ---: | ---: |"]
        for key in ("to_map_elapsed_ms", "to_map_ready_elapsed_ms", "process_cpu_ms"):
            cpp, rust = [median(r[key] for r in group) for group in runs.values()]
            lines.append(f"| {key} | {cpp:.3f} | {rust:.3f} |")
        lines += ["", "| Phase | C++ Schleifen | Rust Schleifen | C++ Bilder | Rust Bilder |",
                  "| --- | ---: | ---: | ---: | ---: |"]
        for phase in runs["cpp"][0]["phases"]:
            counts = [median(r["phases"][phase][k] for r in group)
                      for k in ("loops", "presents") for group in runs.values()]
            lines.append(f"| {phase} | " + " | ".join(map(str, counts)) + " |")
        lines += [""]
    if "bildschirmzyklen" in info:
        lines += ["## Spielschleife beim Beenden", "",
                  "| Lauf | Eintritte | Mausverarbeitung | Abbruchprüfung | Früher Ausstieg bei | Bildschirmzyklen |",
                  "| --- | ---: | ---: | ---: | ---: | ---: |"]
        for name, row in info["bildschirmzyklen"].items():
            lines.append(f"| {name} | {row['eintritte']} | {row['maus']} | {row['geprueft']} | "
                         f"{row['abbruch'] or '–'} | {row['bildschirm']} |")
        lines.append("")
    if "rust_aufrufe" in info:
        traces = info["rust_aufrufe"]
        names = sorted(next(iter(traces.values())))
        active = sum(any(c[name]["aufrufe"] for c in traces.values()) for name in names)
        lines += ["## Aufrufe im Spiel", "",
                  f"{active} von {len(names)} Rust-Funktionen kehrten mindestens einmal zurück. "
                  "Jede Spalte zeigt Aufrufe und gegebenenfalls davon abweichende Statuswerte. "
                  "Ein abweichender Status kann etwa einen inaktiven Archiveintrag kennzeichnen.", "",
                  "| Funktion | " + " | ".join(traces) + " |", "| --- |" + " ---: |" * len(traces)]
        for name in names:
            cells = []
            for counts in traces.values():
                item = counts[name]
                other = item["status_abweichend"]
                cells.append(str(item["aufrufe"]) + (f" / {other}" if other is not None else ""))
            lines.append(f"| {name} | " + " | ".join(cells) + " |")
        lines += [""]
        for label, counts in traces.items():
            rows = counts[XML_TABLE]
            pairs = counts[XML_PAIR]
            lines += [f"{label} · Rust meldete für MERC {pairs['verfuegbar']} Verfügbarkeits- und "
                      f"{pairs['aufstieg']} Aufstiegsmeldungen sowie {pairs['mineralien']} Mineralien "
                      f"zur Übernahme. Abgelehnte Ergebnisse · {pairs['abgelehnt']}", ""]
            loads = counts[XML_LOAD]
            lines += [f"{label} · Rust steuerte {loads['fertig']} erfolgreiche XML-Ladevorgänge mit "
                      f"{loads['aufrufe']} geprüften Schritten.", ""]
            maps = counts[XML_MAP]
            lines += [f"{label} · Rust meldete {maps['briefings']} Briefing und {maps['versandziele']} "
                      "Versandziele. Der Briefingpfad ohne bekannte Tabellengröße blieb ungenutzt.", ""]
            lists = counts[XML_LIST]
            lines += [f"{label} · Rust meldete {lists['mails']} E-Mails mit {lists['betreffe']} Betreffzeilen, "
                      f"{lists['zeilen']} Nachrichtentexten und {lists['truppnamen']} Truppnamen.", ""]
            records = counts[XML_RECORD]
            lines += [f"{label} · Die Datensatzprüfung erfasste {records['ereignisse']} Kampagnenereignisse, "
                      f"{records['hinweise']} Ladehinweise, {records['archiv']} Archiveinträge und "
                      f"{records['stimmen']} Stimmen. Je ein zu langes Ereignis- und Hinweisfeld wurde "
                      "abgewiesen. Die zugehörigen Datensätze wurden übernommen.", ""]
            blocks = counts[LIGHTING]["aufrufe"]
            lines += [f"{label} · {blocks} RGB565-Blöcke in Reihenfolge, je 256 für Schatten "
                      "mit Faktor 0,48 und Intensität mit Faktor 0,80.", ""]
            lines += [f"{label} · Rust meldete {rows['absender']} Absender und {rows['verlauf']} "
                      f"Logbuchzeilen zur Übernahme. Abgelehnte Ergebnisse · {rows['abgelehnt']}", ""]
        for name, result in info.get("xml_nachbereitung", {}).items():
            lines += [f"{name} · {result['gesamtlaenge']} Prüfbytes vor und nach der Tabellenaufbereitung. "
                      f"{result['gesichtsindizes_geaendert']} Porträtindizes geändert, "
                      f"{result['belegt']} Archiveinträge belegt und {result['verschoben']} verschoben.", ""]
        for name, cycles in info["rust_felder"].items():
            if cycles:
                actions = {"save": "Speichern", "load": "Laden"}
                values = ", ".join(f"{actions[op]} {value}" for op, value in cycles)
                lines += [f"{name} · Erfolgreiche UTF-16LE-Schreibaufrufe in den Spielstandfunktionen "
                          f"ohne Größenabfragen · {values}", ""]
                rows = ", ".join(f"{actions[op]} {value}" for op, value in info["rust_meldungen"][name])
                lines += [f"{name} · Vollständige 28-Byte-Blöcke für Kartenmeldungen · {rows}", ""]
                prefixes = info["rust_dateipraefixe"][name]
                lines += [f"{name} · Präfixe je Ladung (Finanzen, Verlauf, Laptopdatei) · {prefixes}", ""]
    if "laptop_maus" in info:
        calls, left, top, right, bottom = info["laptop_maus"]
        lines += [f"Laptop mit Mausbegrenzung · je {calls} Aufrufe, ({left}, {top}) bis ({right}, {bottom})", ""]
    if "historie" in info:
        lines += [f"[Lokale JSON-Historie](../../performance/{Path(info['historie']).name})", ""]
    lines += ["## Einzelläufe", ""]
    for name in [r["name"] for r in info.get("laeufe", [])] + list(info.get("kaltladen", {})):
        lines.append(f"- [{name}]({name}.json) · [Ereignisse]({name}.log)")
    lines += ["", "[Befehle, Umgebung und Prüfsummen](bericht.json)", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=[*PROFILES, "gesamt"],
                        help="Einzelner Rust-Schalter oder alle zusammen mit gesamt")
    parser.add_argument("--release", action="store_true", help="optimierte Builds, standardmäßig drei Paare")
    parser.add_argument("--sound", action="store_true", help="Spielton über den SDL-Dummy-Treiber aktivieren")
    parser.add_argument("--player-pause", action="store_true", help="Spielerpause auf der Karte per Taste prüfen")
    parser.add_argument("--midnight", action="store_true", help="Weltuhr mit privater Startzeit vor Mitternacht")
    parser.add_argument("--arrival-delay", action="store_true",
                        help="Wochenvertrag mit 25.259 Sekunden Anreise und Spielstandaustausch prüfen")
    parser.add_argument("--laptop-clip", action="store_true", help="Laptop-Mausbegrenzung im privaten Profil aktivieren")
    parser.add_argument("--first-sector", action="store_true", help="Nach einer Anwerbung per Leertaste den Startsektor betreten")
    parser.add_argument("--loading-stretch", choices=(0, 1, 2), type=int,
                        help="Ladebildmodus im privaten Profil für die A9-Probe setzen")
    parser.add_argument("--bink-mod", action="store_true", help="Bink-Videodienst mit privaten AVI-Testfilmen prüfen")
    parser.add_argument("--bink-audio", action="store_true", help="AVI-Testfilme mit kurzer PCM-Spur und Ton prüfen")
    parser.add_argument("--intro-end", action="store_true", help="Beide SMK-Startvideos bis zum regulären Ende prüfen")
    parser.add_argument("--intro", action="store_true", help="Start mit PLAY_INTRO = 1 im privaten Profil prüfen")
    parser.add_argument("--menu-layout", action="store_true", help="Versetzte Menüschaltflächen aus privater XML anklicken")
    parser.add_argument("--menu-click", action="store_true", help="Im Hauptmenü mit der Maus starten und laden")
    parser.add_argument("--hint-mod", action="store_true", help="Private Ladehinweise in A9 bis zur Textausgabe prüfen")
    parser.add_argument("--fixed-loading", action="store_true", help="Feste Ladebilder in A9 beim wechselseitigen Laden prüfen")
    parser.add_argument("--audio-sources", action="store_true", help="Zusätzliche A9-Probe mit drei Tonquellen")
    parser.add_argument("--audio-points", action="store_true", help="Zusätzliche Pegelprobe an 81 Kacheln in A9")
    parser.add_argument("--sector-scroll", action="store_true", help="In A9 nach rechts scrollen und wechselseitig laden")
    parser.add_argument("--sector-cross", action="store_true", help="Zusätzlich A9 in beide Richtungen kaltladen")
    parser.add_argument("--expect-a9-three-items", action="store_true",
                        help="Nur Debug: Aufrufzahlen für A9 mit einem Itemsektor und drei Objekten prüfen")
    parser.add_argument("--sector-save", action="store_true", help="In A9 den belegten Trupp speichern und laden")
    parser.add_argument("--time-button", action="store_true", help="Über die Zeitanzeige in den Startsektor wechseln")
    parser.add_argument("--hire", action="store_true", help="Im privaten Laptop-Test einen Wochenvertrag abschließen")
    parser.add_argument("--team", action="store_true", help="Zwei Personen anwerben und die Teamliste sortieren")
    parser.add_argument("--messages", action="store_true", help="Meldungsring mit 260 Testzeilen und Mausaktionen prüfen")
    parser.add_argument("--document-mod", action="store_true", help="Zusatzdokument im privaten Profil lesen")
    parser.add_argument("--music-mod", action="store_true", help="Acht nummerierte Musiktitel im privaten Profil prüfen")
    parser.add_argument("--archive-mod", action="store_true", help="28 verstreute Archivzeilen im privaten Profil prüfen")
    parser.add_argument("--ledger", action="store_true", help="Laptopseiten und A.I.M.-Sortierung vergleichen")
    parser.add_argument("--world-clock", action="store_true",
                        help="aktive Weltuhr und anschließende Pause auf der Karte mit Rust-Aufrufnachweis")
    parser.add_argument("--save", action="store_true", help="drei Speicherzyklen und Kaltladen in beide Richtungen")
    parser.add_argument("--late-load-failure", action="store_true",
                        help="lokalen Optionskandidaten semantisch ablehnen und den Folgezustand prüfen")
    parser.add_argument("--late-reader-failure", action="store_true",
                        help="ersten taktischen Statusleser gezielt ablehnen und den Folgezustand prüfen")
    parser.add_argument("--late-team-failure", action="store_true",
                        help="lokalen taktischen Teamkandidaten überbelegen und den Folgezustand prüfen")
    parser.add_argument("--late-event-failure", action="store_true",
                        help="Ereignisblock im privaten Lesepuffer kürzen und erfolgreichen Wiederholungsversuch prüfen")
    parser.add_argument("--late-profile-failure", action="store_true",
                        help="Letztes Profil um ein Byte kürzen und denselben Slot erneut laden")
    parser.add_argument("--late-laptop-failure", action="store_true",
                        help="Laptop-Kopf im privaten Lesepuffer kürzen und denselben Slot erneut laden")
    parser.add_argument("--late-clock-failure", action="store_true",
                        help="ersten Uhrleser nach dem Abbau gezielt ablehnen und den Hauptmenüpfad prüfen")
    parser.add_argument("--mail", action="store_true",
                        help="Spielstandprobe mit zwei Postfachbesuchen und Kaltladen ohne Zeitmessung")
    parser.add_argument("--flower-gallery", action="store_true",
                        help="Im Testprofil ein Lesezeichen ergänzen und durch die Blumengalerie blättern")
    parser.add_argument("--imp-page", action="store_true",
                        help="Vom Postfach zur I.M.P.-Hauptseite mit vier Schaltflächenbeschriftungen")
    parser.add_argument("--mail-delete", action="store_true", help="Löschen abbrechen, bestätigen und Spielstand laden")
    parser.add_argument("--mail-help", action="store_true",
                        help="Postfachprobe mit sichtbarer Hilfe beim ersten Besuch und Wiederherstellung")
    parser.add_argument("--rust-calls", action="store_true",
                        help="bei gesamt echte Rust-Aufrufe je Szene zählen, ohne Zeitmessung")
    parser.add_argument("--repeat", type=int, help="Anzahl der Vergleichspaare, Standard 1 bei Debug")
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--cpus", type=int, nargs=2, metavar=("SPIEL", "XVFB"),
                        help="Spiel und Xvfb auf zwei bestimmte verfügbare CPUs legen")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--no-performance", dest="measure", action="store_false", help="nur Spielverhalten prüfen")
    mode.add_argument("--overhead", action="store_true", help="Rust zusätzlich ohne interne Zeitmessung spielen")
    parser.set_defaults(mode="spieltest")
    args = parser.parse_args()
    if (args.late_load_failure or args.late_reader_failure or args.late_team_failure or
            args.late_clock_failure or args.late_event_failure or args.late_laptop_failure or args.late_profile_failure):
        incompatible = (args.profile != "gesamt" or args.save or args.mail or args.ledger or args.world_clock or
                        args.first_sector or args.team or args.messages or args.intro or args.overhead or
                        args.rust_calls or args.sound)
        if incompatible:
            parser.error("Die Ladefehlerprobe benötigt gesamt als eigenen Spieltest")
        if sum((args.late_load_failure, args.late_reader_failure,
                args.late_team_failure, args.late_clock_failure, args.late_event_failure,
                args.late_laptop_failure, args.late_profile_failure)) != 1:
            parser.error("Nur eine Ladefehlerprobe gleichzeitig auswählen")
        args.measure = False
    if args.arrival_delay:
        args.hire = args.save = True
    if args.fixed_loading or args.loading_stretch is not None or args.hint_mod:
        args.rust_calls = args.sector_cross = True
    if args.audio_sources:
        args.audio_points = True
    if args.audio_points:
        args.sector_scroll = args.sound = args.rust_calls = True
    if args.sector_scroll:
        args.sector_cross = True
    if args.sector_cross:
        args.sector_save = True
    if args.expect_a9_three_items and not (args.profile == "gesamt" and args.sector_cross and args.rust_calls):
        parser.error("--expect-a9-three-items benötigt gesamt --sector-cross --rust-calls")
    if args.expect_a9_three_items and args.release:
        parser.error("--expect-a9-three-items benötigt Debug: Inlining kann die A9-Aufrufstellen verändern")
    if args.laptop_clip:
        args.mail = args.rust_calls = True
    if args.flower_gallery:
        if args.mail_delete or args.imp_page:
            parser.error("--flower-gallery braucht einen eigenen Postfachablauf")
        args.mail_help = args.rust_calls = True
    if args.imp_page:
        if args.mail_delete:
            parser.error("--imp-page und --mail-delete sind getrennte Postfachabläufe")
        args.mail_help = args.rust_calls = True
    if args.mail_delete:
        args.mail_help = True
        args.rust_calls = True
    if args.time_button or args.sector_save:
        args.first_sector = True
    if args.first_sector:
        if args.save or args.world_clock or args.midnight or args.player_pause:
            parser.error("--first-sector lässt sich nicht mit --save oder weiteren Uhrprüfungen kombinieren")
        args.hire = True
    if args.messages:
        if args.hire or args.team or args.save or args.world_clock or args.midnight or args.player_pause:
            parser.error("--messages benötigt eine eigene Kampagne ohne Zeitablauf oder Spielstandaustausch")
        args.ledger = True
    if args.team:
        if args.save or args.world_clock or args.midnight or args.player_pause or args.first_sector:
            parser.error("--team ist eine eigene Kampagne ohne Zeitablauf oder Spielstandaustausch")
        args.hire = True
    if args.hire or args.document_mod:
        args.ledger = True
    if args.player_pause:
        args.world_clock = True
    if args.midnight:
        if args.ledger:
            parser.error("--midnight erfordert ein eigenes Startprofil ohne --ledger")
        args.world_clock = True
    if args.world_clock or args.ledger:
        if (args.profile != "gesamt" or args.mail or args.mail_help or args.overhead
                or (args.save and (not args.hire or args.world_clock))):
            parser.error("--world-clock und --ledger benötigen gesamt ohne Postfach- oder Messprobe. "
                         "--save ist hier nur zusammen mit --hire ohne --world-clock möglich")
        args.rust_calls = True
    if args.mail_help:
        args.mail = True
    if args.mail:
        if args.overhead:
            parser.error("--mail ist mit --overhead unvereinbar")
        args.save = True
        args.measure = False
    if args.bink_audio:
        args.bink_mod = args.sound = True
    if args.sound:
        if args.overhead:
            parser.error("--sound prüft die Audioblöcke und ist mit --overhead unvereinbar")
        args.measure = False
    if args.menu_layout:
        args.menu_click = True
    if args.bink_mod:
        args.intro_end = True
    if args.intro_end:
        args.intro = True
    if args.archive_mod or args.music_mod or args.menu_click or args.intro:
        args.rust_calls = True
    if args.rust_calls:
        if args.profile != "gesamt" or args.overhead:
            parser.error("--rust-calls benötigt gesamt und ist mit --overhead unvereinbar")
        args.measure = False
    if args.repeat is None:
        args.repeat = 3 if args.release and not (args.rust_calls or args.mail) else 1
    if args.repeat < 1 or args.jobs < 1:
        parser.error("--repeat und --jobs müssen positiv sein")
    if args.cpus and (len(set(args.cpus)) != 2 or not set(args.cpus) <= os.sched_getaffinity(0)):
        parser.error("--cpus benötigt zwei verschiedene verfügbare Prozessoren")
    with locked(CACHE):
        run = Run(args)
        try:
            execute(run)
        except (Exception, KeyboardInterrupt, SystemExit) as exc:
            run.finish("fehlgeschlagen", str(exc) or type(exc).__name__, report)
            raise
        run.finish("bestanden", formatter=report)
        for key in ("vergleich", "eigenaufwand"):
            for name, row in run.info.get(key, {}).items():
                if row["warning"]:
                    print(f"Warnung bei {key} {name}. In {row['over_10']} Paaren über 10 % schlechter, "
                          f"Änderung im Median {row['change_pct']:+.2f} %")


if __name__ == "__main__":
    main()
