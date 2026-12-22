"""Echte semantische Ladeablehnung und den danach erreichbaren Spielzustand auswerten."""

from parity_cache import require


def rows(data):
    result = []
    for line in data.decode("ascii").splitlines():
        fields = line.split()
        require(len(fields) == 7 and fields[0] in
                {"candidate", "clock", "destroy", "event_cut", "event_read", "event_result",
                 "header", "laptop_cut", "laptop_read", "laptop_result", "options", "tactical",
                 "profile_cut", "profile_read", "profile_result", "team", "team_result", "town"}
                and all(value.lstrip("-").isdigit() for value in fields[1:]),
                "Ungültige Rückmeldung der späten Ladeprobe")
        result.append((fields[0], *map(int, fields[1:])))
    return result


def ordered(events, names):
    found = []
    start = 0
    for name in names:
        for index in range(start, len(events)):
            if events[index]["name"] == name:
                found.append(events[index])
                start = index + 1
                break
        else:
            raise RuntimeError(f"Fehlendes Ereignis der späten Ladeprobe: {name}")
    return found


def preserved_retry(trace, saved):
    names = ("save_before", "save_return", "flags", "quick_load", "load_before", "load_return",
             "late_load_dialog", "late_dialog_input", "late_load_resumed", "late_game_input", "flags",
             "quick_load", "load_before", "load_return", "load_fade", "post_load")
    events = ordered(trace, names)
    (save_before, save_return, state_a, quick, failed_before, failed_return, dialog, dialog_input,
     resumed, game_input, action_state, retry, retry_before, retry_return, fade, post) = events
    require((save_before["slot"], save_return["slot"], save_return["rc"]) == (0, 0, 1),
            "Schnellspielstand nicht eindeutig erzeugt")
    require((state_a["town"], state_a["mine"], state_a["team"]) == (0, 0, 1),
            "Unterscheidbarer Zustand A fehlt")
    require(quick["rc"] == 1 and failed_before["slot"] == failed_return["slot"] == 0 and
            failed_return["rc"] == 0, "Später Ladefehler nicht bis LoadSavedGame beobachtet")
    require(dialog["screen"] == dialog_input["screen"] != failed_before["screen"] and
            (dialog_input["town"], dialog_input["mine"], dialog_input["team"]) == (0, 0, 1),
            "Dialogeingabe wurde nicht ohne Spielwirkung zugestellt")
    between = trace[trace.index(dialog_input) + 1:trace.index(resumed)]
    require(not any(event["name"] in {"flags", "late_main_menu"} for event in between) and
            resumed["screen"] == failed_before["screen"],
            "Laufende Partie wurde vor der Fortsetzung verändert oder verlassen")
    require(game_input["screen"] == resumed["screen"] and
            (game_input["town"], game_input["mine"], game_input["team"]) == (0, 0, 1) and
            (action_state["town"], action_state["mine"], action_state["team"]) == (1, 0, 1),
            "Kartenaktion nach dem Ladefehler blieb ohne erwartete Wirkung")
    require(retry["rc"] == 1 and retry_before["slot"] == retry_return["slot"] == 0 and
            retry_before["screen"] == resumed["screen"] and retry_return["rc"] == 1,
            "Gültiger Slot ließ sich aus der erhaltenen Partie nicht erneut laden")
    require((post["town"], post["mine"], post["team"]) == (1, 0, 1) and
            fade["rc"] == 1 and post["loop"] > fade["loop"] and
            fade["screen"] == post["screen"],
            "Gespeicherter Kartenstand wurde beim zweiten Versuch nicht wiederhergestellt")
    require(saved["unveraendert"], "Schnellspielstand wurde durch den Fehler verändert")
    return dialog, resumed


def verify(data, trace, saved):
    parsed = rows(data)
    require([row[0] for row in parsed] ==
            ["town", "header", "options", "candidate", "town", "header", "options"],
            "Fehlerinjektion oder Kartenhandler in falscher Reihenfolge")
    (first_town, first_header, first_options, candidate,
     second_town, second_header, second_options) = parsed
    require(first_town[1:] == (0, 0, 0, 1, 0, 1) and
            second_town[1:] == (0, 0, 0, 0, 1, 1),
            "Regulärer Stadtfilter-Handler weicht ab")
    require(first_header[1] == first_options[1] == 1 and
            second_header[1] == second_options[1] == 2,
            "Leseaufrufe gehören nicht zu zwei getrennten Ladeversuchen")
    for header in (first_header, second_header):
        _, _, span, size, offset, ok, real = header
        require(span == saved["bytes"] and 0 < size < span and offset == 0 and ok == real == 1,
                "Vollständiger Slot oder echte Kopfkopie nicht belegt")
    for options, header in ((first_options, first_header), (second_options, second_header)):
        _, _, span, size, offset, ok, actual_real = options
        require(span == saved["bytes"] and 0 < size < span and offset == header[3] and
                ok == actual_real == 1,
                "gGameOptions wurde nicht an der vorgesehenen Grenze behandelt")
    require(candidate[1:] == (1, 0, 1, 6, 1, 1),
            "Semantisch unzulässiger lokaler Optionskandidat weicht ab")

    preserved_retry(trace, saved)
    return dict(kopfbytes=first_header[3], optionsbytes=first_options[3], semantik="attachment",
                fortsetzung=True, folgeeingabe=True, kartenhandler=2, neustart=False, erneut_geladen=True)


def verify_reader(data, trace, saved):
    parsed = rows(data)
    require([row[0] for row in parsed] ==
            ["town", "header", "options", "tactical", "town", "header", "options", "tactical"],
            "Taktische Vorprüfung oder Kartenhandler in falscher Reihenfolge")
    first_town, first_header, first_options, first_tactical, second_town, second_header, second_options, second_tactical = parsed
    require(first_town[1:] == (0, 0, 0, 1, 0, 1) and
            second_town[1:] == (0, 0, 0, 0, 1, 1),
            "Regulärer Stadtfilter-Handler weicht ab")
    require(first_header[1] == first_options[1] == first_tactical[1] == 1 and
            second_header[1] == second_options[1] == second_tactical[1] == 2,
            "Leseaufrufe gehören nicht zu zwei getrennten Ladeversuchen")
    for header in (first_header, second_header):
        _, _, span, size, offset, ok, real = header
        require(span == saved["bytes"] and 0 < size < span and offset == 0 and ok == real == 1,
                "Vollständiger Slot oder echte Kopfkopie nicht belegt")
    for options, header in ((first_options, first_header), (second_options, second_header)):
        _, _, span, size, offset, ok, real = options
        require(span == saved["bytes"] and 0 < size < span and offset == header[3] and ok == real == 1,
                "gGameOptions wurde nicht an der vorgesehenen Grenze behandelt")
    for tactical, options, returned in ((first_tactical, first_options, 0),
                                         (second_tactical, second_options, 1)):
        _, _, span, size, offset, ok, actual = tactical
        require(span == saved["bytes"] and size > 4 and
                offset == options[4] + options[3] and ok == 1 and actual == returned,
                "Taktische Statusgrenze wurde nicht vollständig und vor dem Abbau geprüft")
    preserved_retry(trace, saved)
    return dict(kopfbytes=first_header[3], optionsbytes=first_options[3],
                taktischer_abschnitt=first_tactical[3], abbauten_vor_fehler=0,
                fortsetzung=True, folgeeingabe=True, kartenhandler=2,
                neustart=False, erneut_geladen=True)


def verify_team(data, trace, saved):
    parsed = rows(data)
    require([row[0] for row in parsed] ==
            ["town", "header", "options", "tactical", "team", "team_result",
             "town", "header", "options", "tactical", "team_result"],
            "Teamkandidat, Ergebnis oder Kartenhandler in falscher Reihenfolge")
    (first_town, first_header, first_options, first_tactical, team, first_result,
     second_town, second_header, second_options, second_tactical, second_result) = parsed
    require(first_town[1:] == (0, 0, 0, 1, 0, 1) and
            second_town[1:] == (0, 0, 0, 0, 1, 1),
            "Regulärer Stadtfilter-Handler weicht ab")
    require(first_header[1] == first_options[1] == first_tactical[1] == team[1] ==
            first_result[1] == 1 and second_header[1] == second_options[1] ==
            second_tactical[1] == second_result[1] == 2,
            "Teamprüfung gehört nicht zu zwei getrennten Ladeversuchen")
    for header in (first_header, second_header):
        _, _, span, size, offset, ok, real = header
        require(span == saved["bytes"] and 0 < size < span and offset == 0 and ok == real == 1,
                "Vollständiger Slot oder echte Kopfkopie nicht belegt")
    for options, header in ((first_options, first_header), (second_options, second_header)):
        _, _, span, size, offset, ok, real = options
        require(span == saved["bytes"] and 0 < size < span and offset == header[3] and
                ok == real == 1,
                "gGameOptions wurde nicht an der vorgesehenen Grenze behandelt")
    for tactical, options in ((first_tactical, first_options), (second_tactical, second_options)):
        _, _, span, size, offset, ok, real = tactical
        require(span == saved["bytes"] and size > 62 and
                offset == options[4] + options[3] and ok == real == 1,
                "Gemeinsame Taktik-/Uhrgrenze wurde nicht vor dem Teamkandidaten geprüft")
    _, _, team_span, team_size, team_offset, team_ok, packed = team
    maximum, count = packed >> 16, packed & 0xffff
    require(team_span == saved["bytes"] and 0 < team_size < first_tactical[3] - 4 and
            team_offset == first_tactical[4] + 4 and team_ok == 1 and
            0 < maximum < 0xffff and count == maximum + 1,
            "Lokaler gegnerischer Teamkandidat wurde nicht eindeutig überbelegt")
    require(first_result[1:] == (1, 6, 1, 0, 1, 0) and
            second_result[1:] == (2, 0, 0, 0, 1, 1),
            "Team-Preflight, Bestandsschutz oder unveränderter zweiter Ladevorgang weicht ab")

    preserved_retry(trace, saved)
    return dict(kopfbytes=first_header[3], optionsbytes=first_options[3],
                taktischer_abschnitt=first_tactical[3], teampraefix=team_size + 4,
                team="gegner", maximum=maximum, abgelehnte_anzahl=count,
                preflight=6, abbauten_vor_fehler=0, fortsetzung=True,
                folgeeingabe=True, kartenhandler=2, neustart=False,
                erneut_geladen=True)


def verify_event(data, trace, saved, *, laptop=False, profile=False):
    parsed = rows(data)
    block = "profile" if profile else "laptop" if laptop else "event"
    result = block + "_result"
    require([row[0] for row in parsed] ==
            ["town", "header", "options", "tactical", block + "_cut", result,
             "town", "header", "options", "tactical", "event_read",
             *(["laptop_read"] if laptop or profile else []), *(["profile_read"] if profile else []), result],
            "Blockprüfung oder Kartenhandler in falscher Reihenfolge")
    (town_a, header_a, options_a, tactical_a, cut, result_a,
     town_b, header_b, options_b, tactical_b, read, *tail) = parsed
    result_b = tail[-1]
    require(town_a[1:] == (0, 0, 0, 1, 0, 1) and town_b[1:] == (0, 0, 0, 0, 1, 1),
            "Regulärer Stadtfilter-Handler weicht ab")
    for attempt, header, options, tactical in ((1, header_a, options_a, tactical_a),
                                                (2, header_b, options_b, tactical_b)):
        span = saved["bytes"]
        require(header[1:] == (attempt, span, header_a[3], 0, 1, 1) and 0 < header[3] < span and
                options[1:] == (attempt, span, options_a[3], header[3], 1, 1) and options[3] > 0 and
                tactical[1:] == (attempt, span, tactical_a[3], options[4] + options[3], 1, 1) and
                62 < tactical[3] < span - tactical[4],
                "Vollständiger Originalpuffer und fester Ladepräfix nicht belegt")
    offset = tactical_a[4] + tactical_a[3]
    _, attempt, span, limit, actual_offset, ok, count = cut
    events_end = offset + 4 + count * 32
    require((attempt, span, actual_offset, ok) == (1, saved["bytes"], offset, 1) and
            count > 0 and events_end <= span, "Ereignisgrenze vor der Probe nicht belegt")
    if laptop or profile:
        header_size = 257856  # Linux-x86-64-Layout der C++-Referenz.
        start = events_end + header_size
        require(tail[0][1:] == (2, span, header_size, events_end, 1, 1),
                "Vollständiger Laptop-Kopf beim zweiten Versuch fehlt")
        details = dict(laptopoffset=events_end, laptopkopfbytes=header_size)
        if profile:
            require(limit + 1 == start + 255 * 8089 <= span and
                    tail[1][1:] == (2, span, 255, start, 1, 1),
                    "Letztes Profil nicht exakt gekürzt oder Tabelle nicht vollständig nachgeladen")
            details.update(profiloffset=start, profile=255, fehlende_profilbytes=1)
        else:
            require(limit + 1 == start <= span, "Laptop-Kopf nicht um genau ein Byte gekürzt")
            details.update(fehlende_laptopbytes=1)
    else:
        require(limit + 1 == events_end, "Ereignisblock nicht um genau ein Byte gekürzt")
        details = dict(ereignisoffset=offset, fehlende_ereignisbytes=1)
    require(read[1:] == (2, span, 4, offset, 1, 1) and
            result_a[1:] == (1, 0, 1, 0, 1, 0) and result_b[1:] == (2, 0, 0, 0, 1, 1),
            "Frühe Ablehnung, originaler Ereignisleser oder erfolgreicher Zweitversuch fehlt")
    preserved_retry(trace, saved)
    return dict(**details,
                ausgeblendete_pufferbytes=span - limit, abbauten_vor_fehler=0,
                fortsetzung=True, folgeeingabe=True, kartenhandler=2, neustart=False,
                erneut_geladen=True)


def verify_clock(data, trace, saved):
    parsed = rows(data)
    names = ["town", "header", "options", "tactical",
             *("destroy" for _ in range(12)), "clock"]
    actual_names = [row[0] for row in parsed]
    require(actual_names == names,
            f"Uhrleser oder Abbauschritte in falscher Reihenfolge: {actual_names}")
    first_town, header, options, tactical, *tail = parsed
    destroys, clock = tail[:-1], tail[-1]
    require(first_town[1:] == (0, 0, 0, 1, 0, 1),
            "Regulärer Stadtfilter-Handler weicht ab")
    require(header[1] == options[1] == tactical[1] == clock[1] == 1,
            "Leseaufrufe gehören nicht zum ersten Ladeversuch")
    _, _, span, header_size, header_offset, header_ok, header_real = header
    require(span == saved["bytes"] and header_offset == 0 and
            0 < header_size < span and header_ok == header_real == 1,
            "Vollständiger Slot oder echte Kopfkopie nicht belegt")
    _, _, options_span, options_size, options_offset, options_ok, options_real = options
    require(options_span == span and options_offset == header_size and
            0 < options_size < span and options_ok == options_real == 1,
            "gGameOptions wurde nicht an der vorgesehenen Grenze behandelt")
    _, _, tactical_span, tactical_size, tactical_offset, tactical_ok, tactical_real = tactical
    require(tactical_span == span and tactical_offset == options_offset + options_size and
            tactical_size > 62 and tactical_ok == tactical_real == 1,
            "Gemeinsame Taktik-/Uhrgrenze wurde nicht vor dem Abbau geprüft")
    for step, row in enumerate(destroys, 1):
        require(row[1:] == (1, step, 0, 0, 1, 1),
                "Abbauschritte vor dem Uhrleser weichen ab")
    _, _, clock_span, clock_size, clock_offset, clock_ok, clock_real = clock
    require(clock_span == span and clock_size == 4 and
            clock_offset == tactical_offset + tactical_size - 62 and
            clock_offset + 62 <= span and clock_ok == 1 and clock_real == 0,
            "Echter erster Uhrleser wurde nicht an der 62-Byte-Grenze abgewiesen")

    names = ("save_before", "save_return", "flags", "quick_load", "load_before",
             "load_return", "late_load_dialog", "late_dialog_input", "late_main_menu")
    events = ordered(trace, names)
    (save_before, save_return, state_a, quick, failed_before, failed_return,
     dialog, dialog_input, menu) = events
    require((save_before["slot"], save_return["slot"], save_return["rc"]) == (0, 0, 1),
            "Schnellspielstand nicht eindeutig erzeugt")
    require((state_a["town"], state_a["mine"], state_a["team"]) == (0, 0, 1),
            "Unterscheidbarer Zustand A fehlt")
    require(quick["rc"] == 1 and failed_before["slot"] == failed_return["slot"] == 0 and
            failed_return["rc"] == 0, "Uhrfehler nicht bis LoadSavedGame beobachtet")
    require(dialog["screen"] == dialog_input["screen"] != failed_before["screen"] and
            (dialog_input["town"], dialog_input["mine"], dialog_input["team"]) == (0, 0, 1),
            "Dialogeingabe wurde nicht im unveränderten Dialogzustand zugestellt")
    require(menu["screen"] != failed_before["screen"] and
            (menu["town"], menu["mine"], menu["team"]) == (0, 0, 1) and
            not any(event["name"] == "late_load_resumed" for event in trace),
            "Uhrfehler wechselte nicht wie beobachtet aus der abgebauten Partie ins Hauptmenü")
    require(saved["unveraendert"], "Schnellspielstand wurde durch den Uhrfehler verändert")
    return dict(kopfbytes=header_size, optionsbytes=options_size,
                taktischer_abschnitt=tactical_size - 62, uhrabschnitt=62,
                uhrfeld=clock_size, abbauten=12, kartenrueckkehr=False,
                zustand_erhalten=False, hauptmenue=True, erneut_geladen=False)
