"""Weiterleitende Aufrufzähler für private Spieltests mit den erzeugten C-Headern."""

import re
import subprocess

from parity_cache import CACHE, RUST, require
from playtest.backends import complete_exports


FIELD_WRITES = {"ja2_text_native_wide_to_utf16le": 0, "ja2_text_utf16le_to_native_wide": 1}
XML_LANGUAGE = "ja2_text_xml_language"
XML_LOCALE = "ja2_text_xml_locale"
LANGUAGE_TAGS = ("en", "de", "ru", "nl", "pl", "fr", "it", "zh")
XML_LOAD = "ja2_text_xml_load"
LOAD_SCHEMAS = ("absender", "verlauf", "verfuegbar", "aufstieg", "mineralien", "ereignisse", "hinweise",
                "archiv", "stimmen", "mails", "truppnamen", "briefings", "versand")
XML_TABLE = "ja2_text_xml_table_event"
XML_PAIR = "ja2_text_xml_pair_event"
XML_MAP = "ja2_text_xml_map_event"
XML_LIST = "ja2_text_xml_list_event"
XML_RECORD = "ja2_text_xml_record_event"
XML_FIELDS = {XML_TABLE: ("absender", "verlauf", "abgelehnt"),
              XML_MAP: ("briefings", "versandziele", "briefing_sprache", "versand_sprache"),
              XML_LIST: ("mails", "betreffe", "zeilen", "uebersetzt", "truppnamen"),
              XML_PAIR: ("verfuegbar", "aufstieg", "mineralien", "abgelehnt"),
              XML_RECORD: ("ereignisse", "hinweise", "archiv", "stimmen", "ereignisse_geloescht",
                           "hinweise_geloescht", "ereignis_zu_lang", "hinweis_zu_lang", "unerwartet")}
ACTION_FIELDS = {
    "ja2_save_pool_route": ("ungueltig", "datei", "snapshot"),
    "ja2_save_handoff_step": ("abbruch", "kette", "ipq", "freigabe"),
    "ja2_save_scan": ("liste", "existenz"),
    "ja2_audio_slots": ("platz", "grenze", "ein", "aus"),
    "ja2_audio_emitter": ("anlage", "pause", "kachel", "start", "pruefung", "mischen"),
    "ja2_audio_gain": ("sprache", "effekte", "sprachpegel", "effektpegel"),
    "ja2_audio_space": ("richtung", "position", "stufen", "entfernung"),
    "ja2_audio_catalog": ("ende", "vorher", "vorgabe", "nummeriert"),
    "ja2_audio_music": ("vor_start", "start_ergebnis", "gestoppt", "rueckruf", "pegel", "modus", "modus_fertig",
                        "wahl", "nacht", "versuch", "blende", "schritt", "uebernommen", "ende", "nach_entladen",
                        "bearbeitet", "tempo", "variante"),
    "ja2_audio_control": ("aktiv", "stopp", "lautstaerke", "panorama", "pegel", "standard"),
    "ja2_audio_select": ("alle", "fertig", "zufall", "aktiv"),
    "ja2_audio_history": ("lesen", "entfernen", "speichern"),
    "ja2_audio_cache_change": ("eintrag", "start", "sperren", "entsperren", "setzen", "entfernen",
                               "zufall", "zufallsstopp"),
    "ja2_audio_cache_admit": ("ungueltig", "zu_gross", "cache", "verdraengen", "gesamt", "platz", "aufnehmen"),
    "ja2_audio_cache_rule": ("limit", "schwelle", "spielen", "freigeben", "gesamt"),
    "ja2_audio_decode_frame": ("ungueltig", "neu", "weiter", "wechsel"),
    "ja2_audio_decode_pcm": ("ungueltig", "daten", "leer"),
    "ja2_audio_decode_step": ("beginn", "empfangen", "wandeln", "codecende", "senden", "freigeben", "spuelen",
                              "gespuelt", "lesen", "dateiende", "ueberspringen", "halten", "bereit", "wandelfehler",
                              "ende", "nachlauf", "empfangsfehler", "sendefehler", "stillstand", "spuelfehler",
                              "lesefehler", "paketfehler", "limit", "ungueltig"),
    "ja2_audio_decode_read": ("altfehler", "pufferfehler", "holen", "kopieren", "fertig", "ende",
                              "fehler", "fehler_ende", "ungueltig"),
    "ja2_audio_movie_time": ("beginn", "zeit", "dauer", "zeitfehler", "ruecklauf", "grenze", "bereit", "ungueltig"),
    "ja2_audio_movie_step": ("beginn", "empfangen", "wandeln", "ende", "altfehler", "beendet", "dekodierfehler",
                             "stillstand", "leeren", "leerfehler", "lesen", "dateiende", "lesefehler", "paketfehler",
                             "ueberspringen", "senden", "sendefehler", "limit", "ungueltig"),
    "ja2_audio_media_read": ("lesen", "ungueltig", "ende"),
    "ja2_audio_media_seek": ("setzen", "ungueltig", "groesse"),
    "ja2_platform_bink_slot": ("platz0", "platz1", "platz2", "platz3", "voll"),
    "ja2_platform_bink_read": ("bereit", "fehler", "stillstand"),
    "ja2_platform_bink_poll": ("beginn", "leer", "aktiv", "ton", "vergessen", "tonfehler", "uhr",
                               "warten", "schliessen", "stopp", "zurueck", "rueckfehler", "reset",
                               "lesen_schleife", "start", "bild", "fortschritt", "lesen"),
    "ja2_platform_smk_open": ("beginn", "platz", "lesen", "oeffnen", "zeit", "dekodieren",
                              "aktivieren", "erstes", "uhr", "ton", "erfolg", "voll", "ohne_decoder",
                              "ohne_zeit", "ohne_video", "schliessen", "ende"),
    "ja2_platform_smk_slots": ("abfrage", "start", "abbau", "pruefen", "fortschritt", "bild",
                               "anhalten", "schliessen", "zuruecksetzen", "freigeben", "ende"),
    "ja2_platform_smk_close": ("beginn", "pruefen", "anhalten", "leeren", "decoder", "ende"),
    "ja2_platform_smk_frame": ("beginn", "uhr", "weiter", "ende"),
    "ja2_platform_smk_audio": ("beginn", "info", "aktivieren", "reservieren", "erstes", "weiter",
                               "groesse", "lesen", "fehler", "abschluss", "leeren", "schreiben",
                               "start", "pruefen", "spielen", "ende"),
    "ja2_platform_player_service": ("beginn", "stopp", "smk", "bink", "ende"),
    "ja2_platform_player_state": ("leer", "smk", "bink", "ungueltig"),
    "ja2_platform_player_open": ("beginn", "status", "stopp", "leer", "endung", "pruefe_smk",
                                 "pruefe_bink", "ohne_endung", "smk", "bink", "erst_bink",
                                 "dann_smk", "unbekannt", "erfolg", "abgelehnt"),
    "ja2_platform_splash": ("beginn", "leeren", "hinweis", "warten", "bild", "anzeigen", "ende"),
    "ja2_platform_logo": ("beginn", "primaer", "ersatz", "zeichnen", "fehler", "ende"),
    "ja2_platform_boot": ("leer", "intro", "kopf", "initialisieren", "menue", "pause", "neu"),
    "ja2_platform_intro_frame": ("ende", "eintritt", "eingabe", "aktualisieren", "schlange", "abschluss",
                                 "verlassen", "rueckgabe"),
    "ja2_platform_intro_media": ("eintritt", "aktualisieren", "start", "initialisieren", "erstes",
                                 "erstes_abspielen", "vorbereiten", "status", "naechstes", "weiter",
                                 "fertig", "bild", "oeffnen", "gueltigkeit", "ende"),
    "ja2_platform_intro_event": ("ignorieren", "maus", "verlassen", "stopp", "neu_zeichnen"),
    "ja2_platform_menu_toggle": ("leer", "anlegen", "entfernen"),
    "ja2_platform_menu_geometry": ("neu", "netz", "laden", "optionen", "abspann", "ende"),
    "ja2_platform_menu_pictures": ("normal", "demo"),
    "ja2_platform_menu_frame": ("ende", "warten", "takt", "schatten", "schwarz", "musik", "splash",
                                "cursor", "eintritt", "zeichnen", "knoepfe", "tasten", "auswahl",
                                "verlassen", "bereit", "rueckgabe"),
    "ja2_platform_menu_key": ("neu", "netz", "laden", "optionen", "abspann", "ende", "intro", "ignoriert"),
    "ja2_platform_menu_button": ("still", "los", "druck", "beide", "einmal", "zweimal"),
    "ja2_platform_menu_choice": ("stopp", "vertagt", "neu_plaetze", "lade_plaetze", "beitreten",
                                 "neu_reset", "lade_reset", "neu_start", "netz_start", "alt",
                                 "einstellungen", "spielstand", "optionen", "abspann", "ende"),
    "ja2_platform_menu_style": ("ende", "strategie", "bewegung", "gesichter", "optionen", "freigabe",
                                "punkte", "extern", "merkmale", "eigenschaften", "praezision", "sprueche",
                                "heli", "moral", "ruf", "kreaturen", "rebellen", "erweiterung", "sicht",
                                "neustart"),
    "ja2_platform_panel_paint": ("stopp", "hell", "dunkel", "mitte", "hintergrund", "titel",
                                 "wiederherstellen", "meldung", "hinweis", "fuellen", "rand", "innen",
                                 "innenfuellung", "bereich", "warteschlange", "ende", "ausgabe"),
    "ja2_platform_progress_poll": ("warten", "musik"),
    "ja2_platform_progress_delay": ("sofort", "pause"),
    "ja2_platform_loading_render": ("ende", "datei", "anlegen", "reparatur", "fehlt", "bild", "freigabe", "ausgabe"),
    "ja2_platform_loading_rect": ("voll", "hoehe", "breit"),
    "ja2_platform_loading_id": ("fertig", "start", "nochmal", "a9", "terrain", "zufall", "gelandefehler", "tiefenfehler"),
    "ja2_platform_loading_source": ("fest", "heli", "lua", "xml"),
    "ja2_platform_loading_field": ("leer", "tag", "alternativ", "nacht"),
    "ja2_platform_loading_candidate": ("png", "sti"),
    "ja2_platform_fade_request": ("leer", "ein", "aus"),
    "ja2_platform_fade_callback": ("leer", "aufgerufen", "ohne_ein", "ohne_aus"),
    "ja2_platform_fade_setup": ("aus", "ein"),
    "ja2_platform_fade_due": ("warten", "bereit"),
    "ja2_platform_fade_step": ("weiter", "fertig", "schwarz"),
    "ja2_platform_fade_shade": ("wiederholt", "bild", "ende", "schatten"),
    "ja2_platform_screen": ("Dispatch", "Pending", "EndMap", "ExitLaptop", "KeepBefore", "NotifyBefore",
                            "KeepAfter", "NotifyAfter", "KeepHelp", "ResetHelp", "KeepRain", "StopRain",
                            "KeepSteady", "StartSteady", "StopSteadyAndFire", "StopFire"),
    "ja2_platform_main": ("Invalid", "Usage", "Validate", "Confirm", "Setup", "Splash",
                          "Activate", "Frame", "Finish", "Shutdown", "Restore", "Done"),
    "ja2_platform_step": (
        "Done", "Boot", "CheckArguments", "FailArguments", "Validate",
        "Configure", "Debug", "Memory", "File", "Objects",
        "Video", "Input", "Vfs", "SaveDirectory", "MultiSaveDirectory",
        "CheckStructure", "LoadStructure", "CheckXml", "CheckExport", "Export",
        "Import", "Splash", "Clock", "Fonts", "CheckNoSound",
        "DisableSound", "Sound", "Music", "GameClock", "AttachFrame",
        "Game", "Stop", "CheckShuttingDown", "MarkStopped", "ClearTimers",
        "DetachFrame", "CheckGameClock", "StopGameClock", "CheckStreams", "ServiceStreams",
        "CheckGame", "StopGame", "CheckAttempt", "CloseLua", "StopButtons",
        "StopMouse", "CheckSound", "StopSound", "CheckMusic", "StopMusic",
        "CheckFonts", "StopFonts", "CheckClock", "StopClock", "CheckInput",
        "StopInput", "CheckVideo", "StopVideo", "StopSurfaces", "CheckObjects",
        "StopObjects", "CheckFile", "StopFile", "CheckVfs", "FlushLog",
        "StopVfs", "ClearAllocator", "CheckMemory", "StopMemory", "CheckDebug",
        "StopDebug", "Create", "CheckClockExists", "CreateClock", "CreateFrame"),
    "ja2_ini_mount": ("ungueltig", "datei", "liste", "profil", "schreibprofil", "leseprofil", "ort",
                      "standardprofil", "einbinden", "exklusiv", "ohne_dateien", "lesefehler",
                      "ohne_profile", "doppelt", "ohne_orte", "einbindefehler"),
    "ja2_ini_command": ("ungueltig", "hilfe", "pruefung", "profil", "temp", "einstellungen",
                        "daten", "stumm", "fenster", "randlos", "zuweisung", "unbekannt"),
    XML_LANGUAGE: (*LANGUAGE_TAGS, "unbekannt"),
    XML_LOCALE: LANGUAGE_TAGS,
    XML_LOAD: (*LOAD_SCHEMAS, "fehlt", "kein_parser", "offen", "groesse", "kein_speicher", "puffer",
               "lesefehler", "gelesen", "abschluss", "abbruch", "geschlossen", "vorbereitet",
               "syntaxfehler", "geparst", "gemeldet", "freigegeben", "abgelehnt", "fertig"),
    "ja2_blt_video_refresh": ("start", "erzwingen", "sperren", "plan", "beginn", "erneut", "kopieren",
                              "verschieben", "erster", "zweiter", "abschluss", "primaer", "ausgabe"),
    "ja2_blt_video_transfer": ("bereiche", "vollbild", "streifen", "ausgabe"),
    "ja2_blt_scroll_flow": ("start", "ende", "ziel", "folgen", "verwerfen", "tempo", "randzeit", "randreset",
                            "pruefen", "schrittzeit", "schrittreset", "vormerken", "bewegen", "vollbild",
                            "abbrechen", "anhalten", "abschliessen", "ungueltig"),
    "ja2_blt_scroll_directions": ("pruefen", "bewegen"),
    "ja2_blt_scroll_grid": ("feld", "zelle", "mitte"),
    "ja2_blt_scroll_distance": ("bereich", "luftlinie", "quadrat", "maximum", "summe"),
    "ja2_blt_scroll_turn": ("acht", "zweiunddreissig"),
    "ja2_blt_scroll_sample": ("bild", "maus", "ausserhalb"),
    "ja2_blt_scroll_map": ("neu", "treffer"),
    "ja2_blt_scroll_dialog": ("weiter", "abbruch"),
    "ja2_blt_scroll_limits": ("ohne", "einmal", "zweimal", "dreimal", "viermal"),
    "ja2_input_confine": ("setzen", "wiederherstellen", "freigeben", "abfragen"),
    "ja2_input_window": ("start", "position", "auslesen", "versetzen"),
    "ja2_input_project": ("frei", "begrenzt", "ecken"),
    "ja2_input_logical": ("punkt", "rechteck"),
    "ja2_input_gui_resource": ("rahmen_laden", "symbol_laden", "rahmen_freigeben", "symbol_freigeben"),
    "ja2_input_gui_bind_icon": ("abgelehnt", "entfernt", "intern", "extern", "index_zu_gross"),
    "ja2_input_gui_style": ("initial", "text", "entfernt", "gesperrt", "breite", "schrift", "mehrfarbig",
                            "normal", "gedrueckt", "hervorgehoben", "ausrichtung", "position", "versatz",
                            "rahmentext", "bildtext"),
    "ja2_input_gui_create": ("rahmen", "bild", "bildtext", "hotspot"),
    "ja2_input_gui_draw": ("abbruch", "hotspot", "bild", "rahmen", "nicht_sichtbar", "ressource"),
    "ja2_input_gui_forced": ("aus", "ein"),
    "ja2_input_gui_ink": ("basis", "vordergrund", "schatten", "beide", "rgb", "rgb_vordergrund"),
    "ja2_input_gui_wrap": ("ungueltig", "messen", "weiter", "ausgabe"),
    "ja2_input_gui_flow": ("ende", "ton", "verlassen", "bewegung", "druck", "klick",
                           "klicktonpruefung", "abschluss", "ungueltig"),
    "ja2_input_gui_release": ("ohne", "innen", "aussen"),
    "ja2_input_gui_sweep": ("uebersprungen", "fertig", "geschlossen", "wartet", "ungueltig"),
    "ja2_input_gui_vacancy": ("abgelehnt", "frei"),
    "ja2_input_gui_picture_add": ("abgelehnt", "besitz", "alias", "geliehen"),
    "ja2_input_gui_picture_drop": ("behalten", "vormerken", "loesen", "uebertragen", "loeschen"),
    "ja2_input_gui_picture_swap": ("abgelehnt", "angenommen", "freigabe"),
    "ja2_input_gui_overlay": ("ohne", "schraffur", "schatten"),
    "ja2_input_gui_pixels": ("fuellung", "schraffur", "schatten"),
    "ja2_input_gui_control": ("aktivieren", "sperren", "verstecken", "anzeigen", "entfernen"),
    "ja2_input_gui_paint": ("markieren", "loeschen", "verhindern", "pruefen", "gezeichnet"),
    "ja2_input_gui_place": ("abgelehnt", "gueltig"),
    "ja2_input_register": ("abgelehnt", "vergeben"),
    "ja2_input_mutate": ("aktivieren", "sperren", "hilfe", "prioritaet", "position", "verschieben"),
    "ja2_input_pick": ("ohne", "ziel", "stopp", "cursor"),
    "ja2_input_notice": ("ohne", "verlassen", "betreten", "bewegung"),
    "ja2_input_cursor": ("unveraendert", "gesetzt", "sofort"),
    "ja2_input_help": ("loeschen", "reset", "verzoegerung", "aktivieren", "abschalten", "init"),
    "ja2_input_help_frame": ("ohne", "timer", "zeichnen"),
    "ja2_input_region": ("gesperrt", "erlaubt"),
    "ja2_input_region_button": ("ohne", "gesetzt", "geloest"),
    "ja2_input_focus": ("pruefen", "trennen", "schliessen", "verlust", "erhalten", "sichtbar", "verdeckt", "abschalten"),
    "ja2_input_queue": ("einreihen", "entnehmen", "filtern", "vorschau", "maus", "leeren", "leer", "platz"),
    "ja2_file_query": ("direkt", "seek", "position", "groesse", "ende", "zeile"),
    "ja2_file_query_result": ("position", "groesse", "ende", "zeile"),
    "ja2_file_find": ("behalten", "oeffnen", "weiter", "kopieren", "abbruch"),
    "ja2_file_sound_search": ("stopp", "pruefen", "treffer", "ersatz"),
}
LIGHTING = "ja2_palette_rgb565_lighting_block"


def status_test(name):
    if name == "ja2_palette_world_face":
        return "!context || !read || observed > 1"
    if name == "ja2_palette_world_line":
        return "!context || !read || mode > 4 || observed > (mode == 4 ? 2 : 1)"
    if name == "ja2_palette_light_create":
        return ("!host.context || !host.flags || !host.initialize || !host.probe || !host.load "
                "|| has_name != 1 || observed.status || observed.answer < 0 || observed.answer >= 4096 "
                "|| observed.answer != observed.slot || observed.flags_or != 1 || observed.template_index < 0 "
                "|| observed.template_index >= 32 || observed.reserved[0] || observed.reserved[1] "
                "|| observed.reserved[2]")
    if name == "ja2_palette_light_template":
        return ("!host.context || !host.open || !host.read || !host.close || !host.copy_name "
                "|| !host.nodes || !host.project || !host.finish || name_valid != 1 || observed < 0 "
                "|| observed >= 32 || (occupied & (1u << observed)) "
                "|| (occupied & ((1u << observed) - 1)) != (1u << observed) - 1")
    if name == "ja2_palette_world_ray":
        return ("observed != 0 || !host.word || !host.node || !host.context || !host.read || !host.paint || host.trace "
                "|| input.template_index < 0 || input.template_index >= 32 || input.sprite >= 4096 "
                "|| input.erase > 1 || input.reserved[0] || input.reserved[1] || input.reserved[2]")
    if name == "ja2_palette_light_pass":
        return "!light_pass_check::valid(input, observed)"
    if name == "ja2_palette_light_sprite":
        return "!light_sprite_check::valid(input, observed)"
    if name == "ja2_palette_base_light":
        return "!base_light_check::base(op, ambient, amount, observed)"
    if name == "ja2_palette_shadows":
        return "observed != (ambient < 8)"
    if name == "ja2_palette_true_light":
        return "!base_light_check::level(natural, sum, fake, bonus, observed)"
    if name == "ja2_palette_light_bounds":
        return "!base_light_check::bounds(x, y, cols, rows, improved, observed)"
    if name == "ja2_palette_natural_tile":
        return ("observed != 0 || !context || !step || reset > 1 || "
                "(reset ? amount != 0 : (amount < 1 || amount > 15))")
    if name == "ja2_palette_light_colors":
        return ("count < 1 || count > 2 || (old | first | second) >> 24 || observed.count != count || "
                "observed.reload != (old != first) || observed.active[0] != first || "
                "observed.reserved[0] || observed.reserved[1] || "
                "((observed.active[1] | observed.active[2]) >> 24) || "
                "(count == 1 && (second || observed.active[1] || observed.active[2]))")
    if name == "ja2_palette_lit_palette":
        return ("[&] { if (light >> 24) return true; for (unsigned i = 0; i < 256; ++i) { "
                "if ((colors.values[i] | observed.values[i]) >> 24) return true; "
                "for (unsigned shift = 0; shift < 24; shift += 8) { "
                "const auto sum = ((colors.values[i] >> shift) & 255) + ((light >> shift) & 255); "
                "if (((observed.values[i] >> shift) & 255) != (sum > 255 ? 255 : sum)) return true; "
                "} } return false; }()")
    if name == "ja2_palette_object_palette":
        return ("kind > 1 || input.shared > 1 || input.base > 49 || !observed.finish || "
                "observed.finish > 3 || observed.count > 48")
    if name == "ja2_palette_shade_surfaces":
        return "!context || !step || kind > 1 || !capacity || observed != 1"
    if name == "ja2_palette_rgb_distribution":
        return ("[&] { const unsigned old[] = {previous.red, previous.green, previous.blue}; "
                "const unsigned now[] = {current.red, current.green, current.blue}; "
                "if (phase <= 1) { if (status > 1 || old[0] || old[1] || old[2] || now[0] || "
                "now[1] || now[2]) return true; "
                "return observed != (phase ? (status ? 3 : 2) : (status ? 1 : 3)); } "
                "if (phase != 2 || status > 7) return true; "
                "for (unsigned i = 0; i < 3; ++i) if (!(status & (1u << i)) && old[i]) return true; "
                "for (unsigned i = 0; i < 3; ++i) { if (!(status & (1u << i))) return observed != 5; "
                "if (old[i] != now[i]) return observed != 3; } return observed != 4; }()")
    if name == "ja2_palette_shade_path":
        return ("[&] { unsigned n = 0, dot = 32; "
                "while (n < 32 && name.bytes[n]) { if (dot == 32 && name.bytes[n] == 46) dot = n; ++n; } "
                "if (n == 32) return true; "
                "for (unsigned i = n + 1; i < 32; ++i) if (name.bytes[i]) return true; "
                "for (unsigned i = 0; i < 48; ++i) { unsigned expected = 0; "
                "if (dot != 32) { if (i < 11) expected = \"ShadeTables\"[i]; "
                "else if (i == 11) expected = 92; else if (i <= dot + 12) expected = name.bytes[i - 12]; "
                "else if (i < dot + 16) expected = \"sha\"[i - dot - 13]; } "
                "if (observed.bytes[i] != expected) return true; } return false; }()")
    if name == "ja2_palette_shade_cache":
        return ("kind > 1 || previous > 6 || slot >= 16 || status > 1 || "
                "(!previous && status) || (previous != 3 && count) || "
                "(previous != 3 && previous != 4 && slot) || (previous == 4 && status) || "
                "!observed.action || observed.action > 11 || "
                "((observed.action == 3 || observed.action == 4) "
                "? observed.slot >= 16 || observed.bytes != 512 : observed.slot || observed.bytes)")
    if name == "ja2_palette_shade_step":
        return ("[&] { const unsigned a = observed.action; "
                "if (kind > 3 || previous > 9 || !a || a > 10) return true; "
                "const bool bank = a == 2 || a == 6 || a == 7 || a == 8; "
                "if (observed.current != (a == 9 ? 4 : 255) || "
                "observed.glow != (a == 9 && kind == 0 ? 0 : 255) || "
                "observed.bank != (a == 6 ? 1 : a == 7 ? 2 : 0)) return true; "
                "for (unsigned i = 0; i < 16; ++i) { const auto& e = observed.entries[i]; "
                "if (e.slot != (bank ? 16 * observed.bank + i : 0) || "
                "e.level != (bank ? i : 0) || e.mono != (bank && !i)) return true; "
                "} return false; }()")
    if name == "ja2_palette_wall_pass":
        return ("observed != 0 || !context || !read || input.mode > 2 || "
                "input.reserved[0] || input.reserved[1] || input.reserved[2]")
    if name == "ja2_palette_light_transfer":
        return "observed != 0 || !context || !step || mode > 7"
    if name == XML_LANGUAGE:
        return "!language_calls::valid(input, observed)"
    if name == XML_LOCALE:
        return "!language_calls::valid(tag, observed)"
    if name in ("ja2_text_xml_faces", "ja2_text_xml_archive"):
        return "!xml_post_calls::valid(input, observed)"
    if name == XML_LOAD:
        return "!xml_load_calls::valid(schema, localized, phase, status, size, observed)"
    if name == "ja2_blt_scroll_bounds":
        return "!grid_calls::bounds(old, proposed, cols, rows, observed)"
    if name == "ja2_blt_scroll_step":
        return "!grid_calls::step(old, increment, cols, rows, observed)"
    if name == "ja2_blt_scroll_index":
        return "!grid_calls::index(direction, observed)"
    if name == "ja2_blt_scroll_grid":
        return "!grid_calls::grid(position, cols, kind, shared, observed)"
    if name == "ja2_blt_scroll_distance":
        return "!grid_calls::distance(origin, dest, cols, rows, kind, observed)"
    if name == "ja2_blt_scroll_turn":
        return "!grid_calls::turn(origin, dest, extended, observed)"
    if name == "ja2_blt_scroll_turns":
        return "!grid_calls::turns(origin, dest, observed)"
    if name == "ja2_blt_scroll_sample":
        return "!iso_calls::sample(view, screen, mode, aliases, observed)"
    if name == "ja2_blt_scroll_map":
        return "!iso_calls::map(view, screen, inside, frame, old, cached, refresh, observed)"
    if name == "ja2_blt_scroll_relative":
        return "!iso_calls::relative(cell, start, end, center, overlap, observed)"
    if name == "ja2_blt_scroll_absolute":
        return "!iso_calls::absolute(x, y, world, offset, origin, overlap, observed)"
    if name == "ja2_blt_scroll_inverse":
        return "!iso_calls::inverse(screen, world, offset, origin, observed)"
    if name == "ja2_blt_scroll_geometry":
        return "!camera_calls::geometry(requested, world, offset, start, end, observed)"
    if name == "ja2_blt_scroll_dialog":
        return "!camera_calls::dialog(dialog, tl, br, size, observed)"
    if name == "ja2_blt_scroll_limits":
        return "!camera_calls::limits(frame, angles, origin, opposite, cursor, width, height, force, editor, observed)"
    if name == "ja2_blt_scroll_correct":
        return "!camera_calls::correct(render, start, end, step_x, step_y, observed)"
    if name == "ja2_blt_scroll_commit":
        return "!camera_calls::commit(frame, candidate, origin, observed)"
    if name == "ja2_blt_scroll_flow":
        return "!motion_calls::observe(phase, input, observed)"
    if name == "ja2_blt_scroll_to_screen":
        return "!world_calls::screen(x, y, observed)"
    if name == "ja2_blt_scroll_to_cell":
        return "!world_calls::cell(x, y, observed)"
    if name == "ja2_blt_scroll_flags":
        return "!world_calls::flags(flags, observed)"
    if name == "ja2_blt_scroll_queue":
        return "!world_calls::queue(pending, direction, step_x, step_y, observed)"
    if name == "ja2_blt_scroll_directions":
        return "!world.matches(observed)"
    if name == "ja2_blt_video_refresh":
        return "!refresh_calls::transition(phase, flags, success, strips, observed)"
    if name == "ja2_blt_video_transfer":
        return "!transfer.matches(observed) || !refresh_calls::transfer(kind, scrolling)"
    if name == "ja2_input_confine":
        return "!confine.matches(observed)"
    if name == "ja2_input_window":
        return "!coords_calls::window(kind, info, active, terminal, x, y, observed)"
    if name == "ja2_input_project":
        return "!coords_calls::project(kind, rect, x, y, observed)"
    if name == "ja2_input_logical":
        return "!coords_calls::logical(kind, left, top, right, bottom, observed)"
    if name == "ja2_input_gui_resource":
        return "!parts.matches(observed)"
    if name == "ja2_input_gui_bind_icon":
        return "!parts_calls::icon(kind, flags, icon, frame, x, y, observed)"
    if name == "ja2_input_gui_style":
        return "!style_calls::matches(state, edit, observed)"
    if name == "ja2_input_gui_create":
        return "!style_calls::created(kind, image, flags, font, width, height, observed)"
    if name == "ja2_input_gui_draw":
        return "!canvas.matches(observed)"
    if name == "ja2_input_gui_forced":
        return "!canvas_calls::forced(flags, held, pressed, observed)"
    if name == "ja2_input_gui_ink":
        return "!caption_calls::ink(flags, hover, colors, observed)"
    if name == "ja2_input_gui_wrap":
        return "!caption_calls::wrap(state, remaining, code, limit, measured, advance, observed)"
    if name == "ja2_input_gui_flow":
        return ("!flow_calls::same(flow_calls::expected(phase, flags, reason, sound, anchored, click, "
                "moving, stop, invoke), observed)")
    if name == "ja2_input_gui_release":
        return "!flow_calls::same(flow_calls::released(flags, live, anchored, area, x, y), observed)"
    if name == "ja2_input_gui_vacancy":
        return "!sweep_calls::vacancy(occupied, count, initialized, closing, generation, observed)"
    if name == "ja2_input_gui_sweep":
        return "!sweep.matches(observed)"
    if name == "ja2_input_gui_picture_add":
        return "!pictures_calls::add(ledger, occupied, frames, count, kind, context, read, observed)"
    if name == "ja2_input_gui_picture_drop":
        return "!pictures_calls::drop(ledger, image, related, clients, read, observed)"
    if name == "ja2_input_gui_picture_swap":
        return "!pictures_calls::swap(flags, old, image, valid, observed)"
    if name == "ja2_input_gui_overlay":
        return "!decor_calls::overlay(area, outer, width, height, flags, style, text, gray, observed)"
    if name == "ja2_input_gui_tiles":
        return "!pieces.matches(observed)"
    if name == "ja2_input_gui_pixels":
        return "!before.matches(observed)"
    if name == "ja2_input_gui_control":
        return "!control_calls::control(state, hidden, anchored, previous, anchor_on, op, observed)"
    if name == "ja2_input_gui_paint":
        return "!control_calls::paint(flags, previous, op, observed)"
    if name == "ja2_input_gui_place":
        return "!control_calls::place(x, y, width, height, priority, kind, movement, click, observed)"
    if name == "ja2_input_register":
        return "!registry_calls::registration(next_id, priority, cursor, movement, button, count, read, observed)"
    if name == "ja2_input_mutate":
        return "!registry_calls::mutation(area, flags, priority, op, requested, current, observed)"
    if name == "ja2_input_pick":
        return "!pick_calls::search(start, count, x, y, mode, read, observed)"
    if name == "ja2_input_notice":
        return "!pick_calls::notice(flags, phase, trigger, observed)"
    if name == "ja2_input_cursor":
        return "!pick_calls::cursor(flags, previous, requested, observed)"
    if name == "ja2_input_help":
        return "!help_calls::control(op, delay, show, requested, observed)"
    if name == "ja2_input_help_frame":
        return "!help_calls::frame(now, previous, flags, timer, buttons, show, highlights, text, observed)"
    if name == "ja2_input_region":
        return "!region_calls::plan(pointer, target, action, observed)"
    if name == "ja2_input_region_button":
        return "!region_calls::button(plan, enabled, button_flag, callback, observed)"
    if name == "ja2_input_barrier":
        return "!barrier_calls::check(clip, area, observed)"
    if name == "ja2_input_focus":
        return "!focus_calls::check(state, op, observed)"
    if name == "ja2_input_generation":
        return "observed != previous + uint64_t(previous != UINT64_MAX)"
    if name == "ja2_input_key":
        return "!before.matches(state, keys, scan, num, down, observed)"
    if name == "ja2_input_bound":
        return "!key_calls::bound(state, code, buttons, observed)"
    if name == "ja2_input_queue":
        return "!input_calls::queue(ring, incoming, mask, operation, observed)"
    if name == "ja2_input_queue_pending":
        return "!input_calls::pending(ring, observed)"
    if name == "ja2_laptop_first_arrival":
        return "observed != (start + delay) / 60u"
    if name == "ja2_laptop_contract_days":
        return "extra > 1 || observed != uint32_t(length) + extra"
    if name == "ja2_laptop_contract_end":
        return "uint32_t(observed) != midnight + hour * 60u"
    if name == "ja2_laptop_employment":
        return ("observed.reserved || observed.apply != (length == 1 || length == 7 || length == 14) || "
                "observed.clock != (length == 1 || length == 7) || "
                "observed.sign != (length == 14 ? end : 0) || "
                "observed.kind != (length == 14 ? 2 : length == 7 ? 1 : 0)")
    if name == "ja2_laptop_due_hour":
        return ("observed != (network ? uint32_t(start + delay - 86400u) / 3600u : "
                "(arrival - arrival / 1440u * 1440u) / 60u)")
    if name == "ja2_laptop_due_day":
        return "observed != (end / 1440 <= int32_t(day))"
    if name == "ja2_laptop_due_check":
        return "observed != (soon ? current >= (hour > 2 ? hour - 2 : 0) : current == hour)"
    if name == "ja2_laptop_contract":
        return ("observed.days != (duration == 0 ? 1 : duration == 1 ? 7 : duration == 2 ? 14 : 0) || "
                "observed.kind != (duration <= 2 ? duration : 0) || observed.funded != (balance >= amount)")
    if name == "ja2_laptop_arrival":
        return ("observed.tomorrow != (hour > 13) || observed.reserved || "
                "observed.offset != (hour > 13 || hour < 2 ? 450 : hour < 8 ? 810 : 1170)")
    if name == "ja2_laptop_outcome":
        return "observed != (code == -1 ? 1 : code ? 2 : 0)"
    if name == "ja2_laptop_booking":
        return ("uint32_t(observed.fee) != uint32_t(deposit) - uint32_t(amount) || "
                "observed.deposit != -int(deposit) || observed.separate != (medical != 0) || "
                "observed.reserved[0] || observed.reserved[1] || observed.reserved[2]")
    if name == "ja2_laptop_price":
        return ("[&] { uint32_t amount = price.duration == 0 ? uint32_t(int32_t(price.daily)) : "
                "price.duration == 1 ? price.weekly : price.duration == 2 ? price.biweekly : 0; "
                "if (price.medical && !price.client) amount += price.deposit; if (price.buy) amount += price.extra; "
                "return price.reserved || uint32_t(observed) != amount; }()")
    if name == "ja2_laptop_lights":
        return ("[&] { uint32_t mask = 0; for (unsigned i = 0; i < 5; ++i) { "
                "const unsigned row = i < 3 ? i : i-3; const bool selected = row == (i < 3 ? duration : buy); "
                "if (selected) mask |= 1u << i; const bool down = selected && (i < 3 ? press_duration : press_buy); "
                "if (observed.y[i] != uint16_t(top + 23*row) + (down ? 8u : 7u)) return true; } "
                "return observed.green != mask || observed.x[0] != uint16_t(left + 105) || "
                "observed.x[1] != uint16_t(right + 105); }()")
    if name == "ja2_laptop_terms":
        return ("[&] { const bool enabled = flags & 1; const bool up = enabled && (reason & 8); "
                "return observed.down != (enabled && (reason & 4)) || observed.up != up || "
                "observed.lost != (enabled && (reason & 64)) || observed.clock != (up ? choice ? 2 : 1 : 0); }()")
    if name == "ja2_laptop_consent":
        return ("[&] { int h = state.hostile, b = state.buddy; "
                "auto mismatch = [&](int a, int x = 0, int y = 0, int d = 0) { "
                "return observed.action != a || observed.hostile != x || observed.buddy != y || observed.detail != d; }; "
                "switch (state.action) { "
                "case 0: if (data.hangover) return mismatch(9,0,0,1); break; "
                "case 1: if (!reply) return mismatch(2,h,0,state.detail); ++h; break; "
                "case 2: if (reply) break; ++h; break; "
                "case 3: if (reply) return mismatch(4,h,b,state.detail); ++b; break; "
                "case 4: if (!reply) return mismatch(8,0,0,h == 255 ? 0 : 2+b); ++b; break; "
                "case 5: return mismatch(reply ? 8 : 6); "
                "case 6: return reply ? mismatch(9,0,0,19) : mismatch(7); "
                "case 7: return reply ? mismatch(9,0,0,20) : mismatch(8); "
                "case 10: h = 255; break; default: return true; } "
                "if (state.action <= 2 && !(state.action == 2 && reply)) { "
                "for (; h < 6; ++h) if (data.hated[h] != 255 && (h < 5 || data.hate_count <= 0)) "
                "return mismatch(1,h,0,data.hated[h]); return mismatch(5); } "
                "for (; b < 6; ++b) if (data.buddies[b] != 255 && (b < 5 || data.like_count <= 0)) "
                "return mismatch(3,h,b,data.buddies[b]); "
                "if (h == 255) return mismatch(9); if (h == 5) return mismatch(9,0,0,13); "
                "if (h >= 5) return true; return data.tolerance[h] < 24 ? mismatch(9,0,0,8+h) : mismatch(8,0,0,14+h); }()")
    if name == "ja2_laptop_availability":
        return ("[&] { const bool absent = status > 0 || status == -1 || status == -4; "
                "const bool eligible = !day && !absent && (status > -5 || status < -8); "
                "return observed.dead != (status == -5) || observed.hireable != eligible || "
                "observed.call != (status == -3 ? 6 : absent ? 5 : 0) || "
                "observed.reset != (status == -3 || status == -2 ? 0 : status); }()")
    if name == "ja2_laptop_attitude":
        return ("[&] { const auto elapsed = now - last; "
                "const bool due = (level <= 1 && elapsed > 3000) || elapsed > 10000; "
                "return observed.due != due || observed.action != (due && (level < 5 || level == 6) ? level : 0) || "
                "observed.level != uint8_t(level + (due && level != 5 && level != 6)) || "
                "observed.hang != (due && (level == 4 || level == 6)); }()")
    if name == "ja2_laptop_annoyed":
        return "observed != (status == 0 ? -2 : status == -2 ? -3 : status)"
    if name == "ja2_laptop_expiry":
        return "observed != jitter + (minutes + 360u)"
    if name == "ja2_laptop_noise_tick":
        return "observed != (now - last > 2500)"
    if name == "ja2_laptop_noise_sample":
        return ("observed != (value < 15 ? 1 : value < 25 ? 2 : value < 35 ? 4 : "
                "value < 40 ? 5 : value < 80 ? 7 : value < 100 ? 6 : 0)")
    if name == "ja2_laptop_noise_frame":
        return ("[&] { const bool step = now - last > 100; const int end = int(limit) - 1; "
                "int n = kind ? int(count) : int(int8_t(count)); "
                "if (step && kind == 0) n = int8_t(forward ? (n > end ? 0 : n + 1) : (n <= 0 ? end : n - 1)); "
                "if (step && kind != 0) n = n >= end ? 0 : n + 1; "
                "if (kind != 2 && n >= limit) n = kind ? int(uint8_t(end)) : int(int8_t(end)); "
                "const bool done = n == (!kind && !forward ? 0 : end); "
                "const int next = done ? (!kind && forward ? 4 : kind == 1 && mode == 4 ? 7 : 0) : "
                "(kind == 2 ? 5 : int(mode)); "
                "return kind > 2 || observed.frame != uint16_t(n) || observed.next != next || "
                "observed.count != (done ? 0 : uint8_t(n)) || observed.last != (step ? now : last); }()")
    if name == "ja2_laptop_video_title":
        return ("[&] { const int n = init ? (forward ? 1 : 17) : count; "
                "const auto step = uint8_t(n + (forward ? 1 : -1)); "
                "return observed.count != step || observed.done != (step == (forward ? 17 : 0)) || "
                "observed.save != (forward ? n > 1 : n < 17) || observed.restore != (forward ? n > 2 : n < 16) || "
                "observed.left != offset_x + uint16_t(int(331 - (206 / 18.f) * n)) || "
                "observed.right != offset_x + uint16_t(int(405 + (85 / 18.f) * n)) || "
                "observed.top != offset_y + uint16_t(int(401 - (305 / 18.f) * n)) || observed.bottom != observed.top + 21; }()")
    if name == "ja2_laptop_video_frame":
        return ("[&] { const bool done = state.count >= (snow ? 12 : limit); "
                "const bool tick = !done && now - state.last > 30; "
                "return observed.done != done || observed.last != (tick ? now : state.last) || "
                "observed.frame != (!done && snow ? state.count % 6 : 0) || "
                "observed.count != (done ? 0 : state.count + tick) || observed.reserved; }()")
    if name == "ja2_laptop_video_speech":
        return ("[&] { const bool add = request.new_quote; const bool defer = add && request.hang; "
                "const bool fire = !add && !request.reset && state.waiting && now - state.last > state.delay; "
                "return observed.action != (defer ? 1 : fire ? 2 : 0) || "
                "observed.last != (add ? now : state.last) || observed.profile != (add ? request.profile : state.profile) || "
                "observed.quote != (add ? request.quote : state.quote) || observed.delay != (add ? request.delay : state.delay) || "
                "observed.waiting != (add ? 1 : request.reset ? 0 : state.waiting) || "
                "observed.after != (defer ? 1 : state.after); }()")
    if name == "ja2_laptop_member_move":
        return ("[&] { const int last = int(count) - 1; const int step = ten ? 10 : 1; int expected; "
                "if (forward) expected = index >= last ? 0 : control || index + step > last ? last : index + step; "
                "else expected = !index ? last : control || index < step ? 0 : index - step; "
                "return observed != uint8_t(expected); }()")
    if name == "ja2_laptop_member_color":
        return "observed != (value >= 80 ? 2 : value >= 20 ? 1 : 0)"
    if name == "ja2_laptop_member_contact":
        return ("[&] { const bool dismiss = popup != 2 && (source == 2 || (source == 1 && !dead)); "
                "const bool call = (!source && !dead) || (dismiss && !video); "
                "const bool leave = source == 3 && popup != 2; "
                "return observed.video != (call ? 1 : leave && video ? 7 : video) || "
                "observed.first != (call ? 1 : first) || observed.dismiss != dismiss || "
                "observed.back != (leave && !video); }()")
    if name == "ja2_laptop_aim_key":
        return ("[&] { int target = 0, next = start, action = 3; "
                "if (page == 11) { if (key == 'h') target = 18; if (key == 'l') target = 19; "
                "if (key == 'p') target = 17; if (key == 'm' || key == 'e' || key == 13) { "
                "if (first) action = 0; else target = 14; } } "
                "else if (page == 14) { if (key == 8 || key == 'q') target = 11; "
                "if (key == 'a') target = 16; if (key == 'f') target = 12; "
                "if (key == 'e' || key == 'm' || key == 13) target = 13; } "
                "else if (page == 13) { if (key == 8 || key == 'q') target = 14; "
                "if (key == 'e' || key == 13) target = 12; "
                "if (key == 250 || key == 'a' || key == 251 || key == 'd') { action = count > 40 ? 2 : 0; "
                "if (count > 40) { if (key == 250 || key == 'a') next = start == 40 ? 0 : !start && count > 80 ? 80 : 40; "
                "else next = !start ? 40 : start == 40 && count > 80 ? 80 : 0; } } } "
                "return observed.action != (target ? 1 : action) || observed.mode != target || "
                "observed.start != next || observed.reserved; }()")
    if name == "ja2_laptop_page":
        return "observed != (!start ? 40 : start == 40 && count > 80 ? 80 : 0)"
    if name == "ja2_laptop_page_label":
        return "observed >= 6 || observed != ((count > 80 ? 2 : count > 40 ? 0 : 5) + start / 40)"
    if name == "ja2_laptop_face":
        return ("[&] { const int mode = reason & 1 ? 0 : has_face && (reason & 8) ? 12 : (reason & 32) ? 14 : 0; "
                "return observed.action != !!mode || observed.mode != mode || observed.reserved || "
                "observed.start != (mode == 12 ? uint8_t(start + slot) : start); }()")
    if name == "ja2_laptop_sort_init":
        return ("observed.sort != 12 || observed.old_sort != 12 || observed.order != 14 || observed.old_order != 14 "
                "|| observed.draw || observed.on || observed.off || observed.reserved")
    if name == "ja2_laptop_select":
        return ("[&] { const bool field = choice < 13; const bool change = !(reason & 1) && (reason & 8) "
                "&& choice < 15 && choice != (field ? state.sort : state.order); "
                "return observed.draw != change || observed.on != (change ? choice : 0) || "
                "observed.off != (change ? (field ? state.old_sort : state.old_order) : 0) || "
                "observed.sort != (change && field ? choice : state.sort) || "
                "observed.old_sort != (change && field ? choice : state.old_sort) || "
                "observed.order != (change && !field ? choice : state.order) || "
                "observed.old_order != (change && !field ? choice : state.old_order) || observed.reserved; }()")
    if name == "ja2_laptop_sort":
        return ("[&] { if (observed.count != input.count) return true; unsigned pos[255]{}; "
                "const auto before = [&](unsigned a, unsigned b) { "
                "for (int k = 0; k < (sort == 12 ? 10 : 1); ++k) { const auto x = keys.rows[a].value[k]; "
                "const auto y = keys.rows[b].value[k]; if (x != y) return order == 13 ? x < y : x > y; "
                "if (!x) break; } return false; }; "
                "for (unsigned i = 0; i < input.count; ++i) { unsigned j = i; "
                "if (sort <= 12 && (order == 13 || order == 14)) while (j && before(i, pos[j-1])) "
                "{ pos[j] = pos[j-1]; --j; } pos[j] = i; } "
                "for (unsigned i = 0; i < 255; ++i) if (observed.ids[i] != input.ids[i < input.count ? pos[i] : i]) "
                "return true; return false; }()")
    if name == "ja2_laptop_title":
        return ("[&] { if (state.init && state.active) return observed.draw || observed.done || "
                "observed.count != state.count || observed.active != state.active; "
                "const int step = state.init ? (state.forward ? 1 : 8) : state.count; "
                "const bool done = step == (state.forward ? 9 : 0); "
                "const auto pos = [step](int a, int b) { return step == 9 ? b : "
                "int(int16_t(int(a + (b - a) / 9.0f * step))); }; "
                "return observed.draw != 1 || observed.done != done || observed.reserved || "
                "observed.active != (done ? 0 : state.init ? 1 : state.active) || "
                "observed.count != (done ? step : step + (state.forward ? 1 : -1)) || "
                "observed.restore != (state.forward ? step > 1 : step < 8) || "
                "observed.save != (state.forward ? step > 0 : step < 9) || "
                "observed.left != pos(state.left, state.offset_x + 111) || "
                "observed.right != pos(state.right, state.offset_x + 610) || "
                "observed.top != pos(state.top, state.offset_y + 25) || observed.bottom != observed.top + 24; }()")
    if name == "ja2_laptop_disk":
        return ("[&] { const int on = pending == 1 ? 1 : state.flicker; "
                "const auto base = on && !state.base ? now : state.base; const auto delta = int32_t(now - base); "
                "const bool stop = on && !pending && state.total > 3000; "
                "const bool draw = on && !stop && delta > 50; "
                "const auto total = !draw ? state.total : pending == 1 ? 0 : int32_t(uint32_t(state.total) + delta); "
                "return observed.action != (stop ? 1 : draw ? 2 : 0) || observed.flicker != (stop ? 0 : on) || "
                "observed.base != (stop ? 0u : base) || observed.total != (stop ? 0 : total) || observed.reserved; }()")
    if name == "ja2_laptop_exit":
        return ("[&] { const auto base = state.leaving ? state.base : now; "
                "const bool done = int32_t(now - base) > 100; "
                "return observed.done != done || observed.base != (done ? 0u : base) || observed.reserved || "
                "observed.leaving != (done ? 0 : state.leaving ? state.leaving : 1); }()")
    if name == "ja2_laptop_visit":
        return ("[&] { const bool valid = id >= 0 && id <= 17 && id != 7 && (id != 8 || state.encyclopedia); "
                "const bool off = id == 10 && !state.history; const bool load = valid && !off; "
                "const bool broken = off || (id == 3 && state.down == 1 && !state.first); "
                "return observed.action != (!valid ? 0 : broken ? 2 : 1) || "
                "observed.visited != (load && !state.visited ? 1 : state.visited) || "
                "observed.fast != (load && state.visited ? 1 : state.fast) || "
                "observed.pending != (load ? 1 : state.pending); }()")
    if name == "ja2_laptop_subpage":
        return ("[&] { const bool change = mode != previous && mode >= 10 && previous >= 10 && "
                "state.pending != 1 && state.done != 1; const bool pair = change && "
                "((mode == 12 && previous == 13) || (mode == 13 && previous == 12)); "
                "return observed.pair != pair || observed.visited != (change ? 1 : state.visited) || "
                "observed.pending != (change ? !pair : state.pending) || "
                "observed.connecting != (change ? 1 : state.connecting) || "
                "observed.fast != (pair ? 0 : change && state.visited == 1 ? 1 : state.fast); }()")
    if name == "ja2_laptop_show":
        return "observed != (pending == 1 || mode < 10 ? 0 : bookmarks)"
    if name == "ja2_laptop_hint":
        return ("[&] { const auto shown = state.shown | state.held; "
                "if (state.maximizing == 1 || state.minimizing == 1) "
                "return observed.shown || observed.held != shown || observed.base != state.base || "
                "observed.redraw != state.redraw; "
                "const bool enabled = mode >= 10 && state.bookmarks != 1 && shown; "
                "const bool update = enabled && state.base; "
                "const bool live = enabled && !(update && int32_t(now - state.base) > 2000); "
                "return observed.held != 0 || observed.shown != (live ? shown : 0) || "
                "observed.base != (live ? (update ? state.base : now) : 0) || "
                "observed.redraw != (update ? 1 : state.redraw); }()")
    if name == "ja2_laptop_load":
        return ("[&] { const bool disabled = state.disabled || state.instant || state.broken; "
                "const int unit = disabled ? 1 : state.fast == 1 ? (state.connecting == 1 ? 2 : 3) : "
                "state.connecting == 1 ? 25 : mode == 20 && !state.down ? 120 : 40; "
                "const bool done = state.pending && state.total >= (disabled ? 1 : unit*30); "
                "const bool active = state.pending && !done, draw = active && state.mail != 1; "
                "const int delta = state.base ? int32_t(now - state.base) : 0; "
                "const auto total = active ? int32_t(uint32_t(state.total) + (delta > unit ? delta : 0)) : 0; "
                "int n = 0; if (draw) while (n < 31 && n * unit < total) ++n; "
                "return observed.unit != unit || observed.action != (done ? 1 : draw ? 2 : 0) || "
                "observed.disabled != (state.instant ? 1 : state.disabled) || "
                "observed.total != total || observed.segments != n || "
                "observed.base != (active ? (!state.base || delta > unit ? now : state.base) : 0) || "
                "observed.pending != (active ? state.pending : 0) || observed.done != (active ? state.done : done) || "
                "observed.fast != (active ? state.fast : 0) || observed.redraw != (done ? 1 : state.redraw) || "
                "observed.connecting != (active ? state.connecting : 0); }()")
    if name == "ja2_laptop_shelf_push":
        return "!shelf_calls::push(item, observed)"
    if name == "ja2_laptop_shelf_find":
        return "!shelf_calls::find(code, observed)"
    if name == "ja2_laptop_shelf_initial":
        return "!shelf_calls::initial(start, observed)"
    if name == "ja2_laptop_shelf_clear":
        return "!shelf_calls::clear(observed)"
    if name == "ja2_laptop_archive_insert":
        return "!archive_insert(code, block, observed)"
    if name == "ja2_laptop_archive_row":
        return ("observed.left != x + 126 || observed.baseline != y + 88 + int64_t(index)*12 || "
                "observed.highlight != (int64_t(index) == selected) || observed.vanilla != (code <= 6)")
    if name == "ja2_laptop_archive_region":
        return ("observed.left != uint16_t(x+126) || observed.right != uint16_t(x+226) || "
                "observed.top != uint16_t(y+90+index*12) || observed.bottom != uint16_t(y+102+index*12)")
    if name == "ja2_laptop_catalog_event":
        return "!catalog_event(state, kind, tag, used, length, observed)"
    if name == "ja2_laptop_catalog_valid":
        return "observed != (exists && named && font <= 25 && code >= 100 && code <= 199)"
    if name == "ja2_laptop_document_add":
        return "!document_calls::add(block, observed)"
    if name == "ja2_laptop_document_read":
        return "!document_calls::read(handle, offset, observed)"
    if name == "ja2_laptop_document_clear":
        return "!document_calls::clear(observed)"
    if name == "ja2_laptop_document_head":
        return "observed != !document_calls::rows.empty()"
    if name == "ja2_laptop_document_next":
        return "observed != (handle && handle < document_calls::rows.size() ? handle + 1 : 0)"
    if name == "ja2_laptop_paper_height":
        return "!paper_calls::height(mode, at, size, page, height, observed)"
    if name == "ja2_laptop_paper_adjust":
        return "!paper_calls::adjust(cursor, record, width, delta, limit, observed)"
    if name == "ja2_laptop_paper_measure":
        return "!paper_calls::measure(cursor, height, limit, base, strict, observed)"
    if name == "ja2_laptop_reader_select":
        return ("observed.redraw != (row != -1) || "
                "observed.row != (row >= 0 && uint32_t(row) < count ? row : -1) || "
                "observed.page != (row >= 0 && uint32_t(row) < count ? 0 : page)")
    if name == "ja2_laptop_reader_buttons":
        return "observed != (selected == -1 ? 4 : ((page != 0) | (last != 1 ? 2 : 0)))"
    if name == "ja2_laptop_reader_turn":
        return ("[&] { const bool active = enabled && wait != 1; "
                "const bool up = active && (action & 3) == 2 && clicked; "
                "const int delta = !up ? 0 : forward ? (!last && page < INT32_MAX) : -(page > 0); "
                "return observed.dirty != up || observed.page != page + delta || "
                "observed.wait != (delta ? 1 : wait) || "
                "observed.clicked != (up ? 0 : active && (action & 1) ? 1 : clicked); }()")
    if name == "ja2_laptop_folio_append":
        return "!letter_calls::append_page(index, first, last, observed)"
    if name == "ja2_laptop_folio_get":
        return "!letter_calls::page(index, observed)"
    if name == "ja2_laptop_origin_plan":
        return "!letter_calls::plan(version, length, observed)"
    if name == "ja2_laptop_origin_row":
        return "!letter_calls::line(version, length, offset, index, observed)"
    if name == "ja2_laptop_paint_text":
        return "!paint.text(x, y, flags, dirty, observed)"
    if name == "ja2_laptop_paint_shadow":
        return "!paint.shadow(x, y, observed)"
    if name == "ja2_laptop_paint_rows":
        return "!paint.rows(y, gap, observed)"
    if name == "ja2_laptop_wrap_run":
        return "(observed >> 16) != 1 || style.mode < 1 || style.mode > 3"
    if name == "ja2_laptop_trim_strip":
        return "!trim_calls::strip(input, budget, observed)"
    if name == "ja2_laptop_trim_prefix":
        return ("count >= 1024 || (uint32_t(total) <= width ? observed != -1 : "
                "(observed != -2 && (observed < 0 || size_t(observed) + 3 > count)))")
    if name == "ja2_laptop_flow_lines":
        return "(observed >> 16) != 1"
    if name == "ja2_laptop_letter_add":
        return "!letter_calls::add(line, observed)"
    if name == "ja2_laptop_letter_get":
        return "!letter_calls::get(handle, observed)"
    if name == "ja2_laptop_letter_clear":
        return "!letter_calls::clear(observed)"
    if name == "ja2_laptop_letter_fits":
        return "observed != (static_cast<int64_t>(position) + height <= limit)"
    if name == "ja2_laptop_letter_layout":
        return "!letter_calls::layout(measured, font, minimum, limit, observed)"
    if name == "ja2_laptop_letter_buttons":
        return ("observed != (!show || count <= 2 ? 0 : (4 | (current != 0) | (following ? 2 : 0)))")
    if name == "ja2_laptop_mail_swap":
        return ("observed != (kind == 1 ? (upwards ? left > right : left < right) : "
                "kind == 3 ? (left && !right) : "
                "(kind == 0 || kind == 2) && (upwards ? text_order < 0 : text_order > 0))")
    if name == "ja2_laptop_mail_unread":
        return "observed != (found || !read)"
    if name == "ja2_laptop_mail_notice":
        return "observed != (previous == !!found ? 0 : found ? 1 : 2)"
    if name == "ja2_laptop_envelope_row":
        return "!envelope_calls::row(x, y, index, hover, read, version, date, observed)"
    if name == "ja2_laptop_envelope_reduce":
        return "observed != (pixels >= 244)"
    if name == "ja2_laptop_controls_sort":
        return "!controls_calls::sort(key, upward, reason, observed)"
    if name == "ja2_laptop_controls_pointer":
        return "observed != controls_calls::pointer(kind, reason, display)"
    if name == "ja2_laptop_controls_button":
        return "!controls_calls::button(policy, enabled, pressed, reason, observed)"
    if name == "ja2_laptop_controls_page":
        return "!controls_calls::page(page, total, last, forward, observed)"
    if name == "ja2_laptop_post_scan":
        return "!post_calls::scan(chunk, wanted, highest, observed)"
    if name == "ja2_laptop_post_header":
        return "!post_calls::header(input, observed)"
    if name == "ja2_laptop_post_remove":
        return "!post_calls::remove(id, nonempty, found, prev, next, observed)"
    if name == "ja2_laptop_mail_begin":
        return "observed.lowest != 9999999 || observed.chosen != -1"
    if name == "ja2_laptop_mail_first":
        return ("observed.lowest != ((!read && date < lowest) ? date : lowest) || "
                "observed.chosen != ((!read && date < lowest) ? id : chosen)")
    if name == "ja2_laptop_inbox_clear":
        return "!inbox_calls::clear(observed)"
    if name == "ja2_laptop_inbox_add":
        return "!inbox_calls::add(id, observed)"
    if name == "ja2_laptop_inbox_page":
        return "!inbox_calls::page(current, hit, observed)"
    if name == "ja2_laptop_inbox_step":
        return "!inbox_calls::step(current, op, observed)"
    if name == "ja2_laptop_bookmarks":
        return ("[&] { int end = 0, pos = 0; while (end < 20 && list.ids[end] != -1) ++end; "
                "while (pos < end && list.ids[pos] != id) ++pos; uint32_t found = 0; "
                "switch (mode) { case 0: for (auto& slot : list.ids) slot = -1; break; "
                "case 1: if (id != -2 && pos == end && end < 20) list.ids[end] = id; break; "
                "case 2: found = pos != end; break; case 3: "
                "for (auto& slot : list.ids) if (slot == id) { slot = -1; found = 1; break; } break; "
                "case 4: if (id != -2 && pos < end) for (; pos < 19; ++pos) list.ids[pos] = list.ids[pos+1]; break; "
                "default: return true; } return observed.found != found || std::memcmp(&observed.list, &list, 80); }()")
    if name == "ja2_laptop_queue_init":
        return "[&] { for (auto value : observed.ranks) if (value != 1) return true; return false; }()"
    if name == "ja2_laptop_queue_open":
        return ("[&] { if (uint32_t(program) >= 6) return true; for (int i = 0; i < 6; ++i) "
                "if (uint32_t(observed.ranks[i]) != (program == i ? 1u : uint32_t(queue.ranks[i])+1u)) return true; "
                "return false; }()")
    if name == "ja2_laptop_queue_last":
        return ("[&] { int best = 6, index = 6; for (int i = 0; i < 6; ++i) "
                "if (states.ranks[i] && queue.ranks[i] < best) { best = queue.ranks[i]; index = i; } "
                "return observed != index; }()")
    if name == "ja2_laptop_restore":
        return ("[&] { const uint32_t modes[]{7,10,4,2,1,3,0}; return uint32_t(program) > 6 || "
                "observed.mode != modes[program] || observed.flag != (program == 1 ? 1u : bookmark); }()")
    if name == "ja2_laptop_tab":
        return ("[&] { const uint32_t modes[][11]{{7,7,1,2,3,4,4,10,4,4,4},{1,2,3,4,10,7,7,1,7,7,7}}; "
                "const auto next = mode <= 10 ? modes[reverse != 0][mode] : (reverse ? 7u : 4u); "
                "return observed.mode != (maximizing == 1 ? mode : next) || "
                "observed.flag != (maximizing == 1 ? redraw : 1u); }()")
    if name == "ja2_event_level":
        return ("[&] { int32_t mode = current; bool apply = false, ask = false, clear = false; "
                "if (screen > 2 || command > 2) return true; "
                "if (!command && requested < 6) { apply = true; clear = requested == 0; "
                "mode = screen == 1 ? 1 : screen == 2 && requested == 1 ? 0 : int32_t(requested); "
                "ask = mode >= 2; } "
                "ask |= (command == 1 && current < 4) || (command == 2 && current > 0); "
                "if (command == 1 && current >= -1 && current < 4) { apply = true; "
                "mode += screen == 2 && current == 0 ? 2 : 1; } "
                "if (command == 2 && current > 0 && current <= 6) { apply = true; "
                "mode -= screen == 2 && current == 2 ? 2 : 1; } "
                "return observed.mode != mode || observed.apply != apply || "
                "observed.permission != ask || observed.clear_stop != clear; }()")
    if name == "ja2_event_running":
        return "observed != (enabled && mode != 0 && !paused)"
    if name == "ja2_event_pause":
        return ("[&] { bool start = !paused && (command == 2 || command == 4); "
                "bool stop = paused && (command == 3 || command == 4); "
                "return command > 4 || observed.reason != (command == 0 ? request : reason) || "
                "observed.locked != (command == 0 ? 1 : command == 1 ? 0 : locked) || "
                "observed.paused != (start ? 1 : stop && !locked ? 0 : paused) || "
                "observed.dirty != (start || (stop && !locked)) || observed.blocked != (stop && locked); }()")
    if name == "ja2_map_sort_mode":
        return ("[&] { const int key = requested == 0 && alternate ? 6 : requested; "
                "return observed.method != key || observed.reverse != (key == previous && reverse < 2 ? !reverse : reverse); }()")
    if name == "ja2_map_sort_pair":
        return ("[&] { const int a = left.value, b = right.value; if (method < 0 || method > 6) return observed != 0; "
                "if (method == 2) return observed != (a == !reverse && b == !!reverse); "
                "if (method == 1 && a == vehicle && b == vehicle) return observed != (left.detail > right.detail); "
                "return observed != (reverse ? a < b : a > b); }()")
    if name == "ja2_map_sort_location":
        return "observed != int16_t(sector + 1000 * depth)"
    if name == "ja2_map_sort_expiry":
        return "observed != (eligible ? end : 999999)"
    if name == "ja2_map_time_click":
        return ("[&] { int act = 0; if (control == 0) act = reason & 40 ? 2 : 0; "
                "else if (control <= 2) { if (reason & 4) act = 3; "
                "else if (reason & 8) act = flags & 2 ? (control == 1 ? 4 : 6) : 0; "
                "else if (reason & 16) act = control == 1 ? 3 : 1; "
                "else if ((reason & 32) && control == 1 && (flags & 2)) act = 5; } "
                "return observed.action != act || observed.dirty != (act >= 4 || (act == 3 && (flags & 512))); }()")
    if name == "ja2_map_time_guard":
        return "observed != (help ? 1 : destination != -1 || air || militia ? 2 : 0)"
    if name == "ja2_map_time_enabled":
        return "observed != (more ? !active || mode != 4 : active && mode != 0)"
    if name == "ja2_map_time_mask":
        return "observed != (!allowed && in_map ? (created ? 0 : 1) : (created ? 2 : 0))"
    if name == "ja2_map_time_flash":
        return ("observed.update != (now-since >= 500) || "
                "observed.green != ((mode && !paused) || (now-since < 500 ? !!green : !green))")
    if name == "ja2_map_message_bar":
        return ("[&] { const int last = count-visible; return observed.enabled != (last > 0) || "
                "observed.up != (last > 0 && first != 0) || observed.down != (first < last) || "
                "observed.offset != (last > 0 ? uint8_t(48*first/last) : 0); }()")
    if name == "ja2_map_message_target":
        return ("[&] { const int last = count-visible, delta = uint8_t(int64_t(mouse_y)-top); "
                "const int target = delta <= 5 ? 0 : delta >= 53 ? last : ((delta-5)*last+24)/48; "
                "return observed != (last <= 0 || target == first ? -1 : target); }()")
    if name == "ja2_map_message_button":
        return ("[&] { int act = 0, lines = 0, dirty = 0; "
                "for (int bit : {4, 8, 256, 16, 32, 512}) if (bit & reason) { "
                "if (bit == 4 || bit == 16) act = 1; "
                "else if (bit == 8 || bit == 32) act = flags & 2 ? 2 : 0; "
                "else if (now-last >= 100) act = 3; "
                "if (act == 1 || act == 2) dirty = ((up && bit == 4 ? area : flags) & 512) != 0; "
                "if (act >= 2) lines = bit == 32 || bit == 512 ? visible : 1; break; } "
                "return observed.action != act || observed.lines != lines || observed.dirty != dirty; }()")
    if name == "ja2_map_highlight":
        return ("[&] { const int index = first + row; "
                "if (row < 0 || row >= slots || index >= 260 || slots > 260 || !valid) return observed != 0; "
                "auto set = [&](int pos) { return pos >= 0 && pos < 260 && marks.values[pos] != 0; }; "
                "const bool group = (hot != -1 && set(first + int8_t(hot))) || set(destination); "
                "return observed != (group ? set(first + int8_t(row)) : row == hot || destination == index); }()")
    if name == "ja2_map_refresh":
        return ("[&] { const int cap = resolution >= 0 && resolution < 2 ? (network ? 131 : 224) : "
                "resolution < 5 ? (network ? 249 : 340) : (network ? 415 : 510); "
                "const int h = int16_t((slots+1LL)*(font+2)+1); return observed != (h < cap ? h : cap); }()")
    if name == "ja2_map_arrow_origin":
        return "observed != (selected < first+visible ? first : uint16_t(selected+1-visible))"
    if name == "ja2_map_arrow_y":
        return "observed != int16_t(y + row*(font+2LL) - 1)"
    if name == "ja2_map_arrow_row":
        return "observed != (marked == 1 || (target_group && target_group == group))"
    if name == "ja2_map_rows":
        return ("observed != (resolution < 2 ? 22 : resolution < 4 ? 34 : "
                "resolution == 4 ? (slots < 57 ? slots : 57) : (slots < 51 ? slots : 51))")
    if name == "ja2_map_scroll":
        return ("observed != (row < 0 ? first : row < first ? row : row-first < visible ? first : "
                "visible == 0 ? 0 : row+1-visible)")
    if name == "ja2_map_modifier":
        return "observed != (!ctrl && !shift ? 0 : assignments ? (marked ? 4 : 3) : ctrl ? 1 : 2)"
    if name == "ja2_map_group":
        return ("observed != (row.assignment == 43 ? "
                "((anchor.is_vehicle && anchor.vehicle_id == row.vehicle) || "
                "(row.is_vehicle && row.vehicle_id == anchor.vehicle) || "
                "(anchor.vehicle == row.vehicle && (remove || anchor.assignment == 43))) : "
                "(row.assignment == anchor.assignment && row.level == anchor.level && "
                "row.x == anchor.x && row.y == anchor.y && "
                "((row.assignment != 50 && row.assignment != 51) || row.stat == anchor.stat)))")
    if name == "ja2_map_select":
        return ("[&] { if (command > 4) return true; for (int i = 0; i < 260; ++i) { "
                "int v = before.values[i]; if (command == 4) v = i == first; "
                "else if (command == 3) { if (first < 0 || last < 0 || first >= 260 || last >= 260) return true; "
                "if ((first <= i && i <= last) || (last <= i && i <= first)) v = 1; } "
                "else if (first == i) v = command == 2 ? !v : command == 0; "
                "if (observed.values[i] != v) return true; } return false; }()")
    if name == "ja2_map_counts":
        return ("[&] { if (slots > 260) return true; int n = 0; "
                "for (int i = 0; i < slots; ++i) n += entries.values[i] == 1; "
                "return observed.total != n || observed.multiple != ((n & 255) > 1); }()")
    if name == "ja2_map_walk":
        return ("[&] { if (slots > 260 || command > 3 || current < -1 || current > slots) return true; int n = 0; "
                "for (int i = 0; i < slots; ++i) { int j = i; "
                "if (command == 0) j = current == slots-1 ? (i == 0 ? slots : i-1) : "
                "((current == slots ? 0 : current+1) + i) % slots; "
                "if (command == 2) j = slots-1-i; "
                "if (command == 3) j = ((current <= 0 ? slots : current-1) + slots+1-i) % (slots+1); "
                "if (j >= slots || (command == 2 && !j)) continue; if (observed.order[n++] != j) return true; } "
                "return n != observed.count; }()")
    if name == "ja2_map_view":
        return ("[&] { const bool wide = resolution == 4, small = resolution < 2, big = resolution >= 4; "
                "const int dx = big ? 43 : small ? 21 : 30, dy = big ? 35 : small ? 18 : 25; "
                "const int bw = big ? 764 : small ? 380 : 540; const auto& r = observed.border; "
                "const auto& v = observed.view; return r.x != width - (wide ? 0 : offset_x) - bw || "
                "r.y != (wide ? 0 : offset_y) || r.width != bw || r.height != (wide ? 605 : big ? 647 : small ? 360 : 479) || "
                "observed.grid.x != dx || observed.grid.y != dy || observed.font != big || observed.eta_font != (resolution > 4) || "
                "v.x != r.x + 9 || v.y != r.y + 10 || v.width != 16*dx || v.height != 16*dy + (big ? 27 : small ? 10 : 17) || "
                "observed.clock_x != v.x + v.width/2 || observed.start_y != v.y + v.height - 15 || "
                "observed.popup.x != (wide ? observed.clock_x : 400 + screen_x) || "
                "observed.upper_y != screen_y + (big ? -50 : small ? 50 : 10); }()")
    if name == "ja2_map_border":
        return ("[&] { const bool wide = resolution == 4, small = resolution < 2, big = resolution >= 5; "
                "const int column[] = {746,788,917,960,746,788,831}; "
                "const int dx = big ? 228 : small ? 35 : 115, dy = big ? 612 : small ? 325 : 444; "
                "for (int i=0; i<7; ++i) { const auto& b = observed.buttons[i]; "
                "const auto x = wide ? uint16_t(bottom_x + column[i]) : int64_t(border.x) + "
                "(i < 6 ? dx + 43*i : big ? 560 : small ? 361 : 450); "
                "const auto y = wide ? uint16_t(bottom_y + (i < 4 ? 1 : 38)) : int64_t(border.y) + dy; "
                "if (b.x != x || b.y != y) return true; } return observed.marker.width != 55 || observed.marker.height != 8 || "
                "observed.weather_y != uint16_t(observed.buttons[6].y) || observed.intel_y != observed.weather_y; }()")
    if name == "ja2_map_hit":
        return ("[&] { const int dx = int16_t(int64_t(x) - view.x), dy = int16_t(int64_t(y) - view.y); "
                "const bool hit = grid.x && grid.y && dx >= 1 && dy >= 1 && dx >= grid.x && dy >= grid.y && "
                "dx <= int64_t(view.width) + grid.x - 1 && dy <= int64_t(view.height) + 7; "
                "return observed.valid != hit || observed.x != (hit ? dx/grid.x : 0) || observed.y != (hit ? dy/grid.y : 0); }()")
    if name == "ja2_map_screen":
        return ("observed.x != int16_t(int64_t(x) * grid.x + view.x) || "
                "observed.y != int16_t(int64_t(y) * grid.y + view.y)")
    if name == "ja2_map_display":
        return ("[&] { const int target[] = {1, 3, 4, 5}; "
                "if (command > 8) return true; "
                "const unsigned raw = !!before.town + 2 * !!before.mine + 4 * !!before.teams + "
                "8 * !!before.militia + 16 * !!before.items; "
                "const unsigned exact = (before.town == 1) + 2 * (before.mine == 1) + 4 * (before.teams == 1) + "
                "8 * (before.militia == 1) + 16 * (before.items == 1); "
                "unsigned next = mode, clear = 0, write = 0, on = 0, dirty = 0, follow = 0; "
                "if (command == 8) { write = 31; on = raw; "
                "if (mode >= 1 && mode <= 5) { write |= 480; on |= mode <= 2 ? 32u : 8u << mode; } } "
                "else { const int kind = command % 4, chosen = target[kind]; "
                "if (command < 4 && mode == (kind ? chosen : 2)) { "
                "next = 0; write = 32u << kind; dirty = kind ? 1 : 2; follow = !kind; } "
                "else if (!kind || mode != chosen) { next = !kind && (mode == 1 || mode == 2) ? 2 : chosen; "
                "clear = !kind ? raw & 19 : kind == 3 ? raw : exact; write = 480 | clear; "
                "on = 32u << kind; follow = kind ? chosen : 2; dirty = kind ? 1 : 2; } } "
                "return observed.mode != next || observed.clear != clear || observed.write != write || "
                "observed.on != on || observed.follow != follow || observed.dirty != dirty; }()")
    if name == "ja2_map_air_action":
        return "observed != (entering ? selected != -1 : helicopter ? 1 : arrival ? 2 : 0)"
    if name == "ja2_map_filters":
        return ("[&] { if (command > 6 || observed.count > 5) return true; "
                "const unsigned char a[] = {before.town, before.mine, before.teams, before.militia, before.items}; "
                "const auto& v = observed.after; "
                "const unsigned char b[] = {v.town, v.mine, v.teams, v.militia, v.items}; "
                "const int target = command < 5 ? command : command == 5 ? 2 : 4; "
                "const unsigned conflicts[] = {18, 17, 24, 20, 15}; "
                "const bool off = command < 5 && a[target] == 1; "
                "const bool on = !off && ((target != 2 && target != 4) || a[target] == 0); "
                "unsigned n = 0; if ((off || on) && observed.order[n++] != target) return true; "
                "for (int i = 0; i < 5; ++i) { "
                "const bool clear = on && (conflicts[target] & (1u << i)) && a[i] == 1; "
                "if (clear && observed.order[n++] != i) return true; "
                "if (b[i] != (i == target && (on || off) ? on : clear ? 0 : a[i])) return true; } "
                "return observed.count != n || observed.follow != (on && target == 3 ? 1 : on && target == 4 ? 2 : 0); }()")
    if name == "ja2_map_items":
        return "observed != (selected != -1 || helicopter || militia ? 1 : arrival ? 2 : 0)"
    if name == "ja2_event_notice":
        return ("[&] { int gap = int(highest) - current; "
                "if (alert && !(flags & 32)) return observed != 1; "
                "if (current >= 20 && !(flags & 1)) return observed != 2; "
                "if (current >= 55 && !(flags & 2)) return observed != 3; "
                "if (current >= 80 && !(flags & 4)) return observed != 4; "
                "if (gap >= ((flags & 64) ? 5 : 15) && !(flags & 16)) return observed != 5; "
                "if (gap >= 5 && !(flags & 24)) return observed != 6; "
                "if (!gap && (flags & 8)) return observed != 7; return observed != (day > last ? 8 : 0); }()")
    if name == "ja2_event_complaint":
        return ("[&] { int n = uint8_t(idle + 1), code = 0; "
                "for (int i = 1; i <= 3; ++i) if (n == i * tolerance) { "
                "while (i <= 3 && (flags & (64 << i))) ++i; if (i <= 3) code = i; break; } "
                "return observed.idle != n || observed.eligible != (n >= tolerance) || observed.number != code; }()")
    if name == "ja2_event_loss_rate":
        return "observed != (days ? uint8_t(uint32_t((losses * 100.0f) / days)) : 0)"
    if name == "ja2_event_reputation":
        return ("[&] { int value = int(previous) - delta; "
                "return observed != (value < 0 ? 0 : value > 100 ? 100 : value); }()")
    if name == "ja2_event_exceeds":
        return "observed != (tolerance != 101 && value > tolerance)"
    if name == "ja2_event_low_morale":
        return "observed != (tolerance != 101 && morale < (100 - tolerance) / 2)"
    if name == "ja2_event_debt":
        return "observed != (salary > 0 && balance >= salary * days)"
    if name == "ja2_event_inactive":
        return ("[&] { int threshold = uint8_t(base); "
                "if (trait_id == 10 || trait_id == 13) threshold += peace; "
                "else if (trait_id == 7) threshold += aggressive; "
                "uint8_t limit = threshold < 0 ? 0 : uint8_t(threshold); "
                "return observed != (limit > 0 && elapsed >= limit); }()")
    if name == "ja2_event_activity":
        return ("observed.last != (day > previous ? day : previous) || "
                "observed.idle != (day > previous ? 0 : idle)")
    if name == "ja2_event_patience":
        return "observed != (difficulty == 2 ? 4 : 5) + progress / 42"
    if name == "ja2_event_carry_visits":
        return "observed != (visits >= 3)"
    if name == "ja2_event_time_request":
        return ("command > 2 || observed != (command == 0 ? (running ? 2 : 1) : "
                "command == 1 ? (running ? 3 : 5) : (running ? 4 : 6))")
    if name == "ja2_event_compression":
        return ("[&] { switch (stage) { "
                "case 0: return observed != (on ? 0 : paused ? 1 : 2); "
                "case 1: return observed != (paused ? 0 : 2); "
                "case 2: return observed != (!permitted ? 3 : mode <= 1 ? 4 : 5); "
                "case 3: return observed != 5; "
                "case 4: return observed != (occurred ? 0 : 6); "
                "case 5: return observed != (on ? 7 : 0); "
                "default: return true; } }()")
    if name == "ja2_event_player_pause":
        return ("[&] { const int action = engaged ? 0 : paused && player ? 2 : 1; "
                "const bool redraw = action == 2 && tactical; "
                "return observed.action != action || observed.redraw != redraw || observed.reserved || "
                "observed.mode != (redraw && !mode ? 1 : mode); }()")
    if name == "ja2_event_pause_mask":
        return ("observed != (created == 1 && (!region || !paused || !player) ? 2 : "
                "!created && player == 1 ? 1 : 0)")
    if name == "ja2_event_clock_rect":
        return ("observed.left != uint16_t(x - 1) || observed.top != uint16_t(y - 1) || "
                "observed.right != uint16_t(x + 67) || observed.bottom != uint16_t(y + 15)")
    if name == "ja2_event_pause_box":
        return ("[&] { const bool draw = player == 1 && paused == 1 && id != -1; "
                "const int x = (width - box_width) / 2, y = (height - box_height) / 2; "
                "return observed.reserved || observed.draw != draw || observed.left != (draw ? x : 0) || "
                "observed.top != (draw ? y : 0) || observed.right != (draw ? int16_t(x + box_width) : 0) || "
                "observed.bottom != (draw ? int16_t(y + box_height) : 0); }()")
    if name == "ja2_event_record_encode":
        return "value.reserved || std::memcmp(&value, observed.bytes, 15) != 0"
    if name == "ja2_event_record_decode":
        return "observed.reserved || std::memcmp(&observed, payload.bytes, 15) != 0"
    if name == "ja2_event_clock_encode":
        return "clockWireMismatch(fields, observed)"
    if name == "ja2_event_clock_decode":
        return "clockWireMismatch(observed, data)"
    if name == "ja2_event_tick":
        return "tickMismatch(observed, now, anchor, processed, slices, previous, resolution, rate)"
    if name == "ja2_event_finish":
        return "finishMismatch(observed, total, slices, rate, resolution)"
    if name == "ja2_event_clock":
        return ("observed.day != seconds/86400u || observed.hour != seconds/3600u%24u || "
                "observed.minute != seconds/60u%60u")
    if name == "ja2_event_minutes":
        return "observed != seconds/60u"
    if name == "ja2_event_minute_of_day":
        return "observed != hour*60u+minute"
    if name == "ja2_event_day_start":
        return "observed != day*86400u"
    if name == "ja2_event_day_minutes":
        return "observed != day*86400u/60u"
    if name == "ja2_event_midnight":
        return "observed != seconds/60u+days*1440u-(hour*60u+minute)"
    if name == "ja2_event_daylight":
        return "observed != (hour >= 7 && hour < 21)"
    if name == "ja2_event_daylight_plan":
        return "!environment_check::daylight(night_on, night_off, prime_on, prime_off, observed)"
    if name == "ja2_event_temperature":
        return "!environment_check::temperature(code, observed)"
    if name == "ja2_event_sector_temperature":
        return "!environment_check::sector(depth, desert, weather, local, global, observed)"
    if name == "ja2_event_sprite_power":
        return "!light_check::power(flags, group, on, observed)"
    if name == "ja2_event_ambient_light":
        return "!light_check::ambient(environment, temperature, observed)"
    if name == "ja2_event_weather_light":
        return "!light_check::weather(ambient, environment, weather, observed)"
    if name == "ja2_event_local_weather":
        return "!weather_check::valid(input, random, observed)"
    if name == "ja2_event_forecast_day":
        return ("observed != 0 || !host.world_day || !host.env_day || !host.begin || !host.options || "
                "!host.minute || !host.draw || !host.localize || !host.post")
    if name == "ja2_event_weather_sector":
        return "observed != (depth ? 256 : uint8_t((y - 1) * 16 + x - 1))"
    if name == "ja2_event_change_weather":
        return ("[&] { const bool valid = requested < 5; const bool write = valid && previous != requested; "
                "const bool notify = write && sector == current; "
                "return observed.invalid != !valid || observed.write != write || observed.notify != notify || "
                "observed.relight != (notify && !covered); }()")
    if name == "ja2_event_lightning_initial":
        return ("[&] { for (auto v : observed.sounds) if (v) return true; "
                "for (auto v : observed.padding) if (v) return true; "
                "return observed.count != 10 || observed.index || observed.strike || observed.next_frame || "
                "observed.last_update != UINT32_MAX || observed.visibility_until != UINT32_MAX || "
                "observed.level || observed.previous_level || observed.progress || observed.seen || "
                "observed.real_ambient || observed.requested || observed.turn_end || observed.was_turn_based || "
                "observed.last_team; }()")
    if name in {"ja2_event_lightning_tick", "ja2_event_lightning_turn"}:
        limit = 0 if name == "ja2_event_lightning_tick" else 1
        return f"observed > {limit} || !host.read || !host.write || !host.invoke || !host.pattern"
    if name == "ja2_event_weather_loop":
        return ("[&] { const bool wet = weather >= 1 && weather <= 3; "
                "const bool start = enabled == 1 && wet && !active; "
                "const bool stop = enabled == 1 && !wet && active; "
                "const int action = start ? (weather == 3 ? 3 : 2) : (stop ? 1 : 0); "
                "const int volume = start ? (weather == 1 ? 70 : weather == 2 ? 140 : 105) : 0; "
                "return observed.action != action || observed.volume != volume || observed.check_lightning != wet; }()")
    if name == "ja2_event_resolution":
        return "observed != (ticks > 60 ? 60 : ticks)"
    if name == "ja2_event_rate":
        return ("[&] { uint32_t ticks = (unit == 0 ? value/60 : value) & 255u; "
                "if (unit == 0 && value && !ticks) ticks = 1; "
                "if (unit == 2) ticks = value == 1 ? 60 : 59; "
                "return unit > 2 || observed.ok != 1 || "
                "observed.seconds != value * (unit == 0 ? 1u : unit == 1 ? 60u : 3600u) || "
                "observed.resolution != (ticks > 60 ? 60 : ticks); }()")
    if name == "ja2_platform_bink_slot":
        return "!platform_calls::binkSlot(open, observed)"
    if name == "ja2_platform_bink_read":
        return "!platform_calls::binkRead(has_frame, eof, error, observed)"
    if name == "ja2_platform_bink_start":
        return "!platform_calls::binkStart(flags, top, screen_height, video_height, observed)"
    if name == "ja2_platform_bink_poll":
        return "!platform_calls::binkPoll(previous, result, state, observed)"
    if name == "ja2_platform_smk_open":
        return "!platform_calls::smkOpen(previous, slot, status, micros, auto_close, observed)"
    if name == "ja2_platform_smk_slots":
        return "!platform_calls::smkSlots(previous, slot, value, status, auto_close, any, observed)"
    if name == "ja2_platform_smk_close":
        return "!platform_calls::smkClose(previous, track, value, observed)"
    if name == "ja2_platform_smk_frame":
        return "!platform_calls::smkFrame(previous, status, now, start, frame, target, observed)"
    if name == "ja2_platform_smk_audio":
        return "!platform_calls::smkAudio(previous, track, mask, status, length, observed)"
    if name == "ja2_platform_smk_wav":
        return "!platform_calls::smkWav(pcm_size, channels, bit_depth, rate, observed)"
    if name == "ja2_platform_player_service":
        return "!platform_calls::playerService(previous, types, shutdown, observed)"
    if name == "ja2_platform_player_state":
        return "!platform_calls::playerState(current, smk, bink, observed)"
    if name == "ja2_platform_player_open":
        return "!platform_calls::playerOpen(previous, value, observed)"
    if name == "ja2_platform_splash":
        return "!platform_calls::splash(previous, english, testing, loaded, observed)"
    if name == "ja2_platform_logo":
        return "!platform_calls::logo(previous, loaded, width, height, observed)"
    if name == "ja2_platform_boot":
        return "!platform_calls::boot(phase, english, finished, observed)"
    if name == "ja2_platform_intro_frame":
        return "!platform_calls::introFrame(previous, entry, exit, observed)"
    if name == "ja2_platform_intro_media":
        return "!platform_calls::introMedia(previous, value, mode, observed)"
    if name == "ja2_platform_intro_event":
        return "!platform_calls::introEvent(event, param, testing, observed)"
    if name == "ja2_platform_menu_toggle":
        return "!platform_calls::menuToggle(create, present, observed)"
    if name == "ja2_platform_menu_origin":
        return "!platform_calls::menuOrigin(width, height, x, y, spacing, observed)"
    if name == "ja2_platform_menu_pictures":
        return "!platform_calls::menuPictures(demo, observed)"
    if name == "ja2_platform_menu_geometry":
        return "!platform_calls::menuGeometry(x, y, spacing, index, width, foreign, observed)"
    if name == "ja2_platform_menu_frame":
        return "!platform_calls::menuFrame(previous, now, started, fade, flags, observed)"
    if name == "ja2_platform_menu_key":
        return "!platform_calls::menuKey(event, param, observed)"
    if name == "ja2_platform_menu_button":
        return "!platform_calls::menuButton(id, flags, reason, observed)"
    if name == "ja2_platform_menu_choice":
        return "!platform_calls::menuChoice(previous, choice, network, alt, observed)"
    if name == "ja2_platform_menu_style":
        return "!platform_calls::menuStyle(previous, expansion, observed)"
    if name == "ja2_platform_panel_paint":
        return "!platform_calls::panelPaint(state, observed)"
    if name == "ja2_platform_panel_shades":
        return "!platform_calls::panelShades(red, green, blue, observed)"
    if name == "ja2_platform_progress_rect":
        return "!platform_calls::progressRect(width, height, aspect, mode, observed)"
    if name == "ja2_platform_progress_range":
        return "observed.start != start * double(0.01f) || observed.end != end * double(0.01f)"
    if name == "ja2_platform_progress_offset":
        return "height != 720 || observed != 5"
    if name == "ja2_platform_progress_title":
        return "observed != uint16_t(left + (right - left) / 2 - pixels / 2)"
    if name == "ja2_platform_progress_fill":
        return "!platform_calls::progressFill(start, end, percentage, left, right, observed)"
    if name == "ja2_platform_progress_poll":
        return "observed != (now > previous + 200u)"
    if name == "ja2_platform_progress_delay":
        return "!platform_calls::progressDelay(enabled, seconds, hint, observed)"
    if name == "ja2_platform_loading_render":
        return "!platform_calls::loadingRender(phase, value, observed)"
    if name == "ja2_platform_loading_aspect":
        return "!width || !height || observed != static_cast<float>(width) / height"
    if name == "ja2_platform_loading_rect":
        return "!platform_calls::loadingRect(width, height, aspect, mode, observed)"
    if name == "ja2_platform_loading_id":
        return "!platform_calls::loadingId(phase, sector, depth, night, value, observed)"
    if name == "ja2_platform_loading_source":
        return "!platform_calls::loadingSource(id, named, observed)"
    if name == "ja2_platform_loading_field":
        return "!platform_calls::loadingField(id, alternate, has_format, observed)"
    if name == "ja2_platform_loading_candidate":
        return "!platform_calls::loadingCandidate(resolution, attempt, observed)"
    if name == "ja2_platform_fade_request":
        return "!platform_calls::fadeRequest(incoming, requested, observed)"
    if name == "ja2_platform_fade_callback":
        return "!platform_calls::fadeCallback(incoming, done, hook, observed)"
    if name == "ja2_platform_fade_setup":
        return "!platform_calls::fadeSetup(kind, observed)"
    if name == "ja2_platform_fade_due":
        return "observed != (uint32_t(now - base) > delay)"
    if name == "ja2_platform_fade_step":
        return "!platform_calls::fadeStep(count, limit, kind, observed)"
    if name == "ja2_platform_fade_shade":
        return "observed != (pass == -1 ? shown != count : pass >= 0 && pass < int(limit) - count)"
    if name == "ja2_platform_screen":
        return "!platform_calls::screenStep(phase, first, second, flags, observed)"
    if name == "ja2_platform_main":
        return "!platform_calls::mainStep(phase, value, failed, observed)"
    if name == "ja2_platform_step":
        return "!platform_calls::matches(previous, answer, observed)"
    if name == "ja2_ini_mount":
        return "!mount_calls::step(phase, writable_seen, result, more, observed)"
    if name == "ja2_ini_virtual_path":
        return "!mount_calls::path(data, length, observed)"
    if name == "ja2_ini_command":
        return "!option_calls::command(arg, length, roots, observed)"
    if name == "ja2_ini_window_mode":
        return "requested != 1 || observed != 1"
    if name == "ja2_ini_display_target":
        return 'length != 7 || !data || std::memcmp(data, "primary", 7) || observed != 1'
    if name == "ja2_ini_ui_scale":
        return "scale != 1 || observed != 1"
    if name == "ja2_ini_numbers":
        return "!iniNumbersMatch(incoming, tokens, length, kind, observed)"
    if name == "ja2_ini_layer":
        return ("[&] { const bool merged = mode & 1, alternate = mode & 2; "
                "if (mode > 3 || phase > 3 || (phase == 1 && (merged || remaining)) || "
                "(phase == 2 && !merged) || (phase == 3 && (mode != 3 || found))) return true; "
                "if (!phase && !merged) return observed.phase != 1 || observed.index || observed.found; "
                "const bool ok = !phase || (phase == 1 ? loaded : found && loaded); "
                "const unsigned expected = remaining ? (alternate && !ok ? 3u : 2u) : (alternate ? 5u : 4u); "
                "return observed.index != (remaining ? remaining - 1 : 0) || "
                "observed.phase != expected || observed.found != ok; }()")
    if name == "ja2_event_begin":
        return ("observed.direct != clock + rate || observed.query != (mode ? clock : last) || "
                "observed.poll != (mode != 0)")
    if name == "ja2_event_commit":
        return ("observed.clock != (current < previous ? previous : current) || "
                "observed.backwards != (current < previous) || observed.clear != (reset && !occupied)")
    if name == "ja2_event_tomorrow":
        return "observed != uint32_t((uint64_t(day) + 1u) * 86400u + 29700u - clock)"
    if name == "ja2_event_step":
        return ("[&] { const uint32_t end = clock + remaining; "
                "const bool skip = target && (time != end || (has_next && next <= end)); "
                "const bool adjust = !skip && (target || time > clock); "
                "return observed.action != (skip ? 0u : adjust ? 2u : 1u) || "
                "observed.clock != (adjust ? time : clock) || "
                "observed.remaining != (adjust ? remaining - (time - clock) : remaining); }()")
    if name == "ja2_event_tail":
        return "observed != (remaining && !interrupt ? clock + remaining : clock)"
    if name == "ja2_event_remove":
        return ("[&] { unsigned action = 0; const bool pending = flags & 2; "
                "if (mode == 2) action = pending; "
                "else if (!pending && id == wanted && (mode == 0 || (mode == 1 && param == needle))) "
                "action = blocked ? 2 : 1; "
                "return observed.action != action || observed.flags != (action == 2 ? flags | 2 : flags); }()")
    if name == "ja2_event_schedule":
        return ("[&] { if (mode >= 18 || observed.ok != 1) return true; "
                "uint32_t scale = mode%2 ? 1 : 60, base = day*86400u, future = (day+days)*86400u; "
                "uint32_t start = stamp*scale, duration = length*scale; "
                "const uint32_t times[]{start, start, (base/60+stamp)*60, base+stamp, "
                "(future/60+stamp)*60, (future/60)*60+stamp}; "
                "uint32_t kind = mode < 6 ? 0 : mode < 12 ? 1 : mode < 14 ? 3 : 4; "
                "uint32_t when = mode < 12 ? times[mode%6] : base+((mode==14 || mode==15) ? duration : start); "
                "return observed.kind != kind || observed.time != when || "
                "observed.offset != ((kind==1 || kind==4) ? duration : 0u); }()")
    if name == "ja2_event_follow":
        return ("observed.ok != uint32_t(kind == 1 || kind == 3 || kind == 4) || "
                "(observed.ok && (observed.kind != (kind == 1 ? 2 : kind) || "
                "observed.time != time + (kind == 3 ? 86400u : offset) || observed.offset != (kind == 4 ? offset : 0u)))")
    if name == "ja2_event_due":
        return "observed != uint32_t(time <= clock + adjustment)"
    if name == "ja2_event_allowed":
        return "observed != uint32_t(!processing || time > running)"
    if name == "ja2_save_dossier_unread":
        return "observed != (read ? selected : index)"
    if name in {"ja2_save_dossier_decode", "ja2_save_dossier_encode"}:
        decode = name.endswith("_decode")
        item, data = ("observed", "data") if decode else ("record", "observed")
        cmp = ("return std::memcmp(path, bytes, 127) || "
               "path[127] != (std::memchr(bytes, 0, 128) ? bytes[127] : 0);" if decode else
               "bool tail = false; for (unsigned i = 0; i < 128; ++i) { tail |= i == 127 || !path[i]; "
               "if (bytes[i] != (tail ? 0 : path[i])) return true; } return false;")
        return (f"[&] {{ const auto& item = {item}; const auto* p = {data}.bytes; "
                "uint32_t date; std::memcpy(&date, p + 1, 4); "
                "const auto differs = [](const uint8_t* path, const uint8_t* bytes) -> bool { " + cmp + " }; "
                "return item.code != p[0] || item.date != date || item.format != p[261] || item.read != p[262] || "
                "item.reserved || differs(item.first, p + 5) || differs(item.second, p + 133); }()")
    if name == "ja2_save_posting":
        return ("[&] { const bool track = code == 3 || code == 7 || code == 13 || code == 14 || "
                "code == 15 || code == 22; const int category = code == 1 ? 0 : "
                "(code == 16 || code == 17) ? 1 : code == 28 ? 2 : 3; "
                "return observed.track != track || observed.category != category || observed.reserved || "
                "observed.cost != (track ? 0u - uint32_t(amount) : 0u) || "
                "uint32_t(observed.balance) != uint32_t(balance) + uint32_t(amount); }()")
    if name == "ja2_save_cash_pack":
        return ("[&] { for (unsigned i = 0; i < 4; ++i) "
                "if (observed.bytes[i] != uint8_t(uint32_t(balance) >> (8 * i))) return true; "
                "return false; }()")
    if name == "ja2_save_cash_unpack":
        return ("[&] { uint32_t value = 0; for (unsigned i = 0; i < 4; ++i) "
                "value |= uint32_t(cash.bytes[i]) << (8 * i); return value != uint32_t(observed); }()")
    if name == "ja2_save_finance_debits":
        return "uint32_t(observed) != uint32_t(balance) - previous - mine - other"
    if name == "ja2_save_finance_sum":
        return ("[&] { const bool day = date / 1440u == query; "
                "const bool accept[] = {amount > 0, amount < 0, day && amount < 0, day && amount > 0, "
                "int32_t(date / 1440u) <= int32_t(query) / 1440}; "
                "return mode >= 5 || observed != total + (accept[mode] ? uint32_t(amount) : 0u); }()")
    if name == "ja2_save_finance_scan":
        return ("[&] { if (mode >= 6 || state.stop) return true; "
                "const uint32_t day = (row.date + 1500u) / 1440u, today = minutes / 1440u; "
                "const uint32_t base = (minutes - 1440u) / 1440u; "
                "const bool mine = row.code == 16 || row.code == 17; "
                "bool stop = false, accept = state.eligible; uint32_t value = state.value; "
                "if (mode < 2) { uint32_t target = mode ? today - 1 : base - 2; "
                "if (day == target) value = row.balance; "
                "stop = day == target || (!mode && (base < 2 || day < target)); } "
                "else { const bool prior = mode == 2 || mode == 5; "
                "stop = prior ? day <= today - 2 : day == today - 1; "
                "if (prior ? day == today - 1 : day > today - 1) accept = true; "
                "if (accept && (mode < 4 ? mine : !mine && row.amount > 0)) { "
                "value += row.amount; if (!prior) accept = false; } } "
                "return observed.date != row.date + 1500u || uint32_t(observed.value) != value || "
                "observed.eligible != accept || observed.stop != stop; }()")
    if name == "ja2_save_ledger_count":
        return "observed != uint32_t(finance ? uint64_t(int32_t(uint32_t(size) - 1u)) / 14 : uint64_t(size) / 12)"
    if name == "ja2_save_ledger_last":
        return "observed != (finance ? (count - 1u) / 17u : count / 22u)"
    if name == "ja2_save_history_page":
        return ("observed.offset != (page - 1u) * 264u || observed.write_offset != observed.offset + 4u || "
                "observed.last_index != (size - 1u) / 264u || observed.allowed != (page <= observed.last_index + 1u)")
    if name == "ja2_save_finance_page":
        return ("observed.offset != 4u + (page - 1u) * 238u || observed.write_offset != observed.offset || "
                "observed.last_index != uint32_t((uint64_t(size) - 5u) / 238u) || "
                "observed.allowed != (page <= (uint64_t(size) - 5u) / 238u + 1u)")
    if name in {"ja2_save_history_encode", "ja2_save_history_decode",
                "ja2_save_finance_encode", "ja2_save_finance_decode"}:
        row, raw = ("record", "observed") if name.endswith("_encode") else ("observed", "data")
        adjust = " + (full_file ? 1500u : 0u)" if name == "ja2_save_finance_decode" else ""
        if "_history_" in name:
            rest = ("std::memcmp(&item.x, p + 6, 2) || std::memcmp(&item.y, p + 8, 2) || "
                    "uint8_t(item.z) != p[10] || item.color != p[11]")
        else:
            rest = ("std::memcmp(&item.amount, p + 6, 4) || std::memcmp(&item.balance, p + 10, 4) || "
                    "item.reserved[0] || item.reserved[1]")
        return (f"[&] {{ const auto& item = {row}; const auto* p = {raw}.bytes; "
                "uint32_t date; std::memcpy(&date, p + 2, 4); "
                f"return item.code != p[0] || item.secondary != p[1] || item.date != date{adjust} || {rest}; }}()")
    if name == "ja2_save_message_plan":
        return ("!route_calls::matches(channel, priority, disabled, compressed, filter, build, color, "
                "debug_color, dialogue_color, beta_color, test_color, observed)")
    if name in SHELL_TRACES:
        return "!shell.valid(observed)"
    if name in MAP_REWRITE or name in MAP_ROOFS:
        return "observed > 1"  # Boolean result; 2 signals a callback abort.
    if name == "ja2_save_map_apply_window":
        return "observed > 1"  # A missing window is a valid negative result.
    if name in INSERT_RESULTS:
        return "observed > 1"
    if name in PROFILE_READERS or name in PREFIX_READERS or name in PREFIX_WRITERS or name in EMBEDDED_READERS or name in MAP_EFFECTS or name in MAP_TRANSFERS:
        return "observed != 1"
    if name in (INCIDENT_READER, MILITIA_READER, MINE_LIST_READER) or name in DEALER_ITEM_READERS or name in BLOCK_READERS or name in QUOTE_READERS or name in LEGACY_READERS or name in GROUP_READERS or name == "ja2_save_merc_path_read":
        return "observed != 1"
    if name == "ja2_save_object_read":
        return "!object_read.valid(observed)"
    if name in QUOTE_WRITERS or name in SHIPPING_WRITERS or name in LEAVE_WRITERS or name in TURN_WRITERS or name in FLIGHT or name in {"ja2_save_object_write", "ja2_save_dealer_write", "ja2_save_dealer_item_write", "ja2_save_explosion_write", "ja2_save_strategic_ai_write"}:
        return "!object_write.valid(observed)"
    if name == "ja2_save_world_io":
        return "!world_io.valid(observed)"
    if name == "ja2_save_pool_write":
        return "!pool_write.valid(observed)"
    if name == "ja2_save_pool_read":
        return "!pool_read.valid(observed)"
    if name == "ja2_save_late_pool":
        return "!late_pool.valid(observed)"
    if name == "ja2_save_held_pool":
        return "!held_pool.valid(observed)"
    if name == "ja2_save_pool_capture":
        return "!pool_capture.valid(observed)"
    if name == "ja2_save_read_header":
        return "!read_header.valid(observed)"
    if name == "ja2_save_scan":
        return "!scan.matches(observed)"
    if name == "ja2_save_message_display":
        return "!display.matches(observed)"
    if name == "ja2_save_message_age_line":
        return ("[&] { uint32_t stamp = queue > 0 && index+1 == lines ? 10000u : last_update; "
                "int n = queue < 0 ? 0 : (queue > 10 ? 10 : queue); "
                "return observed.last_update != stamp || observed.remove != "
                "(timer-stamp > uint32_t(10000-1000*n)); }()")
    if name == "ja2_save_message_start_y":
        return "uint16_t(observed) != uint16_t(screen_height - (new_inventory ? 210 : 150))"
    if name == "ja2_save_message_count_begin":
        return "observed != (count < 255 && begin == 1 ? count + 1 : count)"
    if name == "ja2_save_message_line_y":
        return "uint16_t(observed) != uint16_t(start - index*font_height - 5*count)"
    if name == "ja2_save_message_resume":
        return "observed != last_update + (now - pause_start)"
    if name == "ja2_save_message_quote_expired":
        return "observed != (now - last_quote > delay)"
    if name == "ja2_save_message_length":
        return "observed != (!bytes ? 1u : (bytes > 1024 || bytes%2) ? 0u : 2u)"
    if name == "ja2_save_message_encode":
        return ("message.reserved || observed.bytes[27] || "
                "std::memcmp(observed.bytes+12, std::array<unsigned char, 12>{}.data(), 12) || "
                "std::memcmp(observed.bytes, &message.font, 4) || "
                "std::memcmp(observed.bytes+4, &message.time, 4) || "
                "std::memcmp(observed.bytes+8, &message.flags, 4) || "
                "std::memcmp(observed.bytes+24, &message.color, 2) || observed.bytes[26] != message.begin")
    if name == "ja2_save_message_decode":
        fields = {"font": 0, "time": 4, "flags": 8, "color": 24, "begin": 26}
        return " || ".join(f"std::memcmp(&observed.{field}, wire.bytes+{offset}, sizeof(observed.{field}))"
                           for field, offset in fields.items())
    if name == "ja2_save_message_range":
        return "observed != (end+256-start)%256"
    if name == "ja2_save_message_push":
        return "observed.end != uint8_t(end+1) || observed.start != uint8_t(start+(start == uint8_t(end+1)))"
    if name == "ja2_save_sector_encode":
        return "std::memcmp(&count, observed.bytes, 4) != 0"
    if name == "ja2_save_sector_decode":
        return "std::memcmp(&observed, input.bytes, 4) != 0"
    if name == "ja2_save_sector_file":
        return ("[&] { const unsigned bits[] = {28,29,30,31,24,25,26,27,20,21}; "
                "if (first >= 10) return true; unsigned i = first; "
                "while (i < 10 && !(flags & (1u << bits[i]))) ++i; return observed != i; }()")
    if name == "ja2_save_sector_index":
        return "observed != (x >= 1 && x <= 16 && y >= 1 && y <= 16 && z <= 3 ? 16*y+x-17 : -1)"
    if name == "ja2_save_sector_search":
        return ("(narrow || (x >= 0 && x <= 255 && y >= 0 && y <= 255)) "
                "? observed.possible != 1 || observed.x != uint8_t(x) || observed.y != uint8_t(y) "
                ": observed.possible || observed.x || observed.y")
    if name == "ja2_save_sector_flags":
        return ("observed.added != (flags | mask) || observed.removed != (flags & ~mask) "
                "|| observed.present != bool(flags & mask)")
    if name == "ja2_save_sector_visit":
        return "observed.total != uint8_t(previous + 1) || observed.activity != (previous == 3)"
    if name in ("ja2_save_schedule_load", "ja2_save_schedule_load_retry"):
        return "observed != uint32_t(count) + (hosed ? 256u : 0u)"
    if name == "ja2_save_schedule_publication":
        return "expected > 511 || staged != expected || observed != uint8_t(staged + 1)"
    if name in GENERAL_AND_DIVISION_WRITERS or name in ARCHIVE_WRITERS or name in STATS_WRITERS or name in CAMPAIGN_WRITERS or name in ("ja2_save_schedule_write", "ja2_save_vehicle_write", "ja2_save_vehicle_movement_write",
                "ja2_save_cursor_write"):
        return "!object_write.valid(observed)"
    if name == "ja2_save_schedule_order":
        return ("[&] { for (int i = 0; i < 3; ++i) { int b = i; "
                "for (int j = i + 1; j < 4; ++j) if (input.times[j] < input.times[b]) b = j; "
                "if (observed.best[i] != b) return true; auto temp = input.times[i]; "
                "input.times[i] = input.times[b]; input.times[b] = temp; } return false; }()")
    if name == "ja2_save_schedule_pair":
        return ("[&] { int a = -1, b = -1; for (int i = 3; i >= 0; --i) { "
                "if (a < 0 && input.actions[i] == (doors ? 2 : 7)) a = i; "
                "if (b < 0 && input.actions[i] == (doors ? 1 : 6)) b = i; } "
                "return observed.first != a || observed.second != b; }()")
    if name == "ja2_save_schedule_morning":
        return ("[&] { uint32_t first = 100000; for (auto time : input.times) "
                "if (time < 720 && time < first) first = time; return observed != first; }()")
    if name == "ja2_save_schedule_awake":
        return ("[&] { for (int i = 0; i < 4; ++i) if (input.times[i] < 720 && "
                "events.actions[i] && events.actions[i] != 9) return observed != 1; return observed != 0; }()")
    if name == "ja2_save_schedule_empty":
        return ("[&] { int i = 0; while (i < 4 && input.actions[i]) ++i; "
                "return observed != (i == 4 ? -1 : i); }()")
    if name == "ja2_save_patrol_slots":
        return "observed != (version < 162 ? 0 : 30)"
    if name == "ja2_save_patrol_count":
        return "std::memcmp(&observed, count.bytes, 4) != 0"
    if name == "ja2_save_patrol_encode":
        return "std::memcmp(&nodes, observed.count.bytes, 4) || std::memcmp(&group, observed.group.bytes, 2)"
    if name == "ja2_save_patrol_group":
        return ("[&] { int16_t id; std::memcpy(&id, group.bytes, 2); "
                "return observed.valid != 1 || observed.id != id || id < -1 || id > 255; }()")
    if name == "ja2_save_patrol_node":
        return "observed != (sector < 324 && speed <= 1)"
    if name == "ja2_save_vehicle_count":
        return "observed != (count <= 10)"
    if name == "ja2_save_vehicle_slot":
        return "observed != (flag > 1 ? 2 : flag)"
    if name == "ja2_save_vehicle_groups":
        return "observed.stored != (legacy ? 5 : 10) || observed.create != (legacy ? 5 : 0)"
    if name == "ja2_save_vehicle_encode":
        return ("[&] { for (unsigned i = 0; i < 10; ++i) if (observed.codes[i] != "
                "((seats.occupied & (1u << i)) ? seats.profiles[i] : 200)) return true; return false; }()")
    if name == "ja2_save_vehicle_decode":
        return ("[&] { unsigned used = 0; for (unsigned i = 0; i < 10; ++i) { "
                "const bool active = (high & (1u << i)) || saved.codes[i] != (version < 86 ? 0 : 200); "
                "if (active) used |= (1u << i); "
                "if (observed.profiles[i] != (active ? saved.codes[i] : 0)) return true; } "
                "return observed.occupied != used; }()")
    if name == "ja2_save_roster_slots":
        return ("[&] { int first = -1; unsigned n = 0; for (int i = 0; i < 10; ++i) "
                "if (mask & (1u << i)) { if (!n) first = i; ++n; } "
                "return observed.first != first || observed.count != n || observed.full != (n >= limit); }()")
    if name == "ja2_save_roster_rows":
        return ("[&] { int first = -1, empty = -1, last = 0; for (int i = 0; i < 40; ++i) "
                "if (mask & (uint64_t{1} << i)) { if (first < 0) first = i; last = i; } "
                "else if (empty < 0) empty = i; "
                "return observed.first != first || observed.empty != empty || observed.last != last; }()")
    if name == "ja2_save_roster_sector":
        return ("observed != (member.moving != 1 && assignment != 44 && assignment != 59 && "
                "assignment != 83 && assignment != 84 && (!has_leader || (member.x == leader.x && "
                "member.y == leader.y && member.z == leader.z && leader.moving != 1)))")
    if name == "ja2_save_squad_encode":
        return ("[&] { for (unsigned i = 0; i < 10; ++i) if (observed.ids[i] != "
                "((row.occupied & (1u << i)) ? int16_t(row.ids[i]) : -1)) return true; return false; }()")
    if name == "ja2_save_squad_decode":
        return ("[&] { unsigned mask = 0; for (unsigned i = 0; i < 10; ++i) { "
                "if (saved.ids[i] < -1 || saved.ids[i] >= 1284) return true; "
                "if (saved.ids[i] >= 0) mask |= 1u << i; "
                "if (observed.ids[i] != (saved.ids[i] >= 0 ? saved.ids[i] : 0)) return true; } "
                "return observed.occupied != mask; }()")
    if name == "ja2_save_squad_order":
        return ("[&] { uint8_t idx[] = {0,1,2,3,4,5,6,7,8,9}; "
                "auto has = [&](int i) { return row.occupied & (1u << idx[i]); }; "
                "for (int i = 0; i < 9; ++i) for (int j = compact ? 1 : i + 1; j < 10; ++j) { "
                "int k = compact ? j - 1 : i; "
                "if (has(j) && (compact ? !has(k) : has(k) && row.ids[idx[j]] < row.ids[idx[k]])) { "
                "auto old = idx[k]; idx[k] = idx[j]; idx[j] = old; } } "
                "return std::memcmp(observed.slots, idx, 10) != 0; }()")
    if name == "ja2_save_movement_encode":
        return "std::memcmp(&value, observed.bytes, sizeof(value)) != 0"
    if name == "ja2_save_movement_decode":
        return ("[&] { uint32_t n; std::memcpy(&n, word.bytes, sizeof(n)); "
                "return observed.valid != (n <= 255) || observed.value != (n <= 255 ? n : 0); }()")
    if name == "ja2_save_movement_layout":
        return ("[&] { const bool valid = team < (version < 161 ? 2 : 11); "
                "const int normalized = valid ? (version < 161 ? 1 - team : team) : 0; "
                "return observed.team != normalized || observed.payload != "
                "(!valid ? 255 : normalized ? 2 : size != 0); }()")
    if name == "ja2_save_group_capacity":
        return ("[&] { unsigned n = 0; for (unsigned i = 1; i < 256; ++i) "
                "n += (mask.words[i/32] & (1u << (i%32))) == 0; return observed != (n >= required); }()")
    if name == "ja2_save_group_allocate":
        return ("[&] { unsigned i = 1; while (i < 256 && (mask.words[i/32] & (1u << (i%32)))) ++i; "
                "if (i < 256) mask.words[i/32] |= 1u << (i%32); "
                "return observed.id != (i == 256 ? 0 : i) || "
                "std::memcmp(mask.words, observed.mask.words, sizeof(mask.words)) != 0; }()")
    if name == "ja2_save_group_mark":
        return ("[&] { if (present) mask.words[id/32] |= 1u << (id%32); "
                "else mask.words[id/32] &= ~(1u << (id%32)); "
                "return std::memcmp(mask.words, observed.words, sizeof(mask.words)) != 0; }()")
    if name == "ja2_save_message_scroll":
        return ("[&] { int last = std::max(0, count-visible); "
                "if (action == 2) return observed != uint32_t(last); "
                "int target = action == 0 ? std::min(last, first+lines) : std::max(0, first-lines); "
                "return action > 1 || observed != (target == first ? UINT32_MAX : uint32_t(target)); }()")
    if name in ("ja2_save_world_item_encode", "ja2_save_world_item_decode"):
        encode = name.endswith("_encode")
        runs = ((0, 0, 1), (1, 4, 5), (6, 10, 5), (11, 16, 2))
        if encode:
            init = ("unsigned char input[13], expected[18]{}; "
                    "std::memcpy(input, &fields, sizeof input); ")
            dst, src, actual = "expected", "input", "observed.bytes"
            runs = tuple((wire, dense, n) for dense, wire, n in runs)
        else:
            init = "unsigned char expected[13]{}; "
            dst, src, actual = "expected", "wire.bytes", "&observed"
        copies = "".join(f"std::memcpy({dst}+{d}, {src}+{s}, {n}); "
                         for d, s, n in runs)
        return (f"[&] {{ {init}{copies}"
                f"return std::memcmp({actual}, expected, sizeof expected) != 0; }}()")
    if name == "ja2_save_mail_count":
        return "observed != uint32_t(total >= 0 && uint64_t(count)*6 <= uint32_t(total))"
    if name == "ja2_save_mail_subject":
        return "observed != uint32_t(bytes && !(bytes%2) && bytes <= 256)"
    if name == "ja2_save_mail_body":
        return ("observed.ok != uint32_t(total >= 0 && uint64_t(units)*4 <= uint32_t(total)) || "
                "(observed.ok && (observed.bytes != units*4 || observed.allocation != units*4+4))")
    if name == "ja2_save_mail_decode":
        fields = {"offset": 0, "length": 2, "sender": 4, "date": 8, "id": 12, "first": 16, "second": 20,
                  "third": 24, "fourth": 28, "fifth": 32, "sixth": 36, "read": 40, "fresh": 41,
                  "position": 44, "destination": 48}
        return " || ".join(f"std::memcmp(&observed.{field}, wire.bytes+{offset}, sizeof(observed.{field}))"
                           for field, offset in fields.items())
    if name == "ja2_save_input_capacity":
        return "observed != (bytes <= INT32_MAX ? bytes + 1u : 0u)"
    if name == "ja2_save_input_length":
        return ("observed != (read_ok == 1 && actual == bytes && bytes <= INT32_MAX "
                "? int32_t(bytes) : -1)")
    if name == "ja2_save_load_preflight":
        return ("[&] { uint32_t expected = 0; if (inventory == 1) { "
                "if (profile_available != 1 || (resolution >= 0 && resolution < 2)) expected = 1; "
                "} else if (attachment == 1) expected = 2; "
                "if (!expected && ((squad == 8 && resolution < 2) || (squad == 10 && resolution < 4))) expected = 3; "
                "if (!expected && version < 65 && cheat_enabled != 1) expected = 4; "
                "return observed != expected; }()")
    if name == "ja2_save_header_route":
        return ("observed != (warning ? (value == 2 ? unsigned(tactical != 0) : 6u) : "
                "!value ? unsigned(tactical != 0) : value <= 4 ? value + 1u : 4u)")
    if name == "ja2_save_quick_load":
        return "observed != (!occupied ? 0u : tactical ? 2u : 1u)"
    if name == "ja2_save_fade_pause":
        return "observed != (map ? (paused ? 0u : 1u) : (paused ? 2u : 0u))"
    if name == "ja2_save_retry_schedules":
        return "observed != uint32_t(!retrying && (has_header ? version : previous) < 95)"
    if name == "ja2_save_failure_route":
        return ("observed.resume != uint32_t(preserved && from_game) || "
                "observed.source != (force_generic || (preserved && from_game && !options) ? 0u : "
                "preserved && options ? 2u : 1u)")
    if name == "ja2_save_load_failure_message":
        return ("[&] { uint32_t expected = 0; "
                "if (inventory == 1 && resolution >= 0 && resolution < 2) expected = 1; "
                "else if (inventory == 1 && profile_available != 1) expected = 2; "
                "else if ((squad == 8 && resolution < 2) || (squad == 10 && resolution < 4)) expected = 3; "
                "return observed != expected; }()")
    if name == "ja2_save_tactical_teams":
        return ("[&] { uint32_t status = 0; bool grow = false; uint16_t last[5]; "
                "std::memcpy(last, input.last, sizeof(last)); if (input.networked != 1) { "
                "for (unsigned team = 0; team < 5; ++team) { "
                "const uint16_t difference = std::min<uint16_t>(uint16_t(input.last[team] - input.first[team]), input.total_soldiers); "
                "const int32_t count = std::min<uint16_t>(uint16_t(difference + 1), input.total_soldiers); "
                "const int32_t maximum = int32_t(input.maximum[team]); "
                "if (team && count < maximum) grow = true; else if (count > maximum) { status = team + 1; break; } } "
                "if (!status && grow) for (unsigned team = 0; team < 5; ++team) { "
                "const uint16_t sum = std::min<uint16_t>(uint16_t(input.first[team] + uint16_t(input.maximum[team])), input.total_soldiers); "
                "last[team] = std::min<uint16_t>(uint16_t(sum - 1), input.total_soldiers); } } "
                "return observed.status != status || observed.reserved[0] || observed.reserved[1] || "
                "std::memcmp(observed.last, last, sizeof(last)); }()")
    if name == "ja2_save_inventory_slots":
        return (
            "[&] { "
            "const bool large = wide != 0 || resolution >= 5; "
            "const int expected = zoom != 0 ? (large ? 40 : resolution >= 2 ? 15 : 6) "
            ": (large ? 170 : resolution >= 2 ? 77 : 40); "
            "return observed != expected; }()"
        )
    if name == "ja2_save_pool_pages_encode":
        return (
            "[&] { "
            "for (int i = 0; i < 9; ++i) { "
            "const uint64_t bits = static_cast<uint32_t>(pages.values[i]); "
            "for (int j = 0; j < 4; ++j) { "
            "const uint8_t expected = static_cast<uint8_t>"
            "((bits >> (8 * j)) & 255U); "
            "if (observed.bytes[4 * i + j] != expected) return true; "
            "} } return false; }()"
        )
    if name == "ja2_save_pool_pages_decode":
        return (
            "[&] { "
            "for (int i = 0; i < 9; ++i) { "
            "uint64_t bits = 0; "
            "for (int j = 0; j < 4; ++j) "
            "bits |= uint64_t(wire.bytes[4 * i + j]) << (8 * j); "
            "const int64_t expected = bits < 2147483648ULL "
            "? int64_t(bits) : int64_t(bits) - 4294967296LL; "
            "if (int64_t(observed.values[i]) != expected) return true; "
            "} return false; }()"
        )
    if name == "ja2_save_pool_count_encode":
        return (
            "[&] { "
            "const uint64_t bits = size & 4294967295ULL; "
            "for (int i = 0; i < 4; ++i) { "
            "const uint8_t expected = static_cast<uint8_t>"
            "((bits >> (8 * i)) & 255U); "
            "if (observed.bytes[i] != expected) return true; "
            "} return false; }()"
        )
    if name == "ja2_save_pool_prefix_checked_187":
        return ("observed.complement != ~observed.length || "
                "(observed.length != 0 && (observed.length < 108 || observed.length > input.len))")
    if name == "ja2_save_pool_span_187":
        return ("!input.data || !classes.data || classes.len != 16001 || capacity <= 0 || "
                "observed < 108 || observed > input.len")
    if name == "ja2_save_pool_extent":
        return (
            "[&] { const uint64_t end = modern ? std::min(size, uint64_t(INT32_MAX)) : size; "
            "const uint64_t width = modern ? 27 : legacy_width; "
            "const bool expected = count > 0 && (!modern || size <= UINT32_MAX) && "
            "width != 0 && position <= end && uint64_t(count) <= (end-position)/width; "
            "return observed != uint8_t(expected); }()"
        )
    if name == "ja2_save_pool_read_plan":
        return (
            "[&] { "
            "uint64_t bits = 0; "
            "for (int i = 0; i < 4; ++i) "
            "bits |= uint64_t(wire.bytes[i]) << (8 * i); "
            "const int64_t count = bits < 2147483648ULL "
            "? int64_t(bits) : int64_t(bits) - 4294967296LL; "
            "uint32_t action = 0; int32_t expected_last = 0, expected_slots = 0; "
            "const int64_t lo = -2147483647LL - 1, hi = 2147483647LL; "
            "if (count == 0) { action = 1; } "
            "else if (capacity > 0) { "
            "const int64_t pages = int64_t(last) + 1; "
            "if (pages >= lo && pages <= hi && pages != 0) { "
            "const int64_t old_capacity = count / pages; "
            "if (old_capacity >= lo && old_capacity <= hi) { "
            "if (old_capacity == capacity) { if (count >= 0) action = 2; } "
            "else { "
            "const int64_t new_last = count / int64_t(capacity) + 1; "
            "if (new_last >= lo && new_last <= hi) { "
            "const int64_t slots = new_last * int64_t(capacity); "
            "if (slots >= 0 && slots <= hi) { "
            "action = 3; expected_last = int32_t(new_last); "
            "expected_slots = int32_t(slots); "
            "} } } } } } "
            "return int64_t(observed.count) != count || observed.action != action "
            "|| observed.last != expected_last "
            "|| observed.slots != expected_slots; }()"
        )
    if name == "ja2_save_expand_npc_script":
        return ("[&] { unsigned char expected[40]{}; const auto* p = old.bytes; "
                "std::memcpy(expected, p, 19); std::memcpy(expected+20, p+20, 4); "
                "std::memcpy(expected+26, p+26, 2); int item = p[2] + 256*p[3]; "
                "int grid = -1, dest = p[24] + 256*p[25]; if (dest >= 25600) dest = -1; "
                "if (item >= 32768) { grid = 65536-item; expected[2] = expected[3] = 0; } "
                "std::memcpy(expected+28, &grid, 4); std::memcpy(expected+32, &dest, 4); "
                "return std::memcmp(observed.bytes, expected, 40) != 0; }()")
    if name.endswith("_confirm") and name[:-8] in REPAIR_INPUTS:
        inputs = REPAIR_INPUTS[name[:-8]]
        tests = [f"repairInputs[{i}] != {arg}" for i, arg in enumerate(inputs)]
        if name == "ja2_save_merc_index_confirm":
            tests.append("std::memcmp(&repairOffers, &offers, sizeof offers)")
        return "observed != 1 || savedTables == 256 || repairAction != action || " + " || ".join(tests)
    if name == "ja2_save_merc_intro":
        return "savedTables == 256 || observed != (all == 1 && day >= 3 && !bookmarked && !sent)"
    if name == "ja2_save_cancel_orders":
        return "savedTables == 256 || observed != (version <= 40)"
    if name == "ja2_save_tixa_map":
        return "savedTables == 256 || observed != (version < 122 && !(sci_fi && crepitus))"
    if name == "ja2_save_merc_day":
        return "savedTables == 256 || observed != (version < 123 && last_index <= 6)"
    if name == "ja2_save_merc_index":
        return ("[&] { int n = 0; for (const auto& row : offers.rows) "
                "n += row[0] && (row[1] == 1 || row[2] == 1); "
                "return savedTables == 256 || observed != (day < 30 ? 255 : n ? n-1 : 0); }()")
    if name == "ja2_save_input_flow":
        return ("inputFlowInvalid || (previous == 0 ? (value || observed != 1) : "
                "previous == 1 ? (!value || value > 0x80000000u || observed != 2) : "
                "previous == 2 ? (value != 1 || observed != 3) : "
                "previous != 3 || value != inputFlowCapacity - 1 || observed != 4)")
    if name == "ja2_save_input_flow_confirm":
        return "inputFlowInvalid || observed != 1"
    if name == "ja2_save_header_flow":
        return ("headerFlowInvalid || (previous == 0 ? (value || observed != 1) : "
                "previous == 1 ? (value != 1 || observed != 2) : "
                "previous == 2 ? (value != 2 || observed != 3) : "
                "previous != 3 || value != 1 || observed != 5)")
    if name == "ja2_save_header_flow_confirm":
        return "headerFlowInvalid || observed != 1"
    if name == "ja2_save_gate_step":
        return ("gateInvalid || (previous == 0 ? (value > 255 || observed != (value == 1 ? 10u : 11u)) : "
                "previous == 10 || previous == 11 ? (value || observed != 12) : "
                "previous == 12 || previous == 13 ? (value != 1 || observed != previous + 1) : "
                "previous != 14 || value || observed != 15)")
    if name == "ja2_save_gate_step_confirm":
        return "gateInvalid || observed != 1"
    if name == "ja2_save_prefix_step":
        return "prefixInvalid || version != 187 || accepted != 1 || previous > 5 || observed != previous + 1"
    if name == "ja2_save_prefix_step_confirm":
        return "prefixInvalid || version != 187 || accepted != 1 || candidate != previous + 1 || observed != 1"
    if name == "ja2_save_chain_step":
        return "chainInvalid || version != 187 || accepted != 1 || previous > 20 || observed != previous + 1"
    if name == "ja2_save_chain_step_confirm":
        return "chainInvalid || version != 187 || accepted != 1 || candidate != previous + 1 || observed != 1"
    if name == "ja2_save_handoff_step":
        return ("handoffInvalid || initial > total || previous > 2 || accepted > 1 || "
                "(!accepted && previous != 2) || observed != (accepted ? previous + 1 : 0)")
    if name == "ja2_save_handoff_step_confirm":
        return "handoffInvalid || observed != 1"
    if name == "ja2_save_writer_tail_plan":
        return ("writerTailInvalid || [&]{ const uint8_t expected[] = {1,2,3,4,5,0,6,7,8,9,10}; "
                "return std::memcmp(expected, observed.next, sizeof expected) != 0; }()")
    if name == "ja2_save_writer_tail_plan_confirm":
        return "writerTailInvalid || observed != 1"
    if name == "ja2_save_writer_campaign_plan":
        return ("writerCampaignInvalid || [&]{ const uint8_t expected[] = {1,10,11,4,5,6,7,8,9,0,2,12,3,13,14,15,15,16,17,18,19,19}; "
                "return std::memcmp(expected, observed.next, sizeof expected) != 0; }()")
    if name == "ja2_save_writer_campaign_plan_confirm":
        return "writerCampaignInvalid || observed != 1"
    if name == "ja2_save_writer_postal_plan":
        return ("writerPostalInvalid || [&]{ const uint8_t expected[] = {1,11,12,13,14,15,16,17,18,19,0,2,3,4,5,6,7,8,9,10,20,21,22,23,24,25,26,27,28,28}; "
                "return std::memcmp(expected, observed.next, sizeof expected) != 0; }()")
    if name == "ja2_save_writer_postal_plan_confirm":
        return "writerPostalInvalid || observed != 1"
    if name == "ja2_save_writer_combat_plan":
        return ("writerCombatInvalid || [&]{ const uint8_t expected[] = {1,11,12,13,14,15,16,17,18,19,20,2,3,4,5,6,7,8,9,10,0,21,22,23,24,25,26,27,28,29,30}; "
                "return std::memcmp(expected, observed.next, sizeof expected) != 0; }()")
    if name == "ja2_save_writer_combat_plan_confirm":
        return "writerCombatInvalid || observed != 1"
    if name == "ja2_save_writer_militia_plan":
        return ("writerMilitiaInvalid || [&]{ const uint8_t expected[] = {1,11,12,13,14,15,16,17,18,19,20,2,3,4,5,6,7,8,9,10,21,0,22,23,24,25,26,27,28,29,30,31}; "
                "return std::memcmp(expected, observed.next, sizeof expected) != 0; }()")
    if name == "ja2_save_writer_militia_plan_confirm":
        return "writerMilitiaInvalid || observed != 1"
    if name == "ja2_save_writer_quest_plan":
        return ("writerQuestInvalid || [&]{ const uint8_t expected[] = {1,10,11,12,13,14,15,16,17,18,2,3,19,20,6,7,8,9,0,4,5,21,22,23,24,25,26,27,28,29}; "
                "return std::memcmp(expected, observed.next, sizeof expected) != 0; }()")
    if name == "ja2_save_writer_quest_plan_confirm":
        return "writerQuestInvalid || observed != 1"
    if name == "ja2_save_writer_laptop_plan":
        return ("writerLaptopInvalid || [&]{ const uint8_t expected[] = {1,10,11,12,13,14,15,16,17,18,2,19,4,20,6,7,8,9,21,3,5,0,22,23,24,25,26,27,28,29,30}; "
                "return std::memcmp(expected, observed.next, sizeof expected) != 0; }()")
    if name == "ja2_save_writer_laptop_plan_confirm":
        return "writerLaptopInvalid || observed != 1"
    if name == "ja2_save_writer_prefix_plan":
        return ("writerPrefixInvalid || [&]{ const uint8_t expected[] = {1,2,3,4,5,6,7,8,9,0,10,11,12}; "
                "return std::memcmp(expected, observed.next, sizeof expected) != 0; }()")
    if name == "ja2_save_writer_prefix_plan_confirm":
        return "writerPrefixInvalid || observed != 1"
    if name == "ja2_save_writer_fixed_plan":
        return ("writerFixedInvalid || [&]{ const uint8_t expected[] = {0,244,2,1,2,0,2,2,0,3,1,0,4,24,30,5,12,15,6,12,15,7,12,15,8,136,0}; "
                "return std::memcmp(expected, observed.pieces, sizeof expected) != 0; }()")
    if name == "ja2_save_writer_fixed_plan_confirm":
        return "writerFixedInvalid || observed != 1"
    if name == "ja2_save_writer_tables_plan":
        return ("writerTablesInvalid || [&]{ const uint8_t expected[] = {0,248,7,3,4,0,4,0,4,1,20,5,2,252,62}; "
                "return std::memcmp(expected, observed.pieces, sizeof expected) != 0; }()")
    if name == "ja2_save_writer_tables_plan_confirm":
        return "writerTablesInvalid || observed != 1"
    if name == "ja2_save_return_plan":
        return ("saveReturnInvalid || [&]{ const uint8_t expected[] = {"
                "1,2,3,4,5,6,7,8,9,10,17,12,13,14,15,16,17,18,19,20,21,22,17,14,19}; "
                "return std::memcmp(expected, observed.next, sizeof expected) != 0; }()")
    if name == "ja2_save_return_plan_confirm":
        return "saveReturnInvalid || observed != 1"
    if name == "ja2_save_header_sector_plan":
        return ("headerSectorInvalid || [&]{ const uint8_t expected[] = {"
                "1,2,0,4,5,6,0,8,9,10,11,12,13,0,8,16,17,18,13,16,3,7,0,15,14,2,19}; "
                "return std::memcmp(expected, observed.next, sizeof expected) != 0; }()")
    if name == "ja2_save_header_sector_plan_confirm":
        return "headerSectorInvalid || observed != 1"
    if name == "ja2_save_description_plan":
        return ("descriptionInvalid || [&]{ const uint8_t expected[] = {"
                "uint8_t(id == 0 ? 1 : 5),2,4,4,5,6,0,3,0}; "
                "return std::memcmp(expected, observed.next, sizeof expected) != 0; }()")
    if name == "ja2_save_description_plan_confirm":
        return "descriptionInvalid || observed != 1"
    if name == "ja2_save_header_state_plan":
        return ("headerStateInvalid || [&]{ constexpr uint8_t expected[] = {"
                "1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,18,17,18,19,20,21,0,8,16}; "
                "return std::memcmp(expected, observed.next, sizeof expected) != 0; }()")
    if name == "ja2_save_header_state_plan_confirm":
        return "headerStateInvalid || observed != 1"
    if name == "ja2_save_entry_plan":
        return ("saveEntryInvalid || [&]{ uint8_t expected[] = {"
                "2,17,3,4,5,6,7,10,11,11,11,12,13,14,15,16,17,18,22,22,22,22,23,24,0,7,"
                "22,22,22,22,22,19,22,22,22,20,22,22,22,22,22,22,22,21,22}; "
                "if (id > 255 || id == 247) expected[0] = 1; "
                "if (id >= 1 && id <= 5) expected[7] = 8; else if (id == 248) expected[7] = 9; "
                "return std::memcmp(expected, observed.next, sizeof expected) != 0; }()")
    if name == "ja2_save_entry_plan_confirm":
        return "saveEntryInvalid || observed != 1"
    if name == "ja2_save_load_return_plan":
        return ("loadReturnPlanInvalid || [&]{ constexpr uint8_t expected[] = {"
                "1,2,3,4,5,6,7,8,9,10,10,11,11,11,11,11,11,10}; "
                "return std::memcmp(observed.next, expected, sizeof expected); }()")
    if name == "ja2_save_load_return_plan_confirm":
        return "loadReturnPlanInvalid || observed != 1"
    if name == "ja2_save_section_final_plan":
        return ("sectionFinalPlanInvalid || [&]{ constexpr uint8_t expected[] = {"
                "1,2,3,4,5,6,7,8,9,10,11,12,0,15,15,16,0,16,13,14,11}; "
                "return std::memcmp(observed.next, expected, sizeof expected); }()")
    if name == "ja2_save_section_final_plan_confirm":
        return "sectionFinalPlanInvalid || observed != 1"
    if name == "ja2_save_key_mines_plan":
        return ("keyMinesPlanInvalid || [&]{ constexpr uint8_t expected[] = {"
                "1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,0,32,32,32,32,32,32,33,0,26,33,27,28,29,30,31}; "
                "return std::memcmp(observed.next, expected, sizeof expected); }()")
    if name == "ja2_save_key_mines_plan_confirm":
        return "keyMinesPlanInvalid || observed != 1"
    if name == "ja2_save_quest_npc_plan":
        return ("questNpcPlanInvalid || [&]{ constexpr uint8_t expected[] = {"
                "1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,0,26,26,26,26,26,27,0,9,21,22,23,24,25,28}; "
                "return std::memcmp(observed.next, expected, sizeof expected); }()")
    if name == "ja2_save_quest_npc_plan_confirm":
        return "questNpcPlanInvalid || observed != 1"
    if name == "ja2_save_group_maps_plan":
        return ("groupMapsPlanInvalid || [&]{ constexpr uint8_t expected[] = {"
                "1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,0,24,24,24,25,0,21,22,23,25}; "
                "return std::memcmp(observed.next, expected, sizeof expected); }()")
    if name == "ja2_save_group_maps_plan_confirm":
        return "groupMapsPlanInvalid || observed != 1"
    if name == "ja2_save_soldier_mail_plan":
        return ("soldierMailPlanInvalid || [&]{ constexpr uint8_t expected[] = {"
                "1,2,3,4,5,6,7,8,9,10,11,12,13,14,0,18,18,18,19,0,15,19,16,17}; "
                "return std::memcmp(observed.next, expected, sizeof expected); }()")
    if name == "ja2_save_soldier_mail_plan_confirm":
        return "soldierMailPlanInvalid || observed != 1"
    if name == "ja2_save_event_prefix_plan":
        return ("eventPlanInvalid || [&]{ constexpr uint8_t expected[] = {"
                "4,14,21,2,3,7,22,1,9,5,11,13,22,15,10,19,18,22,0,20,16,8,6,12,17}; "
                "return std::memcmp(observed.next, expected, sizeof expected); }()")
    if name == "ja2_save_event_prefix_plan_confirm":
        return "eventPlanInvalid || observed != 1"
    if name == "ja2_save_tactical_clock_plan":
        return "clockPlanInvalid || observed != 0xd3a6cdb98105d427ULL"
    if name == "ja2_save_tactical_clock_plan_confirm":
        return "clockPlanInvalid || observed != 1"
    if name == "ja2_save_inventory_init_plan":
        return "initInvalid || observed != 0x37514862u"
    if name == "ja2_save_inventory_init_plan_confirm":
        return "initInvalid || observed != 1"
    if name == "ja2_save_teardown_plan":
        return "teardownInvalid || observed != 0x365be790812afc4dULL"
    if name == "ja2_save_teardown_plan_confirm":
        return "teardownInvalid || observed != 1"
    if name == "ja2_save_pool_route":
        return "routeInvalid || selected > 1 || observed != selected + 1"
    if name == "ja2_save_pool_route_confirm":
        return "routeInvalid || observed != 1"
    if name == "ja2_save_pool_step":
        return ("poolInvalid || field > 3 || observed != "
                "(field == 0 ? value == 187 : field == 1 ? value == 0 : value != 0)")
    if name == "ja2_save_pool_step_confirm":
        return "poolInvalid || observed != 1"
    if name.removesuffix("_confirm") in ENTRY_INPUTS:
        expected = {
            "ja2_save_entry_alternate": "(alternate != 0)",
            "ja2_save_entry_world": "(world_loaded != 0 || version < 50)",
            "ja2_save_entry_sector": "(x != 0 && y != 0)",
            "ja2_save_entry_heli": "(coordinate == -1)",
        }.get(name, "1")
        return f"entryPhase == 256 || observed != {expected}"
    if name == "ja2_save_restore_sector":
        return "savedTables == 256 || observed != (world_loaded != 0 || version < 50)"
    if name == "ja2_save_restore_light":
        return "observed != (level == 0)"
    if name == "ja2_save_end_load":
        return "observed != (flags & 0xfeffffffu)"
    if name == "ja2_save_restore_lock":
        return "observed != (attack_count > 1)"
    if name == "ja2_save_restore_visibility":
        return "observed != (flags & 0xffffffafu)"
    if name == "ja2_save_pending_teams":
        return "observed != ((flags & 0x40000u) != 0)"
    if name == "ja2_save_relocate_pilot":
        return "observed != (version >= 61 && version <= 65 && !set_up)"
    if name == "ja2_save_pilot_location":
        return ("observed != (draw == 0 ? 527 : draw == 1 ? 1294 : draw == 2 ? 1036 : "
                "draw == 3 ? 784 : 0)")
    if name == "ja2_save_legacy_mercs":
        return ("observed != ((version < 68 ? 1 : 0) | (version < 73 && site_went_down ? 2 : 0) | "
                "(version < 77 ? 4 : 0))")
    if name == "ja2_save_refuel_sites":
        return "observed != (version <= 89)"
    if name == "ja2_save_speck_payments":
        return "observed != (version < 91)"
    if name == "ja2_save_raid_start":
        return "observed != (version < 178 ? 420 : 65535)"
    if name == "ja2_save_resume_plan":
        return ("savedTables == 256 || (phase == 1 && value) || observed != (phase == 1 ? 0x030201ULL : "
                "phase == 2 ? (value == 5 ? 0x07060504ULL : 0x0706ULL) : "
                "phase == 3 ? (value ? 8ULL : 9ULL) : "
                "(value & 0x40000 ? 0x0e0d0c0bULL : 0x0e0d0c0b0aULL))")
    if name == "ja2_save_resume_plan_confirm":
        return "savedTables == 256 || observed != 1 || resumeValue != value || resumePlan != candidate"
    if name.endswith("_confirm") and name.removesuffix("_confirm") in REINFORCE_INPUTS:
        return "savedTables == 256 || observed != 1"
    if name == "ja2_save_inventory_load":
        return "savedTables == 256 || observed != (!enabled ? 0 : !completed ? 1 : result ? 0 : 2)"
    if name == "ja2_save_reinforcement_bound":
        return "savedTables == 256 || observed != (pending ? spread + 1u : 0u)"
    if name == "ja2_save_reinforcement_turn":
        return "savedTables == 256 || observed != turn + minimum / 2u + draw"
    if name == "ja2_save_player_control":
        return "savedTables == 256 || observed != (boxing ? 0 : 0x100000000ULL + (status & 0xffffffdfu))"
    if name == "ja2_save_drop_disguise":
        return "savedTables == 256 || observed != ((flags & 44u) && (!new_traits || (status & 0x9000u)))"
    if name == "ja2_save_final_action_confirm":
        return "observed != 1 || savedTables == 256 || finalVersion != version || finalAction != action"
    if name == "ja2_save_final_action":
        return ("savedTables == 256 || step < 1 || step > 3 || observed != (step == 2 ? (version < 168 ? 90 : 0) : "
                "version >= (step == 1 ? 164u : 166u))")
    if name == "ja2_save_campaign_block_confirm":
        return "observed != 1 || savedTables == 256 || campaignVersion != version || campaignAction != action"
    if name == "ja2_save_campaign_block":
        return ("[&] { static constexpr unsigned first[]{113,113,114,124,126,127,128,130,148,150,157}; "
                "return savedTables == 256 || block < 1 || block > 11 || observed != (version >= first[block-1] && "
                "(block!=2 || version<180) && (block!=4 || version<144)); }()")
    if name == "ja2_save_leave_action":
        return ("field < 1 || field > 3 || observed != (field == 1 ? (value <= 1 ? value + 1 : 0) : "
                "field == 2 ? (value && value <= 1000 ? 3 : 0) : value < 255 ? 4 : 0)")
    if name == "ja2_save_delivery_action":
        return ("[&] { const unsigned actions[]{version<61?0u:version<84?1u:2u, version<62?3u:0u, "
                "version>=67?4u:0u, version>=70?5u:0u, version<=73?6u:0u, version>=85?7u:0u, "
                "version<85?8u:0u, header>=106?9u:0u}; "
                "return step < 1 || step > 8 || observed != actions[step-1]; }()")
    if name == "ja2_save_section_action":
        return ("[&] { static constexpr unsigned first[]{21,22,0,24,24,24,24,25,27,28,31,37,38,39,51,53,58,59}; "
                "if (section < 1 || section > 18) return true; "
                "bool checked = section==2 || section==3 || section==4 || section==5 || section==8 || section==11 || section==12 || section==14; "
                "return observed != (version < first[section-1] ? (section==17 ? 3 : 0) : "
                "section==18 ? 4 : checked ? 2 : 1); }()")
    if name == "ja2_save_mine_records_confirm":
        return ("observed != 1 || savedTables == 256 || mineCount != count || "
                "mineRecords != records || mineWidth != width || mineNext != next")
    if name == "ja2_save_mine_records":
        return ("table < 1 || table > 3 || observed.count != (count < 0 ? 0u : unsigned(count)) || "
                "observed.bytes_per_record != (table == 1 ? 52 : table == 2 ? 4 : 8) || "
                "observed.next_table != (table == 3 ? 0 : table + 1)")
    if name == "ja2_save_general_layout":
        return ("observed.extended != (version >= 116) || observed.refuel_sites != (version < 155 ? 2 : 30) || "
                "observed.logical_gap != (version < 155 ? 28 : 0)")
    if name == "ja2_save_general_restore":
        return ("observed.screen != ((screen == 5 || screen == 10) ? screen : 9u) || "
                "observed.meanwhile_flags != (version < 71 ? old_flags : flags)")
    if name == "ja2_save_dealer_item":
        return ("savedTables != 3 || !item || item >= 16001 || item >= limit || !number || "
                "ammo > 1 || (!ammo && shots) || observed != (ammo ? int16_t(shots) : condition)")
    if name == "ja2_save_dealer_status_count":
        return "observed != (version < 54 ? 17 : version < 55 ? 18 : version < 102 ? 19 : version < 167 ? 40 : 80)"
    if name == "ja2_save_table_layout":
        return ("[&] { unsigned limit = table == 0 ? (version < 153 ? 64 : 255) : "
                "table == 1 ? (version < 75 ? 25 : 0) : (version < 76 ? 500 : 0); "
                "return table > 2 || observed.limit != limit || "
                "observed.fixed != (table == 0 ? limit : unsigned(table == 1 && version < 37)); }()")
    if name == "ja2_save_npc_replacement":
        return ("[&] { const unsigned n = version < 111 ? 170 : 255; "
                "const unsigned s = !backup && version >= 56 ? 20 : 0; "
                "return backup > 1 || (!backup && version < 44) || profiles != n || sectors != s || "
                "observed != (backup ? 3 : s ? 2 : 1); }()")
    if name == "ja2_save_npc_quotes":
        return ("[&] { unsigned skip = 0; for (unsigned v : {88,89,90,92,93,94,95,96,97,98,149}) "
                "skip += backup || version >= v; return backup > 1 || observed.first_refresh != skip || "
                "observed.profiles != (!backup && version < 44 ? 1284 : version < 111 ? 170 : 255) || "
                "observed.sectors != (!backup && version >= 56 ? 20 : 0); }()")
    if name == "ja2_save_knowledge_bytes":
        return ("[&] { const unsigned widths[] = {version < 125 ? 30u : 255u, 500, "
                "version < 171 ? 0u : 4000u, 14124, 1648656, 1648656, 1648656, 14124, 14124, 11, 11}; "
                "return field >= 11 || observed != widths[field]; }()")
    if name == "ja2_save_restore_next":
        return ("phase != restorePhase || phase > 3 || success != 1 || (phase && size != restoreSize) || "
                "(phase == 0 && restoredFiles + 1 != embeddedPrefixes) || "
                "observed != (!phase && !size ? 3u : phase + 1u)")
    if name == "ja2_save_file_next":
        return ("pendingFile || file != (calls_ja2_save_file_next.load() - 1) % 5 + 1 || restored != 1 || buffer_failed || "
                "restorePhase || restoredFiles != embeddedPrefixes || "
                "observed != (file < 3 ? file + 1 : 6)")
    if name == "ja2_save_file_next_confirm":
        return ("!pendingFile || pendingFile != file || restored != 1 || buffer_failed || "
                "candidate != pendingAction || observed != 1 || restorePhase || restoredFiles != embeddedPrefixes")
    if name == "ja2_save_embedded_step":
        return ("observed != (event == 0 ? unsigned(size != 0) : "
                "event == 1 && transferred != 4 ? 0u : event == 1 || event == 2 ? (size ? 2u : 4u) : "
                "transferred != size ? 0u : event == 3 ? 3u : event == 4 ? 4u : 0u)")
    if name == "ja2_save_section_action_confirm":
        return ("observed != 1 || savedTables == 256 || sectionVersion != version || "
                "sectionAction != candidate")
    if name in ("ja2_save_schedule_load_confirm", "ja2_save_schedule_publication_confirm",
                "ja2_save_sector_file_confirm", "ja2_save_knowledge_bytes_confirm",
                "ja2_save_npc_quotes_confirm", "ja2_save_npc_replacement_confirm",
                "ja2_save_table_layout_confirm", "ja2_save_dealer_item_confirm", "ja2_save_dealer_status_count_confirm",
                "ja2_save_general_layout_confirm", "ja2_save_general_restore_confirm",
                "ja2_save_tactical_teams_confirm", "ja2_save_option_source_confirm", "ja2_save_load_preflight_confirm",
                "ja2_save_load_failure_message_confirm"):
        expected = status_test(name.removesuffix("_confirm")).replace("observed", "candidate")
        return "observed != 1 || " + expected
    if name in ("ja2_save_fixed_span_confirm", "ja2_save_event_span_confirm"):
        expected = status_test(name.removesuffix("_confirm")).replace("observed", "candidate")
        return "observed != 1 || !candidate || " + expected
    if name in ("ja2_save_option_source_checked", "ja2_save_load_preflight_checked",
                "ja2_save_load_failure_message_checked",
                "ja2_save_fixed_span_checked", "ja2_save_event_span_checked",
                "ja2_save_laptop_span_checked",
                "ja2_save_embedded_step_checked", "ja2_save_restore_next_checked",
                "ja2_save_soldier_slot_checked", "ja2_save_soldier_keys_checked",
                "ja2_save_profile_count_checked", "ja2_save_profile_action_checked"):
        expected = status_test(name.removesuffix("_checked")).replace("observed", "observed.value")
        return "observed.value != observed.copy || observed.complement != ~observed.value || " + expected
    if name == "ja2_save_soldier_slot":
        return "observed != (!active ? 0u : version < 83 ? 15u : version < 94 ? 13u : version < 99 ? 9u : 1u)"
    if name == "ja2_save_soldier_keys":
        return "observed != (!present ? 0u : version < 153 ? 64u : 255u)"
    if name == "ja2_save_soldier_checked_prefix_187":
        return ("soldierPreviousPending || !input.data || !classes.data || classes.len != 16001 || "
                "observed.complement != ~observed.length || observed.length < 1284 || observed.length > input.len || "
                "observed.checks_complement != ~observed.checks || (observed.checks >> 32) || "
                "(observed.checks & 65535) > 1284 || "
                "((observed.checks >> 16) & 65535) != (observed.checks & 65535)")
    if name in {"ja2_save_soldier_prefix_187", "ja2_save_soldier_body_prefix_187"}:
        return ("!input.data || !classes.data || classes.len != 16001 || "
                "observed.complement != ~observed.length || !observed.length || observed.length > input.len")
    if name == "ja2_save_soldier_body_187":
        return ("!input.data || !classes.data || classes.len != 16001 || "
                "observed < 5023 || observed > input.len")
    if name == "ja2_save_soldier_target_187":
        return "raw >= 1284 || observed != raw"
    if name == "ja2_save_soldier_target_187_checked":
        return ("observed.slot != raw || observed.slot >= 1284 || observed.copy != observed.slot || "
                "observed.complement != uint16_t(~observed.slot)")
    if name == "ja2_save_soldier_span_187":
        return ("!input.data || !lbe_classes.data || lbe_classes.len != 16001 || "
                "observed < 1284 || observed > input.len")
    if name == "ja2_save_file_mail_span_187":
        return "!input.data || observed < 16 || observed > input.len"
    if name == "ja2_save_file_mail_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || observed.length < 16 || observed.length > input.len"
    if name == "ja2_save_strategic_span_187":
        return "!input.data || observed < 61717 || observed > input.len"
    if name == "ja2_save_strategic_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || observed.length < 61717 || observed.length > input.len"
    # Game success requires the preceding complete strategy. Isolated parser
    # success at smaller offsets remains valid, but is not a regular load status.
    if name == "ja2_save_map_knowledge_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || maps < 61717 || maps > input.len || observed.length < 4993117 || observed.length > input.len - maps"
    if name == "ja2_save_map_knowledge_span_187":
        return "!input.data || maps < 61717 || maps > input.len || observed < 4993117 || observed > input.len - maps"
    if name == "ja2_save_dialogue_span_187":
        return "!input.data || observed < 4374 || observed > input.len"
    if name == "ja2_save_dialogue_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || observed.length < 4374 || observed.length > input.len"
    if name == "ja2_save_dealer_span_187":
        return "!input.data || !classes.data || classes.len != 16001 || observed < 3841604 || observed > input.len"
    if name == "ja2_save_dealer_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || !classes.data || classes.len != 16001 || observed.length < 3841604 || observed.length > input.len"
    if name == "ja2_save_general_span_187":
        return "!input.data || observed < 4182 || observed > input.len"
    if name == "ja2_save_general_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || observed.length < 4182 || observed.length > input.len"
    if name == "ja2_save_physics_step":
        return "savedTables != 13 || count > 50 || ready > count || observed != (ready == count ? 50 : ready)"
    if name == "ja2_save_flight_span_187":
        return "!input.data || !classes.data || classes.len != 16001 || observed < 8 || observed > input.len"
    if name == "ja2_save_flight_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || !classes.data || classes.len != 16001 || observed.length < 8 || observed.length > input.len"
    if name == "ja2_save_turn_span_187":
        return "!input.data || observed != 2726 || observed > input.len"
    if name == "ja2_save_turn_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || observed.length != 2726 || observed.length > input.len"
    if name == "ja2_save_explosion_span_187":
        return "!input.data || observed < 488 || observed > 4488 || (observed - 488) % 40 != 0 || observed > input.len"
    if name == "ja2_save_explosion_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || observed.length < 488 || observed.length > 4488 || (observed.length - 488) % 40 != 0 || observed.length > input.len"
    if name == "ja2_save_garrison_links":
        return ("!links.data || links.len != 256 || !count || count > 256 || repair_n7 > 1 || observed != 256 || "
                "(calls_ja2_save_garrison_links.load() % 2 ? savedTables != 0 || repair_n7 : savedTables != 19)")
    if name == "ja2_save_garrison_count":
        return ("saved < 0 || patrols < 0 || patrols > 50 || definitions > 60 || !observed || "
                "observed != ((saved > initial ? saved : initial) > 256 ? 256 : (saved > initial ? saved : initial)) || "
                "savedTables != 19")
    if name == "ja2_save_garrison_links_checked":
        return ("observed.complement != uint16_t(~observed.value) || !links.data || links.len != 256 || !count || count > 256 || repair_n7 > 1 || observed.value != 256 || "
                "(calls_ja2_save_garrison_links_checked.load() % 2 ? savedTables != 0 || repair_n7 : savedTables != 19)")
    if name == "ja2_save_garrison_count_checked":
        return ("observed.complement != uint16_t(~observed.value) || saved < 0 || patrols < 0 || patrols > 50 || definitions > 60 || !observed.value || "
                "observed.value != ((saved > initial ? saved : initial) > 256 ? 256 : (saved > initial ? saved : initial)) || "
                "savedTables != 19")
    if name in ("ja2_save_strategic_ai_prefix_checked_187", "ja2_save_strategic_ai_prefix_recheck_187"):
        return ("savedTables != 0 || !input.data || definitions > 60 || "
                "observed.length_complement != ~observed.length || "
                "observed.garrison_count_complement != uint16_t(~observed.garrison_count) || "
                "!observed.garrison_count || observed.garrison_count > 256 || "
                "observed.length < 22069u + observed.garrison_count || "
                "observed.length > 22119u + observed.garrison_count || observed.length > input.len")
    if name == "ja2_save_strategic_ai_span_187":
        return "!input.data || definitions > 60 || observed < 22070 || observed > 22375 || observed > input.len"
    if name == "ja2_save_cursor_source":
        return ("savedTables != 23 || active > 1 || (active ? (soldier >= 1284 || (slot >= 55 && slot != 255) || "
                "!item || !number || observed != slot) : observed != 256)")
    if name == "ja2_save_cursor_span_187":
        return "!input.data || !classes.data || classes.len != 16001 || observed < 23437 || observed > input.len"
    if name == "ja2_save_cursor_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || !classes.data || classes.len != 16001 || observed.length < 23437 || observed.length > input.len"
    if name == "ja2_save_backup_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || observed.length % 8 || observed.length < (retry ? 16776u : 392u) || observed.length > (retry ? 543096u : 526712u) || observed.length > input.len"
    if name == "ja2_save_backup_span_187":
        return "!input.data || observed % 8 || observed < (retry ? 16776u : 392u) || observed > (retry ? 543096u : 526712u) || observed > input.len"
    if name == "ja2_save_order_bytes_checked":
        return ("observed.complement != ~observed.value || count < 0 || size_t(count) > SIZE_MAX / 824 || "
                "observed.value != size_t(count) * 824 || savedTables != 33")
    if name == "ja2_save_renewal_count_checked":
        return ("observed.complement != uint16_t(~observed.value) || slots > capacity || active > slots || "
                "observed.value != active || savedTables != 30")
    if name == "ja2_save_order_bytes":
        return ("count < 0 || size_t(count) > SIZE_MAX / 824 || observed != size_t(count) * 824 || "
                "savedTables != 33")
    if name == "ja2_save_renewal_count":
        return ("slots > capacity || active > slots || observed != active || "
                "savedTables != 30")
    if name == "ja2_save_delivery_span_187":
        return "!input.data || !classes.data || classes.len != 16001 || slots > capacity || observed < 1315u + 4u * slots || observed > input.len"
    if name == "ja2_save_delivery_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || !classes.data || classes.len != 16001 || slots > capacity || observed.length < 1315u + 4u * slots || observed.length > input.len"
    if name == "ja2_save_postal_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || !tables.data || tables.len != 9216 || observed.length < 12 || observed.length % 4 != 0 || observed.length > input.len"
    if name == "ja2_save_postal_span_187":
        return "!input.data || !tables.data || tables.len != 9216 || observed < 12 || observed % 4 != 0 || observed > input.len"
    # Count successful game transitions, not parser correctness: a correct
    # rejection of a short view must not count as a successful load.
    if name == "ja2_save_campaign_prefix_checked_187":
        return "observed.complement != ~observed.length || briefing > 1 || observed.length != (briefing ? 99696u : 75216u) || observed.length > remaining"
    if name == "ja2_save_campaign_span_187":
        return "briefing > 1 || observed != (briefing ? 99696u : 75216u) || observed > remaining"
    if name == "ja2_save_history_span_187":
        return "!input.data || observed < 528 || observed % 4 != 0 || observed > input.len"
    if name == "ja2_save_history_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || observed.length < 528 || observed.length % 4 != 0 || observed.length > input.len"
    if name == "ja2_save_division_span_187":
        return "!input.data || observed < 56 || (observed - 56) % 12 != 0 || observed > 393272 || observed > input.len"
    if name == "ja2_save_division_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || observed.length < 56 || (observed.length - 56) % 12 != 0 || observed.length > 393272 || observed.length > input.len"
    if name == "ja2_save_militia_span_187":
        return "!input.data || observed < 4 || (observed - 4) % 8 != 0 || observed > input.len"
    if name == "ja2_save_militia_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || observed.length < 4 || (observed.length - 4) % 8 != 0 || observed.length > input.len"
    if name == "ja2_save_rebel_events_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || observed.length != input.len || observed.length < 4 || (observed.length - 4) % 32 != 0"
    if name == "ja2_save_rebel_prefix_checked_187":
        return "observed.complement != ~observed.length || !input.data || observed.length != 1996 || observed.length > input.len"
    if name == "ja2_save_rebel_events_187":
        return "!input.data || observed != input.len || observed < 4 || (observed - 4) % 32 != 0"
    if name == "ja2_save_rebel_span_187":
        return "!input.data || observed != 1996 || observed > input.len"
    if name == "ja2_save_soldier_path_count":
        return "std::memcmp(&observed, wire.bytes, 4) != 0"
    if name == "ja2_save_soldier_waypoint":
        return ("std::memcmp(&observed.sector, wire.bytes, 4) || "
                "std::memcmp(&observed.eta, wire.bytes + 4, 4) || observed.speed != wire.bytes[8]")
    if name == "ja2_save_nested_minimum":
        return ("kind > 3 || observed != (count < 0 || (kind == 0 && count > 55) || "
                "(kind == 1 && (count >= 512 || count < number || (!count && item))) || "
                "(kind == 3 && count > 12) ? UINT64_MAX : "
                "uint64_t(count) * (kind == 0 ? 0u : kind == 1 ? 52u : 9u))")
    if name == "ja2_save_profile_items":
        return ("[&] { int32_t count; std::memcpy(&count, wire.bytes, sizeof(count)); "
                "return observed != (count >= 0 && uint32_t(count) <= remaining / 12 ? count : -1); }()")
    if name == "ja2_save_profile_item":
        fields = {"item": 0, "status": 4, "number": 8}
        return " || ".join(f"std::memcmp(&observed.{field}, wire.bytes+{offset}, sizeof(observed.{field}))"
                           for field, offset in fields.items())
    if name == "ja2_save_profile_checksum_187":
        return ("!input.data || input.len < 7429 || (input.len - 7429) % 12 || "
                "[&] { uint32_t saved; std::memcpy(&saved, input.data + 900, 4); return observed != saved; }()")
    if name == "ja2_save_profile_prefix_checked":
        return "observed.copy != observed.value || observed.complement != ~observed.value || version != 187 || observed.value != 924"
    if name == "ja2_save_profile_span_checked":
        return ("observed.copy != observed.value || observed.complement != ~observed.value || version != 187 || count < 0 || available < 7429 || "
                "size_t(count) > (available - 7429) / 12 || observed.value != 7429 + size_t(count) * 12")
    if name == "ja2_save_profile_prefix":
        return "version != 187 || observed != 924"
    if name == "ja2_save_profile_span":
        return ("version != 187 || count < 0 || available < 7429 || "
                "size_t(count) > (available - 7429) / 12 || observed != 7429 + size_t(count) * 12")
    if name == "ja2_save_opinion_columns":
        return "observed != (version < 156 ? 0u : version == 156 ? 3u : version < 163 ? 5u : 6u)"
    if name == "ja2_save_expand_opinion":
        return ("[&] { for (unsigned i = 0; i < 6; ++i) "
                "if (observed.words[i] != ((columns == 3 || columns == 5) && i < columns ? row.words[i] : 0u)) "
                "return true; return false; }()")
    if name == "ja2_save_profile_count":
        return "observed != (version < 111 ? 170u : 255u)"
    if name == "ja2_save_profile_action":
        return "observed != (version < 173 ? 6u : version < 180 ? 4u : 0u) + unsigned(life <= 0)"
    if name == "ja2_save_option_source":
        return "observed != (version < 102 ? 0u : version < 120 ? 1u : 2u)"
    if name == "ja2_save_fixed_span":
        return ("status != 756 || sector != 5 || clock != 62 || "
                "observed != (version < 110 ? 819 : 823)")
    if name == "ja2_save_event_span":
        return ("[&] { if (!width || available < sizeof(count) || count > (available - sizeof(count)) / width) "
                "return observed != 0; return observed != sizeof(count) + size_t(count) * width; }()")
    if name == "ja2_save_laptop_span":
        return ("[&] { if (!header || !order_width || !payout_width || header > available) return observed != 0; "
                "size_t left = available - header; "
                "if (orders_used) { if (orders > left / order_width) return observed != 0; "
                "left -= orders * order_width; } "
                "if (payouts_used) { if (payouts > left / payout_width) return observed != 0; "
                "left -= payouts * payout_width; } return observed != available - left; }()")
    if name in {"ja2_save_candidate_begin", "ja2_save_candidate_open"}:
        return "observed > 1"
    if name in {"ja2_save_candidate_write", "ja2_save_candidate_seek",
                "ja2_save_candidate_sync", "ja2_save_candidate_close",
                "ja2_save_candidate_abort"}:
        return "observed > 1"
    if name == "ja2_save_candidate_prepare_close":
        return "observed > 2"
    if name in {"ja2_save_candidate_review", "ja2_save_candidate_pair"}:
        return "observed != 0 && observed != 1 && observed != 3"
    if name == "ja2_save_read":
        return ("observed != uint32_t(start && current >= start && total >= 0 && size >= 0 && (!size || has_dst) && "
                "size <= total && size_t(total) <= SIZE_MAX-start && current-start <= size_t(total-size))")
    if name == "ja2_save_elements":
        return ("observed != uint32_t(start && current >= start && total >= 0 && size_t(total) <= SIZE_MAX-start && "
                "current-start <= size_t(total) && element && uint64_t(count)*element+trailing <= size_t(total)-(current-start))")
    if name == "ja2_save_field":
        return ("[&] { if (!element) return true; uint64_t up = (uint64_t(count)+element-1)/element*element; "
                "uint32_t aligned = up > UINT32_MAX ? 0u : uint32_t(up); "
                "return observed.ok != 1 || observed.padding != aligned-count || "
                "observed.aligned != aligned || observed.next != aligned+size; }()")
    if name == "ja2_save_hint":
        return ("[&] { const int index = int(start) + row; "
                "const unsigned kind = page || row > 7 ? 3u : row > 5 ? 2u : row ? 1u : 0u; "
                "return observed.kind != kind || observed.number != (!kind ? 0 : kind == 1 ? index : "
                "kind == 2 ? index-6 : index-7) || observed.show_date != unsigned(occupied && time_valid) "
                "|| observed.enabled != unsigned(saving || occupied); }()")
    if name == "ja2_save_select":
        return ("observed != (saving ? (current == requested ? 1u : 2u) : occupied ? 1u : 0u)")
    if name == "ja2_save_layout":
        return ("[&] { const bool modern = option == 1; "
                "return observed.rows != (modern ? 19 : 11) || observed.height != (modern ? 15 : 30) || "
                "observed.step != (modern ? 20 : 35) || observed.text_y != (modern ? 5 : 11) || "
                "observed.selected != (modern ? 1 : 3) || observed.normal != (modern ? 0 : 2); }()")
    if name == "ja2_save_turn":
        return ("[&] { int target = page + (forward ? 1 : -1); "
                "if (page > 12 || target < 0 || target > 12) return observed.page != UINT16_MAX || "
                "observed.start || observed.previous || observed.next; "
                "return observed.page != target || observed.start != 19 * target || "
                "observed.previous != (forward ? 1 : !target ? 2 : 0) || "
                "observed.next != (!forward ? 1 : target == 12 ? 2 : 0); }()")
    if name == "ja2_save_shortcut":
        return ("[&] { uint32_t wanted = UINT32_MAX; "
                "if (key >= '1' && key <= '9') wanted = key - '1'; else if (key == '0') wanted = 9; "
                "else { constexpr char symbols[] = \"!@#$%^&*(\"; for (unsigned i=0; i<9; ++i) "
                "if (key == unsigned(symbols[i])) wanted = i+10; } return observed != wanted; }()")
    if name == "ja2_save_navigate":
        return ("[&] { uint32_t wanted = UINT32_MAX; "
                "if ((width != 11 && width != 19) || current < -1 || current >= width) return observed != wanted; "
                "if (saving) { const int first = page ? 0 : 1; "
                "if (up && current > first) wanted = current-1; "
                "if (!up && current == -1) wanted = first; "
                "if (!up && current >= first && current+1 < width) wanted = current+1; "
                "} else if (!up && current == -1) wanted = 0; "
                "else for (int i=0; i<width; ++i) if ((occupied & (1u<<i)) && "
                "(up ? i < current : i > current)) { wanted = i; if (!up) break; } "
                "return observed != wanted; }()")
    if name == "ja2_save_completion":
        return ("observed.highlight != (id == 248 ? (last ? 7 : 6) : id < 0 || id == 247 ? -1 : id) || "
                "observed.message != (id == 248 ? 0u : !id ? 1u : 2u)")
    if name == "ja2_save_load_slot_confirm":
        return ("observed != uint8_t(candidate == uint32_t(id) && "
                "(id == 248 || (id >= 0 && id < 248 && occupied)))")
    if name == "ja2_save_load_slot":
        return ("observed != (id == 248 || (id >= 0 && id < 248 && occupied) "
                "? uint32_t(id) : UINT32_MAX)")
    if name == "ja2_save_slot":
        return ("observed != (relative < 0 || relative >= 255 || start + relative >= 255 "
                "? UINT32_MAX : uint32_t(start + relative))")
    if name == "ja2_save_filename":
        return ("observed.kind != (!slot ? uint32_t(quick != 0) : slot <= 5 ? 2u : slot <= 7 || slot == 248 ? 3u : 4u) || "
                "observed.number != (!slot ? quick : slot <= 5 ? slot : slot <= 7 ? slot-6u : slot == 248 ? last : slot-7u)")
    if name == "ja2_save_header":
        return ("observed != uint32_t(std::find(description.wide, description.wide+128, 0) != description.wide+128 "
                "&& std::memchr(version.bytes, 0, 16))")
    if name == "ja2_save_version":
        return ("observed != (!std::memchr(actual.bytes, 0, 16) || !std::memchr(expected.bytes, 0, 16) ? 4u : "
                "uint32_t(saved != current) + 2u * (std::strncmp(reinterpret_cast<const char*>(actual.bytes), "
                "reinterpret_cast<const char*>(expected.bytes), 16) != 0))")
    if name == "ja2_file_find":
        return "!file_registry::find(op, ready, size, length, capacity, observed)"
    if name == "ja2_file_sound_search":
        return "!file_registry::sound_search(stem_len, capacity, step, found, observed)"
    if name == "ja2_file_date":
        return ("observed.ok != uint32_t(local.year >= -1899 && local.year <= 8099) || "
                "(observed.ok && (observed.year != local.year+1900 || observed.month != local.month+1 || "
                "observed.day != local.day || observed.hour != local.hour || observed.minute != local.minute || "
                "observed.second != local.second || observed.epoch != local.epoch || observed.nanos != local.nanos))")
    if name == "ja2_file_join":
        return ("observed.ok != 1 || observed.bytes != prefix.len + name.len + suffix.len || "
                "(dst && (capacity != observed.bytes || (prefix.len && std::memcmp(dst, prefix.data, prefix.len)) || "
                "(name.len && std::memcmp(dst+prefix.len, name.data, name.len)) || "
                "(suffix.len && std::memcmp(dst+prefix.len+name.len, suffix.data, suffix.len))))")
    if name == "ja2_file_publish":
        return "!file_registry::publish(next, context, operations, write, observed)"
    if name == "ja2_file_query":
        return "!file_registry::query(id, op, has_dest, distance, how, observed)"
    if name == "ja2_file_query_result":
        return "!file_registry::query_result(action, position, size, observed)"
    if name == "ja2_file_remove":
        return "!file_registry::remove(id, observed)"
    if name == "ja2_file_contains":
        return "observed != file_registry::contains(context)"
    if name == "ja2_file_invalidate":
        return "observed != file_registry::invalidate(context)"
    if name == "ja2_file_pop":
        return "!file_registry::pop(observed)"
    if name == "ja2_file_open":
        return "!file_registry::opening(options, next, profile, observed)"
    if name == "ja2_file_begin_io":
        return "!file_registry::plan(id, write_request, has_buffer, bytes, observed)"
    if name == "ja2_file_finish_io":
        return "!file_registry::finish(bytes, actual, observed)"
    if name == "ja2_file_size":
        return "observed != (value > UINT32_MAX ? 0u : uint32_t(value))"
    if name == "ja2_audio_ambient_file":
        return "!ambient_check::file(id, observed)"
    if name == "ja2_audio_ambient_record":
        return "!ambient_check::record(raw, observed)"
    if name == "ja2_audio_ambient_period":
        return "!ambient_check::period(category, observed)"
    if name == "ja2_audio_slots":
        return "operation > 3 || count > 10 || !position_check::slots(operation, count, occupied, observed)"
    if name == "ja2_audio_emitter":
        return "operation > 5 || !position_check::emitter(operation, state, value, observed)"
    if name == "ja2_audio_gain":
        return "!observed.ok || !level_check::gain(operation, input, level, observed)"
    if name == "ja2_audio_space":
        return "observed == INT32_MIN || !level_check::space(operation, area, initial, observed)"
    if name == "ja2_audio_catalog":
        return ("ordinal != position || probe_hit > 1 || (probe_hit && position != 11) || "
                "!catalog_check::matches(position, probe_hit, observed)")
    if name == "ja2_audio_music":
        return "!music_check::matches(state, event, value, context, observed)"
    if name == "ja2_audio_control":
        return "!voice_check::control(operation, flags, volume, pan, value, observed)"
    if name == "ja2_audio_select":
        return "!voice_check::selected(operation, flags, observed)"
    if name == "ja2_audio_history":
        return "!history_before.matches(*state, observed)"
    if name == "ja2_audio_cache_key":
        return "!cache_check::key(input, observed)"
    if name == "ja2_audio_cache_change":
        return "!cache_check::change(operation, flags, hits, value, observed)"
    if name == "ja2_audio_cache_admit":
        return "!cache_check::admit(phase, limit, requested, used, observed)"
    if name == "ja2_audio_cache_rule":
        return "!cache_check::rule(operation, value, used, observed)"
    if name == "ja2_audio_decode_frame":
        return "!decode_check::frame(samples, rate, channels, format, flags, input_rate, input_format, observed)"
    if name == "ja2_audio_decode_limit":
        return "!decode_check::limit(required, drain, observed)"
    if name == "ja2_audio_decode_pcm":
        return "!decode_check::pcm(pcm, samples, frames, observed)"
    if name == "ja2_audio_decode_step":
        return "!decode_check::step(previous, status, flags, work, packet_bytes, packet_stream, stream, observed)"
    if name == "ja2_audio_decode_read":
        return "!decode_check::read(capacity, written, position, frames, flags, observed)"
    if name == "ja2_audio_movie_layout":
        return "!movie_check::layout(width, height, observed)"
    if name == "ja2_audio_movie_cadence":
        return "!movie_check::cadence(num, den, observed)"
    if name == "ja2_audio_movie_time":
        return "!movie_check::time(input, observed)"
    if name == "ja2_audio_movie_step":
        return "!movie_check::step(previous, status, flags, work, packet_bytes, packet_stream, stream, observed)"
    if name == "ja2_audio_media_read":
        return "!media_check::read(size, position, total, requested, has_destination, observed)"
    if name == "ja2_audio_media_seek":
        return "!media_check::seek(size, position, offset, whence, observed)"
    if name == "ja2_audio_button":
        return "(observed.action == 8) == (observed.sample == UINT32_MAX) || observed.action > 9 || observed.action == 1 || (observed.action >= 5 && observed.action <= 7)"
    if name == "ja2_audio_button_result":
        return "observed != (playback == UINT32_MAX ? 6u : 7u)"
    if name == "ja2_audio_scheme":
        return "(scheme < 0 || scheme > 9) ? observed != UINT32_MAX : observed > 9"
    if name == "ja2_audio_position":
        return "observed != static_cast<uint32_t>(now) - started"
    if name == "ja2_audio_random":
        return "observed.ok != 1"
    if name == "ja2_audio_pending":
        return "observed > 1"
    if name == "ja2_audio_throttle":
        return "observed.slot != UINT32_MAX && (observed.slot >= 128 || observed.until != now + 50)"
    if name == "ja2_audio_available":
        return "!observed || observed > chunk || observed > remaining || count > capacity || observed > capacity - count"
    if name == "ja2_audio_pass":
        return "observed.action > 2"
    if name in ("ja2_audio_pcm", "ja2_audio_stream", "ja2_audio_append", "ja2_audio_reserve"):
        return "observed.ok != 1"
    if name == "ja2_audio_allocate":
        return "(observed.slot != UINT32_MAX && observed.slot >= 128) || ((observed.slot == UINT32_MAX) != (observed.id == UINT32_MAX))"
    if name == "ja2_audio_settings":
        return "observed.volume > 254 || observed.pan > 255"
    if name == "ja2_audio_outcome":
        return "observed < 1 || observed > 4"
    if name == "ja2_audio_evict":
        return "observed != UINT32_MAX && observed >= 128"
    if name == "ja2_audio_limit":
        return "observed != 1"
    if name == "ja2_text_font_panel":
        return "observed.width <= 0 || observed.height <= 0"
    if name in ("ja2_text_font_frame", "ja2_text_font_restore"):
        return "observed != 1"
    if name in ("ja2_text_font_codes", "ja2_text_font_help"):
        return "observed.ok != 1"
    if name in ("ja2_text_font_english", "ja2_text_font_build_index", "ja2_text_font_validate",
                "ja2_text_font_check", "ja2_text_font_draw"):
        return "observed != 1"
    if name in ("ja2_text_font_index", "ja2_text_font_measure"):
        return "observed < 0"
    if name.startswith("ja2_text_font_"):
        return None
    if name == "ja2_blt_video_regions":
        return "observed.count > 2 || observed.full > 1"
    if name in ("ja2_blt_viewport_fit", "ja2_blt_cursor_plan"):
        return "observed.width <= 0 || observed.height <= 0"
    if name == "ja2_blt_viewport_scaled":
        return "observed.width <= 0 || observed.height <= 0"
    if name == "ja2_blt_viewport_layout":
        return ("requested != 4 || borderless || width || height || observed.resolution != 4 || "
                "observed.width != 1280 || observed.height != 720 || observed.screen_x != 320 || "
                "observed.screen_y != 120 || observed.offset_x != 240 || observed.offset_y != 60 || "
                "observed.size_x != 800 || observed.size_y != 600")
    if name == "ja2_blt_viewport_frame":
        return ("running > 1 || quit > 1 || terminated > 1 || focused > 1 || "
                "observed != (running && !quit && !terminated)")
    if name == "ja2_blt_viewport_contains":
        return None
    if name in ("ja2_blt_viewport_to_logical", "ja2_blt_viewport_to_window"):
        return "observed.status != 1"
    if name == "ja2_blt_scroll":
        return "observed.ok != 1"
    if name == "ja2_blt_background_size":
        return "observed == 0"
    if name == "ja2_blt_surface_movie":
        def visible(axis, origin):
            return (f"({origin} >= destination_layout.{axis} ? 0u : "
                    f"(source_layout.{axis} < destination_layout.{axis} - {origin} ? "
                    f"source_layout.{axis} : destination_layout.{axis} - {origin}))")
        return (f"observed.status != 0 || observed.width != {visible('width', 'left')} || "
                f"observed.height != {visible('height', 'top')}")
    if name.startswith("ja2_blt_surface_"):
        return "observed != 0"
    if name.startswith("ja2_blt") or name == "ja2_clock_initialize":
        return "observed != 1"
    if name.startswith(("ja2_slf_", "ja2_stci_", "ja2_kit_", "ja2_raster_")):
        return "observed != 0"
    if name.startswith(("ja2_text_", "ja2_game_timer_", "ja2_png_", "ja2_ini_")):
        return "observed.status != 0"
    return None


def declarations(text):
    # cbindgen erzeugt hier ausschließlich benannte, nicht variadische Parameter.
    for result, name, params in re.findall(r"^((?:struct )?\w+) (ja2_\w+)\(([^()]*)\);", text, re.M):
        args = []
        if params != "void":
            for param in params.split(","):
                match = re.fullmatch(r"[\w *]+[ *]([a-zA-Z_]\w*)", param.strip())
                require(match is not None, f"Unbekannter Parameter bei {name}")
                args.append(match[1])
        yield name, (result, params, ", ".join(args))


ENTRY_INPUTS = {
    "ja2_save_entry_alternate": ("alternate",),
    "ja2_save_entry_world": ("version", "world_loaded"),
    "ja2_save_entry_sector": ("x", "y"),
    "ja2_save_entry_heli": ("coordinate",),
}


def entry_steps(name):
    plan = name.removesuffix("_confirm")
    if plan not in ENTRY_INPUTS:
        return []
    kind = list(ENTRY_INPUTS).index(plan) + 1
    inputs = [f"uint32_t({arg})" for arg in ENTRY_INPUTS[plan]]
    if name == plan:
        return [f"    if (entryPending || entryPhase != {kind}) entryPhase = 256;",
                f"    entryPending = {kind}; entryCandidate = observed;",
                *(f"    entryInputs[{i}] = {arg};" for i, arg in enumerate(inputs))]
    changed = " || ".join(f"entryInputs[{i}] != {arg}" for i, arg in enumerate(inputs))
    # A screen consumes X, then Y, then Z, ending at the first sentinel.
    next_phase = ("2", "candidate ? 3 : 4", "1", "candidate || entryAxes == 3 ? 1 : 4")[kind - 1]
    return [f"    if (entryPending != {kind} || entryCandidate != candidate || {changed}) entryPhase = 256;",
            "    entryPending = 0;",
            *(["    entryAxes = 0;"] if kind == 2 else []),
            *(["    ++entryAxes;"] if kind == 4 else []),
            f"    if (entryPhase != 256) entryPhase = {next_phase};"]


REINFORCE_INPUTS = {
    "ja2_save_inventory_load": ("enabled", "completed", "result"),
    "ja2_save_reinforcement_bound": ("pending", "spread"),
    "ja2_save_reinforcement_turn": ("turn", "minimum", "draw"),
    "ja2_save_player_control": ("boxing", "status"),
    "ja2_save_drop_disguise": ("status", "flags", "new_traits"),
}


def reinforce_steps(name):
    plan = name.removesuffix("_confirm")
    if plan not in REINFORCE_INPUTS:
        return []
    kind = list(REINFORCE_INPUTS).index(plan) + 1
    inputs = [f"uint64_t({arg})" for arg in REINFORCE_INPUTS[plan]]
    if name == plan:
        return ["    if (reinforcePending) savedTables = 256;",
                f"    reinforcePending = {kind}; reinforceCandidate = observed;",
                *(f"    reinforceInputs[{i}] = {arg};" for i, arg in enumerate(inputs))]
    changed = " || ".join(f"reinforceInputs[{i}] != {arg}" for i, arg in enumerate(inputs))
    return [f"    if (reinforcePending != {kind} || reinforceCandidate != candidate || {changed}) savedTables = 256;",
            "    reinforcePending = 0;",
            # 73: awaiting IPQ, 74: continue, 69: rejected. Only the matching
            # draw may finish a pending enemy (75) or militia (76) check.
            *(["    ++inventoryCalls;",
               "    savedTables = !completed && savedTables == 68 && !result ? (enabled ? 73 : 74) :",
               "                  completed && enabled && savedTables == 73 ? (result ? 74 : 69) : 256;"]
              if plan == "ja2_save_inventory_load" else []),
            *(["    savedTables = savedTables == 74 ? (pending ? 75 : 70) :",
               "                  savedTables == 70 ? (pending ? 76 : 71) : 256;"]
              if plan == "ja2_save_reinforcement_bound" else []),
            *(["    savedTables = savedTables == 75 ? 70 : savedTables == 76 ? 71 : 256;"]
              if plan == "ja2_save_reinforcement_turn" else []),
            *(["    savedTables = savedTables == 71 ? 72 : 256;"]
              if plan == "ja2_save_player_control" else []),
            *(["    savedTables = savedTables == 72 ? 71 : 256;"]
              if plan == "ja2_save_drop_disguise" else []),
            ]


def resume_steps(name, test_version):
    if name not in ("ja2_save_resume_plan", "ja2_save_resume_plan_confirm"):
        return []
    # The observer's next table stays 68 even when the cheat phase is compiled out.
    phases = (1, 2, 4) if test_version else (1, 2, 3, 4)
    confirm = name.endswith("_confirm")
    lines = [] if confirm else ["    resumeValue = value; resumePlan = observed;"]
    tests = []
    for index, phase in enumerate(phases):
        pending = 190 + phase
        start, end = (pending, 64 + phase) if confirm else (64 + index, pending)
        tests.append(f"savedTables == {start} && phase == {phase} ? {end} : ")
    return lines + ["    savedTables = " + "".join(tests) + "256;"]


POSTLOAD_INPUTS = {
    "ja2_save_merc_intro": ("all", "day", "bookmarked", "sent"),
    "ja2_save_cancel_orders": ("version",),
    "ja2_save_tixa_map": ("version", "sci_fi", "crepitus"),
    "ja2_save_merc_day": ("version", "last_index"),
    "ja2_save_merc_index": ("day",),
}


WORLD_INPUTS = {
    "ja2_save_restore_sector": ("version", "world_loaded"),
    "ja2_save_restore_light": ("static_cast<unsigned>(level)",),
    "ja2_save_end_load": ("flags",),
    "ja2_save_restore_lock": ("attack_count",),
    "ja2_save_restore_visibility": ("flags",),
    "ja2_save_pending_teams": ("flags",),
}
PILOT_INPUTS = {
    "ja2_save_relocate_pilot": ("version", "set_up"),
    "ja2_save_pilot_location": ("draw",),
    "ja2_save_legacy_mercs": ("version", "site_went_down"),
    "ja2_save_refuel_sites": ("version",),
    "ja2_save_speck_payments": ("version",),
    "ja2_save_raid_start": ("version",),
}
REPAIR_INPUTS = POSTLOAD_INPUTS | WORLD_INPUTS | PILOT_INPUTS


def postload_steps(name):
    plan = name.removesuffix("_confirm")
    if plan not in REPAIR_INPUTS:
        return []
    if plan in PILOT_INPUTS:
        # A confirmed relocation requires a draw before the MERC decision.
        step = (59, 185, 60, 61, 62, 63)[list(PILOT_INPUTS).index(plan)]
    elif plan in WORLD_INPUTS:
        step = 53 + list(WORLD_INPUTS).index(plan)
    else:
        step = 49 + list(POSTLOAD_INPUTS).index(plan)
    pending = step + 120
    if name != plan:
        # Legacy index repair is optional after the day decision.
        done = 53 if plan == "ja2_save_merc_index" else step + 1
        if plan == "ja2_save_relocate_pilot":
            done = "(action ? 185 : 60)"
        elif plan == "ja2_save_pilot_location":
            done = 60
        return [f"    savedTables = savedTables == {pending} ? {done} : 256;"]
    lines = [f"    repairInputs[{i}] = {arg};" for i, arg in enumerate(REPAIR_INPUTS[plan])]
    if plan == "ja2_save_merc_index":
        lines.append("    repairOffers = offers;")
    return lines + ["    repairAction = observed;",
                    f"    savedTables = savedTables == {step} ? {pending} : 256;"]


def source(headers, names, *, subset=False, imp_page=False, test_version=False):
    slot_call, keys_call = soldier_calls(names)
    _, action_call = profile_calls(names)
    embedded_call, restore_call = embedded_calls(names)
    lines = ["#include <algorithm>", "#include <atomic>", "#include <cstdio>", "#include <cstring>", "#include <type_traits>"]
    prototypes = {}
    for header in sorted(headers):
        lines.append(f'#include "{header.name}"')
        for name, signature in declarations(header.read_text()):
            if subset and name not in names:
                continue
            require(name not in prototypes, f"Doppelte ABI-Deklaration {name}")
            prototypes[name] = signature
    require(prototypes.keys() == names, "Unvollständige ABI-Deklarationen für die Aufrufzähler")
    if names.intersection(INSERT_NATIVE):
        lines += ["#include <map>", "#include <mutex>"]
    if names.intersection(POOL_HOSTS):
        # Native calls within Handle Items.cpp do not pass through --wrap.
        # Observe the actual host at entry, before forwarding to Rust. The
        # driver resolves its ASLR-independent offset in the linked game.
        lines += ["""
struct PoolHostVisits {
    std::atomic<decltype(Ja2ObjectWriteHost::event)> first{nullptr};
    std::atomic<unsigned long long> visits{0};
    void observe(Ja2ObjectWriteHost host) {
        if (!host.event || !host.context) return;
        auto expected = first.load();
        if (!expected) first.compare_exchange_strong(expected, host.event);
        if (!expected || expected == host.event) ++visits;
    }
    unsigned long long offset(unsigned long long wrapper) const {
        auto event = first.load();
        return event ? reinterpret_cast<unsigned long long>(event) - wrapper : 0;
    }
};
"""]
    # These three void(INT32, UINT16) entries are called from other translation
    # units. Count the native calls even when the Rust export is never reached.
    for name, native in MAP_RECORD_NATIVE.items():
        if name in names:
            lines += [
                f"static std::atomic<unsigned long long> native_{name}{{0}}, mismatch_{name}{{0}};",
                f"static thread_local unsigned long long visits_{name};",
                f'extern "C" void __real_{native}(int, unsigned short);',
                f'extern "C" void __wrap_{native}(int grid, unsigned short index) {{',
                f"    ++native_{name};",
                "    struct CheckVisit {",
                f"        unsigned long long before = visits_{name};",
                "        ~CheckVisit() noexcept {",
                f"            if (visits_{name} != before + 1) ++mismatch_{name};",
                "        }",
                "    } check;",
                f"    __real_{native}(grid, index);",
                "}",
            ]
    if imp_page:
        require({"ja2_input_gui_wrap", "ja2_input_gui_line"} <= names, "Fehlender I.M.P.-Zeilenbeobachter")
        lines.append('#include "imp_calls.h"')
    if "ja2_event_clock_encode" in names or "ja2_event_clock_decode" in names:
        lines.append('#include "event_wire_calls.h"')
    if "ja2_event_tick" in names or "ja2_event_finish" in names:
        lines.append('#include "event_clock_calls.h"')
    if {"ja2_event_daylight_plan", "ja2_event_temperature", "ja2_event_sector_temperature"}.intersection(names):
        lines.append('#include "../ja2-event-ffi/tests/environment_verify.h"')
    if {"ja2_event_sprite_power", "ja2_event_ambient_light", "ja2_event_weather_light"}.intersection(names):
        lines.append('#include "../ja2-event-ffi/tests/light_verify.h"')
    if {"ja2_palette_base_light", "ja2_palette_true_light", "ja2_palette_light_bounds"}.intersection(names):
        lines.append('#include "../ja2-palette-ffi/tests/base_light_verify.h"')
    if "ja2_palette_light_pass" in names:
        lines.append('#include "../ja2-palette-ffi/tests/light_pass_verify.h"')
    if "ja2_palette_light_sprite" in names:
        lines.append('#include "../ja2-palette-ffi/tests/light_sprite_verify.h"')
    if "ja2_event_local_weather" in names:
        lines.append('#include "../ja2-event-ffi/tests/weather_verify.h"')
    if any(name in names for name in ("ja2_audio_control", "ja2_audio_select", "ja2_audio_history")):
        lines.append('#include "../ja2-audio-ffi/tests/voice_verify.h"')
    if any(name.startswith("ja2_audio_ambient_") for name in names):
        lines.append('#include "../ja2-audio-ffi/tests/ambient_verify.h"')
    if "ja2_audio_slots" in names or "ja2_audio_emitter" in names:
        lines.append('#include "../ja2-audio-ffi/tests/position_verify.h"')
    if "ja2_audio_gain" in names or "ja2_audio_space" in names:
        lines.append('#include "../ja2-audio-ffi/tests/levels_verify.h"')
    if "ja2_audio_catalog" in names:
        lines.append('#include "../ja2-audio-ffi/tests/catalog_verify.h"')
    if "ja2_audio_music" in names:
        lines.append('#include "../ja2-audio-ffi/tests/music_verify.h"')
    if any(name.startswith("ja2_audio_cache_") for name in names):
        lines.append('#include "../ja2-audio-ffi/tests/cache_verify.h"')
    if any(name.startswith("ja2_audio_decode_") for name in names):
        lines.append('#include "../ja2-audio-ffi/tests/decode_verify.h"')
    if any(name.startswith("ja2_audio_movie_") for name in names):
        lines.append('#include "../ja2-audio-ffi/tests/movie_verify.h"')
    if any(name.startswith("ja2_audio_media_") for name in names):
        lines.append('#include "../ja2-audio-ffi/tests/media_verify.h"')
    if any(name.startswith("ja2_platform_") for name in names):
        lines.append('#include "platform_calls.h"')
    if "ja2_ini_mount" in names or "ja2_ini_virtual_path" in names:
        lines.append('#include "mount_calls.h"')
    if "ja2_ini_command" in names:
        lines.append('#include "option_calls.h"')
    if "ja2_ini_numbers" in names:
        lines.append('#include "ini_numbers.h"')
    if "ja2_laptop_envelope_row" in names:
        lines.append('#include "envelope_calls.h"')
    if "ja2_laptop_controls_sort" in names:
        lines.append('#include "controls_calls.h"')
    if "ja2_laptop_post_scan" in names:
        lines.append('#include "post_calls.h"')
    if "ja2_laptop_shelf_find" in names:
        lines.append('#include "shelf_calls.h"')
    if "ja2_laptop_archive_insert" in names:
        lines.append('#include "archive_calls.h"')
    if "ja2_laptop_catalog_event" in names:
        lines.append('#include "catalog_calls.h"')
    if "ja2_laptop_document_add" in names:
        lines.append('#include "document_calls.h"')
    if "ja2_laptop_paper_height" in names:
        lines.append('#include "paper_calls.h"')
    if "ja2_laptop_trim_strip" in names:
        lines.append('#include "trim_calls.h"')
    if "ja2_laptop_letter_add" in names:
        lines.append('#include "letter_calls.h"')
    if "ja2_laptop_inbox_add" in names:
        lines.append('#include "inbox_calls.h"')
    if {"ja2_input_gui_resource", "ja2_input_gui_bind_icon"} & names:
        lines.append('#include "parts_calls.h"')
    if {"ja2_input_gui_style", "ja2_input_gui_create"} & names:
        lines.append('#include "style_calls.h"')
    if {"ja2_input_gui_draw", "ja2_input_gui_forced"} & names:
        lines.append('#include "canvas_calls.h"')
    if {"ja2_input_gui_ink", "ja2_input_gui_wrap"} & names:
        lines.append('#include "caption_calls.h"')
    if {"ja2_input_gui_flow", "ja2_input_gui_release"} & names:
        lines.append('#include "flow_calls.h"')
    if {"ja2_input_gui_sweep", "ja2_input_gui_vacancy"} & names:
        lines.append('#include "sweep_calls.h"')
    if {"ja2_input_gui_picture_add", "ja2_input_gui_picture_drop", "ja2_input_gui_picture_swap"} & names:
        lines.append('#include "pictures_calls.h"')
    if {"ja2_input_gui_overlay", "ja2_input_gui_pixels", "ja2_input_gui_tiles"} & names:
        lines.append('#include "decor_calls.h"')
    if {"ja2_input_gui_control", "ja2_input_gui_paint", "ja2_input_gui_place"} & names:
        lines.append('#include "control_calls.h"')
    if {"ja2_input_register", "ja2_input_mutate"} & names:
        lines.append('#include "registry_calls.h"')
    if {"ja2_input_pick", "ja2_input_notice", "ja2_input_cursor"} & names:
        lines.append('#include "pick_calls.h"')
    if {"ja2_input_help", "ja2_input_help_frame"} & names:
        lines.append('#include "help_calls.h"')
    if {"ja2_input_region", "ja2_input_region_button"} & names:
        lines.append('#include "region_calls.h"')
    if "ja2_input_barrier" in names:
        lines.append('#include "barrier_calls.h"')
    if {"ja2_input_window", "ja2_input_project", "ja2_input_logical"} & names:
        lines.append('#include "coords_calls.h"')
    if any("ja2_blt_scroll_" + key in names for key in GRID_EXPORTS):
        lines.append('#include "grid_calls.h"')
    if any("ja2_blt_scroll_" + key in names for key in ("sample", "map", "relative", "absolute", "inverse")):
        lines.append('#include "iso_calls.h"')
    if any("ja2_blt_scroll_" + key in names for key in ("geometry", "dialog", "limits", "correct", "commit")):
        lines.append('#include "camera_calls.h"')
    if "ja2_blt_scroll_flow" in names:
        lines.append('#include "motion_calls.h"')
    if any(name.startswith("ja2_blt_scroll_") for name in names):
        lines.append('#include "world_calls.h"')
    if "ja2_input_confine" in names:
        lines.append('#include "confine_calls.h"')
    if {"ja2_blt_video_transfer", "ja2_blt_video_refresh"} & names:
        require({"ja2_blt_video_transfer", "ja2_blt_video_refresh"} <= names, "Unvollständige Bildbeobachtung")
        lines += ['#include "frame_calls.h"', '#include "refresh_calls.h"',
                  "bool checkVideoFrame(const void* pixels, std::size_t bytes, std::size_t pitch) {",
                  "    return frame_calls::present(pixels, bytes, pitch) && refresh_calls::presented();",
                  "}", "bool checkVideoEnd() { return frame_calls::complete() && refresh_calls::complete(); }"]
    if "ja2_input_focus" in names:
        lines.append('#include "focus_calls.h"')
    if {"ja2_input_key", "ja2_input_bound"} & names:
        lines.append('#include "key_calls.h"')
    if {"ja2_input_queue", "ja2_input_queue_pending"} & names:
        lines.append('#include "input_calls.h"')
    for symbol, kinds in ACTION_FIELDS.items():
        if symbol in names:
            lines.append(f"static std::atomic<unsigned long long> actions_{symbol}[{len(kinds)}]{{}};")
    if "ja2_file_begin_io" in names:
        lines.append("static std::atomic<unsigned long long> ioReads{0}, ioWrites{0};")
    if "ja2_file_publish" in names:
        lines += ['#include "file_registry_calls.h"',
                  "static std::atomic<unsigned long long> publishedIds{0}, missingIds{0}, repeatedIds{0};"]
    if any(n.startswith("ja2_laptop_paint_") for n in names):
        lines.append('#include "paint_calls.h"')
    if {"ja2_save_message_encode", "ja2_save_message_decode"} & names:
        lines.append('#include "message_calls.h"')
    if "ja2_save_message_decode" in names:
        lines.append("static std::atomic<unsigned long long> messageTimes{0}, messagePadding{0};")
    if "ja2_save_object_read" in names or SHELL_TRACES.keys() & names:
        lines += ['#include "object_read_calls.h"']
    vehicle_writers = {"ja2_save_vehicle_write", "ja2_save_vehicle_movement_write"}
    if (GENERAL_AND_DIVISION_WRITERS | ARCHIVE_WRITERS | STATS_WRITERS | CAMPAIGN_WRITERS.keys() | vehicle_writers | QUOTE_WRITERS.keys() | SHIPPING_WRITERS | LEAVE_WRITERS | TURN_WRITERS | FLIGHT.keys() | {"ja2_save_object_write", "ja2_save_dealer_write", "ja2_save_dealer_item_write", "ja2_save_explosion_write", "ja2_save_strategic_ai_write", "ja2_save_schedule_write", "ja2_save_cursor_write"}) & names:
        lines += ['#include "object_write_calls.h"']
    if "ja2_save_world_io" in names:
        lines += ['#include "world_io_calls.h"']
    if "ja2_save_pool_write" in names:
        lines += ['#include "pool_write_calls.h"']
    if "ja2_save_pool_read" in names:
        lines += ['#include "pool_read_calls.h"']
    if "ja2_save_late_pool" in names:
        lines += ['#include "late_pool_calls.h"']
    if "ja2_save_held_pool" in names:
        lines += ['#include "held_pool_calls.h"']
    if "ja2_save_pool_capture" in names:
        lines += ['#include "pool_capture_calls.h"']
    if "ja2_save_read_header" in names:
        lines += ['#include "read_header_calls.h"',
                  'static std::atomic<unsigned long long> headerValidations{0}, headerSuccesses{0};']
    if "ja2_save_scan" in names:
        lines.append('#include "scan_calls.h"')
    if "ja2_save_message_display" in names:
        lines += ['#include "display_calls.h"', "static std::atomic<unsigned long long> displayRows{0};"]
    if "ja2_save_message_plan" in names:
        lines += ['#include "route_calls.h"', "static std::atomic<unsigned long long> routeMask{0};"]
    if "ja2_laptop_flow_lines" in names:
        lines.append("static std::atomic<unsigned long long> flowMarkers[2]{};")
    if "ja2_laptop_wrap_run" in names:
        lines.append("static std::atomic<unsigned long long> wrapModes[3]{};")
    if "ja2_audio_button" in names:
        lines.append('#include "button_audio_calls.h"')
    if {"ja2_save_input_flow", "ja2_save_input_flow_confirm"} & names:
        lines += ["thread_local unsigned inputFlowPrevious{}, inputFlowCapacity{}, inputFlowValue{}, inputFlowCandidate{};",
                  "thread_local bool inputFlowPending{}, inputFlowInvalid{};"]
    if {"ja2_save_header_flow", "ja2_save_header_flow_confirm"} & names:
        lines += ["thread_local unsigned headerFlowPrevious{}, headerFlowValue{}, headerFlowCandidate{};",
                  "thread_local bool headerFlowPending{}, headerFlowInvalid{};"]
    if "ja2_save_gate_step" in names or "ja2_save_gate_step_confirm" in names:
        lines += ["thread_local unsigned gatePrevious{}, gateValue{}, gateCandidate{};",
                  "thread_local bool gatePending{}, gateInvalid{};"]
    if "ja2_save_prefix_step" in names or "ja2_save_prefix_step_confirm" in names:
        lines += ["thread_local unsigned prefixPrevious{};", "thread_local bool prefixPending{}, prefixInvalid{};"]
    if "ja2_save_chain_step" in names or "ja2_save_chain_step_confirm" in names:
        lines += ["thread_local unsigned chainPrevious{};", "thread_local bool chainPending{}, chainInvalid{};"]
    if "ja2_save_handoff_step" in names or "ja2_save_handoff_step_confirm" in names:
        lines += ["thread_local uint64_t handoffTotal{}, handoffInitial{};",
                  "thread_local unsigned handoffPrevious{}, handoffAccepted{}, handoffCandidate{};",
                  "thread_local bool handoffPending{}, handoffInvalid{};"]
    if {"ja2_save_writer_tail_plan", "ja2_save_writer_tail_plan_confirm"} & names:
        lines += ["thread_local Ja2WriterTailPlan writerTailCandidate{};",
                  "thread_local bool writerTailReady{}, writerTailPending{}, writerTailInvalid{};"]
    if {"ja2_save_writer_campaign_plan", "ja2_save_writer_campaign_plan_confirm"} & names:
        lines += ["thread_local Ja2WriterCampaignPlan writerCampaignCandidate{};",
                  "thread_local bool writerCampaignReady{}, writerCampaignPending{}, writerCampaignInvalid{};"]
    if {"ja2_save_writer_postal_plan", "ja2_save_writer_postal_plan_confirm"} & names:
        lines += ["thread_local Ja2WriterPostalPlan writerPostalCandidate{};",
                  "thread_local bool writerPostalReady{}, writerPostalPending{}, writerPostalInvalid{};"]
    if {"ja2_save_writer_combat_plan", "ja2_save_writer_combat_plan_confirm"} & names:
        lines += ["thread_local Ja2WriterCombatPlan writerCombatCandidate{};",
                  "thread_local bool writerCombatReady{}, writerCombatPending{}, writerCombatInvalid{};"]
    if {"ja2_save_writer_militia_plan", "ja2_save_writer_militia_plan_confirm"} & names:
        lines += ["thread_local Ja2WriterMilitiaPlan writerMilitiaCandidate{};",
                  "thread_local bool writerMilitiaReady{}, writerMilitiaPending{}, writerMilitiaInvalid{};"]
    if {"ja2_save_writer_quest_plan", "ja2_save_writer_quest_plan_confirm"} & names:
        lines += ["thread_local Ja2WriterQuestPlan writerQuestCandidate{};",
                  "thread_local bool writerQuestReady{}, writerQuestPending{}, writerQuestInvalid{};"]
    if {"ja2_save_writer_laptop_plan", "ja2_save_writer_laptop_plan_confirm"} & names:
        lines += ["thread_local Ja2WriterLaptopPlan writerLaptopCandidate{};",
                  "thread_local bool writerLaptopReady{}, writerLaptopPending{}, writerLaptopInvalid{};"]
    if {"ja2_save_writer_prefix_plan", "ja2_save_writer_prefix_plan_confirm"} & names:
        lines += ["thread_local Ja2WriterPrefixPlan writerPrefixCandidate{};",
                  "thread_local bool writerPrefixReady{}, writerPrefixPending{}, writerPrefixInvalid{};"]
    if {"ja2_save_writer_fixed_plan", "ja2_save_writer_fixed_plan_confirm"} & names:
        lines += ["thread_local Ja2WriterFixedPlan writerFixedCandidate{};",
                  "thread_local bool writerFixedReady{}, writerFixedPending{}, writerFixedInvalid{};"]
    if {"ja2_save_writer_tables_plan", "ja2_save_writer_tables_plan_confirm"} & names:
        lines += ["thread_local Ja2WriterTablesPlan writerTablesCandidate{};",
                  "thread_local bool writerTablesReady{}, writerTablesPending{}, writerTablesInvalid{};"]
    if {"ja2_save_return_plan", "ja2_save_return_plan_confirm"} & names:
        lines += ["thread_local Ja2SaveReturnPlan saveReturnCandidate{};",
                  "thread_local bool saveReturnReady{}, saveReturnPending{}, saveReturnInvalid{};"]
    if {"ja2_save_header_sector_plan", "ja2_save_header_sector_plan_confirm"} & names:
        lines += ["thread_local Ja2HeaderSectorPlan headerSectorCandidate{};",
                  "thread_local bool headerSectorReady{}, headerSectorPending{}, headerSectorInvalid{};"]
    if {"ja2_save_description_plan", "ja2_save_description_plan_confirm"} & names:
        lines += ["thread_local Ja2DescriptionPlan descriptionCandidate{};",
                  "thread_local int32_t descriptionId{};",
                  "thread_local bool descriptionReady{}, descriptionPending{}, descriptionInvalid{};"]
    if {"ja2_save_header_state_plan", "ja2_save_header_state_plan_confirm"} & names:
        lines += ["thread_local Ja2HeaderStatePlan headerStateCandidate{};",
                  "thread_local bool headerStateReady{}, headerStatePending{}, headerStateInvalid{};"]
    if {"ja2_save_entry_plan", "ja2_save_entry_plan_confirm"} & names:
        lines += ["thread_local Ja2SaveEntryPlan saveEntryCandidate{};",
                  "thread_local int32_t saveEntryId{};",
                  "thread_local bool saveEntryPending{}, saveEntryInvalid{};"]
    if {"ja2_save_load_return_plan", "ja2_save_load_return_plan_confirm"} & names:
        lines += ["thread_local Ja2LoadReturnPlan loadReturnCandidate{};",
                  "thread_local bool loadReturnPlanPending{}, loadReturnPlanInvalid{}, loadReturnPlanConfirmed{};"]
    if {"ja2_save_section_final_plan", "ja2_save_section_final_plan_confirm"} & names:
        lines += ["thread_local Ja2SectionFinalPlan sectionFinalCandidate{};",
                  "thread_local bool sectionFinalPlanPending{}, sectionFinalPlanInvalid{}, sectionFinalPlanConfirmed{};"]
    if {"ja2_save_key_mines_plan", "ja2_save_key_mines_plan_confirm"} & names:
        lines += ["thread_local Ja2KeyMinesPlan keyMinesCandidate{};",
                  "thread_local bool keyMinesPlanPending{}, keyMinesPlanInvalid{}, keyMinesPlanConfirmed{};"]
    if {"ja2_save_quest_npc_plan", "ja2_save_quest_npc_plan_confirm"} & names:
        lines += ["thread_local Ja2QuestNpcPlan questNpcCandidate{};",
                  "thread_local bool questNpcPlanPending{}, questNpcPlanInvalid{}, questNpcPlanConfirmed{};"]
    if {"ja2_save_group_maps_plan", "ja2_save_group_maps_plan_confirm"} & names:
        lines += ["thread_local Ja2GroupMapsPlan groupMapsCandidate{};",
                  "thread_local bool groupMapsPlanPending{}, groupMapsPlanInvalid{}, groupMapsPlanConfirmed{};"]
    if {"ja2_save_soldier_mail_plan", "ja2_save_soldier_mail_plan_confirm"} & names:
        lines += ["thread_local Ja2SoldierMailPlan soldierMailCandidate{};",
                  "thread_local bool soldierMailPlanPending{}, soldierMailPlanInvalid{}, soldierMailPlanConfirmed{};"]
    if {"ja2_save_event_prefix_plan", "ja2_save_event_prefix_plan_confirm"} & names:
        lines += ["thread_local Ja2EventPrefixPlan eventCandidate{};",
                  "thread_local bool eventPlanPending{}, eventPlanInvalid{}, eventPlanConfirmed{};"]
    if {"ja2_save_tactical_clock_plan", "ja2_save_tactical_clock_plan_confirm"} & names:
        lines += ["thread_local uint64_t clockCandidate{};",
                  "thread_local bool clockPending{}, clockPlanInvalid{}, clockConfirmed{};"]
    if {"ja2_save_inventory_init_plan", "ja2_save_inventory_init_plan_confirm"} & names:
        lines += ["thread_local uint32_t initCandidate{};",
                  "thread_local bool initPending{}, initInvalid{}, initConfirmed{};"]
    if {"ja2_save_teardown_plan", "ja2_save_teardown_plan_confirm"} & names:
        lines += ["thread_local uint64_t teardownCandidate{};",
                  "thread_local bool teardownPending{}, teardownInvalid{}, teardownReady{};"]
    if "ja2_save_pool_route" in names or "ja2_save_pool_route_confirm" in names:
        lines += ["thread_local unsigned routeSelected{}, routeCandidate{}, routeBound{};",
                  "thread_local bool routePending{}, routeInvalid{};"]
    if "ja2_save_pool_step" in names or "ja2_save_pool_step_confirm" in names:
        lines += ["thread_local unsigned poolField{}, poolValue{}, poolCandidate{};",
                  "thread_local bool poolPending{}, poolInvalid{};",
                  "static std::atomic<unsigned long long> poolStarts{}, poolSelections{};"]
    lines.append("thread_local unsigned entryPhase{1}, entryPending{}, entryCandidate{}, entryInputs[2]{}, entryAxes{};")
    lines.append("thread_local unsigned inventoryCalls{}, reinforcePending{};")
    lines.append("thread_local unsigned long long reinforceInputs[3]{}, reinforceCandidate{};")
    # Per current active slot: inventory, its children, the path and finally keys.
    # A missing or duplicate inventory must survive all later slots and objects.
    lines.append("static std::atomic<unsigned long long> earlySoldierTargets{}, earlySoldierBodies{}, pendingSoldierTargets{}, pendingSoldierBodies{};")
    lines.append("thread_local unsigned soldierStep{}; // 0 idle, 1 inventory, 2 children, 3 invalid, 4 path")
    lines.append("thread_local uint32_t profileSteps{};")
    lines.append("thread_local uint32_t soldierNodes{};")
    lines.append("thread_local unsigned long long utf16Writes[2]{};")
    lines.append("thread_local uint32_t restorePhase{}, restoreSize{};")
    lines.append("thread_local uint8_t pendingFile{}, pendingAction{};")
    lines.append("thread_local unsigned long long restoredFiles{};")
    lines.append("thread_local unsigned long long soldierSlots{}, embeddedPrefixes{}, mailLists{}, mapFiles{}, knowledgeFields{}, npcLists{}, savedTables{};")
    lines.append("thread_local unsigned long long completedMailSections{};")
    lines.append("static thread_local bool awaitingMail;")
    lines.append("static thread_local unsigned long long sectionRestores;")
    lines.append("void resetMailSection() { awaitingMail = false; sectionRestores = 0; }")
    lines.append("thread_local unsigned sectionVersion{}, sectionAction{};")
    lines.append("thread_local unsigned campaignVersion{}, campaignAction{};")
    lines.append("thread_local unsigned repairInputs[4]{}, repairAction{};")
    lines.append("thread_local unsigned long long resumeValue{}, resumePlan{};")
    if "ja2_save_merc_index" in names or "ja2_save_merc_index_confirm" in names:
        lines.append("thread_local Ja2MercOffers repairOffers{};")
    lines.append("thread_local unsigned finalVersion{}, finalAction{};")
    lines.append("thread_local int32_t mineCount{}; thread_local unsigned mineRecords{}, mineWidth{}, mineNext{};")
    if {"ja2_text_xml_faces", "ja2_text_xml_archive"} & names:
        lines.append('#include "xml_post_calls.h"')
    if {XML_LANGUAGE, XML_LOCALE} & names:
        lines.append('#include "language_calls.h"')
    if XML_LOAD in names:
        lines.append('#include "xml_load_calls.h"')
    if XML_TABLE in names:
        lines.append("static std::atomic<unsigned long long> senders{0}, historyRows{0}, rejectedRows{0};")
    if XML_PAIR in names:
        lines.append("static std::atomic<unsigned long long> available{0}, levelUp{0}, minerals{0}, rejectedPairs{0};")
    if XML_MAP in names:
        lines.append("static std::atomic<unsigned long long> mapTotals[4]{};")
    if XML_LIST in names:
        lines.append("static std::atomic<unsigned long long> listTotals[5]{};")
    if XML_RECORD in names:
        lines += ['#include "xml_record_calls.h"', f"static_assert(record_calls::Count == {len(XML_FIELDS[XML_RECORD])});"]
    rows = []
    for name in sorted(names):
        result, params, args = prototypes[name]
        condition = status_test(name)
        directions = name == "ja2_blt_scroll_directions"
        if directions:
            require(args == "flags, step_x, step_y, center, check, context, visit",
                    "Unerwartete Übergabe für die Scrollrichtungen")
            args = "flags, step_x, step_y, center, check, world.context(), world.visitor()"
        confinement = name == "ja2_input_confine"
        if confinement:
            require(args == "request, context, visit", "Unerwartete Übergabe für die Mausbegrenzung")
            args = "request, confine.context(), confine.visitor()"
        resource = name == "ja2_input_gui_resource"
        if resource:
            require(args == "input, context, visit", "Unerwartete Übergabe für Rahmen und Symbole")
            args = "input, parts.context(), parts.visitor()"
        drawing = name == "ja2_input_gui_draw"
        if drawing:
            require(args == "context, visit", "Unerwartete Übergabe für den Zeichenablauf")
            args = "canvas.context(), canvas.visitor()"
        sweeping = name == "ja2_input_gui_sweep"
        if sweeping:
            require(args == "depth, dispatch, host", "Unerwartete Aufrufe zur Schaltflächenfreigabe")
            args = "depth, dispatch, sweep.host()"
        object_read = name == "ja2_save_object_read"
        if name in SHELL_TRACES:
            require(args == "host", "Unerwartete Übergabe für den Hüllenleser")
            args = "shell.host()"
        if object_read:
            require(args == "host, kind", "Unerwartete Objektleser-Schnittstelle")
            args = "object_read.host(), kind"
        object_write = name == "ja2_save_object_write"
        dealer_write = name in {"ja2_save_dealer_write", "ja2_save_dealer_item_write"}
        explosion_write = name == "ja2_save_explosion_write"
        ai_write = name == "ja2_save_strategic_ai_write"
        schedule_write = name == "ja2_save_schedule_write"
        cursor_write = name == "ja2_save_cursor_write"
        if name in GENERAL_AND_DIVISION_WRITERS or name in ARCHIVE_WRITERS or name in STATS_WRITERS or name in CAMPAIGN_WRITERS or dealer_write or name in FLIGHT or explosion_write or ai_write or schedule_write or cursor_write or name in vehicle_writers or name in TURN_WRITERS or name in LEAVE_WRITERS or name in SHIPPING_WRITERS or name in QUOTE_WRITERS:
            require(args == "host", "Unerwartete Writer-Host-Schnittstelle")
            args = "object_write.host()"
        if object_write:
            require(args == "host, kind, map", "Unerwartete Objektwriter-Schnittstelle")
            args = "object_write.host(), kind, map"
        world_io = name == "ja2_save_world_io"
        if world_io:
            require(args == "host, source", "Unerwartete Welt-I/O-Schnittstelle")
            args = "world_io.host(), source"
        writing_pool = name == "ja2_save_pool_write"
        if writing_pool:
            require(args == "host", "Unerwartete Pool-Schreibschnittstelle")
            args = "pool_write.host()"
        reading_pool = name == "ja2_save_pool_read"
        if reading_pool:
            require(args == "host", "Unerwartete Pool-Leseschnittstelle")
            args = "pool_read.host()"
        late_pool = name == "ja2_save_late_pool"
        if late_pool:
            require(args == "host", "Unerwartete späte Pool-Schnittstelle")
            args = "late_pool.host()"
        holding_pool = name == "ja2_save_held_pool"
        if holding_pool:
            require(args == "selected, version, empty, host", "Unerwartete Held-Schnittstelle")
            args = "selected, version, empty, held_pool.host()"
        capturing_pool = name == "ja2_save_pool_capture"
        if capturing_pool:
            require(args == "slot, host", "Unerwartete Pool-Aufnahmeschnittstelle")
            args = "slot, pool_capture.host()"
        reading_header = name == "ja2_save_read_header"
        if reading_header:
            require(args == "size, host", "Unerwartete Kopfleseschnittstelle")
            args = "size, read_header.host()"
        scanning = name == "ja2_save_scan"
        if scanning:
            require(args == "mode, start, rows, host", "Unerwartete Suchschnittstelle")
            args = "mode, start, rows, scan.host()"
        displaying = name == "ja2_save_message_display"
        if displaying:
            require(args == "width, height, interface_width, wide, host", "Unerwartete Meldungsanzeige")
            args = args.removesuffix("host") + "display.host()"
        tiles = name == "ja2_input_gui_tiles"
        if tiles:
            require(args == "area, clip, flags, tile, context, visit", "Unerwartete Übergabe der Rahmenteile")
            args = "area, clip, flags, tile, &pieces, decor_calls::Trace::call"
        painting = name.startswith("ja2_laptop_paint_")
        if painting:
            require(args.endswith(", host"), "Unerwartete Zeichenschnittstelle")
            args = args.removesuffix("host") + "paint.host()"
        position = {LIGHTING: "const auto position = ", "ja2_audio_catalog": "const auto ordinal = "}.get(name, "")
        lines += [
            f"static std::atomic<unsigned long long> calls_{name}{{0}};",
            f"static std::atomic<unsigned long long> other_{name}{{0}};",
            f'extern "C" decltype({name}) __real_{name};',
            *([f"static PoolHostVisits host_{name};"] if name in POOL_HOSTS else []),
            *([f"static std::atomic<unsigned long long> results_{name}[2]{{}};"] if name in INSERT_RESULTS else []),
            *([f"static std::atomic<unsigned long long> native_{name}{{0}};",
               f"static std::map<unsigned long long, unsigned long long> sites_{name};",
               f"static std::mutex lock_{name};",
               f'extern "C" void count_{name}(void* caller) {{',
               f"    std::lock_guard guard(lock_{name});",
               f"    ++sites_{name}[reinterpret_cast<unsigned long long>(caller) -",
               f"                    reinterpret_cast<unsigned long long>(&count_{name})];",
               f"    ++native_{name};",
               "}"] if name in INSERT_NATIVE else []),
            f'extern "C" {result} __wrap_{name}({params}) {{',
            *([f"    host_{name}.observe(host);"] if name in POOL_HOSTS else []),
            *([f"    ++visits_{name};"] if name in MAP_RECORD_NATIVE else []),
            *(["    const bool complete = awaitingMail && sectionRestores == 3;",
               "    awaitingMail = false;"] if name == "ja2_save_load_mail" else []),
            *(["    const int incoming = errno;"] if name == "ja2_ini_numbers" else []),
            *(["    world_calls::Trace world(flags, step_x, step_y, center, check, context, visit);"]
              if directions else []),
            *(["    confine_calls::Trace confine(request, context, visit);"] if confinement else []),
            *(["    parts_calls::Trace parts(input, context, visit);"] if resource else []),
            *(["    canvas_calls::Trace canvas(context, visit);"] if drawing else []),
            *(["    sweep_calls::Trace sweep(depth, dispatch, host);"] if sweeping else []),
            *(["    object_read_calls::Trace object_read(host, kind);"] if object_read else []),
            *([f"    object_read_calls::ShellTrace shell(host, object_read_calls::ShellTrace::{SHELL_TRACES[name]});"]
              if name in SHELL_TRACES else []),
            *(["    object_write_calls::Trace object_write(host, kind, map);"] if object_write else []),
            *(["    object_write_calls::AsdTrace object_write(host);"] if name == "ja2_save_asd_write" else []),
            *(["    object_write_calls::GeneralTrace object_write(host);"] if name == "ja2_save_general_write" else []),
            *(["    object_write_calls::MinesTrace object_write(host);"] if name == "ja2_save_mines_write" else []),
            *(["    object_write_calls::PatrolTrace object_write(host);"] if name == "ja2_save_patrol_write" else []),
            *(["    object_write_calls::MovementTrace object_write(host);"] if name == "ja2_save_movement_write" else []),
            *(["    object_write_calls::SectorTrace object_write(host);"] if name == "ja2_save_sector_write" else []),
            *(["    object_write_calls::KnowledgeTrace object_write(host, 0, 1);"] if name == "ja2_save_knowledge_write" else []),
            *(["    object_write_calls::KnowledgeTrace object_write(host, 2, 2);"] if name == "ja2_save_lua_write" else []),
            *(["    object_write_calls::KnowledgeTrace object_write(host, 3, 10);"] if name == "ja2_save_opponent_write" else []),
            *(["    object_write_calls::MessageTrace object_write(host);"] if name == "ja2_save_message_write" else []),
            *(["    object_write_calls::MapTempTrace object_write(host);"] if name == "ja2_save_map_temp_write" else []),
            *([f"    object_write_calls::MercTrace object_write(host, {MERC_WRITERS.index(name)});"]
              if name in MERC_WRITERS else []),
            *(["    object_write_calls::EmbeddedTrace object_write(host);"] if name == "ja2_save_embedded_write" else []),
            *([f"    object_write_calls::MilitiaTrace object_write(host, {int(name == 'ja2_save_militia_record_write')});"]
              if name in MILITIA_WRITERS else []),
            *([f"    object_write_calls::HistoryTrace object_write(host, {int(name == 'ja2_save_dynamic_dialogue_write')});"]
              if name in ARCHIVE_WRITERS else []),
            *([f"    object_write_calls::StatsTrace object_write(host, {int(name == 'ja2_save_incident_stats_write')});"]
              if name in STATS_WRITERS else []),
            *([f"    object_write_calls::CampaignTrace object_write(host, {CAMPAIGN_WRITERS[name]});"]
              if name in CAMPAIGN_WRITERS else []),
            *(["    object_write_calls::CursorTrace object_write(host);"] if cursor_write else []),
            *([f"    object_write_calls::DealerTrace object_write(host, {int(name == 'ja2_save_dealer_item_write')});"]
              if dealer_write else []),
            *([f"    object_write_calls::FlightTrace object_write(host, {FLIGHT[name]});"]
              if name in FLIGHT else []),
            *(["    object_write_calls::ExplosionTrace object_write(host);"] if explosion_write else []),
            *(["    object_write_calls::StrategicAiTrace object_write(host);"] if ai_write else []),
            *(["    object_write_calls::ScheduleTrace object_write(host);"] if schedule_write else []),
            *([f"    object_write_calls::VehicleTrace object_write(host, {int(name.endswith('_movement_write'))});"]
              if name in vehicle_writers else []),
            *([f"    object_write_calls::LeaveTrace object_write(host, {int(name == 'ja2_save_renewal_write')});"]
              if name in LEAVE_WRITERS else []),
            *([f"    object_write_calls::ShippingTrace object_write(host, {int(name == 'ja2_save_orders_write')});"]
              if name in SHIPPING_WRITERS else []),
            *([f"    object_write_calls::QuoteTrace object_write(host, {QUOTE_WRITERS[name]});"]
              if name in QUOTE_WRITERS else []),
            *([f"    object_write_calls::TurnTrace object_write(host, {int(name == 'ja2_save_team_turn_write')});"]
              if name in TURN_WRITERS else []),
            *(["    world_io_calls::Trace world_io(host, source);"] if world_io else []),
            *(["    pool_write_calls::Trace pool_write(host);"] if writing_pool else []),
            *(["    pool_read_calls::Trace pool_read(host);"] if reading_pool else []),
            *(["    late_pool_calls::Trace late_pool(host);"] if late_pool else []),
            *(["    held_pool_calls::Trace held_pool(selected, version, empty, host);"] if holding_pool else []),
            *(["    pool_capture_calls::Trace pool_capture(slot, host);"] if capturing_pool else []),
            *(["    read_header_calls::Trace read_header(size, host);"] if reading_header else []),
            *(["    scan_calls::Trace scan(mode, start, rows, host);"] if scanning else []),
            *(["    display_calls::Trace display(width, height, interface_width, wide, host);"] if displaying else []),
            *(["    paint_calls::Trace paint(host);"] if painting else []),
            *(["    const key_calls::Before before(state, keys, num, down);"] if name == "ja2_input_key" else []),
            *(["    decor_calls::Trace pieces(area, clip, flags, tile, context, visit);"] if tiles else []),
            *(["    const decor_calls::Before before(data, bytes, pitch, width, height, rect, style, fill, shade, entries);"]
              if name == "ja2_input_gui_pixels" else []),
            *([f"    frame_calls::Before transfer({args});"] if name == "ja2_blt_video_transfer" else []),
            *(["    const voice_check::History history_before(*state, operation, id, outcome);"]
              if name == "ja2_audio_history" else []),
            f"    auto observed = __real_{name}({args});",
            *(["    const bool soldierPreviousPending = pendingSoldierTargets.load() || pendingSoldierBodies.load();",
               "    pendingSoldierTargets.store(observed.checks & 65535);",
               "    pendingSoldierBodies.store((observed.checks >> 16) & 65535);",
               "    earlySoldierTargets.fetch_add(observed.checks & 65535);",
               "    earlySoldierBodies.fetch_add((observed.checks >> 16) & 65535);"]
              if name == "ja2_save_soldier_checked_prefix_187" else []),
            *(["    savedTables = savedTables == 2 ? 3 : 256;"]
              if name == "ja2_save_dealer_status_count" else []),
            *(["    savedTables = savedTables == 3 ? 4 : 256;"]
              if name == "ja2_save_general_layout" else []),
            *(["    savedTables = savedTables == 4 ? 5 : 256;"]
              if name == "ja2_save_general_restore" else []),
            *(["    mineCount = count; mineRecords = observed.count;",
               "    mineWidth = observed.bytes_per_record; mineNext = observed.next_table;",
               "    savedTables = table + 4u == savedTables ? 120u + table : 256;"]
              if name == "ja2_save_mine_records" else []),
            *(["    savedTables = table >= 1 && table <= 3 && 120u + table == savedTables ? table + 5u : 256;"]
              if name == "ja2_save_mine_records_confirm" else []),
            *(["    savedTables = step + 26u == savedTables ? savedTables + 1 : 256;"]
              if name == "ja2_save_delivery_action" else []),
            *(["    campaignVersion = version; campaignAction = observed;",
               "    savedTables = block >= 1 && block <= 11 && block + 34u == savedTables ? 140u + block : 256;"]
              if name == "ja2_save_campaign_block" else []),
            *(["    savedTables = block >= 1 && block <= 11 && 140u + block == savedTables ? block + 35u : 256;"]
              if name == "ja2_save_campaign_block_confirm" else []),
            *(["    finalVersion = version; finalAction = observed;",
               "    savedTables = step >= 1 && step <= 3 && step + 45u == savedTables ? 160u + step : 256;"]
              if name == "ja2_save_final_action" else []),
            *(["    savedTables = step >= 1 && step <= 3 && 160u + step == savedTables ? step + 46u : 256;"]
              if name == "ja2_save_final_action_confirm" else []),
            *postload_steps(name),
            *resume_steps(name, test_version),
            *(["    if (inputFlowPending || previous != inputFlowPrevious) inputFlowInvalid = true;",
               "    if (previous == 1) inputFlowCapacity = value;",
               "    inputFlowPending = true; inputFlowValue = value; inputFlowCandidate = observed;"]
              if name == "ja2_save_input_flow" else []),
            *(["    if (!inputFlowPending || previous != inputFlowPrevious || value != inputFlowValue || candidate != inputFlowCandidate) inputFlowInvalid = true;",
               "    inputFlowPending = false;",
               "    inputFlowPrevious = observed == 1 && candidate >= 1 && candidate <= 3 ? candidate : 0;"]
              if name == "ja2_save_input_flow_confirm" else []),
            *(["    if (headerFlowPending || previous != headerFlowPrevious) headerFlowInvalid = true;",
               "    headerFlowPending = true; headerFlowValue = value; headerFlowCandidate = observed;"]
              if name == "ja2_save_header_flow" else []),
            *(["    if (!headerFlowPending || previous != headerFlowPrevious || value != headerFlowValue || candidate != headerFlowCandidate) headerFlowInvalid = true;",
               "    headerFlowPending = false;",
               "    headerFlowPrevious = observed == 1 && candidate >= 1 && candidate <= 3 ? candidate : 0;"]
              if name == "ja2_save_header_flow_confirm" else []),
            *(["    if (gatePending || previous != gatePrevious) gateInvalid = true;",
               "    gatePending = true; gateValue = value; gateCandidate = observed;"]
              if name == "ja2_save_gate_step" else []),
            *(["    if (!gatePending || previous != gatePrevious || value != gateValue || candidate != gateCandidate) gateInvalid = true;",
               "    gatePending = false;",
               "    gatePrevious = observed == 1 && candidate >= 10 && candidate <= 14 ? candidate : 0;"]
              if name == "ja2_save_gate_step_confirm" else []),
            *(["    if (prefixPending || previous != prefixPrevious) prefixInvalid = true;",
               "    prefixPending = true;"] if name == "ja2_save_prefix_step" else []),
            *(["    if (!prefixPending || previous != prefixPrevious) prefixInvalid = true;",
               "    prefixPending = false; prefixPrevious = previous == 5 ? 0 : previous + 1;"]
              if name == "ja2_save_prefix_step_confirm" else []),
            *(["    if (chainPending || previous != chainPrevious) chainInvalid = true;",
               "    chainPending = true;"] if name == "ja2_save_chain_step" else []),
            *(["    if (!chainPending || previous != chainPrevious) chainInvalid = true;",
               "    chainPending = false; chainPrevious = previous == 20 ? 0 : previous + 1;"]
              if name == "ja2_save_chain_step_confirm" else []),
            *(["    if (!previous) { handoffTotal = total; handoffInitial = initial; }",
               "    if (handoffPending || previous != handoffPrevious || total != handoffTotal || initial != handoffInitial) handoffInvalid = true;",
               "    handoffPending = true; handoffAccepted = accepted; handoffCandidate = observed;"]
              if name == "ja2_save_handoff_step" else []),
            *(["    if (!handoffPending || previous != handoffPrevious || total != handoffTotal || initial != handoffInitial ||",
               "        accepted != handoffAccepted || candidate != handoffCandidate) handoffInvalid = true;",
               "    handoffPending = false;",
               "    handoffPrevious = observed == 1 && (candidate == 1 || candidate == 2) ? candidate : 0;"]
              if name == "ja2_save_handoff_step_confirm" else []),
            *(["    if (teardownReady || teardownPending) teardownInvalid = true;",
               "    teardownReady = observed == 1 && candidate == 3;"]
              if name == "ja2_save_handoff_step_confirm" and "ja2_save_teardown_plan" in names else []),
            *(["    if (!teardownReady) initInvalid = true;"]
              if name == "ja2_save_inventory_init_plan" and
              {"ja2_save_teardown_plan", "ja2_save_handoff_step_confirm"} <= names else []),
            *(["    if (initPending || initConfirmed) initInvalid = true;",
               "    initPending = true; initCandidate = observed;"]
              if name == "ja2_save_inventory_init_plan" else []),
            *(["    if (!initPending || candidate != initCandidate) initInvalid = true;",
               "    initPending = false; initConfirmed = observed == 1;"]
              if name == "ja2_save_inventory_init_plan_confirm" else []),
            *(["    if (!initConfirmed || initPending) clockPlanInvalid = true;"]
              if name == "ja2_save_tactical_clock_plan" and "ja2_save_inventory_init_plan" in names else []),
            *(["    if (clockPending || clockConfirmed) clockPlanInvalid = true;",
               "    clockPending = true; clockCandidate = observed;"]
              if name == "ja2_save_tactical_clock_plan" else []),
            *(["    if (!clockPending || candidate != clockCandidate) clockPlanInvalid = true;",
               "    clockPending = false; clockConfirmed = observed == 1;"]
              if name == "ja2_save_tactical_clock_plan_confirm" else []),
            *(["    if (writerTailReady || writerTailPending) writerTailInvalid = true;",
               "    writerTailReady = observed == 1;"]
              if name == "ja2_save_return_plan_confirm" and "ja2_save_writer_tail_plan" in names else []),
            *(["    if (!writerTailReady) writerTailInvalid = true;"]
              if name == "ja2_save_writer_tail_plan" and "ja2_save_return_plan_confirm" in names else []),
            *(["    if (writerTailPending) writerTailInvalid = true;",
               "    writerTailReady = false; writerTailPending = true; writerTailCandidate = observed;"]
              if name == "ja2_save_writer_tail_plan" else []),
            *(["    if (!writerTailPending || std::memcmp(candidate.next, writerTailCandidate.next, 11)) writerTailInvalid = true;",
               "    writerTailPending = false;"]
              if name == "ja2_save_writer_tail_plan_confirm" else []),
            *(["    if (writerCampaignReady || writerCampaignPending) writerCampaignInvalid = true;",
               "    writerCampaignReady = observed == 1;"]
              if name == "ja2_save_writer_tail_plan_confirm" and "ja2_save_writer_campaign_plan" in names else []),
            *(["    if (!writerCampaignReady) writerCampaignInvalid = true;"]
              if name == "ja2_save_writer_campaign_plan" and "ja2_save_writer_tail_plan_confirm" in names else []),
            *(["    if (writerCampaignPending) writerCampaignInvalid = true;",
               "    writerCampaignReady = false; writerCampaignPending = true; writerCampaignCandidate = observed;"]
              if name == "ja2_save_writer_campaign_plan" else []),
            *(["    if (!writerCampaignPending || std::memcmp(candidate.next, writerCampaignCandidate.next, 22)) writerCampaignInvalid = true;",
               "    writerCampaignPending = false;"]
              if name == "ja2_save_writer_campaign_plan_confirm" else []),
            *(["    if (writerPostalReady || writerPostalPending) writerPostalInvalid = true;",
               "    writerPostalReady = observed == 1;"]
              if name == "ja2_save_writer_campaign_plan_confirm" and "ja2_save_writer_postal_plan" in names else []),
            *(["    if (!writerPostalReady) writerPostalInvalid = true;"]
              if name == "ja2_save_writer_postal_plan" and "ja2_save_writer_campaign_plan_confirm" in names else []),
            *(["    if (writerPostalPending) writerPostalInvalid = true;",
               "    writerPostalReady = false; writerPostalPending = true; writerPostalCandidate = observed;"]
              if name == "ja2_save_writer_postal_plan" else []),
            *(["    if (!writerPostalPending || std::memcmp(candidate.next, writerPostalCandidate.next, 30)) writerPostalInvalid = true;",
               "    writerPostalPending = false;"]
              if name == "ja2_save_writer_postal_plan_confirm" else []),
            *(["    if (writerCombatReady || writerCombatPending) writerCombatInvalid = true;",
               "    writerCombatReady = observed == 1;"]
              if name == "ja2_save_writer_postal_plan_confirm" and "ja2_save_writer_combat_plan" in names else []),
            *(["    if (!writerCombatReady) writerCombatInvalid = true;"]
              if name == "ja2_save_writer_combat_plan" and "ja2_save_writer_postal_plan_confirm" in names else []),
            *(["    if (writerCombatPending) writerCombatInvalid = true;",
               "    writerCombatReady = false; writerCombatPending = true; writerCombatCandidate = observed;"]
              if name == "ja2_save_writer_combat_plan" else []),
            *(["    if (!writerCombatPending || std::memcmp(candidate.next, writerCombatCandidate.next, 31)) writerCombatInvalid = true;",
               "    writerCombatPending = false;"]
              if name == "ja2_save_writer_combat_plan_confirm" else []),
            *(["    if (writerMilitiaReady || writerMilitiaPending) writerMilitiaInvalid = true;",
               "    writerMilitiaReady = observed == 1;"]
              if name == "ja2_save_writer_combat_plan_confirm" and "ja2_save_writer_militia_plan" in names else []),
            *(["    if (!writerMilitiaReady) writerMilitiaInvalid = true;"]
              if name == "ja2_save_writer_militia_plan" and "ja2_save_writer_combat_plan_confirm" in names else []),
            *(["    if (writerMilitiaPending) writerMilitiaInvalid = true;",
               "    writerMilitiaReady = false; writerMilitiaPending = true; writerMilitiaCandidate = observed;"]
              if name == "ja2_save_writer_militia_plan" else []),
            *(["    if (!writerMilitiaPending || std::memcmp(candidate.next, writerMilitiaCandidate.next, 32)) writerMilitiaInvalid = true;",
               "    writerMilitiaPending = false;"]
              if name == "ja2_save_writer_militia_plan_confirm" else []),
            *(["    if (writerQuestReady || writerQuestPending) writerQuestInvalid = true;",
               "    writerQuestReady = observed == 1;"]
              if name == "ja2_save_writer_militia_plan_confirm" and "ja2_save_writer_quest_plan" in names else []),
            *(["    if (!writerQuestReady) writerQuestInvalid = true;"]
              if name == "ja2_save_writer_quest_plan" and "ja2_save_writer_militia_plan_confirm" in names else []),
            *(["    if (writerQuestPending) writerQuestInvalid = true;",
               "    writerQuestReady = false; writerQuestPending = true; writerQuestCandidate = observed;"]
              if name == "ja2_save_writer_quest_plan" else []),
            *(["    if (!writerQuestPending || std::memcmp(candidate.next, writerQuestCandidate.next, 30)) writerQuestInvalid = true;",
               "    writerQuestPending = false;"]
              if name == "ja2_save_writer_quest_plan_confirm" else []),
            *(["    if (writerLaptopReady || writerLaptopPending) writerLaptopInvalid = true;",
               "    writerLaptopReady = observed == 1;"]
              if name == "ja2_save_writer_quest_plan_confirm" and "ja2_save_writer_laptop_plan" in names else []),
            *(["    if (!writerLaptopReady) writerLaptopInvalid = true;"]
              if name == "ja2_save_writer_laptop_plan" and "ja2_save_writer_quest_plan_confirm" in names else []),
            *(["    if (writerLaptopPending) writerLaptopInvalid = true;",
               "    writerLaptopReady = false; writerLaptopPending = true; writerLaptopCandidate = observed;"]
              if name == "ja2_save_writer_laptop_plan" else []),
            *(["    if (!writerLaptopPending || std::memcmp(candidate.next, writerLaptopCandidate.next, 31)) writerLaptopInvalid = true;",
               "    writerLaptopPending = false;"]
              if name == "ja2_save_writer_laptop_plan_confirm" else []),
            *(["    if (writerPrefixReady || writerPrefixPending) writerPrefixInvalid = true;",
               "    writerPrefixReady = observed == 1;"]
              if name == "ja2_save_writer_laptop_plan_confirm" and "ja2_save_writer_prefix_plan" in names else []),
            *(["    if (!writerPrefixReady) writerPrefixInvalid = true;"]
              if name == "ja2_save_writer_prefix_plan" and "ja2_save_writer_laptop_plan_confirm" in names else []),
            *(["    if (writerPrefixPending) writerPrefixInvalid = true;",
               "    writerPrefixReady = false; writerPrefixPending = true; writerPrefixCandidate = observed;"]
              if name == "ja2_save_writer_prefix_plan" else []),
            *(["    if (!writerPrefixPending || std::memcmp(candidate.next, writerPrefixCandidate.next, 13)) writerPrefixInvalid = true;",
               "    writerPrefixPending = false;"]
              if name == "ja2_save_writer_prefix_plan_confirm" else []),
            *(["    if (writerFixedReady || writerFixedPending) writerFixedInvalid = true;",
               "    writerFixedReady = observed == 1;"]
              if name == "ja2_save_writer_prefix_plan_confirm" and "ja2_save_writer_fixed_plan" in names else []),
            *(["    if (!writerFixedReady) writerFixedInvalid = true;"]
              if name == "ja2_save_writer_fixed_plan" and "ja2_save_writer_prefix_plan_confirm" in names else []),
            *(["    if (writerFixedPending) writerFixedInvalid = true;",
               "    writerFixedReady = false; writerFixedPending = true; writerFixedCandidate = observed;"]
              if name == "ja2_save_writer_fixed_plan" else []),
            *(["    if (!writerFixedPending || std::memcmp(candidate.pieces, writerFixedCandidate.pieces, 27)) writerFixedInvalid = true;",
               "    writerFixedPending = false;"]
              if name == "ja2_save_writer_fixed_plan_confirm" else []),
            *(["    if (writerTablesReady || writerTablesPending) writerTablesInvalid = true;",
               "    writerTablesReady = observed == 1;"]
              if name == "ja2_save_writer_fixed_plan_confirm" and "ja2_save_writer_tables_plan" in names else []),
            *(["    if (!writerTablesReady) writerTablesInvalid = true;"]
              if name == "ja2_save_writer_tables_plan" and "ja2_save_writer_fixed_plan_confirm" in names else []),
            *(["    if (writerTablesPending) writerTablesInvalid = true;",
               "    writerTablesReady = false; writerTablesPending = true; writerTablesCandidate = observed;"]
              if name == "ja2_save_writer_tables_plan" else []),
            *(["    if (!writerTablesPending || std::memcmp(candidate.pieces, writerTablesCandidate.pieces, 15)) writerTablesInvalid = true;",
               "    writerTablesPending = false;"]
              if name == "ja2_save_writer_tables_plan_confirm" else []),
            *(["    if (saveReturnReady || saveReturnPending) saveReturnInvalid = true;",
               "    saveReturnReady = observed == 1;"]
              if name == "ja2_save_header_sector_plan_confirm" and "ja2_save_return_plan" in names else []),
            *(["    if (!saveReturnReady) saveReturnInvalid = true;"]
              if name == "ja2_save_return_plan" and "ja2_save_header_sector_plan_confirm" in names else []),
            *(["    if (saveReturnPending) saveReturnInvalid = true;",
               "    saveReturnReady = false; saveReturnPending = true; saveReturnCandidate = observed;"]
              if name == "ja2_save_return_plan" else []),
            *(["    if (!saveReturnPending || std::memcmp(candidate.next, saveReturnCandidate.next, 25)) saveReturnInvalid = true;",
               "    saveReturnPending = false;"]
              if name == "ja2_save_return_plan_confirm" else []),
            *(["    if (headerSectorReady || headerSectorPending) headerSectorInvalid = true;",
               "    headerSectorReady = observed == 1;"]
              if name == "ja2_save_description_plan_confirm" and "ja2_save_header_sector_plan" in names else []),
            *(["    if (!headerSectorReady) headerSectorInvalid = true;"]
              if name == "ja2_save_header_sector_plan" and "ja2_save_description_plan_confirm" in names else []),
            *(["    if (headerSectorPending) headerSectorInvalid = true;",
               "    headerSectorReady = false; headerSectorPending = true; headerSectorCandidate = observed;"]
              if name == "ja2_save_header_sector_plan" else []),
            *(["    if (!headerSectorPending || std::memcmp(candidate.next, headerSectorCandidate.next, 27)) headerSectorInvalid = true;",
               "    headerSectorPending = false;"]
              if name == "ja2_save_header_sector_plan_confirm" else []),
            *(["    if (descriptionReady || descriptionPending) descriptionInvalid = true;",
               "    descriptionReady = observed == 1;"]
              if name == "ja2_save_header_state_plan_confirm" and "ja2_save_description_plan" in names else []),
            *(["    if (!descriptionReady) descriptionInvalid = true;"]
              if name == "ja2_save_description_plan" and "ja2_save_header_state_plan_confirm" in names else []),
            *(["    if (id != saveEntryId) descriptionInvalid = true;"]
              if name == "ja2_save_description_plan" and "ja2_save_entry_plan" in names else []),
            *(["    if (descriptionPending) descriptionInvalid = true;",
               "    descriptionReady = false; descriptionPending = true; descriptionId = id; descriptionCandidate = observed;"]
              if name == "ja2_save_description_plan" else []),
            *(["    if (!descriptionPending || id != descriptionId || std::memcmp(candidate.next, descriptionCandidate.next, 9)) descriptionInvalid = true;",
               "    descriptionPending = false;"]
              if name == "ja2_save_description_plan_confirm" else []),
            *(["    if (headerStateReady || headerStatePending) headerStateInvalid = true;",
               "    headerStateReady = observed == 1 && candidate.next[0] == 2;"]
              if name == "ja2_save_entry_plan_confirm" and "ja2_save_header_state_plan" in names else []),
            *(["    if (!headerStateReady) headerStateInvalid = true;"]
              if name == "ja2_save_header_state_plan" and "ja2_save_entry_plan_confirm" in names else []),
            *(["    if (headerStatePending) headerStateInvalid = true;",
               "    headerStateReady = false; headerStatePending = true; headerStateCandidate = observed;"]
              if name == "ja2_save_header_state_plan" else []),
            *(["    if (!headerStatePending || std::memcmp(candidate.next, headerStateCandidate.next, 24)) headerStateInvalid = true;",
               "    headerStatePending = false;"]
              if name == "ja2_save_header_state_plan_confirm" else []),
            *(["    if (saveEntryPending) saveEntryInvalid = true;",
               "    saveEntryPending = true; saveEntryId = id; saveEntryCandidate = observed;"]
              if name == "ja2_save_entry_plan" else []),
            *(["    if (!saveEntryPending || id != saveEntryId || std::memcmp(candidate.next, saveEntryCandidate.next, 45)) saveEntryInvalid = true;",
               "    saveEntryPending = false;"]
              if name == "ja2_save_entry_plan_confirm" else []),
            *(["    if (!sectionFinalPlanConfirmed || sectionFinalPlanPending) loadReturnPlanInvalid = true;"]
              if name == "ja2_save_load_return_plan" and "ja2_save_section_final_plan" in names else []),
            *(["    if (loadReturnPlanPending || loadReturnPlanConfirmed) loadReturnPlanInvalid = true;",
               "    loadReturnPlanPending = true; loadReturnCandidate = observed;"]
              if name == "ja2_save_load_return_plan" else []),
            *(["    if (!loadReturnPlanPending || std::memcmp(candidate.next, loadReturnCandidate.next, 18)) loadReturnPlanInvalid = true;",
               "    loadReturnPlanPending = false; loadReturnPlanConfirmed = observed == 1;"]
              if name == "ja2_save_load_return_plan_confirm" else []),
            *(["    if (!loadReturnPlanConfirmed || loadReturnPlanPending) teardownInvalid = true;",
               "    loadReturnPlanConfirmed = false;"]
              if name == "ja2_save_teardown_plan" and "ja2_save_load_return_plan" in names else []),
            *(["    if (!keyMinesPlanConfirmed || keyMinesPlanPending) sectionFinalPlanInvalid = true;"]
              if name == "ja2_save_section_final_plan" and "ja2_save_key_mines_plan" in names else []),
            *(["    if (sectionFinalPlanPending || sectionFinalPlanConfirmed) sectionFinalPlanInvalid = true;",
               "    sectionFinalPlanPending = true; sectionFinalCandidate = observed;"]
              if name == "ja2_save_section_final_plan" else []),
            *(["    if (!sectionFinalPlanPending || std::memcmp(candidate.next, sectionFinalCandidate.next, 21)) sectionFinalPlanInvalid = true;",
               "    sectionFinalPlanPending = false; sectionFinalPlanConfirmed = observed == 1;"]
              if name == "ja2_save_section_final_plan_confirm" else []),
            *(["    if (!sectionFinalPlanConfirmed || sectionFinalPlanPending) teardownInvalid = true;",
               "    sectionFinalPlanConfirmed = false;"]
              if name == "ja2_save_teardown_plan" and "ja2_save_section_final_plan" in names else []),
            *(["    if (!questNpcPlanConfirmed || questNpcPlanPending) keyMinesPlanInvalid = true;"]
              if name == "ja2_save_key_mines_plan" and "ja2_save_quest_npc_plan" in names else []),
            *(["    if (keyMinesPlanPending || keyMinesPlanConfirmed) keyMinesPlanInvalid = true;",
               "    keyMinesPlanPending = true; keyMinesCandidate = observed;"]
              if name == "ja2_save_key_mines_plan" else []),
            *(["    if (!keyMinesPlanPending || std::memcmp(candidate.next, keyMinesCandidate.next, 41)) keyMinesPlanInvalid = true;",
               "    keyMinesPlanPending = false; keyMinesPlanConfirmed = observed == 1;"]
              if name == "ja2_save_key_mines_plan_confirm" else []),
            *(["    if (!keyMinesPlanConfirmed || keyMinesPlanPending) teardownInvalid = true;",
               "    keyMinesPlanConfirmed = false;"]
              if name == "ja2_save_teardown_plan" and "ja2_save_key_mines_plan" in names else []),
            *(["    if (!groupMapsPlanConfirmed || groupMapsPlanPending) questNpcPlanInvalid = true;"]
              if name == "ja2_save_quest_npc_plan" and "ja2_save_group_maps_plan" in names else []),
            *(["    if (questNpcPlanPending || questNpcPlanConfirmed) questNpcPlanInvalid = true;",
               "    questNpcPlanPending = true; questNpcCandidate = observed;"]
              if name == "ja2_save_quest_npc_plan" else []),
            *(["    if (!questNpcPlanPending || std::memcmp(candidate.next, questNpcCandidate.next, 35)) questNpcPlanInvalid = true;",
               "    questNpcPlanPending = false; questNpcPlanConfirmed = observed == 1;"]
              if name == "ja2_save_quest_npc_plan_confirm" else []),
            *(["    if (!questNpcPlanConfirmed || questNpcPlanPending) teardownInvalid = true;",
               "    questNpcPlanConfirmed = false;"]
              if name == "ja2_save_teardown_plan" and "ja2_save_quest_npc_plan" in names else []),
            *(["    if (!soldierMailPlanConfirmed || soldierMailPlanPending) groupMapsPlanInvalid = true;"]
              if name == "ja2_save_group_maps_plan" and "ja2_save_soldier_mail_plan" in names else []),
            *(["    if (groupMapsPlanPending || groupMapsPlanConfirmed) groupMapsPlanInvalid = true;",
               "    groupMapsPlanPending = true; groupMapsCandidate = observed;"]
              if name == "ja2_save_group_maps_plan" else []),
            *(["    if (!groupMapsPlanPending || std::memcmp(candidate.next, groupMapsCandidate.next, 30)) groupMapsPlanInvalid = true;",
               "    groupMapsPlanPending = false; groupMapsPlanConfirmed = observed == 1;"]
              if name == "ja2_save_group_maps_plan_confirm" else []),
            *(["    if (!groupMapsPlanConfirmed || groupMapsPlanPending) teardownInvalid = true;",
               "    groupMapsPlanConfirmed = false;"]
              if name == "ja2_save_teardown_plan" and "ja2_save_group_maps_plan" in names else []),
            *(["    if (!eventPlanConfirmed || eventPlanPending) soldierMailPlanInvalid = true;"]
              if name == "ja2_save_soldier_mail_plan" and "ja2_save_event_prefix_plan" in names else []),
            *(["    if (soldierMailPlanPending || soldierMailPlanConfirmed) soldierMailPlanInvalid = true;",
               "    soldierMailPlanPending = true; soldierMailCandidate = observed;"]
              if name == "ja2_save_soldier_mail_plan" else []),
            *(["    if (!soldierMailPlanPending || std::memcmp(candidate.next, soldierMailCandidate.next, 24)) soldierMailPlanInvalid = true;",
               "    soldierMailPlanPending = false; soldierMailPlanConfirmed = observed == 1;"]
              if name == "ja2_save_soldier_mail_plan_confirm" else []),
            *(["    if (!soldierMailPlanConfirmed || soldierMailPlanPending) teardownInvalid = true;",
               "    soldierMailPlanConfirmed = false;"]
              if name == "ja2_save_teardown_plan" and "ja2_save_soldier_mail_plan" in names else []),
            *(["    if (!clockConfirmed || clockPending) eventPlanInvalid = true;"]
              if name == "ja2_save_event_prefix_plan" and "ja2_save_tactical_clock_plan" in names else []),
            *(["    if (eventPlanPending || eventPlanConfirmed) eventPlanInvalid = true;",
               "    eventPlanPending = true; eventCandidate = observed;"]
              if name == "ja2_save_event_prefix_plan" else []),
            *(["    if (!eventPlanPending || std::memcmp(candidate.next, eventCandidate.next, 25)) eventPlanInvalid = true;",
               "    eventPlanPending = false; eventPlanConfirmed = observed == 1;"]
              if name == "ja2_save_event_prefix_plan_confirm" else []),
            *(["    if (!eventPlanConfirmed || eventPlanPending) teardownInvalid = true;",
               "    eventPlanConfirmed = false;"]
              if name == "ja2_save_teardown_plan" and "ja2_save_event_prefix_plan" in names else []),
            *(["    if (!clockConfirmed || clockPending) teardownInvalid = true;",
               "    clockConfirmed = false;"]
              if name == "ja2_save_teardown_plan" and "ja2_save_tactical_clock_plan" in names else []),
            *(["    if (!initConfirmed || initPending) teardownInvalid = true;",
               "    initConfirmed = false;"]
              if name == "ja2_save_teardown_plan" and "ja2_save_inventory_init_plan" in names else []),
            *(["    if (!teardownReady) teardownInvalid = true;", "    teardownReady = false;"]
              if name == "ja2_save_teardown_plan" and "ja2_save_handoff_step_confirm" in names else []),
            *(["    if (teardownPending) teardownInvalid = true;",
               "    teardownPending = true; teardownCandidate = observed;"]
              if name == "ja2_save_teardown_plan" else []),
            *(["    if (!teardownPending || candidate != teardownCandidate) teardownInvalid = true;",
               "    teardownPending = false;"]
              if name == "ja2_save_teardown_plan_confirm" else []),
            *(["    if (!previous) routeBound = 0;",
               "    if (previous == 2 && (routePending || bool(accepted) != bool(routeBound))) handoffInvalid = true;"]
              if name == "ja2_save_handoff_step" and "ja2_save_pool_route" in names else []),
            *(["    if (handoffPending || handoffPrevious != 2 || routeBound) routeInvalid = true;"]
              if name == "ja2_save_pool_route" and "ja2_save_handoff_step" in names else []),
            *(["    if (routePending) routeInvalid = true;",
               "    routePending = true; routeSelected = selected; routeCandidate = observed;"]
              if name == "ja2_save_pool_route" else []),
            *(["    if (!routePending || selected != routeSelected || candidate != routeCandidate) routeInvalid = true;",
               "    routePending = false; routeBound = observed == 1 ? candidate : 0;"]
              if name == "ja2_save_pool_route_confirm" else []),
            *(["    if (routeBound != 1) ++other_ja2_save_late_pool;",
               "    routeBound = 0;"] if late_pool and "ja2_save_pool_route" in names else []),
            *(["    if (routeBound != 2) ++other_ja2_save_held_pool;",
               "    routeBound = 0;"] if holding_pool and "ja2_save_pool_route" in names else []),
            *(["    if (poolPending || field != poolField) poolInvalid = true;",
               "    poolPending = true; poolValue = value; poolCandidate = observed;",
               "    if (field == 0) ++poolStarts;"] if name == "ja2_save_pool_step" else []),
            *(["    if (!poolPending || field != poolField || value != poolValue || candidate != poolCandidate) poolInvalid = true;",
               "    if (field == 3 && candidate) ++poolSelections;",
               "    poolPending = false; poolField = candidate && field < 3 ? field + 1u : 0u;"]
              if name == "ja2_save_pool_step_confirm" else []),
            *entry_steps(name),
            *reinforce_steps(name),
            # The lights reader asks for table 2 between sections 12 and 13.
            # Keep 101..118 pending until the same decision is confirmed.
            *(["    sectionVersion = version; sectionAction = observed;",
               "    savedTables = section + (section <= 12 ? 7u : 8u) == savedTables ? 100u + section : 256;"]
              if name == "ja2_save_section_action" else []),
            *(["    savedTables = 100u + section == savedTables ? section + (section <= 12 ? 8u : 9u) : 256;"]
              if name == "ja2_save_section_action_confirm" else []),
            *(["    savedTables = (table == 2 ? 20u : unsigned(table)) == savedTables ? savedTables + 1 : 256;"]
              if name == "ja2_save_table_layout" else []),
            *(["    npcLists = backup == npcLists ? npcLists + 1 : 256;"]
              if name == "ja2_save_npc_quotes" else []),
            *(["    knowledgeFields = field == knowledgeFields ? knowledgeFields + 1 : 256;"]
              if name == "ja2_save_knowledge_bytes" else []),
            *(["    ++mapFiles;"] if name == "ja2_save_sector_file" else []),
            # Current saves: count, item rows, opinion width, final action (including empty inventories).
            *(["    profileSteps = !profileSteps && observed >= 0 ? uint32_t(observed) + 2 : UINT32_MAX;"]
              if name == "ja2_save_profile_items" else []),
            *(["    profileSteps = profileSteps > 2 && profileSteps != UINT32_MAX ? profileSteps - 1 : UINT32_MAX;"]
              if name == "ja2_save_profile_item" else []),
            *(["    profileSteps = profileSteps == 2 && observed == 6 ? 1 : UINT32_MAX;"]
              if name == "ja2_save_opinion_columns" else []),
            *(["    profileSteps = profileSteps == 1 ? 0 : UINT32_MAX;"]
              if name == action_call else []),
            *(["    ++soldierSlots;",
               "    soldierStep = soldierStep ? 3 : active ? 1 : 0;"]
              if name == slot_call else []),
            *(["    if (soldierStep == 1) soldierStep = kind == 0 && !observed ? 2 : 3;",
               "    else if ((soldierStep == 2 && kind == 0) || soldierStep == 4) soldierStep = 3;"]
              if name == "ja2_save_nested_minimum" else []),
            *(["    soldierStep = soldierStep == 2 ? 4 : 3;",
               "    soldierNodes = observed;"] if name == "ja2_save_soldier_path_count" else []),
            *(["    if (soldierStep == 4 && soldierNodes) --soldierNodes; else soldierStep = 3;"]
              if name == "ja2_save_soldier_waypoint" else []),
            *(["    soldierStep = soldierStep == 4 && !soldierNodes ? 0 : 3;"]
              if name == keys_call else []),
            *(["    if (event == 2) ++embeddedPrefixes;"] if name == embedded_call else []),
            *(["    if (awaitingMail) ++other_ja2_save_soldier_table_read;",
               "    awaitingMail = observed == 1;",
               "    sectionRestores = 0;"] if name == "ja2_save_soldier_table_read" else []),
            *(["    if (awaitingMail && observed == 1) ++sectionRestores;"]
              if name == "ja2_save_restore_file" else []),
            *(["    if (!complete) ++other_ja2_save_load_mail;",
               "    else if (observed == 1) ++completedMailSections;"]
              if name == "ja2_save_load_mail" else []),
            *(["    ++mailLists;"] if name == "ja2_save_mail_count" else []),
            *(["    imp_calls::line.step(state.cursor, remaining, code, limit, measured, observed.action, "
               "observed.end, observed.next);"] if imp_page and name == "ja2_input_gui_wrap" else []),
            *(["    imp_calls::line.align(wrap, pixels, align, observed);"]
              if imp_page and name == "ja2_input_gui_line" else []),
            *(["    headerValidations.fetch_add(read_header.validations());",
               "    headerSuccesses.fetch_add(read_header.successes());"] if reading_header else []),
            *(["    displayRows.fetch_add(display.rows());"] if displaying else []),
            *([f"    if (!pendingSoldierTargets.load()) ++other_{name}; else --pendingSoldierTargets;"]
              if name == "ja2_save_soldier_target_187_checked" and "ja2_save_soldier_checked_prefix_187" in names else []),
            *([f"    if (!pendingSoldierBodies.load()) ++other_{name}; else --pendingSoldierBodies;"]
              if name == keys_call and "ja2_save_soldier_checked_prefix_187" in names else []),
            f"    {position}calls_{name}.fetch_add(1, std::memory_order_relaxed);",
        ]
        if name in ACTION_FIELDS:
            index = {"ja2_save_pool_route": "observed", "ja2_save_handoff_step": "observed",
                     "ja2_save_scan": "mode", "ja2_platform_step": "previous",
                     "ja2_audio_slots": "operation",
                     "ja2_audio_emitter": "operation",
                     "ja2_audio_gain": "operation",
                     "ja2_audio_space": "operation",
                     "ja2_audio_music": "event",
                     "ja2_audio_control": "operation",
                     "ja2_audio_select": "operation",
                     "ja2_audio_history": "operation",
                     "ja2_audio_cache_admit": "observed",
                     "ja2_audio_cache_change": "operation",
                     "ja2_audio_cache_rule": "operation",
                     "ja2_audio_decode_frame": "observed",
                     "ja2_audio_decode_pcm": "observed",
                     "ja2_audio_movie_time": "observed.action",
                     "ja2_audio_movie_step": "observed.action",
                     "ja2_audio_media_read": "observed.status",
                     "ja2_audio_media_seek": "observed.status",
                     "ja2_platform_bink_slot": "observed",
                     "ja2_platform_bink_read": "observed",
                     "ja2_platform_bink_poll": "observed.action",
                     "ja2_platform_smk_open": "observed.action",
                     "ja2_platform_smk_slots": "observed.action",
                     "ja2_platform_smk_close": "observed.action",
                     "ja2_platform_smk_frame": "observed.action",
                     "ja2_platform_smk_audio": "observed.action",
                     "ja2_platform_player_service": "observed",
                     "ja2_platform_player_state": "observed",
                     "ja2_platform_player_open": "observed",
                     "ja2_platform_splash": "observed.action",
                     "ja2_platform_logo": "observed.action",
                     "ja2_platform_boot": "observed.action",
                     "ja2_platform_intro_frame": "observed",
                     "ja2_platform_intro_media": "observed",
                     "ja2_platform_intro_event": "observed",
                     "ja2_platform_menu_toggle": "observed",
                     "ja2_platform_menu_geometry": "index",
                     "ja2_platform_menu_pictures": "unsigned(demo != 0)",
                     "ja2_platform_menu_frame": "observed",
                     "ja2_platform_menu_key": "observed",
                     "ja2_platform_menu_button": ("observed.redraws ? 3u + observed.redraws : "
                                                  "2u * observed.press + observed.release"),
                     "ja2_platform_menu_choice": "observed",
                     "ja2_platform_menu_style": "observed",
                     "ja2_platform_panel_paint": "platform_calls::panelBucket(observed.action)",
                     "ja2_platform_progress_poll": "observed",
                     "ja2_platform_progress_delay": "observed.wait",
                     "ja2_platform_loading_render": "observed",
                     "ja2_platform_loading_rect": "mode",
                     "ja2_platform_loading_id": "observed.action",
                     "ja2_platform_loading_source": "observed.route",
                     "ja2_platform_loading_field": "observed.field",
                     "ja2_platform_loading_candidate": "unsigned(observed.format) - 1u",
                     "ja2_platform_fade_request": "!observed.begin ? 0u : (incoming ? 1u : 2u)",
                     "ja2_platform_fade_callback": "!observed.consume ? 0u : observed.invoke ? 1u : incoming ? 2u : 3u",
                     "ja2_platform_fade_setup": "observed.prepare",
                     "ja2_platform_fade_due": "observed",
                     "ja2_platform_fade_step": "observed.black ? 2u : unsigned(observed.finish)",
                     "ja2_platform_fade_shade": "(pass == -1 ? 0u : 2u) + observed",
                     "ja2_platform_screen": "platform_calls::screenBucket(phase, observed.action)",
                     XML_LANGUAGE: "observed.known ? unsigned(observed.tag) : 8u", XML_LOCALE: "tag",
                     XML_LOAD: "xml_load_calls::bucket(schema, phase, status)",
                     "ja2_input_window": "kind", "ja2_input_project": "kind", "ja2_input_logical": "kind",
                     "ja2_blt_video_transfer": "kind", "ja2_blt_video_refresh": "phase",
                     "ja2_blt_scroll_grid": "kind", "ja2_blt_scroll_distance": "kind", "ja2_blt_scroll_turn": "extended",
                     "ja2_blt_scroll_sample": "mode", "ja2_blt_scroll_map": "observed.hit",
                     "ja2_blt_scroll_directions": "unsigned(check == 0)",
                     "ja2_blt_scroll_dialog": "observed", "ja2_blt_scroll_limits": "observed.count",
                     "ja2_input_confine": "request.kind",
                     "ja2_input_gui_resource": "input.kind",
                     "ja2_input_gui_bind_icon": "observed.source >= 2 && !observed.attach ? 4u : observed.source",
                     "ja2_input_gui_style": "edit.op", "ja2_input_gui_create": "kind",
                     "ja2_input_gui_draw": "canvas.bucket()",
                     "ja2_input_gui_forced": "unsigned(pressed != 0)",
                     "ja2_input_gui_ink": "observed.change_fore + 2u * observed.change_shadow + 4u * observed.rgb",
                     "ja2_input_gui_release": "observed.previous + unsigned(observed.restore)",
                     "ja2_input_gui_sweep": "observed.status",
                     "ja2_input_gui_vacancy": "observed.valid",
                     "ja2_input_gui_picture_add": "observed.slot < 0 ? 0u : unsigned(kind) + 1u",
                     "ja2_input_gui_picture_drop": "observed.action",
                     "ja2_input_gui_picture_swap": "observed.accepted + observed.release",
                     "ja2_input_gui_overlay": "observed.style ? observed.style - 1u : 0u",
                     "ja2_input_gui_pixels": "style ? style - 1u : 0u",
                     "ja2_input_gui_control": "op", "ja2_input_gui_paint": "op",
                     "ja2_input_gui_place": "observed.valid",
                     "ja2_input_register": "unsigned(observed.id != 0)", "ja2_input_mutate": "op",
                     "ja2_input_notice": "observed ? phase + 1u : 0u",
                     "ja2_input_cursor": "observed.changed + unsigned(observed.apply)",
                     "ja2_input_help": "op", "ja2_input_help_frame": "observed.write_timer + 2u * observed.draw",
                     "ja2_input_region": "observed.allowed", "ja2_input_region_button": "observed.effect",
                     "ja2_input_focus": "op", "ja2_input_queue": "operation",
                     "ja2_file_query_result": "action - 2u"}.get(name, "observed.action")
            lines += [
                f"    const auto actionIndex = {index};",
                f"    if (actionIndex < {len(ACTION_FIELDS[name])}) actions_{name}[actionIndex].fetch_add(1, std::memory_order_relaxed);",
            ]
        if name == "ja2_file_publish":
            lines += [
                "    if (observed.status == JA2_FILE_INSERTED) publishedIds.fetch_add(1, std::memory_order_relaxed);",
                "    if (observed.status == JA2_FILE_MISSING) missingIds.fetch_add(1, std::memory_order_relaxed);",
                "    if (observed.status == JA2_FILE_DUPLICATE) repeatedIds.fetch_add(1, std::memory_order_relaxed);",
            ]
        if name == "ja2_file_begin_io":
            lines += [
                "    if (observed.action == JA2_FILE_IO_READ) ioReads.fetch_add(1, std::memory_order_relaxed);",
                "    if (observed.action == JA2_FILE_IO_WRITE) ioWrites.fetch_add(1, std::memory_order_relaxed);",
            ]
        if name == "ja2_save_message_encode":
            lines.append("    message_calls::current.observe(false, observed.bytes);")
        if name == "ja2_save_message_decode":
            lines += [
                "    message_calls::current.observe(true, wire.bytes);",
                "    if (observed.time) messageTimes.fetch_add(1, std::memory_order_relaxed);",
                "    constexpr unsigned char zero[12]{};",
                "    if (wire.bytes[27] || std::memcmp(wire.bytes+12, zero, sizeof(zero)))",
                "        messagePadding.fetch_add(1, std::memory_order_relaxed);",
            ]
        if name == "ja2_save_message_plan":
            lines += [
                "    if (channel < 3 && priority == 1 && !disabled && !compressed &&",
                "        (color == 0x1af1 || color == 0x1af2)) {",
                "        const unsigned enabled = color - 0x1af1;",
                "        if (filter == (channel == 1 ? int(enabled) : -1))",
                "            routeMask.fetch_or(1ULL << (3*enabled + channel));",
                "    }",
            ]
        if name == "ja2_laptop_flow_lines":
            lines += [
                "    if (!single && !chinese && count && input && input[0] == 'R') {",
                "        if (count == 3 && input[1] == 177 && input[2] == 'S') ++flowMarkers[0];",
                "        const auto n = flowMarkers[1].load();",
                "        if (n < 260 && count == 4 && input[1] == '0' + int(n / 100) &&",
                "            input[2] == '0' + int(n / 10 % 10) && input[3] == '0' + int(n % 10)) ++flowMarkers[1];",
                "    }",
            ]
        if name == "ja2_laptop_wrap_run":
            lines.append("    if (style.mode >= 1 && style.mode <= 3) ++wrapModes[style.mode - 1];")
        if name == LIGHTING:
            lines += [
                "    if (high != (position & 255u) || factor != (position < 256 ? 0.48f : 0.80f))",
                f"        ++other_{name};",
            ]
        if condition:
            lines.append(f"    if ({condition}) other_{name}.fetch_add(1, std::memory_order_relaxed);")
        if name in INSERT_RESULTS:
            lines.append(f"    else ++results_{name}[observed];")
        if name == "ja2_save_file_next":
            lines.append("    pendingFile = file; pendingAction = observed;")
        if name == "ja2_save_file_next_confirm":
            lines.append("    pendingFile = 0;")
        if name == restore_call:
            action = "observed.value" if name.endswith("_checked") else "observed"
            lines += ["    if (!phase) restoreSize = size;",
                      "    if (phase == 3) ++restoredFiles;",
                      f"    restorePhase = phase == 3 ? 0 : {action};"]
        if name == "ja2_audio_button":
            lines.append("    button_audio::begin(observed);")
        if name == "ja2_audio_button_result":
            lines.append("    button_audio::finish(playback, observed);")
        if name in FIELD_WRITES:
            lines.append(f"    if (destination && !observed.status && observed.length) ++utf16Writes[{FIELD_WRITES[name]}];")
        if name == XML_TABLE:
            lines += [
                "    if (observed.status == JA2_XML_TABLE_OK && observed.action != JA2_XML_TABLE_ACTION_NONE) {",
                "        if (event != JA2_XML_TABLE_EVENT_END || observed.action != JA2_XML_TABLE_ACTION_COMMIT ||",
                "            observed.rejection != JA2_XML_TABLE_REJECTION_NONE || !observed.units ||",
                "            observed.units > 128 || observed.index >= 500) ++rejectedRows;",
                "        else if (schema == JA2_XML_TABLE_SCHEMA_SENDER_NAME_LIST) ++senders;",
                "        else if (schema == JA2_XML_TABLE_SCHEMA_HISTORY) ++historyRows;",
                "        else ++rejectedRows;",
                "    }",
            ]
        if name == XML_PAIR:
            lines += [
                "    if (observed.status == JA2_XML_PAIR_OK && observed.action != JA2_XML_PAIR_ACTION_NONE) {",
                "        const bool ore = schema == JA2_XML_PAIR_SCHEMA_MINERALS;",
                "        if (event != JA2_XML_PAIR_EVENT_END || observed.action != JA2_XML_PAIR_ACTION_COMMIT ||",
                "            observed.rejection != JA2_XML_PAIR_REJECTION_NONE || observed.index >= 255 ||",
                "            !observed.first_units || observed.first_units > (ore ? 50u : 128u) ||",
                "            !observed.second_units || observed.second_units > (ore ? 50u : 640u)) ++rejectedPairs;",
                "        else if (schema == JA2_XML_PAIR_SCHEMA_EMAIL_MERC_AVAILABLE) ++available;",
                "        else if (schema == JA2_XML_PAIR_SCHEMA_EMAIL_MERC_LEVEL_UP) ++levelUp;",
                "        else if (ore) ++minerals;",
                "        else ++rejectedPairs;",
                "    }",
            ]
        if name == XML_MAP:
            lines += [
                "    if (observed.status == JA2_XML_MAP_OK && observed.action >= JA2_XML_MAP_SET_BRIEFING &&",
                "        observed.action <= JA2_XML_MAP_TRANSLATE_DESTINATION && event == JA2_XML_MAP_END)",
                "        ++mapTotals[observed.action - 1];",
            ]
        if name == XML_LIST:
            lines += [
                "    if (observed.status == JA2_XML_LIST_OK && observed.action >= JA2_XML_LIST_SENDER &&",
                "        observed.action <= JA2_XML_LIST_NAME && event == JA2_XML_LIST_END)",
                "        ++listTotals[observed.action - 1];",
            ]
        if name == XML_RECORD:
            lines.append("    record_calls::observe(schema, localized, event, observed);")
        lines += ["    return observed;", "}",
                  f"static_assert(std::is_same_v<decltype({name}), decltype(__wrap_{name})>);"]
        extra, values = "", ""
        if name in POOL_HOSTS:
            extra = " %llu %llu"
            values = (f", host_{name}.visits.load(), "
                      f"host_{name}.offset(reinterpret_cast<unsigned long long>(&__wrap_{name}))")
        if name in INSERT_RESULTS:
            extra += " %llu %llu"
            values += f", results_{name}[0].load(), results_{name}[1].load()"
        if name in INSERT_NATIVE:
            extra += " %llu"
            values += f", native_{name}.load()"
        if name in MAP_RECORD_NATIVE:
            extra, values = " %llu %llu", f", native_{name}.load(), mismatch_{name}.load()"
        if name in ACTION_FIELDS:
            length = len(ACTION_FIELDS[name])
            extra, values = " %llu" * length, "".join(f", actions_{name}[{i}].load()" for i in range(length))
        if name == "ja2_save_soldier_checked_prefix_187":
            extra, values = " %llu %llu", ", earlySoldierTargets.load(), earlySoldierBodies.load()"
        if name == SHELL_READER:
            extra = " %llu" * len(SHELL_FIELDS)
            values = "".join(f", object_read_calls::ShellTrace::{field}.load()"
                             for field in ("visits[0]", "visits[1]", "visits[2]", "slots", "lists", "items"))
        if name == "ja2_save_pool_step":
            extra, values = " %llu %llu", ", poolStarts.load(), poolSelections.load()"
        if name == "ja2_save_read_header":
            extra, values = " %llu %llu", ", headerValidations.load(), headerSuccesses.load()"
        if name == "ja2_file_publish":
            extra, values = " %llu %llu %llu", ", publishedIds.load(), missingIds.load(), repeatedIds.load()"
        if name == "ja2_file_begin_io":
            extra, values = " %llu %llu", ", ioReads.load(), ioWrites.load()"
        if name == "ja2_save_message_decode":
            extra, values = " %llu %llu", ", messageTimes.load(), messagePadding.load()"
        if name == "ja2_save_individual_militia_write":
            extra, values = " %llu", ", object_write_calls::MilitiaTrace::members.load()"
        if name == "ja2_save_message_display":
            extra, values = " %llu", ", displayRows.load()"
        if name == "ja2_save_message_plan":
            extra, values = " %llu", ", routeMask.load()"
        if name == "ja2_laptop_flow_lines":
            extra = " %llu %llu"
            values = ", flowMarkers[0].load(), flowMarkers[1].load()"
        if name == "ja2_laptop_wrap_run":
            extra = " %llu %llu %llu"
            values = ", wrapModes[0].load(), wrapModes[1].load(), wrapModes[2].load()"
        if name == "ja2_audio_button":
            extra = " %llu %llu %llu %llu"
            values = ", button_audio::samples.load(), button_audio::files.load(), button_audio::completed.load(), button_audio::errors.load()"
        if name == XML_TABLE:
            extra, values = " %llu %llu %llu", ", senders.load(), historyRows.load(), rejectedRows.load()"
        elif name == XML_PAIR:
            extra = " %llu %llu %llu %llu"
            values = ", available.load(), levelUp.load(), minerals.load(), rejectedPairs.load()"
        elif name == XML_MAP:
            extra = " %llu" * len(XML_FIELDS[XML_MAP])
            values = "".join(f", mapTotals[{idx}].load()" for idx in range(len(XML_FIELDS[XML_MAP])))
        elif name == XML_LIST:
            extra = " %llu" * len(XML_FIELDS[XML_LIST])
            values = "".join(f", listTotals[{idx}].load()" for idx in range(len(XML_FIELDS[XML_LIST])))
        elif name == XML_RECORD:
            size = len(XML_FIELDS[XML_RECORD])
            extra = " %llu" * size
            values = "".join(f", record_calls::totals[{idx}].load()" for idx in range(size))
        end = "" if name in INSERT_NATIVE else "\\n"
        rows.append(f'    if (std::fprintf(file, "{name} %llu %llu{extra}{end}", calls_{name}.load(), '
                    f'other_{name}.load(){values}) < 0) ok = false;')
        if name in INSERT_NATIVE:
            rows += ["    {", f"        std::lock_guard guard(lock_{name});",
                     f"        for (auto [offset, count] : sites_{name})",
                     '            if (std::fprintf(file, " %llu %llu", offset, count) < 0) ok = false;',
                     "        if (std::fputc('\\n', file) == EOF) ok = false;", "    }"]
    if {"ja2_audio_slots", "ja2_audio_emitter"} <= names:
        lines += ["unsigned long long soundSourceCalls(unsigned i) {",
                  "    return i < 4 ? actions_ja2_audio_slots[i].load() : actions_ja2_audio_emitter[i - 4].load();",
                  "}"]
    if {"ja2_audio_gain", "ja2_audio_space"} <= names:
        lines += ["unsigned long long soundLevelCalls(unsigned i) {",
                  "    return i < 4 ? actions_ja2_audio_gain[i].load() : actions_ja2_audio_space[i - 4].load();",
                  "}"]
    if "ja2_input_barrier" in names:
        lines.append("unsigned long long inputBarrierCalls() { return calls_ja2_input_barrier.load(); }")
    if "ja2_input_confine" in names:
        lines += ["unsigned long long inputConfineCalls(unsigned kind) {",
                  "    return actions_ja2_input_confine[kind].load();",
                  "}"]
    if {"ja2_input_window", "ja2_blt_viewport_to_window"} <= names:
        lines += ["unsigned long long inputWarpCalls(unsigned phase) {",
                  "    if (!phase) return actions_ja2_input_window[3].load();",
                  "    return calls_ja2_blt_viewport_to_window.load();",
                  "}"]
    if {"ja2_input_window", "ja2_input_project", "ja2_input_logical"} <= names:
        lines += ["unsigned long long inputClipCalls(unsigned phase) {",
                  "    if (!phase) return actions_ja2_input_window[2].load();",
                  "    if (phase == 1) return actions_ja2_input_project[2].load();",
                  "    return actions_ja2_input_logical[1].load();",
                  "}"]
    if "ja2_text_decode_fixed_utf16le_name" in names:
        lines.append("unsigned long long fixedNameCalls() { return calls_ja2_text_decode_fixed_utf16le_name.load(); }")
    if {"ja2_event_record_encode", "ja2_event_record_decode"} <= names:
        lines += ["unsigned long long eventRecordCalls(bool loading) {",
                  "    return loading ? calls_ja2_event_record_decode.load() : calls_ja2_event_record_encode.load();",
                  "}"]
    if {"ja2_save_soldier_checked_prefix_187", "ja2_save_soldier_target_187_checked", keys_call} <= names:
        rows.insert(0, "    if (pendingSoldierTargets.load() || pendingSoldierBodies.load()) ++other_ja2_save_soldier_checked_prefix_187;")
    if "ja2_save_writer_tail_plan" in names:
        rows.insert(0, "    if (writerTailReady || writerTailPending) ++other_ja2_save_writer_tail_plan;")
    if "ja2_save_writer_campaign_plan" in names:
        rows.insert(0, "    if (writerCampaignReady || writerCampaignPending) ++other_ja2_save_writer_campaign_plan;")
    if "ja2_save_writer_postal_plan" in names:
        rows.insert(0, "    if (writerPostalReady || writerPostalPending) ++other_ja2_save_writer_postal_plan;")
    if "ja2_save_writer_combat_plan" in names:
        rows.insert(0, "    if (writerCombatReady || writerCombatPending) ++other_ja2_save_writer_combat_plan;")
    if "ja2_save_writer_militia_plan" in names:
        rows.insert(0, "    if (writerMilitiaReady || writerMilitiaPending) ++other_ja2_save_writer_militia_plan;")
    if "ja2_save_writer_quest_plan" in names:
        rows.insert(0, "    if (writerQuestReady || writerQuestPending) ++other_ja2_save_writer_quest_plan;")
    if "ja2_save_writer_laptop_plan" in names:
        rows.insert(0, "    if (writerLaptopReady || writerLaptopPending) ++other_ja2_save_writer_laptop_plan;")
    if "ja2_save_writer_prefix_plan" in names:
        rows.insert(0, "    if (writerPrefixReady || writerPrefixPending) ++other_ja2_save_writer_prefix_plan;")
    if "ja2_save_writer_fixed_plan" in names:
        rows.insert(0, "    if (writerFixedReady || writerFixedPending) ++other_ja2_save_writer_fixed_plan;")
    if "ja2_save_writer_tables_plan" in names:
        rows.insert(0, "    if (writerTablesReady || writerTablesPending) ++other_ja2_save_writer_tables_plan;")
    if "ja2_save_return_plan" in names:
        rows.insert(0, "    if (saveReturnReady || saveReturnPending) ++other_ja2_save_return_plan;")
    if "ja2_save_header_sector_plan" in names:
        rows.insert(0, "    if (headerSectorReady || headerSectorPending) ++other_ja2_save_header_sector_plan;")
    if "ja2_save_description_plan" in names:
        rows.insert(0, "    if (descriptionReady || descriptionPending) ++other_ja2_save_description_plan;")
    if "ja2_save_header_state_plan" in names:
        rows.insert(0, "    if (headerStateReady || headerStatePending) ++other_ja2_save_header_state_plan;")
    if "ja2_save_entry_plan" in names:
        rows.insert(0, "    if (saveEntryPending) ++other_ja2_save_entry_plan;")
    if "ja2_save_load_return_plan" in names:
        rows.insert(0, "    if (loadReturnPlanPending || loadReturnPlanConfirmed) ++other_ja2_save_load_return_plan;")
    if "ja2_save_section_final_plan" in names:
        rows.insert(0, "    if (sectionFinalPlanPending || sectionFinalPlanConfirmed) ++other_ja2_save_section_final_plan;")
    if "ja2_save_key_mines_plan" in names:
        rows.insert(0, "    if (keyMinesPlanPending || keyMinesPlanConfirmed) ++other_ja2_save_key_mines_plan;")
    if "ja2_save_quest_npc_plan" in names:
        rows.insert(0, "    if (questNpcPlanPending || questNpcPlanConfirmed) ++other_ja2_save_quest_npc_plan;")
    if "ja2_save_group_maps_plan" in names:
        rows.insert(0, "    if (groupMapsPlanPending || groupMapsPlanConfirmed) ++other_ja2_save_group_maps_plan;")
    if "ja2_save_soldier_mail_plan" in names:
        rows.insert(0, "    if (soldierMailPlanPending || soldierMailPlanConfirmed) ++other_ja2_save_soldier_mail_plan;")
    if "ja2_save_event_prefix_plan" in names:
        rows.insert(0, "    if (eventPlanPending || eventPlanConfirmed) ++other_ja2_save_event_prefix_plan;")
    if "ja2_save_tactical_clock_plan" in names:
        rows.insert(0, "    if (clockPending || clockConfirmed) ++other_ja2_save_tactical_clock_plan;")
    if "ja2_save_inventory_init_plan" in names:
        rows.insert(0, "    if (initPending || initConfirmed) ++other_ja2_save_inventory_init_plan;")
    if "ja2_save_teardown_plan" in names:
        rows.insert(0, "    if (teardownPending || teardownReady) ++other_ja2_save_teardown_plan;")
    if "ja2_save_pool_route" in names:
        rows.insert(0, "    if (routePending) ++other_ja2_save_pool_route;")
    if "ja2_save_handoff_step" in names:
        rows.insert(0, "    if (!handoffInvalid && (handoffPending || handoffPrevious)) ++other_ja2_save_handoff_step;")
    if "ja2_save_pool_step" in names:
        rows.insert(0, "    if (!poolInvalid && (poolPending || poolField)) ++other_ja2_save_pool_step;")
    if "ja2_save_entry_alternate" in names:
        rows.insert(0, "    if (entryPhase != 256 && (entryPending || entryPhase != 1)) ++other_ja2_save_entry_alternate;")
    for kind, plan in enumerate(REINFORCE_INPUTS, 1):
        if plan in names:
            rows.insert(0, f"    if (reinforcePending == {kind}) ++other_{plan};")
    lines += ["bool writeRustCalls() {", '    auto* file = std::fopen("rust-calls.dat", "wx");',
              "    if (!file) return false;", "    bool ok = true;", *rows,
              "    return std::fclose(file) == 0 && ok;", "}"]
    return "\n".join(lines) + "\n"


def compile_counters(link, names, *, subset=False, imp_page=False):
    folders = [link.build / "foundation/generated", link.build / "generated"]
    headers = [path for folder in folders for path in folder.glob("ja2_*.h")]
    cpp, obj = link.work / "rust-calls.cpp", link.work / "rust-calls.o"
    test_version = False
    if "ja2_save_resume_plan" in names:
        # The counters themselves do not inherit the engine's compiler definitions.
        from game_probe import compile_inputs
        reader = "Ja2/SaveLoadGame.cpp"
        flags, _ = compile_inputs(link.build, reader, link.one("/" + reader + ".o"))
        macros = subprocess.check_output([*flags, "-E", "-dM", CACHE / "source" / reader], cwd=link.build)
        test_version = re.search(rb"^#define JA2TESTVERSION\b", macros, re.M) is not None
        getattr(link.run, "info", {})["ladeabschluss_phasen"] = 3 if test_version else 4
    cpp.write_text(source(headers, names, subset=subset, imp_page=imp_page, test_version=test_version))
    link.run(link.prefix + "zaehler", [link.compiler, "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror",
             "-iquote", RUST / "playtest", *("-I" + str(folder) for folder in folders), "-c", cpp, "-o", obj])
    undefined = link.run(link.prefix + "weiterleitung", ["nm", "-u", obj])
    require(set(re.findall(rb" U __real_(ja2_\w+)$", undefined, re.M)) == {s.encode() for s in names},
            "Aufrufzähler leiten unvollständig an Rust weiter")
    # Erst der Zähler referenziert die echten Funktionen in den statischen Rust-Archiven.
    link.inputs.insert(0, obj)
    return obj


def parse(data, expected):
    require(set(expected) == complete_exports(expected), "Unvollständige Exportmenge für die Aufrufzählung")
    counts = {}
    for line in data.splitlines():
        match = re.fullmatch(r"(ja2_\w+) ([0-9]+) ([0-9]+)((?: [0-9]+)*)", line)
        require(match is not None, "Ungültige Zählerzeile")
        name, calls, other = match[1], int(match[2]), int(match[3])
        require(name not in counts and other <= calls < 2**64, f"Ungültige Aufrufzahl {name}")
        if name == LIGHTING:
            require(calls == 512 and other == 0, "Falsche RGB565-Blockfolge beim Spielstart")
        if status_test(name) is None:
            require(other == 0, f"Unbekannte Statuszählung bei {name}")
            other = None
        counts[name] = {"aufrufe": calls, "status_abweichend": other}
        fields = XML_FIELDS.get(name, ())
        values = [int(n) for n in match[4].split()]
        if name in MOVE_HOSTS or name in INSERT_HOSTS:
            if name in INSERT_RESULTS:
                require(len(values) == (9 if name in INSERT_NATIVE else 4) and other == 0
                        and values[2] + values[3] == calls, f"Ungültige Einfügeergebnisse bei {name}")
                counts[name].update(null=values[2], erfolg=values[3])
                if name in INSERT_NATIVE:
                    require(sum(values[5:]) == values[4] <= calls, f"Abweichende Aufrufstellen bei {name}")
                    counts[name].update(zip(("nativ", "karte", "extra", "laden", "sonstige"), values[4:], strict=True))
                values = values[:2]
            require(values == [POOL_HOSTS[name], calls], f"Abweichender Pool-Host bei {name}")
            counts[name][name.removeprefix("ja2_save_pool_") + "_host"] = calls
            continue
        if name in GRAPHIC_HOSTS:
            require(values == [GRAPHIC_HOSTS[name], calls], f"Abweichender Grafik-Host bei {name}")
            counts[name][name.removeprefix("ja2_save_pool_graphic_") + "_host"] = calls
            continue
        if name in POOL_HOSTS:
            require(len(values) == 2 and values[POOL_HOSTS[name]] == calls and sum(values) == calls,
                    f"Abweichender nativer Pool-Host bei {name}: {values}, Rust {calls}")
            counts[name].update(pool_query_host=values[0], pool_locator_host=values[1])
            continue
        if name in MAP_RECORD_NATIVE:
            require(values == [calls, 0], f"Abweichende native Kartenaufrufe bei {name}: {values}, Rust {calls}")
            counts[name].update(nativ=values[0], zuordnung_falsch=values[1])
            continue
        if name == SHELL_READER:
            require(len(values) == len(SHELL_FIELDS) and sum(values[:3]) == calls,
                    "Unvollständige Aufteilung der Hüllenleser")
            counts[name].update(zip(SHELL_FIELDS, values))
            continue
        if name == "ja2_save_soldier_checked_prefix_187":
            require(len(values) == 2, "Fehlende tatsächliche Soldatenbesuche")
            counts[name].update(zip(("ziele", "koerper"), values))
            continue
        if name in ACTION_FIELDS:
            kinds = ACTION_FIELDS[name]
            require(len(values) == len(kinds) and sum(values) == calls, f"Ungültige Aktionszähler bei {name}")
            counts[name].update(zip(kinds, values))
            continue
        if name == "ja2_save_pool_step":
            require(len(values) == 2 and 0 <= values[1] <= values[0] <= calls,
                    "Ungültige Zähler der frühen IPQ-Wahl")
            counts[name].update(zip(("starts", "auswahl"), values))
            continue
        if name == "ja2_save_read_header":
            require(len(values) == 2 and 0 <= values[1] <= values[0] <= calls,
                    "Ungültige Kopfprüfungszähler")
            counts[name].update(zip(("validierungen", "erfolge"), values))
            continue
        if name == "ja2_file_publish":
            require(len(values) == 3 and sum(values) == calls, "Ungültige Kennungszähler")
            counts[name].update(zip(("eingetragen", "fehlend", "doppelt"), values))
            continue
        if name == "ja2_file_begin_io":
            require(len(values) == 2 and sum(values) <= calls, "Ungültige Dateiübertragungszähler")
            counts[name].update(zip(("lesen", "schreiben"), values))
            continue
        if name == "ja2_save_message_decode":
            require(len(values) == 2 and max(values) <= calls, "Ungültige Zähler für Kartenmeldungen")
            counts[name].update(zip(("zeit_ungleich_null", "fuellbytes_ungleich_null"), values))
            continue
        if name == "ja2_save_individual_militia_write":
            require(len(values) == 1 and (calls or not values[0]), "Ungültige Milizanzahl")
            counts[name]["mitglieder"] = values[0]
            continue
        if name == "ja2_save_message_display":
            require(len(values) == 1 and values[0] <= 255 * calls, "Ungültige Anzahl gezeichneter Kartenmeldungen")
            counts[name]["zeilen"] = values[0]
            continue
        if name == "ja2_save_message_plan":
            require(len(values) == 1 and values[0] < 64 and values[0].bit_count() <= calls,
                    "Ungültige Meldungswege")
            counts[name]["wege"] = values[0]
            continue
        if name == "ja2_laptop_flow_lines":
            require(len(values) == 2 and sum(values) <= calls and values[1] <= 260, "Ungültige Meldungszähler")
            counts[name].update(zip(("umbruch", "kurz"), values))
            continue
        if name == "ja2_laptop_wrap_run":
            require(len(values) == 3 and sum(values) == calls, "Unvollständige Zähler für den Textumbruch")
            counts[name].update(zip(("zeichnen", "seiten", "hoehe"), values))
            continue
        if name == "ja2_audio_button":
            require(len(values) == 4 and values[3] == 0 and sum(values[:2]) == values[2] <= calls,
                    "Unvollständige Weitergabe der Schaltflächenklänge")
            counts[name].update(zip(("samples", "dateien", "abgeschlossen"), values))
            continue
        require(len(fields) == len(values), f"Unerwartete Tabellenzähler bei {name}")
        if fields:
            require(sum(values) <= calls - other, "Mehr XML-Ergebnisse als Aufrufe")
            counts[name].update(zip(fields, values))
    require(counts.keys() == expected, "Unvollständige Aufrufzählung")
    if "ja2_save_read_header" in counts:
        header = counts["ja2_save_read_header"]
        require(header["status_abweichend"] == 0, "Abweichender Kopfleseablauf")
        if "ja2_save_header" in counts:
            require(header["validierungen"] == counts["ja2_save_header"]["aufrufe"],
                    "Fehlender Kopflesepfad vor der Stringprüfung")
    if "ja2_save_pool_capture" in counts:
        require(counts["ja2_save_pool_capture"]["status_abweichend"] == 0,
                "Abweichender Pool-Aufnahmeablauf")
    pair = {"ja2_save_strategic_ai_prefix_checked_187", "ja2_save_strategic_ai_prefix_recheck_187"}
    if pair <= counts.keys():
        for name in ("ja2_save_strategic_ai_span_187", "ja2_save_strategic_ai_prefix_recheck_187"):
            require(counts[name]["aufrufe"] == 0 and counts[name]["status_abweichend"] == 0,
                    f"Unerwarteter regulärer KI-Alt-/Nachprüfaufruf: {name}")
    for new, old in [("ja2_save_rebel_prefix_checked_187", "ja2_save_rebel_span_187"),
                     ("ja2_save_rebel_events_prefix_checked_187", "ja2_save_rebel_events_187")]:
        if new in counts:
            require(counts[old]["aufrufe"] == 0 and counts[old]["status_abweichend"] == 0,
                    f"Unerwarteter regulärer Rebel-Nachprüfaufruf: {old}")
    for old in ("ja2_save_order_bytes", "ja2_save_renewal_count", "ja2_save_soldier_target_187",
                    "ja2_save_soldier_slot", "ja2_save_soldier_keys",
                    "ja2_save_profile_count", "ja2_save_profile_action",
                    "ja2_save_option_source", "ja2_save_load_preflight", "ja2_save_load_failure_message",
                    "ja2_save_fixed_span", "ja2_save_event_span",
                    "ja2_save_laptop_span", "ja2_save_embedded_step", "ja2_save_restore_next",
                    "ja2_save_profile_prefix", "ja2_save_profile_span"):
        if old + "_checked" in counts:
            require(old in counts and counts[old]["aufrufe"] == 0 and counts[old]["status_abweichend"] == 0,
                    f"Unerwarteter Aufruf der Alt-ABI: {old}")
    for new, old in [("ja2_save_garrison_count_checked", "ja2_save_garrison_count"),
                     ("ja2_save_garrison_links_checked", "ja2_save_garrison_links")]:
        if new in counts:
            require(old in counts and counts[old]["aufrufe"] == 0 and counts[old]["status_abweichend"] == 0,
                    f"Unerwarteter regulärer Garnisons-Nachprüfaufruf: {old}")
    return counts


def check_media_rows(counts, *, sound, video):
    read, seek = (counts["ja2_audio_media_" + name] for name in ("read", "seek"))
    for name, row in (("read", read), ("seek", seek)):
        fields = ACTION_FIELDS["ja2_audio_media_" + name]
        require(not row["status_abweichend"] and row["aufrufe"] == sum(row[key] for key in fields),
                f"Unvollständige Medienprüfung bei {name}")
    if sound or video:
        require(read["lesen"] > 0 and seek["groesse"] > 0, "Medienquelle ohne Lese- oder Größenabfrage")
    else:
        require(not read["aufrufe"] and not seek["aufrufe"], "Unerwartete Medienquelle bei abgeschalteter Ausgabe")


def check_music_rows(counts, sound):
    name = "ja2_audio_music"
    row = counts.get(name, {})
    fields = ACTION_FIELDS[name]
    require(row.keys() == {"aufrufe", "status_abweichend", *fields}
            and all(type(n) is int and n >= 0 for n in row.values()) and not row["status_abweichend"]
            and row["aufrufe"] == sum(row[key] for key in fields), "Unvollständige Prüfung der Musiksteuerung")
    require(row["vor_start"] == row["start_ergebnis"] and row["blende"] == row["ende"] > 0
            and row["schritt"] == row["uebernommen"] <= row["blende"]
            and row["modus"] >= row["modus_fertig"] and row["wahl"] >= row["modus_fertig"]
            and row["ende"] >= row["bearbeitet"] >= row["nach_entladen"] and row["pegel"],
            "Unvollständige Musikübergänge")
    require(row["vor_start"] and row["modus_fertig"], "Startversuch und Moduswechsel nicht belegt")
    require(bool(row["schritt"]) == sound, "Musikblende passt nicht zum Tonprofil")


VOICE_EXPORTS = ("ja2_audio_control", "ja2_audio_select", "ja2_audio_history")


def check_voice_rows(counts, sound):
    for name in VOICE_EXPORTS:
        row = counts.get(name, {})
        fields = ACTION_FIELDS[name]
        require(row.keys() == {"aufrufe", "status_abweichend", *fields}
                and all(type(n) is int and n >= 0 for n in row.values()) and not row["status_abweichend"]
                and row["aufrufe"] == sum(row[key] for key in fields), f"Fehlende Stimmenprüfung bei {name}")
    controls, choices, history = (counts[k] for k in VOICE_EXPORTS)
    require(history["entfernen"] == counts["ja2_audio_settings"]["aufrufe"]
            and history["speichern"] <= history["entfernen"]
            and choices["zufall"] * 128 == counts["ja2_audio_cache_change"]["zufallsstopp"],
            "Unvollständige Prüfung von Kennungswechsel oder Zufallsstopp")
    if sound:
        require(history["entfernen"] and choices["fertig"] and controls["aufrufe"],
                "Stimmensteuerung mit Ton nicht vollständig erreicht")
    else:
        require(not history["entfernen"], "Neue Stimmen trotz abgeschaltetem Ton")


def check_cache_rows(counts, sound, *, cold=False):
    prefix = "ja2_audio_cache_"
    rows = {name.removeprefix(prefix): row for name, row in counts.items() if name.startswith(prefix)}
    require(rows.keys() == {"key", "change", "rule", "admit"}, "Fehlende Zähler des Audiocaches")
    for name, row in rows.items():
        fields = ACTION_FIELDS.get(prefix + name, ())
        require(row.keys() == {"aufrufe", "status_abweichend", *fields}
                and all(type(n) is int and n >= 0 for n in row.values()) and not row["status_abweichend"]
                and (not fields or row["aufrufe"] == sum(row[key] for key in fields)),
                f"Unvollständige Prüfung des Audiocaches bei {name}")
    change, admit, rule = rows["change"], rows["admit"], rows["rule"]
    require(change["zufallsstopp"] % 128 == 0, "Unvollständiger Durchlauf der Zufallseinträge")
    if not sound:
        require(not admit["aufrufe"] and change["aufrufe"] == change["zufallsstopp"]
                and not rule["spielen"] and not rule["gesamt"], "Audiocache ohne Wiedergabe befüllt")
        return
    require(not admit["ungueltig"] and not admit["zu_gross"]
            and admit["cache"] == admit["aufnehmen"] == change["eintrag"]
            and admit["aufnehmen"] <= admit["platz"] <= admit["gesamt"] <= admit["cache"] + admit["verdraengen"],
            "Unerwartete Aufnahmefolge im Spiel")
    if cold and not admit["aufrufe"]:
        require(not change["start"] and rule["gesamt"] > 0, "Fehlende Speicherprüfung beim Kaltladen")
        return
    require(rows["key"]["aufrufe"] >= change["eintrag"] > 0 and change["start"] > 0 and rule["spielen"] > 0,
            "Fehlende Wiedergabe aus dem Audiocache")


def check_decode_rows(counts, sound):
    prefix = "ja2_audio_decode_"
    rows = {name.removeprefix(prefix): row for name, row in counts.items() if name.startswith(prefix)}
    require(rows.keys() == {"frame", "limit", "pcm", "step", "read"}, "Fehlende Audiodecoder-Zähler")
    for name, row in rows.items():
        fields = ACTION_FIELDS.get(prefix + name, ())
        require(row.keys() == {"aufrufe", "status_abweichend", *fields}
                and all(type(n) is int and n >= 0 for n in row.values()) and not row["status_abweichend"]
                and (not fields or row["aufrufe"] == sum(row[key] for key in fields))
                and bool(row["aufrufe"]) == sound, f"Unvollständige Audiodecoder-Prüfung bei {name}")
    if not sound:
        return
    frame, pcm, step, read = (rows[name] for name in ("frame", "pcm", "step", "read"))
    require(frame["neu"] > 0 and frame["aufrufe"] == step["wandeln"] == frame["neu"] + frame["weiter"],
            "Unvollständige Formatprüfung")
    require(rows["limit"]["aufrufe"] == pcm["aufrufe"] == step["wandeln"] + step["nachlauf"]
            and not pcm["ungueltig"] and pcm["daten"] > 0, "Fehlende PCM-Prüfung")
    require(step["bereit"] + step["ende"] + step["nachlauf"] == read["holen"] > 0
            and read["kopieren"] >= pcm["daten"] and read["fertig"] + read["ende"] > 0,
            "Unvollständige Übergabe der PCM-Blöcke")
    require(not any(step[key] for key in ACTION_FIELDS[prefix + "step"][16:])
            and not step["beginn"] and not step["wandelfehler"]
            and not any(read[key] for key in ("altfehler", "pufferfehler", "fehler", "fehler_ende", "ungueltig")),
            "Unerwarteter Audiodecoder-Fehler im Spiel")


def check_ambient_rows(counts, *, sector, save, cold):
    observed = {}
    for symbol, field in (("file", "dateien"), ("record", "eintraege"), ("period", "zeitfenster")):
        row = counts.get("ja2_audio_ambient_" + symbol, {})
        require(row.keys() == {"aufrufe", "status_abweichend"} and row["status_abweichend"] == 0
                and type(row["aufrufe"]) is int and row["aufrufe"] >= 0,
                f"Fehlende oder abweichende Prüfung der Umgebungsklänge bei {symbol}")
        observed[field] = row["aufrufe"]
    if sector:
        # A9 hat zehn Einträge. Nur beim Kampagnenstart kommt die separate
        # Tagesplanung hinzu. Der Ladeweg liest die Tabelle zweimal.
        files = 2 if cold else 3 if save else 1
        require(observed == {"dateien": files, "eintraege": 10 * files,
                             "zeitfenster": 10 * (files + int(not cold))},
                f"Abweichende Umgebungsgeräusche in A9 ({save=}, {cold=}) {observed}")
    return observed


def check_audio_rows(counts, audio):
    rows = {name.removeprefix("ja2_audio_"): value for name, value in counts.items()
            if name.startswith("ja2_audio_") and name not in VOICE_EXPORTS
            and name not in {"ja2_audio_music", "ja2_audio_catalog", "ja2_audio_gain", "ja2_audio_space",
                             "ja2_audio_slots", "ja2_audio_emitter"}
            and not name.startswith(("ja2_audio_media_", "ja2_audio_movie_", "ja2_audio_decode_",
                                     "ja2_audio_cache_", "ja2_audio_ambient_"))}
    require(all(row["status_abweichend"] == 0 for row in rows.values()), "Audiopfad hat Eingaben abgelehnt")
    calls = {name: row["aufrufe"] for name, row in rows.items()}
    if "button" in rows:
        require(rows["button"]["abgeschlossen"] == calls["button_result"], "Fehlendes Wiedergabeergebnis")
        for name in ("button", "button_result", "scheme"):
            del calls[name]
    if audio is None:
        require(not any(calls.values()), "Mischer trotz abgeschaltetem Spielton aktiv")
        return
    require(calls["allocate"] >= calls["settings"] > 0, "Fehlende Kanalwahl oder Wiedergabeparameter")
    require(calls["limit"] == audio["bloecke"] > 0 and calls["pcm"] + calls["stream"] > 0,
            "Keine gemischte Stimme oder keine Ausgabe mit aktiviertem Spielton")
    require(not calls["pcm"] or calls["reserve"] > 0, "PCM ohne Speicherplanung")
    require(calls["available"] == calls["pass"] >= calls["append"] and
            (not calls["stream"] or calls["append"] > 0), "Unvollständiges Nachfüllen des Audiopuffers")


GRID_EXPORTS = ("bounds", "step", "index", "grid", "distance", "turn", "turns")


def check_grid_rows(counts, *, moved):
    grid = {key: counts["ja2_blt_scroll_" + key] for key in GRID_EXPORTS}
    require(all(not row["status_abweichend"] for row in grid.values()),
            "Abweichung bei Rastergrenzen, Richtungen oder Entfernungen")
    for key in ("grid", "distance", "turn"):
        row = grid[key]
        require(row["aufrufe"] == sum(row[k] for k in ACTION_FIELDS["ja2_blt_scroll_" + key]),
                "Unbekannte Raster-, Richtungs- oder Abstandsberechnung")
    if moved:
        require(grid["grid"]["feld"] and grid["step"]["aufrufe"] and grid["index"]["aufrufe"]
                and grid["distance"]["aufrufe"], "Rasterberechnung in A9 unvollständig")


def check_iso_rows(counts, *, moved):
    names = ("sample", "map", "relative", "absolute", "inverse")
    iso = {key: counts["ja2_blt_scroll_" + key] for key in names}
    require(all(not row["status_abweichend"] for row in iso.values()),
            "Abweichung bei Mausposition, Raster oder Projektion")
    for key in ("sample", "map"):
        row = iso[key]
        require(row["aufrufe"] == sum(row[k] for k in ACTION_FIELDS["ja2_blt_scroll_" + key]),
                "Unbekannte Abfrage der Maus- oder Kartenposition")
    if moved:
        require(iso["map"]["neu"] and iso["map"]["treffer"],
                "Mausposition in A9 nicht neu berechnet oder wiederverwendet")


def check_camera_rows(counts, *, moved):
    names = ("geometry", "dialog", "limits", "correct", "commit")
    camera = {key: counts["ja2_blt_scroll_" + key] for key in names}
    require(all(not row["status_abweichend"] for row in camera.values()),
            "Abweichung bei Sichtgrenzen, Korrekturen oder Mittelpunkt")
    dialog, limits = camera["dialog"], camera["limits"]
    corrections = [limits[key] for key in ACTION_FIELDS["ja2_blt_scroll_limits"]]
    require(camera["geometry"]["aufrufe"] == dialog["aufrufe"] == dialog["weiter"] + dialog["abbruch"] and
            dialog["weiter"] == limits["aufrufe"] == sum(corrections) and
            camera["commit"]["aufrufe"] <= limits["aufrufe"] and
            camera["correct"]["aufrufe"] == sum(n * count for n, count in enumerate(corrections)),
            "Unvollständige Prüfung oder Korrektur der Kameraposition")
    if moved:
        require(camera["commit"]["aufrufe"] and
                camera["geometry"]["aufrufe"] >= counts["ja2_blt_scroll_directions"]["aufrufe"],
                "Sichtgrenzen oder Übernahme der Kameraposition in A9 fehlen")


def check_motion_rows(counts, *, moved):
    flow = counts["ja2_blt_scroll_flow"]
    direction = counts["ja2_blt_scroll_directions"]
    require(not flow["status_abweichend"] and not flow["start"] and not flow["ungueltig"] and
            flow["aufrufe"] == sum(flow[k] for k in ACTION_FIELDS["ja2_blt_scroll_flow"]),
            "Ungültige Folge oder Entscheidung der Kamerasteuerung")
    require(flow["pruefen"] == direction["pruefen"] == counts["ja2_blt_scroll_flags"]["aufrufe"] and
            flow["bewegen"] == direction["bewegen"] and
            flow["bewegen"] + flow["vormerken"] == flow["schrittreset"] <= flow["schrittzeit"] <= flow["pruefen"] and
            flow["randreset"] <= flow["randzeit"] and flow["vollbild"] <= flow["bewegen"] and
            flow["anhalten"] <= flow["abschliessen"], "Unvollständige Kameraaktionen")
    if moved:
        require(flow["vormerken"] and flow["bewegen"] and flow["anhalten"],
                "Vormerken, Verschieben oder Anhalten der Kamera in A9 fehlt")


def check_world_rows(counts, *, moved):
    names = ("to_screen", "to_cell", "flags", "queue", "directions")
    world = {key: counts["ja2_blt_scroll_" + key] for key in names}
    require(all(not row["status_abweichend"] for row in world.values()),
            "Abweichung bei ganzzahliger Projektion, Scrollanforderung oder Richtungsfolge")
    route = world["directions"]
    require(route["pruefen"] + route["bewegen"] == route["aufrufe"], "Fehlender Scrollmodus")
    if moved:
        require(all(row["aufrufe"] for row in world.values()) and route["pruefen"] and route["bewegen"],
                "Unvollständige Scrollbewegung in A9")


def fade_sequence(rows, *, loading):
    sequence = []
    for row in rows:
        require(len(row) == 6 and all(type(value) is int and value >= 0 for value in row),
                "Unvollständige Angaben zum Bildübergang")
        kind, target, steps, _, visible, padding = row
        require(kind in (5, 12) and target != 13 and target < 33 and steps == (9 if kind == 12 else 11)
                and visible == 1280 * 720 * 2 and padding == 8 * 720,
                "Falsches Ziel, unvollständiges Bild oder fehlender Übergangsschritt")
        sequence.append([kind, target, steps, visible, padding])
    require(not loading or any(row[0] == 12 for row in sequence), "Keine vollständige Einblendung beim Laden")
    return sequence


def check_fade_rows(counts, rows):
    request, callback, setup, due, step, shade = (
        counts["ja2_platform_fade_" + key] for key in ("request", "callback", "setup", "due", "step", "shade"))
    for name in ("request", "callback", "setup", "due", "step", "shade"):
        key = "ja2_platform_fade_" + name
        row = counts[key]
        require(not row["status_abweichend"] and row["aufrufe"] == sum(row[field] for field in ACTION_FIELDS[key]),
                f"Falsche Entscheidung beim Bildübergang in {key}")
    incoming = sum(record[0] == 12 for record in rows)
    outgoing = len(rows) - incoming
    frames = 9 * incoming + 11 * outgoing
    require(request["ein"] == setup["ein"] == step["fertig"] == incoming
            and request["aus"] == setup["aus"] == step["schwarz"] == outgoing
            and due["warten"] == sum(record[3] for record in rows)
            and due["bereit"] == step["aufrufe"] == shade["bild"] == frames
            and not shade["wiederholt"] and shade["schatten"] == incoming * 36 and shade["ende"] == incoming * 9
            and (not incoming or callback["aufgerufen"] + callback["ohne_ein"] > 0),
            "Abweichung zwischen Fade-Screen, Rust-Rückgaben und sichtbaren Bildschritten")


def check_loop_rows(counts, loops, sample):
    require(isinstance(sample, list) and len(sample) == 4
            and all(type(n) is int and n >= 0 for n in sample), "Ungültige Zähler der Spielschleife")
    dispatched, checked, stopped, running = sample
    main = counts["ja2_platform_main"]
    require(dispatched == checked == loops > 0 and stopped in (0, loops) and running in (0, 1)
            and main["Finish"] in (0, 1) and main["Frame"] == loops + 1 - main["Finish"]
            and (not stopped or (not running and main["Finish"] == 1)),
            "Mausereignisse, Abbruchpunkt und Hauptschleife passen nicht zusammen")
    complete = loops - int(bool(stopped))
    check_change_rows(counts, complete)
    return dict(eintritte=loops, maus=dispatched, geprueft=checked, abbruch=stopped, bildschirm=complete)


def check_change_rows(counts, loops):
    row = counts["ja2_platform_screen"]
    keys = ACTION_FIELDS["ja2_platform_screen"]
    pending = row["Pending"] + row["EndMap"] + row["ExitLaptop"]
    changes = row["NotifyBefore"] + row["NotifyAfter"]
    require(row["status_abweichend"] == 0 and row["aufrufe"] == sum(row[key] for key in keys)
            and row["Dispatch"] + pending == loops > 0
            and row["KeepBefore"] + row["NotifyBefore"] == pending
            and row["KeepAfter"] + row["NotifyAfter"] == loops
            and row["KeepHelp"] + row["ResetHelp"] == row["KeepRain"] + row["StopRain"] == changes > 0
            and sum(row[key] for key in ("KeepSteady", "StartSteady", "StopSteadyAndFire", "StopFire")) == changes,
            "Unvollständige Bildschirmwechsel oder abweichende Entscheidungen für Hilfe und Ton")


def check_main_rows(counts):
    row = counts["ja2_platform_main"]
    keys = ACTION_FIELDS["ja2_platform_main"]
    frames = counts["ja2_blt_viewport_frame"]["aufrufe"]
    require(row["status_abweichend"] == 0 and row["aufrufe"] == sum(row[key] for key in keys)
            and row["Invalid"] == row["Usage"] == row["Confirm"] == row["Activate"] == 0
            and row["Validate"] == row["Setup"] == row["Splash"] == 1
            and row["Frame"] == frames > 0 and row["Finish"] <= 1
            and row["Shutdown"] == row["Restore"] == row["Done"] == 1,
            "Unvollständige Spielschleife oder fehlende Abschlussarbeit")


def check_platform_rows(counts, *, sound):
    row = counts["ja2_platform_step"]
    fields = ACTION_FIELDS["ja2_platform_step"]
    require(row["status_abweichend"] == 0 and row["aufrufe"] == sum(row[key] for key in fields),
            "Ungültiger Übergang der Plattformdienste")
    variable = {"Done", "FailArguments", "LoadStructure", "CheckExport", "Export", "Import",
                "DisableSound", "Stop", "CheckShuttingDown", "Create", "CheckClockExists", "CreateClock", "CreateFrame"}
    require(all(row[key] == 1 for key in fields if key not in variable)
            and row["Done"] == row["FailArguments"] == 0 and row["LoadStructure"] <= 1
            and row["Export"] <= row["CheckExport"] == row["Import"] <= 1
            and row["DisableSound"] == int(not sound)
            and row["Stop"] == row["CheckShuttingDown"] >= 1
            and row["Create"] == row["CheckClockExists"] >= row["CreateClock"] == row["CreateFrame"],
            "Unvollständiger Start oder Abschluss der Plattformdienste")


def check_mount_rows(counts):
    row = counts["ja2_ini_mount"]
    keys = ACTION_FIELDS["ja2_ini_mount"]
    writable = row["schreibprofil"]
    inferred = row["standardprofil"]
    require(row["status_abweichend"] == 0 and row["aufrufe"] == sum(row[key] for key in keys)
            and row["ungueltig"] == 0 and not any(row[key] for key in keys[10:])
            and row["datei"] > 0 and row["liste"] == row["exklusiv"] == 1
            and writable + inferred == 1 and row["einbinden"] == writable
            and row["profil"] == row["leseprofil"] + writable and row["ort"] >= row["leseprofil"] > 0,
            "Unvollständiger VFS-Profilaufbau im Spiel")
    paths = counts["ja2_ini_virtual_path"]
    require(paths["status_abweichend"] == 0 and paths["aufrufe"] >= 3 * row["ort"] + 1,
            "Fehlende Prüfung der virtuellen VFS-Pfade im Spiel")


def check_options_rows(counts, *, sound, document):
    commands = counts["ja2_ini_command"]
    actions = ACTION_FIELDS["ja2_ini_command"]
    expected = (0, 0, 0, 1, 1, 1, 1 + int(document), int(not sound), 1, 0, 0, 0)
    require(commands["status_abweichend"] == 0 and commands["aufrufe"] == sum(expected)
            and tuple(commands[k] for k in actions) == expected, "Falsche Startoptionen im Spiel")
    for action in ("window_mode", "display_target", "ui_scale"):
        row = counts["ja2_ini_" + action]
        require(row["aufrufe"] == 1 and row["status_abweichend"] == 0,
                f"Abweichende Anzeigeeinstellung bei {action}")


def check_screen_rows(counts):
    scale, layout, frame = (counts["ja2_blt_viewport_" + key] for key in ("scaled", "layout", "frame"))
    require(scale["aufrufe"] == 0 and layout["aufrufe"] == 1 and frame["aufrufe"] > 0
            and not any(row["status_abweichend"] for row in (scale, layout, frame)),
            "Unerwartete Auflösung oder Fortsetzung der Spielschleife im Fenster")


def check_frame_rows(counts, *, presents):
    row = counts["ja2_blt_video_transfer"]
    require(not row["status_abweichend"] and row["bereiche"] and row["vollbild"],
            "Bildinhalte, Füllbytes oder Übertragungsarten weichen ab")
    require(row["bereiche"] + row["vollbild"] == row["ausgabe"] == presents,
            "Anzahl der Bildübertragungen und der erfolgreichen Ausgaben stimmt nicht überein")
    flow = counts["ja2_blt_video_refresh"]
    require(not flow["status_abweichend"] and
            all(flow[key] == presents for key in ("start", "sperren", "kopieren", "primaer", "ausgabe")),
            "Unvollständige Folge beim Bildaufbau")
    require(flow["plan"] == flow["beginn"] == flow["erneut"] == flow["verschieben"] == flow["abschluss"]
            and flow["zweiter"] <= flow["erster"] <= flow["plan"]
            and flow["erster"] + flow["zweiter"] == row["streifen"]
            and flow["erzwingen"] <= row["vollbild"] and flow["plan"] + flow["erzwingen"] <= presents,
            "Unstimmige Scrollstreifen oder erzwungene Vollbilder")


def check_confine_rows(counts, *, clips):
    row = counts["ja2_input_confine"]
    require(not row["status_abweichend"], "Falsche Folge oder Rückgabe der Mausbegrenzung")
    require(row["setzen"] >= clips and row["abfragen"] >= clips, "Unvollständige Mausbegrenzung am Laptop")


def check_coords_rows(counts, *, clips):
    window, project, logical = (counts["ja2_input_" + key] for key in ("window", "project", "logical"))
    require(not (window["status_abweichend"] or project["status_abweichend"] or logical["status_abweichend"]),
            "Falsche Fensterdaten oder Mauskoordinaten")
    require(window["start"] and window["position"] >= project["frei"] + project["begrenzt"] >= logical["punkt"]
            and window["auslesen"] >= project["ecken"] >= logical["rechteck"] >= clips,
            "Unvollständige Fensterprüfung oder Koordinatenumrechnung")
    if clips:
        require(project["begrenzt"] and logical["punkt"], "Kein Mausereignis mit Fensterbegrenzung")


def check_parts_rows(counts, *, gallery):
    resources, plans = (counts["ja2_input_gui_" + op] for op in ("resource", "bind_icon"))
    require(not (resources["status_abweichend"] or plans["status_abweichend"]),
            "Fehlerhafte Ladereihenfolge oder Symbolzuordnung")
    if gallery:
        require(plans["extern"] == plans["aufrufe"] == 13,
                "Die Blumengalerie benötigt dreizehn externe Symbolzuordnungen")


def check_style_rows(counts, *, panel):
    style, create = (counts["ja2_input_gui_" + op] for op in ("style", "create"))
    require(not (style["status_abweichend"] or create["status_abweichend"]),
            "Falsche Schaltflächenattribute oder Erstellungsregeln")
    require(style["initial"] <= create["aufrufe"] and style["rahmentext"] <= create["rahmen"]
            and style["bildtext"] <= create["bildtext"]
            and style["rahmentext"] + style["bildtext"] <= style["initial"],
            "Mehr installierte Schaltflächen als Erstellungsaufträge")
    if panel:
        require(style["initial"] and style["bildtext"], "Keine Schaltfläche mit Bild und Text erstellt")


def check_canvas_rows(counts, *, panel):
    draw, forced, paint = (counts["ja2_input_gui_" + op] for op in ("draw", "forced", "paint"))
    require(not (draw["status_abweichend"] or forced["status_abweichend"]),
            "Falsche Zeichenfolge oder abweichender Kontrollkästchenzustand")
    require(draw["bild"] + draw["rahmen"] == paint["gezeichnet"],
            "Abweichung zwischen Zeichenerfolg und bestätigten Schaltflächen")
    if panel:
        require(paint["gezeichnet"], "Keine Schaltflächen fertig gezeichnet")


def check_caption_rows(counts, *, panel):
    ink = counts["ja2_input_gui_ink"]
    wrap = counts["ja2_input_gui_wrap"]
    require(not (ink["status_abweichend"] or wrap["status_abweichend"] or wrap["ungueltig"]),
            "Abweichung bei Schaltflächenfarben oder Zeilenumbruch")
    require(wrap["ausgabe"] == counts["ja2_input_gui_line"]["aufrufe"],
            "Nicht alle umgebrochenen Zeilen wurden ausgerichtet")
    if panel:
        require(ink["aufrufe"], "Keine Schaltflächenbeschriftung erreicht")


def check_flow_rows(counts, *, panel):
    flow = counts["ja2_input_gui_flow"]
    release = counts["ja2_input_gui_release"]
    require(not (flow["status_abweichend"] or release["status_abweichend"] or flow["ungueltig"]),
            "Abweichung bei Schaltflächenereignissen oder Mausbindung")
    for action, op in (("druck", "press"), ("verlassen", "leave"), ("klicktonpruefung", "sound")):
        require(flow[action] == counts["ja2_input_gui_" + op]["aufrufe"],
                f"Abweichende Zahl der Schaltflächenaufrufe für {action}")
    if panel:
        require(flow["druck"] and flow["klick"] and release["aufrufe"],
                "Schaltflächenrückruf oder Lösen der Mausbindung nicht erreicht")


def check_sweep_rows(counts, *, panel):
    sweep = counts["ja2_input_gui_sweep"]
    vacancy = counts["ja2_input_gui_vacancy"]
    require(not (sweep["status_abweichend"] or vacancy["status_abweichend"] or sweep["ungueltig"]),
            "Abweichung bei Schaltflächenplatz oder Freigabereihenfolge")
    if panel:
        require(sweep["fertig"] and vacancy["frei"], "Platzsuche und Freigabe nicht erreicht")


def check_picture_rows(counts, *, panel):
    add, drop, swap = (counts["ja2_input_gui_picture_" + op] for op in ("add", "drop", "swap"))
    require(all(row["status_abweichend"] == 0 for row in (add, drop, swap)),
            "Abweichung bei Schaltflächenbildern oder Besitzübergabe")
    if panel:
        require(add["besitz"] and drop["loeschen"], "Schaltflächenbilder nicht geladen und freigegeben")


def check_decor_rows(counts, *, panel):
    overlay, pixels, tiles = (counts["ja2_input_gui_" + op] for op in ("overlay", "pixels", "tiles"))
    require(all(row["status_abweichend"] == 0 for row in (overlay, pixels, tiles)),
            "Abweichung bei Rahmen, Hintergrund oder gesperrter Schaltfläche")
    require(all(overlay[k] == pixels[k] for k in ("schraffur", "schatten"))
            and pixels["fuellung"] <= tiles["aufrufe"], "Fehlende oder zusätzliche Pixelausgabe")
    if panel:
        require(overlay["aufrufe"], "Keine Stilentscheidung für Schaltflächen")


def check_control_rows(counts, *, panel):
    control, paint, place = (counts["ja2_input_gui_" + op] for op in ("control", "paint", "place"))
    require(all(row["status_abweichend"] == 0 for row in (control, paint, place)),
            "Abweichung bei Schaltflächenzustand, Zeichnen oder Platzierung")
    if panel:
        require(place["gueltig"] and control["entfernen"] and paint["pruefen"] and paint["gezeichnet"],
                "Schaltflächen im Spiel unvollständig erfasst")


def check_registry_rows(counts, *, panel):
    register = counts["ja2_input_register"]
    mutate = counts["ja2_input_mutate"]
    require(register["status_abweichend"] == 0 and mutate["status_abweichend"] == 0,
            "Abweichung bei Registrierung oder Änderung einer Mausregion")
    require(register["vergeben"] and not register["abgelehnt"], "Fehlende oder abgelehnte Regionskennung")
    if panel:
        require(mutate["aktivieren"] and mutate["sperren"], "Kein Ein- und Ausschalten von Mausregionen")


def check_pick_rows(counts, *, panel):
    pick = counts["ja2_input_pick"]
    notice = counts["ja2_input_notice"]
    cursor = counts["ja2_input_cursor"]
    require(all(row["status_abweichend"] == 0 for row in (pick, notice, cursor)),
            "Falsche Mausregion, Bewegungsmeldung oder Cursoränderung")
    if panel:
        require(pick["ziel"] and pick["cursor"], "Keine Zielregion oder kein Cursor im Postfachlauf")
        require(notice["verlassen"] and notice["betreten"] and notice["bewegung"],
                "Unvollständige Bewegungsmeldungen im Postfachlauf")


def check_help_rows(counts, *, panel):
    control = counts["ja2_input_help"]
    frame = counts["ja2_input_help_frame"]
    require(control["status_abweichend"] == 0 and frame["status_abweichend"] == 0,
            "Abweichung bei Hilfetext oder Wartezeit")
    require(control["init"] and control["reset"], "Keine Initialisierung oder Rücksetzung der Maushilfe")
    if panel:
        require(frame["timer"] and frame["zeichnen"], "Zeitablauf oder Anzeige der Postfachhilfe fehlt")


def check_region_rows(counts, *, panel):
    plan = counts["ja2_input_region"]
    button = counts["ja2_input_region_button"]
    require(plan["status_abweichend"] == 0 and button["status_abweichend"] == 0,
            "Abweichung bei Mausregion oder Tastenzustellung")
    require(button["aufrufe"] <= plan["erlaubt"], "Zusätzliche Tastenentscheidungen ohne passende Mausregion")
    if panel:
        require(button["gesetzt"] and button["geloest"], "Mausbindung im Postfach nicht gesetzt oder gelöst")


def check_cursor_rows(counts):
    plan = counts["ja2_blt_cursor_plan"]
    draw = counts["ja2_blt_cursor_draw"]
    require(plan["aufrufe"] > 0 and plan["status_abweichend"] == 0 and plan == draw,
            "Fehlende, abgewiesene oder unvollständige Mauszeigerausgabe")


def check_font_rows(counts, *, panel=False):
    for suffix in ("english", "build_index", "validate", "check", "draw"):
        row = counts["ja2_text_font_" + suffix]
        require(row["aufrufe"] > 0 and row["status_abweichend"] == 0,
                f"Fehlender oder abgewiesener Schriftaufruf {suffix}")
    require(counts["ja2_text_font_check"]["aufrufe"] == counts["ja2_text_font_draw"]["aufrufe"],
            "Nicht alle geprüften Bitmaptexte wurden im Spiel von Rust gezeichnet")
    if panel:
        calls = [counts["ja2_text_font_" + op] for op in ("panel", "frame", "restore")]
        require(calls[0]["aufrufe"] > 0 and calls[0]["status_abweichend"] == 0
                and calls[0] == calls[1] == calls[2], "Posthilfe nicht vollständig gezeichnet und zurückgesetzt")
        require(counts["ja2_text_font_width"]["aufrufe"] > 0 and counts["ja2_text_font_index"]["aufrufe"] > 0
                and counts["ja2_text_font_index"]["status_abweichend"] == 0,
                "Zeichenmaße für die Posthilfe fehlen")


def check_xml_rows(counts):
    rows = counts[XML_TABLE]
    require((rows["absender"], rows["verlauf"], rows["abgelehnt"], rows["status_abweichend"])
            == (59, 81, 0, 0), "Unerwartete XML-Übernahmen beim englischen Spielstart")


def check_pair_rows(counts):
    rows = counts[XML_PAIR]
    require((rows["verfuegbar"], rows["aufstieg"], rows["mineralien"], rows["abgelehnt"],
             rows["status_abweichend"]) == (255, 255, 2, 0, 0),
            "Unerwartete MERC- oder Mineralientabellen beim englischen Spielstart")


def check_language_rows(counts, choice=0):
    name, locales = counts[XML_LANGUAGE], counts[XML_LOCALE]
    require(name["aufrufe"] == 1 and not name["status_abweichend"] and
            name[ACTION_FIELDS[XML_LANGUAGE][choice]] == 1, "Unerwartete Sprachwahl")
    require(locales["aufrufe"] == 8 and not locales["status_abweichend"] and
            all(locales[tag] == 1 for tag in LANGUAGE_TAGS), "Sprachdaten nicht vollständig aufgebaut")


def check_post_rows(counts):
    for name in ("ja2_text_xml_faces", "ja2_text_xml_archive"):
        row = counts[name]
        require(row["aufrufe"] == 1 and row["status_abweichend"] == 0,
                f"Unerwartete Tabellenaufbereitung bei {name}")


def check_load_rows(counts, *, synthetic=False):
    row = counts[XML_LOAD]
    starts = tuple(row[name] for name in LOAD_SCHEMAS)
    expected = (2,) * 8 + (1, 2, 1, 2, 2) if synthetic else (1,) * 13
    total = sum(expected)
    require(row["status_abweichend"] == 0 and starts == expected and row["aufrufe"] == 11 * total and
            all(row[key] == total for key in ("offen", "groesse", "puffer", "gelesen", "abschluss",
                                              "geschlossen", "vorbereitet", "geparst", "freigegeben", "fertig")),
            "Unerwartete XML-Ladeabläufe")


def check_map_rows(counts, *, synthetic=False):
    row = counts[XML_MAP]
    expected = (2, 3, 1, 1) if synthetic else (1, 17, 0, 0)
    require(row["status_abweichend"] == 0 and tuple(row[k] for k in XML_FIELDS[XML_MAP]) == expected,
            f"Unerwartete Briefing- oder Versandeinträge {row}")


def check_list_rows(counts):
    row = counts[XML_LIST]
    require(row["status_abweichend"] == 0 and
            tuple(row[k] for k in XML_FIELDS[XML_LIST]) == (76, 76, 210, 0, 41),
            f"Unerwartete englische E-Mail- oder Truppliste {row}")


def check_record_rows(counts, *, synthetic=False, hint_mod=False):
    row = counts[XML_RECORD]
    expected = (4, 4, 4, 4, 1, 1, 0, 0, 0) if synthetic else (16, 159, 28, 15, 1, 1, 1, 1, 0)
    if hint_mod:
        require(not synthetic, "Zwei unterschiedliche Hinweisprofile angefordert")
        expected = (16, 16, 28, 15, 1, 1, 1, 0, 0)
    require(row["status_abweichend"] == 0 and tuple(row[k] for k in XML_FIELDS[XML_RECORD]) == expected,
            f"Unerwartete XML-Datensatzaktionen {row}")


def inventory_attempts(fields, events, calls, *, cold_sector):
    """Count the IPQ decision and (only if enabled) its result per attempt."""
    expected = rejected = 0
    cycles = []
    for line in fields.splitlines():
        action, _, rest = line.partition(" ")
        if action in ("load", "load-ipq", "ipq-rejected"):
            expected += 1 if action == "load" else 2
            rejected += int(action == "ipq-rejected")
            line = "load " + rest
        cycles.append(line)
    require(calls == expected, "Abweichende Zahl der IPQ-Entscheidungen und Leseergebnisse")
    if rejected:
        require(cold_sector and fields.startswith("ipq-rejected ") and rejected == 1,
                "IPQ-Ablehnung nur vor dem erneuten Kaltladen im Sektor erwartet")
        sequence = [(e["name"], e["slot"], e["rc"]) for e in events if e["name"] in ("load_before", "load_return")]
        require(sequence == [("load_before", 0, -1), ("load_return", 0, 0),
                             ("load_before", 0, -1), ("load_return", 0, 1)],
                "Fehlende IPQ-Ablehnung oder Folgeladung")
    return rejected, "\n".join(cycles)


def field_cycles(data, *, save, cold, sector_save=False, empty_messages=False, rejected_ipq=0):
    cycles = []
    for line in data.splitlines():
        match = re.fullmatch(r"(save|load) ([1-9][0-9]*) ([0-9]+)(.*)", line)
        require(match is not None, "Fehlende UTF-16LE-Schreibaufrufe oder Meldungszahlen im Spielstandzyklus")
        require(match[4] == (" 1 1 1" if match[1] == "load" else ""),
                f"Zyklus {len(cycles) + 1}: Präfixe für Finanzen, Verlauf und Laptopdatei: {match[4]!r}")
        rows = int(match[3])
        require(rows == 0 if empty_messages else 1 <= rows <= 256, "Abweichende Kartenmeldungen im Spielstandzyklus")
        if match[1] == "load" and not cold:
            require(cycles and cycles[-1][2] == rows, "Anzahl geladener Kartenmeldungen weicht ab")
        cycles.append((match[1], int(match[2]), rows))
    pairs = 1 if sector_save else 3 if save else 0
    expected = ["load"] * (1 + rejected_ipq) if cold else ["save", "load"] * pairs
    require([action for action, _, _ in cycles] == expected, "Abweichende UTF-16LE-Spielstandzyklen")
    return cycles


FLIGHT = {"ja2_save_bullet_write": 1000, "ja2_save_physics_write": 50, "ja2_save_real_object_write": 0}
TURN_WRITERS = {"ja2_save_team_turn_write", "ja2_save_creature_write"}
MILITIA_WRITERS = {"ja2_save_individual_militia_write", "ja2_save_militia_record_write"}
MERC_WRITERS = ("ja2_save_merc_profiles_write", "ja2_save_merc_profile_write",
                "ja2_save_soldiers_write", "ja2_save_soldier_write", "ja2_save_merc_path_write")
GENERAL_AND_DIVISION_WRITERS = MILITIA_WRITERS | set(MERC_WRITERS) | {
    "ja2_save_asd_write", "ja2_save_general_write", "ja2_save_mines_write", "ja2_save_patrol_write",
    "ja2_save_movement_write", "ja2_save_sector_write", "ja2_save_knowledge_write", "ja2_save_lua_write",
    "ja2_save_opponent_write", "ja2_save_message_write", "ja2_save_map_temp_write", "ja2_save_embedded_write"}
ARCHIVE_WRITERS = {"ja2_save_dynamic_dialogue_write", "ja2_save_pmc_write"}
STATS_WRITERS = {"ja2_save_campaign_stats_write", "ja2_save_incident_stats_write"}
CAMPAIGN_WRITERS = {
    "ja2_save_merc_availability_write": 0,
    "ja2_save_lua_globals_write": 1,
    "ja2_save_autosave_slots_write": 2,
    "ja2_save_email_data_write": 3,
    "ja2_save_hidden_towns_write": 4,
    "ja2_save_briefing_write": 5,
    "ja2_save_encyclopedia_write": 6,
    "ja2_save_rebel_write": 6,
}
LEAVE_WRITERS = {"ja2_save_renewal_write", "ja2_save_leave_write"}
SHIPPING_WRITERS = {"ja2_save_orders_write", "ja2_save_shipping_write"}
QUOTE_WRITERS = {"ja2_save_npc_quotes_write": 0, "ja2_save_civ_quotes_write": 1,
                 "ja2_save_backup_quotes_write": 2}


def check_save_entry(counts, saves, *, active):
    # The standard save scenes have an empty history and one current incident.
    names = {"ja2_save_asd_write", "ja2_save_individual_militia_write"} | ARCHIVE_WRITERS | STATS_WRITERS | CAMPAIGN_WRITERS.keys() | QUOTE_WRITERS.keys() | SHIPPING_WRITERS | LEAVE_WRITERS | TURN_WRITERS | {"ja2_save_bullet_write", "ja2_save_physics_write", "ja2_save_explosion_write", "ja2_save_strategic_ai_write",
             "ja2_save_schedule_write", "ja2_save_vehicle_write", "ja2_save_vehicle_movement_write",
             "ja2_save_cursor_write", "ja2_save_general_write", "ja2_save_mines_write",
             "ja2_save_patrol_write",
             "ja2_save_movement_write",
             "ja2_save_sector_write",
             "ja2_save_knowledge_write", "ja2_save_lua_write",
             "ja2_save_opponent_write",
             "ja2_save_message_write", "ja2_save_map_temp_write",
             "ja2_save_merc_profiles_write", "ja2_save_soldiers_write",
             "ja2_save_dealer_write", "ja2_save_entry_plan", "ja2_save_entry_plan_confirm",
             "ja2_save_header_state_plan", "ja2_save_header_state_plan_confirm",
             "ja2_save_description_plan", "ja2_save_description_plan_confirm",
             "ja2_save_header_sector_plan", "ja2_save_header_sector_plan_confirm",
             "ja2_save_writer_tail_plan", "ja2_save_writer_tail_plan_confirm",
             "ja2_save_writer_campaign_plan", "ja2_save_writer_campaign_plan_confirm",
             "ja2_save_writer_postal_plan", "ja2_save_writer_postal_plan_confirm",
             "ja2_save_writer_combat_plan", "ja2_save_writer_combat_plan_confirm",
             "ja2_save_writer_militia_plan", "ja2_save_writer_militia_plan_confirm",
             "ja2_save_writer_quest_plan", "ja2_save_writer_quest_plan_confirm",
             "ja2_save_writer_laptop_plan", "ja2_save_writer_laptop_plan_confirm",
             "ja2_save_writer_prefix_plan", "ja2_save_writer_prefix_plan_confirm",
             "ja2_save_writer_fixed_plan", "ja2_save_writer_fixed_plan_confirm",
             "ja2_save_writer_tables_plan", "ja2_save_writer_tables_plan_confirm",
             "ja2_save_return_plan", "ja2_save_return_plan_confirm"} | PREFIX_WRITERS
    require(names <= counts.keys(), "Fehlende Zähler für den Speichereinstieg")
    for name in names:
        require(counts[name]["aufrufe"] == saves and counts[name]["status_abweichend"] == 0,
                f"Pro Speicherung genau ein korrekter Aufruf erwartet: {name}")
    # Three laptop files and NPC quotes; map temp files depend on the scene.
    embedded = "ja2_save_embedded_write"
    require(embedded in counts and counts[embedded]["status_abweichend"] == 0
            and (counts[embedded]["aufrufe"] >= 4 * saves if saves else not counts[embedded]["aufrufe"]),
            "Fehlende oder falsche eingebettete Schreibvorgänge")
    names.add(embedded)
    profile, soldier, path = MERC_WRITERS[1], MERC_WRITERS[3], MERC_WRITERS[4]
    # Each warm save is loaded once. Cold attempts (including rejected IPQ)
    # read a supplied save and never invoke either nested writer.
    written = active if saves else 0
    require(all(n in counts and counts[n]["status_abweichend"] == 0 for n in (profile, soldier, path))
            and counts[profile]["aufrufe"] == 255 * saves
            and 0 <= written <= 1284 * saves
            and counts[soldier]["aufrufe"] == counts[path]["aufrufe"] == written,
            "Abweichende Profil-, Soldaten- oder Pfadschreiber im Spieltest")
    names.add(profile)
    if written:
        names.update((soldier, path))
    record = "ja2_save_militia_record_write"
    members = counts["ja2_save_individual_militia_write"].get("mitglieder")
    require(record in counts and counts[record]["status_abweichend"] == 0
            and members == counts[record]["aufrufe"] and (saves or not members),
            "Abweichende verschachtelte Milizschreiber im Spieltest")
    if members:
        names.add(record)
    item = "ja2_save_dealer_item_write"
    require(item in counts and counts[item]["status_abweichend"] == 0
            and (counts[item]["aufrufe"] > 0) == bool(saves),
            "Abweichende Händlerposten im Spieltest")
    real = "ja2_save_real_object_write"
    require(real in counts and counts[real]["status_abweichend"] == 0
            and 0 <= counts[real]["aufrufe"] <= 50 * saves,
            "Abweichende Physikobjekte im Spieltest")
    if counts[real]["aufrufe"]:
        names.add(real)
    return names | {item} if saves else set()


def check_load_slot(counts, attempts):
    names = {"ja2_save_load_slot", "ja2_save_load_slot_confirm"}
    require(names <= counts.keys(), "Fehlende Zähler für Platzwahl oder Bestätigung")
    for name in names:
        require(counts[name]["aufrufe"] == attempts and counts[name]["status_abweichend"] == 0,
                f"Pro Ladeversuch genau ein korrekter Aufruf erwartet: {name}")
    return names


def check_input_flow(counts, attempts):
    names = {"ja2_save_input_flow", "ja2_save_input_flow_confirm"}
    require(names <= counts.keys(), "Fehlende Zähler für Dateieingabe")
    for name in names:
        require(counts[name]["aufrufe"] == 4 * attempts and counts[name]["status_abweichend"] == 0,
                f"Unvollständige oder abweichende Dateieingabe: {name}")
    return names


def check_header_flow(counts, attempts):
    names = {"ja2_save_header_flow", "ja2_save_header_flow_confirm"}
    require(names <= counts.keys(), "Fehlende Zähler für Kopf und Optionen")
    for name in names:
        require(counts[name]["aufrufe"] == 4 * attempts and counts[name]["status_abweichend"] == 0,
                f"Unvollständige oder abweichende Kopf- und Optionsfolge: {name}")
    return names


def check_gate_steps(counts, attempts):
    names = {"ja2_save_gate_step", "ja2_save_gate_step_confirm"}
    require(names <= counts.keys(), "Fehlende Zähler vor der Blockprüfung")
    for name in names:
        require(counts[name]["aufrufe"] == 5 * attempts and counts[name]["status_abweichend"] == 0,
                f"Unvollständige oder abweichende Ladefreigabe: {name}")
    return names


def check_prefix_steps(counts, attempts):
    names = {"ja2_save_prefix_step", "ja2_save_prefix_step_confirm"}
    require(names <= counts.keys(), "Fehlende Vorprüfungszähler")
    for name in names:
        require(counts[name]["aufrufe"] == 6 * attempts and counts[name]["status_abweichend"] == 0,
                f"Unvollständige oder abweichende Vorprüfung: {name}")
    return names


def check_chain_steps(counts, attempts):
    names = {"ja2_save_chain_step", "ja2_save_chain_step_confirm"}
    require(names <= counts.keys(), "Fehlende Blockkettenzähler")
    for name in names:
        require(counts[name]["aufrufe"] == 21 * attempts and counts[name]["status_abweichend"] == 0,
                f"Unvollständige oder abweichende Blockkette: {name}")
    return names


def check_handoff_steps(counts, loads, rejected_ipq):
    name = "ja2_save_handoff_step"
    confirm = name + "_confirm"
    attempts = loads + rejected_ipq
    require(counts.get(name) == dict(aufrufe=3 * attempts, status_abweichend=0,
                                     abbruch=rejected_ipq, kette=attempts, ipq=attempts, freigabe=loads)
            and counts.get(confirm) == dict(aufrufe=3 * attempts, status_abweichend=0),
            "Unvollständige oder abweichende Freigabe vor dem Weltabbau")
    return {name, confirm}


def check_teardown(counts, loads, rejected_ipq):
    names = {"ja2_save_teardown_plan", "ja2_save_teardown_plan_confirm",
             "ja2_save_inventory_init_plan", "ja2_save_inventory_init_plan_confirm",
             "ja2_save_tactical_clock_plan", "ja2_save_tactical_clock_plan_confirm",
             "ja2_save_load_return_plan", "ja2_save_load_return_plan_confirm",
             "ja2_save_section_final_plan", "ja2_save_section_final_plan_confirm",
             "ja2_save_key_mines_plan", "ja2_save_key_mines_plan_confirm",
             "ja2_save_quest_npc_plan", "ja2_save_quest_npc_plan_confirm",
             "ja2_save_group_maps_plan", "ja2_save_group_maps_plan_confirm",
             "ja2_save_soldier_mail_plan", "ja2_save_soldier_mail_plan_confirm",
             "ja2_save_event_prefix_plan", "ja2_save_event_prefix_plan_confirm"}
    require(all(counts.get(n) == dict(aufrufe=loads + rejected_ipq, status_abweichend=0)
                for n in names), "Fehlender oder abweichender Plan vor Weltabbau")
    return names


def check_pool_routes(counts, loads, rejected_ipq):
    name = "ja2_save_pool_route"
    confirm = name + "_confirm"
    attempts = loads + rejected_ipq
    consumers = {"ja2_save_held_pool", "ja2_save_late_pool"}
    require({name, confirm, "ja2_save_pool_capture", "ja2_save_inventory_load"} | consumers <= counts.keys(),
            "Fehlende IPQ-Leserwahl oder Verbraucher")
    row = counts[name]
    held = row.get("snapshot", -1)
    require(counts["ja2_save_pool_capture"]["status_abweichend"] == 0
            and counts["ja2_save_inventory_load"]["status_abweichend"] == 0
            and 0 <= held <= min(attempts, counts["ja2_save_pool_capture"]["aufrufe"])
            and row == dict(aufrufe=attempts, status_abweichend=0, ungueltig=0,
                            datei=attempts - held, snapshot=held)
            and counts[confirm] == dict(aufrufe=attempts, status_abweichend=0),
            "Abweichende IPQ-Leserwahl vor Weltabbau")
    require(counts["ja2_save_held_pool"]["aufrufe"] <= held
            and counts["ja2_save_late_pool"]["aufrufe"] <= attempts - held
            and all(counts[n]["status_abweichend"] == 0 for n in consumers)
            and sum(counts[n]["aufrufe"] for n in consumers)
            == counts["ja2_save_inventory_load"]["aufrufe"] - attempts,
            "IPQ-Leser passt nicht zur Freigabe und späten Aktivierung")
    return {name, confirm} | {n for n in consumers if counts[n]["aufrufe"]}


def check_pool_steps(counts, attempts):
    plan = "ja2_save_pool_step"
    confirm = plan + "_confirm"
    capture = "ja2_save_pool_capture"
    require({plan, confirm, capture} <= counts.keys(), "Fehlende frühe IPQ-Wahl")
    row = counts[plan]
    require(row.get("starts") == attempts and row.get("auswahl") == counts[capture]["aufrufe"] and
            attempts + 3 * row["auswahl"] <= row["aufrufe"] <= 4 * attempts and
            counts[confirm]["aufrufe"] == row["aufrufe"] and
            row["status_abweichend"] == counts[confirm]["status_abweichend"] == counts[capture]["status_abweichend"] == 0,
            "Abweichende frühe IPQ-Wahl oder Aufnahme")
    return {plan, confirm} | ({capture} if row["auswahl"] else set())


def check_entry_visits(counts, attempts):
    required = set()
    for plan in ENTRY_INPUTS:
        confirm = plan + "_confirm"
        require(plan in counts and confirm in counts, f"Fehlende Weltwahl: {plan}")
        n = counts[plan]["aufrufe"]
        require(n >= 0 and counts[confirm]["aufrufe"] == n and
                counts[confirm]["status_abweichend"] == counts[plan]["status_abweichend"] == 0,
                f"Abweichende Weltwahl: {plan}")
        if plan in ("ja2_save_entry_alternate", "ja2_save_entry_world"):
            require(n == attempts, f"Erwartet {attempts} Aufrufe: {plan}")
        if n:
            required.update((plan, confirm))
    screens = attempts - counts["ja2_save_entry_sector"]["aufrufe"]
    require(screens <= counts["ja2_save_entry_heli"]["aufrufe"] <= 3 * screens,
            "Unvollständige Sektor- oder Ladebildwahl")
    return required


def check_reinforce_visits(counts, loads, rejected=0, *, legacy=False):
    required = set()
    for plan in REINFORCE_INPUTS:
        require(plan in counts, f"Fehlender Zähler: {plan}")
        n = counts[plan]["aufrufe"]
        if plan == "ja2_save_inventory_load":
            require(loads <= n - 2 * rejected <= 2 * loads, f"IPQ-Aufrufe: {plan}")
        elif plan == "ja2_save_reinforcement_bound":
            require(n == 2 * loads, f"Gegner und Miliz: {plan}")
        elif plan == "ja2_save_reinforcement_turn":
            require(0 <= n <= 2 * loads, f"Verstärkungszüge: {plan}")
        else:
            require(n > 0 and n == counts["ja2_save_player_control"]["aufrufe"],
                    "Unvollständige Prüfung: ja2_save_player_control / ja2_save_drop_disguise")
        for name in ((plan,) if legacy else (plan, plan + "_confirm")):
            require(name in counts and counts[name]["aufrufe"] == n and counts[name]["status_abweichend"] == 0,
                    f"Erwartet {n} korrekte Aufrufe: {name}")
            if n:
                required.add(name)
    return required


def check_resume_visits(counts, expected, *, legacy=False):
    plan = "ja2_save_resume_plan"
    names = {plan} if legacy else {plan, plan + "_confirm"}
    for name in names:
        require(name in counts and counts[name]["aufrufe"] == expected
                and counts[name]["status_abweichend"] == 0,
                f"Erwartet {expected} korrekte Aufrufe: {name}")
    return names


def check_pilot_visits(counts, attempts, *, legacy=False):
    required = set()
    for plan in PILOT_INPUTS:
        expected = 0 if plan == "ja2_save_pilot_location" else attempts
        for name in ((plan,) if legacy else (plan, plan + "_confirm")):
            require(name in counts and counts[name]["aufrufe"] == expected
                    and counts[name]["status_abweichend"] == 0,
                    f"Erwartet {expected} korrekte Aufrufe: {name}")
            if expected:
                required.add(name)
    return required


def check_world_visits(counts, attempts, *, legacy=False):
    required = set()
    for plan in WORLD_INPUTS:
        for name in ((plan,) if legacy else (plan, plan + "_confirm")):
            require(name in counts and counts[name]["aufrufe"] == attempts
                    and counts[name]["status_abweichend"] == 0,
                    f"Erwartet {attempts} korrekte Aufrufe: {name}")
            required.add(name)
    return required


def check_postload_visits(counts, attempts, *, legacy=False):
    required = set()
    for suffix in ("merc_intro", "cancel_orders", "tixa_map", "merc_day", "merc_index"):
        expected = 0 if suffix == "merc_index" else attempts
        for ending in (("",) if legacy else ("", "_confirm")):
            name = "ja2_save_" + suffix + ending
            require(name in counts and counts[name]["aufrufe"] == expected
                    and counts[name]["status_abweichend"] == 0,
                    f"Erwartet {expected} korrekte Aufrufe: {name}")
            if expected:
                required.add(name)
    return required


def check_final_visits(counts, attempts, *, legacy=False):
    name = "ja2_save_final_action"
    names = (name,) if legacy else (name, name + "_confirm")
    for symbol in names:
        require(symbol in counts and counts[symbol]["aufrufe"] == 3 * attempts
                and counts[symbol]["status_abweichend"] == 0,
                f"Erwartet {3 * attempts} korrekte Abschlussaufrufe: {symbol}")
    return names


def check_campaign_visits(counts, attempts, *, legacy=False):
    name = "ja2_save_campaign_block"
    names = (name,) if legacy else (name, name + "_confirm")
    for symbol in names:
        require(symbol in counts and counts[symbol]["aufrufe"] == 11 * attempts
                and counts[symbol]["status_abweichend"] == 0,
                f"Erwartet {11 * attempts} korrekte Kampagnenaufrufe: {symbol}")
    return names


def check_transfer_visits(counts, attempts, *, legacy=False):
    name = "ja2_save_file_next"
    names = (name,) if legacy else (name, name + "_confirm")
    for symbol in names:
        require(symbol in counts and counts[symbol]["aufrufe"] == 5 * attempts
                and counts[symbol]["status_abweichend"] == 0,
                f"Erwartet {5 * attempts} korrekte Dateiübernahmen: {symbol}")
    return names


def check_mine_visits(counts, attempts, *, legacy=False):
    name = "ja2_save_mine_records"
    names = (name,) if legacy else (name, name + "_confirm")
    for symbol in names:
        require(symbol in counts and counts[symbol]["aufrufe"] == 3 * attempts
                and counts[symbol]["status_abweichend"] == 0,
                f"Erwartet {3 * attempts} korrekte Minenaufrufe: {symbol}")
    return names


def check_section_visits(counts, attempts, *, legacy=False):
    name = "ja2_save_section_action"
    names = (name,) if legacy else (name, name + "_confirm")
    for symbol in names:
        require(symbol in counts and counts[symbol]["aufrufe"] == 18 * attempts
                and counts[symbol]["status_abweichend"] == 0,
                f"Erwartet {18 * attempts} korrekte Abschnittsaufrufe: {symbol}")
    return names


def check_schedule_visits(counts, attempts, *, legacy=False):
    names = ("ja2_save_schedule_load", "ja2_save_schedule_publication")
    if not legacy:
        names += tuple(name + "_confirm" for name in names)
        retry = "ja2_save_schedule_load_retry"
        require(retry in counts and counts[retry]["aufrufe"] == counts[retry]["status_abweichend"] == 0,
                f"Unerwartete oder ungeprüfte Wiederholung: {retry}")
    for name in names:
        require(name in counts and counts[name]["aufrufe"] == attempts
                and counts[name]["status_abweichend"] == 0,
                f"Erwartet {attempts} korrekte Tagesplanaufrufe: {name}")
    return names


MAP_TRANSFERS = {"ja2_save_map_" + op for op in ("next", "visit", "load", "add", "retrieve")}
MAP_ITEMS = {"ja2_save_map_items_" + op for op in ("save", "load", "count", "restore", "flush")}
MAP_DOORS = {"ja2_save_map_doors_" + op for op in (
    "trash_table", "save_table", "load_table", "trash_status", "save_status", "load_status")}
MAP_CORPSES = {"ja2_save_map_corpses_" + op for op in ("save", "load", "append", "sector_save", "sector_load")}
SECTOR_FLOW = {"ja2_save_sector_flow_" + op for op in ("save", "load", "get", "get_at", "set", "set_at")}
WORLD_STORE = {"ja2_save_world_store_" + op for op in
               ("find", "contains", "add", "remove", "update", "clear", "amount", "prune")}
WORLD_BOMBS = {"ja2_save_world_bombs_" + op for op in
               ("free", "used", "add", "remove", "remove_item", "find", "buried", "tripwire")}
WORLD_SLOTS = {"ja2_save_world_slots_" + op for op in ("free", "used", "resize", "add", "remove")}
SECTOR_TRANSFER = {"ja2_save_sector_transfer_" + op for op in ("movable", "world", "objects", "reach", "load")}
NPC_TEMP = {"ja2_save_npc_temp_" + op for op in ("profiles", "init", "save", "load", "change")}
WORLD_MAP = {"ja2_save_world_map_" + op for op in ("panic", "save", "terrorists", "queen", "refresh", "load", "item")}
MAP_NESTED = {"ja2_save_map_nested_" + op for op in ("lbe", "placement", "stack", "object", "inventory")}
PLACEMENT = {"ja2_save_placement_" + op for op in ("init", "kill", "add", "remove", "basic", "load")}
ORDER = {"ja2_save_order_" + op for op in ("count", "sort", "original", "alternate", "profile16", "profile8")}
LINKS = {"ja2_save_links_" + op for op in ("save", "legacy", "enemy", "civilian", "look")}
PRESERVED = {"ja2_save_preserved_" + op for op in ("enemy", "civilian", "count")}
POOL_QUERY = {"ja2_save_pool_query_" + op for op in
              ("class", "index", "any", "all", "structure", "height", "lookup", "ground", "roof")}
POOL_GRAPHIC = {"ja2_save_pool_graphic_" + op for op in ("add", "remove", "loop", "handle", "toggle")}
MOVE_HOSTS = {"ja2_save_pool_move_" + op: i for i, op in
              enumerate(("clear", "unburied", "remove", "transfer", "drag"), 4)}
INSERT_HOSTS = {"ja2_save_pool_insert_" + op: i for i, op in
                enumerate(("start", "finish", "add", "indexed", "internal"), 9)}
INSERT_NATIVE = {
    "ja2_save_pool_insert_add": "_Z13AddItemToPooliP10OBJECTTYPEahtas",
    "ja2_save_pool_insert_indexed": "_Z24AddItemToPoolAndGetIndexiP10OBJECTTYPEahta9SoldierIDPi",
}
INSERT_RESULTS = INSERT_NATIVE.keys() | {"ja2_save_pool_insert_internal"}
POOL_LOCATOR = {"ja2_save_pool_locator_" + op for op in
                     ("set", "callback", "free", "recount", "add", "remove", "handle")}
POOL_VISIBILITY = {"ja2_save_pool_visibility_" + op for op in
                     ("look", "reveal", "loop", "obscured", "on", "hidden", "adjust")}
POOL_ACCESS = {"ja2_save_pool_access_" + op for op in
               ("exists", "type", "marbles", "count", "visible", "display", "pickup")}
MAP_TRANSFERS.update(PRESERVED | LINKS | ORDER | PLACEMENT | MAP_NESTED | SECTOR_FLOW | WORLD_STORE | WORLD_BOMBS | WORLD_SLOTS | SECTOR_TRANSFER | NPC_TEMP
                     | WORLD_MAP | POOL_QUERY | POOL_ACCESS | POOL_VISIBILITY | POOL_LOCATOR | POOL_GRAPHIC
                     | MOVE_HOSTS.keys() | INSERT_HOSTS.keys())
MAP_REVEALED = {"ja2_save_map_revealed_" + op for op in ("save", "load", "set_bit", "apply", "capture")}
MAP_REPLAY = "ja2_save_map_replay_load"
MAP_ROOFS = {"ja2_save_map_replay_roof", "ja2_save_map_replay_on_roof"}
MAP_REWRITE = {"ja2_save_map_rewrite_graphic", "ja2_save_map_rewrite_openable"}
GRAPHIC_HOSTS = {"ja2_save_pool_graphic_add": 2, "ja2_save_pool_graphic_remove": 3}
POOL_HOSTS = {"ja2_save_pool_query_lookup": 0, "ja2_save_pool_locator_handle": 1, **GRAPHIC_HOSTS, **MOVE_HOSTS, **INSERT_HOSTS}
MAP_RECORD_NATIVE = {
    "ja2_save_map_record_add_struct": "_Z22AddStructToMapTempFileit",
    "ja2_save_map_record_remove_struct": "_Z27RemoveStructFromMapTempFileit",
    "ja2_save_map_record_remove_object": "_Z28AddRemoveObjectToMapTempFileit",
}
MAP_RECORD = {"ja2_save_map_record_" + op for op in (
    "add_struct", "add_object", "remove_object", "remove_struct", "remove_roof", "remove_on_roof",
    "mines", "remove_mine", "sector_add_struct", "sector_add_object",
    "sector_remove_struct", "sector_remove_object", "exit_grid", "openable", "window")}
MAP_APPLY = {"ja2_save_map_apply_" + op for op in (
    "blood", "add_mine", "remove_mine", "damage", "decal", "window", "openable")}
MAP_CACHE = {"ja2_save_map_cache_" + op for op in ("enable", "get", "open", "write", "close", "save")}
MAP_TRANSFERS.update(MAP_ITEMS | MAP_DOORS | MAP_CORPSES | MAP_REVEALED | MAP_CACHE | MAP_APPLY | MAP_RECORD | MAP_REWRITE | MAP_ROOFS | {MAP_REPLAY})


def check_sector_file_visits(counts, attempts, *, cold, legacy=False, a9_three_items=False):
    if a9_three_items:
        require(not legacy and attempts > 0, "A9 mit drei Gegenständen braucht aktuelle Aufrufzähler")
        # Warm A9 also enters a fresh sector before saving. Cold loads start
        # with the saved sector. Both entries initialize the world and clock.
        saves, loads = (0, attempts) if cold else (attempts, attempts + 1)
        # GameLoop also resizes while a mouse button is down. Its frame count
        # varies, but every resize must perform exactly one occupancy scan.
        for pair, minimum in ((("add", "free", "remove"), 3 * attempts), (("resize", "used"), 1)):
            keys = ["ja2_save_world_slots_" + op for op in pair]
            visits = [counts.get(key, {}).get("aufrufe") for key in keys]
            for key, n in zip(keys, visits, strict=True):
                require(type(n) is int and n >= minimum and counts[key].get("status_abweichend") == 0,
                        f"A9: {key} erwartet mindestens {minimum} korrekt, erhalten {n}")
            for key, n in zip(keys, visits, strict=True):
                expected = minimum if cold and pair[0] == "add" else visits[0]
                require(n == expected, f"A9: {keys} erwartet {expected}, erhalten {n}")
        # Reachability checks ownership for existing, untrapped items before
        # saving. The initial A9 population varies; cold loads skip this pass.
        added = counts["ja2_save_world_slots_add"]["aufrufe"]
        ownership = "ja2_save_pool_access_type"
        row = counts.get(ownership, {})
        visits = row.get("aufrufe")
        limit = 0 if cold else added
        require(type(visits) is int and saves <= visits <= limit and row.get("status_abweichend") == 0,
                f"A9: {ownership} erwartet {saves} bis {limit} korrekt, erhalten {visits}")
        # Each ownership check also looks up the pool. Frame-dependent
        # queries can increase the total beyond these mandatory calls.
        lookup = "ja2_save_pool_query_lookup"
        minimum = 2 * added + visits
        row = counts.get(lookup, {})
        n = row.get("aufrufe")
        require(type(n) is int and n >= minimum and row.get("status_abweichend") == 0
                and row.get("pool_query_host") == n and row.get("pool_locator_host") == 0,
                f"A9: {lookup} erwartet mindestens {minimum} korrekt, erhalten {n}")
        # A9 adds and removes each item. Two visible items per load trigger
        # a second marking pass both on insertion and before freeing the node.
        adjustments = 2 * added
        marks = adjustments + 4 * attempts
        for op, expected in (("adjust", adjustments), ("obscured", marks), ("loop", marks)):
            symbol = "ja2_save_pool_visibility_" + op
            row = counts.get(symbol, {})
            require(row == dict(aufrufe=expected, status_abweichend=0),
                    f"A9: {symbol} erwartet {expected}, erhalten {row.get('aufrufe')}, "
                    f"Statusabweichungen {row.get('status_abweichend')}")
        idle = {"ja2_save_pool_visibility_" + op for op in ("look", "reveal", "on", "hidden")}
        # Tactical frames vary with timing. Only completed timer intervals
        # run the nested recount, even with no active locators.
        handle = "ja2_save_pool_locator_handle"
        recount = "ja2_save_pool_locator_recount"
        for symbol in (handle, recount):
            row = counts.get(symbol, {})
            n = row.get("aufrufe")
            require(type(n) is int and n > 0 and row.get("status_abweichend") == 0,
                    f"A9: {symbol} erwartet positive korrekte Aufrufe, erhalten {n}")
        require(counts[recount]["aufrufe"] <= counts[handle]["aufrufe"],
                f"A9: {recount} häufiger als {handle}")
        require(counts[handle].get("pool_locator_host") == counts[handle]["aufrufe"]
                and counts[handle].get("pool_query_host") == 0,
                f"A9: falscher nativer Pool-Host bei {handle}")
        idle |= POOL_LOCATOR - {handle, recount}
        idle |= POOL_GRAPHIC - GRAPHIC_HOSTS.keys()
        # Fresh sectors also place randomly selected map items through the
        # indexed wrapper. The three saved items per load use the plain wrapper.
        indexed = "ja2_save_pool_insert_indexed"
        selected = counts.get(indexed, {}).get("karte")
        require(type(selected) is int and (selected == 0 if cold else 0 < selected <= added - 3 * attempts),
                f"A9: {indexed} erwartet passende Karteneinträge, erhalten {selected}")
        for symbol in (indexed, *sorted(INSERT_HOSTS.keys() - {indexed})):
            expected = {"ja2_save_pool_insert_add": added - selected, indexed: selected,
                        "ja2_save_pool_insert_internal": added}.get(symbol, 0)
            field = symbol.removeprefix("ja2_save_pool_") + "_host"
            row = {"aufrufe": expected, "status_abweichend": 0, field: expected}
            if symbol in INSERT_RESULTS:
                row.update(null=0, erfolg=expected)
            if symbol == indexed:
                row.update(nativ=expected, karte=expected, extra=0, laden=0, sonstige=0)
            if symbol == "ja2_save_pool_insert_add":
                loaded = 3 * attempts
                row.update(nativ=expected, karte=0, extra=expected - loaded, laden=loaded, sonstige=0)
            require(counts.get(symbol) == row,
                    f"A9: {symbol} erwartet {expected} mit passendem Insert-Host, erhalten {counts.get(symbol, {}).get('aufrufe')}")
        for symbol in MOVE_HOSTS:
            expected = added if symbol == "ja2_save_pool_move_remove" else 0
            field = symbol.removeprefix("ja2_save_pool_") + "_host"
            require(counts.get(symbol) == {"aufrufe": expected, "status_abweichend": 0, field: expected},
                    f"A9: {symbol} erwartet {expected} mit passendem Move-Host, erhalten {counts.get(symbol, {}).get('aufrufe')}")
        for op in ("add", "remove"):
            symbol = "ja2_save_pool_graphic_" + op
            require(counts.get(symbol) == {"aufrufe": added, "status_abweichend": 0, op + "_host": added},
                    f"A9: {symbol} erwartet {added} mit passendem Grafik-Host, "
                    f"erhalten {counts.get(symbol, {}).get('aufrufe')}")
        for symbol in (POOL_QUERY | POOL_ACCESS | idle) - {lookup, ownership}:
            row = counts.get(symbol, {})
            require(row == dict(aufrufe=0, status_abweichend=0),
                    f"A9: {symbol} erwartet 0, erhalten {row.get('aufrufe')}, "
                    f"Statusabweichungen {row.get('status_abweichend')}")
        # The three prepared A9 items are unarmed. Missing observations must
        # remain distinguishable from measured zero calls.
        for symbol in WORLD_BOMBS:
            row = counts.get(symbol, {})
            require(row == dict(aufrufe=0, status_abweichend=0),
                    f"A9: {symbol} erwartet 0, erhalten {row.get('aufrufe')}, "
                    f"Statusabweichungen {row.get('status_abweichend')}")
        for prefix, visits in (
                # A9 5.25: four records on entry, fixed-size skip on reload.
                ("world_map", dict(panic=loads, save=0, terrorists=saves, queen=0, refresh=0,
                                   load=loads, item=0 if cold else 4)),
                # A9 5.25 embeds the old inventory in each detailed placement.
                ("map_nested", dict(placement=10*loads, inventory=0, object=0, stack=0, lbe=0)),
                ("placement", dict(init=loads, kill=4*loads, add=36*loads, remove=36*loads,
                                   basic=36*loads, load=loads)),
                # Only first entry populates A9 from the map; reload restores soldiers.
                ("order", dict(count=0, sort=0 if cold else 4, original=2*loads, alternate=2*loads,
                               profile16=0, profile8=0)),
                ("links", dict(save=saves, legacy=0, enemy=attempts, civilian=0, look=0)),
                ("preserved", dict(enemy=0, civilian=2*saves, count=0)),
                ("npc_temp", dict(profiles=saves, init=2+attempts, save=2*saves, load=0, change=0)),
                ("sector_transfer", dict(movable=0, world=0, objects=0, reach=saves, load=attempts)),
                ("world_store", dict(add=loads, amount=0, clear=loads, contains=2*loads+3*saves,
                                     find=4*loads+3*saves, prune=saves, remove=attempts if cold else 0,
                                     update=2*loads+saves)),
                ("sector_flow", dict(save=saves, load=loads, get=loads, set=loads+saves, set_at=0, get_at=0)),
                ("map_corpses", dict(sector_save=saves, sector_load=loads, save=saves+(0 if cold else 2),
                                     load=attempts, append=0 if cold else 2))):
            for op, expected in visits.items():
                symbol = f"ja2_save_{prefix}_{op}"
                row = counts.get(symbol, {})
                require(row == dict(aufrufe=expected, status_abweichend=0),
                        f"A9: {symbol} erwartet {expected}, erhalten {row.get('aufrufe')}, "
                        f"Statusabweichungen {row.get('status_abweichend')}")
        # One occupied item sector, three objects. These exports count files, not objects.
        for op in ("save", "load", "count", "restore", "flush"):
            symbol = "ja2_save_map_items_" + op
            expected = 0 if cold and op in ("save", "flush") else attempts
            row = counts.get(symbol, {})
            actual = row.get("aufrufe")
            require(actual == expected and row.get("status_abweichend") == 0,
                    f"A9: {symbol} erwartet {expected}, erhalten {actual}, "
                    f"Statusabweichungen {row.get('status_abweichend')}")
        # The prepared A9 scene has 136 revealed tiles per capture.
        # Cold runs only read and apply the saved bitmap.
        for op, per_attempt in (("load", 1), ("apply", 1), ("capture", 0 if cold else 1),
                                ("save", 0 if cold else 1), ("set_bit", 0 if cold else 136)):
            symbol = "ja2_save_map_revealed_" + op
            expected = per_attempt * attempts
            row = counts.get(symbol, {})
            require(row == dict(aufrufe=expected, status_abweichend=0),
                    f"A9: {symbol} erwartet {expected}, erhalten {row.get('aufrufe')}, "
                    f"Statusabweichungen {row.get('status_abweichend')}")
        # Prepared A9 m_A9.DAT: six blood/smell and 62 openable records.
        # Neither kind is re-emitted on load. Each save/load brackets the
        # cache with two switches; successful handles close by destructor.
        records = 0 if cold else 6 + 62
        for op, per_attempt in (("enable", 2 if cold else 4), ("save", records), ("get", records),
                                ("open", records), ("write", records), ("close", 0)):
            symbol = "ja2_save_map_cache_" + op
            expected = per_attempt * attempts
            row = counts.get(symbol, {})
            require(row == dict(aufrufe=expected, status_abweichend=0),
                    f"A9: {symbol} erwartet {expected}, erhalten {row.get('aufrufe')}, "
                    f"Statusabweichungen {row.get('status_abweichend')}")
        # Compare variable calls to this run's native entries, including
        # suppressed writes. Each A9 import adds a net 1742 structures.
        entries = {} if cold else {"mines": attempts, "openable": 62 * attempts}
        # Each A9 load consumes one modification file without roof records.
        for symbol in MAP_ROOFS | {MAP_REPLAY}:
            expected = attempts if symbol == MAP_REPLAY else 0
            require(counts.get(symbol) == dict(aufrufe=expected, status_abweichend=0),
                    f"A9: {symbol} erwartet {expected} Aufrufe ohne Statusabweichung")
        for symbol in MAP_REWRITE:
            require(counts.get(symbol) == dict(aufrufe=0, status_abweichend=0),
                    f"A9: {symbol} erwartet keinen Umschreibvorgang")
        for symbol in MAP_RECORD:
            expected = entries.get(symbol.removeprefix("ja2_save_map_record_"), 0)
            row = counts.get(symbol, {})
            reference = {}
            if symbol in MAP_RECORD_NATIVE:
                expected = row.get("nativ")
                require(type(expected) is int and 0 <= expected < 2**64, f"A9: {symbol} ohne native Referenz")
                reference = dict(nativ=expected, zuordnung_falsch=0)
            require(row == dict(aufrufe=expected, status_abweichend=0, **reference),
                    f"A9: {symbol} erwartet {expected}, erhalten {row.get('aufrufe')}, "
                    f"Statusabweichungen {row.get('status_abweichend')}")
        added = counts["ja2_save_map_record_add_struct"]["nativ"]
        removed = counts["ja2_save_map_record_remove_struct"]["nativ"]
        require(removed > 0 and added - removed == 1742 * (attempts + int(not cold)),
                "A9: ja2_save_map_record_add_struct / ja2_save_map_record_remove_struct: falsche Bilanz")
        require(not cold or counts["ja2_save_map_record_remove_object"]["nativ"] == 0,
                "A9: ja2_save_map_record_remove_object beim Kaltladen")
        # Warm and cold loads consume the same records, once per attempt.
        for symbol in MAP_APPLY:
            expected = {"ja2_save_map_apply_blood": 6, "ja2_save_map_apply_openable": 62}.get(symbol, 0) * attempts
            row = counts.get(symbol, {})
            require(row == dict(aufrufe=expected, status_abweichend=0),
                    f"A9: {symbol} erwartet {expected}, erhalten {row.get('aufrufe')}, "
                    f"Statusabweichungen {row.get('status_abweichend')}")
        # A9: initial map, replacement on load, then world teardown. Each
        # map import clears its table; each temp-file load clears its owner.
        for kind, trash in (("table", 3 if cold else 5), ("status", 2 if cold else 3)):
            for op, expected in (("save", 0 if cold else attempts), ("load", attempts), ("trash", trash)):
                symbol = f"ja2_save_map_doors_{op}_{kind}"
                row = counts.get(symbol, {})
                require(row == dict(aufrufe=expected, status_abweichend=0),
                        f"A9: {symbol} erwartet {expected}, erhalten {row.get('aufrufe')}, "
                        f"Statusabweichungen {row.get('status_abweichend')}")
    name = "ja2_save_sector_file"
    names = (name,) if legacy else (name, name + "_confirm")
    minimum = 256 * attempts * (1 if cold else 2)
    for symbol in names:
        require(symbol in counts and counts[symbol]["aufrufe"] >= minimum
                and counts[symbol]["status_abweichend"] == 0,
                f"Erwartet mindestens {minimum} korrekte Kartendateiaufrufe: {symbol}")
    require(counts[name]["aufrufe"] == counts[names[-1]]["aufrufe"],
            f"Abweichende Anzahl für {name} und {names[-1]}")
    if legacy:
        return names
    for symbol in MAP_TRANSFERS:
        require(counts.get(symbol, {}).get("status_abweichend") == 0, f"Kartentransfer abgewiesen: {symbol}")
    require(counts["ja2_save_map_next"]["aufrufe"] == counts[name]["aufrufe"],
            "Abweichende Anzahl für ja2_save_map_next und ja2_save_sector_file")
    visits = counts["ja2_save_map_visit"]["aufrufe"]
    searches = counts[name]["aufrufe"]
    require(minimum <= visits <= searches, "Abweichende Anzahl für ja2_save_map_visit")
    # Each search after the first in a visit requires a completed transfer.
    transfers = counts["ja2_save_map_add"]["aufrufe"] + counts["ja2_save_map_retrieve"]["aufrufe"]
    require(searches - visits <= transfers,
            f"Zu wenige Kartentransfers: {transfers} bei {searches} Suchen und {visits} Besuchen")
    require(counts["ja2_save_map_load"]["aufrufe"] == attempts, "Abweichende Anzahl für ja2_save_map_load")
    items = {key: counts["ja2_save_map_items_" + key]["aufrufe"]
             for key in ("save", "load", "count", "restore", "flush")}
    require(items["flush"] == (0 if cold else attempts), "Abweichende Anzahl für ja2_save_map_items_flush")
    require(items["load"] <= items["restore"] <= items["count"], "Abweichende Anzahl für ja2_save_map_items_restore")
    require(items["restore"] <= counts["ja2_save_map_retrieve"]["aufrufe"],
            "Mehr ja2_save_map_items_restore als Kartendateien")
    return (*names, *(symbol for symbol in MAP_TRANSFERS if counts[symbol]["aufrufe"]))


DEALER_ITEM_READERS = ("ja2_save_dealer_special_read", "ja2_save_dealer_restore_read")
SHELL_READER = "ja2_save_object_shell_read"
SHELL_TRACES = {SHELL_READER: "Shell", "ja2_save_physics_read": "Physics",
                "ja2_save_leave_fields_read": "Leave", "ja2_save_item_cursor_read": "Cursor"}
SHELL_FIELDS = ("physik", "hinterlassenschaften", "cursor", "physikplaetze", "listen", "posten")
BLOCK_READERS = {"ja2_save_keys_read", "ja2_save_dealer_count_read", "ja2_save_dealer_inventory_read",
                 "ja2_save_quests_read", "ja2_save_opponents_read", "ja2_save_prerandom_read",
                 "ja2_save_strategic_status_read", "ja2_save_watched_read", "ja2_save_meanwhile_read",
                 "ja2_save_merc_availability_read",
                 "ja2_save_lua_globals_read",
                 "ja2_save_autosave_slots_read",
                 "ja2_save_email_versions_read",
                 "ja2_save_hidden_towns_read",
                 "ja2_save_briefing_read",
                 "ja2_save_encyclopedia_read",
                 "ja2_save_bullets_read",
                 "ja2_save_physics_read",
                 "ja2_save_air_raid_read",
                 "ja2_save_team_turns_read",
                 "ja2_save_explosions_read",
                 "ja2_save_town_loyalty_read",
                 "ja2_save_creatures_read",
                 "ja2_save_light_effects_read", "ja2_save_legacy_smoke",
                 "ja2_save_item_cursor_read",
                 "ja2_save_civ_quotes_read", "ja2_save_squads_read", "ja2_save_movement_groups_read",
                 "ja2_save_vehicles_read", "ja2_save_militia_paths_read", "ja2_save_pending_vehicle_groups_read",
                 "ja2_save_renewals_read", "ja2_save_leave_fields_read", "ja2_save_bobby_orders_read", "ja2_save_postal_list_read", "ja2_save_leave_list_read",
                 "ja2_save_main_quotes_read", "ja2_save_backup_quotes_read", "ja2_save_schedule_list_read",
                 "ja2_save_campaign_stats_read", "ja2_save_dynamic_dialogue_read", "ja2_save_pmc_read", "ja2_save_asd_read",
                 "ja2_save_strategic_events_read", "ja2_save_individual_militia_read", "ja2_save_refresh_missions_read", "ja2_save_rebel_read",
                 "ja2_save_strategic_info_read", "ja2_save_underground_read", "ja2_save_mines_read", "ja2_save_map_messages_read"}
MINE_LIST_READER = "ja2_save_mine_list_read"
MILITIA_READER = "ja2_save_militia_record_read"
INCIDENT_READER = "ja2_save_incident_stats_read"
QUOTE_READERS = {"ja2_save_quote_block_read", "ja2_save_quote_slot_read", "ja2_save_replace_quotes_read"}
GROUP_READERS = {"ja2_save_player_group_read", "ja2_save_enemy_group_read", "ja2_save_waypoints_read"}
LEGACY_READERS = {"ja2_save_profile_types_read", "ja2_save_obsolete_vehicles_read", "ja2_save_legacy_vehicle_groups_read"}
MAP_EFFECTS = {"ja2_save_write_map_smoke", "ja2_save_read_map_smoke",
               "ja2_save_write_map_light", "ja2_save_read_map_light"}


def check_block_visits(counts, attempts):
    shell = counts.get(SHELL_READER, {})
    require(shell.keys() == {"aufrufe", "status_abweichend", *SHELL_FIELDS},
            "Fehlende Hüllenzähler")
    slots, lists, items = shell["physikplaetze"], shell["listen"], shell["posten"]
    require(0 <= slots <= 50 * attempts and 0 <= lists <= 260 * attempts and lists <= items <= 1000 * lists
            and shell["status_abweichend"] == 0 and shell["aufrufe"] == slots + items + attempts
            and (shell["physik"], shell["hinterlassenschaften"], shell["cursor"]) == (slots, items, attempts),
            "Je Physikplatz, Hinterlassenschaft und Cursor genau ein erfolgreicher Hüllenleser erwartet")
    for symbol in LEGACY_READERS:
        require(not counts.get(symbol, {}).get("aufrufe"), f"Unerwarteter Altformatleser: {symbol}")
    for symbol in BLOCK_READERS:
        require(counts.get(symbol) == dict(aufrufe=attempts, status_abweichend=0),
                f"Pro Ladeversuch ein erfolgreicher Blockleser erwartet: {symbol}")
    groups = counts["ja2_save_movement_layout"]["aufrufe"]
    require(counts["ja2_save_waypoints_read"]["aufrufe"] == groups,
            "Eine Wegpunktliste je Gruppenkopf erwartet")
    require(sum(counts[n]["aufrufe"] for n in GROUP_READERS) <= groups * 2,
            "Zu viele Gruppeninhalte")
    for symbol in GROUP_READERS:
        require(counts[symbol]["status_abweichend"] == 0, f"Gruppenleser abgewiesen: {symbol}")
    path = counts["ja2_save_merc_path_read"]
    require(path == dict(aufrufe=counts["ja2_save_soldier_path_count"]["aufrufe"], status_abweichend=0),
            "Ein erfolgreicher Pfadleser je Soldatenzähler erwartet")
    for symbol, per_load in (("ja2_save_replace_quotes_read", 2), ("ja2_save_quote_slot_read", 530)):
        require(counts[symbol] == dict(aufrufe=per_load * attempts, status_abweichend=0),
                f"Beide Profillisten und zivile Sektoren erwartet: {symbol}")
    blocks = counts["ja2_save_quote_block_read"]
    require(0 <= blocks["aufrufe"] <= 510 * attempts and blocks["status_abweichend"] == 0,
            "Ungültige Zahl geladener NPC-Blöcke oder abgelehnter Block")
    visited = {n for n in QUOTE_READERS if counts[n]["aufrufe"]}
    incidents = counts[INCIDENT_READER]
    require(incidents["aufrufe"] >= attempts and incidents["status_abweichend"] == 0,
            "Aktueller Vorfall oder gespeicherter Bericht fehlt oder abgewiesen")
    militia = counts[MILITIA_READER]
    require(militia["status_abweichend"] == 0, "Milizdatensatz abgewiesen")
    if militia["aufrufe"]:
        visited.add(MILITIA_READER)
    require(counts.get(MINE_LIST_READER) == dict(aufrufe=attempts * 3, status_abweichend=0),
            "Drei erfolgreiche Minenlisten je Ladung erwartet")
    for symbol in MAP_EFFECTS:
        require(counts.get(symbol, {}).get("status_abweichend") == 0, f"Karteneffekt abgewiesen: {symbol}")
        if counts[symbol]["aufrufe"]:
            visited.add(symbol)
    return visited | BLOCK_READERS | {SHELL_READER, MINE_LIST_READER, INCIDENT_READER} | ({"ja2_save_merc_path_read"} if path["aufrufe"] else set()) | {n for n in GROUP_READERS if counts[n]["aufrufe"]}


def check_knowledge_visits(counts, attempts, *, cold, legacy=False):
    name = "ja2_save_knowledge_bytes"
    names = (name,) if legacy else (name, name + "_confirm")
    minimum = 11 * attempts * (1 if cold else 2)
    for symbol in names:
        require(symbol in counts and counts[symbol]["aufrufe"] >= minimum
                and counts[symbol]["status_abweichend"] == 0,
                f"Erwartet mindestens {minimum} korrekte Feldbreiten: {symbol}")
    require(counts[name]["aufrufe"] == counts[names[-1]]["aufrufe"],
            f"Abweichende Anzahl für {name} und {names[-1]}")
    return names


def check_quote_visits(counts, attempts, *, legacy=False):
    names = ("ja2_save_npc_quotes", "ja2_save_npc_replacement")
    if not legacy:
        names += tuple(name + "_confirm" for name in names)
    for symbol in names:
        require(symbol in counts and counts[symbol]["aufrufe"] == 2 * attempts
                and counts[symbol]["status_abweichend"] == 0,
                f"Erwartet {2 * attempts} korrekte NPC-Aufrufe: {symbol}")
    return names


def check_table_visits(counts, attempts, *, legacy=False):
    name = "ja2_save_table_layout"
    names = (name,) if legacy else (name, name + "_confirm")
    for symbol in names:
        require(symbol in counts and counts[symbol]["aufrufe"] == 3 * attempts
                and counts[symbol]["status_abweichend"] == 0,
                f"Erwartet {3 * attempts} korrekte Tabellenaufrufe: {symbol}")
    return names


def check_dealer_visits(counts, attempts, *, legacy=False):
    table, item = "ja2_save_dealer_status_count", "ja2_save_dealer_item"
    names = (table, item)
    if not legacy:
        names += (table + "_confirm", item + "_confirm") + DEALER_ITEM_READERS
    for symbol in names:
        expected = attempts if symbol.startswith(table) else counts.get(item, {}).get("aufrufe", 0)
        require(symbol in counts and expected > 0 and counts[symbol]["aufrufe"] == expected
                and counts[symbol]["status_abweichend"] == 0,
                f"Ungültige Händleraufrufe: {symbol} (Quelle {item if symbol.startswith(item) else table})")
    return names


def check_general_visits(counts, attempts, *, legacy=False):
    names = ("ja2_save_general_layout", "ja2_save_general_restore")
    if not legacy:
        names += tuple(name + "_confirm" for name in names)
    for symbol in names:
        require(symbol in counts and counts[symbol]["aufrufe"] == attempts
                and counts[symbol]["status_abweichend"] == 0,
                f"Erwartet {attempts} korrekte Aufrufe: {symbol}")
    return names


def check_team_visits(counts, loads, rejected_ipq=0, *, legacy=False):
    name = "ja2_save_tactical_teams"
    names = (name,) if legacy else (name, name + "_confirm")
    visits = 2 * loads + rejected_ipq
    for symbol in names:
        require(symbol in counts and counts[symbol]["aufrufe"] == visits
                and counts[symbol]["status_abweichend"] == 0,
                f"Erwartet {visits} korrekte Aufrufe: {symbol}")
    return names


def check_option_visits(counts, attempts, messages=0):
    decisions = ("ja2_save_option_source", "ja2_save_load_preflight", "ja2_save_load_failure_message")
    current = any(name + suffix in counts for name in decisions for suffix in ("_checked", "_confirm"))
    required = set()
    for name in decisions:
        visits = messages if name == decisions[-1] else attempts
        for suffix in (("", "_checked", "_confirm") if current else ("",)):
            symbol = name + suffix
            expected = 0 if current and not suffix else visits
            require(symbol in counts and counts[symbol]["aufrufe"] == expected
                    and counts[symbol]["status_abweichend"] == 0,
                    f"Erwartet {expected} korrekte Aufrufe: {symbol}")
            if expected:
                required.add(symbol)
    return required


def check_prefix_visits(counts, attempts):
    pair = ("ja2_save_fixed_span", "ja2_save_event_span")
    current = tuple(old + suffix for old in pair for suffix in ("_checked", "_confirm"))
    names = current if any(name in counts for name in current) else pair
    for name in names:
        require(name in counts and counts[name]["aufrufe"] == attempts and counts[name]["status_abweichend"] == 0,
                f"Pro Ladeversuch genau eine korrekte Umfangsprüfung erwartet: {name}")
    return names


def check_laptop_visits(counts, attempts):
    old = "ja2_save_laptop_span"
    name = old + "_checked" if old + "_checked" in counts else old
    require(name in counts and counts[name]["aufrufe"] == attempts and counts[name]["status_abweichend"] == 0,
            "Erwartet eine korrekte Laptop-Umfangsprüfung je Ladung")
    return name


def embedded_calls(names):
    pair = ("ja2_save_embedded_step", "ja2_save_restore_next")
    checked = tuple(name + "_checked" for name in pair)
    return checked if any(name in names for name in checked) else pair


EMBEDDED_READERS = {"ja2_save_restore_file": 3, "ja2_save_load_mail": 1}


def check_embedded_visits(counts, attempts):
    step, restore = embedded_calls(counts)
    for name, minimum in ((step, 4 * attempts), (restore, 8 * attempts)):
        require(name in counts and counts[name]["aufrufe"] >= minimum and counts[name]["status_abweichend"] == 0,
                f"Fehlende oder falsche Schritte für eingebettete Dateien: {name}")
    # The wrapper checks exactly three successful restores between each table
    # and mail entry. Map and quote files can add calls outside that interval.
    for name, minimum in EMBEDDED_READERS.items():
        visits = counts.get(name, {}).get("aufrufe", -1)
        valid = visits == attempts if name == "ja2_save_load_mail" else visits >= minimum * attempts
        require(valid and counts[name]["status_abweichend"] == 0, f"Fehlende oder falsche Übernahme beim Laden: {name}")
    return step, restore, *EMBEDDED_READERS


def profile_calls(names):
    suffix = "_checked" if any(key in names for key in ("ja2_save_profile_count_checked",
                                                      "ja2_save_profile_action_checked")) else ""
    return "ja2_save_profile_count" + suffix, "ja2_save_profile_action" + suffix


PREFIX_READERS = {"ja2_save_tactical_read", "ja2_save_clock_read", "ja2_save_laptop_read",
                  "ja2_save_soldier_table_read"}
PREFIX_WRITERS = {"ja2_save_clock_write", "ja2_save_laptop_write"}
PROFILE_READERS = {"ja2_save_profile_table_read": 1, "ja2_save_profile_inventory_read": 255,
                   "ja2_save_profile_opinions_read": 255}


def check_profile_visits(counts, attempts):
    count, action = profile_calls(counts)
    expected = {count: attempts, "ja2_save_profile_items": 255 * attempts, action: 255 * attempts}
    expected.update({name: n * attempts for name, n in PROFILE_READERS.items()})
    expected.update({name: attempts for name in PREFIX_READERS})
    for name, visits in expected.items():
        require(name in counts and counts[name]["aufrufe"] == visits and counts[name]["status_abweichend"] == 0,
                f"Unerwartete Profilübernahme beim Laden: {name}")
    return expected.keys()


def soldier_calls(names):
    return tuple(old + "_checked" if old + "_checked" in names else old
                 for old in ("ja2_save_soldier_slot", "ja2_save_soldier_keys"))


def check_soldier_visits(counts, attempts):
    table = counts["ja2_save_soldier_checked_prefix_187"]
    keys = counts[soldier_calls(counts)[1]]
    targets = counts["ja2_save_soldier_target_187_checked"]
    require(table["aufrufe"] == attempts and table["status_abweichend"] == 0,
            "Pro Ladung genau eine geprüfte Soldatentabelle erwartet")
    require(table["ziele"] == table["koerper"] == keys["aufrufe"] and
            targets["aufrufe"] == keys["aufrufe"] and targets["status_abweichend"] == 0,
            "Frühe und späte Soldatenprüfungen stimmen nicht mit aktiven Plätzen überein")
    for name in ("ja2_save_soldier_target_187", "ja2_save_soldier_body_187", "ja2_save_soldier_body_prefix_187",
                 "ja2_save_soldier_span_187", "ja2_save_soldier_prefix_187"):
        require(counts[name]["aufrufe"] == 0, "Unerwartete zusätzliche Soldatenrechnung")
