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


if __name__ == "__main__":
    unittest.main()
