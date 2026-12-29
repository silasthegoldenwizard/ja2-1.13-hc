"""Gegenproben für Spielzustände, Dateigrenzen und Bildmessung ohne Spieldaten."""

import hashlib
import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from playtest import calls, drive, late_load, metrics, xml_post


class LateLoadTests(unittest.TestCase):
    DATA = (b"town 0 0 0 1 0 1\n"
            b"header 1 1000 800 0 1 1\n"
            b"options 1 1000 20 800 1 1\n"
            b"candidate 1 0 1 6 1 1\n"
            b"town 0 0 0 0 1 1\n"
            b"header 2 1000 800 0 1 1\n"
            b"options 2 1000 20 800 1 1\n")

    @staticmethod
    def trace():
        names = ("save_before", "save_return", "flags", "quick_load", "load_before", "load_return",
                 "late_load_dialog", "late_dialog_input", "late_load_resumed", "late_game_input", "flags",
                 "quick_load", "load_before", "load_return", "load_fade", "post_load")
        result = []
        for loop, name in enumerate(names, 1):
            row = dict(name=name, slot=-1, rc=-1, town=0, mine=0, team=1, screen=2, loop=loop)
            if name in {"save_before", "save_return", "load_before", "load_return"}:
                row["slot"] = 0
            if name in {"save_return", "quick_load", "load_fade"}:
                row["rc"] = 1
            if name == "load_return":
                row["rc"] = 0 if loop == 6 else 1
            if name in {"late_load_dialog", "late_dialog_input"}:
                row["screen"] = 7
            if loop >= 11:
                row["town"] = 1
            result.append(row)
        return result

    def test_semantic_rejection_and_preserved_game(self):
        result = late_load.verify(self.DATA, self.trace(), dict(bytes=1000, unveraendert=True))
        self.assertEqual(result["fortsetzung"], True)
        self.assertEqual(result["neustart"], False)
        self.assertEqual(result["erneut_geladen"], True)
        for broken in (self.DATA.replace(b"candidate 1 0 1 6 1 1", b"candidate 1 0 0 6 1 1"),
                       self.DATA + b"town 0 0 0 0 1 1\n"):
            with self.assertRaises(RuntimeError):
                late_load.verify(broken, self.trace(), dict(bytes=1000, unveraendert=True))
        missing = [row for row in self.trace() if row["name"] != "late_dialog_input"]
        with self.assertRaises(RuntimeError):
            late_load.verify(self.DATA, missing, dict(bytes=1000, unveraendert=True))

    def test_tactical_team_rejection_preserves_game_and_retry(self):
        data = (b"town 0 0 0 1 0 1\n"
                b"header 1 1000 800 0 1 1\n"
                b"options 1 1000 20 800 1 1\n"
                b"tactical 1 1000 180 820 1 1\n"
                b"team 1 1000 100 824 1 327686\n"
                b"team_result 1 6 1 0 1 0\n"
                b"town 0 0 0 0 1 1\n"
                b"header 2 1000 800 0 1 1\n"
                b"options 2 1000 20 800 1 1\n"
                b"tactical 2 1000 180 820 1 1\n"
                b"team_result 2 0 0 0 1 1\n")
        result = late_load.verify_team(data, self.trace(), dict(bytes=1000, unveraendert=True))
        self.assertEqual((result["team"], result["maximum"], result["abgelehnte_anzahl"],
                          result["preflight"], result["abbauten_vor_fehler"]),
                         ("gegner", 5, 6, 6, 0))
        for broken in (data.replace(b"team_result 1 6 1", b"team_result 1 5 1"),
                       data.replace(b"team 1 1000 100 824 1 327686",
                                    b"team 1 1000 100 824 1 327685")):
            with self.assertRaises(RuntimeError):
                late_load.verify_team(broken, self.trace(), dict(bytes=1000, unveraendert=True))

    def test_cut_event_record_preserves_game_and_retry(self):
        data = (b"town 0 0 0 1 0 1\n"
                b"header 1 2000 800 0 1 1\n"
                b"options 1 2000 20 800 1 1\n"
                b"tactical 1 2000 180 820 1 1\n"
                b"event_cut 1 2000 1035 1000 1 1\n"
                b"event_result 1 0 1 0 1 0\n"
                b"town 0 0 0 0 1 1\n"
                b"header 2 2000 800 0 1 1\n"
                b"options 2 2000 20 800 1 1\n"
                b"tactical 2 2000 180 820 1 1\n"
                b"event_read 2 2000 4 1000 1 1\n"
                b"event_result 2 0 0 0 1 1\n")
        saved = dict(bytes=2000, unveraendert=True)
        result = late_load.verify_event(data, self.trace(), saved)
        self.assertEqual((result["fehlende_ereignisbytes"], result["ausgeblendete_pufferbytes"],
                          result["abbauten_vor_fehler"], result["erneut_geladen"]), (1, 965, 0, True))
        for before, after in ((b"1035", b"1036"), (b"event_read 2 2000", b"event_read 1 2000"),
                              (b"event_result 1 0 1 0", b"event_result 1 0 1 1")):
            with self.assertRaises(RuntimeError):
                late_load.verify_event(data.replace(before, after), self.trace(), saved)

    def test_cut_laptop_head_preserves_game_and_reads_original_on_retry(self):
        data = (b"town 0 0 0 1 0 1\n"
                b"header 1 300000 800 0 1 1\n"
                b"options 1 300000 20 800 1 1\n"
                b"tactical 1 300000 180 820 1 1\n"
                b"laptop_cut 1 300000 258891 1000 1 1\n"
                b"laptop_result 1 0 1 0 1 0\n"
                b"town 0 0 0 0 1 1\n"
                b"header 2 300000 800 0 1 1\n"
                b"options 2 300000 20 800 1 1\n"
                b"tactical 2 300000 180 820 1 1\n"
                b"event_read 2 300000 4 1000 1 1\n"
                b"laptop_read 2 300000 257856 1036 1 1\n"
                b"laptop_result 2 0 0 0 1 1\n")
        saved = dict(bytes=300000, unveraendert=True)
        result = late_load.verify_event(data, self.trace(), saved, laptop=True)
        self.assertEqual((result["laptopoffset"], result["laptopkopfbytes"], result["fehlende_laptopbytes"],
                          result["abbauten_vor_fehler"], result["erneut_geladen"]), (1036, 257856, 1, 0, True))
        for before, after in ((b"258891", b"1035"), (b"258891", b"258892"),
                              (b"laptop_read 2 300000 257856 1036 1 1\n", b""),
                              (b"257856 1036 1 1", b"257856 1037 1 1"),
                              (b"laptop_result 1 0 1 0", b"laptop_result 1 0 1 1")):
            with self.subTest(before=before, after=after), self.assertRaises(RuntimeError):
                late_load.verify_event(data.replace(before, after), self.trace(), saved, laptop=True)

    def test_cut_last_profile_requires_intact_retry_before_success(self):
        data = (b"town 0 0 0 1 0 1\n"
                b"header 1 3000000 800 0 1 1\n"
                b"options 1 3000000 20 800 1 1\n"
                b"tactical 1 3000000 180 820 1 1\n"
                b"profile_cut 1 3000000 2321586 1000 1 1\n"
                b"profile_result 1 0 1 0 1 0\n"
                b"town 0 0 0 0 1 1\n"
                b"header 2 3000000 800 0 1 1\n"
                b"options 2 3000000 20 800 1 1\n"
                b"tactical 2 3000000 180 820 1 1\n"
                b"event_read 2 3000000 4 1000 1 1\n"
                b"laptop_read 2 3000000 257856 1036 1 1\n"
                b"profile_read 2 3000000 255 258892 1 1\n"
                b"profile_result 2 0 0 0 1 1\n")
        saved = dict(bytes=3000000, unveraendert=True)
        result = late_load.verify_event(data, self.trace(), saved, profile=True)
        self.assertEqual((result["profiloffset"], result["profile"], result["fehlende_profilbytes"],
                          result["abbauten_vor_fehler"], result["erneut_geladen"]), (258892, 255, 1, 0, True))
        for before, after in ((b"2321586", b"2321587"), (b"2321586", b"2321585"),
                              (b"255 258892", b"254 258892"), (b"255 258892", b"255 258893"),
                              (b"profile_result 1 0 1 0", b"profile_result 1 0 1 1"),
                              (b"profile_result 2 0 0 0 1 1", b"profile_result 2 0 0 0 1 0")):
            with self.subTest(before=before, after=after), self.assertRaises(RuntimeError):
                late_load.verify_event(data.replace(before, after), self.trace(), saved, profile=True)

    def test_clock_reader_failure_is_destructive_after_twelve_steps(self):
        data = (b"town 0 0 0 1 0 1\n"
                b"header 1 2000 800 0 1 1\n"
                b"options 1 2000 20 800 1 1\n"
                b"tactical 1 2000 823 820 1 1\n" +
                b"".join(f"destroy 1 {step} 0 0 1 1\n".encode() for step in range(1, 13)) +
                b"clock 1 2000 4 1581 1 0\n")
        names = ("save_before", "save_return", "flags", "quick_load", "load_before",
                 "load_return", "late_load_dialog", "late_dialog_input", "late_main_menu")
        trace = []
        for loop, name in enumerate(names, 1):
            row = dict(name=name, slot=-1, rc=-1, town=0, mine=0, team=1, screen=2, loop=loop)
            if name in {"save_before", "save_return", "load_before", "load_return"}:
                row["slot"] = 0
            if name in {"save_return", "quick_load"}:
                row["rc"] = 1
            if name == "load_return":
                row["rc"] = 0
            if name in {"late_load_dialog", "late_dialog_input"}:
                row["screen"] = 7
            if name == "late_main_menu":
                row["screen"] = 15
            trace.append(row)
        result = late_load.verify_clock(data, trace, dict(bytes=2000, unveraendert=True))
        self.assertEqual((result["uhrabschnitt"], result["abbauten"], result["zustand_erhalten"]),
                         (62, 12, False))
        for broken in (data.replace(b"destroy 1 7", b"destroy 1 8", 1),
                       data.replace(b"clock 1 2000 4 1581 1 0", b"clock 1 2000 4 1581 1 1")):
            with self.assertRaises(RuntimeError):
                late_load.verify_clock(broken, trace, dict(bytes=2000, unveraendert=True))


class CampaignProfileTests(unittest.TestCase):
    def test_stage_pins_only_the_private_campaign_resolution(self):
        with tempfile.TemporaryDirectory() as path, patch.object(drive, "WORKSPACE", Path(path)):
            source = Path(path) / "profile"
            source.mkdir()
            (source / "Language.ini").write_bytes(b"lang")
            (source / "vfs_config.native.ini").write_bytes(b"PROFILE_ROOT = " + bytes(source) + b"\nWRITE = true\n")
            ini = source / "Ja2.ini"
            template = (b"[Ja2 Settings]\r\n; SCREEN_RESOLUTION=9\r\n"
                        b"  Screen_Resolution = 14 \r\nCUSTOM_SCREEN_RESOLUTION_X=1920\r\n")
            for i, original in enumerate((template, template.replace(b"14 ", b"4 ").replace(b"\r\n", b"\n"))):
                ini.write_bytes(original)
                profile = Path(path) / str(i)
                config = drive.stage(profile)
                expected = original.replace(b"14 ", b"4 ")
                self.assertEqual((profile / ini.name).read_bytes(), expected)
                self.assertEqual(config[ini.name], hashlib.sha256(expected).hexdigest())
                self.assertEqual(ini.read_bytes(), original)
            for i, bad in enumerate((template + b"screen_resolution=6", template.replace(b"14 ", b"14x"),
                                     b"[Ja2 Settings]\n; SCREEN_RESOLUTION=4", b"[Other]\nSCREEN_RESOLUTION=4")):
                ini.write_bytes(bad)
                with self.assertRaises(RuntimeError):
                    drive.stage(Path(path) / f"bad-{i}")
                self.assertEqual(ini.read_bytes(), bad)


class IntroProfileTests(unittest.TestCase):
    def test_private_intro_change(self):
        with tempfile.TemporaryDirectory() as path:
            target = Path(path) / "Ja2.ini"
            original = b"[Ja2 Settings]\r\n; PLAY_INTRO = 0\r\nPLAY_INTRO = 0 \r\nOTHER = 0\r\n"
            target.write_bytes(original)
            config = {}
            drive.intro_settings(target.parent, config)
            want = original.replace(b"0 \r\n", b"1 \r\n")
            self.assertEqual(target.read_bytes(), want)
            self.assertEqual(config, {"Ja2.ini": hashlib.sha256(want).hexdigest()})
            for bad in (original + b"play_intro=0", want, b"PLAY_INTRO=01", b";PLAY_INTRO=0"):
                target.write_bytes(bad)
                with self.assertRaises(RuntimeError):
                    drive.intro_settings(target.parent, config)
                self.assertEqual(target.read_bytes(), bad)
            other = target.parent / "other.ini"
            target.rename(other)
            target.symlink_to(other)
            with self.assertRaises(RuntimeError):
                drive.intro_settings(target.parent, config)


class MenuLayoutTests(unittest.TestCase):
    def test_only_coordinates_in_private_profile(self):
        with tempfile.TemporaryDirectory() as path, patch.object(drive, "WORKSPACE", Path(path)):
            name = Path("TableData/Layout/LayoutMainMenu.xml")
            src = Path(path) / "assets/Data-1.13" / name
            src.parent.mkdir(parents=True)
            data = (b"\xef\xbb\xbf<MAINMENU>\r\n<IMAGE><MainMenuX>320</MainMenuX>"
                    b"<MainMenuY>210</MainMenuY><MainMenuYSpace>37</MainMenuYSpace>"
                    b"</IMAGE><IMAGE><Number>320</Number></IMAGE></MAINMENU>\r\n")
            src.write_bytes(data)
            target = Path(path) / "test"
            config = {}
            drive.menu_settings(target, config)
            expected = data.replace(b"320", b"263", 1).replace(b"210", b"153").replace(b"37", b"49")
            self.assertEqual((target / name).read_bytes(), expected)
            self.assertEqual(config, {str(name): hashlib.sha256(expected).hexdigest()})
            self.assertEqual(src.read_bytes(), data)
            with self.assertRaises(FileExistsError):
                drive.menu_settings(target, config)
            for broken in (data * 2, data.replace(b"MainMenuX", b"MainMenuZ")):
                src.write_bytes(broken)
                with self.assertRaises(RuntimeError):
                    drive.menu_settings(target, config)
                self.assertEqual((target / name).read_bytes(), expected)


class AimInputTests(unittest.TestCase):
    def test_only_bounded_numeric_navigation_events(self):
        row = "21 1 1 4 12 40 0 0\n"
        self.assertEqual(drive.aim_inputs(row), [[21, 1, 1, 4, 12, 40, 0, 0]])
        self.assertEqual(len(drive.aim_inputs(row * 128)), 128)
        for data in (row * 129, row + "20 2 3 4 12 40 0 0\n", "21 1 1 4 12 40 0",
                     "21 1 6 4 12 40 0 0", "21 1 1 5 12 40 0 0", "21 1 1 4 12 40 0 64"):
            with self.assertRaises(RuntimeError):
                drive.aim_inputs(data)

    def test_failure_diagnosis_keeps_only_recent_valid_rows(self):
        with tempfile.TemporaryDirectory() as path:
            p = Path(path) / "aim-input.dat"
            self.assertIn("Keine Eingabediagnose", drive.aim_diagnosis(p))
            p.write_text("Unerwartete Ausgabe")
            self.assertEqual(drive.aim_diagnosis(p), "Eingabediagnose nicht lesbar")
            p.write_text("".join(f"{i} 1 1 4 12 40 0 0\n" for i in range(25, 34)))
            message = drive.aim_diagnosis(p)
            self.assertNotIn("[25,", message)
            self.assertIn("[26,", message)
            self.assertIn("[33,", message)


class MeasurementTests(unittest.TestCase):
    def test_sector_pointer_uses_projected_pixel_center(self):
        wx, wy = struct.unpack("<II", struct.pack("<ff", 5.75, 4.25))
        row = [3, 2, wx, wy, 20, 10, 40, 20, 80, 40, 8, 6, 20, 10]
        data = " ".join(map(str, row)) + "\n"
        self.assertEqual(drive.pointer_warps(data, False), [row])
        self.assertEqual(drive.pointer_warps("", True), [])
        for bad in (data + data, "", "1 2\n", data.replace(" 40 ", " bad ")):
            with self.assertRaises(RuntimeError):
                drive.pointer_warps(bad, False)
        with self.assertRaises(RuntimeError):
            drive.pointer_warps(data, True)
        for index, value in ((0, 20), (1, -1), (2, wx + 1), (3, wy - 1), (5, 0),
                             (7, 0), (8, 0), (10, -1), (11, 33), (13, 9)):
            bad = row.copy()
            bad[index] = value
            with self.assertRaises(RuntimeError):
                drive.pointer_warps(" ".join(map(str, bad)), False)

    def test_document_mod_has_two_isolated_layers(self):
        def stage(root, order=b"SlfLibs, Vanilla, Base, v113, UserProf"):
            profile = Path(root) / "Player"
            profile.mkdir()
            vfs = profile / "vfs_config.native.ini"
            vfs.write_bytes(b"[vfs_config]\nPROFILES = " + order + b"\nPROFILE_ROOT = " + bytes(profile) + b"\n")
            data = {}
            source = drive.document_settings(profile, data)
            self.assertIn(b"v113, DocumentSource, UserProf", vfs.read_bytes())
            self.assertEqual(source, profile.parent / "DocumentSource")
            self.assertEqual(set(data), {"vfs_config.native.ini", "DocumentSource/TableData/Laptop/AdditionalFiles.xml",
                                         "DocumentSource/TableData/Laptop/JA2Test.txt", "Player/TableData/Laptop/JA2Test.txt"})
            for name in data.keys() - {vfs.name}:
                self.assertEqual(hashlib.sha256((Path(root) / name).read_bytes()).hexdigest(), data[name])
            self.assertNotEqual(data["DocumentSource/TableData/Laptop/JA2Test.txt"], data["Player/TableData/Laptop/JA2Test.txt"])
            self.assertEqual([len(s) for s in (profile / "TableData/Laptop/JA2Test.txt").read_text().splitlines()], [27, 257])
            with self.assertRaises(FileExistsError):
                drive.document_settings(profile, {})
            return data

        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            self.assertEqual(stage(first), stage(second))
        with tempfile.TemporaryDirectory() as root, self.assertRaises(RuntimeError):
            stage(root, b"UserProf, v113")

    def test_laptop_roster_override_is_private_and_never_replaces_a_file(self):
        with tempfile.TemporaryDirectory() as root:
            data = {}
            drive.roster_settings(Path(root), data)
            value = (Path(root) / "Ja2_Options.Override").read_bytes()
            self.assertEqual(value, b"[Recruitment Settings]\nMERCS_RANDOM_START_SALARY = FALSE\nMERCS_CAN_BE_ON_ASSIGNMENT = 1\n")
            self.assertEqual(data, {"Ja2_Options.Override": hashlib.sha256(value).hexdigest()})
            with self.assertRaises(FileExistsError):
                drive.roster_settings(Path(root), {})

    def test_laptop_clip_only_changes_the_private_capture_setting(self):
        with tempfile.TemporaryDirectory() as root:
            data = {}
            drive.clip_settings(Path(root), data)
            value = (Path(root) / "Ja2_Options.Override").read_bytes()
            self.assertEqual(value, b"[Laptop Settings]\nLAPTOP_MOUSE_CAPTURED = TRUE\n")
            self.assertEqual(data, {"Ja2_Options.Override": hashlib.sha256(value).hexdigest()})
            with self.assertRaises(FileExistsError):
                drive.clip_settings(Path(root), {})

    def test_book_files_are_unique_and_private(self):
        with tempfile.TemporaryDirectory() as root:
            env = dict(HOME=root)
            folder = Path(root) / "Temp"
            folder.mkdir()
            (folder / "finances.dat").write_bytes(b"cash")
            with self.assertRaises(RuntimeError):
                drive.read_books(env)
            journal = folder / "History.dat"
            journal.write_bytes(b"log")
            self.assertEqual(drive.read_books(env), (b"cash", b"log"))
            (folder / "history.dat").write_bytes(b"double")
            with self.assertRaises(RuntimeError):
                drive.read_books(env)
            journal.unlink()
            (folder / "history.dat").unlink()
            journal.symlink_to(folder / "finances.dat")
            with self.assertRaises(RuntimeError):
                drive.read_books(env)

    def test_booking_matches_entire_files_and_each_intermediate_balance(self):
        cash = struct.pack("<iBBIii", 1200, 1, 0, 6, 1200, 1200)
        history = bytes(12)
        entry = struct.pack("<BBIhhbB", 1, 8, 41, -1, -1, 0, 0)
        for deposit in (-1, 0, 100):
            first = max(0, deposit) - 400
            paid = struct.pack("<i", 800) + cash[4:] + struct.pack("<BBIii", 3, 8, 41, first, 1200 + first)
            if deposit >= 0:
                paid += struct.pack("<BBIii", 6, 8, 41, -deposit, 800)
            books = (paid, history + entry)
            args = (8, 400, 41, deposit, 1200)
            result = drive.verify_booking((cash, history), books, *args)
            self.assertEqual(result["buchungen"], 1 + (deposit >= 0))
            for side, data in enumerate(books):
                for pos in range(len(data) + 1):
                    wrong = list(books)
                    wrong[side] = (data[:pos] + bytes([data[pos] ^ 1]) + data[pos+1:]
                                   if pos < len(data) else data[:-1])
                    with self.subTest(deposit=deposit, side=side, pos=pos), self.assertRaises(RuntimeError):
                        drive.verify_booking((cash, history), wrong, *args)
            with self.assertRaises(RuntimeError):
                drive.verify_booking((cash[:-1], history), books, *args)
            with self.assertRaises(RuntimeError):
                drive.verify_booking((cash, history), books, *args[:-1], 1201)

    def test_delayed_roster_adds_only_first_arrival_setting(self):
        with tempfile.TemporaryDirectory() as root:
            data = {}
            drive.roster_settings(Path(root), data, arrival_delay=True)
            value = (Path(root) / "Ja2_Options.Override").read_bytes()
            self.assertEqual(value.splitlines(), [
                b"[Recruitment Settings]", b"MERCS_RANDOM_START_SALARY = FALSE", b"MERCS_CAN_BE_ON_ASSIGNMENT = 1",
                b"[Strategic Gamestart Settings]", b"FIRST_ARRIVAL_DELAY = 25259"])
            self.assertEqual(data, {"Ja2_Options.Override": hashlib.sha256(value).hexdigest()})
            with self.assertRaises(FileExistsError):
                drive.roster_settings(Path(root), {}, arrival_delay=True)

    def test_contract_frames_require_stable_team_period_event_and_both_books(self):
        env = {"JA2_TEST_CONTRACT_SAVE": "1"}
        cash = struct.pack("<iBBIii", 800, 3, 8, 41, -400, 800)
        log = struct.pack("<BBIhhbB", 1, 8, 41, -1, -1, 0, 0)

        def frame(campaign, profile=8, balance=800, slot=0, kind=1, days=7, proposed=1890,
                  end=11940, trip=111600, finance=cash, history=log, sign=1500, delay=21600,
                  ids=0xff2001, valid=1):
            campaign.next = Mock(side_effect=[
                dict(name="contract_member", slot=profile, rc=balance),
                dict(name="contract_term", slot=kind, rc=days),
                dict(name="contract_sign", slot=sign, rc=delay),
                dict(name="contract_due", slot=proposed, rc=end),
                dict(name="contract_trip", slot=slot, rc=trip),
                dict(name="group_ids", slot=3, rc=valid),
                dict(name="group_order", slot=0, rc=ids)])
            with patch.object(drive, "read_books", return_value=(finance, history)):
                campaign.contract_frame()

        campaign = drive.Campaign(Mock(), None, None, env)
        for _ in range(7):
            frame(campaign)
        self.assertEqual(campaign.contract_checks, 7)
        self.assertEqual(campaign.contract["termin"], 1860)
        self.assertEqual(campaign.contract["ankunft"], 1890)
        cold = drive.Campaign(Mock(), None, None, env)
        frame(cold)
        self.assertEqual(cold.contract, campaign.contract)
        modified = drive.Campaign(Mock(), None, None, dict(env, JA2_TEST_ARRIVAL_DELAY="1"))
        for change in (dict(delay=21600), dict(trip=111600), dict(trip=115260), dict(proposed=1920),
                       dict(end=12000), dict(sign=1501)):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                frame(modified, **(dict(delay=25259, trip=115200) | change))
        frame(modified, delay=25259, trip=115200)
        self.assertEqual(modified.contract, dict(campaign.contract, termin=1920, verzoegerung=25259))
        for change in (dict(profile=7), dict(balance=799), dict(slot=1), dict(kind=0), dict(days=14),
                       dict(proposed=1860), dict(end=11941), dict(trip=-1), dict(trip=111601),
                       dict(valid=0), dict(ids=0xff0120), dict(ids=0xff0101), dict(ids=0xff2000),
                       dict(trip=111660), dict(finance=cash[:-1]), dict(history=log[:-1] + b"\x01")):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                frame(campaign, **change)
        self.assertEqual(campaign.contract_checks, 7)

    def test_empty_messages_need_all_256_slots_and_zero_decodes_per_load(self):
        for cold, loads in ((True, 1), (False, 3)):
            events = [dict(name="empty_messages", slot=256, rc=1) for _ in range(loads)]
            count = dict(aufrufe=256 * loads, status_abweichend=0)
            counts = dict(ja2_save_message_length=count, ja2_save_message_decode=dict(aufrufe=0, status_abweichend=0))
            metrics.verify_empty_messages(events, counts, cold)
            with self.assertRaises(RuntimeError):
                metrics.verify_empty_messages(events[:-1], counts, cold)
            for row, field, delta in ((count, "aufrufe", -1), (count, "status_abweichend", 1),
                                       (counts["ja2_save_message_decode"], "aufrufe", 1), (events[0], "rc", -1)):
                row[field] += delta
                with self.assertRaises(RuntimeError):
                    metrics.verify_empty_messages(events, counts, cold)
                row[field] -= delta

    def test_ledger_rows_require_stable_visible_content(self):
        image = bytearray(drive.MENU_BYTES)
        for i in range(10):
            offset = ((224+i)*1280+520+i)*3
            image[offset:offset+3] = b"\xff" * 3
        row = drive.panel_crop(image, (440, 221, 480, 24))
        self.assertEqual(len(row), 34560)
        self.assertEqual(drive.ledger_crop(lambda: image), hashlib.sha256(row).hexdigest())
        blank = bytes(len(image))
        for frames in ([blank]*2, [image[:-1]], [blank, image]*3):
            with self.assertRaises(RuntimeError):
                drive.ledger_crop(Mock(side_effect=frames))

    def test_ledger_requires_both_first_rows_and_ordered_clicks(self):
        def probe(history=1, first=0, step=884, final="finance_amount",
                  reload=1, restored=3, visited=1, order=13, count=71, end=-3, page=40, member=40, moved=41, contact=3, contract=4, closed=0, price=1, term=2,
                  hire=False, days=7, paid=1, arrival=1, mod=False, code=101, tail=257, persisted=1, mark="marked",
                  pictures=("one", "two", "blank", "document", "more", "document", "one", "logo", "first", "second")):
            campaign = drive.Campaign(Mock(pid=17), "window", None, {})
            if mod:
                campaign.env["JA2_TEST_DOCUMENT_MOD"] = "1"
                pictures = (*pictures[:6], "title", mark, "extra", *pictures[6:])
            campaign.key = Mock()
            campaign.next = Mock(side_effect=[
                dict(name="laptop_escape"), dict(name="dismissed"),
                dict(name="history_button", slot=387, rc=296),
                dict(name="history_page", slot=history, rc=0),
                dict(name="history_record"), dict(name="ledger_date"),
                dict(name="history_sector"), dict(name="history_level"),
                dict(name="finance_button", slot=387, rc=383),
                dict(name="ledger_next", slot=step, rc=184),
                dict(name="finance_page", slot=1, rc=first),
                dict(name="finance_record"), dict(name="ledger_date"), dict(name=final),
                dict(name="dossier_button", slot=387, rc=209), dict(name="dossier_new", slot=0, rc=0),
                dict(name="dossier_row", slot=491, rc=216), dict(name="dossier_open", slot=0, rc=1),
                dict(name="dossier_format", slot=0, rc=255),
                dict(name="dossier_next", slot=815, rc=493), dict(name="dossier_second", slot=1, rc=1),
                dict(name="dossier_previous", slot=614, rc=493), dict(name="dossier_first", slot=0, rc=1),
                *([dict(name="mod_new", slot=code, rc=0), dict(name="mod_row", slot=491, rc=230),
                   dict(name="mod_open", slot=1, rc=5), dict(name="mod_draw", slot=27, rc=tail)] if mod else []),
                dict(name="leave_files", slot=387, rc=296),
                dict(name="return_files", slot=387, rc=209), dict(name="dossier_reload", slot=0, rc=reload),
                *([dict(name="mod_reload", slot=101, rc=persisted)] if mod else []),
                dict(name="tab_history", slot=3, rc=1), dict(name="tab_files", slot=4, rc=1),
                dict(name="minimize_files", slot=916, rc=157), dict(name="restored_history", slot=restored, rc=0),
                dict(name="browser_button", slot=387, rc=232),
                dict(name="first_bookmark", slot=0, rc=0), dict(name="open_bookmark", slot=510, rc=260),
                dict(name="browser_ready", slot=11, rc=visited),
                dict(name="choose_price", slot=501, rc=253), dict(name="choose_ascending", slot=855, rc=219),
                dict(name="order_set", slot=0, rc=order), dict(name="roster_input", slot=0, rc=42),
                dict(name="prices_done", slot=count, rc=1),
                dict(name="roster_digest", slot=-1, rc=2),
                dict(name="choose_name", slot=501, rc=240), dict(name="choose_descending", slot=855, rc=232),
                dict(name="order_set", slot=12, rc=14), dict(name="roster_input", slot=0, rc=71),
                dict(name="names_done", slot=71, rc=1),
                dict(name="roster_digest", slot=-1, rc=end),
                dict(name="sort_ready", slot=14, rc=71), dict(name="portrait_origin", slot=437, rc=237),
                dict(name="next_page", slot=480, rc=205), dict(name="portraits", slot=13, rc=page),
                dict(name="portraits", slot=13, rc=0), dict(name="portrait_origin", slot=437, rc=237),
                dict(name="open_member", slot=463, rc=261), dict(name="member", slot=12, rc=member),
                dict(name="next_member", slot=821, rc=550), dict(name="member", slot=12, rc=moved),
                dict(name="previous_member", slot=552, rc=550), dict(name="member", slot=12, rc=40),
                dict(name="member", slot=12, rc=41), dict(name="member", slot=12, rc=40),
                dict(name="contact", slot=contact, rc=40), dict(name="ask_contract", slot=511, rc=393),
                dict(name="contact", slot=contract, rc=40), dict(name="duration", slot=1, rc=1),
                dict(name="choose_term", slot=560, rc=277), dict(name="duration", slot=0, rc=1),
                dict(name="choose_term", slot=560, rc=323), dict(name="duration", slot=term, rc=price),
                dict(name="choose_term", slot=560, rc=300), dict(name="duration", slot=1, rc=1),
                *([dict(name="authorize", slot=583, rc=360),
                   dict(name="booked", slot=8, rc=400), dict(name="deposit", slot=41, rc=-1),
                   dict(name="account", slot=1200, rc=800), dict(name="hired", slot=days, rc=paid),
                   dict(name="accept_receipt", slot=676, rc=393), dict(name="arrival", slot=arrival, rc=1)]
                  if hire else []),
                dict(name="contact", slot=closed, rc=40),
                *(dict(name="aim_back", slot=mode) for mode in (13, 14, 11))])
            cash = struct.pack("<iBBIii", 1200, 1, 0, 6, 1200, 1200)
            result = struct.pack("<i", 800) + cash[4:] + struct.pack("<BBIii", 3, 8, 41, -400, 800)
            before = (cash, bytes(12))
            after = (result, bytes(12) + struct.pack("<BBIhhbB", 1, 8, 41, -1, -1, 0, 0))
            with (patch.object(drive, "ledger_crop", side_effect=pictures),
                  patch.object(drive, "read_books", side_effect=[before, after]) as reads):
                campaign.ledger(hire)
            self.assertEqual(reads.call_count, 2 if hire else 0)
            booking = drive.verify_booking(before, after, 8, 400, 41, -1, 1200) if hire else {}
            self.assertEqual([call.args[0] for call in campaign.key.call_args_list],
                             ["Escape", "click-387-296", "click-387-383", "click-884-184",
                              "click-387-209", "click-491-216", "click-815-493", "click-614-493",
                              *(["click-491-230"] if mod else []),
                              "click-387-296", "click-387-209",
                              "Tab", "Ctrl+Tab", "click-916-157",
                              "click-387-232", "click-510-260",
                              "m", "click-501-253", "click-855-219", "q",
                              "m", "click-501-240", "click-855-232", "q",
                              "m", "m", "click-480-205", "a", "d", "click-463-261",
                              "click-821-550", "click-552-550", "d", "a", "e", "click-511-393",
                              "click-560-277", "click-560-323", "click-560-300",
                              *(["click-583-360", "click-676-393", "Return"] if hire else ["q"]), "q", "q", "q"])
            self.assertEqual(campaign.ledger_rows, dict(logbuch="one", finanzbuch="two",
                                                        vorher="blank", dokument="document", dokument_2="more",
                                                        browser="logo",
                                                        preise="71/000000000000002a/ffffffff00000002",
                                                        namen="71/0000000000000047/fffffffffffffffd",
                                                        seite_1="first", seite_2="second", **booking,
                                                        **({"zusatzdokument": "extra", "titel": "title",
                                                            "auswahl": "marked"} if mod else {})))

        probe()
        probe(hire=True)
        probe(mod=True)
        for change in (dict(mod=True, mark="title"), dict(mod=True, code=100), dict(mod=True, tail=256), dict(mod=True, persisted=0),
                       dict(hire=True, days=1), dict(hire=True, paid=0), dict(hire=True, arrival=0),
                       dict(history=2), dict(first=1), dict(step=1280), dict(final="ledger_date"),
                       dict(pictures=("one", "one")), dict(reload=0),
                       dict(pictures=("one", "two", "blank", "blank")), dict(restored=4), dict(visited=0),
                       dict(order=14), dict(count=1), dict(count=41), dict(end=2), dict(page=0), dict(member=0), dict(moved=40),
                       dict(contact=2), dict(contract=3), dict(closed=7), dict(price=0), dict(term=1),
                       dict(pictures=("one", "two", "blank", "document", "document")),
                       dict(pictures=("one", "two", "blank", "document", "more", "wrong")),
                       dict(pictures=("one", "two", "blank", "document", "more", "document", "one", "logo", "first", "first")),
                       dict(pictures=("one", "two", "blank", "document", "more", "document", "three"))):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                probe(**change)

    def test_private_midnight_override_requires_day_boundary(self):
        with tempfile.TemporaryDirectory() as root:
            data = {}
            drive.midnight_settings(Path(root), data)
            value = (Path(root) / "Ja2_Options.Override").read_bytes()
            self.assertEqual(value, b"[Strategic Gamestart Settings]\nGAME_STARTING_TIME = 86399\n")
            self.assertEqual(data, {"Ja2_Options.Override": hashlib.sha256(value).hexdigest()})
            with self.assertRaises(FileExistsError):
                drive.midnight_settings(Path(root), data)
        campaign = drive.Campaign(Mock(), None, None, {})
        for start in (172799, 90000, 86399, 172798, 172800):
            campaign.next = Mock(side_effect=[
                dict(name="clock_start", rc=start), dict(name="clock_step", rc=start + 1),
                dict(name="clock_paused", rc=start + 1)])
            if start == 172799:
                campaign.world_clock(midnight=True)
            else:
                with self.assertRaises(RuntimeError):
                    campaign.world_clock(midnight=True)

    def test_team_sort_tracks_both_contracts_across_reversals(self):
        campaign = drive.Campaign(Mock(), None, None, {})
        campaign.proc.poll.return_value = None
        campaign.key = Mock()
        campaign.profiles = 17, 26
        events = []
        for method, reverse in ((1, 1), (1, 0), (2, 0), (3, 0), (4, 0), (5, 0), (5, 1), (5, 0), (6, 0), (0, 0)):
            day_first = method == 5 and not reverse
            events.extend([dict(name="team_sort", slot=method, rc=reverse, help=0),
                           dict(name="team_order", slot=26 if day_first else 17, rc=17 if day_first else 26),
                           dict(name="team_ids", slot=4 if day_first else 2, rc=2 if day_first else 4)])
        campaign.next = Mock(side_effect=events)
        campaign.team_sort()
        self.assertEqual([x.args[0] for x in campaign.key.call_args_list],
                         ["F2", "F2", "F3", "F4", "F5", "F6", "F6", "F6", "Alt+F1", "AltUp", "F1"])
        for index in range(len(events)):
            for field in ("rc", "slot"):
                bad = [row.copy() for row in events]
                bad[index][field] += 1
                campaign.next = Mock(side_effect=bad)
                with self.assertRaises(RuntimeError):
                    campaign.team_sort()

    def test_team_navigation_tracks_profiles_and_marks(self):
        for first in (0, 1):
            campaign = drive.Campaign(Mock(), None, None, {})
            campaign.key = Mock()
            events = []
            for row in ([1] if first else []) + [0, 1, 0, 1, 0, 1, 0]:
                events.extend([dict(name="nav_row", slot=row, rc=26 if row else 17),
                               dict(name="nav_mark", slot=1-row, rc=row)])
            campaign.next = Mock(side_effect=events)
            campaign.team_navigation((17, 26))
            self.assertEqual([x.args[0] for x in campaign.key.call_args_list],
                             (["Prior"] if first else []) + ["Next", "Prior", "Right", "Left", "Left", "Right"])
            for index in range(len(events)):
                for field in ("rc", "slot"):
                    bad = [row.copy() for row in events]
                    bad[index][field] += 1
                    campaign.next = Mock(side_effect=bad)
                    with self.assertRaises(RuntimeError):
                        campaign.team_navigation((17, 26))

    def test_team_panel_checks_both_marks_and_releases_keys(self):
        campaign = drive.Campaign(Mock(), None, None, {})
        campaign.proc.poll.return_value = None
        campaign.key = Mock()
        campaign.team_navigation = Mock()
        events = [dict(name="panel_name", slot=13, rc=54), dict(name="panel_job", slot=75, rc=54)]
        events.extend(dict(name="panel_mark", slot=a, rc=b)
                      for a, b in ((1, 1), (1, 0), (1, 1), (0, 0), (1, 1), (1, 0)))
        result = dict(name="panel_arrows", slot=75, rc=0)
        campaign.next = Mock(side_effect=events + [result])
        campaign.team_panel((17, 26))
        campaign.team_navigation.assert_called_once_with((17, 26))
        actions = [c.args[0] for c in campaign.key.call_args_list]
        self.assertEqual(actions[1::3], ["click-13-54"] * 3 + ["right-75-54"] * 2 + ["click-13-54"])
        self.assertEqual(actions[2::3], ["CtrlUp", "CtrlUp", "ShiftUp", "CtrlUp", "ShiftUp", "CtrlUp"])
        for i in range(len(events)):
            for field in ("rc", "slot"):
                bad = [row.copy() for row in events]
                bad[i][field] = -1
                campaign.next = Mock(side_effect=bad)
                campaign.key.reset_mock()
                with self.assertRaises(RuntimeError):
                    campaign.team_panel((17, 26))
                if i > 1:
                    self.assertEqual(campaign.key.call_args.args[0], actions[(i-2)*3+2])

        for broken in (dict(result, slot=73), dict(result, rc=1)):
            campaign.next = Mock(side_effect=events + [broken])
            with self.assertRaises(RuntimeError):
                campaign.team_panel((17, 26))

    def test_ledger_scenarios_do_not_depend_on_document_mod(self):
        for chosen in ((), ("messages",), ("hire",), ("hire", "team"), ("hire", "arrival_delay"),
                       ("hire", "first_sector", "time_button"), ("hire", "first_sector", "sector_save")):
            for mod in (False, True):
                options = SimpleNamespace(ledger=True, document_mod=mod, messages=False, hire=False,
                                          team=False, first_sector=False, time_button=False,
                                          sector_save=False, arrival_delay=False)
                for name in chosen:
                    setattr(options, name, True)
                prefix = ["--ledger", "--document-mod"] if mod else ["--ledger"]
                self.assertEqual(drive.ledger_options(options),
                                 prefix + ["--" + name.replace("_", "-") for name in chosen])

    @patch.object(drive, "ledger_crop")
    def test_message_scroll_checks_actual_ring_and_slider(self, crop):
        campaign = drive.Campaign(Mock(), None, None, {})
        campaign.key = Mock()
        events = [dict(name="msg_route", slot=1, rc=-1), dict(name="msg_route", slot=1, rc=208),
                  dict(name="msg_flow", slot=3, rc=260),
                  dict(name="msg_ready", slot=9, rc=255), dict(name="msg_start", slot=253, rc=243),
                  dict(name="msg_up", slot=710, rc=620), dict(name="msg_down", slot=710, rc=700),
                  dict(name="msg_track", slot=711, rc=630)]
        for index, offset, enabled in ((246, 48, 5), (245, 47, 7), (236, 46, 7), (237, 46, 7),
                                       (246, 48, 5), (0, 0, 6), (123, 24, 7), (246, 48, 5)):
            events.extend((dict(name="msg_state", slot=index, rc=offset),
                           dict(name="msg_ring", slot=(253+index) % 256, rc=enabled)))
        pictures = [0, 1, 2, 3, 0, 4, 5, 0]
        crop.side_effect = pictures
        campaign.next = Mock(side_effect=events)
        campaign.messages()
        self.assertEqual(campaign.message_rows, pictures)
        self.assertEqual([x.args[0] for x in campaign.key.call_args_list],
                         ["click-710-620", "right-710-620", "click-710-700", "right-710-700",
                          "click-711-632", "click-711-659", "click-711-686"])
        for bad in ([0] * 8, pictures[:-1] + [4]):
            crop.side_effect = bad
            campaign.next = Mock(side_effect=events)
            with self.assertRaises(RuntimeError):
                campaign.messages()
        for i in range(len(events)):
            for field in ("rc", "slot"):
                bad = [row.copy() for row in events]
                bad[i][field] += 2000 if bad[i]["name"] in ("msg_up", "msg_down", "msg_track") else 1
                crop.side_effect = pictures
                campaign.next = Mock(side_effect=bad)
                with self.assertRaises(RuntimeError):
                    campaign.messages()

    def test_first_sector_requires_compression_loading_and_display(self):
        campaign = drive.Campaign(Mock(), None, None, {})
        events = [dict(name="sector_" + label, slot=mode, rc=value) for label, mode, value in (
            ("ready", 0, 90000), ("notice", 0, 1), ("start", 2, 300), ("loaded", 901, 111600),
            ("contract", 1860, 11940), ("frame", 901, 1), ("squad", 0, 1), ("stable", 901, 1))]
        events[-2]["screen"] = events[-1]["screen"] = 5
        campaign.next = Mock(side_effect=events)
        campaign.key = Mock()
        campaign.first_sector()
        campaign.key.assert_called_once_with("space")
        campaign.key.reset_mock()
        for x, y in ((-1, 675), (785, 720), (785, 675)):
            campaign.next = Mock(side_effect=events[:1] + [dict(name="sector_button", slot=x, rc=y)] + events[1:])
            if x < 0 or y >= 720:
                with self.assertRaises(RuntimeError):
                    campaign.first_sector(True)
            else:
                campaign.first_sector(True)
        campaign.key.assert_called_once_with("click-785-675")
        for index in range(len(events)):
            for field in ("rc", "slot"):
                bad = [row.copy() for row in events]
                bad[index][field] += 1
                campaign.next = Mock(side_effect=bad)
                with self.assertRaises(RuntimeError):
                    campaign.first_sector()

    def test_sector_cross_requires_complete_load_and_tactical_frame(self):
        events = [dict(name=name, slot=slot, rc=1, screen=5, loop=i)
                  for i, (name, slot) in enumerate((
                      ("sector_load_table", 1), ("load_return", 0), ("load_fade", -1),
                      ("sector_frame", 901), ("sector_squad", 0), ("post_load", 901)))]

        def cycle(records):
            campaign = drive.Campaign(Mock(), None, None, {})
            campaign.next = Mock(side_effect=records)
            campaign.sector_after_load(cold=True)
            self.assertEqual(campaign.next.call_count, len(records))

        cycle(events)
        cycle(events[:2] + [events[3], events[2]] + events[4:])
        for index, field in ((0, "slot"), (0, "rc"), (1, "slot"), (1, "rc"), (2, "rc"),
                             (3, "slot"), (3, "screen"), (3, "rc"), (4, "slot"), (4, "rc"),
                             (5, "slot"), (5, "screen"), (5, "rc"), (5, "loop")):
            bad = [row.copy() for row in events]
            bad[index][field] = -1
            with self.subTest(index=index, field=field), self.assertRaises(RuntimeError):
                cycle(bad)
        with self.assertRaises(RuntimeError):
            cycle(events[:2] + [events[3]] + events[3:])

    def test_xml_post_tables_keep_untouched_fields_and_tail_bytes(self):
        faces = bytearray(b"\x00" * 1600)
        faces[1] = 127
        faces[12:14] = b"\x01\x00"
        final_faces = faces.copy()
        for i in range(2, 200):
            final_faces[8 * i + 4:8 * i + 6] = b"\xff\xff"
        stride = 5764
        empty = bytes(stride - 3) + b"\xff\xff\x01"
        last = bytearray(empty)
        last[0] = 254
        last[-4] = 7
        last[-3:-1] = b"\xfe\xff"
        tail = last.copy()
        tail[-3:-1] = b"\xff\xff"
        initial = faces + empty * 254 + last
        final = final_faces + last + empty * 253 + tail
        packet = bytes(initial + final)
        for reference in (None, packet):
            summary = xml_post.verify(packet, reference)
            self.assertEqual(summary["gesamtlaenge"], 2942840)
            self.assertEqual(summary["gesichtsindizes_geaendert"], 198)
            self.assertEqual((summary["belegt"], summary["verschoben"], summary["zurueckgesetzt"]), (1, 1, 1))
        for index in (4, 12, 1600, 1600 + 5760, len(final) - 4, len(final) - 2, len(final) - 1):
            altered = bytearray(packet)
            altered[len(initial) + index] ^= 1
            with self.assertRaises(RuntimeError):
                xml_post.verify(bytes(altered), None)
        for data, reference in ((packet[:-1], None), (packet + b"x", None), (packet, packet[:-1]),
                                (packet, packet[:-1] + b"X")):
            with self.assertRaises(RuntimeError):
                xml_post.verify(data, reference)

    def test_archive_mod_must_supply_all_positions_and_labels(self):
        from xml.etree import ElementTree

        with tempfile.TemporaryDirectory() as root:
            profile, config = Path(root), {}
            drive.archive_settings(profile, config)
            data = (profile / "TableData" / "OldAIMArchive.xml").read_bytes()
            self.assertEqual(config, {"TableData/OldAIMArchive.xml": hashlib.sha256(data).hexdigest()})
            with self.assertRaises(FileExistsError):
                drive.archive_settings(profile, {})
        table = bytearray(xml_post.ARCHIVE_SIZE)
        slots = []
        for record in ElementTree.fromstring(data):
            slot = int(record.findtext("uiIndex"))
            slots.append(slot)
            row = memoryview(table)[slot * xml_post.ARCHIVE_RECORD:(slot + 1) * xml_post.ARCHIVE_RECORD]
            row[0] = slot
            struct.pack_into("<h", row, len(row) - 3, int(record.findtext("FaceID")))
            off = 1
            for key, width in (("NickName", 160), ("Name", 160), ("Bio", 1120)):
                raw = record.findtext(key).encode("utf-32le")
                row[off:off + len(raw)] = raw
                off += width * 4
        self.assertEqual(slots, [254, *range(184, 1, -7)])
        slots.reverse()
        xml_post.check_archive_mod(table, slots)
        for wrong in (slots[:-1], list(range(28)), list(reversed(slots))):
            with self.assertRaises(RuntimeError):
                xml_post.check_archive_mod(table, wrong)
        for off in (0, 1, 641, 1281, xml_post.ARCHIVE_FACE_ID):
            table[254 * xml_post.ARCHIVE_RECORD + off] ^= 1
            with self.assertRaises(RuntimeError):
                xml_post.check_archive_mod(table, slots)
            table[254 * xml_post.ARCHIVE_RECORD + off] ^= 1

    def test_xml_post_requires_both_real_calls(self):
        names = {"ja2_text_xml_faces", "ja2_text_xml_archive"}
        rows = "\n".join(f"{name} 1 0" for name in sorted(names))
        calls.check_post_rows(calls.parse(rows, names))
        for target in names:
            for replacement in ("0 0", "2 0", "1 1"):
                changed = rows.replace(target + " 1 0", target + " " + replacement)
                with self.assertRaises(RuntimeError):
                    calls.check_post_rows(calls.parse(changed, names))

    def test_strip_agrees_byte_for_byte_with_first_run(self):
        event = dict(name="sector_scroll_strip", slot=2, rc=3)
        data = bytes(range(12))
        for reference in (None, data):
            self.assertEqual(metrics.verify_strip([event], data, reference),
                             dict(breite=2, hoehe=3, bytes=12, sha256=hashlib.sha256(data).hexdigest()))
        for events, pixels in (([], data), ([event, event], data), ([event], data[:-1]), ([event], data + b"x"),
                               ([event], bytes(12)), ([event], data[:-1] + b"x"),
                               ([dict(event, slot=1280)], bytes([1]) * 7680)):
            with self.assertRaises(RuntimeError):
                metrics.verify_strip(events, pixels, data)

    def test_sector_scroll_requires_one_confirmed_strip_then_idle(self):
        rows = [dict(name="sector_scroll" + suffix, slot=slot, rc=rc, presents=frame, screen=5)
                for suffix, slot, rc, frame in (("_from", 785, 385, 40), ("_strip", 40, 600, 43),
                                                 ("_hash", -1, 21, 43), ("", 795, 375, 43), ("_idle", 0, 1, 45))]
        campaign = drive.Campaign(Mock(), None, None, {})
        campaign.key = Mock()
        campaign.proc.poll.return_value = None
        campaign.next = Mock(side_effect=rows)
        campaign.sector_scroll()
        self.assertEqual([x.args[0] for x in campaign.key.call_args_list], ["RightDown", "RightUp"])
        for index, fields in ((1, dict(slot=0)), (1, dict(rc=721)), (1, dict(screen=9)),
                              (2, dict(name="sector_scroll")), (2, dict(slot=0, rc=0)),
                              (3, dict(presents=42)), (3, dict(slot=785)), (3, dict(rc=385)),
                              (4, dict(presents=43)), (4, dict(rc=0))):
            bad = [row.copy() for row in rows]
            bad[index].update(fields)
            campaign.next = Mock(side_effect=bad)
            campaign.key.reset_mock()
            with self.assertRaises(RuntimeError):
                campaign.sector_scroll()
            self.assertEqual([x.args[0] for x in campaign.key.call_args_list], ["RightDown", "RightUp"])

    def test_sector_save_requires_live_row_on_disk_and_after_fade(self):
        events = [dict(name=name, slot=slot, rc=rc, screen=5, loop=i)
                  for i, (name, slot, rc) in enumerate((
                      ("save_before", 0, -1), ("sector_save_table", 1, 1), ("save_return", 0, 1),
                      ("quick_load", -1, 1), ("load_before", 0, -1), ("sector_load_table", 1, 1),
                      ("load_return", 0, 1), ("load_fade", -1, 1), ("sector_squad", 0, 1),
                      ("post_load", 901, 1)))]

        def cycle(rows, after="same", x=2, y=505):
            campaign = drive.Campaign(Mock(), None, None, {})
            campaign.next = Mock(side_effect=[dict(name="sector_arrival", slot=901, rc=1),
                                              dict(name="sector_message", slot=x, rc=y, screen=5),
                                              dict(name="sector_control", slot=901, rc=1), *rows])
            campaign.key = Mock()
            campaign.proc.poll.return_value = None
            with patch.object(drive, "quicksave", side_effect=["same", after]):
                campaign.sector_save(Path("profile"))
            return [call.args[0] for call in campaign.key.call_args_list]

        self.assertEqual(cycle(events), ["Escape", "Alt+s", "AltUp", "Alt+l", "AltUp"])
        for x, y in ((-1, 505), (2, -1), (2, 720)):
            with self.assertRaises(RuntimeError):
                cycle(events, x=x, y=y)
        for index, field in ((0, "slot"), (1, "slot"), (1, "rc"), (2, "rc"), (3, "rc"),
                             (4, "slot"), (5, "rc"), (5, "slot"), (6, "rc"), (7, "rc"),
                             (8, "slot"), (9, "slot"), (9, "rc"), (9, "screen"), (9, "loop")):
            bad = [row.copy() for row in events]
            bad[index][field] = 0 if bad[index][field] else 1
            with self.subTest(index=index, field=field), self.assertRaises(RuntimeError):
                cycle(bad)
        with self.assertRaises(RuntimeError):
            cycle(events, "different")

    def test_player_pause_requires_mask_hold_and_release(self):
        campaign = drive.Campaign(Mock(), None, None, {})
        events = [dict(name="clock_start", rc=90000), dict(name="clock_step", rc=90001),
                  dict(name="clock_paused", rc=90001), dict(name="clock_mask", slot=1, rc=90001),
                  dict(name="clock_frozen", slot=1, rc=90001), dict(name="clock_unmask", slot=0, rc=90001)]
        campaign.next = Mock(side_effect=events)
        campaign.key = Mock()
        campaign.world_clock(player_pause=True)
        self.assertEqual([item.args for item in campaign.key.call_args_list], [("Pause",), ("Pause",)])
        for index in (3, 4, 5):
            for field in ("rc", "slot", "name"):
                bad = [row.copy() for row in events]
                bad[index][field] = -1
                campaign.next = Mock(side_effect=bad)
                with self.assertRaises(RuntimeError):
                    campaign.world_clock(player_pause=True)

    def test_world_clock_requires_single_step_and_pause(self):
        campaign = drive.Campaign(Mock(pid=17), "window", None, {})

        def probe(start=86400, step=86401, after=86401, label="clock_step"):
            campaign.next = Mock(side_effect=[
                dict(name="clock_start", rc=start), dict(name=label, rc=step),
                dict(name="clock_paused", rc=after)])
            campaign.world_clock()

        probe()
        for change in (dict(start=-1), dict(step=86400), dict(step=86402),
                       dict(after=86402), dict(label="clock_failed")):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                probe(**change)

    def test_mail_panel_requires_anchor_and_both_full_borders(self):
        image = bytearray(drive.MENU_BYTES)
        box = (397, 519, 96, 18)
        x, y, w, h = box

        def put(i, j, color):
            start = ((y+j)*1280+x+i)*3
            image[start:start+3] = bytes(((color >> 8) & 248, (color >> 3) & 252, (color & 31) << 3))

        for j in range(h):
            for i in range(w):
                if (i in (1, w-1) or j in (1, h-1)) and i >= 1 and j >= 1:
                    put(i, j, 0x41c1)
                if (i in (0, w-2) or j in (0, h-2)) and i <= w-2 and j <= h-2:
                    put(i, j, 0xe62b)
        self.assertEqual(drive.mail_panel(image, 387, 537), box)
        self.assertEqual(len(drive.panel_crop(image, box)), 5184)
        self.assertIsNone(drive.mail_panel(image, 388, 537))
        self.assertIsNone(drive.mail_panel(image, 387, 536))
        for i, j, color in ((25, 0, 0xe62b), (w-2, 4, 0xe62b), (1, 4, 0x41c1), (12, h-1, 0x41c1)):
            put(i, j, 0)
            self.assertIsNone(drive.mail_panel(image, 387, 537))
            put(i, j, color)
        with self.assertRaises(RuntimeError):
            drive.panel_crop(image, (0, -1, 8, 8))

    def test_wheel_pair_checks_code_order_and_delta(self):
        campaign = drive.Campaign(Mock(pid=17), "window", None, {})
        campaign.key = Mock()
        up = dict(name="wheel", slot=2048, rc=1, help=0)
        down = dict(name="wheel", slot=4096, rc=-1, help=0)
        campaign.next = Mock(side_effect=[up, down])
        campaign.wheel_pair()
        self.assertEqual([x.args[0] for x in campaign.key.call_args_list], ["wheel-up", "wheel-down"])
        for events in ([down, up], [up, up], [up, dict(down, rc=1)], [dict(up, slot=8), down]):
            campaign.next = Mock(side_effect=events)
            with self.assertRaises(RuntimeError):
                campaign.wheel_pair()

    def test_mail_panel_rejects_missing_restoration(self):
        campaign = drive.Campaign(Mock(pid=17), "window", None, {})
        campaign.key = Mock()
        campaign.expect = Mock(side_effect=[dict(slot=387, rc=537, presents=10), dict(presents=11)])
        with patch.object(drive.sp, "check_output", side_effect=[b"old", b"shown"]+[b"mutated"]*5), \
                patch.object(drive, "mail_panel", return_value=(397, 519, 96, 18)), \
                patch.object(drive, "panel_crop", side_effect=lambda image, box: image), \
                self.assertRaisesRegex(RuntimeError, "Hintergrund"):
            campaign.hover_mail(dict(slot=395, rc=542))


    def test_original_menu_requires_two_matching_reference_frames_and_clean_exit(self):
        image = b"abc" * 7
        expected = hashlib.sha256(image).hexdigest()
        for rc in (0, 3):
            process = Mock(pid=17)
            process.poll.return_value = None
            process.wait.return_value = rc
            trial = drive.Campaign(process, "window", None, {})
            trial.key = Mock()
            with patch.object(drive, "MENU_BYTES", len(image)), patch.object(drive.time, "sleep"), \
                    patch.object(drive.sp, "check_output", side_effect=[image, b"xyz" * 7, image, image]) as capture:
                if rc == 0:
                    trial.original_menu(expected)
                    self.assertEqual(trial.menu_sha256, expected)
                else:
                    with self.assertRaises(RuntimeError):
                        trial.original_menu(expected)
                self.assertEqual(capture.call_count, 4)
                self.assertEqual([c.args[0] for c in trial.key.call_args_list], ["focus", "close"])

    def test_menu_differs_with_save_but_must_match_between_backends(self):
        hashes = {}
        for side in ("cpp", "rust"):
            metrics.verify_menu(hashes, False, side, "a" * 64)
        with self.assertRaisesRegex(RuntimeError, "Gleiches Menübild"):
            metrics.verify_menu(hashes, True, "cold", "a" * 64)
        for side in ("rust", "cpp"):
            metrics.verify_menu(hashes, True, side, "b" * 64)
        for cold in (False, True):
            for value in ("c" * 64, "a" * 63, "x" * 64, None):
                with self.assertRaises(RuntimeError):
                    metrics.verify_menu(hashes, cold, "other", value)

    def test_menu_requires_two_matching_full_frames(self):
        frame = bytes(range(256)) * (drive.MENU_BYTES // 256)
        other = b"\x01" + frame[1:]
        capture = Mock(side_effect=[other, frame, frame])
        self.assertEqual(drive.menu_digest(capture), hashlib.sha256(frame).hexdigest())
        self.assertEqual(capture.call_count, 3)
        for data in ([frame[:-1]], [frame, other, frame, other, frame], [bytes(drive.MENU_BYTES)] * 2,
                     [b"\x01\x12\x23" * (drive.MENU_BYTES // 3)] * 2):
            with self.assertRaises(RuntimeError):
                drive.menu_digest(Mock(side_effect=data))

    def trace(self):
        labels = ("start", "menu", "menu_start", "menu_end", "new", "options", "confirm", "laptop",
                  "laptop_ready", "laptop_escape", "dismissed", "laptop_escape", "leave",
                  "map", "map_ready", "map_start", "map_end", "end")
        trace = []
        frames = []
        ns = 0
        count = 0
        for label in labels:
            if label.endswith("_end"):
                ns += 512_000_000
                count += 512
            else:
                ns += 1_000_000
                count += 1
            if label.endswith("_start"):
                frames.extend(ns + i * 1_000_000 for i in range(513))
            e = dict.fromkeys(drive.FIELDS, 0)
            e.update(name=label, ns=ns, cpu_ns=ns // 2, received_ns=ns + 500, rss_kib=100,
                     loop=count, presents=count)
            trace.append(e)
        return dict(events=trace, frames_ns=frames)

    def test_idle_time_and_dismissed_dialog_excluded(self):
        result = metrics.summarize(self.trace(), True, False)
        self.assertEqual(result["to_map_active_ms"], 5)
        self.assertEqual(result["to_map_elapsed_ms"], 524)
        self.assertGreater(result["to_map_ready_elapsed_ms"], result["to_map_elapsed_ms"])
        self.assertEqual(result["phases"]["map"]["loops"], 2)
        self.assertEqual(result["menu"]["fps"], 1000)

    def test_percentiles_keep_long_frames(self):
        times = [sum(range(i + 1)) * 1_000_000 for i in range(513)]
        result = metrics.frames(times)
        self.assertEqual((result["median_ms"], result["p95_ms"], result["p99_ms"]), (256.5, 487, 507))
        with self.assertRaises(RuntimeError):
            metrics.frames(times[:-1])
        times[70] = times[69]
        with self.assertRaises(RuntimeError):
            metrics.frames(times)

    def test_reject_incomplete_or_disjoint_samples(self):
        for mutate in ("foreign", "failed", "shifted", "switched", "aborted"):
            data = self.trace()
            if mutate == "foreign":
                data["events"][3]["presents"] += 1
            if mutate == "failed":
                data["events"][-1]["failed"] = 1
            if mutate == "shifted":
                data["frames_ns"][0] += 100
            if mutate == "switched":
                data["events"][11]["name"] = "dismissed"
            if mutate == "aborted":
                data["events"].pop()
            with self.subTest(case=mutate), self.assertRaises(RuntimeError):
                metrics.summarize(data, True, False)

    def test_measurement_off_and_missing_saves(self):
        data = self.trace()
        data["frames_ns"] = []
        with self.assertRaises(RuntimeError):
            metrics.summarize(data, False, False)
        for event in data["events"]:
            event.update(ns=0, cpu_ns=0, rss_kib=0)
        self.assertNotIn("menu", metrics.summarize(data, False, False))
        with self.assertRaises(RuntimeError):
            metrics.summarize(data, False, True)

    def test_repeated_regression_includes_lower_fps(self):
        reference = {"menu.fps": 100, "peak_rss_kib": 100, "phase.map_ms": 100}
        worse = {"menu.fps": 89, "peak_rss_kib": 111, "phase.map_ms": 110}
        pair = reference, worse
        self.assertFalse(any(row["warning"] for row in metrics.compare([pair]).values()))
        result = metrics.compare([pair, pair, (reference, reference)])
        self.assertTrue(result["menu.fps"]["warning"])
        self.assertTrue(result["peak_rss_kib"]["warning"])
        self.assertFalse(result["phase.map_ms"]["warning"])
        self.assertEqual(result["menu.fps"]["change_pct"], -11)

    def test_state_digest_includes_all_three_filters_and_ignores_timing(self):
        trace = self.trace()["events"]
        expected = metrics.state_digest(trace)
        trace[-2].update(ns=999, cpu_ns=999, loop=999)
        self.assertEqual(expected, metrics.state_digest(trace))
        for key in ("team", "mine", "town", "slot", "rc", "help", "screen"):
            with self.subTest(field=key), patch.dict(trace[-2], {key: 1}):
                self.assertNotEqual(expected, metrics.state_digest(trace))


class CampaignTests(unittest.TestCase):
    @patch.object(drive, "ledger_crop")
    def test_flower_gallery(self, capture):
        def event(name, x, y, frame):
            return dict(name="flower_" + name, slot=x, rc=y, help=0, presents=frame)

        events = [event(n, 30 + i, 40, 10 + i) for i, n in enumerate(("browser", "link", "open"))]
        rows, keys = [], ["click-30-40", "click-31-40", "click-32-40"]
        for p, (start, count) in enumerate(((0, 3), (3, 3), (6, 3), (9, 1), (6, 3))):
            frame = 13 + p
            events.append(event("page", start, count, frame))
            keys.append("move-4-4")
            for i in range(count):
                y = 150 + 112 * i
                events.append(event("image", 460, y, frame))
                rows.append([460, y, 60, 70, f"{start + i:064x}"])
            if p < 4:
                x = 510 if p == 3 else 710
                events.append(event("turn", x, 520, frame))
                keys.append(f"click-{x}-520")

        def visit(source, data):
            campaign = drive.Campaign(Mock(), None, None, {})
            campaign.key = Mock()
            campaign.next = Mock(side_effect=source)
            capture.reset_mock(side_effect=True)
            capture.side_effect = [r[4] for r in data]
            campaign.flower_gallery()
            self.assertEqual([c.args[0] for c in campaign.key.call_args_list], keys)
            self.assertEqual([c.args[1] for c in capture.call_args_list], [tuple(r[:4]) for r in rows])
            return dict(events=source, flower_images=campaign.flower_images)

        trace = visit(events, rows)
        self.assertEqual(trace["flower_images"], rows)
        self.assertIs(metrics.verify_flower_gallery(trace), trace["flower_images"])
        for i, change in ((0, dict(slot=1280)), (1, dict(presents=10)), (3, dict(rc=2)),
                          (4, dict(help=1)), (5, dict(rc=261)), (7, dict(presents=14)),
                          (8, dict(presents=13)), (12, dict(name="flower_open"))):
            with self.subTest(i=i, change=change), patch.dict(events[i], change):
                with self.assertRaises(RuntimeError):
                    visit(events, rows)
                with self.assertRaises(RuntimeError):
                    metrics.verify_flower_gallery(trace)
        for data in (rows[:-1], [[460, 150, 61, 70, rows[0][4]], *rows[1:]],
                     *([*rows[:i], [*rows[i][:4], h], *rows[i + 1:]] for i, h in
                       ((0, "A" * 64), (1, rows[0][4]), (12, "f" * 64)))):
            with self.subTest(length=len(data), first=data[0]), self.assertRaises(RuntimeError):
                metrics.verify_flower_gallery(dict(events=events, flower_images=data))
        for source in (events[:-1], events + [events[-1]]):
            with self.assertRaises(RuntimeError):
                metrics.verify_flower_gallery(dict(events=source, flower_images=rows))


    @patch.object(drive, "ledger_crop")
    def test_imp_page_needs_all_four_visible_labels_and_fresh_input(self, capture):
        events = [dict(name="imp_" + name, slot=x, rc=y, help=0, presents=min(i, 9) + 10)
                  for i, (name, x, y) in enumerate([
                      ("browser", 387, 232), ("link", 481, 286), ("home", 0, 1),
                      *(("typed", n, -1) for n in range(1, 7)), ("ready", 15, 4),
                      *(("label", x, 451) for x in (696, 816, 456, 576))])]
        values = [hashlib.sha256(bytes([i])).hexdigest() for i in range(4)]

        def visit():
            campaign = drive.Campaign(Mock(), None, None, {})
            campaign.key = Mock()
            campaign.next = Mock(side_effect=events)
            capture.side_effect = values
            campaign.imp_page()
            self.assertEqual([call.args[0] for call in campaign.key.call_args_list],
                             ["click-387-232", "click-481-286", *"xep624", "Return", "move-4-4"])
            return dict(events=events, imp_labels=campaign.imp_labels)

        trace = visit()
        self.assertEqual([label[4] for label in metrics.verify_imp_page(trace)], values)
        for i, change in ((2, dict(rc=0)), (4, dict(slot=1)), (9, dict(slot=7)), (9, dict(rc=3)),
                          (10, dict(slot=-1)), (10, dict(rc=703)), (11, dict(slot=1186))):
            with self.subTest(i=i, change=change), patch.dict(events[i], change), self.assertRaises(RuntimeError):
                visit()
        for i, change in ((4, dict(presents=13)), (9, dict(slot=14)), (10, dict(presents=23)),
                          (11, dict(slot=696)), (13, dict(name="imp_line_mismatch"))):
            with self.subTest(i=i, change=change), patch.dict(events[i], change), self.assertRaises(RuntimeError):
                metrics.verify_imp_page(trace)
        for key, value in ((0, 500), (2, 94), (4, "bad"), (4, values[1])):
            labels = [row.copy() for row in trace["imp_labels"]]
            labels[0][key] = value
            with self.assertRaises(RuntimeError):
                metrics.verify_imp_page(dict(trace, imp_labels=labels))
        with self.assertRaises(RuntimeError):
            metrics.verify_imp_page(dict(trace, imp_labels=trace["imp_labels"][:-1]))

    def test_mail_action_changes_one_message_and_load_restores_all_flags(self):
        events = []

        def append(names, read, fresh):
            events.extend(dict(name=name, ids=31, read=read, fresh=fresh, slot=4 if name == "mail_open" else -1)
                          for name in names.split())

        append("map_ready save_before save_return inbox mail_click", 15, 31)
        append("mail_open mail_closed", 31, 31)
        append("map_ready load_before", 31, 0)
        append("load_return post_load inbox mail_click", 15, 31)
        append("mail_open mail_closed", 31, 31)
        append("map_ready", 31, 0)
        for _ in range(2):
            append("save_before save_return load_before load_return post_load", 31, 0)
        metrics.verify_mail(events, cold=False)
        changed = [dict(e) for e in events]
        for event in changed[7:9]:
            event.update(ids=15, read=15)
        changed[7:7] = [dict(name="mail_cancelled", ids=31, read=31, fresh=31, slot=4),
                        dict(name="mail_removed", ids=15, read=15, fresh=15, slot=4)]
        metrics.verify_mail(changed, cold=False, delete=True)
        for i, key, value in ((7, "ids", 15), (8, "read", 31), (8, "slot", 3), (10, "ids", 31), (11, "ids", 15)):
            with self.subTest(i=i, key=key), patch.dict(changed[i], {key: value}), self.assertRaises(RuntimeError):
                metrics.verify_mail(changed, cold=False, delete=True)
        for i, key, value in ((0, "ids", 15), (3, "read", 31), (4, "read", 31), (5, "slot", 3),
                              (5, "read", 15), (6, "fresh", 0), (7, "fresh", 31), (8, "read", 15),
                              (9, "read", 31), (10, "fresh", 0), (13, "slot", 2), (16, "fresh", 1),
                              (-1, "read", 15)):
            with self.subTest(i=i, key=key), patch.dict(events[i], {key: value}), self.assertRaises(RuntimeError):
                metrics.verify_mail(events, cold=False)
        with self.assertRaisesRegex(RuntimeError, "Unvollständige Postfachprobe"):
            metrics.verify_mail(events[:12] + events[13:], cold=False)

    def test_cold_mail_starts_empty_and_preserves_read_state_after_fade(self):
        events = [dict(name="load_before", ids=0, read=0, fresh=0)]
        events.extend(dict(name=name, ids=31, read=31, fresh=0)
                      for name in ("load_return", "map_ready", "post_load"))
        metrics.verify_mail(events, cold=True)
        for i, key, value in ((0, "ids", 31), (1, "read", 15), (2, "fresh", 31), (3, "ids", 30)):
            with self.subTest(i=i, key=key), patch.dict(events[i], {key: value}), self.assertRaises(RuntimeError):
                metrics.verify_mail(events, cold=True)

    @patch.object(drive, "ledger_crop")
    def test_inbox_sort_requires_two_fresh_opposite_views(self, capture):
        for direction, advance, same, success in ((0, 1, False, True), (1, 1, False, False),
                                                  (0, 0, False, False), (0, 1, True, False)):
            capture.side_effect = ("first", "first" if same else "second")
            campaign = drive.Campaign(Mock(), None, None, {"JA2_TEST_MAIL_HELP": "1"})
            campaign.key = Mock()
            campaign.hover_mail = Mock()
            campaign.leave_laptop = Mock()
            labels = ("laptop", "laptop_ready", "inbox", "mail_click", "mail_open",
                      "letter_text", "letter_bounds", "mail_button", "mail_closed", "subject_button", "subject_order",
                      "subject_button", "subject_order")
            events = [dict(name=name, slot=10, rc=1, help=0, presents=i)
                      for i, name in enumerate(labels)]
            events[-1].update(rc=direction, presents=events[-2]["presents"] + advance)
            campaign.next = Mock(side_effect=events)
            if success:
                campaign.open_mail()
                campaign.leave_laptop.assert_called_once()
                self.assertEqual(campaign.subject_rows, ["first", "second"])
            else:
                with self.assertRaises(RuntimeError):
                    campaign.open_mail()
                campaign.leave_laptop.assert_not_called()

    def test_mail_open_requires_new_present(self):
        campaign = drive.Campaign(Mock(), None, None, {"JA2_TEST_MAIL": "1"})
        campaign.key = Mock()
        campaign.next = Mock(side_effect=[
            {"name": "laptop"}, {"name": "laptop_ready"},
            {"name": "inbox", "slot": 395, "rc": 542, "presents": 100, "help": 0},
            {"name": "mail_click", "help": 0},
            {"name": "mail_open", "presents": 100, "help": 0}])
        with self.assertRaisesRegex(RuntimeError, "Kein neues Bild"):
            campaign.open_mail()
        self.assertEqual([c.args[0] for c in campaign.key.call_args_list], ["l", "click-395-542"])

    def test_only_unique_private_slot_is_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp)
            other = profile / "Temp/QuickSave.sav"
            other.parent.mkdir()
            other.write_bytes(b"synthetic")
            with self.assertRaises(RuntimeError):
                drive.quicksave(profile)
            slot = profile / drive.SLOT
            slot.parent.mkdir()
            slot.write_bytes(b"new")
            with self.assertRaises(RuntimeError):
                drive.quicksave(profile)
            other.unlink()
            self.assertEqual(drive.quicksave(profile)[0], slot)
            slot.unlink()
            slot.symlink_to(profile / "file")
            (profile / "file").write_bytes(b"synthetic")
            with self.assertRaises(RuntimeError):
                drive.quicksave(profile)

    def test_alt_released_on_missing_acknowledgement(self):
        campaign = drive.Campaign(Mock(), None, None, {})
        campaign.proc.poll.return_value = None
        campaign.key = Mock()
        campaign.next = Mock(return_value={"name": "other"})
        with self.assertRaises(RuntimeError):
            campaign.shortcut("l", "quick_load")
        self.assertEqual([c.args[0] for c in campaign.key.call_args_list], ["Alt+l", "AltUp"])

    def test_missing_unpause_is_not_a_valid_load_fade(self):
        campaign = drive.Campaign(Mock(), None, None, {})
        campaign.next = Mock(return_value={"name": "missing_unpause", "rc": 1})
        with self.assertRaises(RuntimeError):
            campaign.expect("load_fade", rc=1)


class ReadHeaderAbiTests(unittest.TestCase):
    def test_missing_consumer_is_rejected_by_regular_entry(self):
        import runpy
        entry = runpy.run_path(str(Path(__file__).with_name("playtest.py")))["parse_regular_calls"]
        base = RegularScanCountsTests.data()
        names = {"ja2_save_scan", "ja2_platform_boot", "ja2_platform_menu_frame",
                 "ja2_save_read_header", "ja2_save_header"}
        events = [{"name": name} for name in ("quick_load", "quick_load", "load_screen")]
        for total, bad, accepted in [(1,0,True), (2,0,True), (0,0,False), (1,1,False)]:
            data = base + f"\nja2_save_read_header {total} {bad} 1 1\nja2_save_header 1 0"
            if accepted:
                self.assertEqual(entry(data, names, events)["ja2_save_read_header"]["aufrufe"], total)
            else:
                with self.assertRaises(RuntimeError):
                    entry(data, names, events)

    def test_regular_header_conservation_and_load_minima(self):
        import runpy
        entry = runpy.run_path(str(Path(__file__).with_name("playtest.py")))["parse_regular_calls"]
        cold = [{"name": n} for n in ("load_screen", "save_page", "save_page", "load_before")]
        cold.append({"name":"load_return", "rc":1})
        quick = [{"name": "quick_load", "rc": 1} for _ in range(3)]
        names = {"ja2_save_scan", "ja2_platform_boot", "ja2_platform_menu_frame",
                 "ja2_save_read_header", "ja2_save_slot", "ja2_save_header", "ja2_save_version"}
        def data(read, slot, checked, validate, success, version, lists=4, bad_slot=0, bad_header=0, bad_version=0):
            return RegularScanCountsTests.data(lists) + (
                f"\nja2_save_read_header {read} 0 {validate} {success}"
                f"\nja2_save_slot {slot} {bad_slot}\nja2_save_header {checked} {bad_header}"
                f"\nja2_save_version {version} {bad_version}")
        for args in [(8,8,8,8,8,1),(9,9,8,8,8,1),(2,2,1,1,1,1),(1,1,1,1,1,1)]:
            entry(data(*args), names, cold)
        for args in [(9,8,8,8,8,1),(0,8,0,0,0,0),(0,0,0,0,0,0),
                     (8,8,8,7,7,1),(8,8,7,8,8,1),(1,1,1,1,0,1),
                     (1,1,1,1,1,0)]:
            with self.subTest(args=args), self.assertRaises(RuntimeError):
                entry(data(*args), names, cold)
        entry(data(4,4,4,4,4,1), names, quick)
        with self.assertRaises(RuntimeError):
            entry(data(3,3,3,3,3,1), names, quick)  # quick and version need separate heads
        for key in ("bad_slot", "bad_header", "bad_version"):
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                entry(data(8,8,8,8,8,1,**{key:1}), names, cold)
        entry(data(0,0,0,0,0,0,lists=1), names, [])  # empty menu
        entry(data(1,1,0,0,0,0,lists=1), names, [])  # failure before Validate
        entry(data(0,0,0,0,0,0,lists=2), names, [{"name":"load_screen"}])
        entry(data(0,0,0,0,0,0,lists=2), names, [{"name":"quick_load","rc":0}])
        entry(data(1,1,0,0,0,0,lists=2), names,
              [{"name":"load_screen"},{"name":"load_before"},{"name":"load_return","rc":0}])
        # Existing scan-only subsets remain valid.
        entry(RegularScanCountsTests.data(), names - {"ja2_save_read_header", "ja2_save_slot", "ja2_save_header", "ja2_save_version"}, cold)

    def test_header_wrapper_observes_arguments_order_and_result(self):
        with tempfile.TemporaryDirectory() as folder:
            header = Path(folder) / "ja2_save.h"
            header.write_text("uint32_t ja2_save_read_header(uint32_t size, struct Ja2ReadHeaderHost host);\n")
            generated = calls.source([header], {"ja2_save_read_header"}, subset=True)
            self.assertIn('#include "read_header_calls.h"', generated)
            self.assertIn("read_header(size, host)", generated)
            self.assertIn("__real_ja2_save_read_header(size, read_header.host())", generated)
            self.assertIn("!read_header.valid(observed)", generated)


class PoolCaptureCallsTests(unittest.TestCase):
    def test_pool_wrapper_and_zero_activity(self):
        name = "ja2_save_pool_capture"
        with tempfile.TemporaryDirectory() as folder:
            header = Path(folder) / "ja2_save.h"
            header.write_text("uint32_t ja2_save_pool_capture(uint8_t slot, struct Ja2PoolCaptureHost host);\n")
            generated = calls.source([header], {name}, subset=True)
            self.assertIn('#include "pool_capture_calls.h"', generated)
            self.assertIn("__real_ja2_save_pool_capture(slot, pool_capture.host())", generated)
            self.assertIn("!pool_capture.valid(observed)", generated)
        self.assertEqual(calls.parse(name + " 0 0", {name})[name]["aufrufe"], 0)
        self.assertEqual(calls.parse(name + " 2 0", {name})[name]["aufrufe"], 2)
        with self.assertRaises(RuntimeError):
            calls.parse(name + " 2 1", {name})


class ScanAbiTests(unittest.TestCase):
    def test_scan_wrapper_forwards_through_observed_host(self):
        with tempfile.TemporaryDirectory() as folder:
            header = Path(folder) / "ja2_save.h"
            header.write_text("uint32_t ja2_save_scan(uint8_t mode, uint16_t start, uint16_t rows, struct Ja2ScanHost host);\n")
            generated = calls.source([header], {"ja2_save_scan"}, subset=True)
            self.assertIn('#include "scan_calls.h"', generated)
            self.assertIn("scan(mode, start, rows, host)", generated)
            self.assertIn("__real_ja2_save_scan(mode, start, rows, scan.host())", generated)
            self.assertIn("!scan.matches(observed)", generated)


class RegularScanCountsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import runpy
        cls.entry = staticmethod(runpy.run_path(str(Path(__file__).with_name("playtest.py")))["parse_regular_calls"])

    @staticmethod
    def data(lists=4, exists=1, status=0, boot=1, menu=0):
        def line(name, actions):
            return f"{name} {sum(actions)} 0 " + " ".join(map(str, actions))
        return "\n".join((
            f"ja2_save_scan {lists+exists} {status} {lists} {exists}",
            line("ja2_platform_boot", [0, 0, 0, 0, boot, 0, 0]),
            line("ja2_platform_menu_frame", [0]*8 + [menu] + [0]*7)))

    def evaluate(self, data, events):
        return self.entry(data, {"ja2_save_scan", "ja2_platform_boot", "ja2_platform_menu_frame"},
                          [{"name": name} for name in events])

    def test_supported_regular_traces(self):
        for events, count in [(["quick_load", "quick_load", "load_screen"], 4),
                              (["load_screen", "save_page", "save_page"], 4),
                              (["quick_load"], 2)]:
            with self.subTest(events=events):
                self.assertEqual(self.evaluate(self.data(count), events)["ja2_save_scan"]["liste"], count)
        self.evaluate(self.data(4, boot=0, menu=1), ["load_screen", "save_page", "save_page"])

    def test_actual_launch_rejects_missing_scan_before_downstream_checks(self):
        import json
        import runpy
        from contextlib import ExitStack
        module = runpy.run_path(str(Path(__file__).with_name("playtest.py")))
        launch = module["launch"]
        globals_ = launch.__globals__
        class Args:
            rust_calls = True
            loading_stretch = None
            def __getattr__(self, name):
                return False
        class ReachedNextCheck(Exception):
            pass
        for healthy in (True, False):
            with tempfile.TemporaryDirectory() as folder, ExitStack() as stack:
                root = Path(folder)
                trace = dict(events=[{"name": n} for n in ("quick_load", "quick_load", "load_screen")],
                             fades=[], spielstart=[[0]], videoplayer=[], bink_ablauf=[],
                             rust_calls=self.data() if healthy else self.data(0, 0))
                runner = Mock(side_effect=lambda *a, **k: (root / "synthetic.json").write_text(json.dumps(trace)))
                runner.path, runner.args, runner.info = root, Args(), {}
                runner.loading_data, runner.playlist_data, runner.xml_tables = {}, b"", b""
                runner.progress_data = {}
                for key, method, result in [("playlist", "verify", (b"", [])), ("loading", "verify", {}),
                        ("xml_post", "verify", {}), ("intro", "verify", {}), ("player", "verify", {}),
                        ("bink", "verify", {}), ("bink", "verify_audio", None), ("smkplay", "verify", {}),
                        ("menu", "verify", []), ("menu", "stable", {}), ("menu", "verify_widgets", {}),
                        ("progress", "verify", ([], {}))]:
                    stack.enter_context(patch.object(globals_[key], method, return_value=result))
                stack.enter_context(patch.dict(globals_, {
                    "ledger_options": lambda args: [], "fade_sequence": lambda *a, **k: [],
                    "all_adapters": lambda profiles: {"synthetic": {"ja2_save_scan", "ja2_platform_boot", "ja2_platform_menu_frame"}},
                    "check_audio_rows": Mock(side_effect=ReachedNextCheck)}))
                if healthy:
                    with self.assertRaises(ReachedNextCheck):
                        launch(runner, {"rust": []}, "rust", "synthetic", [])
                else:
                    with self.assertRaisesRegex(RuntimeError, "Spielstandsuchen"):
                        launch(runner, {"rust": []}, "rust", "synthetic", [])
                runner.assert_called_once()  # Nur Testdouble: kein Prozess oder Spiel gestartet.

    def test_missing_extra_swapped_zero_and_bad_callback(self):
        events = ["quick_load", "quick_load", "load_screen"]
        for lists, exists, status in [(3,1,0),(5,1,0),(4,0,0),(4,2,0),(1,4,0),(0,0,0),(4,1,1)]:
            with self.subTest(lists=lists, exists=exists, status=status), self.assertRaises(RuntimeError):
                self.evaluate(self.data(lists, exists, status), events)
        with self.assertRaises(RuntimeError):
            self.evaluate(self.data(4, boot=0), events)
        with self.assertRaises(RuntimeError):
            self.evaluate(self.data().replace("ja2_save_scan 5 0", "ja2_save_scan 5"), events)
        with self.assertRaises(RuntimeError):
            self.evaluate("\n".join(self.data().splitlines()[1:]), events)
        self.evaluate(self.data(), events)



class LatePoolObserverTests(unittest.TestCase):
    def test_late_host_is_forwarded_and_checked(self):
        with tempfile.TemporaryDirectory() as folder:
            header=Path(folder)/"ja2_save.h"
            header.write_text("uint32_t ja2_save_late_pool(struct Ja2LatePoolHost host);\n")
            generated=calls.source([header],{"ja2_save_late_pool"},subset=True)
            self.assertIn('#include "late_pool_calls.h"',generated)
            self.assertIn('__real_ja2_save_late_pool(late_pool.host())',generated)
            self.assertIn('!late_pool.valid(observed)',generated)


class HeldPoolObserverTests(unittest.TestCase):
    def test_held_host_is_forwarded_and_checked(self):
        with tempfile.TemporaryDirectory() as folder:
            header=Path(folder)/"ja2_save.h"
            header.write_text("uint32_t ja2_save_held_pool(bool selected, uint32_t version, bool empty, struct Ja2HeldPoolHost host);\n")
            generated=calls.source([header],{"ja2_save_held_pool"},subset=True)
            self.assertIn('#include "held_pool_calls.h"',generated)
            self.assertIn('__real_ja2_save_held_pool(selected, version, empty, held_pool.host())',generated)
            self.assertIn('!held_pool.valid(observed)',generated)




class LaunchReportTests(unittest.TestCase):
    def test_only_counted_three_item_scene_requires_debug(self):
        import io
        import runpy
        main = runpy.run_path(str(Path(__file__).with_name("playtest.py")))["main"]
        base = ["playtest.py", "gesamt", "--sector-cross", "--rust-calls"]
        scene = "--expect-a9-three-items"
        lock = Mock(side_effect=RuntimeError("build reached"))
        with patch.dict(main.__globals__, locked=lock):
            with patch("sys.argv", [*base, scene, "--release"]), patch("sys.stderr", io.StringIO()) as err:
                with self.assertRaises(SystemExit) as exit_:
                    main()
                self.assertEqual(exit_.exception.code, 2)
                self.assertIn("--expect-a9-three-items benötigt Debug", err.getvalue())
                lock.assert_not_called()
            for args in ([*base, scene], [*base, "--release"], ["playtest.py", "save", "--release"]):
                with patch("sys.argv", args), self.assertRaisesRegex(RuntimeError, "build reached"):
                    main()

    def test_save_and_cold_load_have_distinct_counter_reports(self):
        import ast
        from parity_cache import require

        # Run the actual legacy checks and counter registration in the same scope,
        # without requiring a game profile or fixtures for unrelated subsystems.
        path = Path(__file__).with_name("playtest.py")
        launch = next(node for node in ast.parse(path.read_text()).body
                      if isinstance(node, ast.FunctionDef) and node.name == "launch")
        legacy = ("ja2_save_strategic_ai_span_187", "ja2_save_strategic_ai_prefix_recheck_187")
        loop = next(node for node in ast.walk(launch) if isinstance(node, ast.For)
                    and isinstance(node.iter, ast.Tuple) and ast.literal_eval(node.iter) == legacy)
        block = next(node.body for node in launch.body if isinstance(node, ast.If)
                     and any(isinstance(stmt, ast.Assign) and ast.unparse(stmt.targets[0]) == "by_run"
                             for stmt in node.body))
        start = next(i for i, stmt in enumerate(block)
                     if isinstance(stmt, ast.Assign) and ast.unparse(stmt.targets[0]) == "by_run")
        code = compile(ast.Module([loop, *block[start:start + 3]], []), str(path), "exec")
        run = SimpleNamespace(info={})

        def register(name, visits):
            counts = {symbol: {"aufrufe": 0} for symbol in legacy}
            counts["ja2_save_soldier_slot_checked"] = {"aufrufe": visits}
            exec(code, dict(name=name, counts=counts, run=run, require=require))
            return counts

        regular = register("01-rust-ohne", 3852)
        cold = register("kalt-cpp-rust", 1284)
        with self.assertRaisesRegex(RuntimeError, "Doppelter Zählerbericht für kalt-cpp-rust"):
            register("kalt-cpp-rust", 0)
        self.assertEqual(run.info["rust_aufrufe"], {"01-rust-ohne": regular, "kalt-cpp-rust": cold})


class SoldierPrefixVisitsTests(unittest.TestCase):
    def test_actual_visits_and_count_faults(self):
        import copy
        names = ["ja2_save_soldier_checked_prefix_187", "ja2_save_soldier_keys",
                 "ja2_save_soldier_target_187_checked", "ja2_save_soldier_body_187",
                 "ja2_save_soldier_target_187",
                 "ja2_save_soldier_body_prefix_187", "ja2_save_soldier_span_187",
                 "ja2_save_soldier_prefix_187"]
        counts = {name: {"aufrufe": 0, "status_abweichend": 0} for name in names}
        counts[names[0]].update(aufrufe=2, ziele=6, koerper=6)
        counts[names[1]]["aufrufe"] = 6
        counts[names[2]]["aufrufe"] = 6
        calls.check_soldier_visits(counts, 2)
        checked = copy.deepcopy(counts)
        checked[names[1] + "_checked"] = checked[names[1]]
        checked[names[1]] = {"aufrufe": 0, "status_abweichend": 0}
        calls.check_soldier_visits(checked, 2)
        checked[names[1] + "_checked"]["aufrufe"] -= 1
        with self.assertRaises(RuntimeError):
            calls.check_soldier_visits(checked, 2)
        for name, field in [(names[0], "aufrufe"), (names[0], "ziele"),
                            (names[0], "koerper"), (names[1], "aufrufe"),
                            (names[2], "aufrufe"), (names[2], "status_abweichend"),
                            (names[3], "aufrufe"), (names[4], "aufrufe")]:
            bad = copy.deepcopy(counts)
            bad[name][field] += 1
            with self.assertRaises(RuntimeError):
                calls.check_soldier_visits(bad, 2)



class SaveCompatibilityCountsTests(unittest.TestCase):
    def test_exact_zero_and_missing_or_unexpected_counter(self):
        from playtest import calls
        names = {"ja2_save_strategic_ai_prefix_checked_187", "ja2_save_strategic_ai_prefix_recheck_187", "ja2_save_strategic_ai_span_187"}
        data = "\n".join(n + " 0 0" for n in sorted(names))
        self.assertEqual(set(calls.parse(data, names)), names)
        for name in ("ja2_save_strategic_ai_span_187", "ja2_save_strategic_ai_prefix_recheck_187"):
            with self.assertRaises(RuntimeError):
                calls.parse(data.replace(name + " 0 0", name + " 1 0"), names)
            with self.assertRaises(RuntimeError):
                calls.parse("\n".join(n + " 0 0" for n in names - {name}), names)
        with self.assertRaises(RuntimeError):
            calls.parse(data, names - {"ja2_save_strategic_ai_span_187"})

class RebelPrefixCountsTests(unittest.TestCase):
    def test_old_abi_is_only_for_faults(self):
        for new, old in [("ja2_save_rebel_prefix_checked_187", "ja2_save_rebel_span_187"),
                         ("ja2_save_rebel_events_prefix_checked_187", "ja2_save_rebel_events_187")]:
            names = {new, old}
            self.assertEqual(len(calls.parse(new + " 1 0\n" + old + " 0 0", names)), 2)
            self.assertEqual(calls.parse(new + " 1 1\n" + old + " 0 0", names)[new]["status_abweichend"], 1)
            for data in [new + " 1 0\n" + old + " 1 0", new + " 1 0"]:
                with self.assertRaises(RuntimeError):
                    calls.parse(data, names)


class ReaderCompatibilityCountsTests(unittest.TestCase):
    def test_teardown_counts(self):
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
        counts = calls.parse("\n".join(f"{n} 2 0" for n in names), names)
        self.assertEqual(calls.check_teardown(counts, 1, 1), names)
        for n in names:
            for row in [None, dict(aufrufe=1, status_abweichend=0),
                        dict(aufrufe=2, status_abweichend=1)]:
                damaged = counts.copy()
                del damaged[n]
                if row:
                    damaged[n] = row
                with self.assertRaises(RuntimeError):
                    calls.check_teardown(damaged, 1, 1)

    def test_pool_route_counts(self):
        name = "ja2_save_pool_route"
        confirm = name + "_confirm"
        counts = calls.parse(f"{name} 2 0 0 1 1\n{confirm} 2 0", {name, confirm})
        for key, visits in [("pool_capture", 2), ("inventory_load", 4), ("held_pool", 1), ("late_pool", 1)]:
            counts["ja2_save_" + key] = dict(aufrufe=visits, status_abweichend=0)
        # A late rejection followed by a successful load. Both reached teardown.
        self.assertEqual(calls.check_pool_routes(counts, 1, 1),
                         {name, confirm, "ja2_save_held_pool", "ja2_save_late_pool"})
        for key in counts:
            old = counts.copy()
            del old[key]
            with self.assertRaises(RuntimeError):
                calls.check_pool_routes(old, 1, 1)
            if key != "ja2_save_pool_capture":
                for field in counts[key]:
                    row = counts[key].copy()
                    row[field] += 1
                    with self.assertRaises(RuntimeError):
                        calls.check_pool_routes({**old, key: row}, 1, 1)
        counts["ja2_save_inventory_load"]["aufrufe"] = 2
        counts["ja2_save_held_pool"]["aufrufe"] = counts["ja2_save_late_pool"]["aufrufe"] = 0
        self.assertEqual(calls.check_pool_routes(counts, 2, 0), {name, confirm})

    def test_pool_route_after_terminal_results(self):
        import shutil
        import subprocess

        cxx = shutil.which("clang++-23") or shutil.which("c++")
        if not cxx:
            self.skipTest("C++17-Compiler fehlt")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            header = root / "ja2_save.h"
            header.write_text("#include <stdint.h>\n"
                              "uint8_t ja2_save_pool_route(uint8_t selected);\n"
                              "uint8_t ja2_save_pool_route_confirm(uint8_t selected, uint8_t candidate);\n")
            names = {"ja2_save_pool_route", "ja2_save_pool_route_confirm"}
            source = calls.source([header], names, subset=True) + r"""
#include <cassert>
static uint8_t status;
extern "C" uint8_t __real_ja2_save_pool_route(uint8_t s) { return s + 1; }
extern "C" uint8_t __real_ja2_save_pool_route_confirm(uint8_t, uint8_t) { return status; }
void attempt(unsigned selected, unsigned result) {
    status = result;
    auto c = __wrap_ja2_save_pool_route(selected);
    __wrap_ja2_save_pool_route_confirm(selected, c);
    assert(!routePending && routeBound == (result == 1 ? c : 0));
}
int main(int argc, char**) {
    attempt(0, 0); attempt(1, 1);
    attempt(1, 255); attempt(0, 1);
    assert(other_ja2_save_pool_route == 0 && other_ja2_save_pool_route_confirm == 2);
    auto c = __wrap_ja2_save_pool_route(0);
    if (argc == 1) __wrap_ja2_save_pool_route_confirm(1, c);
    if (argc == 2) __wrap_ja2_save_pool_route_confirm(0, 2);
    attempt(1, 1);
    assert(other_ja2_save_pool_route > 0 && other_ja2_save_pool_route_confirm > 2);
}
"""
            exe = root / "pool-route"
            subprocess.run([cxx, "-std=c++17", "-x", "c++", "-", "-o", exe],
                           input=source, cwd=root, text=True, check=True)
            for extra in ([], ["candidate"], ["missing", "confirmation"]):
                subprocess.run([exe, *extra], cwd=root, check=True)

    def test_handoff_counts(self):
        name = "ja2_save_handoff_step"
        names = {name, name + "_confirm"}
        counts = calls.parse(f"{name} 6 0 1 2 2 1\n{name}_confirm 6 0", names)
        self.assertEqual(calls.check_handoff_steps(counts, 1, 1), names)
        for key in names:
            old = counts.copy()
            del old[key]
            with self.assertRaises(RuntimeError):
                calls.check_handoff_steps(old, 1, 1)
            for field in counts[key]:
                row = counts[key].copy()
                row[field] += 1
                with self.assertRaises(RuntimeError):
                    calls.check_handoff_steps({**old, key: row}, 1, 1)
        with self.assertRaises(RuntimeError):
            calls.check_handoff_steps(counts, 2, 0)

    def test_handoff_after_terminal_results(self):
        import shutil
        import subprocess

        cxx = shutil.which("clang++-23") or shutil.which("c++")
        if not cxx:
            self.skipTest("C++17-Compiler fehlt")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            header = root / "ja2_save.h"
            args = "uint64_t total, uint64_t initial, uint8_t previous, uint8_t accepted"
            header.write_text("#include <stdint.h>\n"
                              f"uint8_t ja2_save_handoff_step({args});\n"
                              f"uint8_t ja2_save_handoff_step_confirm({args}, uint8_t candidate);\n")
            names = {"ja2_save_handoff_step", "ja2_save_handoff_step_confirm"}
            source = calls.source([header], names, subset=True) + r"""
#include <cassert>
extern "C" uint8_t __real_ja2_save_handoff_step(uint64_t t, uint64_t n, uint8_t p, uint8_t a) {
    return n <= t && a ? p + 1 : 0;
}
extern "C" uint8_t __real_ja2_save_handoff_step_confirm(uint64_t, uint64_t, uint8_t, uint8_t, uint8_t) {
    return 1;
}
void attempt(unsigned stop) {
    for (unsigned p = 0; p <= 2; ++p) {
        unsigned n = stop ? 5 : 9, a = !p || p != stop;
        auto c = __wrap_ja2_save_handoff_step(8, n, p, a);
        assert(__wrap_ja2_save_handoff_step_confirm(8, n, p, a, c) == 1);
        if (!c) return;
    }
}
int main(int argc, char**) {
    for (unsigned stop = 0; stop <= 2; ++stop) {
        attempt(stop);
        attempt(3);
        assert(other_ja2_save_handoff_step == (stop ? 2 : 1));
        assert(other_ja2_save_handoff_step_confirm == 0);
    }
    auto c = __wrap_ja2_save_handoff_step(8, 5, 0, 1);
    if (argc == 1) __wrap_ja2_save_handoff_step_confirm(8, 4, 0, 1, c);
    attempt(3);
    assert(other_ja2_save_handoff_step > 2 && other_ja2_save_handoff_step_confirm > 0);
}
"""
            exe = root / "handoff"
            subprocess.run([cxx, "-std=c++17", "-x", "c++", "-", "-o", exe],
                           input=source, cwd=root, text=True, check=True)
            for extra in ([], ["missing"]):
                subprocess.run([exe, *extra], cwd=root, check=True)

    def test_save_pause_screen_bytes(self):
        import shutil
        import subprocess

        cxx = shutil.which("clang++-23") or shutil.which("c++")
        self.assertIsNotNone(cxx)
        source = """
#include <cassert>
#include <cstdint>
#include <cstring>
int main() {
    bool saveEntryInvalid = false, saveReturnInvalid = false;
    int id = 8;
    struct { uint8_t next[45]; } observed = {{
        2,17,3,4,5,6,7,10,11,11,11,12,13,14,15,16,17,18,22,22,22,22,23,24,0,7,
        22,22,22,22,22,19,22,22,22,20,22,22,22,22,22,22,22,21,22}};
    auto entry = [&]{ return ENTRY_CHECK; };
    assert(!entry());
    observed.next[1] = 0;
    assert(entry());
    {
        struct { uint8_t next[25]; } observed = {{
            1,2,3,4,5,6,7,8,9,10,17,12,13,14,15,16,17,18,19,20,21,22,17,14,19}};
        auto finish = [&]{ return RETURN_CHECK; };
        assert(!finish());
        observed.next[10] = 0;
        assert(finish());
        observed.next[10] = 17;
        observed.next[22] = 0;
        assert(finish());
    }
}
"""
        source = source.replace("ENTRY_CHECK", calls.status_test("ja2_save_entry_plan"))
        source = source.replace("RETURN_CHECK", calls.status_test("ja2_save_return_plan"))
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "pause"
            subprocess.run([cxx, "-std=c++17", "-x", "c++", "-", "-o", exe],
                           input=source, cwd=tmp, text=True, check=True)
            subprocess.run([exe], cwd=tmp, check=True)

    def test_save_entry_counts(self):
        names = {"ja2_save_entry_plan", "ja2_save_entry_plan_confirm",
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
                 "ja2_save_clock_write", "ja2_save_laptop_write",
                 "ja2_save_writer_prefix_plan", "ja2_save_writer_prefix_plan_confirm",
                 "ja2_save_writer_fixed_plan", "ja2_save_writer_fixed_plan_confirm",
                 "ja2_save_writer_tables_plan", "ja2_save_writer_tables_plan_confirm",
                 "ja2_save_dealer_write", "ja2_save_bullet_write", "ja2_save_physics_write",
                 "ja2_save_explosion_write",
                 "ja2_save_team_turn_write", "ja2_save_creature_write",
                 "ja2_save_strategic_ai_write",
                 "ja2_save_schedule_write",
                 "ja2_save_cursor_write",
                 "ja2_save_campaign_stats_write", "ja2_save_incident_stats_write",
                 "ja2_save_dynamic_dialogue_write", "ja2_save_pmc_write",
                 "ja2_save_asd_write", "ja2_save_individual_militia_write",
                 "ja2_save_merc_availability_write",
                 "ja2_save_lua_globals_write",
                 "ja2_save_autosave_slots_write",
                 "ja2_save_email_data_write",
                 "ja2_save_hidden_towns_write",
                 "ja2_save_briefing_write",
                 "ja2_save_encyclopedia_write",
                 "ja2_save_rebel_write",
                 "ja2_save_general_write",
                 "ja2_save_mines_write",
                 "ja2_save_patrol_write",
                 "ja2_save_movement_write",
                 "ja2_save_sector_write",
                 "ja2_save_knowledge_write", "ja2_save_lua_write",
                 "ja2_save_opponent_write",
                 "ja2_save_message_write", "ja2_save_map_temp_write",
                 "ja2_save_merc_profiles_write", "ja2_save_soldiers_write",
                 "ja2_save_merc_profile_write", "ja2_save_soldier_write", "ja2_save_merc_path_write",
                 "ja2_save_vehicle_write", "ja2_save_vehicle_movement_write",
                 "ja2_save_renewal_write", "ja2_save_leave_write",
                 "ja2_save_orders_write", "ja2_save_shipping_write",
                 "ja2_save_npc_quotes_write", "ja2_save_backup_quotes_write", "ja2_save_civ_quotes_write",
                 "ja2_save_return_plan", "ja2_save_return_plan_confirm"}
        for saves in (0, 1, 3):
            outer = "ja2_save_individual_militia_write"
            record = "ja2_save_militia_record_write"
            counts = calls.parse("\n".join(f"{n} {saves} 0" + (" 0" if n == outer else "") for n in names), names)
            counts[record] = dict(aufrufe=0, status_abweichend=0)
            embedded = "ja2_save_embedded_write"
            counts[embedded] = dict(aufrufe=4 * saves, status_abweichend=0)
            counts["ja2_save_merc_profile_write"]["aufrufe"] = 255 * saves
            item = "ja2_save_dealer_item_write"
            real = "ja2_save_real_object_write"
            counts[real] = dict(aufrufe=0, status_abweichend=0)
            for visits, wrong in [(int(not saves), 0), (saves, 1)]:
                with self.assertRaises(RuntimeError):
                    calls.check_save_entry(dict(counts, **{item: dict(aufrufe=visits, status_abweichend=wrong)}), saves, active=saves)
            counts[item] = dict(aufrufe=saves * 30, status_abweichend=0)
            for name in calls.MERC_WRITERS:
                with self.assertRaises(RuntimeError):
                    calls.check_save_entry(dict(counts, **{name: dict(aufrufe=counts[name]["aufrufe"] + 1,
                                                                       status_abweichend=0)}), saves, active=saves)
            for visits, wrong in [(1, 0), (0, 1)]:
                with self.assertRaises(RuntimeError):
                    calls.check_save_entry(dict(counts, **{record: dict(aufrufe=visits, status_abweichend=wrong)}), saves, active=saves)
            if saves:
                nested = {**counts, outer: dict(counts[outer], mitglieder=7), record: dict(aufrufe=7, status_abweichend=0)}
                self.assertEqual(calls.check_save_entry(nested, saves, active=saves), names | {item, record, embedded})
            for visits, wrong in [(50 * saves + 1, 0), (0, 1)]:
                with self.assertRaises(RuntimeError):
                    calls.check_save_entry(dict(counts, **{real: dict(aufrufe=visits, status_abweichend=wrong)}), saves, active=saves)
            if saves:
                full = dict(counts, **{real: dict(aufrufe=50 * saves, status_abweichend=0)})
                self.assertEqual(calls.check_save_entry(full, saves, active=saves), names | {item, real, embedded})
            self.check_soldier_writers(counts, saves, names | {item, embedded} if saves else set())
            for visits, wrong in [(abs(4 * saves - 1), 0), (4 * saves, 1)]:
                with self.assertRaises(RuntimeError):
                    calls.check_save_entry(dict(counts, **{embedded: dict(aufrufe=visits, status_abweichend=wrong)}), saves, active=saves)
            for name in names:
                damaged = counts.copy()
                del damaged[name]
                with self.assertRaises(RuntimeError):
                    calls.check_save_entry(damaged, saves, active=saves)
                for visits, wrong in [(saves + 1, 0), (saves, 1), (abs(saves - 1), 0)]:
                    damaged[name] = dict(aufrufe=visits, status_abweichend=wrong)
                    with self.assertRaises(RuntimeError):
                        calls.check_save_entry(damaged, saves, active=saves)

    def test_load_slot_counts(self):
        names = {"ja2_save_load_slot", "ja2_save_load_slot_confirm"}
        counts = calls.parse("\n".join(f"{n} 2 0" for n in names), names)
        self.assertEqual(calls.check_load_slot(counts, 2), names)
        for name in names:
            old = counts.copy()
            del old[name]
            with self.assertRaises(RuntimeError):
                calls.check_load_slot(old, 2)
            for visits, wrong in [(1, 0), (3, 0), (2, 1)]:
                row = dict(aufrufe=visits, status_abweichend=wrong)
                with self.assertRaises(RuntimeError):
                    calls.check_load_slot({**old, name: row}, 2)

    def test_input_flow_counts(self):
        names = {"ja2_save_input_flow", "ja2_save_input_flow_confirm"}
        counts = calls.parse("\n".join(f"{n} 8 0" for n in names), names)
        self.assertEqual(calls.check_input_flow(counts, 2), names)
        for name in names:
            old = counts.copy()
            del old[name]
            with self.assertRaises(RuntimeError):
                calls.check_input_flow(old, 2)
            for field in counts[name]:
                row = counts[name].copy()
                row[field] += 1
                with self.assertRaises(RuntimeError):
                    calls.check_input_flow({**old, name: row}, 2)

    def test_input_flow_after_terminal_results(self):
        import shutil
        import subprocess

        cxx = shutil.which("clang++-23") or shutil.which("c++")
        if not cxx:
            self.skipTest("C++17-Compiler fehlt")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            header = root / "ja2_save.h"
            header.write_text(
                "#include <stdint.h>\n"
                "uint32_t ja2_save_input_flow(uint32_t previous, uint32_t value);\n"
                "uint8_t ja2_save_input_flow_confirm(uint32_t previous, uint32_t value, uint32_t candidate);\n")
            names = {"ja2_save_input_flow", "ja2_save_input_flow_confirm"}
            source = calls.source([header], names, subset=True) + r"""
#include <cassert>
static uint32_t answer;
extern "C" uint32_t __real_ja2_save_input_flow(uint32_t, uint32_t) { return answer; }
extern "C" uint8_t __real_ja2_save_input_flow_confirm(uint32_t, uint32_t, uint32_t c) { return c == answer; }
void step(uint32_t previous, uint32_t value, uint32_t action) {
    answer = action;
    auto candidate = __wrap_ja2_save_input_flow(previous, value);
    assert(__wrap_ja2_save_input_flow_confirm(previous, value, candidate) == 1);
}
void attempt(unsigned stop) {
    step(0, 0, 1);
    if (stop == 1) return step(1, 0, 0);
    step(1, 8, 2);
    if (stop == 2) return step(2, 0, 0);
    step(2, 1, 3);
    step(3, stop == 3 ? UINT32_MAX : 7, stop == 3 ? 0 : 4);
}
int main(int argc, char**) {
    for (unsigned stop = 1; stop <= 3; ++stop) {
        attempt(stop);
        attempt(0);
        assert(other_ja2_save_input_flow == stop && other_ja2_save_input_flow_confirm == 0);
    }
    if (argc == 1) step(0, 0, 1);
    else { answer = 1; __wrap_ja2_save_input_flow(0, 0); }
    attempt(0);
    assert(other_ja2_save_input_flow > 3 && other_ja2_save_input_flow_confirm > 0);
}
"""
            exe = root / "input-flow"
            subprocess.run([cxx, "-std=c++17", "-x", "c++", "-", "-o", exe],
                           input=source, cwd=root, text=True, check=True)
            for args in ([], ["missing"]):
                subprocess.run([exe, *args], cwd=root, check=True)

    def test_header_flow_counts(self):
        names = {"ja2_save_header_flow", "ja2_save_header_flow_confirm"}
        counts = calls.parse("\n".join(f"{n} 8 0" for n in names), names)
        self.assertEqual(calls.check_header_flow(counts, 2), names)
        for name in names:
            old = counts.copy()
            del old[name]
            with self.assertRaises(RuntimeError):
                calls.check_header_flow(old, 2)
            for field in counts[name]:
                row = counts[name].copy()
                row[field] += 1
                with self.assertRaises(RuntimeError):
                    calls.check_header_flow({**old, name: row}, 2)

    def test_header_flow_after_terminal_results(self):
        import shutil
        import subprocess

        cxx = shutil.which("clang++-23") or shutil.which("c++")
        if not cxx:
            self.skipTest("C++17-Compiler fehlt")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            header = root / "ja2_save.h"
            header.write_text(
                "#include <stdint.h>\n"
                "uint32_t ja2_save_header_flow(uint32_t previous, uint32_t value);\n"
                "uint8_t ja2_save_header_flow_confirm(uint32_t previous, uint32_t value, uint32_t candidate);\n")
            names = {"ja2_save_header_flow", "ja2_save_header_flow_confirm"}
            source = calls.source([header], names, subset=True) + r"""
#include <cassert>
static uint32_t answer;
extern "C" uint32_t __real_ja2_save_header_flow(uint32_t, uint32_t) { return answer; }
extern "C" uint8_t __real_ja2_save_header_flow_confirm(uint32_t, uint32_t, uint32_t c) { return c == answer; }
void step(uint32_t previous, uint32_t value, uint32_t action) {
    answer = action;
    auto candidate = __wrap_ja2_save_header_flow(previous, value);
    assert(__wrap_ja2_save_header_flow_confirm(previous, value, candidate) == 1);
}
void attempt(unsigned stop) {
    step(0, 0, 1);
    if (stop == 1) return step(1, 0, 0);
    step(1, 1, 2);
    if (stop == 2) return step(2, 3, 0);
    if (stop == 4) return step(2, 1, 4);
    step(2, 2, 3);
    step(3, stop != 3, stop == 3 ? 0 : 5);
}
int main(int argc, char**) {
    for (unsigned stop = 1; stop <= 4; ++stop) {
        attempt(stop);
        attempt(0);
        assert(other_ja2_save_header_flow == stop && other_ja2_save_header_flow_confirm == 0);
    }
    if (argc == 1) step(0, 0, 1);
    else { answer = 1; __wrap_ja2_save_header_flow(0, 0); }
    attempt(0);
    assert(other_ja2_save_header_flow > 4 && other_ja2_save_header_flow_confirm > 0);
}
"""
            exe = root / "header-flow"
            subprocess.run([cxx, "-std=c++17", "-x", "c++", "-", "-o", exe],
                           input=source, cwd=root, text=True, check=True)
            for args in ([], ["missing"]):
                subprocess.run([exe, *args], cwd=root, check=True)

    def test_gate_wrapper_after_rejections(self):
        import shutil
        import subprocess

        cxx = shutil.which("clang++-23") or shutil.which("c++")
        if not cxx:
            self.skipTest("C++17-Compiler fehlt")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            header = root / "ja2_save.h"
            header.write_text(
                "#include <stdint.h>\n"
                "uint32_t ja2_save_gate_step(uint32_t previous, uint32_t value);\n"
                "uint8_t ja2_save_gate_step_confirm(uint32_t previous, uint32_t value, uint32_t candidate);\n")
            names = {"ja2_save_gate_step", "ja2_save_gate_step_confirm"}
            source = calls.source([header], names, subset=True) + r"""
#include <cassert>
static uint32_t answer;
extern "C" uint32_t __real_ja2_save_gate_step(uint32_t, uint32_t) { return answer; }
extern "C" uint8_t __real_ja2_save_gate_step_confirm(uint32_t, uint32_t, uint32_t c) { return c == answer; }
void step(uint32_t previous, uint32_t value, uint32_t action) {
    answer = action;
    auto candidate = __wrap_ja2_save_gate_step(previous, value);
    assert(__wrap_ja2_save_gate_step_confirm(previous, value, candidate) == 1);
}
void attempt(uint32_t terminal) {
    step(0, 1, 10);
    if (terminal == 0 || terminal == 16) {
        step(10, terminal ? 4 : 1, terminal);
        return;
    }
    step(10, 0, 12);
    step(12, 1, 13);
    step(13, 1, 14);
    step(14, terminal == 15 ? 0 : terminal - 4, terminal);
}
int main(int argc, char**) {
    if (argc == 1) {
        unsigned errors = 0;
        for (auto terminal : {0u, 16u, 5u, 6u, 7u, 8u, 9u, UINT32_MAX}) {
            attempt(terminal);
            attempt(terminal);
            attempt(15);
            errors += 2;
            assert(other_ja2_save_gate_step == errors && other_ja2_save_gate_step_confirm == 0);
        }
    } else {
        if (argc == 2) step(0, 0, 11);
        else { answer = 11; __wrap_ja2_save_gate_step(0, 0); }
        attempt(15);
        assert(other_ja2_save_gate_step > 0 && other_ja2_save_gate_step_confirm > 0);
    }
}
"""
            exe = root / "gate"
            subprocess.run([cxx, "-std=c++17", "-x", "c++", "-", "-o", exe],
                           input=source, cwd=root, text=True, check=True)
            for args in ([], ["restart"], ["missing", "confirmation"]):
                subprocess.run([exe, *args], cwd=root, check=True)

    def test_gate_steps(self):
        names = {"ja2_save_gate_step", "ja2_save_gate_step_confirm"}
        data = "\n".join(f"{name} 10 0" for name in sorted(names))
        counts = calls.parse(data, names)
        self.assertEqual(calls.check_gate_steps(counts, 2), names)
        for name in names:
            with self.assertRaises(RuntimeError):
                calls.check_gate_steps({k: v for k, v in counts.items() if k != name}, 2)
            for field in counts[name]:
                row = counts[name].copy()
                row[field] += 1
                with self.assertRaises(RuntimeError):
                    calls.check_gate_steps({**counts, name: row}, 2)
        with self.assertRaises(RuntimeError):
            calls.parse("ja2_save_pool_step 2 0 2 0", names | {"ja2_save_pool_step"})

    def test_prefix_steps(self):
        names = {"ja2_save_prefix_step", "ja2_save_prefix_step_confirm"}
        data = "\n".join(f"{name} 12 0" for name in sorted(names))
        counts = calls.parse(data, names)
        self.assertEqual(calls.check_prefix_steps(counts, 2), names)
        for name in names:
            with self.assertRaises(RuntimeError):
                calls.check_prefix_steps({k: v for k, v in counts.items() if k != name}, 2)
            for field in counts[name]:
                row = counts[name].copy()
                row[field] += 1
                with self.assertRaises(RuntimeError):
                    calls.check_prefix_steps({**counts, name: row}, 2)
        with self.assertRaises(RuntimeError):
            calls.parse("ja2_save_pool_step 2 0 2 0", names | {"ja2_save_pool_step"})

    def test_chain_steps(self):
        names = {"ja2_save_chain_step", "ja2_save_chain_step_confirm"}
        data = "\n".join(f"{name} 42 0" for name in sorted(names))
        counts = calls.parse(data, names)
        self.assertEqual(calls.check_chain_steps(counts, 2), names)
        for name in names:
            with self.assertRaises(RuntimeError):
                calls.check_chain_steps({k: v for k, v in counts.items() if k != name}, 2)
            for field in counts[name]:
                row = counts[name].copy()
                row[field] += 1
                with self.assertRaises(RuntimeError):
                    calls.check_chain_steps({**counts, name: row}, 2)
        with self.assertRaises(RuntimeError):
            calls.parse("ja2_save_pool_step 2 0 2 0", names | {"ja2_save_pool_step"})

    def test_pool_steps(self):
        plan = "ja2_save_pool_step"
        for n, selected in ((2, 0), (6, 1), (8, 2)):
            counts = {plan: {"aufrufe": n, "starts": 2, "auswahl": selected, "status_abweichend": 0},
                      plan + "_confirm": {"aufrufe": n, "status_abweichend": 0},
                      "ja2_save_pool_capture": {"aufrufe": selected, "status_abweichend": 0}}
            self.assertEqual(calls.check_pool_steps(counts, 2), {k for k, v in counts.items() if v["aufrufe"]})
            for name, row in counts.items():
                with self.assertRaises(RuntimeError):
                    calls.check_pool_steps({k: v for k, v in counts.items() if k != name}, 2)
                for field in row:
                    with self.assertRaises(RuntimeError):
                        calls.check_pool_steps({**counts, name: {**row, field: row[field] + 1}}, 2)

    def test_entry_visits(self):
        for sectors, axes in ((3, 0), (0, 3), (0, 9), (1, 4), (4, 0), (1, 1), (2, 4)):
            counts = {plan + suffix: {"aufrufe": n, "status_abweichend": 0}
                      for plan, n in zip(calls.ENTRY_INPUTS, (3, 3, sectors, axes))
                      for suffix in ("", "_confirm")}
            if not 3 - sectors <= axes <= 3 * (3 - sectors):
                with self.assertRaises(RuntimeError):
                    calls.check_entry_visits(counts, 3)
                continue
            self.assertEqual(calls.check_entry_visits(counts, 3), {k for k, v in counts.items() if v["aufrufe"]})
            for name, row in counts.items():
                with self.assertRaises(RuntimeError):
                    calls.check_entry_visits({k: v for k, v in counts.items() if k != name}, 3)
                for field in row:
                    with self.assertRaises(RuntimeError):
                        calls.check_entry_visits({**counts, name: {**row, field: row[field] + 1}}, 3)

    def test_reinforce_visits(self):
        check = calls.check_reinforce_visits
        for loads in (1, 3):
            for draws in (0, 2 * loads):
                values = (loads, 2 * loads, draws, 42 * loads, 42 * loads)
                counts = {plan + suffix: {"aufrufe": n, "status_abweichend": 0}
                          for plan, n in zip(calls.REINFORCE_INPUTS, values)
                          for suffix in ("", "_confirm")}
                self.assertEqual(check(counts, loads), {k for k, row in counts.items() if row["aufrufe"]})
                retry = {k: {**v, "aufrufe": 2 * loads + 2} if "inventory_load" in k else v
                         for k, v in counts.items()}
                check(retry, loads, rejected=1)
                with self.assertRaises(RuntimeError):
                    check(retry, loads)
                old = {k: counts[k] for k in calls.REINFORCE_INPUTS}
                check(old, loads, legacy=True)
                with self.assertRaises(RuntimeError):
                    check(old, loads)
                for name, row in counts.items():
                    with self.assertRaises(RuntimeError):
                        check({k: v for k, v in counts.items() if k != name}, loads)
                    for field in row:
                        with self.assertRaises(RuntimeError):
                            check({**counts, name: {**row, field: row[field] + 1}}, loads)

    def test_resume_visits(self):
        plan = "ja2_save_resume_plan"
        for expected in (3, 4, 9, 12):
            counts = {name: {"aufrufe": expected, "status_abweichend": 0}
                      for name in (plan, plan + "_confirm")}
            check = calls.check_resume_visits
            self.assertEqual(check(counts, expected), set(counts))
            self.assertEqual(check({plan: counts[plan]}, expected, legacy=True), {plan})
            for name, row in counts.items():
                with self.assertRaisesRegex(RuntimeError, name):
                    check({k: v for k, v in counts.items() if k != name}, expected)
                for field in row:
                    with self.assertRaisesRegex(RuntimeError, name):
                        check({**counts, name: {**row, field: row[field] + 1}}, expected)

    def test_pilot_visits(self):
        check = calls.check_pilot_visits
        for attempts in (1, 3):
            counts = {name + suffix: {"aufrufe": 0 if name.endswith("location") else attempts,
                                      "status_abweichend": 0}
                      for name in calls.PILOT_INPUTS for suffix in ("", "_confirm")}
            active = {k for k, v in counts.items() if v["aufrufe"]}
            self.assertEqual(check(counts, attempts), active)
            old = {k: v for k, v in counts.items() if not k.endswith("_confirm")}
            self.assertEqual(check(old, attempts, legacy=True), active.intersection(old))
            for key, row in counts.items():
                with self.assertRaisesRegex(RuntimeError, key):
                    check({k: v for k, v in counts.items() if k != key}, attempts)
                for field in row:
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({**counts, key: {**row, field: row[field] + 1}}, attempts)

    def test_world_visits(self):
        check = calls.check_world_visits
        for attempts in (1, 3):
            counts = {name + suffix: {"aufrufe": attempts,
                                      "status_abweichend": 0}
                      for name in calls.WORLD_INPUTS for suffix in ("", "_confirm")}
            active = {k for k, v in counts.items() if v["aufrufe"]}
            self.assertEqual(check(counts, attempts), active)
            old = {k: v for k, v in counts.items() if not k.endswith("_confirm")}
            self.assertEqual(check(old, attempts, legacy=True), active.intersection(old))
            for key, row in counts.items():
                with self.assertRaisesRegex(RuntimeError, key):
                    check({k: v for k, v in counts.items() if k != key}, attempts)
                for field in row:
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({**counts, key: {**row, field: row[field] + 1}}, attempts)

    def test_postload_visits(self):
        check = calls.check_postload_visits
        for attempts in (1, 3):
            counts = {name + suffix: {"aufrufe": 0 if name.endswith("index") else attempts,
                                      "status_abweichend": 0}
                      for name in calls.POSTLOAD_INPUTS for suffix in ("", "_confirm")}
            active = {k for k, v in counts.items() if v["aufrufe"]}
            self.assertEqual(check(counts, attempts), active)
            old = {k: v for k, v in counts.items() if not k.endswith("_confirm")}
            self.assertEqual(check(old, attempts, legacy=True), active.intersection(old))
            for key, row in counts.items():
                with self.assertRaisesRegex(RuntimeError, key):
                    check({k: v for k, v in counts.items() if k != key}, attempts)
                for field in row:
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({**counts, key: {**row, field: row[field] + 1}}, attempts)

    def test_final_visits(self):
        check = calls.check_final_visits
        name = "ja2_save_final_action"
        for attempts in (1, 3):
            counts = {name + suffix: {"aufrufe": 3 * attempts, "status_abweichend": 0}
                      for suffix in ("", "_confirm")}
            self.assertEqual(set(check(counts, attempts)), set(counts))
            self.assertEqual(check({name: counts[name]}, attempts, legacy=True), (name,))
            for key, row in counts.items():
                with self.assertRaisesRegex(RuntimeError, key):
                    check({k: v for k, v in counts.items() if k != key}, attempts)
                for field in row:
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({**counts, key: {**row, field: row[field] + 1}}, attempts)

    def test_campaign_visits(self):
        check = calls.check_campaign_visits
        name = "ja2_save_campaign_block"
        for attempts in (1, 3):
            counts = {name + suffix: {"aufrufe": 11 * attempts, "status_abweichend": 0}
                      for suffix in ("", "_confirm")}
            self.assertEqual(set(check(counts, attempts)), set(counts))
            self.assertEqual(check({name: counts[name]}, attempts, legacy=True), (name,))
            for key, row in counts.items():
                with self.assertRaisesRegex(RuntimeError, key):
                    check({k: v for k, v in counts.items() if k != key}, attempts)
                for field in row:
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({**counts, key: {**row, field: row[field] + 1}}, attempts)

    def test_transfer_visits(self):
        check = calls.check_transfer_visits
        name = "ja2_save_file_next"
        for attempts in (1, 3):
            counts = {name + suffix: {"aufrufe": 5 * attempts, "status_abweichend": 0}
                      for suffix in ("", "_confirm")}
            self.assertEqual(set(check(counts, attempts)), set(counts))
            self.assertEqual(check({name: counts[name]}, attempts, legacy=True), (name,))
            for key, row in counts.items():
                with self.assertRaisesRegex(RuntimeError, key):
                    check({k: v for k, v in counts.items() if k != key}, attempts)
                for field in row:
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({**counts, key: {**row, field: row[field] + 1}}, attempts)

    def test_mine_visits(self):
        check = calls.check_mine_visits
        name = "ja2_save_mine_records"
        for attempts in (1, 3):
            counts = {name + suffix: {"aufrufe": 3 * attempts, "status_abweichend": 0}
                      for suffix in ("", "_confirm")}
            self.assertEqual(set(check(counts, attempts)), set(counts))
            self.assertEqual(check({name: counts[name]}, attempts, legacy=True), (name,))
            for key, row in counts.items():
                with self.assertRaisesRegex(RuntimeError, key):
                    check({k: v for k, v in counts.items() if k != key}, attempts)
                for field in row:
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({**counts, key: {**row, field: row[field] + 1}}, attempts)

    def test_section_visits(self):
        check = calls.check_section_visits
        name = "ja2_save_section_action"
        for attempts in (1, 3):
            counts = {name + suffix: {"aufrufe": 18 * attempts, "status_abweichend": 0}
                      for suffix in ("", "_confirm")}
            self.assertEqual(set(check(counts, attempts)), set(counts))
            self.assertEqual(check({name: counts[name]}, attempts, legacy=True), (name,))
            for key, row in counts.items():
                with self.assertRaisesRegex(RuntimeError, key):
                    check({k: v for k, v in counts.items() if k != key}, attempts)
                for field in row:
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({**counts, key: {**row, field: row[field] + 1}}, attempts)

    def test_schedule_visits(self):
        check = calls.check_schedule_visits
        for attempts in (1, 3):
            old = {"ja2_save_schedule_" + op: {"aufrufe": attempts, "status_abweichend": 0}
                   for op in ("load", "publication")}
            self.assertEqual(set(check(old, attempts, legacy=True)), set(old))
            with self.assertRaises(RuntimeError):
                check(old, attempts)
            counts = {**old, **{name + "_confirm": row for name, row in old.items()}}
            retry = "ja2_save_schedule_load_retry"
            counts[retry] = {"aufrufe": 0, "status_abweichend": 0}
            self.assertEqual(set(check(counts, attempts)), set(counts) - {retry})
            for key, row in counts.items():
                with self.assertRaisesRegex(RuntimeError, key):
                    check({k: v for k, v in counts.items() if k != key}, attempts)
                for field in row:
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({**counts, key: {**row, field: row[field] + 1}}, attempts)

    def test_map_record_native_unwind(self):
        import shutil
        import subprocess

        cxx = shutil.which("clang++-23") or shutil.which("c++")
        if not cxx:
            self.skipTest("C++17-Compiler fehlt")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            header = root / "ja2_save.h"
            names = set(calls.MAP_RECORD_NATIVE)
            self.assertEqual(len(names), 3)
            header.write_text("#include <stdint.h>\nstruct Ja2ObjectWriteHost {};\n" + "".join(
                f"uint32_t {name}(struct Ja2ObjectWriteHost host);\n" for name in sorted(names)))
            source = calls.source([header], names, subset=True) + r"""
#include <cassert>
#include <exception>
struct Failure {};
static const auto failure = std::make_exception_ptr(Failure{});
static uint32_t status;
"""
            for name, native in calls.MAP_RECORD_NATIVE.items():
                source += f"""
extern "C" uint32_t __real_{name}(Ja2ObjectWriteHost) {{ return status; }}
extern "C" void __real_{native}(int visits, unsigned short fail) {{
    for (int i = 0; i < visits; ++i) __wrap_{name}({{}});
    if (fail) std::rethrow_exception(failure);
}}
void check_{name}() {{
    unsigned entries = 0, calls = 0, errors = 0, mismatches = 0;
    auto step = [&](int visits, bool fail, uint32_t reply) {{
        status = reply;
        try {{
            __wrap_{native}(visits, fail);
            assert(!fail);
        }} catch (const Failure&) {{
            assert(fail && std::current_exception() == failure);
        }}
        ++entries;
        calls += visits;
        errors += reply == 1 ? 0 : visits;
        mismatches += visits != 1;
        assert(native_{name} == entries && calls_{name} == calls);
        assert(other_{name} == errors && mismatch_{name} == mismatches);
    }};
    for (bool fail : {{true, false}}) {{
        step(1, fail, 1);
        step(1, false, 1);
        step(0, fail, 1);
        step(1, false, 1);
        step(2, fail, 1);
        step(1, false, 1);
        assert(entries == calls && mismatches != 0);
        step(1, fail, 0);
        step(1, false, 1);
    }}
}}
"""
            source += "int main() {\n" + "".join(f"check_{name}();\n" for name in sorted(names))
            source += "return !writeRustCalls();\n}\n"
            exe = root / "map-record"
            subprocess.run([cxx, "-std=c++17", "-x", "c++", "-", "-o", exe],
                           input=source, cwd=root, text=True, check=True)
            subprocess.run([exe], cwd=root, check=True)
            data = (root / "rust-calls.dat").read_text()
            self.assertEqual(sorted(data.splitlines()), [f"{name} 16 2 16 4" for name in sorted(names)])
            with self.assertRaisesRegex(RuntimeError, "native Kartenaufrufe"):
                calls.parse(data, names)

    def test_sector_file_visits(self):
        name = "ja2_save_sector_file"
        check = calls.check_sector_file_visits
        for attempts, cold, minimum in ((1, True, 256), (3, False, 1536)):
            for n in (minimum, minimum + 1):
                counts = {name + suffix: {"aufrufe": n, "status_abweichend": 0}
                          for suffix in ("", "_confirm")}
                counts.update({key: dict(aufrufe=n, status_abweichend=0) for key in calls.MAP_TRANSFERS})
                counts["ja2_save_map_load"]["aufrufe"] = attempts
                counts["ja2_save_map_items_flush"]["aufrufe"] = 0 if cold else attempts
                self.assertEqual(set(check(counts, attempts, cold=cold)),
                                 {key for key, row in counts.items() if row["aufrufe"]})
                self.assertEqual(check({name: counts[name]}, attempts, cold=cold, legacy=True), (name,))
                for key, row in counts.items():
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({k: v for k, v in counts.items() if k != key}, attempts, cold=cold)
                    for field in row:
                        if field == "aufrufe" and key in (calls.SECTOR_FLOW | calls.WORLD_STORE | calls.WORLD_BOMBS | calls.WORLD_SLOTS | calls.SECTOR_TRANSFER | calls.NPC_TEMP | calls.WORLD_MAP | calls.POOL_QUERY | calls.POOL_ACCESS | calls.POOL_VISIBILITY | calls.POOL_LOCATOR | calls.POOL_GRAPHIC | calls.MOVE_HOSTS.keys() | {calls.MAP_REPLAY} | calls.MAP_ROOFS | calls.MAP_REWRITE | calls.MAP_RECORD | calls.MAP_APPLY | calls.MAP_CACHE | calls.MAP_REVEALED | calls.MAP_CORPSES | calls.MAP_DOORS | calls.MAP_ITEMS - {"ja2_save_map_items_flush"}
                                                         | calls.PRESERVED | calls.LINKS | calls.ORDER | calls.PLACEMENT | calls.MAP_NESTED | calls.INSERT_HOSTS.keys() | {"ja2_save_map_add", "ja2_save_map_retrieve"}):
                            continue
                        with self.assertRaisesRegex(RuntimeError, key):
                            check({**counts, key: {**row, field: row[field] + 1}}, attempts, cold=cold)
            with self.assertRaisesRegex(RuntimeError, name):
                check({k: {**v, "aufrufe": minimum - 1} for k, v in counts.items()}, attempts, cold=cold)

    def test_pool_host_binding(self):
        import shutil
        import subprocess

        cxx = shutil.which("clang++-23") or shutil.which("c++")
        if not cxx:
            self.skipTest("C++17-Compiler fehlt")
        lookup, handle = "ja2_save_pool_query_lookup", "ja2_save_pool_locator_handle"
        add, remove = "ja2_save_pool_graphic_add", "ja2_save_pool_graphic_remove"
        move = "ja2_save_pool_move_remove"
        names = {lookup, handle, add, remove, move} | calls.INSERT_RESULTS
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            header = root / "ja2_save.h"
            header.write_text("#include <stdint.h>\nstruct Ja2ObjectWriteHost { void* context; "
                              "void (*event)(void*, uint8_t, uint32_t, uint8_t); };\n" + "".join(
                                  f"uint32_t {name}(struct Ja2ObjectWriteHost host);\n" for name in names))
            code = calls.source([header], names, subset=True) + r"""
namespace { struct PoolQueryHost {}; struct PoolLocatorHost {}; }
namespace { struct PoolGraphicAddHost {}; struct PoolGraphicRemoveHost {}; }
namespace { struct PoolMoveRemoveHost {}; }
namespace { struct PoolInsertAddHost {}; struct PoolInsertIndexedHost {}; struct PoolInsertInternalHost {}; }
template<class T> struct ObjectWriteHost {
    static void Event(void*, uint8_t, uint32_t, uint8_t) {}
};
extern "C" uint32_t __real_ja2_save_pool_query_lookup(Ja2ObjectWriteHost) { return 1; }
extern "C" uint32_t __real_ja2_save_pool_locator_handle(Ja2ObjectWriteHost) { return 1; }
extern "C" uint32_t __real_ja2_save_pool_graphic_add(Ja2ObjectWriteHost) { return 1; }
extern "C" uint32_t __real_ja2_save_pool_graphic_remove(Ja2ObjectWriteHost) { return 1; }
extern "C" uint32_t __real_ja2_save_pool_move_remove(Ja2ObjectWriteHost) { return 1; }
uint32_t result;
extern "C" uint32_t __real_ja2_save_pool_insert_add(Ja2ObjectWriteHost) { return result; }
extern "C" uint32_t __real_ja2_save_pool_insert_indexed(Ja2ObjectWriteHost) { return result; }
extern "C" uint32_t __real_ja2_save_pool_insert_internal(Ja2ObjectWriteHost) { return result; }
int main(int argc, char**) {
    for (unsigned i = 0; i < 2; ++i) {
        result = i ? 1 : argc == 6 ? 2 : argc == 7 ? UINT32_MAX : 0;
        count_ja2_save_pool_insert_add(__builtin_return_address(0));
        __wrap_ja2_save_pool_insert_add({&argc, ObjectWriteHost<PoolInsertAddHost>::Event});
        count_ja2_save_pool_insert_indexed(__builtin_return_address(0));
        __wrap_ja2_save_pool_insert_indexed({&argc, ObjectWriteHost<PoolInsertIndexedHost>::Event});
        __wrap_ja2_save_pool_insert_internal({&argc, ObjectWriteHost<PoolInsertInternalHost>::Event});
    }
    Ja2ObjectWriteHost a{&argc, ObjectWriteHost<PoolGraphicAddHost>::Event};
    Ja2ObjectWriteHost r{&argc, ObjectWriteHost<PoolGraphicRemoveHost>::Event};
    __wrap_ja2_save_pool_graphic_add(argc == 4 ? r : a);
    Ja2ObjectWriteHost m{&argc, ObjectWriteHost<PoolMoveRemoveHost>::Event};
    __wrap_ja2_save_pool_graphic_remove(argc == 4 ? a : argc == 5 ? m : r);
    __wrap_ja2_save_pool_move_remove(argc == 5 ? r : m);
    Ja2ObjectWriteHost q{&argc, ObjectWriteHost<PoolQueryHost>::Event};
    Ja2ObjectWriteHost h{&argc, ObjectWriteHost<PoolLocatorHost>::Event};
    for (int i = 0; i < 159; ++i)
        __wrap_ja2_save_pool_query_lookup(argc == 2 || (argc == 3 && i == 5) ? h : q);
    for (int i = 0; i < 8; ++i) __wrap_ja2_save_pool_locator_handle(argc == 2 ? q : h);
    return !writeRustCalls();
}
"""
            exe = root / "pool-hosts"
            subprocess.run([cxx, "-std=c++17", "-O2", "-x", "c++", "-", "-o", exe],
                           input=code, cwd=root, text=True, check=True)
            for args in ([], ["swap"], ["one", "wrong"], ["swap", "graphic", "hosts"],
                         ["swap", "both", "remove", "hosts"], ["abort"] * 5, ["invalid"] * 6):
                subprocess.run([exe, *args], cwd=root, check=True)
                path = root / "rust-calls.dat"
                raw = path.read_text()
                path.unlink()
                if len(args) >= 5:
                    data = drive.pool_host_counts(raw, exe)
                    for line in data.splitlines():
                        key = line.split()[0]
                        if key in calls.INSERT_RESULTS:
                            self.assertEqual(line.split()[1:7], ["2", "1", str(calls.INSERT_HOSTS[key]), "2", "0", "1"])
                            with self.assertRaisesRegex(RuntimeError, key):
                                calls.parse(line, {key})
                    continue
                if args:
                    with self.assertRaisesRegex(RuntimeError, "nativer Aufruf"):
                        drive.pool_host_counts(raw, exe)
                    continue
                data = drive.pool_host_counts(raw, exe)
                rows = calls.parse(data, names)
                for key in calls.INSERT_RESULTS:
                    self.assertEqual((rows[key]["null"], rows[key]["erfolg"], rows[key]["status_abweichend"]), (1, 1, 0))
                    if key in calls.INSERT_NATIVE:
                        self.assertEqual(rows[key]["nativ"], 2)
                        self.assertEqual(rows[key]["sonstige"], 2)
                        # The return PC now points into the map host's callback.
                        symbol = "LoadWorldItemsFromMap(signed char**, float, int)"
                        callback = symbol + "::$_0::operator()(unsigned char, unsigned int, bool) const"
                        line = next(line for line in raw.splitlines() if line.startswith(key + " "))
                        table = subprocess.check_output(["nm", "-SC", "--defined-only", exe], text=True)
                        base = next(int(s.split()[0], 16) for s in table.splitlines() if s.endswith(" count_" + key))
                        fields = line.split()
                        self.assertEqual(len(fields), 10)
                        pc = (base + int(fields[-2]) - 1) % (1 << 64)
                        from unittest.mock import patch
                        for caller, expected in ((callback, 2), (symbol, 0), (callback + " extra", 0)):
                            with patch.object(drive.sp, "check_output", return_value=table + f"{pc:x} 1 t {caller}\n"):
                                counts = calls.parse(drive.pool_host_counts(line, exe), {key})
                                self.assertEqual(counts[key]["karte"], expected)
                        short = next(line for line in raw.splitlines() if line.startswith(key + " ")).rsplit(" ", 2)[0]
                        with self.assertRaisesRegex(RuntimeError, key):
                            drive.pool_host_counts(short, exe)
                    line = next(line for line in data.splitlines() if line.startswith(key + " "))
                    for bad in (line.rsplit(" ", 1)[0], line.replace(" 2 1 1", " 2 0 1"), line + " 0"):
                        with self.assertRaisesRegex(RuntimeError, key):
                            calls.parse(bad, {key})
                self.assertEqual(rows[lookup]["pool_query_host"], 159)
                self.assertEqual(rows[handle]["pool_locator_host"], 8)
                self.assertEqual(rows[add]["add_host"], 1)
                self.assertEqual(rows[remove]["remove_host"], 1)
                self.assertEqual(rows[move]["move_remove_host"], 1)
                with self.assertRaisesRegex(RuntimeError, "Grafik-Host"):
                    calls.parse(data.replace(add, "placeholder").replace(remove, add).replace("placeholder", remove), names)
                with self.assertRaisesRegex(RuntimeError, "Pool-Host"):
                    calls.parse(data.replace("159 0 159", "8 0 159").replace("8 0 0 8", "159 0 0 8"), names)

    def test_a9_three_item_file_counts(self):
        keys = ["ja2_save_map_items_" + op for op in ("save", "load", "count", "restore", "flush")]
        for cold in (False, True):
            for attempts in (1, 3):
                visits = 294 * attempts * (1 if cold else 2)
                counts = {name: dict(aufrufe=n, status_abweichend=0) for name, n in (
                    ("ja2_save_sector_file", visits), ("ja2_save_sector_file_confirm", visits),
                    ("ja2_save_map_next", visits), ("ja2_save_map_visit", visits),
                    ("ja2_save_map_load", attempts), ("ja2_save_map_add", 0 if cold else attempts),
                    ("ja2_save_map_retrieve", attempts))}
                expected = (0, 1, 1, 1, 0) if cold else (1, 1, 1, 1, 1)
                counts.update({key: dict(aufrufe=n * attempts, status_abweichend=0)
                               for key, n in zip(keys, expected, strict=True)})

                sector = sorted(calls.SECTOR_FLOW) + sorted(calls.MAP_CORPSES)
                for key in calls.WORLD_SLOTS:
                    n = 3 * attempts + (0 if cold else 8)
                    if key.endswith(("_resize", "_used")):
                        n = 1 if cold else 1063
                    counts[key] = dict(aufrufe=n, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed != 1")
                lookup = "ja2_save_pool_query_lookup"
                ownership = "ja2_save_pool_access_type"
                added = counts["ja2_save_world_slots_add"]["aufrufe"]
                type_queries = 0 if cold else 8
                minimum_queries = 2 * added + type_queries
                handle = "ja2_save_pool_locator_handle"
                recount = "ja2_save_pool_locator_recount"
                for key in calls.POOL_LOCATOR:
                    n = 7 if key == handle else 3 if key == recount else 0
                    counts[key] = dict(aufrufe=n, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed != 1")
                for key in calls.MOVE_HOSTS.keys() | calls.INSERT_HOSTS.keys():
                    indexed = 0 if cold else 4
                    n = added if key.endswith(("_remove", "_internal")) else 0
                    if key.endswith("_add"):
                        n = added - indexed
                    if key.endswith("_indexed"):
                        n = indexed
                    counts[key] = {"aufrufe": n, "status_abweichend": 0,
                                   key.removeprefix("ja2_save_pool_") + "_host": n}
                    if key in calls.INSERT_RESULTS:
                        counts[key].update(null=0, erfolg=n)
                    if key in calls.INSERT_NATIVE:
                        load = 3 * attempts if key.endswith("_add") else 0
                        counts[key].update(nativ=n, karte=indexed if not load else 0,
                                           extra=n-load if load else 0, laden=load, sonstige=0)
                for key in calls.POOL_GRAPHIC:
                    counts[key] = dict(aufrufe=0, status_abweichend=0)
                graphic = ["ja2_save_pool_graphic_" + op for op in ("add", "remove")]
                for key in graphic:
                    op = key.rsplit("_", 1)[1]
                    counts[key] = {"aufrufe": added, "status_abweichend": 0, op + "_host": added}
                visibility = dict(look=0, reveal=0, on=0, hidden=0, adjust=2*added,
                                  loop=2*added+4*attempts, obscured=2*added+4*attempts)
                for op, n in visibility.items():
                    key = "ja2_save_pool_visibility_" + op
                    counts[key] = dict(aufrufe=n, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed != 1")
                for key in calls.POOL_ACCESS:
                    counts[key] = dict(aufrufe=type_queries if key == ownership else 0, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed != 1")
                for key in calls.POOL_QUERY:
                    counts[key] = dict(aufrufe=minimum_queries if key == lookup else 0, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed != 1")
                for key in calls.WORLD_BOMBS:
                    counts[key] = dict(aufrufe=0, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed != 1")
                store = ((attempts, 0, attempts, 2*attempts, 4*attempts, 0, attempts, 2*attempts)
                         if cold else (attempts+1, 0, attempts+1, 5*attempts+2, 7*attempts+4,
                                       attempts, 0, 3*attempts+2))
                for key, visits in zip(sorted(calls.WORLD_STORE), store, strict=True):
                    counts[key] = dict(aufrufe=visits, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed != 1")
                s, n = (0, attempts) if cold else (attempts, attempts + 1)
                for key in calls.PRESERVED:
                    visits = 2*s if key == "ja2_save_preserved_civilian" else 0
                    counts[key] = dict(aufrufe=visits, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed != 1")
                for key in calls.LINKS:
                    visits = dict(save=s, legacy=0, enemy=attempts, civilian=0, look=0)[key.rsplit("_", 1)[1]]
                    counts[key] = dict(aufrufe=visits, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed != 1")
                for key in calls.ORDER:
                    visits = dict(count=0, sort=0 if cold else 4, original=2*n, alternate=2*n,
                                  profile16=0, profile8=0)[key.rsplit("_", 1)[1]]
                    counts[key] = dict(aufrufe=visits, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed != 1")
                for key in calls.PLACEMENT:
                    visits = dict(add=36, remove=36, basic=36, kill=4, init=1, load=1)[key.rsplit("_", 1)[1]]
                    counts[key] = dict(aufrufe=visits*n, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed != 1")
                for key in calls.MAP_NESTED:
                    counts[key] = dict(aufrufe=10*n if key.endswith("_placement") else 0, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed != 1")
                for key, visits in zip(sorted(calls.WORLD_MAP), (0 if cold else 4, n, n, 0, 0, 0, s), strict=True):
                    counts[key] = dict(aufrufe=visits, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed != 1")
                for key, visits in zip(sorted(calls.NPC_TEMP), (0, 2+attempts, 0, s, 2*s), strict=True):
                    counts[key] = dict(aufrufe=visits, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed != 1")
                for key, visits in zip(sorted(calls.SECTOR_TRANSFER), (attempts, 0, 0, s, 0), strict=True):
                    counts[key] = dict(aufrufe=visits, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed != 1")
                extra = 0 if cold else 2
                for key, visits in zip(sector, (n, 0, n, s, n+s, 0, extra, attempts, s+extra, n, s), strict=True):
                    counts[key] = dict(aufrufe=visits, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed != 1")
                revealed = ["ja2_save_map_revealed_" + op for op in ("apply", "capture", "load", "save", "set_bit")]
                per_attempt = (1, 0, 1, 0, 0) if cold else (1, 1, 1, 1, 136)
                counts.update({key: dict(aufrufe=n * attempts, status_abweichend=0)
                               for key, n in zip(revealed, per_attempt, strict=True)})
                apply = ["ja2_save_map_apply_" + op for op in (
                    "blood", "openable", "damage", "decal", "add_mine", "remove_mine", "window")]
                for key, n in zip(apply, (6, 62, 0, 0, 0, 0, 0), strict=True):
                    counts[key] = dict(aufrufe=n * attempts, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed > 1" if key.endswith("window") else "observed != 1")
                replay = [calls.MAP_REPLAY, *sorted(calls.MAP_ROOFS)]
                counts[calls.MAP_REPLAY] = dict(aufrufe=attempts, status_abweichend=0)
                self.assertEqual(calls.status_test(calls.MAP_REPLAY), "observed != 1")
                for key in calls.MAP_REWRITE | calls.MAP_ROOFS:
                    counts[key] = dict(aufrufe=0, status_abweichend=0)
                    self.assertEqual(calls.status_test(key), "observed > 1")
                record = sorted(calls.MAP_RECORD)
                self.assertEqual(len(record), 15)
                totals = {"add_struct": 1751, "remove_struct": 9} if cold else {
                    "add_struct": 3501, "remove_struct": 17, "remove_object": 56, "mines": 1, "openable": 62}
                for key in record:
                    op = key.removeprefix("ja2_save_map_record_")
                    extra = {"add_struct": 1751, "remove_struct": 9, "openable": 0 if cold else 62,
                             "mines": 0 if cold else 1}
                    n = totals.get(op, 0) + (attempts - 1) * extra.get(op, 0)
                    counts[key] = dict(aufrufe=n, status_abweichend=0)
                    if key in calls.MAP_RECORD_NATIVE:
                        counts[key].update(nativ=n, zuordnung_falsch=0)
                    self.assertEqual(calls.status_test(key), "observed != 1")
                cache = ["ja2_save_map_cache_" + op for op in ("enable", "save", "get", "open", "write", "close")]
                per_attempt = (2, 0, 0, 0, 0, 0) if cold else (4, 68, 68, 68, 68, 0)
                counts.update({key: dict(aufrufe=n * attempts, status_abweichend=0)
                               for key, n in zip(cache, per_attempt, strict=True)})
                doors = ["ja2_save_map_doors_" + op for op in (
                    "save_table", "load_table", "trash_table", "save_status", "load_status", "trash_status")]
                visits = (0, attempts, 3, 0, attempts, 2) if cold else (attempts, attempts, 5, attempts, attempts, 3)
                counts.update({key: dict(aufrufe=n, status_abweichend=0)
                               for key, n in zip(doors, visits, strict=True)})

                def check(rows):
                    return calls.check_sector_file_visits(rows, attempts, cold=cold, a9_three_items=True)

                # Both totals still satisfy the lookup floor and the timer bound
                # after exchanging them (491: 223/28 warm, 159/8 cold).
                a, b = (159, 8) if cold else (223, 28)
                a, b = a * attempts, max(b * attempts, minimum_queries)
                def bound(query, frames):
                    return {**counts, lookup: dict(aufrufe=query, status_abweichend=0,
                                                  pool_query_host=query, pool_locator_host=0),
                            handle: dict(aufrufe=frames, status_abweichend=0,
                                         pool_query_host=0, pool_locator_host=frames)}
                measured = bound(a, b)
                check(measured)
                check(bound(b, a))
                for left, right in ((measured[handle], measured[lookup]),
                                    ({**measured[lookup], "aufrufe": b}, {**measured[handle], "aufrufe": a})):
                    with self.assertRaisesRegex(RuntimeError, f"{lookup}|{handle}"):
                        check({**measured, lookup: left, handle: right})
                counts = bound(minimum_queries, 7)
                for key, other in zip(graphic, reversed(graphic)):
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({**counts, key: counts[other]})
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({**counts, key: {**counts[key], "aufrufe": 0}})
                sector.extend(sorted(calls.POOL_GRAPHIC))
                sector.extend(sorted(calls.MOVE_HOSTS))
                sector.extend(sorted(calls.INSERT_HOSTS))
                self.assertEqual(set(check(counts)), {k for k, v in counts.items() if v["aufrufe"]})
                plain, indexed_key = "ja2_save_pool_insert_add", "ja2_save_pool_insert_indexed"

                def split_rows(n):
                    return {**counts,
                            plain: dict(aufrufe=added-n, status_abweichend=0, insert_add_host=added-n,
                                        null=0, erfolg=added-n, nativ=added-n, karte=0,
                                        extra=added-n-3*attempts, laden=3*attempts, sonstige=0),
                            indexed_key: dict(aufrufe=n, status_abweichend=0, insert_indexed_host=n,
                                              null=0, erfolg=n, nativ=n, karte=n, extra=0, laden=0, sonstige=0)}

                if cold:
                    with self.assertRaisesRegex(RuntimeError, indexed_key):
                        check(split_rows(1))
                else:
                    check(split_rows(3))
                    check(split_rows(5))
                    wrong = split_rows(added - indexed)
                    for key in (plain, indexed_key):
                        for field in ("karte", "extra", "laden", "sonstige"):
                            wrong[key][field] = counts[key][field]
                    with self.assertRaisesRegex(RuntimeError, indexed_key):
                        check(wrong)
                    # The totals still balance when both consumers choose the
                    # wrong entry and their native counts move along with them.
                    wrong = split_rows(added - indexed)
                    wrong[plain].update(karte=indexed, extra=0, laden=0)
                    wrong[indexed_key].update(karte=0, extra=added-indexed-3*attempts, laden=3*attempts)
                    with self.assertRaisesRegex(RuntimeError, indexed_key):
                        check(wrong)
                    swapped = split_rows(added - indexed)
                    for key in (plain, indexed_key):
                        swapped[key]["nativ"] = counts[key]["nativ"]
                    with self.assertRaisesRegex(RuntimeError, indexed_key):
                        check(swapped)
                    with self.assertRaisesRegex(RuntimeError, indexed_key):
                        check(split_rows(0))
                for key in (plain, indexed_key, "ja2_save_pool_insert_internal"):
                    field = key.removeprefix("ja2_save_pool_") + "_host"
                    row = counts[key]
                    if row["erfolg"]:
                        with self.assertRaisesRegex(RuntimeError, key):
                            check({**counts, key: {**row, "null": 1, "erfolg": row["erfolg"]-1}})
                    n = row["aufrufe"] + 1
                    for replacement in ({**row, field: n}, {**row, field: n, "aufrufe": n}):
                        with self.assertRaisesRegex(RuntimeError, "ja2_save_pool_insert_"):
                            check({**counts, key: replacement})
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({k: v for k, v in counts.items() if k != key})
                    with self.assertRaisesRegex(RuntimeError, key):
                        suffix = f" {n} 0 0 0 {n}" if key in calls.INSERT_NATIVE else ""
                        calls.parse(f"{key} {n} 0 {calls.INSERT_HOSTS[key]+1} {n} 0 {n}{suffix}\n", {key})
                for delta in (1, 2):
                    paired = {**counts, **{k: {**counts[k], "aufrufe": counts[k]["aufrufe"] + delta}
                                           for k in record if k in ("ja2_save_map_record_add_struct",
                                                                    "ja2_save_map_record_remove_struct")}}
                    with self.assertRaisesRegex(RuntimeError, "ja2_save_map_record_"):
                        check(paired)
                    for key in calls.MAP_RECORD_NATIVE:
                        paired[key] = {**paired[key], "nativ": paired[key]["aufrufe"]}
                    check(paired)
                for key in calls.MAP_RECORD_NATIVE:
                    row = counts[key]
                    for field in ("nativ", "zuordnung_falsch"):
                        with self.assertRaisesRegex(RuntimeError, key):
                            check({**counts, key: {**row, field: row[field] + 1}})
                        with self.assertRaisesRegex(RuntimeError, key):
                            check({**counts, key: {k: v for k, v in row.items() if k != field}})
                silent = {**counts, **{k: dict(aufrufe=0, status_abweichend=0) for k in revealed}}
                calls.check_sector_file_visits(silent, attempts, cold=cold)
                with self.assertRaisesRegex(RuntimeError, "ja2_save_map_revealed_"):
                    check(silent)
                silent = {**counts, **{k: dict(aufrufe=0, status_abweichend=0) for k in cache}}
                calls.check_sector_file_visits(silent, attempts, cold=cold)
                with self.assertRaisesRegex(RuntimeError, "ja2_save_map_cache_enable"):
                    check(silent)
                silent = {**counts, **{k: dict(aufrufe=0, status_abweichend=0) for k in apply}}
                calls.check_sector_file_visits(silent, attempts, cold=cold)
                with self.assertRaisesRegex(RuntimeError, "ja2_save_map_apply_"):
                    check(silent)
                silent = {**counts, **{k: dict(aufrufe=0, status_abweichend=0) for k in record}}
                calls.check_sector_file_visits(silent, attempts, cold=cold)
                with self.assertRaisesRegex(RuntimeError, "ja2_save_map_record_"):
                    check(silent)
                silent = {**counts, calls.MAP_REPLAY: dict(aufrufe=0, status_abweichend=0)}
                calls.check_sector_file_visits(silent, attempts, cold=cold)
                with self.assertRaisesRegex(RuntimeError, calls.MAP_REPLAY):
                    check(silent)
                sector.extend(sorted(calls.WORLD_STORE | calls.WORLD_BOMBS | calls.SECTOR_TRANSFER | calls.NPC_TEMP | calls.WORLD_MAP))
                sector.extend(sorted(calls.MAP_NESTED))
                sector.extend(sorted(calls.PLACEMENT))
                sector.extend(sorted(calls.ORDER))
                sector.extend(sorted(calls.LINKS))
                sector.extend(sorted(calls.PRESERVED))
                sector.extend(sorted(calls.POOL_QUERY - {lookup}))
                sector.extend(sorted(calls.POOL_VISIBILITY))
                sector.extend(sorted(calls.POOL_LOCATOR - {handle, recount}))
                check(bound(minimum_queries, counts[recount]["aufrufe"]))
                for key in (handle, recount):
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({k: v for k, v in counts.items() if k != key})
                    for n, bad in ((0, 0), (1, 1), (-1, 0)):
                        with self.assertRaisesRegex(RuntimeError, key):
                            check({**counts, key: dict(aufrufe=n, status_abweichend=bad)})
                    for other in calls.POOL_LOCATOR - {key}:
                        with self.assertRaisesRegex(RuntimeError, f"{key}|{other}"):
                            check({**counts, key: counts[other], other: counts[key]})
                sector.extend(sorted(calls.POOL_ACCESS - {ownership}))
                for n, bad in ((1 if cold else 0, 0), (added + 1, 0), (type_queries, 1)):
                    with self.assertRaisesRegex(RuntimeError, ownership):
                        check({**counts, ownership: dict(aufrufe=n, status_abweichend=bad)})
                with self.assertRaisesRegex(RuntimeError, ownership):
                    check({k: v for k, v in counts.items() if k != ownership})
                for key in calls.POOL_ACCESS - {ownership}:
                    if type_queries:
                        with self.assertRaisesRegex(RuntimeError, ownership):
                            check({**counts, ownership: counts[key], key: counts[ownership]})
                if not cold:
                    check({**counts, ownership: dict(aufrufe=7, status_abweichend=0)})
                    with self.assertRaisesRegex(RuntimeError, lookup):
                        check({**counts, ownership: dict(aufrufe=9, status_abweichend=0)})
                check(bound(minimum_queries + 97, 7))
                for n, bad in ((0, 0), (minimum_queries - 1, 0), (minimum_queries, 1)):
                    with self.assertRaisesRegex(RuntimeError, lookup):
                        check({**counts, lookup: dict(aufrufe=n, status_abweichend=bad)})
                with self.assertRaisesRegex(RuntimeError, lookup):
                    check({k: v for k, v in counts.items() if k != lookup})
                for key in calls.POOL_QUERY - {lookup}:
                    with self.assertRaisesRegex(RuntimeError, lookup):
                        check({**counts, lookup: counts[key], key: counts[lookup]})
                for key in calls.WORLD_SLOTS:
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({k: v for k, v in counts.items() if k != key})
                    for field in ("aufrufe", "status_abweichend"):
                        with self.assertRaisesRegex(RuntimeError, key):
                            check({**counts, key: {**counts[key], field: counts[key][field] + 1}})
                    for other in calls.WORLD_SLOTS:
                        if counts[key] != counts[other]:
                            with self.assertRaisesRegex(RuntimeError, f"{key}|{other}"):
                                check({**counts, key: counts[other], other: counts[key]})
                for group in (revealed, cache, apply, record, replay, sector):
                    for i, key in enumerate(group):
                        for other in group[:i]:
                            if counts[key] != counts[other]:
                                with self.assertRaisesRegex(RuntimeError, f"{key}|{other}"):
                                    check({**counts, key: counts[other], other: counts[key]})
                for key in keys + doors + revealed + cache + apply + record + sector:
                    row = counts[key]
                    for n in {0, 1, 2 * attempts, 68, 136, row["aufrufe"] + 1, max(0, row["aufrufe"] - 1)} - {row["aufrufe"]}:
                        with self.assertRaisesRegex(RuntimeError, f"{key} erwartet .*erhalten {n}"):
                            check({**counts, key: {**row, "aufrufe": n}})
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({k: v for k, v in counts.items() if k != key})
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({**counts, key: {**row, "status_abweichend": 1}})
                broken = {**counts, **{k: dict(aufrufe=99, status_abweichend=0) for k in keys}}
                with self.assertRaisesRegex(RuntimeError, keys[0]):
                    check(broken)
                empty = {**counts, **{k: dict(aufrufe=0, status_abweichend=0) for k in keys[:-1]}}
                calls.check_sector_file_visits(empty, attempts, cold=cold)
                with self.assertRaisesRegex(RuntimeError, keys[int(cold)]):
                    check(empty)

    def test_sector_file_visits_transfer_minimum(self):
        def check(searches, added, retrieved):
            counts = {name: dict(aufrufe=n, status_abweichend=0) for name, n in (
                ("ja2_save_sector_file", searches), ("ja2_save_sector_file_confirm", searches),
                ("ja2_save_map_next", searches), ("ja2_save_map_visit", 294),
                ("ja2_save_map_load", 1), ("ja2_save_map_add", added),
                ("ja2_save_map_retrieve", retrieved))}
            counts.update({key: dict(aufrufe=0, status_abweichend=0) for key in calls.MAP_ITEMS | calls.MAP_DOORS | calls.MAP_CORPSES | calls.MAP_REVEALED | calls.MAP_APPLY | calls.MAP_CACHE | calls.MAP_RECORD | calls.MAP_REWRITE | calls.MAP_ROOFS | calls.SECTOR_FLOW | calls.WORLD_STORE | calls.WORLD_BOMBS | calls.WORLD_SLOTS | calls.SECTOR_TRANSFER | calls.NPC_TEMP | calls.WORLD_MAP | calls.POOL_QUERY | calls.POOL_ACCESS | calls.POOL_VISIBILITY | calls.POOL_LOCATOR | calls.POOL_GRAPHIC | calls.MOVE_HOSTS.keys() | {calls.MAP_REPLAY}})
            counts.update({key: dict(aufrufe=0, status_abweichend=0) for key in calls.INSERT_HOSTS.keys() | calls.MAP_NESTED | calls.PLACEMENT | calls.ORDER | calls.LINKS | calls.PRESERVED})
            return set(calls.check_sector_file_visits(counts, 1, cold=True))

        for added, retrieved in ((0, 0), (0, 6), (3, 3)):
            with self.subTest(added=added, retrieved=retrieved):
                with self.assertRaisesRegex(RuntimeError, "Kartentransfers"):
                    check(301, added, retrieved)
        empty = check(294, 0, 0)
        self.assertEqual(check(301, 0, 7), empty | {"ja2_save_map_retrieve"})
        self.assertEqual(check(301, 3, 4), empty | {"ja2_save_map_add", "ja2_save_map_retrieve"})

    def test_block_visits(self):
        counts = {n: dict(aufrufe=3, status_abweichend=0) for n in calls.BLOCK_READERS}
        counts.update({n: dict(aufrufe=0, status_abweichend=0) for n in calls.MAP_EFFECTS})
        counts[calls.SHELL_READER] = dict(aufrufe=3, status_abweichend=0, physik=0, hinterlassenschaften=0,
                                          cursor=3, physikplaetze=0, listen=0, posten=0)
        counts.update({n: dict(aufrufe=0, status_abweichend=0) for n in calls.GROUP_READERS})
        counts["ja2_save_movement_layout"] = dict(aufrufe=6, status_abweichend=0)
        counts["ja2_save_waypoints_read"]["aufrufe"] = 6
        counts["ja2_save_enemy_group_read"]["aufrufe"] = 6
        counts["ja2_save_soldier_path_count"] = dict(aufrufe=5, status_abweichend=0)
        path = "ja2_save_merc_path_read"
        counts[path] = dict(aufrufe=5, status_abweichend=0)
        counts["ja2_save_replace_quotes_read"] = dict(aufrufe=6, status_abweichend=0)
        counts["ja2_save_quote_slot_read"] = dict(aufrufe=1590, status_abweichend=0)
        block = "ja2_save_quote_block_read"
        counts[block] = dict(aufrufe=0, status_abweichend=0)
        counts[calls.MINE_LIST_READER] = dict(aufrufe=9, status_abweichend=0)
        counts[calls.MILITIA_READER] = dict(aufrufe=0, status_abweichend=0)
        for visits, wrong in [(2, 0), (3, 1)]:
            counts[calls.INCIDENT_READER] = dict(aufrufe=visits, status_abweichend=wrong)
            with self.assertRaises(RuntimeError):
                calls.check_block_visits(counts, 3)
        counts[calls.INCIDENT_READER] = dict(aufrufe=3, status_abweichend=0)
        self.assertNotIn(block, calls.check_block_visits(counts, 3))
        counts[calls.INCIDENT_READER]["aufrufe"] += 1
        counts[block]["aufrufe"] = 1530
        self.assertEqual(len(calls.check_block_visits(counts, 3)), 61)
        for symbol in calls.MAP_EFFECTS:
            row = dict(aufrufe=2, status_abweichend=0)
            self.assertIn(symbol, calls.check_block_visits({**counts, symbol: row}, 3))
            row["status_abweichend"] = 1
            with self.assertRaises(RuntimeError):
                calls.check_block_visits({**counts, symbol: row}, 3)
        self.assertNotIn(calls.SHELL_READER, calls.BLOCK_READERS)
        full = dict(aufrufe=10, status_abweichend=0, physik=2, hinterlassenschaften=5,
                    cursor=3, physikplaetze=2, listen=2, posten=5)
        def verify(row):
            return calls.check_block_visits({**counts, calls.SHELL_READER: row}, 3)
        self.assertIn(calls.SHELL_READER, verify(full))
        for field in ("physik", "hinterlassenschaften", "cursor"):
            for delta in (-1, 1):
                with self.assertRaises(RuntimeError):
                    verify({**full, field: full[field] + delta, "aufrufe": full["aufrufe"] + delta})
        for change in (dict(physik=3, hinterlassenschaften=4), dict(cursor=2, physik=3),
                       dict(physikplaetze=1), dict(posten=6), dict(listen=0), dict(listen=6),
                       dict(status_abweichend=1), dict(aufrufe=9)):
            with self.assertRaises(RuntimeError):
                verify({**full, **change})
        with self.assertRaises(RuntimeError):
            verify({})
        for visits, wrong in ((8, 0), (10, 0), (9, 1)):
            with self.assertRaises(RuntimeError):
                calls.check_block_visits({**counts, calls.MINE_LIST_READER: dict(aufrufe=visits, status_abweichend=wrong)}, 3)
        self.assertNotIn(calls.MILITIA_READER, calls.check_block_visits(counts, 3))
        counts[calls.MILITIA_READER]["aufrufe"] = 2
        self.assertIn(calls.MILITIA_READER, calls.check_block_visits(counts, 3))
        with self.assertRaises(RuntimeError):
            calls.check_block_visits({**counts, calls.MILITIA_READER: dict(aufrufe=2, status_abweichend=1)}, 3)
        for name in calls.QUOTE_READERS:
            for key in ("aufrufe", "status_abweichend"):
                with self.assertRaises(RuntimeError):
                    calls.check_block_visits({**counts, name: {**counts[name], key: counts[name][key] + 1}}, 3)
        for visits, wrong in [(4, 0), (6, 0), (5, 1)]:
            with self.assertRaises(RuntimeError):
                calls.check_block_visits({**counts, path: dict(aufrufe=visits, status_abweichend=wrong)}, 3)
        for name in calls.GROUP_READERS:
            with self.assertRaises(RuntimeError):
                calls.check_block_visits({**counts, name: dict(aufrufe=7, status_abweichend=0)}, 3)
            with self.assertRaises(RuntimeError):
                calls.check_block_visits({**counts, name: {**counts[name], "status_abweichend": 1}}, 3)
        for name in calls.LEGACY_READERS:
            with self.assertRaises(RuntimeError):
                calls.check_block_visits({**counts, name: dict(aufrufe=1, status_abweichend=0)}, 3)
        for name in calls.BLOCK_READERS:
            for visits, wrong in [(2, 0), (4, 0), (3, 1)]:
                with self.assertRaises(RuntimeError):
                    calls.check_block_visits({**counts, name: dict(aufrufe=visits, status_abweichend=wrong)}, 3)

    def test_knowledge_visits(self):
        name = "ja2_save_knowledge_bytes"
        for attempts, cold, minimum in ((1, True, 11), (3, False, 66)):
            for n in (minimum, minimum + 1):
                counts = {name + suffix: {"aufrufe": n, "status_abweichend": 0}
                          for suffix in ("", "_confirm")}
                check = calls.check_knowledge_visits
                self.assertEqual(set(check(counts, attempts, cold=cold)), set(counts))
                old = {name: counts[name]}
                self.assertEqual(check(old, attempts, cold=cold, legacy=True), (name,))
                for key, row in counts.items():
                    with self.assertRaisesRegex(RuntimeError, key):
                        check({k: v for k, v in counts.items() if k != key}, attempts, cold=cold)
                    for field in row:
                        with self.assertRaisesRegex(RuntimeError, key):
                            check({**counts, key: {**row, field: row[field] + 1}}, attempts, cold=cold)
            with self.assertRaisesRegex(RuntimeError, name):
                check({k: {**v, "aufrufe": minimum - 1} for k, v in counts.items()}, attempts, cold=cold)

    def test_quote_visits(self):
        names = ("ja2_save_npc_quotes", "ja2_save_npc_replacement")
        for attempts in (1, 3):
            counts = {name + suffix: {"aufrufe": attempts * 2, "status_abweichend": 0}
                      for name in names for suffix in ("", "_confirm")}
            self.assertEqual(set(calls.check_quote_visits(counts, attempts)), set(counts))
            old = {key: counts[key] for key in names}
            self.assertEqual(calls.check_quote_visits(old, attempts, legacy=True), names)
            for key, row in counts.items():
                with self.assertRaisesRegex(RuntimeError, key):
                    calls.check_quote_visits({k: v for k, v in counts.items() if k != key}, attempts)
                for field in row:
                    with self.assertRaisesRegex(RuntimeError, key):
                        calls.check_quote_visits({**counts, key: {**row, field: row[field] + 1}}, attempts)

    def test_table_visits(self):
        name = "ja2_save_table_layout"
        for attempts in (1, 3):
            counts = {name + suffix: {"aufrufe": attempts * 3, "status_abweichend": 0}
                      for suffix in ("", "_confirm")}
            self.assertEqual(set(calls.check_table_visits(counts, attempts)), set(counts))
            self.assertEqual(calls.check_table_visits({name: counts[name]}, attempts, legacy=True), (name,))
            for key, row in counts.items():
                with self.assertRaisesRegex(RuntimeError, key):
                    calls.check_table_visits({k: v for k, v in counts.items() if k != key}, attempts)
                for field in row:
                    with self.assertRaisesRegex(RuntimeError, key):
                        calls.check_table_visits({**counts, key: {**row, field: row[field] + 1}}, attempts)

    def test_dealer_visits(self):
        names = ("ja2_save_dealer_status_count", "ja2_save_dealer_item")
        for attempts, stock in ((1, 654), (3, 1854), (3, 1932)):
            counts = {name + suffix: {"aufrufe": attempts if name == names[0] else stock, "status_abweichend": 0}
                      for name in names for suffix in ("", "_confirm")}
            counts.update({n: dict(aufrufe=stock, status_abweichend=0) for n in calls.DEALER_ITEM_READERS})
            self.assertEqual(set(calls.check_dealer_visits(counts, attempts)), set(counts))
            old = {name: counts[name] for name in names}
            self.assertEqual(calls.check_dealer_visits(old, attempts, legacy=True), names)
            for key, row in counts.items():
                with self.assertRaisesRegex(RuntimeError, key):
                    calls.check_dealer_visits({k: v for k, v in counts.items() if k != key}, attempts)
                for field in row:
                    with self.assertRaisesRegex(RuntimeError, key):
                        calls.check_dealer_visits({**counts, key: {**row, field: row[field] + 1}}, attempts)
            for key in (names[1], names[1] + "_confirm"):
                counts[key]["aufrufe"] = 0
            with self.assertRaisesRegex(RuntimeError, names[1]):
                calls.check_dealer_visits(counts, attempts)

    def test_general_visits(self):
        names = ("ja2_save_general_layout", "ja2_save_general_restore")
        for attempts in (1, 3):
            counts = {name + suffix: {"aufrufe": attempts, "status_abweichend": 0}
                      for name in names for suffix in ("", "_confirm")}
            self.assertEqual(set(calls.check_general_visits(counts, attempts)), set(counts))
            old = {name: counts[name] for name in names}
            self.assertEqual(calls.check_general_visits(old, attempts, legacy=True), names)
            for key, row in counts.items():
                with self.assertRaisesRegex(RuntimeError, key):
                    calls.check_general_visits({k: v for k, v in counts.items() if k != key}, attempts)
                for field in row:
                    with self.assertRaisesRegex(RuntimeError, key):
                        calls.check_general_visits({**counts, key: {**row, field: row[field] + 1}}, attempts)

    def test_team_visits(self):
        name = "ja2_save_tactical_teams"
        for loads, rejected in ((3, 0), (1, 0), (1, 1)):
            counts = {key: {"aufrufe": 2 * loads + rejected, "status_abweichend": 0}
                      for key in (name, name + "_confirm")}
            self.assertEqual(set(calls.check_team_visits(counts, loads, rejected)), set(counts))
            self.assertEqual(calls.check_team_visits({name: counts[name]}, loads, rejected, legacy=True), (name,))
            for key, row in counts.items():
                with self.assertRaisesRegex(RuntimeError, key):
                    calls.check_team_visits({k: v for k, v in counts.items() if k != key}, loads, rejected)
                for field in row:
                    with self.assertRaisesRegex(RuntimeError, key):
                        calls.check_team_visits({**counts, key: {**row, field: row[field] + 1}}, loads, rejected)

    def test_option_visits_with_old_and_checked_reports(self):
        names = ("ja2_save_option_source", "ja2_save_load_preflight", "ja2_save_load_failure_message")
        for suffixes in (("",), ("", "_checked", "_confirm")):
            for messages in (0, 1):
                counts = {name + suffix: {"aufrufe": 0 if len(suffixes) > 1 and not suffix else visits,
                                          "status_abweichend": 0}
                          for name, visits in zip(names, (3, 3, messages)) for suffix in suffixes}
                self.assertEqual(calls.check_option_visits(counts, 3, messages),
                                 {key for key, row in counts.items() if row["aufrufe"]})
                for key, row in counts.items():
                    for field in row:
                        bad = {**counts, key: {**row, field: row[field] + 1}}
                        with self.assertRaisesRegex(RuntimeError, key):
                            calls.check_option_visits(bad, 3, messages)
                    with self.assertRaisesRegex(RuntimeError, key):
                        calls.check_option_visits({k: v for k, v in counts.items() if k != key}, 3, messages)

    def test_prefix_visits_with_old_and_checked_reports(self):
        for suffixes in (("",), ("_checked", "_confirm")):
            counts = {old + suffix: {"aufrufe": 3, "status_abweichend": 0}
                      for old in ("ja2_save_fixed_span", "ja2_save_event_span") for suffix in suffixes}
            self.assertEqual(set(calls.check_prefix_visits(counts, 3)), set(counts))
            for name in counts:
                for visits, errors in ((2, 0), (4, 0), (3, 1)):
                    bad = {**counts, name: {"aufrufe": visits, "status_abweichend": errors}}
                    with self.assertRaisesRegex(RuntimeError, name):
                        calls.check_prefix_visits(bad, 3)
                missing = counts.copy()
                del missing[name]
                with self.assertRaisesRegex(RuntimeError, name):
                    calls.check_prefix_visits(missing, 3)

    def test_laptop_visits_with_old_and_checked_reports(self):
        old = "ja2_save_laptop_span"
        for name in (old, old + "_checked"):
            counts = {old: {"aufrufe": 0, "status_abweichend": 0}}
            counts[name] = {"aufrufe": 3, "status_abweichend": 0}
            self.assertEqual(calls.check_laptop_visits(counts, 3), name)
            for visits, errors in ((2, 0), (4, 0), (3, 1)):
                counts[name] = {"aufrufe": visits, "status_abweichend": errors}
                with self.assertRaises(RuntimeError):
                    calls.check_laptop_visits(counts, 3)

    def test_restore_substitution_outside_mail_section(self):
        import shutil
        import subprocess

        cxx = shutil.which("clang++-23") or shutil.which("c++")
        if not cxx:
            self.skipTest("C++17-Compiler fehlt")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            header = root / "ja2_save.h"
            names = {"ja2_save_soldier_table_read", "ja2_save_restore_file", "ja2_save_load_mail"}
            header.write_text("#include <stdint.h>\n" + "".join(
                f"uint32_t {name}(uint32_t host);\n" for name in sorted(names)))
            observer = Path(calls.__file__).with_name("observer.cpp").read_text()
            start = observer.index("namespace embedded_calls {")
            end = observer.index('extern "C" HWFILE __real_', start)
            source = calls.source([header], names, subset=True) + r"""
#include <cassert>
#include <cstring>
#include <cstdlib>
using HWFILE = unsigned;
using UINT32 = uint32_t;
constexpr UINT32 FILE_ACCESS_WRITE = 1;
""" + observer[start:end] + r"""
extern "C" uint32_t __real_ja2_save_soldier_table_read(uint32_t) { return 1; }
extern "C" uint32_t __real_ja2_save_restore_file(uint32_t) { return 1; }
extern "C" uint32_t __real_ja2_save_load_mail(uint32_t) { return 1; }
void load(int inside) {
    embedded_calls::current.begin();
    __wrap_ja2_save_soldier_table_read(0);
    for (int i = 0; i < inside; ++i) __wrap_ja2_save_restore_file(0);
    __wrap_ja2_save_load_mail(0);
    for (int i = inside; i < 4; ++i) __wrap_ja2_save_restore_file(0);
}
int main() {
    embedded_calls::current.begin();
    __wrap_ja2_save_soldier_table_read(0);
    // Abort before mail, then immediately retry with a complete section.
    load(3);
    assert(other_ja2_save_soldier_table_read == 0 && other_ja2_save_restore_file == 0);
    assert(completedMailSections == 1 && other_ja2_save_load_mail == 0);
    load(2); // Same four restores, one displaced beyond the mail entry.
    assert(calls_ja2_save_restore_file == 8 && completedMailSections == 1 && other_ja2_save_load_mail == 1);
    load(4);
    assert(completedMailSections == 1 && other_ja2_save_load_mail == 2);
    load(3);
    assert(calls_ja2_save_restore_file == 16 && completedMailSections == 2 && other_ja2_save_load_mail == 2);
}
"""
            exe = root / "restore-section"
            subprocess.run([cxx, "-std=c++17", "-x", "c++", "-", "-o", exe],
                           input=source, cwd=root, text=True, check=True)
            subprocess.run([exe], cwd=root, check=True)

    def test_embedded_visits_with_old_and_checked_reports(self):
        for suffix in ("", "_checked"):
            counts = {"ja2_save_" + name + suffix: {"aufrufe": visits, "status_abweichend": 0}
                      for name, visits in (("embedded_step", 8), ("restore_next", 16))}
            counts.update({"ja2_save_restore_file": dict(aufrufe=6, status_abweichend=0),
                           "ja2_save_load_mail": dict(aufrufe=2, status_abweichend=0)})
            self.assertEqual(set(calls.check_embedded_visits(counts, 2)), set(counts))
            for name in counts:
                for field, change in (("aufrufe", -1), ("status_abweichend", 1)):
                    bad = {**counts, name: {**counts[name], field: counts[name][field] + change}}
                    with self.assertRaisesRegex(RuntimeError, name):
                        calls.check_embedded_visits(bad, 2)
        counts["ja2_save_embedded_step"] = counts.pop("ja2_save_embedded_step_checked")
        with self.assertRaisesRegex(RuntimeError, "embedded_step_checked"):
            calls.check_embedded_visits(counts, 2)

    def test_profile_visits_with_old_and_checked_reports(self):
        for suffix in ("", "_checked"):
            counts = {"ja2_save_profile_" + name: {"aufrufe": visits, "status_abweichend": 0}
                      for name, visits in (("count" + suffix, 2), ("action" + suffix, 510), ("items", 510))}
            counts.update({"ja2_save_profile_" + name + "_read": dict(aufrufe=visits, status_abweichend=0)
                           for name, visits in (("table", 2), ("inventory", 510), ("opinions", 510))})
            counts.update({"ja2_save_" + name + "_read": dict(aufrufe=2, status_abweichend=0)
                           for name in ("tactical", "clock", "laptop", "soldier_table")})
            self.assertEqual(set(calls.check_profile_visits(counts, 2)), set(counts))
            for name in counts:
                for field in counts[name]:
                    bad = {**counts, name: {**counts[name], field: counts[name][field] + 1}}
                    with self.assertRaisesRegex(RuntimeError, name):
                        calls.check_profile_visits(bad, 2)
        counts["ja2_save_profile_count"] = counts.pop("ja2_save_profile_count_checked")
        with self.assertRaisesRegex(RuntimeError, "count_checked"):
            calls.check_profile_visits(counts, 2)


    def check_soldier_writers(self, counts, saves, expected):
        profile, soldier, path = calls.MERC_WRITERS[1], *calls.MERC_WRITERS[3:]
        self.assertEqual(calls.check_save_entry(counts, saves, active=saves), expected)
        # Mail, A9, cold load and cold retry after rejected IPQ.
        for active in ({0: (0, 7, 14), 1: (7,), 3: (0, 3)}[saves]):
            written = active if saves else 0
            rows = {**counts, soldier: dict(aufrufe=written, status_abweichend=0),
                    path: dict(aufrufe=written, status_abweichend=0)}
            with self.subTest(saves=saves, active=active):
                self.assertEqual(calls.check_save_entry(rows, saves, active=active),
                                 expected if written else expected - {soldier, path})
                for name in (profile, soldier, path):
                    missing = rows.copy()
                    del missing[name]
                    with self.assertRaises(RuntimeError):
                        calls.check_save_entry(missing, saves, active=active)
                    for field in ("aufrufe", "status_abweichend"):
                        bad = {**rows, name: rows[name].copy()}
                        bad[name][field] += 1
                        with self.assertRaises(RuntimeError):
                            calls.check_save_entry(bad, saves, active=active)
                for wrong in {0, written + 1, 1284 * saves + 1} - {written}:
                    bad = {**rows, soldier: dict(rows[soldier], aufrufe=wrong),
                           path: dict(rows[path], aufrufe=wrong)}
                    with self.assertRaises(RuntimeError):
                        calls.check_save_entry(bad, saves, active=active)

    def test_explicit_legacy_zero_and_controls(self):
        for old in ("ja2_save_garrison_count", "ja2_save_garrison_links",
                    "ja2_save_order_bytes", "ja2_save_renewal_count", "ja2_save_soldier_target_187",
                    "ja2_save_soldier_slot", "ja2_save_soldier_keys",
                    "ja2_save_profile_count", "ja2_save_profile_action",
                    "ja2_save_option_source", "ja2_save_load_preflight", "ja2_save_load_failure_message",
                    "ja2_save_fixed_span", "ja2_save_event_span",
                    "ja2_save_laptop_span", "ja2_save_embedded_step", "ja2_save_restore_next",
                    "ja2_save_profile_prefix", "ja2_save_profile_span"):
            new = old + "_checked"
            names = {old, new}
            self.assertEqual(len(calls.parse(new + " 1 0\n" + old + " 0 0", names)), 2)
            for data in (new + " 1 0", new + " 1 0\n" + old + " 1 0",
                         new + " 1 0\n" + old + " 0 1"):
                with self.assertRaises(RuntimeError):
                    calls.parse(data, names)


if __name__ == "__main__":
    unittest.main()
