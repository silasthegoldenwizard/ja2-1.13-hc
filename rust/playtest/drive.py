"""Eine frische Einzelspielerkampagne im privaten Xvfb bis zur Karte steuern."""

import argparse
import hashlib
import json
import os
import re
import resource
import select
import shutil
import struct
import subprocess as sp
import tempfile
import time
from pathlib import Path


WORKSPACE = Path.home() / "workspace/ja2-playtest"
FIELDS = ("ns", "cpu_ns", "rss_kib", "loop", "presents", "failed", "screen", "town", "mine", "team",
          "help", "slot", "rc", "militia", "items", "display")
MAIL_FIELDS = ("ids", "read", "fresh")
SLOT = Path("SavedGames/QuickSave.sav")
DEFAULT = (1, 0, 1)
FIRST = (0, 0, 1)
SECOND = (0, 1, 1)
THIRD = (1, 0, 0)
MENU_BYTES = 1280 * 720 * 3


def ledger_options(args):
    """Übernimmt die vom Hauptprogramm bereits geprüften Kampagnenoptionen."""
    names = ("ledger", "document_mod", "messages", "hire", "team", "first_sector",
             "sector_save", "time_button", "arrival_delay")
    return ["--" + name.replace("_", "-") for name in names if getattr(args, name)]


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def pool_host_counts(data, game):
    """Resolve the observed callback against the game that produced the counts."""
    hosts = ("ja2_save_pool_query_lookup", "ja2_save_pool_locator_handle",
             "ja2_save_pool_graphic_add", "ja2_save_pool_graphic_remove",
             "ja2_save_pool_move_clear", "ja2_save_pool_move_unburied", "ja2_save_pool_move_remove",
             "ja2_save_pool_move_transfer", "ja2_save_pool_move_drag",
             "ja2_save_pool_insert_start", "ja2_save_pool_insert_finish", "ja2_save_pool_insert_add",
             "ja2_save_pool_insert_indexed", "ja2_save_pool_insert_internal")
    if not any(name in data for name in hosts):
        return data
    symbols = sp.check_output(["nm", "-SC", "--defined-only", game], text=True)

    def address(symbol):
        hits = re.findall(r"^([0-9a-fA-F]+) [0-9a-fA-F]+ [tT] " + re.escape(symbol) + "$", symbols, re.M)
        check(len(hits) == 1, f"Fehlendes oder mehrdeutiges Spielsymbol: {symbol}")
        return int(hits[0], 16)

    kinds = ("PoolQueryHost", "PoolLocatorHost", "PoolGraphicAddHost", "PoolGraphicRemoveHost",
             "PoolMoveClearHost", "PoolMoveUnburiedHost", "PoolMoveRemoveHost",
             "PoolMoveTransferHost", "PoolMoveDragHost", "PoolInsertStartHost", "PoolInsertFinishHost",
             "PoolInsertAddHost", "PoolInsertIndexedHost", "PoolInsertInternalHost")
    callbacks = {name: address(f"ObjectWriteHost<(anonymous namespace)::{kind}>::Event"
                               "(void*, unsigned char, unsigned int, unsigned char)")
                 for name, kind in zip(hosts, kinds, strict=True) if name in data}
    check(len(set(callbacks.values())) == len(callbacks), "Nicht unterscheidbare Pool-Hosts")
    # Classify the caller, independently of which native wrapper it chose.
    callers = ("LoadWorldItemsFromMap(signed char**, float, int)::$_0::operator()(unsigned char, unsigned int, bool) const",
               "ExtraItemsEndElementHandle(void*, char const*)",
               "(anonymous namespace)::SectorTransferHost::operator()(unsigned char, unsigned int, bool)")
    ranges = [(int(start, 16), int(size, 16), callers.index(symbol))
              for start, size, symbol in re.findall(r"^([0-9a-f]+) ([0-9a-f]+) [tT] (.+)$", symbols, re.M)
              if symbol in callers]
    rows = []
    for line in data.splitlines():
        name, _, rest = line.partition(" ")
        if name in hosts:
            native = name in hosts[11:13]
            extra = 3 if native else 2 if name == hosts[13] else 0
            pairs = r"(?: [0-9]+ [0-9]+)*" if native else ""
            check(re.fullmatch(r"[0-9]+" + r" [0-9]+" * (3 + extra) + pairs, rest), f"Fehlende Pool-Spur: {name}")
            calls, status, visits, offset, *results = map(int, rest.split())
            expected = (callbacks[name] - address("__wrap_" + name)) % (1 << 64)
            check(visits == calls and offset == (expected if calls else 0),
                  f"Abweichender nativer Aufruf: {name}")
            if native:
                base = address("count_" + name)
                totals = [0, 0, 0, 0]
                seen = set()
                for delta, count in zip(results[3::2], results[4::2], strict=True):
                    check(delta < 2**64 and delta not in seen and count > 0, f"Ungültige Aufrufstelle: {name}")
                    seen.add(delta)
                    pc = (base + delta - 1) % (1 << 64)
                    matches = [kind for start, size, kind in ranges if start <= pc < start + size]
                    check(len(matches) <= 1, f"Mehrdeutige Aufrufstelle: {name}")
                    totals[matches[0] if matches else 3] += count
                check(sum(totals) == results[2], f"Fehlende Aufrufstellen: {name}")
                results[3:] = totals
            if name in hosts[2:]:
                line = f"{name} {calls} {status} {hosts.index(name)} {visits}"
                line += "".join(f" {value}" for value in results)
            else:
                query, locator = (visits, 0) if name == hosts[0] else (0, visits)
                line = f"{name} {calls} {status} {query} {locator}"
        rows.append(line)
    return "\n".join(rows) + "\n"


def aim_inputs(data):
    rows = []
    for line in data.splitlines():
        parts = line.split()
        check(len(rows) < 128 and len(parts) == 8
              and all(re.fullmatch(r"[0-9]{1,10}", n) for n in parts),
              "Ungültige Eingabediagnose")
        loop, phase, action, handler, mode, index, contact, flags = map(int, parts)
        check((not rows or loop >= rows[-1][0]) and loop <= 0xffffffff and 1 <= phase <= 3
              and 1 <= action <= 5 and handler <= 4 and mode <= 0xffffffff
              and index <= 255 and contact <= 255 and flags <= 63,
              "Ungültiges Feld in der Eingabediagnose")
        rows.append([loop, phase, action, handler, mode, index, contact, flags])
    return rows


def aim_diagnosis(path):
    if not path.is_file():
        return "Keine Eingabediagnose vorhanden"
    try:
        records = aim_inputs(path.read_text(encoding="ascii"))
    except (OSError, UnicodeError, RuntimeError):
        return "Eingabediagnose nicht lesbar"
    if not records:
        return "Keine Navigationstaste im Laptop entnommen"
    return "A.I.M. zuletzt entnommene Eingaben " + json.dumps(records[-8:])


def pointer_warps(data, cold):
    rows = []
    for line in data.splitlines():
        fields = line.split()
        check(len(fields) == 14 and all(re.fullmatch(r"-?[0-9]+", field) for field in fields),
              "Unvollständige Zeigerkoordinaten")
        row = list(map(int, fields))
        x, y, wx, wy, lw, lh, ww, wh, pw, ph, cx, cy, cw, ch = row
        check(all(0 < n <= 0x7fffffff for n in (lw, lh, ww, wh, pw, ph, cw, ch))
              and 0 <= x < lw and 0 <= y < lh and 0 <= cx <= pw - cw and 0 <= cy <= ph - ch,
              "Ungültige Fenstergeometrie beim Versetzen des Zeigers")
        expected = struct.pack("<ff", (cx + (x + .5) * cw / lw) * ww / pw,
                               (cy + (y + .5) * ch / lh) * wh / ph)
        check((wx, wy) == struct.unpack("<II", expected), "Abweichende SDL-Zeigerposition")
        rows.append(row)
    check(len(rows) == (0 if cold else 1), "Unerwartete Anzahl von Zeigerbewegungen in A9")
    return rows


def campaign_resolution(data):
    """Die Xvfb-Kampagne und alle Bild- und Klickkoordinaten nutzen 1280 × 720."""
    keys = list(re.finditer(rb"(?im)^[ \t]*SCREEN_RESOLUTION[ \t]*=[ \t]*", data))
    check(len(keys) == 1, "Keine eindeutige Auflösung in der Kampagnenvorlage")
    key = keys[0]
    sections = re.findall(rb"(?m)^[ \t]*\[([^\]\r\n]+)\]", data[:key.start()])
    check(sections and sections[-1].strip().lower() == b"ja2 settings", "Falscher Abschnitt für SCREEN_RESOLUTION")
    value = re.compile(rb"[0-9]+(?=[ \t]*(?:;[^\r\n]*)?\r?$)", re.M).match(data, key.end())
    check(value is not None, "Ungültige Auflösung in der Kampagnenvorlage")
    return data[:value.start()] + b"4" + data[value.end():]


def stage(profile):
    source = WORKSPACE / "profile"
    for subdir in ("Maps/Temp", "Temp", "ShadeTables", "Cache", "Config", "Runtime"):
        (profile / subdir).mkdir(mode=0o700, parents=True)
    config = {}
    for name in ("Ja2.ini", "Language.ini", "vfs_config.native.ini"):
        path = source / name
        check(path.is_file() and not path.is_symlink(), f"Unerwartete Profilvorlage {name}")
        data = path.read_bytes()
        if name == "Ja2.ini":
            data = campaign_resolution(data)
        config[name] = hashlib.sha256(data).hexdigest()
        if name == "vfs_config.native.ini":
            old = b"PROFILE_ROOT = " + bytes(source)
            check(data.count(old) == 1 and len(re.findall(rb"(?im)^WRITE\s*=\s*true\s*$", data)) == 1,
                  "Kein eindeutiges Schreibprofil")
            data = data.replace(old, b"PROFILE_ROOT = " + bytes(profile))
        (profile / name).write_bytes(data)
    return config


def short_movie_audio(data):
    """Belasse im kleinen AVI genau einen Tonblock mit zehn Millisekunden Stereo."""
    check(data[:4] == b"RIFF" and data[8:12] == b"AVI " and len(data) == 8 + struct.unpack_from("<I", data, 4)[0]
          and data.count(b"auds") == data.count(b"movi") == 1, "Unerwartete AVI-Struktur")
    audio = data.index(b"auds")
    movie = data.index(b"movi")
    check(audio + 48 < movie and data[movie - 8:movie - 4] == b"LIST"
          and struct.unpack_from("<I", data, movie - 4)[0] == len(data) - movie
          and struct.unpack_from("<5I", data, audio + 20) == (4, 192000, 0, 14400, 19200),
          "Unerwartete AVI-Tonspur")
    result = bytearray(data[:movie + 4])
    struct.pack_into("<II", result, audio + 32, 480, 1920)
    pos = movie + 4
    for frame in range(3):
        for kind, size in ((b"00db", 24), (b"01wb", 19200)):
            end = pos + 8 + size
            check(end <= len(data) and data[pos:pos + 4] == kind
                  and struct.unpack_from("<I", data, pos + 4)[0] == size, "Unerwartetes AVI-Paket")
            if kind == b"00db":
                result.extend(data[pos:end])
            elif frame == 0:
                result.extend(kind + struct.pack("<I", 1920) + data[pos + 8:pos + 1928])
            pos = end
    check(pos == len(data), "Zusatzpaket im Testfilm")
    struct.pack_into("<I", result, movie - 4, len(result) - movie)
    struct.pack_into("<I", result, 4, len(result) - 8)
    return bytes(result)


def bink_settings(profile, config, *, sound=False):
    import runpy
    # Derselbe AVI-Generator wie beim nativen Filmtest im bytegeprüften Quellbaum.
    source = Path(__file__).resolve().parents[2] / ".local-build/current-dev/source"
    avi = runpy.run_path(str(source / "tests/native-core/generate_movie_fixtures.py"))["avi"]
    folder = profile / "INTRO"
    folder.mkdir()
    for name in ("SplashScreen", "TalonSoftid_endhold", "Rebel_cr"):
        path = folder / (name + ".bik")
        avi(path, width=3, height=2, frames=3, audio=sound)
        if sound:
            path.write_bytes(short_movie_audio(path.read_bytes()))
        config[str(path.relative_to(profile))] = hashlib.sha256(path.read_bytes()).hexdigest()


def music_settings(profile, config):
    directory = profile / "MUSIC"
    directory.mkdir(mode=0o700)
    for prefix in ("EnemyNight", "CreepyBattle"):
        for number in (0, 9, 10, 99):
            path = directory / f"{prefix}_{number:02d}.wav"
            pcm = struct.pack("<h", number) * 80
            data = (struct.pack("<4sI8sIHHIIHH4sI", b"RIFF", 36 + len(pcm), b"WAVEfmt ", 16,
                                1, 1, 8000, 16000, 2, 16, b"data", len(pcm)) + pcm)
            path.write_bytes(data)
            config[str(path.relative_to(profile))] = hashlib.sha256(data).hexdigest()


def intro_settings(profile, config):
    path = profile / "Ja2.ini"
    check(path.is_file() and not path.is_symlink(), "Private Startkonfiguration fehlt")
    old = path.read_bytes()
    check(len(re.findall(rb"(?im)^[ \t]*PLAY_INTRO[ \t]*=", old)) == 1,
          "Keine eindeutige Intro-Einstellung")
    data, n = re.subn(rb"(?im)^([ \t]*PLAY_INTRO[ \t]*=[ \t]*)0(?=[ \t]*\r?$)", rb"\g<1>1", old)
    check(n == 1, "Das normale Spielprofil erwartet PLAY_INTRO = 0")
    path.write_bytes(data)
    config[path.name] = hashlib.sha256(data).hexdigest()


def clip_settings(profile, config):
    path = profile / "Ja2_Options.Override"
    override = b"[Laptop Settings]\nLAPTOP_MOUSE_CAPTURED = TRUE\n"
    with path.open("xb") as target:
        target.write(override)
    config[path.name] = hashlib.sha256(override).hexdigest()


def midnight_settings(profile, config):
    path = profile / "Ja2_Options.Override"
    override = b"[Strategic Gamestart Settings]\nGAME_STARTING_TIME = 86399\n"
    with path.open("xb") as target:
        target.write(override)
    config[path.name] = hashlib.sha256(override).hexdigest()


def roster_settings(profile, config, *, arrival_delay=False, fixed_loading=False, loading_stretch=None,
                    hint_mod=False):
    path = profile / "Ja2_Options.Override"
    override = b"[Recruitment Settings]\nMERCS_RANDOM_START_SALARY = FALSE\nMERCS_CAN_BE_ON_ASSIGNMENT = 1\n"
    if fixed_loading or loading_stretch is not None or hint_mod:
        override += b"[Graphics Settings]\n"
        if hint_mod:
            override += b"USE_LOADSCREENHINTS = TRUE\nADDITIONAL_DELAY_UNTIL_LOADSCREEN_DISPOSAL = 0\n"
        if fixed_loading:
            override += b"USE_EXTERNALIZED_LOADSCREENS = FALSE\n"
        if loading_stretch is not None:
            override += f"LOADSCREEN_STRETCH_MODE = {loading_stretch}\n".encode("ascii")
    if arrival_delay:
        override += b"[Strategic Gamestart Settings]\nFIRST_ARRIVAL_DELAY = 25259\n"
    with path.open("xb") as target:
        target.write(override)
    config[path.name] = hashlib.sha256(override).hexdigest()


def menu_settings(profile, config):
    name = Path("TableData/Layout/LayoutMainMenu.xml")
    source = WORKSPACE / "assets/Data-1.13" / name
    data = source.read_bytes()
    for tag, value in ((b"MainMenuX", b"263"), (b"MainMenuY", b"153"), (b"MainMenuYSpace", b"49")):
        pattern = b"<" + tag + b">[0-9]+</" + tag + b">"
        replacement = b"<" + tag + b">" + value + b"</" + tag + b">"
        data, matches = re.subn(pattern, replacement, data)
        check(matches == 1, "Menükoordinate fehlt oder ist mehrfach vorhanden")
    target = profile / name
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(data)
    config[str(name)] = hashlib.sha256(data).hexdigest()


def hint_settings(profile, config):
    directory = profile / "TableData"
    directory.mkdir(mode=0o700, exist_ok=True)
    path = directory / "LoadScreenHints.xml"
    rows = (f"<LOADSCREENHINT><uiIndex>{i}</uiIndex><szName>Astra hint 42</szName>"
            "<lore>1</lore></LOADSCREENHINT>" for i in range(1, 17))
    data = ("<LOADSCREENHINTS>" + "".join(rows) + "</LOADSCREENHINTS>").encode("ascii")
    with path.open("xb") as target:
        target.write(data)
    config[str(path.relative_to(profile))] = hashlib.sha256(data).hexdigest()


def archive_settings(profile, config):
    directory = profile / "TableData"
    directory.mkdir(mode=0o700, exist_ok=True)
    path = directory / "OldAIMArchive.xml"
    positions = [2 + 7 * i for i in range(27)] + [254]
    rows = (f"<MERC><uiIndex>{positions[i]}</uiIndex><FaceID>{i}</FaceID>"
            f"<NickName>Test{i:02}</NickName><Name>Archiv {i:02}</Name>"
            f"<Bio>Prüfung {i:02}</Bio></MERC>" for i in reversed(range(28)))
    data = ("<OLD_MERC>" + "".join(rows) + "</OLD_MERC>").encode()
    with path.open("xb") as target:
        target.write(data)
    config[str(path.relative_to(profile))] = hashlib.sha256(data).hexdigest()


def document_settings(profile, config):
    source = profile.parent / "DocumentSource"
    source.mkdir(mode=0o700)
    vfs = profile / "vfs_config.native.ini"
    original = vfs.read_bytes()
    marker = b"PROFILES = SlfLibs, Vanilla, Base, v113, UserProf"
    check(original.count(marker) == 1 and b"DocumentSource" not in original,
          "Keine eindeutige VFS-Reihenfolge für Zusatzdokumente")
    updated = original.replace(marker, marker.replace(b"UserProf", b"DocumentSource, UserProf"))
    updated += (b"\n[PROFILE_DocumentSource]\nNAME = DocumentSource\nLOCATIONS = document_root\n"
                b"PROFILE_ROOT = ../DocumentSource\n\n[LOC_document_root]\nTYPE = DIRECTORY\nPATH = \nMOUNT_POINT = \n")
    vfs.write_bytes(updated)
    config[vfs.name] = hashlib.sha256(updated.replace(bytes(profile), b"{PROFILE_ROOT}")).hexdigest()
    directory = profile / "TableData" / "Laptop"
    lower = source / "TableData" / "Laptop"
    for folder in (directory, lower):
        folder.mkdir(mode=0o700, parents=True)
    catalog = ("<AdditionalFiles>"
               "<File><Name>Ignored</Name><Path>JA2TestMissing.txt</Path><AtInit>1</AtInit></File>"
               "<File><Name>Probe</Name><Path>JA2Test.txt</Path><AtInit>1</AtInit>"
               "<Font>25</Font><TextColor>2</TextColor><BkgdColor>0</BkgdColor></File>"
               "<File><Name>Later</Name><Path>JA2Test.txt</Path><AtInit>0</AtInit></File>"
               "</AdditionalFiles>")
    content = "JA2 Dokumentprobe Grüße 101\n" + "abc " * 64 + "Z\n"
    for path, data in ((lower / "AdditionalFiles.xml", catalog.encode()),
                       (lower / "JA2Test.txt", b"Lower priority text\n"),
                       (directory / "JA2Test.txt", content.encode())):
        with path.open("xb") as target:
            target.write(data)
        config[str(path.relative_to(profile.parent))] = hashlib.sha256(data).hexdigest()
    return source


def read_books(env):
    root = Path(env["HOME"])
    result = []
    for name in ("finances.dat", "history.dat"):
        found = [path for path in root.rglob("*") if path.name.lower() == name]
        check(len(found) == 1 and not found[0].is_symlink() and found[0].is_file()
              and found[0].resolve().is_relative_to(root.resolve()),
              f"Keine eindeutige private Datei für {name}")
        result.append(found[0].read_bytes())
    return tuple(result)


def verify_booking(old, new, profile, price, minutes, deposit, balance):
    finance, history = old
    paid, logged = new
    check(0 <= profile <= 255 and price > 0 and -1 <= deposit <= price and minutes > 0,
          "Ungültige Vertragsdaten")
    check(len(finance) >= 18 and (len(finance) - 4) % 14 == 0 and len(history) >= 12 and len(history) % 12 == 0,
          "Unvollständige Buchdateien vor dem Vertrag")
    check(struct.unpack_from("<i", finance)[0] == balance == struct.unpack_from("<i", finance, len(finance) - 4)[0],
          "Kopf, letzter Saldo und Spielkonto weichen ab")
    payments = [(3, max(deposit, 0) - price)]
    if deposit >= 0:
        payments.append((6, -deposit))
    check(len(paid) == len(finance) + 14 * len(payments) and paid[4:len(finance)] == finance[4:],
          "Frühere Finanzzeilen verändert oder falsche Zahl von Buchungen")
    for index, (code, delta) in enumerate(payments):
        balance += delta
        check(struct.unpack_from("<BBIii", paid, len(finance) + index * 14)
              == (code, profile, minutes, delta, balance), f"Falsche Vertragsbuchung {index + 1}")
    check(struct.unpack_from("<i", paid)[0] == balance, "Falscher Saldo im Finanzkopf")
    check(len(logged) == len(history) + 12 and logged.startswith(history)
          and struct.unpack_from("<BBIhhbB", logged, len(history)) == (1, profile, minutes, -1, -1, 0, 0),
          "Abweichender Logbucheintrag zur Einstellung")

    def hashes(first, second):
        return hashlib.sha256(first).hexdigest() + "/" + hashlib.sha256(second).hexdigest()

    return dict(buchungen=len(payments), finanzdatei=hashes(finance, paid), logbuchdatei=hashes(history, logged))


def quicksave(profile):
    found = [p for p in profile.rglob("*") if p.name.lower() == "quicksave.sav"]
    check(found == [profile / SLOT], "Kein eindeutiger Schnellspielstand im erwarteten Verzeichnis")
    path = found[0]
    check(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(profile)
          and path.stat().st_size > 0, "Ungültiger Schnellspielstand")
    with path.open("rb") as stream:
        return path, hashlib.file_digest(stream, "sha256").hexdigest()


def menu_digest(capture):
    previous = None
    for _ in range(5):
        image = capture()
        check(len(image) == MENU_BYTES, "Unerwartete Größe des Menübildes")
        if image == previous:
            check(image != image[:3] * (MENU_BYTES // 3), "Einfarbiges Menübild")
            return hashlib.sha256(image).hexdigest()
        previous = image
    raise RuntimeError("Kein stabiles Menübild nach fünf Aufnahmen")


def panel_crop(image, box):
    x, y, width, height = box
    check(len(image) == MENU_BYTES and 0 <= x < x+width <= 1280 and 0 <= y < y+height <= 720,
          "Bildausschnitt liegt außerhalb des Bildes")
    return b"".join(image[(row*1280+x)*3:(row*1280+x+width)*3] for row in range(y, y+height))


def ledger_crop(capture, box=(440, 221, 480, 24), *, visible=True):
    stride = box[2] * 3
    previous = None
    for _ in range(5):
        row = panel_crop(capture(), box)
        if row == previous:
            lines = [row[y*stride:(y+1)*stride] for y in range(box[3])]
            check(not visible or (len(set(lines)) > 4 and len(set(row[::3])) > 1), "Keine sichtbare Laptopzeile")
            return hashlib.sha256(row).hexdigest()
        previous = row
    raise RuntimeError("Instabile Laptopzeile")


def mail_panel(image, anchor_x, anchor_y):
    """Erkenne den zweifarbigen Rahmen am oberen Rand des Postsymbols."""
    check(len(image) == MENU_BYTES and 0 <= anchor_x < 1280 and 10 <= anchor_y < 720, "Ungültiger Postanker")

    def color(x, y):
        p = (y*1280+x)*3
        return ((image[p] & 248) << 8) | ((image[p+1] & 252) << 3) | (image[p+2] >> 3)

    light, dark = 0xe62b, 0x41c1
    row = anchor_y-2
    matches = []
    for left in range(1271):
        if color(left, row) != light or color(left, row+1) == dark or color(left+1, row+1) != dark:
            continue
        right = left+1
        while right < 1280 and color(right, row) == light:
            right += 1
        if right >= 1280 or right-left < 9 or not (left == anchor_x+10 or right == 1275):
            continue
        if any(color(x, row+1) != dark for x in range(left+1, right+1)):
            continue
        for top in range(row-8, -1, -1):
            if color(left+1, top) != light:
                continue
            if (all(color(x, top) == light for x in range(left, right))
                    and all(color(left, y) == light and color(right-1, y) == light for y in range(top, row+1))
                    and all(color(right, y) == dark for y in range(top+1, row+2))
                    and all(color(left+1, y) == dark for y in range(top+1, row))
                    and all(color(x, top+1) == dark for x in range(left+1, right-1))):
                matches.append((left, top, right-left+1, anchor_y-top))
    return matches[0] if len(matches) == 1 else None


class Campaign:
    def __init__(self, process, window, events, env):
        self.proc, self.window, self.fd, self.env = process, window, events, env
        self.mail = "JA2_TEST_MAIL" in env
        self.probe_panel = "JA2_TEST_MAIL_HELP" in env
        self.mail_panel = None
        self.subject_rows = []
        self.pending = b""
        self.trace = []
        self.contract = None
        self.contract_checks = 0

    def key(self, key):
        deadline = time.monotonic() + 15
        while True:
            check(self.proc.poll() is None, f"Spiel vor {key} beendet")
            result = sp.run([self.window, str(self.proc.pid), key], env=self.env, timeout=4)
            if result.returncode == 0:
                return
            check(key == "focus" and result.returncode in (1, 2) and time.monotonic() < deadline,
                  f"Fensteraktion {key} fehlgeschlagen, Status {result.returncode}")
            time.sleep(.025)

    def next(self, timeout=30):
        while b"\n" not in self.pending:
            check(select.select([self.fd], [], [], timeout)[0],
                  f"Kein Zustandswechsel innerhalb von {timeout} s")
            data = os.read(self.fd, 8192)
            check(data, f"Messkanal vorzeitig geschlossen, Spielstatus {self.proc.poll()}")
            self.pending += data
        line, self.pending = self.pending.split(b"\n", 1)
        received = time.monotonic_ns()
        label, *values = line.decode("ascii").split()
        fields = FIELDS + MAIL_FIELDS if self.mail else FIELDS
        event = dict(zip(fields, map(int, values), strict=True), name=label, received_ns=received)
        self.trace.append(event)
        print(line.decode(), flush=True)
        return event

    def expect(self, *labels, timeout=30, **expected):
        event = self.next(timeout=timeout)
        check(event["name"] in labels and all(event[k] == v for k, v in expected.items()),
              f"Erwartet {labels} mit {expected}, erhalten {event}")
        return event

    def ready(self, scene):
        first = self.expect(scene + "_ready", scene + "_help")
        if first["name"].endswith("_help"):
            self.key("Escape")
            self.expect(scene + "_ready", help=0)

    def shortcut(self, key, label, **fields):
        try:
            self.key("Alt+" + key)
            self.expect(label, **fields)
        finally:
            if self.proc.poll() is None:
                self.key("AltUp")

    def toggle(self, key, flags, *, militia=0, items=0, display=0):
        self.key(key)
        self.expect("flags", town=flags[0], mine=flags[1], team=flags[2], militia=militia,
                    items=items, display=display, help=0)

    def capture_laptop(self):
        return sp.check_output([self.window, str(self.proc.pid), "menu-frame"], env=self.env, timeout=4)

    def hover_mail(self, mail):
        capture = self.capture_laptop
        before = capture()
        self.key(f"move-{mail['slot']}-{mail['rc']}")
        shown = self.expect("mail_hint", help=0)
        box = None
        for _ in range(5):
            image = capture()
            box = mail_panel(image, shown["slot"], shown["rc"])
            if box:
                break
        check(box is not None, "Kein eindeutiger sichtbarer Rahmen am Postsymbol")
        old, drawn = panel_crop(before, box), panel_crop(image, box)
        check(drawn != old, "Unveränderte Hilfefläche")
        self.key("move-4-4")
        hidden = self.expect("mail_hint_hidden", help=0)
        check(hidden["presents"] > shown["presents"], "Kein Bild nach Verlassen des Postsymbols")
        for _ in range(5):
            if panel_crop(capture(), box) == old:
                break
        else:
            raise RuntimeError("Hintergrund nach der Posthilfe verändert")
        self.mail_panel = dict(rechteck=box, bytes=len(drawn), bild=hashlib.sha256(drawn).hexdigest(),
                               hintergrund=hashlib.sha256(old).hexdigest())
        self.wheel_pair()

    def wheel_pair(self):
        for action, code, delta in (("wheel-up", 0x800, 1), ("wheel-down", 0x1000, -1)):
            self.key(action)
            self.expect("wheel", slot=code, rc=delta, help=0)

    def flower_gallery(self):
        def click(name, **fields):
            point = self.expect("flower_" + name, help=0, **fields)
            x, y = point["slot"], point["rc"]
            check(0 <= x < 1280 and 0 <= y < 720, "Klickziel außerhalb der Anzeige")
            self.key(f"click-{x}-{y}")
            return point["presents"]

        frame = -1
        for name in ("browser", "link", "open"):
            current = click(name)
            check(current > frame, "Kein Bildwechsel beim Öffnen der Blumengalerie")
            frame = current

        self.flower_images = []
        for start in (0, 3, 6, 9, 6):
            count = min(3, 10 - start)
            page = self.expect("flower_page", slot=start, rc=count, help=0)
            check(page["presents"] > frame, "Kein Bildwechsel beim Blättern")
            frame = page["presents"]
            self.key("move-4-4")
            for i in range(count):
                pos = self.expect("flower_image", presents=frame, help=0)
                x, y = pos["slot"], pos["rc"]
                check(0 <= x <= 1220 and 0 <= y <= 650, "Blumenbild außerhalb der Anzeige")
                if self.flower_images:
                    origin = self.flower_images[0]
                    check((x, y) == (origin[0], origin[1] + 112 * i), "Falsches Galerieraster")
                box = (x, y, 60, 70)
                self.flower_images.append([*box, ledger_crop(self.capture_laptop, box)])
            if len(self.flower_images) < 13:
                click("turn", presents=frame)

    def imp_page(self):
        for name in ("imp_browser", "imp_link"):
            point = self.expect(name, help=0)
            self.key(f"click-{point['slot']}-{point['rc']}")
        self.expect("imp_home", slot=0, rc=1, help=0)
        for i, char in enumerate("xep624", 1):
            self.key(char)
            self.expect("imp_typed", slot=i, help=0)
        self.key("Return")
        page = self.expect("imp_ready", slot=15, help=0)
        check(page["rc"] >= 4, "Weniger als vier gezeichnete I.M.P.-Beschriftungen")
        self.key("move-4-4")
        labels = []
        for _ in range(4):
            pos = self.expect("imp_label", help=0)
            box = (pos["slot"], pos["rc"], 95, 18)
            check(0 <= box[0] <= 1280 - 95 and 0 <= box[1] <= 720 - 18, "I.M.P.-Text außerhalb der Anzeige")
            labels.append([*box, ledger_crop(self.capture_laptop, box)])
        self.imp_labels = labels

    def open_mail(self):
        self.key("l")
        self.expect("laptop")
        self.ready("laptop")
        mail = self.expect("inbox", help=0)
        first_panel = self.probe_panel and self.mail_panel is None
        if first_panel:
            self.hover_mail(mail)
        self.key(f"click-{mail['slot']}-{mail['rc']}")
        self.expect("mail_click", help=0)
        opened = self.expect("mail_open", help=0)
        check(opened["presents"] > mail["presents"], "Kein neues Bild für die Nachricht")
        if first_panel:
            text = self.expect("letter_text", help=0)
            bounds = self.expect("letter_bounds", help=0)
            check(text["slot"] > 1 and bounds["slot"] >= 0 and bounds["rc"] > 0,
                  "Nachrichtentext oder Höhe fehlt")
        button = self.expect("mail_button", help=0)
        self.key(f"click-{button['slot']}-{button['rc']}")
        closed = self.expect("mail_closed", help=0)
        check(closed["presents"] > opened["presents"], "Nachricht noch nicht geschlossen")
        if first_panel:
            for direction in (1, 0):
                target = self.expect("subject_button", help=0)
                self.key(f"click-{target['slot']}-{target['rc']}")
                order = self.expect("subject_order", rc=direction, help=0)
                check(order["presents"] > target["presents"], "Keine neue Ansicht nach Betreffsortierung")
                self.subject_rows.append(ledger_crop(self.capture_laptop, (444, 214, 480, 95)))
            check(self.subject_rows[0] != self.subject_rows[1], "Unveränderte Zeilen nach Betreffsortierung")
            if self.env.get("JA2_TEST_FLOWER_GALLERY"):
                self.flower_gallery()
            if self.env.get("JA2_TEST_IMP_PAGE"):
                self.imp_page()
            if self.env.get("JA2_TEST_MAIL_DELETE"):
                for action, state in (("cancel_delete", "mail_cancelled"), ("confirm_delete", "mail_removed")):
                    row = self.expect("delete_row", help=0)
                    self.key(f"right-{row['slot']}-{row['rc']}")
                    button = self.expect(action, help=0)
                    self.key(f"click-{button['slot']}-{button['rc']}")
                    done = self.expect(state, slot=4, help=0)
                    check(done["presents"] > button["presents"], "Löschdialog ohne Bildwechsel")
        self.leave_laptop()

    def leave_laptop(self):
        for _ in range(5):
            self.key("Escape")
            self.expect("laptop_escape")
            if self.expect("leave", "dismissed")["name"] == "leave":
                break
        else:
            raise RuntimeError("Laptop hat keinen Kartenwechsel eingeleitet")
        self.expect("map")
        self.ready("map")

    def empty_messages(self):
        if "JA2_TEST_CONTRACT_SAVE" in self.env:
            self.expect("empty_messages", slot=256, rc=1)

    def contract_frame(self):
        if "JA2_TEST_CONTRACT_SAVE" not in self.env:
            return
        member = self.expect("contract_member")
        self.expect("contract_term", slot=1, rc=7)
        changed = "JA2_TEST_ARRIVAL_DELAY" in self.env
        sign = self.expect("contract_sign", slot=1500, rc=25259 if changed else 21600)
        due = self.expect("contract_due", slot=1890)
        trip = self.expect("contract_trip", rc=115200 if changed else 111600)
        count = self.expect("group_ids", rc=1)["slot"]
        check(0 < count <= 255, "Ungültige Anzahl strategischer Gruppen")
        ids = b"".join(self.expect("group_order", slot=i)["rc"].to_bytes(3, "little")
                       for i in range(0, count, 3))[:count]
        check(0 not in ids and len(set(ids)) == count, "Doppelte oder reservierte Gruppenkennung")
        check(0 <= member["slot"] < 255 and trip["slot"] >= 0 and trip["rc"] > 0
              and trip["rc"] % 60 == 0 and 0 < due["slot"] < due["rc"]
              and due["rc"] == 8 * 1440 + due["slot"] % 1440 // 60 * 60,
              "Ungültiger Ankunftstermin oder falsche Vertragsfrist")
        finance, history = read_books(self.env)
        check(len(finance) >= 18 and len(history) >= 12 and history[-12:-10] == bytes((1, member["slot"]))
              and struct.unpack_from("<i", finance)[0] == member["rc"],
              "Gebuchte Einstellung stimmt nicht mit Team und Konto überein")
        state = dict(gruppen=count, gruppenfolge=hashlib.sha256(ids).hexdigest(),
                     profil=member["slot"], saldo=member["rc"], teamplatz=trip["slot"],
                     ankunft=due["slot"], termin=trip["rc"] // 60, frist=due["rc"],
                     freigabe=sign["slot"], verzoegerung=sign["rc"],
                     finanzdatei=hashlib.sha256(finance).hexdigest(),
                     logbuchdatei=hashlib.sha256(history).hexdigest())
        if self.contract is None:
            self.contract = state
        check(state == self.contract, "Vertrag, Gruppenfolge, Ankunft oder Buchdatei nach Laden verändert")
        self.contract_checks += 1

    def cycle(self, profile, key, flags, changes):
        self.toggle(key, flags)
        state = dict(town=flags[0], mine=flags[1], team=flags[2], help=0)
        self.shortcut("s", "save_before", slot=0, **state)
        self.contract_frame()
        self.expect("save_return", slot=0, rc=1, **state)
        saved = quicksave(profile)
        if self.mail and flags == FIRST:
            self.open_mail()
        for action, alternative in changes:
            self.toggle(action, alternative)
        self.shortcut("l", "quick_load", rc=1)
        self.expect("load_before", slot=0, town=alternative[0], mine=alternative[1], team=alternative[2])
        self.empty_messages()
        self.expect("load_return", slot=0, rc=1, **state)
        fade = self.expect("load_fade", rc=1, **state)
        self.expect("flags", **state)
        after = self.expect("post_load", **state)
        self.contract_frame()
        check(after["loop"] > fade["loop"], "Kein vollständiger Kartenframe nach dem Lade-Fade")
        check(quicksave(profile) == saved, "Spielstand beim Laden verändert")
        return saved

    def late_load_failure(self, profile):
        self.shortcut("s", "save_before", slot=0, town=DEFAULT[0], mine=DEFAULT[1], team=DEFAULT[2])
        self.expect("save_return", slot=0, rc=1, town=DEFAULT[0], mine=DEFAULT[1], team=DEFAULT[2])
        saved = quicksave(profile)
        size = saved[0].stat().st_size
        self.toggle("w", FIRST)
        self.shortcut("l", "quick_load", rc=1)
        self.expect("load_before", slot=0, town=FIRST[0], mine=FIRST[1], team=FIRST[2])
        self.expect("load_return", slot=0, rc=0, town=FIRST[0], mine=FIRST[1], team=FIRST[2])
        dialog = self.expect("late_load_dialog", town=FIRST[0], mine=FIRST[1], team=FIRST[2])
        self.key("w")
        self.expect("late_dialog_input", screen=dialog["screen"], town=FIRST[0], mine=FIRST[1], team=FIRST[2])
        self.key("Return")
        resumed = self.expect("late_load_resumed", town=FIRST[0], mine=FIRST[1], team=FIRST[2])
        self.key("w")
        self.expect("late_game_input", screen=resumed["screen"], town=FIRST[0], mine=FIRST[1], team=FIRST[2])
        self.expect("flags", town=DEFAULT[0], mine=DEFAULT[1], team=DEFAULT[2])
        self.shortcut("l", "quick_load", rc=1)
        self.expect("load_before", slot=0, screen=resumed["screen"])
        self.expect("load_return", slot=0, rc=1, town=DEFAULT[0], mine=DEFAULT[1], team=DEFAULT[2])
        fade = self.expect("load_fade", rc=1, town=DEFAULT[0], mine=DEFAULT[1], team=DEFAULT[2])
        result = self.expect("post_load", town=DEFAULT[0], mine=DEFAULT[1], team=DEFAULT[2])
        check(result["loop"] > fade["loop"], "Kein vollständiger Kartenframe nach dem zweiten Laden")
        current = quicksave(profile)
        check(current == saved, "Spielstand beim späten Ladefehler verändert")
        self.late_load = dict(bytes=size, sha256=saved[1], unveraendert=current == saved,
                              dialog=dialog["screen"], resumed=resumed["screen"])

    def late_reader_failure(self, profile):
        self.late_load_failure(profile)

    def late_team_failure(self, profile):
        self.late_load_failure(profile)

    def late_clock_failure(self, profile):
        self.shortcut("s", "save_before", slot=0, town=DEFAULT[0], mine=DEFAULT[1], team=DEFAULT[2])
        self.expect("save_return", slot=0, rc=1, town=DEFAULT[0], mine=DEFAULT[1], team=DEFAULT[2])
        saved = quicksave(profile)
        size = saved[0].stat().st_size
        self.toggle("w", FIRST)
        self.shortcut("l", "quick_load", rc=1)
        self.expect("load_before", slot=0, town=FIRST[0], mine=FIRST[1], team=FIRST[2])
        self.expect("load_return", slot=0, rc=0, town=FIRST[0], mine=FIRST[1], team=FIRST[2])
        dialog = self.expect("late_load_dialog", town=FIRST[0], mine=FIRST[1], team=FIRST[2])
        self.key("w")
        self.expect("late_dialog_input", screen=dialog["screen"], town=FIRST[0], mine=FIRST[1], team=FIRST[2])
        self.key("Return")
        menu = self.expect("late_main_menu", town=FIRST[0], mine=FIRST[1], team=FIRST[2])
        current = quicksave(profile)
        check(current == saved, "Spielstand beim Uhrlesefehler verändert")
        self.late_load = dict(bytes=size, sha256=saved[1], unveraendert=current == saved,
                              dialog=dialog["screen"], menu=menu["screen"])

    def cold(self, profile, sector=False, slot_arrow=False):
        saved = quicksave(profile)
        self.key(self.menu_action or "c")
        load = self.expect("load_screen")
        if slot_arrow:
            check(load["slot"] == -1, "Unerwartete Vorauswahl vor Pfeil ab")
            self.key("Right")
            following = self.expect("save_page", slot=1, rc=19)
            self.key("Left")
            first = self.expect("save_page", slot=0, rc=0)
            check(load["loop"] < following["loop"] < first["loop"], "Seitenwechsel ohne Bildwechsel")
            self.key("2")  # The first timed slot is empty; it must not be selected.
            empty = self.expect("slot_after_two", slot=-1, screen=load["screen"])
            self.key("Down")
        elif load["slot"] != 0:
            self.key("1")
        selected = self.expect("slot_selected", slot=0)
        if slot_arrow:
            check(selected["loop"] > empty["loop"] >= load["loop"], "Pfeil ab ohne spätere Auswahl")
        self.key("Return")
        self.expect("load_before", slot=0, screen=load["screen"])
        if sector:
            self.sector_after_load(cold=True)
            check(quicksave(profile) == saved, "Kaltladen hat den A9-Spielstand verändert")
            return
        state = dict(town=SECOND[0], mine=SECOND[1], team=SECOND[2], help=0)
        self.empty_messages()
        self.expect("load_return", slot=0, rc=1, **state)
        self.expect("map", **state)
        fade = self.expect("load_fade", rc=1, **state)
        self.ready("map")
        self.expect("flags", **state)
        result = self.expect("post_load", **state)
        self.contract_frame()
        check(result["loop"] > fade["loop"], "Fehlende Kartenaktualisierung nach Kaltladen")
        check(quicksave(profile) == saved, "Kaltladen hat den importierten Stand verändert")

    def original_menu(self, expected):
        self.key("focus")
        end = time.monotonic() + 45
        previous = None
        while time.monotonic() < end:
            check(self.proc.poll() is None, "Originalprogramm vor dem Hauptmenü beendet")
            capture = sp.check_output([self.window, str(self.proc.pid), "menu-frame"],
                                      env=self.env, timeout=4)
            check(len(capture) == MENU_BYTES, "Unerwartete Größe des Menübildes")
            current = hashlib.sha256(capture).hexdigest()
            if current == previous == expected:
                self.menu_sha256 = current
                self.key("close")
                check(self.proc.wait(timeout=20) == 0, "Fehler beim Beenden des Originalprogramms")
                return
            previous = current
            time.sleep(.15)
        raise RuntimeError(f"Referenzmenü nicht erreicht, letzter Bildhash {previous}")

    def play(self, profile, args):
        self.expect("start")
        self.key("focus")
        if args.intro:
            self.expect("intro", slot=2)
            if not args.intro_end:
                self.key("Escape")
        menu = self.expect("menu", timeout=60 if args.intro_end else 30)
        self.menu_action = None
        if args.menu_click:
            x, y = menu["slot"], menu["rc"]
            check(0 < x < 1280 and 0 < y < 720, "Ungültige Koordinaten im Hauptmenü")
            self.menu_action = f"click-{x}-{y}"
        self.expect("menu_start")
        self.expect("menu_end")
        self.menu_sha256 = menu_digest(lambda: sp.check_output(
            [self.window, str(self.proc.pid), "menu-frame"], env=self.env, timeout=4))
        if args.seed:
            self.cold(profile, args.sector_save, args.slot_arrow)
        else:
            self.new_game(profile, args)
        self.key("close")
        self.expect("end", rc=0, failed=0)
        check(self.proc.wait(timeout=20) == 0, "Fehler beim Beenden des Spiels")
        check(not self.pending and not os.read(self.fd, 1), "Weitere Ereignisse nach Spielende")

    def ledger(self, hire=False, team=False):
        def click(label):
            pos = self.expect(label)
            x, y = pos["slot"], pos["rc"]
            check(0 <= x < 1280 and 0 <= y < 720, "Schaltfläche außerhalb des Laptops")
            self.key(f"click-{x}-{y}")

        capture = self.capture_laptop

        self.key("Escape")
        self.expect("laptop_escape")
        self.expect("dismissed")
        click("history_button")
        self.expect("history_page", slot=1, rc=0)
        self.expect("history_record")
        self.expect("ledger_date")
        self.expect("history_sector")
        self.expect("history_level")
        history = ledger_crop(capture)
        click("finance_button")
        click("ledger_next")
        self.expect("finance_page", slot=1, rc=0)
        self.expect("finance_record")
        self.expect("ledger_date")
        self.expect("finance_amount")
        finance = ledger_crop(capture)
        check(history != finance, "Identische Bildausschnitte von Logbuch und Finanzbuch")
        click("dossier_button")
        self.expect("dossier_new", slot=0, rc=0)
        box = (561, 212, 345, 164)
        before = ledger_crop(capture, box, visible=False)
        click("dossier_row")
        self.expect("dossier_open", slot=0, rc=1)
        self.expect("dossier_format", slot=0, rc=255)
        dossier = ledger_crop(capture, box)
        check(before != dossier, "Dokumentenansicht blieb unverändert")
        click("dossier_next")
        self.expect("dossier_second", slot=1, rc=1)
        next_page = ledger_crop(capture, box)
        check(next_page not in (before, dossier), "Keine zweite Dokumentenseite")
        click("dossier_previous")
        self.expect("dossier_first", slot=0, rc=1)
        check(ledger_crop(capture, box) == dossier, "Erste Dokumentenseite nicht wiederhergestellt")
        mod = {}
        if self.env.get("JA2_TEST_DOCUMENT_MOD"):
            self.expect("mod_new", slot=101, rc=0)
            title_box = (446, 219, 94, 13)
            mod["titel"] = ledger_crop(capture, title_box)
            click("mod_row")
            self.expect("mod_open", slot=1, rc=5)
            self.expect("mod_draw", slot=27, rc=257)
            mod["auswahl"] = ledger_crop(capture, title_box)
            check(mod["titel"] != mod["auswahl"], "Markierung der zweiten Dokumentenzeile fehlt")
            mod["zusatzdokument"] = ledger_crop(capture, box)
            check(mod["zusatzdokument"] not in (before, dossier, next_page), "Zusatzdokument fehlt")
        click("leave_files")
        click("return_files")
        self.expect("dossier_reload", slot=0, rc=1)
        if mod:
            self.expect("mod_reload", slot=101, rc=1)
        self.key("Tab")
        self.expect("tab_history", slot=3, rc=1)
        self.key("Ctrl+Tab")
        self.expect("tab_files", slot=4, rc=1)
        click("minimize_files")
        self.expect("restored_history", slot=3, rc=0)
        check(ledger_crop(capture) == history, "Logbuchzeile nach dem Minimieren verändert")
        click("browser_button")
        self.expect("first_bookmark", slot=0, rc=0)
        click("open_bookmark")
        self.expect("browser_ready", slot=11, rc=1)
        logo = ledger_crop(capture, (580, 169, 203, 51))

        def digest(label):
            row = self.expect(label)
            return f"{row['slot'] & 0xffffffff:08x}{row['rc'] & 0xffffffff:08x}"

        def roster(field, direction, mode, order, label):
            self.key("m")
            click(field)
            click(direction)
            self.expect("order_set", slot=mode, rc=order)
            self.key("q")
            source = digest("roster_input")
            count = self.expect(label, rc=1)["slot"]
            check(2 <= count <= 255, "Ungültige Mitgliederzahl")
            return f"{count}/{source}/{digest('roster_digest')}"

        prices = roster("choose_price", "choose_ascending", 0, 13, "prices_done")
        names = roster("choose_name", "choose_descending", 12, 14, "names_done")
        check(prices.split("/")[0] == names.split("/")[0] and prices.split("/")[2] != names.split("/")[2],
              "Inkonsistente Mitgliederzahl oder unveränderte Sortierung")
        def portrait():
            pos = self.expect("portrait_origin")
            return ledger_crop(capture, (pos["slot"], pos["rc"], 52, 48))

        self.key("m")
        total = self.expect("sort_ready", slot=14)["rc"]
        check(total > 41 and str(total) == names.split("/")[0], "Zweite Porträtseite fehlt")
        self.key("m")
        first = portrait()
        click("next_page")
        self.expect("portraits", slot=13, rc=40)
        self.key("a")
        self.expect("portraits", slot=13, rc=0)
        self.key("d")
        second = portrait()
        check(first != second, "Porträt nach dem Seitenwechsel unverändert")
        click("open_member")
        self.expect("member", slot=12, rc=40)
        click("next_member")
        self.expect("member", slot=12, rc=41)
        click("previous_member")
        self.expect("member", slot=12, rc=40)
        self.key("d")
        self.expect("member", slot=12, rc=41)
        self.key("a")
        self.expect("member", slot=12, rc=40)
        self.key("e")
        self.expect("contact", slot=3, rc=40)
        click("ask_contract")
        self.expect("contact", slot=4, rc=40)
        self.expect("duration", slot=1, rc=1)
        for term in (0, 2, 1):
            click("choose_term")
            self.expect("duration", slot=term, rc=1)
        def authorize(days):
            original = read_books(self.env)
            click("authorize")
            purchase = self.expect("booked")
            charge = self.expect("deposit")
            account = self.expect("account")
            check(account["slot"] - purchase["rc"] == account["rc"], "Vertragsbetrag und Saldo weichen ab")
            self.expect("hired", slot=days, rc=1)
            booking = verify_booking(original, read_books(self.env), purchase["slot"], purchase["rc"],
                                     charge["slot"], charge["rc"], account["slot"])
            self.contract_frame()
            if self.contract:
                check(self.contract["profil"] == purchase["slot"] and self.contract["saldo"] == account["rc"]
                      and self.contract["termin"] > charge["slot"]
                      and self.contract["finanzdatei"] == booking["finanzdatei"].split("/")[1]
                      and self.contract["logbuchdatei"] == booking["logbuchdatei"].split("/")[1],
                      "Die Buchung gehört nicht zum neuen Teammitglied")
            click("accept_receipt")
            if days == 7:
                self.expect("arrival", slot=1, rc=1)
                self.key("Return")
            else:
                self.expect("arrival_suppressed", slot=1, rc=1)
            return booking, purchase["slot"], account["rc"]

        booking = {}
        if hire:
            booking, weekly, balance = authorize(7)
            if team:
                self.key("d")
                self.expect("member", slot=12, rc=41)
                self.key("e")
                self.expect("contact", slot=3, rc=41)
                click("ask_contract")
                self.expect("contact", slot=4, rc=41)
                self.expect("duration", slot=1, rc=1)
                click("choose_term")
                self.expect("duration", slot=0, rc=1)
                daily_booking, daily, remaining = authorize(1)
                check(daily != weekly and 0 <= remaining < balance, "Tagesvertrag ohne zweites Teammitglied")
                self.profiles = weekly, daily
                booking["zweiter_vertrag"] = daily_booking
        else:
            self.key("q")
        self.expect("contact", slot=0, rc=41 if team else 40)
        for mode in (13, 14, 11):
            self.key("q")
            self.expect("aim_back", slot=mode)
        self.ledger_rows = dict(logbuch=history, finanzbuch=finance, vorher=before, dokument=dossier,
                                dokument_2=next_page, **mod,
                                browser=logo, preise=prices, namen=names, seite_1=first, seite_2=second, **booking)

    def team_sort(self):
        identities = {}
        for method, reverse in ((1, 1), (1, 0), (2, 0), (3, 0), (4, 0), (5, 0), (5, 1), (5, 0), (6, 0), (0, 0)):
            if method == 6:
                self.shortcut("F1", "team_sort", slot=6, rc=0)
            else:
                self.key(f"F{method + 1}")
                self.expect("team_sort", slot=method, rc=reverse, help=0)
            order = self.expect("team_order")
            ids = self.expect("team_ids")
            profiles = order["slot"], order["rc"]
            slots = ids["slot"], ids["rc"]
            check(set(profiles) == set(self.profiles) and slots[0] != slots[1], "Falsche Teambesetzung")
            for profile, slot in zip(profiles, slots):
                check(identities.setdefault(profile, slot) == slot, "Team-ID verändert")
            if method == 5:
                expected = self.profiles if reverse else self.profiles[::-1]
                check(profiles == expected, "Wochen- und Tagesvertrag falsch sortiert")
            if method == 6:
                check(slots[0] < slots[1], "Sortierung nach Team-ID falsch")

        return profiles

    def team_navigation(self, profiles):
        initial = self.expect("nav_row")
        row = initial["slot"]
        check(row in (0, 1) and profiles[row] == initial["rc"], "Ungültige erste Teamzeile")
        self.expect("nav_mark", slot=1-row, rc=row)
        steps = [("Prior", 0)] if row else []
        steps.extend([("Next", 1), ("Prior", 0), ("Right", 1), ("Left", 0), ("Left", 1), ("Right", 0)])
        for key, target in steps:
            self.key(key)
            self.expect("nav_row", slot=target, rc=profiles[target])
            self.expect("nav_mark", slot=1-target, rc=target)

    def team_panel(self, profiles):
        def target(event, button):
            pos = self.expect(event)
            x, y = pos["slot"], pos["rc"]
            check(0 <= x < 1280 and 0 <= y < 720, "Teamzeile außerhalb der Karte")
            return f"{button}-{x}-{y}"

        name = target("panel_name", "click")
        job = target("panel_job", "right")
        self.team_navigation(profiles)
        for key, action, first, second in (
                ("Ctrl", name, 1, 1), ("Ctrl", name, 1, 0), ("Shift", name, 1, 1),
                ("Ctrl", job, 0, 0), ("Shift", job, 1, 1), ("Ctrl", name, 1, 0)):
            try:
                self.key(key + "Down")
                self.key(action)
                self.expect("panel_mark", slot=first, rc=second)
            finally:
                if self.proc.poll() is None:
                    self.key(key + "Up")
        self.expect("panel_arrows", slot=(1 << 1) | (1 << 6) | (1 << 3) | 1, rc=0)

    def messages(self):
        self.message_rows = []
        self.expect("msg_route", slot=1, rc=-1)
        self.expect("msg_route", slot=1, rc=208)
        self.expect("msg_flow", slot=3, rc=260)
        self.expect("msg_ready", slot=9, rc=255)
        start = self.expect("msg_start")
        base = start["slot"]
        check(0 <= base <= 255 and start["rc"] == (base + 246) % 256, "Falsches Ende des Meldungsrings")
        up = self.expect("msg_up")
        down = self.expect("msg_down")
        track = self.expect("msg_track")

        def state(index):
            self.expect("msg_state", slot=index, rc=48*index//246)
            flags = 4 + int(index != 0) + 2*int(index != 246)
            self.expect("msg_ring", slot=(base + index) % 256, rc=flags)
            self.message_rows.append(ledger_crop(self.capture_laptop, (20, 617, 40, 90)))

        state(246)
        for action, pos, dy, expected in (("click", up, 0, 245), ("right", up, 0, 236),
                                          ("click", down, 0, 237), ("right", down, 0, 246),
                                          ("click", track, 2, 0), ("click", track, 29, 123),
                                          ("click", track, 56, 246)):
            x, y = pos["slot"], pos["rc"] + dy
            check(0 <= x < 1280 and 0 <= y < 720, "Meldungsleiste außerhalb der Karte")
            self.key(f"{action}-{x}-{y}")
            state(expected)
        rows = self.message_rows
        check(rows[0] == rows[4] == rows[7] and len(set(rows)) == 6,
              "Kartenmeldungen ändern sich nicht oder kehren nicht zum selben Bild zurück")

    def first_sector(self, button=False):
        self.expect("sector_ready", slot=0, rc=90000)
        if button:
            pos = self.expect("sector_button")
            x, y = pos["slot"], pos["rc"]
            check(0 <= x < 1280 and 0 <= y < 720, "Zeittext außerhalb der Karte")
            self.key(f"click-{x}-{y}")
        else:
            self.key("space")
        self.expect("sector_notice", slot=0, rc=1)
        self.expect("sector_start", slot=2, rc=300)
        self.expect("sector_loaded", slot=901, rc=111600)
        self.expect("sector_contract", slot=1860, rc=11940)
        self.expect("sector_frame", slot=901, rc=1)
        self.expect("sector_squad", slot=0, rc=1, screen=5)
        self.expect("sector_stable", slot=901, rc=1, screen=5)

    def sector_after_load(self, cold=False):
        self.expect("sector_load_table", slot=1, rc=1)
        self.expect("load_return", slot=0, rc=1)
        if cold:
            first = self.expect("load_fade", "sector_frame", rc=1)
            if first["name"] == "load_fade":
                fade = first
                self.expect("sector_frame", slot=901, rc=1, screen=5)
            else:
                check(first["slot"] == 901 and first["screen"] == 5, "Taktisches Bild von A9 fehlt")
                fade = self.expect("load_fade", rc=1)
        else:
            fade = self.expect("load_fade", rc=1)
        self.expect("sector_squad", slot=0, rc=1, screen=5)
        result = self.expect("post_load", slot=901, rc=1, screen=5)
        check(result["loop"] > fade["loop"], "Kein Sektorbild nach dem Lade-Fade")

    def sector_scroll(self):
        start = self.expect("sector_scroll_from", screen=5)
        self.key("RightDown")
        try:
            strip = self.expect("sector_scroll_strip", screen=5)
            check(0 < strip["slot"] < 1280 and 0 < strip["rc"] <= 720, "Ungültiger A9-Scrollstreifen")
            digest = self.expect("sector_scroll_hash", screen=5)
            check(digest["slot"] or digest["rc"], "Fehlender Hash des A9-Scrollstreifens")
            moved = self.expect("sector_scroll", screen=5)
            check(moved["slot"] > start["slot"] and moved["rc"] < start["rc"] and
                  moved["presents"] == digest["presents"] == strip["presents"] > start["presents"],
                  "Die Weltansicht in A9 hat sich nicht nach rechts bewegt")
        finally:
            if self.proc.poll() is None:
                self.key("RightUp")
        idle = self.expect("sector_scroll_idle", slot=0, rc=1, screen=5)
        check(idle["presents"] > moved["presents"], "Kein ruhendes Bild nach dem Scrollen")

    def sector_save(self, profile):
        self.expect("sector_arrival", slot=901, rc=1)
        self.key("Escape")
        message = self.expect("sector_message", slot=2, screen=5)
        check(0 <= message["rc"] < 720, "Taktische Meldung außerhalb des ersten Sektors")
        self.expect("sector_control", slot=901, rc=1)
        if "JA2_TEST_SECTOR_SCROLL" in self.env:
            self.sector_scroll()
        self.shortcut("s", "save_before", slot=0, screen=5)
        self.expect("sector_save_table", slot=1, rc=1)
        self.expect("save_return", slot=0, rc=1)
        saved = quicksave(profile)
        self.shortcut("l", "quick_load", rc=1)
        self.expect("load_before", slot=0)
        self.sector_after_load()
        check(quicksave(profile) == saved, "A9-Spielstand beim Laden verändert")

    def world_clock(self, midnight=False, player_pause=False):
        start = self.expect("clock_start")["rc"]
        check(0 <= start < 2**31 - 1, "Ungültige Weltzeit")
        if midnight:
            check(start == 172799, "Startzeit aus privater INI vor Mitternacht fehlt")
        self.expect("clock_step", rc=start + 1)
        self.expect("clock_paused", rc=start + 1)
        if player_pause:
            self.key("Pause")
            self.expect("clock_mask", slot=1, rc=start + 1)
            self.expect("clock_frozen", slot=1, rc=start + 1)
            self.key("Pause")
            self.expect("clock_unmask", slot=0, rc=start + 1)

    def new_game(self, profile, args):
        self.key(self.menu_action or "n")
        if not self.menu_action:
            self.expect("new")
        self.expect("options")
        self.key("Return")
        self.expect("confirm")
        if args.intro:
            self.expect("intro", slot=0)
            self.key("Escape")
        self.expect("laptop")
        self.ready("laptop")
        if args.ledger:
            self.ledger(args.hire, args.team)
        self.leave_laptop()
        self.expect("flags", town=1, mine=0, team=1, help=0)
        self.expect("map_start")
        self.expect("map_end")
        if args.world_clock:
            self.world_clock(args.midnight, args.player_pause)
        if args.first_sector:
            self.first_sector(args.time_button)
            if args.sector_save:
                self.sector_save(profile)
                if args.export:
                    with quicksave(profile)[0].open("rb") as source, args.export.open("xb") as target:
                        shutil.copyfileobj(source, target)
                    with (profile / "sector-table.dat").open("rb") as source, args.export.with_suffix(".squad").open("xb") as target:
                        shutil.copyfileobj(source, target)
        if args.team:
            self.team_panel(self.team_sort())
        if args.messages:
            self.messages()
        if args.late_clock_failure:
            self.late_clock_failure(profile)
        elif args.late_team_failure or args.late_event_failure or args.late_laptop_failure or args.late_profile_failure:
            self.late_team_failure(profile)
        elif args.late_reader_failure:
            self.late_reader_failure(profile)
        elif args.late_load_failure:
            self.late_load_failure(profile)
        elif args.save:
            a = self.cycle(profile, "w", FIRST, [("w", DEFAULT)])
            if self.mail:
                self.open_mail()
            b = self.cycle(profile, "m", SECOND, [("w", DEFAULT)])
            if args.export:
                with b[0].open("rb") as source, args.export.open("xb") as target:
                    shutil.copyfileobj(source, target)
            self.toggle("w", DEFAULT)
            c = self.cycle(profile, "t", THIRD, [("w", (0, 0, 0)), ("t", FIRST)])
            check(a[0] == b[0] == c[0] and len({a[1], b[1], c[1]}) == 3,
                  "Drei Generationen im selben Slot erwartet")
            self.toggle("z", THIRD, militia=1)
            self.toggle("i", (0, 0, 0), items=1)
            self.toggle("i", (0, 0, 0))
            self.toggle("w", THIRD)
            for key, mode in (("a", 1), ("a", 2), ("a", 0), ("d", 3), ("d", 0),
                              ("r", 4), ("r", 0), ("q", 5), ("q", 0)):
                self.toggle(key, (0, 0, 0), display=mode)
            self.toggle("w", THIRD)
            for x, y, sector_x, sector_y in ((675, 272, 3, 7), (1105, 447, 13, 12)):
                self.key(f"move-{x}-{y}")
                self.expect("sector_hover", slot=sector_x, rc=sector_y, help=0)
            for method, reverse in ((1, 1), (1, 0), (2, 0), (3, 0), (4, 0), (5, 0)):
                self.key(f"F{method + 1}")
                self.expect("team_sort", slot=method, rc=reverse, help=0)
            self.shortcut("F1", "team_sort", slot=6, rc=0)
            self.key("F1")
            self.expect("team_sort", slot=0, rc=0, help=0)


def run(args, profile):
    config = stage(profile)
    if args.intro:
        intro_settings(profile, config)
    if args.bink_mod:
        bink_settings(profile, config, sound=args.bink_audio)
    if args.laptop_clip:
        clip_settings(profile, config)
    if args.ledger:
        roster_settings(profile, config, arrival_delay=args.arrival_delay, fixed_loading=args.fixed_loading,
                        loading_stretch=args.loading_stretch, hint_mod=args.hint_mod)
    if args.menu_layout:
        menu_settings(profile, config)
    if args.hint_mod:
        hint_settings(profile, config)
    if args.document_mod:
        document_source = document_settings(profile, config)
    if args.archive_mod:
        archive_settings(profile, config)
    if args.music_mod:
        music_settings(profile, config)
    if args.midnight:
        midnight_settings(profile, config)
    if args.seed:
        check(args.seed.is_file() and not args.seed.is_symlink(), "Kaltladedatei fehlt")
        (profile / SLOT).parent.mkdir()
        shutil.copyfile(args.seed, profile / SLOT)
        check(quicksave(profile)[1] == hashlib.sha256(args.seed.read_bytes()).hexdigest(),
              "Kopie des Schnellspielstands weicht ab")
    env = {k: os.environ[k] for k in ("PATH", "DISPLAY", "XAUTHORITY")}
    env.update(HOME=str(profile), SDL_VIDEODRIVER="x11", SDL_AUDIODRIVER="dummy", LC_ALL="C",
               LIBGL_ALWAYS_SOFTWARE="1", XDG_CACHE_HOME=str(profile / "Cache"),
               XDG_CONFIG_HOME=str(profile / "Config"), XDG_RUNTIME_DIR=str(profile / "Runtime"),
               TMPDIR=str(profile / "Temp"))
    options = ["--profile", profile, "--settings", profile, "--temp", profile / "Maps/Temp",
               "--assets", WORKSPACE / "assets"]
    if args.document_mod:
        options += ["--assets", document_source]
    sp.run([args.original, *options, "--check-profile"], cwd=profile, env=env, check=True, timeout=15)
    if args.loading is not None:
        env["JA2_TEST_LOADING"] = str(args.loading)
    if args.hint_mod:
        env["JA2_TEST_HINT"] = "1"
    if args.menu_click:
        env["JA2_TEST_MENU_CLICK"] = "load" if args.seed else "new"
    if args.xml_post is not None:
        env["JA2_TEST_XML_POST"] = str(args.xml_post)
    if args.team:
        env["JA2_TEST_TEAM"] = "1"
    if args.document_mod and not args.seed:
        env["JA2_TEST_DOCUMENT_MOD"] = "1"
    if args.messages:
        env["JA2_TEST_MESSAGES"] = "1"
    if args.late_load_failure or args.late_reader_failure or args.late_team_failure or args.late_clock_failure or args.late_event_failure or args.late_laptop_failure or args.late_profile_failure:
        env["JA2_TEST_LATE_LOAD_FAILURE"] = ("clock" if args.late_clock_failure else
                                               "event" if args.late_event_failure else
                                               "profile" if args.late_profile_failure else
                                               "laptop" if args.late_laptop_failure else
                                               "team" if args.late_team_failure else
                                               "reader" if args.late_reader_failure else "semantic")
        env["JA2_TEST_LATE_LOAD_FD"] = str(args.late_load_fd)
    if args.first_sector:
        env["JA2_TEST_FIRST_SECTOR"] = "1"
        if args.sector_save:
            env["JA2_TEST_SECTOR_SAVE"] = "1"
            if args.sector_scroll is not None:
                env["JA2_TEST_SECTOR_SCROLL"] = str(args.sector_scroll)
                if args.audio_points:
                    env["JA2_TEST_AUDIO_POINTS"] = "1"
                if args.audio_sources:
                    env["JA2_TEST_AUDIO_SOURCES"] = "1"
            if args.seed:
                snapshot = args.seed.with_suffix(".squad")
                check(snapshot.is_file() and not snapshot.is_symlink() and snapshot.stat().st_size == 841,
                      "Ungültige Truppdaten für A9")
                shutil.copyfile(snapshot, profile / "sector-table.dat")
                env["JA2_TEST_SECTOR_SEED"] = "1"
            elif args.export:
                env["JA2_TEST_SECTOR_EXPORT"] = "1"
        if args.time_button:
            env["JA2_TEST_TIME_BUTTON"] = "1"
    if args.player_pause:
        env["JA2_TEST_PLAYER_PAUSE"] = "1"
    if args.hire:
        env["JA2_TEST_HIRE"] = "1"
        if args.arrival_delay:
            env["JA2_TEST_ARRIVAL_DELAY"] = "1"
        if (args.save or args.seed) and not args.sector_save:
            env["JA2_TEST_CONTRACT_SAVE"] = "1"
    if args.measure:
        env["JA2_TEST_MEASURE"] = "1"
    read, write = os.pipe()
    env["JA2_TEST_FD"] = str(write)
    if args.mail:
        env["JA2_TEST_MAIL"] = "1"
    if args.mail_help:
        env["JA2_TEST_MAIL_HELP"] = "1"
    if args.imp_page:
        env["JA2_TEST_IMP_PAGE"] = "1"
    if args.flower_gallery:
        env["JA2_TEST_FLOWER_GALLERY"] = "1"
    if args.mail_delete:
        env["JA2_TEST_MAIL_DELETE"] = "1"
    with (profile / "game.log").open("xb") as log, os.fdopen(read, "rb") as reader:
        try:
            sound = [] if args.sound else ["/NOSOUND"]
            process = sp.Popen([args.game, *options, *sound, "/WINDOW"], env=env, cwd=profile,
                               pass_fds=tuple(fd for fd in (write, args.sector_scroll, args.xml_post, args.loading,
                                                            args.late_load_fd)
                                              if fd is not None),
                               stdin=sp.DEVNULL, stdout=log, stderr=sp.STDOUT)
        finally:
            os.close(write)
        campaign = Campaign(process, args.window, reader.fileno(), env)
        try:
            if args.original_menu:
                campaign.original_menu(args.original_menu)
            else:
                campaign.play(profile, args)
        except Exception:
            if (args.original_menu or args.late_load_failure or args.late_reader_failure or
                    args.late_team_failure or args.late_clock_failure or args.late_event_failure or
                    args.late_laptop_failure or args.late_profile_failure):
                probe = "Menüprobe" if args.original_menu else "Späte Ladeprobe"
                print(f"{probe}: Spielstatus {process.poll()}", flush=True)
                try:
                    with (profile / "game.log").open("r", encoding="utf-8", errors="replace") as logfile:
                        for line in logfile:
                            print("Spielprotokoll:", line.rstrip(), flush=True)
                except OSError as error:
                    print(f"Spielprotokoll nicht lesbar: {error}", flush=True)
            if args.ledger:
                print(aim_diagnosis(profile / "aim-input.dat"), flush=True)
            if args.intro:
                with (profile / "game.log").open("rb") as logfile:
                    for line in logfile:
                        if re.fullmatch(rb"JA2-Probe [a-z_]+\.h [0-9]{1,6}\n", line):
                            print(line.decode("ascii").strip(), flush=True)
            raise
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except sp.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
    frames = profile / "frames.dat"
    check(frames.is_file() == args.measure, "Unerwarteter Messmodus")
    counts = profile / "rust-calls.dat"
    check(counts.is_file() == args.rust_calls, "Unerwarteter Aufrufzählermodus")
    times = list(map(int, frames.read_text().split())) if args.measure else []
    result = dict(events=campaign.trace, frames_ns=times, profile_sha256=config,
                  menu_rgb_sha256=campaign.menu_sha256)
    movies = profile / "binklife.dat"
    if movies.exists():
        rows = [list(map(int, row.split())) for row in movies.read_text().splitlines()]
        check(all(len(row) == 6 for row in rows), "Unvollständige AVI-Rückmeldung")
        result["bink_ablauf"] = [row[:4] for row in rows]
        result["bink_ton"] = [row[4:] for row in rows]
    videos = profile / "smklife.dat"
    if videos.exists():
        result["smk_ablauf"] = [list(map(int, row.split())) for row in videos.read_text().splitlines()]
    player = profile / "player.dat"
    if player.exists():
        result["videoplayer"] = [list(map(int, row.split())) for row in player.read_text().splitlines()]
    intro = profile / "intro.dat"
    if intro.exists():
        result["spielstart"] = [list(map(int, row.split())) for row in intro.read_text().splitlines()]
    widgets = profile / "widgets.dat"
    if widgets.exists():
        result["menueelemente"] = [list(map(int, row.split())) for row in widgets.read_text().splitlines()]
    menu = profile / "menu.dat"
    if menu.exists():
        result["hauptmenue"] = list(map(int, menu.read_text().split()))
    bars = profile / "progress.dat"
    if bars.exists():
        result["balken"] = [list(map(int, row.split())) for row in bars.read_text().splitlines()]
    fades = profile / "fade.dat"
    if fades.exists():
        result["fades"] = [list(map(int, row.split())) for row in fades.read_text().splitlines()]
    warps = profile / "pointer-warp.dat"
    if warps.exists():
        result["pointer_warps"] = pointer_warps(warps.read_text(), args.seed)
    if args.ledger and not args.seed:
        result["ledger_rows"] = campaign.ledger_rows
        result["aim_eingaben"] = aim_inputs((profile / "aim-input.dat").read_text(encoding="ascii"))
    if args.hire and (args.save or args.seed) and not args.sector_save:
        check(campaign.contract_checks == (1 if args.seed else 7), "Unvollständige Vertragsprüfung")
        result["contract"] = campaign.contract
    if args.laptop_clip:
        calls, left, top, right, bottom = map(int, (profile / "laptop-clip.dat").read_text().split())
        if not args.seed:
            check(calls >= 2 and 0 <= left < right <= 1280 and 0 <= top < bottom <= 720,
                  "Keine vollständige Mausbegrenzung am Laptop")
            result["laptop_clip"] = [calls, left, top, right, bottom]
    if args.imp_page:
        result["imp_labels"] = campaign.imp_labels
    if args.flower_gallery:
        result["flower_images"] = campaign.flower_images
    if args.mail_help:
        check(campaign.mail_panel is not None, "Posthilfe nicht erreicht")
        result["mail_panel"] = campaign.mail_panel
        result["subject_rows"] = campaign.subject_rows
    if args.sound:
        blocks, signal, failed = map(int, (profile / "audio.dat").read_text().split())
        check(failed == 0 and 0 < signal <= blocks, f"Ungültige Audioausgabe {signal}/{blocks}, Fehler {failed}")
        result["audio"] = dict(bloecke=blocks, signal=signal, fehler=failed)
    if args.messages:
        result["message_rows"] = campaign.message_rows
    if args.late_load_failure or args.late_reader_failure or args.late_team_failure or args.late_clock_failure or args.late_event_failure or args.late_laptop_failure or args.late_profile_failure:
        result["late_load"] = campaign.late_load
    if args.rust_calls:
        result["rust_calls"] = pool_host_counts(counts.read_text(), args.game)
        result["rust_fields"] = (profile / "rust-fields.dat").read_text()
        result["screen_cycles"] = list(map(int, (profile / "screen-cycles.dat").read_text().split()))
    return result


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("game", "original", "window", "out"):
        parser.add_argument(field, type=Path)
    parser.add_argument("--measure", action="store_true")
    parser.add_argument("--rust-calls", action="store_true")
    parser.add_argument("--original-menu", metavar="SHA256")
    parser.add_argument("--sound", action="store_true")
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--late-load-failure", action="store_true")
    parser.add_argument("--late-reader-failure", action="store_true")
    parser.add_argument("--late-team-failure", action="store_true")
    parser.add_argument("--late-event-failure", action="store_true")
    parser.add_argument("--late-profile-failure", action="store_true")
    parser.add_argument("--late-laptop-failure", action="store_true")
    parser.add_argument("--late-clock-failure", action="store_true")
    parser.add_argument("--late-load-fd", type=int, metavar="MEMFD")
    parser.add_argument("--laptop-clip", action="store_true")
    parser.add_argument("--mail", action="store_true")
    parser.add_argument("--mail-help", action="store_true")
    parser.add_argument("--imp-page", action="store_true")
    parser.add_argument("--flower-gallery", action="store_true")
    parser.add_argument("--mail-delete", action="store_true")
    parser.add_argument("--world-clock", action="store_true")
    parser.add_argument("--player-pause", action="store_true")
    parser.add_argument("--midnight", action="store_true")
    parser.add_argument("--ledger", action="store_true")
    parser.add_argument("--document-mod", action="store_true")
    parser.add_argument("--archive-mod", action="store_true")
    parser.add_argument("--music-mod", action="store_true")
    parser.add_argument("--arrival-delay", action="store_true")
    parser.add_argument("--first-sector", action="store_true")
    parser.add_argument("--time-button", action="store_true")
    parser.add_argument("--sector-save", action="store_true")
    parser.add_argument("--audio-points", action="store_true")
    parser.add_argument("--audio-sources", action="store_true")
    parser.add_argument("--sector-scroll", type=int, metavar="MEMFD")
    parser.add_argument("--loading", type=int, metavar="MEMFD")
    parser.add_argument("--loading-stretch", choices=(0, 1, 2), type=int)
    parser.add_argument("--fixed-loading", action="store_true")
    parser.add_argument("--intro", action="store_true")
    parser.add_argument("--intro-end", action="store_true")
    parser.add_argument("--bink-mod", action="store_true")
    parser.add_argument("--bink-audio", action="store_true")
    parser.add_argument("--menu-layout", action="store_true")
    parser.add_argument("--menu-click", action="store_true")
    parser.add_argument("--hint-mod", action="store_true")
    parser.add_argument("--slot-arrow", action="store_true")
    parser.add_argument("--xml-post", type=int, metavar="MEMFD")
    parser.add_argument("--hire", action="store_true")
    parser.add_argument("--team", action="store_true")
    parser.add_argument("--messages", action="store_true")
    exchange = parser.add_mutually_exclusive_group()
    exchange.add_argument("--export", type=Path)
    exchange.add_argument("--seed", type=Path)
    options = parser.parse_args()
    if options.player_pause and not options.world_clock:
        parser.error("--player-pause benötigt --world-clock")
    if (options.late_load_failure or options.late_reader_failure or
            options.late_team_failure or options.late_clock_failure or options.late_event_failure or
            options.late_laptop_failure or options.late_profile_failure):
        if options.late_load_fd is None or options.late_load_fd < 3 or options.save or options.seed or options.measure:
            parser.error("Die späte Ladeprobe benötigt ihren Speicherpuffer und einen eigenen Lauf ohne Messung")
        if sum((options.late_load_failure, options.late_reader_failure,
                options.late_team_failure, options.late_clock_failure, options.late_event_failure,
                options.late_laptop_failure, options.late_profile_failure)) != 1:
            parser.error("Nur eine Ladefehlerprobe gleichzeitig auswählen")
        if os.readlink(f"/proc/self/fd/{options.late_load_fd}") != "/memfd:ja2-late-load (deleted)":
            parser.error("Kein anonymer Speicherpuffer für die späte Ladeprobe")
    elif options.late_load_fd is not None:
        parser.error("--late-load-fd benötigt genau eine Ladefehlerprobe")
    if options.midnight and (not options.world_clock or options.ledger):
        parser.error("--midnight benötigt --world-clock ohne --ledger")
    if options.arrival_delay and not (options.hire and (options.save or options.seed)):
        parser.error("--arrival-delay benötigt --hire mit Spielstandvergleich")
    if options.music_mod and options.loading is None:
        parser.error("--music-mod benötigt die Titellistenprüfung")
    if options.archive_mod and options.xml_post is None:
        parser.error("--archive-mod benötigt die Archivprüfung")
    if (options.fixed_loading or options.loading_stretch is not None or options.hint_mod) and (
            not options.sector_save or not options.ledger or options.loading is None):
        parser.error("Die Grafikoptionen benötigen den A9-Lauf mit Ladebildvergleich")
    if options.loading is not None:
        if options.loading < 3 or os.readlink(f"/proc/self/fd/{options.loading}") != "/memfd:ja2-loading (deleted)":
            parser.error("Ungültiger Speicher für den Ladebildvergleich")
    if options.xml_post is not None:
        if options.xml_post < 3 or os.readlink(f"/proc/self/fd/{options.xml_post}") != "/memfd:ja2-xml-post (deleted)":
            parser.error("Kein anonymer Speicherpuffer für Porträts und Archiv")
    if options.audio_sources and not options.audio_points:
        parser.error("--audio-sources benötigt --audio-points")
    if options.audio_points and (options.sector_scroll is None or options.loading is None):
        parser.error("--audio-points benötigt die A9-Bewegung und den Ladepuffer")
    if options.sector_scroll is not None:
        if not options.sector_save or options.seed or options.sector_scroll < 3:
            parser.error("--sector-scroll benötigt einen Speicherpuffer und den ersten A9-Speicherlauf")
        if os.readlink(f"/proc/self/fd/{options.sector_scroll}") != "/memfd:ja2-a9-strip (deleted)":
            parser.error("Kein anonymer A9-Bildpuffer")
    if options.sector_save and not options.first_sector:
        parser.error("--sector-save benötigt den Einstieg in den ersten Sektor")
    if options.time_button and not options.first_sector:
        parser.error("--time-button benötigt den Einstieg in den ersten Sektor")
    if options.first_sector and (not options.hire or options.world_clock or options.save or (options.seed and not options.sector_save)):
        parser.error("--first-sector erfordert eine frische Anwerbung ohne weitere Uhrprüfung")
    if options.messages and (not options.ledger or options.hire or options.save or options.seed or options.world_clock):
        parser.error("--messages benötigt den eigenen Kartenstart nach dem Laptop")
    if options.team and (not options.hire or options.world_clock or options.save or options.seed or options.first_sector):
        parser.error("--team benötigt eine eigene Anwerbung ohne Zeitablauf oder Laden")
    if options.hire and not options.ledger:
        parser.error("--hire benötigt --ledger")
    if options.document_mod and not options.ledger:
        parser.error("--document-mod benötigt --ledger")
    exchange_allowed = options.hire and not options.world_clock
    if (options.world_clock or options.ledger) and (options.measure or options.mail or options.original_menu
            or ((options.save or options.export or options.seed) and not exchange_allowed)):
        parser.error("Spielstandaustausch im Laptop-Test erfordert --hire ohne --world-clock")
    if options.laptop_clip and (not options.mail or options.ledger or options.midnight):
        parser.error("--laptop-clip benötigt eine Postfachprobe ohne andere INI-Vorgabe")
    if options.flower_gallery and (not options.mail_help or options.imp_page or options.mail_delete):
        parser.error("--flower-gallery erfordert einen eigenen Ablauf mit --mail-help")
    if options.imp_page and (not options.mail_help or options.mail_delete):
        parser.error("--imp-page erfordert --mail-help ohne Nachrichtenlöschung")
    if options.mail_delete and not options.mail_help:
        parser.error("--mail-delete erfordert --mail-help")
    if options.mail_help and (not options.mail or options.seed):
        parser.error("--mail-help erfordert --mail in der Kampagne")
    if options.mail and (not (options.save or options.seed) or options.measure):
        parser.error("Die Postfachprobe erfordert einen Speicher- oder Ladelauf ohne Zeitmessung")
    if options.original_menu and (options.game != options.original or options.measure or options.rust_calls
                                  or options.save or options.export or options.seed
                                  or not re.fullmatch("[0-9a-f]{64}", options.original_menu)):
        parser.error("Menüprüfung benötigt das Originalprogramm, den Referenzhash und ein frisches Profil")
    parent = options.window.parent if options.original_menu else options.game.parent
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        profile = Path(tmp)
        if options.document_mod:
            profile = profile / "Player"
            profile.mkdir(mode=0o700)
        result = run(options, profile)
    with options.out.open("x") as output:
        json.dump(result, output, indent=2)
