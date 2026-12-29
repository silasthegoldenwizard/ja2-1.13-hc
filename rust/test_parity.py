"""Gegenproben für den lokalen Build- und Paritätsvergleich ohne Engine-Build."""

import hashlib
import json
import os
import shutil
import struct
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import Mock, patch

import parity
import parity_cache as cache
import game_probe
from playtest import backends, bink, calls, ini_vfs, intro, levels, loading, main_probe, menu, player, playlist, png_vfs, position, progress, raster_vfs, screen, smkaudio, smkplay, splash, surface, xml_lists, xml_map, xml_pair, xml_records, xml_vfs


class TestBink(unittest.TestCase):
    def test_kurze_filmtonspur(self):
        from playtest.drive import short_movie_audio

        def chunk(name, body):
            return name + struct.pack("<I", len(body)) + body

        fields = bytearray(56)
        fields[:4] = b"auds"
        struct.pack_into("<5I", fields, 20, 4, 192000, 0, 14400, 19200)
        track = chunk(b"strh", fields)
        tone = bytes(range(192)) * 100
        block = chunk(b"00db", bytes(24))
        movie = chunk(b"LIST", b"movi" + (block + chunk(b"01wb", tone)) * 3)
        data = chunk(b"RIFF", b"AVI " + track + movie)
        result = short_movie_audio(data)
        struct.pack_into("<II", fields, 32, 480, 1920)
        expected = chunk(b"LIST", b"movi" + block + chunk(b"01wb", tone[:1920]) + block * 2)
        self.assertEqual(result, chunk(b"RIFF", b"AVI " + chunk(b"strh", fields) + expected))
        for bad in (data[:-1], data.replace(b"auds", b"xxxx"), data.replace(b"00db", b"01wb"),
                    data.replace(b"01wb", b"00db"), data.replace(b"movi", b"xxxx")):
            with self.assertRaises(RuntimeError):
                short_movie_audio(bad)

    def test_tonabfragen_und_ende(self):
        videos = [[3, 1, 5, 1], [3, 1, 8, 1], [2, 0, 4, 0]]
        summary = dict(versuche=3, videos=3, bilder=8, abfragen=17, ende=2)
        tone = [[0, 1], [6, 1], [4, 0]]
        bink.verify_audio(tone, videos, summary, enabled=True)
        self.assertEqual((summary["tonabfragen"], summary["tonenden"]), (12, 2))
        counts = self.zaehler((3, 0, 0, 0, 0), (11, 0, 0), 3,
                              (0, 59, 17, 12, 2, 0, 17, 15, 2, 0, 0, 0, 0, 0, 0, 8, 8, 8))
        counts["ja2_audio_history"] = {"speichern": 3, "lesen": 2}
        counts["ja2_audio_outcome"] = {"aufrufe": 13}
        bink.check_calls(counts, summary)
        for calls_count in (12, 14):
            with self.assertRaises(RuntimeError):
                bink.check_calls(counts | {"ja2_audio_outcome": {"aufrufe": calls_count}}, summary)
        bink.check_calls(counts | {"ja2_audio_outcome": {"aufrufe": 14},
                                   "ja2_audio_history": {"speichern": 3, "lesen": 1}}, summary)
        for row in (None, [], tone[:2], [[5, 1], *tone[1:]], [[1, 0], *tone[1:]],
                    [*tone[:2], [3, 0]], [*tone[:2], [4, 1]], [[0, True], *tone[1:]]):
            with self.assertRaises(RuntimeError):
                bink.verify_audio(row, videos, summary, enabled=True)
        with self.assertRaises(RuntimeError):
            bink.verify_audio(tone, videos, summary)
        for field in ("ton", "vergessen", "tonfehler"):
            name = "ja2_platform_bink_poll"
            old = counts[name]
            with self.assertRaises(RuntimeError):
                bink.check_calls(counts | {name: old | {field: old[field] + 1}}, summary)
        for saved, read in ((1, 1), (2, 3), (3, 0), (3, 1)):
            with self.assertRaises(RuntimeError):
                bink.check_calls(counts | {"ja2_audio_history": {"speichern": saved, "lesen": read}}, summary)

    def test_videodecoder(self):
        for v, d, f, e in ((0, 0, 0, 0), (2, 6, 6, 2), (3, 7, 8, 2), (3, 8, 9, 2), (3, 9, 9, 3)):
            summary = dict(videos=v, bilder=d, ende=min(v, 2))
            counts = {}
            for key, fields in {
                "layout": {}, "cadence": {}, "time": dict(zeit=f, dauer=f, bereit=f),
                "step": dict(empfangen=(v + d) + f + 2 * e, lesen=v + d, senden=f, wandeln=f,
                             dateiende=e, leeren=e, ende=e),
            }.items():
                name = "ja2_audio_movie_" + key
                row = dict.fromkeys(calls.ACTION_FIELDS.get(name, ()), 0)
                row.update(fields)
                counts[name] = dict(row, aufrufe=sum(row.values()) if fields else v, status_abweichend=0)
            bink.check_decoder(counts, summary)
            if v:
                key = "ja2_audio_movie_step"
                updated = counts[key].copy()
                for field in ("empfangen", "lesen", "ueberspringen"):
                    updated[field] += v
                updated["aufrufe"] += 3 * v
                bink.check_decoder(counts | {key: updated}, summary | {"tonabfragen": 17})
                with self.assertRaises(RuntimeError):
                    bink.check_decoder(counts, summary | {"tonabfragen": 17})
            calls.check_audio_rows(counts, None)
            for name, row in counts.items():
                with self.assertRaises(RuntimeError):
                    bink.check_decoder({k: r for k, r in counts.items() if k != name}, summary)
                for field in row:
                    with self.subTest(videos=v, bilder=d, name=name, field=field), self.assertRaises(RuntimeError):
                        bink.check_decoder(counts | {name: row | {field: row[field] + 1}}, summary)

    def test_bildaufrufe(self):
        name = "ja2_blt_surface_movie"
        for anzahl in (0, 6, 8):
            zeile = dict(aufrufe=anzahl, status_abweichend=0)
            zustand = dict(bilder=anzahl)
            bink.check_blits({name: zeile}, zustand)
            for falsch in (None, {}, dict(zeile, aufrufe=anzahl + 1), dict(zeile, status_abweichend=1),
                           dict(zeile, aufrufe=float(anzahl))):
                with self.subTest(anzahl=anzahl, zeile=falsch), self.assertRaises(RuntimeError):
                    bink.check_blits({name: falsch}, zustand)

    def test_ohne_bink_start(self):
        for folgen in (1, 2):
            for versuche in (0, folgen, folgen + 1):
                with self.subTest(folgen=folgen, versuche=versuche):
                    spieler = [[3, 1, 1, 0, 0, 0, 4]] * versuche
                    bericht = bink.verify([], spieler, dict(
                        folgen=folgen, videos=versuche, abfragen=4 * versuche))
                    self.assertEqual(bericht, dict(versuche=versuche, videos=0,
                                                  bilder=0, abfragen=0, ende=0))
                    bink.check_calls(self.zaehler(
                        (versuche, 0, 0, 0, 0), (0, 0, 0), 0, (0,) * 18), bericht)

    @staticmethod
    def zaehler(plaetze, lesen, starts, ablauf):
        def zeile(namen, werte):
            return dict(zip(namen.split(), werte), aufrufe=sum(werte), status_abweichend=0)

        return {
            "ja2_platform_bink_slot": zeile("platz0 platz1 platz2 platz3 voll", plaetze),
            "ja2_platform_bink_read": zeile("bereit fehler stillstand", lesen),
            "ja2_platform_bink_start": dict(aufrufe=starts, status_abweichend=0),
            "ja2_platform_bink_poll": zeile(
                "beginn leer aktiv ton vergessen tonfehler uhr warten schliessen stopp "
                "zurueck rueckfehler reset lesen_schleife start bild fortschritt lesen", ablauf),
        }

    def test_natuerliches_ende_und_escape(self):
        videos = [[3, 1, 5, 1], [3, 1, 8, 1], [2, 0, 4, 0]]
        spieler = [[3, 2, 1, 0, 0, 0, 5], [3, 2, 0, 0, 0, 0, 1], [1, 9],
                   [3, 2, 1, 0, 0, 0, 8], [3, 2, 0, 0, 0, 0, 1],
                   [3, 2, 1, 0, 0, 0, 4]]
        for folgen, anzahl, wahr, bilder, leer, warten, bereit in (
            (1, 2, 13, 6, 47, 11, 8), (2, 3, 17, 8, 59, 15, 11)
        ):
            with self.subTest(folgen=folgen):
                zustand = dict(folgen=folgen, videos=anzahl, abfragen=wahr)
                zeilen = spieler[:5] if folgen == 1 else spieler
                bericht = bink.verify(videos[:anzahl], zeilen, zustand, mod=True)
                self.assertEqual(bericht, dict(versuche=anzahl, videos=anzahl,
                                              bilder=bilder, abfragen=wahr, ende=2))
                counts = self.zaehler(
                    (anzahl, 0, 0, 0, 0), (bereit, 0, 0), anzahl,
                    (0, leer, wahr, 0, 0, 0, wahr, warten, 2, 0, 0, 0, 0, 0,
                     0, bilder, bilder, bilder))
                bink.check_calls(counts, bericht)
                ablauf = counts["ja2_platform_bink_poll"]
                ablauf["lesen"] -= 1
                ablauf["bild"] += 1
                with self.assertRaises(RuntimeError):
                    bink.check_calls(counts, bericht)
                ablauf["lesen"] += 1
                ablauf["bild"] -= 1
                del ablauf["ton"]
                with self.assertRaises(RuntimeError):
                    bink.check_calls(counts, bericht)

        vertauscht = [spieler[i] for i in (3, 4, 2, 0, 1, 5)]
        with self.assertRaises(RuntimeError):
            bink.verify(videos, vertauscht, zustand, mod=True)
        with self.assertRaises(RuntimeError):
            bink.verify(videos, spieler[:-1], zustand, mod=True)
        with self.assertRaises(RuntimeError):
            bink.verify(videos, spieler, dict(zustand, abfragen=16), mod=True)
        for schlecht in ([0, 0, 4, 0], [2, 0, 4, 1], [2, 0, 2**32, 0]):
            with self.subTest(zeile=schlecht), self.assertRaises(RuntimeError):
                bink.verify(videos[:2] + [schlecht], spieler, zustand, mod=True)


class TestSmkPlay(unittest.TestCase):
    def test_smk_ereignisse(self):
        zusatz = [3, 1, 0, 0, 0, 0, 1]
        faelle = (
            ("Intro aus", 2, [], [], False, False, 0, 0, 0),
            ("Escape", 1, [3], [[3, 3, 2, 0, 0, 1, 1]], False, False, 2, 0, 0),
            ("Natürliches Ende", 2, [486, 121, 4],
             [[487, 486, 486, 1, 1, 1, 1], [122, 121, 109, 1, 1, 1, 1], [4, 4, 186, 0, 1, 1, 1]],
             True, True, 781, 3, 2),
        )
        for name, n, polls, rows, sound, natural, w, s, e in faelle:
            with self.subTest(fall=name):
                player = [[3, 1, 1, 0, 0, 0, p] for p in polls]
                if natural:
                    player.insert(1, zusatz)
                    player.insert(3, zusatz)
                state = dict(folgen=n, videos=len(polls), abfragen=sum(polls))

                def pruefen(r=rows, spieler=player, zustand=state):
                    return smkplay.verify(r, spieler, zustand, sound=sound, natural=natural)

                self.assertEqual(pruefen(), dict(
                    folgen=n, videos=len(polls), abfragen=sum(polls) + e,
                    weiter=w, stopps=s, ende=e,
                ))

                for i, zeile in enumerate(rows):
                    for fehler in (rows[:i] + rows[i+1:], rows + [zeile]):
                        with self.assertRaises(RuntimeError):
                            pruefen(r=fehler)
                    for j, wert in enumerate(zeile):
                        falsch = (486, 110, 187)[i] if j == 2 else wert + 1
                        if j == 2 and falsch == wert:
                            falsch += 1
                        for neu in (falsch, bool(wert), -1, 2**32):
                            with self.subTest(video=i, feld=j, wert=neu):
                                kaputt = [z[:] for z in rows]
                                kaputt[i][j] = neu
                                with self.assertRaises(RuntimeError):
                                    pruefen(r=kaputt)

                for i, zeile in enumerate(player):
                    for fehler in (player[:i] + player[i+1:], player + [zeile]):
                        with self.assertRaises(RuntimeError):
                            pruefen(spieler=fehler)
                with self.assertRaises(RuntimeError):
                    pruefen(zustand=dict(state, abfragen=sum(polls) + 1))

                if len(polls) > 1:
                    verschoben = [z[:] for z in player]
                    verschoben[0][-1] -= 1
                    verschoben[-1][-1] += 1
                    with self.assertRaises(RuntimeError):
                        pruefen(spieler=verschoben)

    def test_smk_aufrufzaehler(self):
        for n, filme in (
            (2, ()),
            (1, ((3, 2, False, False),)),
            (2, ((486, 486, True, True), (121, 109, True, True), (4, 186, True, False))),
        ):
            counts = {
                f"ja2_platform_smk_{kurz}": dict.fromkeys(
                    (*calls.ACTION_FIELDS[f"ja2_platform_smk_{kurz}"],
                     "aufrufe", "status_abweichend"), 0,
                )
                for kurz in ("open", "slots", "close", "frame")
            }

            def buchen(kurz, *aktionen):
                zeile = counts[f"ja2_platform_smk_{kurz}"]
                for aktion in aktionen:
                    zeile[aktion] += 1
                    zeile["aufrufe"] += 1

            for _ in range(n):
                if filme:
                    buchen("slots", *["zuruecksetzen"] * 4, "ende")
                buchen("slots", *["freigeben"] * 4, "ende")
                buchen("close", *["ende"] * 4)
            for bilder, weiter, ton, ende in filme:
                buchen("open", *(
                    "platz lesen oeffnen zeit dekodieren aktivieren erstes uhr ton erfolg ende"
                ).split())
                buchen("close", *("pruefen", "leeren") * 7, "decoder", "ende")
                if ton:
                    buchen("close", "anhalten")
                for nachlauf in [False] * bilder + [True] * ende:
                    buchen("slots", *["pruefen"] * 4, "fortschritt",
                           "schliessen" if nachlauf else "bild", "ende")
                    buchen("frame", "uhr", "ende")
                    if nachlauf:
                        buchen("close", "ende")
                buchen("frame", *["weiter"] * weiter)

            summary = dict(
                folgen=n, videos=len(filme),
                abfragen=sum(b + e for b, _, _, e in filme),
                weiter=sum(w for _, w, _, _ in filme),
                stopps=sum(s for _, _, s, _ in filme),
                ende=sum(e for _, _, _, e in filme),
            )
            smkplay.check_calls(counts, summary)
            for name, zeile in counts.items():
                with self.assertRaises(RuntimeError):
                    smkplay.check_calls({k: v for k, v in counts.items() if k != name}, summary)
                for feld, wert in zeile.items():
                    for neu in (wert + 1, bool(wert)):
                        with self.subTest(folgen=n, videos=len(filme), zeile=name, feld=feld, wert=neu):
                            kaputt = dict(counts)
                            kaputt[name] = dict(zeile, **{feld: neu})
                            with self.assertRaises(RuntimeError):
                                smkplay.check_calls(kaputt, summary)


class TestSmkAudio(unittest.TestCase):
    def test_smk_profile(self):
        for ton in (True, False):
            spur = dict(nummer=0, gestartet=int(ton), kanaele=2, tiefe=16, rate=44100)
            a = dict(maske=1, bilder=486, zugriffe=456, spuren=[dict(spur, pcm=2857328)])
            b = dict(maske=1, bilder=187, zugriffe=172, spuren=[dict(spur, pcm=2198828)])
            smkaudio.check_profile([a], cold=True, sound=ton)
            smkaudio.check_profile([a, b], cold=False, sound=ton)
            logo = dict(maske=1, bilder=109, zugriffe=94, spuren=[dict(spur, pcm=1281548)])
            smkaudio.check_profile([a, logo], cold=True, sound=ton, natural=True)
            smkaudio.check_profile([a, logo, b], cold=False, sound=ton, natural=True)
            with self.assertRaises(RuntimeError):
                smkaudio.check_profile([a, b, logo], cold=False, sound=ton, natural=True)
            for pair in ([a], [b, a], [a, b, b], [a, dict(b, spuren=[])],
                         [a, dict(b, spuren=[dict(b["spuren"][0], gestartet=int(not ton))])],
                         [a, dict(b, zugriffe=171)], [dict(a, bilder=485), b]):
                with self.assertRaises(RuntimeError):
                    smkaudio.check_profile(pair, cold=False, sound=ton)

    def test_smkaudio_gueltige_videos_und_zaehler(self):
        import io
        import wave

        def spur(nummer, gestartet, kanaele, breite, rate):
            puffer = io.BytesIO()
            with wave.open(puffer, "wb") as ausgabe:
                ausgabe.setparams((kanaele, breite, rate, 0, "NONE", ""))
                ausgabe.writeframes(bytes(2 * kanaele * breite))
            wav = puffer.getvalue()
            return bytes((nummer, gestartet)) + len(wav).to_bytes(4, "little") + wav

        def lesen(paket):
            quelle = io.BytesIO(paket)
            video = smkaudio.read(quelle.read)
            self.assertEqual(quelle.tell(), len(paket))
            return video

        leer = lesen(bytes(10))
        self.assertEqual(leer, dict(maske=0, bilder=0, zugriffe=0, spuren=[]))
        video = lesen(
            bytes.fromhex("29 02000000 04000000 02")
            + spur(0, 1, 1, 1, 8000)
            + spur(5, 0, 2, 2, 22050)
        )
        self.assertEqual(video, dict(maske=41, bilder=2, zugriffe=4, spuren=[
            dict(nummer=0, gestartet=1, kanaele=1, tiefe=8, rate=8000, pcm=2),
            dict(nummer=5, gestartet=0, kanaele=2, tiefe=16, rate=22050, pcm=8),
        ]))
        smkaudio.check_calls({
            "ja2_platform_smk_wav": dict(aufrufe=2, status_abweichend=0),
            "ja2_platform_smk_audio": dict(
                beginn=0, info=2, aktivieren=1, reservieren=3, erstes=1,
                weiter=2, groesse=6, lesen=4, fehler=0, abschluss=7, leeren=5,
                schreiben=2, start=0, pruefen=14, spielen=2, ende=4,
                aufrufe=53, status_abweichend=0,
            ),
        }, [leer, video])

    def test_smkaudio_verwirft_fehlerhafte_pakete_und_zaehler(self):
        import io

        def paket(maske=1, bilder=1, zugriffe=1, play=1):
            return struct.pack("<BIIB", maske, bilder, zugriffe, play)

        def spur(wav, nummer=0, gestartet=1):
            return struct.pack("<BBI", nummer, gestartet, len(wav)) + wav

        def lesen(daten):
            quelle = io.BytesIO(daten)

            def take(n):
                stueck = quelle.read(n)
                if len(stueck) != n:
                    raise RuntimeError("Paket unvollständig")
                return stueck

            return smkaudio.read(take)

        wav = bytes.fromhex(
            "52494646 26000000 57415645 666d7420 10000000"
            "0100 0100 401f0000 803e0000 0200 1000"
            "64617461 02000000 0000"
        )
        gueltig = paket() + spur(wav)
        for n in range(len(gueltig)):
            with self.subTest(verlust_bei=n), self.assertRaises(RuntimeError):
                lesen(gueltig[:n])

        for fall, daten in {
            "Maskenbit 7": paket(maske=128),
            "Nullmaske mit Frames": paket(0, 1, 0, 0),
            "Nullmaske mit Zugriff": paket(0, 0, 1, 0),
            "zu viele Play-Aufrufe": paket(play=2),
            "zu wenige Zugriffe": paket(zugriffe=0),
            "zu viele Zugriffe": paket(zugriffe=2),
            "Zugriff ohne Play": paket(play=0),
            "Spur unmaskiert": paket() + spur(wav, nummer=1),
            "Spur außerhalb des Bereichs": paket() + spur(wav, nummer=7),
            "Spuren vertauscht": paket(5, 1, 2, 2) + spur(wav, 2) + spur(wav, 0),
            "Spur doppelt": paket(5, 1, 2, 2) + spur(wav, 0) * 2,
            "kein Bool-Byte": paket() + spur(wav, gestartet=2),
            "WAV zu groß": paket() + struct.pack("<BBI", 0, 1, 16 * 1024**2 + 1),
        }.items():
            with self.subTest(fall=fall), self.assertRaises(RuntimeError):
                lesen(daten)

        for fall, offset, ersatz in (
            ("RIFF-Kennung", 0, b"RIFX"),
            ("RIFF-Länge", 4, b"\x25"),
            ("WAVE-Kennung", 8, b"AVI "),
            ("kein PCM", 20, b"\x03"),
            ("Kanalzahl", 22, b"\x03"),
            ("Rate null", 24, bytes(4)),
            ("Byterate", 28, b"\x81"),
            ("Blockausrichtung", 32, b"\x01"),
            ("Bittiefe", 34, b"\x18"),
            ("Datenchunk fehlt", 36, b"JUNK"),
            ("PCM-Länge nicht blockgenau", 40, b"\x01"),
            ("Datenchunk zu lang", 40, b"\x04"),
        ):
            with self.subTest(fall=fall), self.assertRaises(RuntimeError):
                lesen(paket() + spur(wav[:offset] + ersatz + wav[offset + len(ersatz):]))

        name_wav = "ja2_platform_smk_wav"
        name_audio = "ja2_platform_smk_audio"
        null = {
            name_wav: dict(aufrufe=0, status_abweichend=0),
            name_audio: dict.fromkeys(
                (*calls.ACTION_FIELDS[name_audio], "aufrufe", "status_abweichend"), 0
            ),
        }
        smkaudio.check_calls(null, [])
        for name, feld, wert in (
            (name_wav, "aufrufe", 1),
            (name_wav, "status_abweichend", False),
            (name_audio, "aufrufe", 1),
            (name_audio, "lesen", 1),
            (name_audio, "info", 0.0),
            (name_audio, "ende", None),
            (name_audio, "unerwartet", 0),
        ):
            zaehler = {schluessel: felder.copy() for schluessel, felder in null.items()}
            if wert is None:
                del zaehler[name][feld]
            else:
                zaehler[name][feld] = wert
            with self.subTest(aufruf=name, feld=feld), self.assertRaises(RuntimeError):
                smkaudio.check_calls(zaehler, [])
        with self.assertRaises(RuntimeError):
            smkaudio.check_calls({name_audio: null[name_audio]}, [])
        with self.assertRaises(RuntimeError):
            smkaudio.check_calls(null, [lesen(bytes(10))])


class TestSplash(unittest.TestCase):
    PITCH = 2568
    HEIGHT = 720
    SIZE = PITCH * HEIGHT

    @classmethod
    def setUpClass(cls):
        cls.black = bytes(cls.SIZE)
        cls.logo = b"\x01\x00" + bytes(cls.SIZE - 2)

    def stream(self, *packets, tail=b""):
        parts = [b"\x03"]
        for tag, frame in packets:
            parts.extend((bytes([tag]), self.PITCH.to_bytes(4, "little"), frame))
        return b"".join([*parts, tail])

    def capture(self, enabled, *, tail=b""):
        return self.stream((4, self.black), *([(5, self.logo)] * (1 if enabled else 2)),
                           tail=tail)

    def test_pcm_spur_geteilte_groessengrenze(self):
        self.assertEqual(loading.LIMIT, 48 * 1024**2)
        prefix = self.capture(True)
        with patch.object(splash, "TRACE_LIMIT", len(prefix) - 1), self.assertRaises(RuntimeError):
            splash.verify(prefix, enabled=True)
        with patch.object(splash, "TRACE_LIMIT", len(prefix)):
            self.assertEqual(splash.verify(prefix, enabled=True)[1], len(prefix))

    def test_smk_decoderausgabe(self):
        def wav(started=1):
            audio = struct.pack("<4sI8sIHHIIHH4sI", b"RIFF", 40, b"WAVEfmt ", 16, 1, 2,
                                48000, 192000, 4, 16, b"data", 4) + bytes(4)
            return (struct.pack("<BBIIB", 6, 1, 1, 1, 1) +
                    struct.pack("<BBI", 0, started, len(audio)) + audio)

        prefix = self.capture(True)
        block = struct.pack("<BBBIIff", 9, 0, 0, 1, 8, 0.25, -0.5)
        image = struct.pack("<BBHHI", 7, 0, 640, 480, self.PITCH) + self.logo
        data = prefix + wav() + block + image
        result = loading.verify(data, intro=True, cold=True)
        self.assertEqual(result["smk_pcm"], [dict(film=0, spur=0, abrufe=1, paare=1, bytes=8)])
        silent = loading.verify(prefix + wav(0) + image, intro=True, cold=True)
        self.assertEqual(silent["smk_pcm"], [])
        for bad in (wav() + image, wav(0) + block + image, wav() + block * 2 + image,
                    wav() + image + block, wav() + block[:-1], block + wav() + image):
            with self.assertRaises(RuntimeError):
                loading.verify(prefix + bad, intro=True, cold=True)
        for pos in (1, 2, 3, 7, 8):
            bad = bytearray(block)
            bad[pos] ^= 1
            with self.assertRaises(RuntimeError):
                loading.verify(prefix + wav() + bad + image, intro=True, cold=True)
        with self.assertRaisesRegex(RuntimeError, "Tonspuren"):
            other = block[:-1] + bytes([block[-1] ^ 1])
            loading.verify(prefix + wav() + other + image, prior=data, intro=True, cold=True)

    def test_smk_bildpakete(self):
        def packet(index=0, width=640, height=480, pitch=2568):
            return struct.pack("<BBHHI", 7, index, width, height, pitch) + self.logo

        ton = b"\x06" + bytes(10)
        anfang = self.capture(True)
        prefix = anfang + ton
        voll = prefix + packet()
        for kalt, ende, n in ((True, False, 1), (False, False, 2), (True, True, 2), (False, True, 3)):
            masse = [(620, 336) if ende and i == 1 else (640, 480) for i in range(n)]
            daten = anfang + ton * n + b"".join(packet(i, *m) for i, m in enumerate(masse))
            result = loading.verify(daten, prior=daten, intro=True, cold=kalt, natural=ende)
            self.assertEqual(result["smk_bilder"],
                             [dict(breite=w, hoehe=h, bytes=self.SIZE, padding=5760) for w, h in masse])
        with self.assertRaises(RuntimeError):
            loading.verify(anfang + ton * 2 + packet() + packet(1), intro=True, cold=True, natural=True)
        for fehler in (prefix, voll[:-1], voll + packet(1), anfang + packet() + ton,
                       prefix + packet(1), prefix + packet(width=961), prefix + packet(height=601),
                       prefix + packet(width=0), prefix + packet(height=0), prefix + packet(pitch=2560)):
            with self.assertRaises(RuntimeError):
                loading.verify(fehler, intro=True, cold=True)
        for i in (0, 120 * self.PITCH + 640, self.SIZE - 1):
            falsch = bytearray(voll)
            falsch[len(prefix) + 10 + i] ^= 1
            with self.assertRaisesRegex(RuntimeError, "Bildbytes"):
                loading.verify(bytes(falsch), prior=voll, intro=True, cold=True)

    def test_smk_bildaufrufe(self):
        name = "ja2_blt_surface_smk"
        for polls, ende in ((0, 0), (12, 0), (120, 2)):
            zustand = dict(abfragen=polls, ende=ende)
            zeile = dict(aufrufe=polls - ende, status_abweichend=0)
            smkplay.check_blits({name: zeile}, zustand)
            for counts in ({}, {name: dict(zeile, aufrufe=polls - ende + 1)},
                           {name: dict(zeile, status_abweichend=1)},
                           {name: dict(zeile, status_abweichend=False)}):
                with self.assertRaises(RuntimeError):
                    smkplay.check_blits(counts, zustand)

    def test_en_profile(self):
        for enabled, logos in ((True, 1), (False, 2)):
            with self.subTest(enabled=enabled):
                prefix = self.capture(enabled)
                data = prefix + b"\x07Rest"
                for prior in (None, prefix, prefix + b"\x08Anderer Rest"):
                    summary, offset = splash.verify(data, prior, enabled=enabled)
                    self.assertEqual(offset, 1 + (logos + 1) * (5 + self.SIZE))
                    self.assertEqual(data[offset:], b"\x07Rest")
                    self.assertEqual(summary, dict(logos=logos, bytes=(logos + 1) * self.SIZE,
                                                   padding=(logos + 1) * self.HEIGHT * 8))
                self.assertEqual(splash.verify(prefix, enabled=enabled)[1], len(prefix))

    def test_folge_und_laenge(self):
        with self.assertRaisesRegex(RuntimeError, "Paketfolge"):
            splash.verify(self.stream((5, self.logo), (4, self.black)), enabled=True)
        for tag in (4, 5):
            with self.subTest(tag=tag), self.assertRaisesRegex(RuntimeError, "Zusätzliches"):
                splash.verify(self.capture(True, tail=bytes([tag])), enabled=True)
        with self.assertRaisesRegex(RuntimeError, "zu kurz"):
            splash.verify(self.capture(True), enabled=False)
        with self.assertRaisesRegex(RuntimeError, "Framebuffer zu kurz"):
            splash.verify(self.capture(True)[:-1], enabled=True)

    def test_falsche_kopfdaten(self):
        data = self.capture(True)
        for pos in (0, 1, 2, 5, 6 + self.SIZE, 7 + self.SIZE):
            with self.subTest(pos=pos), self.assertRaises(RuntimeError):
                splash.verify(data[:pos] + b"\x7f" + data[pos + 1:], enabled=True)

    def test_ungleichheit(self):
        other = b"\x02" + self.logo[1:]
        data = self.stream((4, self.black), (5, self.logo), (5, other))
        with self.assertRaisesRegex(RuntimeError, "Logobilder ungleich"):
            splash.verify(data, enabled=False)
        data = self.capture(True)
        prior = self.stream((4, self.black), (5, other))
        with self.assertRaisesRegex(RuntimeError, "Vergleich"):
            splash.verify(data, prior, enabled=True)
        with self.assertRaisesRegex(RuntimeError, "Vergleich"):
            splash.verify(data, data[:-1], enabled=True)

    def test_flaechen(self):
        solid = (b"\x01\x00" * 1280 + bytes(8)) * self.HEIGHT
        for name, logo in (("null", self.black), ("gleichförmig", solid)):
            with self.subTest(name=name), self.assertRaisesRegex(RuntimeError, "Logo ohne"):
                splash.verify(self.stream((4, self.black), (5, logo)), enabled=True)
        with self.assertRaisesRegex(RuntimeError, "Startfläche"):
            splash.verify(self.stream((4, self.logo), (5, self.logo)), enabled=True)
        with self.assertRaisesRegex(RuntimeError, "Padding"):
            splash.verify(self.stream((4, self.black), (5, self.logo[:-1] + b"\x01")),
                          enabled=True)

    def test_aufrufe(self):
        for enabled in (True, False):
            with self.subTest(enabled=enabled):
                summary, _ = splash.verify(self.capture(enabled), enabled=enabled)
                n = summary["logos"]
                counts = {
                    name: dict.fromkeys(calls.ACTION_FIELDS[name], 0)
                    for name in ("ja2_platform_splash", "ja2_platform_logo")
                }
                counts["ja2_platform_splash"].update(
                    leeren=1, anzeigen=1, ende=1, status_abweichend=0, aufrufe=3)
                logo = counts["ja2_platform_logo"]
                logo.update(primaer=n, zeichnen=n, ende=n, status_abweichend=0, aufrufe=3 * n)
                splash.check_calls(counts, summary)
                for field, value in (("status_abweichend", 1), ("status_abweichend", False),
                                     ("aufrufe", float(3 * n))):
                    old = logo[field]
                    logo[field] = value
                    with self.subTest(field=field, value=value):
                        with self.assertRaisesRegex(RuntimeError, field):
                            splash.check_calls(counts, summary)
                    logo[field] = old
                # Gleiche Aufrufsumme, aber falscher Logopfad.
                logo.update(primaer=n - 1, ersatz=1)
                with self.assertRaisesRegex(RuntimeError, "primaer"):
                    splash.check_calls(counts, summary)


class TestIntro(unittest.TestCase):
    def test_smk_filmende(self):
        for cold in (False, True):
            expected, playing = intro._reference(True, cold, True)
            rows = [r + [13 if i in playing else 0] for i, r in enumerate(expected)]
            modes = [2] if cold else [2, 0]
            events = [dict(name="intro", screen=23, slot=mode) for mode in modes]
            state = intro.verify(rows, events, enabled=True, cold=cold, natural=True)
            self.assertEqual([r[12] for r in rows if r[0:2] == [4, 23]], [9, 10] + ([] if cold else [0]))
            with self.assertRaises(RuntimeError):
                intro.verify(rows, events, enabled=True, cold=cold)
            start = [[1, 1, 0, 0, 0, 0, 1], [1, 2, 0, 1280, 720, 0, 1]]
            play = [[2, 2, 0, 320, 120, 24, 1], [2, 1, 1, 320, 120, 1, 1]]
            ende = [[3, 1, 0, 0, 0, 0, 1], [4, 1, 1, 0, 0, 0, 1]]
            stop = [[5, 1, 0, 0, 0, 0, 1], [5, 2, 0, 0, 0, 0, 1]]
            poll = [[3, 1, 1, 0, 0, 0, 14]]
            spur = start + play + poll + ende + play + [[3, 1, 1, 0, 0, 0, 13]] + ende + stop
            if not cold:
                spur += start + play + poll + ende[1:] + stop
            result = player.verify(spur, rows, state, natural=True)
            self.assertEqual(result["abfragen"], 27 if cold else 41)
            for i in [5, 6, 9, 10]:
                with self.assertRaises(RuntimeError):
                    player.verify(spur[:i] + spur[i + 1:], rows, state, natural=True)

    def test_start_sequence(self):
        for cold in (False, True):
            for enabled in (False, True):
                expected, playing = intro._reference(enabled, cold)
                rows = [r + [11 if i in playing else 0] for i, r in enumerate(expected)]
                modes = [2] if cold else [2, 0]
                events = [dict(name="intro", screen=23, slot=mode) for mode in modes] if enabled else []
                def verify():
                    return intro.verify(rows, events, enabled=enabled, cold=cold)
                n = len(modes)
                self.assertEqual(verify(), dict(aktiv=int(enabled), folgen=n,
                                                wiederholungen=11 * n if enabled else 0,
                                                bilder=(13 if enabled else 1) * n,
                                                lua=(3 if enabled else 4) * n))
                self.assertEqual([r[2] for r in rows if r[0] == 5],
                                 ([2, 1, 0] if enabled else [2, 0, 1, 0]) * n)
                for row in rows:
                    for col in range(len(row)):
                        original = row[col]
                        row[col] = -2
                        with self.assertRaises(RuntimeError):
                            verify()
                        row[col] = original
                rows[0][-1] = 4
                with self.assertRaises(RuntimeError):
                    verify()
                rows[0][-1] = 0
                events.append(dict(name="intro", screen=4, slot=0))
                with self.assertRaises(RuntimeError):
                    verify()
                events.pop()
                rows.pop()
                with self.assertRaises(RuntimeError):
                    verify()

    def test_player_spur(self):
        ende = [[5, 1, 0, 0, 0, 0, 1], [5, 2, 0, 0, 0, 0, 1]]
        video = [
            [1, 1, 0, 0, 0, 0, 1], [1, 2, 0, 1280, 720, 0, 1],
            [2, 2, 0, 320, 120, 24, 1], [2, 1, 1, 320, 120, 1, 1],
            [3, 1, 1, 0, 0, 0, 2], [4, 1, 1, 0, 0, 0, 1],
        ]
        start = [[4, 23] + [0] * 11 + [w] for w in (1, 5)]
        zweite = [r[:] for r in video]
        zweite[4][-1] = 6
        for n, aktiv, spur, startspur, abfragen in (
            (1, 0, ende, [], 0),
            (2, 0, ende * 2, [], 0),
            (1, 1, video + ende, start[:1], 2),
            (2, 1, video + ende + zweite + ende,
             [start[0], [4, 22] + [0] * 12, start[1]], 8),
        ):
            with self.subTest(folgen=n, aktiv=aktiv):
                zustand = dict(folgen=n, aktiv=aktiv)
                self.assertEqual(player.verify(spur, startspur, zustand),
                                 dict(folgen=n, videos=n * aktiv, abfragen=abfragen))
                for falsch in (spur[:-1], spur + spur[-1:], spur[1:2] + spur[:1] + spur[2:]):
                    with self.assertRaises(RuntimeError):
                        player.verify(falsch, startspur, zustand)
                for i, zeile in enumerate(spur):
                    for j, wert in enumerate(zeile):
                        for ersatz in (wert + 1, bool(wert)):
                            falsch = [r[:] for r in spur]
                            falsch[i][j] = ersatz
                            with self.subTest(zeile=i, spalte=j, ersatz=ersatz):
                                with self.assertRaises(RuntimeError):
                                    player.verify(falsch, startspur, zustand)
                for feld, wert in zustand.items():
                    with self.assertRaises(RuntimeError):
                        player.verify(spur, startspur, zustand | {feld: bool(wert)})
                if aktiv:
                    for falsch in (startspur[:-1], startspur + start[:1],
                                   [start[0][:-1] + [True]] + startspur[1:]):
                        with self.assertRaises(RuntimeError):
                            player.verify(spur, falsch, zustand)
                if aktiv and n == 2:
                    falsch = [r[:] for r in spur]
                    falsch[4][-1] += 1
                    falsch[12][-1] -= 1
                    with self.assertRaises(RuntimeError):
                        player.verify(falsch, startspur, zustand)
                    with self.assertRaises(RuntimeError):
                        player.verify(spur, startspur[::-1], zustand)

    def test_player_beide_logos(self):
        dienst = [[1, 1, 0, 0, 0, 0, 1], [1, 2, 0, 1280, 720, 0, 1]]
        ende = [[5, 1, 0, 0, 0, 0, 1], [5, 2, 0, 0, 0, 0, 1]]

        def film(wiederholungen, voll):
            return [
                [2, 2, 0, 320, 120, 24, 1], [2, 1, 1, 320, 120, 1, 1],
                [3, 1, 1, 0, 0, 0, wiederholungen],
            ] + ([[3, 1, 0, 0, 0, 0, 1]] if voll else []) + [[4, 1, 1, 0, 0, 0, 1]]

        for n, leer, smk, aktiv in ((1, 4, 13, 2), (2, 7, 18, 4)):
            v = n + 1
            start = [[4, 23] + [0] * 11 + [w] for w in (1, 5, 2)[:v]]
            spur = dienst + film(2, True) + film(5, True) + ende
            if n == 2:
                spur += dienst + film(3, False) + ende
            zustand = dict(folgen=n, aktiv=1)
            summary = player.verify(spur, start, zustand, natural=True)
            self.assertEqual(summary, dict(folgen=n, videos=v, abfragen=7 if n == 1 else 10))
            for fehler in (spur[:5] + spur[6:], spur[:10] + spur[11:],
                           dienst + film(2, True) + film(6, True) + spur[12:]):
                with self.assertRaises(RuntimeError):
                    player.verify(fehler, start, zustand, natural=True)
            counts = {}
            for dienstname, werte in (
                ("service", [0, n, aktiv, aktiv, aktiv]),
                ("state", [leer, smk, 0, 0]),
                ("open", [0, v, v, v, v, v, v, v, 0, 0, v, v, 0, v, 0]),
            ):
                name = "ja2_platform_player_" + dienstname
                zeile = dict(zip(calls.ACTION_FIELDS[name], werte, strict=True))
                counts[name] = dict(zeile, aufrufe=sum(werte), status_abweichend=0)
            player.check_calls(counts, summary, natural=True)
            z = counts["ja2_platform_player_state"]
            z["leer"] += 1
            z["aufrufe"] += 1
            with self.assertRaises(RuntimeError):
                player.check_calls(counts, summary, natural=True)

    def test_player_aufrufe(self):
        for summary, summen in (
            (dict(folgen=1, videos=0, abfragen=0),
             ([0, 1, 1, 1, 1], [2, 0, 0, 0], [0] * 15)),
            (dict(folgen=2, videos=2, abfragen=8),
             ([0, 2, 4, 4, 4], [6, 12, 0, 0],
              [0, 2, 2, 2, 2, 2, 2, 2, 0, 0, 2, 2, 0, 2, 0])),
        ):
            with self.subTest(summary=summary):
                counts = {}
                for dienst, werte in zip(("service", "state", "open"), summen, strict=True):
                    name = "ja2_platform_player_" + dienst
                    zeile = dict(zip(calls.ACTION_FIELDS[name], werte, strict=True))
                    counts[name] = dict(zeile, aufrufe=sum(werte), status_abweichend=0)
                player.check_calls(counts, summary)
                for feld, wert in summary.items():
                    with self.assertRaises(RuntimeError):
                        player.check_calls(counts, summary | {feld: bool(wert)})
                for name, zeile in counts.items():
                    with self.assertRaises(RuntimeError):
                        player.check_calls({k: v for k, v in counts.items() if k != name}, summary)
                    for feld, wert in zeile.items():
                        for ersatz in (wert + 1, bool(wert)):
                            with self.subTest(dienst=name, feld=feld, ersatz=ersatz):
                                falsch = counts | {name: zeile | {feld: ersatz}}
                                with self.assertRaises(RuntimeError):
                                    player.check_calls(falsch, summary)

    def test_intro_dispatch(self):
        for state, totals in [
            (dict(folgen=2, aktiv=1, bilder=88),
             ([0, 1, 1, 1, 1, 1, 1], [0, 2, 88, 88, 88, 88, 2, 88],
              [0, 0, 0, 2, 2, 2, 0, 86, 0, 0, 0, 86, 2, 2, 92], [2, 0, 2, 0, 0])),
            (dict(folgen=1, aktiv=0, bilder=1),
             ([0, 1, 1, 1, 1, 0, 0], [0, 1, 1, 1, 1, 1, 1, 1],
              [0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 1, 1, 0, 0, 2], [0] * 5)),
        ]:
            rows = {}
            for key, values in zip(("boot", "intro_frame", "intro_media", "intro_event"), totals):
                name = "ja2_platform_" + key
                row = dict(zip(calls.ACTION_FIELDS[name], values, strict=True))
                rows[name] = dict(row, aufrufe=sum(values), status_abweichend=0)
            intro.check_calls(rows, state)
            for name, row in rows.items():
                with self.assertRaises(RuntimeError):
                    intro.check_calls({k: v for k, v in rows.items() if k != name}, state)
                for field in row:
                    row[field] += 1
                    with self.assertRaises(RuntimeError):
                        intro.check_calls(rows, state)
                    row[field] -= 1


class TestPlaytestMenu(unittest.TestCase):
    @staticmethod
    def _dienst(name):
        return "ja2_platform_menu_" + name

    def _fall(self, cold, click):
        if cold:
            spur = [18, 3, 8, 1, 1, 5, 0, 1, 1, 17, 1, 0, 0, 0, 0,
                    100, 120, 100, 240, 61]
            frame = [61, 0, 3, 10, 8, 1, 1, 10, 5, 0, 1, 5, 5, 5, 1, 1, 5]
            choice = [9, 6, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0]
        else:
            spur = [16, 2, 8, 1, 1, 4, 0, 1, 1, 21, 1, 0, 0, 0, 1,
                    100, 120, 100, 240, 57]
            frame = [55, 0, 2, 10, 8, 1, 1, 10, 4, 0, 1, 4, 4, 4, 1, 1, 4]
            choice = [8, 5, 0, 1, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0]
        if click:
            key = [2, 0, 0, 0, 0, 0, 0, 0, 2]
            button = [2, 0, 1, 1, 0, 0, 0]
        else:
            key = [3, 0, 0, 1, 0, 0, 0, 0, 2] if cold else [3, 1, 0, 0, 0, 0, 0, 0, 2]
            button = [0, 0, 0, 0, 0, 0, 0]

        zeilen = {
            "frame": (
                "ende warten takt schatten schwarz musik splash cursor eintritt "
                "zeichnen knoepfe tasten auswahl verlassen bereit rueckgabe", frame,
            ),
            "key": ("neu netz laden optionen abspann ende intro ignoriert", key),
            "button": ("still los druck beide einmal zweimal", button),
            "choice": (
                "stopp vertagt neu_plaetze lade_plaetze beitreten neu_reset lade_reset "
                "neu_start netz_start alt einstellungen spielstand optionen abspann ende",
                choice,
            ),
            "style": (
                "ende strategie bewegung gesichter optionen freigabe punkte extern "
                "merkmale eigenschaften praezision sprueche heli moral ruf kreaturen "
                "rebellen erweiterung sicht neustart",
                [19, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1],
            ),
        }
        counts = {
            self._dienst(name): dict(zip(["aufrufe", *felder.split()], werte, strict=True),
                                     status_abweichend=0)
            for name, (felder, werte) in zeilen.items()
        }
        return spur, counts

    def test_beide_ziele_und_kanaele(self):
        for cold in (False, True):
            for click in (False, True):
                with self.subTest(kalt=cold, maus=click):
                    spur, counts = self._fall(cold, click)
                    r = menu.verify(spur, cold=cold, click=click)
                    erwartet = dict(
                        gesamt=18 if cold else 16, warten=3 if cold else 2,
                        schatten=8, schwarz=1, musik=1, offen=5 if cold else 4,
                        eintritt=0, zeichnen=1, zielwechsel=1,
                        bildschirm=17 if cold else 21, entry=1, exit=0,
                        initial=0, wahl=0, speichern=int(not cold), taste_neu_x=100,
                        taste_neu_y=120, taste_laden_x=100, taste_laden_y=240,
                        aktiv=61 if cold else 57, kalt=int(cold), maus=int(click),
                    )
                    self.assertEqual(r, erwartet)
                    menu.check_calls(counts, r)

                    spur[0] += 7
                    spur[1] += 7
                    counts[self._dienst("frame")]["aufrufe"] += 7
                    counts[self._dienst("frame")]["warten"] += 7
                    spaeter = menu.verify(spur, cold=cold, click=click)
                    menu.check_calls(counts, spaeter)
                    for feld in ("gesamt", "warten", "offen"):
                        del erwartet[feld]
                    self.assertEqual(menu.stable(r), erwartet)
                    self.assertEqual(menu.stable(spaeter), erwartet)

    def _widgets(self, cold=False, changed=False):
        x, y, step = (526, 229, 49) if changed else (640, 315, 37)
        frames = 5 if cold else 4
        expected, _ = self._fall(cold, True)
        expected[15:19] = [x, y + 11, x, y + 2 * step + 11]
        record = menu.verify(expected, cold=cold, click=True)
        rows = [[1, 1, 1, 6, 6, frames, 6 * frames, 6 * frames, x, y, step, 0]]
        for i in range(6):
            rows.append([101, x - 50, y + i * step, x + 51, y + i * step + 22, (record["aktiv"] >> i) & 1])
        return rows, record

    def test_widget_observation(self):
        for cold in (False, True):
            for changed in (False, True):
                rows, record = self._widgets(cold, changed)
                self.assertEqual(menu.verify_widgets(rows, record, changed=changed), rows[1:])
                with self.assertRaises(RuntimeError):
                    menu.verify_widgets(rows, record, changed=not changed)
        for i, j in [(0, j) for j in range(12)] + [(1, 0), (3, 1), (6, 2), (1, 3), (3, 4), (5, 5)]:
            with self.subTest(row=i, field=j):
                rows, record = self._widgets()
                rows[i][j] += 2
                with self.assertRaises(RuntimeError):
                    menu.verify_widgets(rows, record, changed=False)

    def test_widget_dispatch(self):
        for cold in (False, True):
            _, record = self._widgets(cold)
            rows = {
                "ja2_platform_menu_toggle": dict(aufrufe=4 if cold else 5, status_abweichend=0,
                                                 anlegen=2, entfernen=2, leer=int(not cold)),
                "ja2_platform_menu_origin": dict(aufrufe=7 if cold else 6, status_abweichend=0),
                "ja2_platform_menu_pictures": dict(aufrufe=1, status_abweichend=0, normal=1, demo=0),
                "ja2_platform_menu_geometry": dict(aufrufe=36 if cold else 30, status_abweichend=0,
                                                   **dict.fromkeys(("neu", "netz", "laden", "optionen",
                                                                   "abspann", "ende"), 6 if cold else 5)),
            }
            menu.check_widgets(rows, record)
            for name, row in rows.items():
                for field in row:
                    with self.subTest(symbol=name, field=field):
                        with self.assertRaises(RuntimeError):
                            menu.check_widgets({**rows, name: {**row, field: row[field] + 1}}, record)

    def test_falsche_spur(self):
        for cold in (False, True):
            for index, wert in (
                (0, 99), (1, -1), (2, 7), (3, 2), (4, True), (5, 1),
                (6, 1), (7, 2), (8, 0), (9, 21 if cold else 17),
                (10, 0), (11, 1), (12, 1), (13, 1), (14, int(cold)),
                (15, 1280), (16, 720), (18, 120),
                (19, 57 if cold else 61), (19, 63 if cold else 59),
            ):
                with self.subTest(kalt=cold, index=index, wert=wert):
                    spur, _ = self._fall(cold, False)
                    spur[index] = wert
                    if index == 5:
                        spur[0] = spur[1] + 11
                    with self.assertRaises(RuntimeError):
                        menu.verify(spur, cold=cold, click=False)

    def test_falsche_taste(self):
        for cold in (False, True):
            for click in (False, True):
                with self.subTest(kalt=cold, maus=click):
                    spur, counts = self._fall(cold, click)
                    tasten = counts[self._dienst("key")]
                    tasten["neu"], tasten["laden"] = (1, 0) if cold else (0, 1)
                    if click:
                        tasten["aufrufe"] += 1
                    r = menu.verify(spur, cold=cold, click=click)
                    with self.assertRaises(RuntimeError):
                        menu.check_calls(counts, r)

    def test_fehlende_mausaktion(self):
        for feld in ("druck", "los"):
            with self.subTest(feld=feld):
                spur, counts = self._fall(True, True)
                knopf = counts[self._dienst("button")]
                knopf["aufrufe"] -= knopf[feld]
                knopf[feld] = 0
                r = menu.verify(spur, cold=True, click=True)
                with self.assertRaises(RuntimeError):
                    menu.check_calls(counts, r)

    def test_fehlerhafte_dienstwerte(self):
        for name, feld, wert in (
            ("frame", "schatten", 7),
            ("frame", "bereit", 0),
            ("frame", "warten", -1),
            ("frame", "aufrufe", 57),
            ("key", "ignoriert", None),
            ("button", "status_abweichend", 1),
            ("button", "status_abweichend", False),
            ("button", "einmal", 1),
            ("choice", "einstellungen", None),
            ("choice", "neu_start", True),
            ("style", "freigabe", 0),
            ("style", "erweiterung", 1),
            ("style", None, None),
        ):
            with self.subTest(dienst=name, feld=feld, wert=wert):
                spur, counts = self._fall(False, False)
                dienst = self._dienst(name)
                if feld is None:
                    del counts[dienst]
                elif wert is None:
                    del counts[dienst][feld]
                else:
                    werte = counts[dienst]
                    if feld not in ("aufrufe", "status_abweichend"):
                        werte["aufrufe"] += wert - werte[feld]
                    werte[feld] = wert
                r = menu.verify(spur, cold=False, click=False)
                with self.assertRaises(RuntimeError):
                    menu.check_calls(counts, r)


class RoutineLogTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(parity, "CACHE", Path(tmp.name)))
        self.enterContext(patch("builtins.print"))

    def execute(self, run):
        self.path = run.path
        run("status", ["true"], separate=True)
        (run.path / "cpp.xml").write_text("<testsuite/>")
        (run.path / "cpp-symbole.log").write_text("ja2_test")
        self.assertTrue((run.path / "status.log").exists())

    def cli(self, *options, execute=None):
        with patch("sys.argv", ["parity.py", "save", *options]), \
                patch.object(parity, "execute", execute or self.execute):
            parity.main()

    def test_focus_discards_only_own_logs(self):
        self.cli("--keep-logs")
        previous = self.path
        self.cli("--save-tests")
        self.assertTrue((previous / "status.log").exists())
        self.assertFalse(list(self.path.glob("*.log")))
        self.assertTrue((self.path / "cpp.xml").exists())
        self.assertEqual(json.loads((self.path / "bericht.json").read_text())["status"], "bestanden")
        markdown = (self.path / "BERICHT.md").read_text()
        self.assertNotIn(".log)", markdown)
        self.assertIn("(bericht.json)", markdown)

    def test_explicit_and_acceptance_runs_keep_logs(self):
        for option in ("--keep-logs", "--sanitizer", "--milestone"):
            with self.subTest(option=option):
                self.cli(option)
                self.assertTrue((self.path / "status.stderr.log").exists())
                self.assertIn("(status.log)", (self.path / "BERICHT.md").read_text())

    def test_failure_keeps_logs(self):
        def fail(run):
            self.execute(run)
            raise RuntimeError("Testfehler")
        with self.assertRaisesRegex(RuntimeError, "Testfehler"):
            self.cli(execute=fail)
        self.assertTrue((self.path / "status.log").exists())

    def test_incomplete_report_keeps_logs(self):
        with patch.object(parity, "report", side_effect=ValueError("Berichtsfehler")):
            with self.assertRaisesRegex(ValueError, "Berichtsfehler"):
                self.cli()
        self.assertTrue((self.path / "status.log").exists())


class CacheTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.example = self.root / "example"
        self.example.mkdir()
        (self.example / "gleich").write_bytes(b"abc\r\n")
        (self.example / "geteilt").write_bytes(b"123")
        self.current = self.root / "source"

    def sync(self, fresh=False):
        return cache.sync_source(self.root, cache.checked_tree(self.example),
                                 lambda new: shutil.copytree(self.example, new), fresh)

    def test_reuse_and_fresh_keep_source(self):
        self.assertEqual(self.sync(), ("erstellt", 0))
        stat = self.current.stat()
        self.assertEqual(self.sync(), ("wiederverwendet", 2))
        self.assertEqual(self.sync(True), ("frisch rekonstruiert und identisch", 2))
        self.assertEqual(stat.st_ino, self.current.stat().st_ino)

    def test_preserve_only_unchanged_files(self):
        (self.example / "entfaellt").touch()
        (self.example / "modus").write_bytes(b"abc")
        self.sync()
        for file in self.current.iterdir():
            os.utime(file, ns=(123456789, 123456789))
        (self.example / "geteilt").write_bytes(b"456")
        (self.example / "entfaellt").unlink()
        (self.example / "modus").chmod(0o755)
        (self.example / "neu").write_bytes(b"\0")
        self.assertEqual(self.sync(), ("aktualisiert", 1))
        self.assertEqual(cache.checked_tree(self.current), cache.checked_tree(self.example))
        preserved = {path.name for path in self.current.iterdir() if path.stat().st_mtime_ns == 123456789}
        self.assertEqual(preserved, {"gleich"})
        self.assertFalse((self.root / "source.previous").exists())

    def test_unknown_tree_is_not_adopted(self):
        self.current.mkdir()
        with self.assertRaisesRegex(RuntimeError, "Unbekannter Quellbaum"):
            self.sync()
        self.assertEqual(list(self.current.iterdir()), [])

    def test_local_edit_blocks_reconstruction(self):
        self.sync()
        file = self.current / "gleich"
        file.write_bytes(b"lokal")
        with self.assertRaisesRegex(RuntimeError, "Lokale Änderungen"):
            self.sync(True)
        self.assertEqual(file.read_bytes(), b"lokal")

    def test_same_bytes_behind_symlink_rejected(self):
        self.sync()
        file = self.current / "geteilt"
        file.unlink()
        file.symlink_to(self.example / "geteilt")
        with self.assertRaisesRegex(RuntimeError, "Unzulässiger Eintrag"):
            self.sync()
        self.assertTrue(file.is_symlink())

    def test_invalid_fresh_tree_does_not_replace_cache(self):
        self.sync()
        expected = cache.checked_tree(self.current)
        with self.assertRaisesRegex(RuntimeError, "Falscher Baum"):
            cache.sync_source(self.root, expected, lambda new: new.mkdir(), True)
        self.assertEqual(cache.checked_tree(self.current), expected)

    def test_publish_failure_restores_old_source(self):
        self.sync()
        expected = cache.checked_tree(self.current)
        (self.example / "neu").touch()
        publish = cache.ENGINE["publish"]

        def fail_new(source, output):
            if source.name == "new":
                raise OSError("Abbruch")
            publish(source, output)

        with patch.dict(cache.ENGINE, publish=fail_new), self.assertRaisesRegex(OSError, "Abbruch"):
            self.sync()
        self.assertEqual(cache.checked_tree(self.current), expected)
        self.assertEqual(self.sync(), ("aktualisiert", 2))

    def test_exclusive_lock(self):
        with cache.locked(self.root):
            with self.assertRaisesRegex(RuntimeError, "anderer Prüflauf"), cache.locked(self.root):
                self.fail("zweiter Lauf gestartet")
        with cache.locked(self.root):
            self.assertTrue((self.root / "lauf.lock").is_file())


class PanelTest(unittest.TestCase):
    _panel = "ja2_platform_panel_paint"
    _bereich = "ja2_platform_progress_range"
    _schatten = "ja2_platform_panel_shades"
    _verboten = ("hell", "dunkel", "mitte", "hintergrund", "titel", "meldung",
                 "wiederherstellen", "rand", "innen", "innenfuellung")
    _fuellung = ("fuellen", "bereich", "warteschlange", "ende", "ausgabe")

    def _zaehler(self, zeichnen=2, hinweise=1, stopps=2):
        return {
            self._panel: dict.fromkeys(self._verboten, 0)
            | dict.fromkeys(self._fuellung, zeichnen)
            | dict(aufrufe=5 * zeichnen + hinweise + stopps,
                   status_abweichend=0, stopp=stopps, hinweis=hinweise),
            self._bereich: {"aufrufe": hinweise + stopps},
            self._schatten: {"aufrufe": 0, "status_abweichend": 0},
        }, {"zeichnen": zeichnen}

    def test_panel_gueltig(self):
        progress.check_panel(*self._zaehler(hinweise=0))
        progress.check_panel(*self._zaehler(0, 0, 0))
        progress.check_panel(*self._zaehler(), hints=1)

    def test_panel_ungueltige_zaehler(self):
        for gruppe, feld, wert in (
            (self._panel, "aufrufe", 14),
            (self._panel, "status_abweichend", 1),
            (self._panel, "hell", False),
            (self._bereich, "aufrufe", 4),
            (self._bereich, "aufrufe", -1),
            (self._schatten, "aufrufe", 1),
            (self._schatten, "status_abweichend", False),
            (self._schatten, "status_abweichend", 1),
        ):
            with self.subTest(gruppe=gruppe, feld=feld, wert=wert):
                zaehler, uebersicht = self._zaehler()
                zaehler[gruppe][feld] = wert
                with self.assertRaises(RuntimeError):
                    progress.check_panel(zaehler, uebersicht)

    def test_panel_fehlende_oder_falsche_felder(self):
        for gruppe, feld in ((self._panel, None), (self._panel, "ausgabe"),
                             (self._bereich, "aufrufe"), (self._schatten, None)):
            with self.subTest(gruppe=gruppe, feld=feld):
                zaehler, uebersicht = self._zaehler()
                if feld is None:
                    del zaehler[gruppe]
                else:
                    del zaehler[gruppe][feld]
                with self.assertRaises(RuntimeError):
                    progress.check_panel(zaehler, uebersicht)
        for uebersicht in ({}, {"zeichnen": True}, {"zeichnen": -1}, {"zeichnen": 2.0}):
            with self.subTest(uebersicht=uebersicht), self.assertRaises(RuntimeError):
                progress.check_panel(self._zaehler()[0], uebersicht)

    def test_panel_falsche_ereignisse_trotz_passender_summe(self):
        for feld in self._verboten + self._fuellung:
            with self.subTest(feld=feld):
                zaehler, uebersicht = self._zaehler()
                zaehler[self._panel][feld] += 1
                zaehler[self._panel]["aufrufe"] += 1
                with self.assertRaises(RuntimeError):
                    progress.check_panel(zaehler, uebersicht)

    def test_panel_falscher_hinweisnachweis(self):
        for nachweis in (0, -1, 2, True, 1.0):
            with self.subTest(nachweis=nachweis), self.assertRaises(RuntimeError):
                progress.check_panel(*self._zaehler(), hints=nachweis)

    def test_xml_hinweisprofil(self):
        schluessel = calls.XML_RECORD
        felder = tuple(calls.XML_FIELDS[schluessel])
        zeile = dict(zip(felder, (16, 16, 28, 15, 1, 1, 1, 0, 0)),
                     status_abweichend=0)
        calls.check_record_rows({schluessel: zeile}, hint_mod=True)
        for feld in (*felder, "status_abweichend"):
            with self.subTest(feld=feld), self.assertRaises(RuntimeError):
                calls.check_record_rows(
                    {schluessel: zeile | {feld: zeile[feld] + 1}}, hint_mod=True)
        with self.assertRaises(RuntimeError):
            calls.check_record_rows({schluessel: zeile}, hint_mod=True, synthetic=True)

    @staticmethod
    def _kopf(flag=1, position=None, wert=None):
        felder = [3, 0, 570, 1280, 2, 14, 134, 0, 1, 2, 16, flag]
        if position is not None:
            felder[position] = wert
        return struct.pack("<BHHHBIBBBIHB", *felder)

    @staticmethod
    def _bilder(aenderung=b"\x01\x02"):
        return bytes(81920) + aenderung + bytes(81920 - len(aenderung))

    def test_laden_hinweise_und_rgb565_pixel(self):
        for aenderung, folgezahl, pixel in ((b"\x01\x02", 0, 1),
                                            (b"\x01\x02\x03", 2, 2)):
            with self.subTest(folgezahl=folgezahl, pixel=pixel):
                daten = (b"\x02" + self._kopf() + self._bilder(aenderung)
                         + self._kopf(0) * folgezahl)
                ergebnis = loading.verify(daten, prior=bytes(bytearray(daten)), hint_mod=True)
                self.assertEqual(ergebnis["hinweise"], 1 + folgezahl)
                self.assertEqual(ergebnis["hinweispixel"], pixel)

    def test_laden_falsche_paketkoepfe(self):
        bilder = self._bilder()
        erstes = b"\x02" + self._kopf() + bilder
        for fall, daten in (
            ("Bildflag im ersten Paket", b"\x02" + self._kopf(0) + bilder),
            ("Bildflag im Folgepaket", erstes + self._kopf(1) + bilder),
            ("Erste Flagposition", b"\x02" + self._kopf(position=7, wert=1) + bilder),
            ("Zweite Flagposition", b"\x02" + self._kopf(position=8, wert=0) + bilder),
            ("Falsches y im ersten Paket", b"\x02" + self._kopf(position=2, wert=571) + bilder),
            ("Falsches y im Folgepaket", erstes + self._kopf(0, 2, 571)),
        ):
            with self.subTest(fall=fall), self.assertRaises(RuntimeError):
                loading.verify(daten, hint_mod=True)

    def test_laden_fehlende_oder_abgeschnittene_daten(self):
        kopf = self._kopf()
        erstes = b"\x02" + kopf + self._bilder()
        for fall, daten in (
            ("Kein Paket", b"\x02"),
            ("Erster Kopf abgeschnitten", b"\x02" + kopf[:-1]),
            ("Vorherbild abgeschnitten", b"\x02" + kopf + bytes(81919)),
            ("Nachherbild abgeschnitten", erstes[:-1]),
            ("Folgekopf abgeschnitten", erstes + self._kopf(0)[:-1]),
            ("Kein Pixel geändert", b"\x02" + kopf + self._bilder(b"")),
            ("Falsche Version", b"\x01" + erstes[1:]),
        ):
            with self.subTest(fall=fall), self.assertRaises(RuntimeError):
                loading.verify(daten, hint_mod=True)

    def test_laden_falscher_modus_oder_abweichender_prior(self):
        anfang = b"\x02" + self._kopf()
        daten = anfang + self._bilder()
        with self.assertRaises(RuntimeError):
            loading.verify(daten)
        with self.assertRaises(RuntimeError):
            loading.verify(daten, prior=anfang + self._bilder(b"\x02\x01"), hint_mod=True)


class ProgressTest(unittest.TestCase):
    @staticmethod
    def wort(wert):
        import struct

        return int.from_bytes(struct.pack(">d", wert), "big")

    def zeilen(self, poll=1):
        einheit = float.fromhex("0x1.47ae14p-7")
        rect = [10, 641, 110, 665]
        ende = self.wort(100 * einheit)
        last = self.wort(0.5)
        return [
            [1] + rect + [0, ende, 0] + [0] * 6 + [1],
            [2] + rect + [0, ende, last, 50, 60, 0x07E0, 2400, 1, poll, 0],
            [3] + rect + [self.wort(20 * einheit), ende, last] + [0] * 7,
        ]

    def test_fuellung_und_previous(self):
        kanonisch, summary = progress.verify(self.zeilen(), None, sector=True)
        self.assertEqual(summary, dict(erzeugt=1, entfernt=1, zeichnen=1,
                                       musik=1, bytes=2400, links=[10]))
        self.assertEqual(kanonisch, self.zeilen(poll=0))
        erneut, andere_summary = progress.verify(self.zeilen(0), kanonisch, sector=True)
        self.assertEqual(erneut, kanonisch)
        self.assertEqual(andere_summary["musik"], 0)

        geaendert = self.zeilen()
        geaendert[1][10] ^= 1
        progress.verify(geaendert, None, sector=True)
        with self.assertRaises(RuntimeError):
            progress.verify(geaendert, kanonisch, sector=True)

    def test_leer_und_remove_ohne_balken(self):
        leer = dict(erzeugt=0, entfernt=0, zeichnen=0, musik=0, bytes=0, links=[])
        self.assertEqual(progress.verify([], [], sector=False), ([], leer))
        remove = [3] + [0] * 14
        self.assertEqual(progress.verify([remove], None, sector=False)[1],
                         dict(leer, entfernt=1))
        with self.assertRaises(RuntimeError):
            progress.verify([], None, sector=True)
        with self.assertRaises(RuntimeError):
            progress.verify(self.zeilen()[:1], None, sector=False)
        with self.assertRaises(RuntimeError):
            progress.verify(self.zeilen()[1:], None, sector=False)

    def test_ersetzen_und_render_ohne_fuellung(self):
        create, render, remove = self.zeilen()
        ersatz = create[:]
        ersatz[1] = 20
        for zeile in (render, remove):
            zeile[1] = 20
            zeile[7] = 0
        render[8:] = [0, 20, 0x07E0, 0, 0, 1, 0]
        zeilen = [create, ersatz, render, remove]
        _, summary = progress.verify(zeilen, None, sector=False)
        self.assertEqual(summary, dict(erzeugt=2, entfernt=1, zeichnen=1,
                                       musik=1, bytes=0, links=[10, 20]))
        with self.assertRaises(RuntimeError):
            progress.verify(zeilen, None, sector=True)

    def test_falsche_werte(self):
        for index, feld, wert in (
            (1, 8, True),
            (1, 8, 50.0),
            (1, 8, -1),
            (1, 8, 2**32),
            (1, 5, float("nan")),
            (1, 5, self.wort(float("nan"))),
            (1, 5, self.wort(-0.0)),
            (1, 6, self.wort(1.0)),
            (1, 6, self.zeilen()[1][6] ^ 1),
            (1, 7, self.wort(0.5) ^ 1),
            (2, 7, self.wort(0.5) ^ 1),
            (0, 3, 1281),
            (0, 3, 9),
            (0, 2, 640),
            (1, 1, 11),
            (1, 9, 61),
            (1, 10, 65536),
            (1, 11, 2399),
            (1, 12, 0),
            (1, 13, 2),
            (2, 14, 1),
        ):
            with self.subTest(index=index, feld=feld, wert=wert):
                zeilen = self.zeilen()
                zeilen[index][feld] = wert
                with self.assertRaises(RuntimeError):
                    progress.verify(zeilen, None, sector=True)

    def test_runden(self):
        import math

        knapp = math.nextafter(0.5, 0.0)
        self.assertEqual([progress._runden(n) for n in (knapp, -knapp, 0.5, -0.5)],
                         [0, 0, 1, -1])

    def test_aufrufzaehler(self):
        import copy

        prefix = "ja2_platform_progress_"
        counts = {
            prefix + name: dict(aufrufe=n, status_abweichend=0)
            for name, n in dict(rect=1, range=2, offset=3, title=0,
                                fill=1, poll=1, delay=1).items()
        }
        counts[prefix + "poll"].update(musik=1, warten=0)
        counts[prefix + "delay"].update(sofort=0, pause=1)
        _, summary = progress.verify(self.zeilen(), None, sector=True)
        progress.check_calls(counts, summary)

        for name in ("rect", "range", "offset", "title", "fill", "poll", "delay"):
            with self.subTest(fehlt=name):
                unvollstaendig = dict(counts)
                del unvollstaendig[prefix + name]
                with self.assertRaises(RuntimeError):
                    progress.check_calls(unvollstaendig, summary)

        for name, feld, wert in (
            ("rect", "aufrufe", 0),
            ("range", "aufrufe", 0),
            ("offset", "aufrufe", 1),
            ("title", "aufrufe", 1),
            ("fill", "aufrufe", 2),
            ("fill", "status_abweichend", 1),
            ("poll", "warten", 1),
            ("delay", "pause", 0),
        ):
            with self.subTest(name=name, feld=feld):
                geaendert = copy.deepcopy(counts)
                geaendert[prefix + name][feld] = wert
                with self.assertRaises(RuntimeError):
                    progress.check_calls(geaendert, summary)


class LoadingRectTest(unittest.TestCase):
    def test_geometrie(self):
        for w, h, bits, mode, left in (
            (16, 9, 0x3FE38E39, 2, 0),     # Gleichheit am Modus-2-Schwellwert
            (53, 32, 0x3FD40000, 1, 43),   # 1192,5 wird zu 1193
            (57, 32, 0x3FE40000, 2, -1),   # -3 / 2 gegen null
            (65533, 7, 0x4612476E, 1, -3369629),  # Separate f32-Produktrundung
            (65535, 1, 0x477FFF00, 1, -23591960),
            (1, 65535, 0x37800080, 1, 640),
        ):
            with self.subTest(w=w, h=h, mode=mode):
                data = struct.pack("<HHIBiiii", w, h, bits, mode, left, 0, 1280 - left, 720)
                self.assertEqual(loading.check_rect(data), (mode, left))

    def test_korruption(self):
        def rect(w=16, h=9, bits=0x3FE38E39, mode=0, right=1280):
            return struct.pack("<HHIBiiii", w, h, bits, mode, 0, 0, right, 720)

        self.assertEqual(loading.check_rect(rect(), expected_mode=0), (0, 0))
        with self.assertRaises(RuntimeError):
            loading.check_rect(rect(mode=1), expected_mode=0)
        for data in (None, rect()[:-1], rect() + b"\0", rect(w=0), rect(h=0),
                     rect(bits=0x7FC00000), rect(mode=3), rect(right=1279)):
            with self.subTest(data=data), self.assertRaises(RuntimeError):
                loading.check_rect(data)

    def test_zaehler(self):
        fields = {
            "render": dict(aufrufe=18, status_abweichend=0, ende=3, datei=3,
                           anlegen=3, reparatur=0, fehlt=0, bild=3, freigabe=3,
                           ausgabe=3),
            "aspect": dict(aufrufe=3, status_abweichend=0),
            "rect": dict(aufrufe=3, status_abweichend=0, voll=2, hoehe=0, breit=1),
        }
        counts = {"ja2_platform_loading_" + k: v for k, v in fields.items()}
        modes = [0, 2, 0]
        loading.check_render(counts, 3, modes)
        loading.check_render({k: dict.fromkeys(v, 0) for k, v in counts.items()},
                             0, [])
        for group, values in counts.items():
            for src, value in values.items():
                if not value:
                    continue
                for dst in values:
                    if src == dst:
                        continue
                    changed = values.copy()
                    changed[src] -= 1
                    changed[dst] += 1
                    with self.subTest(group=group, src=src, dst=dst):
                        with self.assertRaises(RuntimeError):
                            loading.check_render(counts | {group: changed}, 3, modes)


class LoadingTest(unittest.TestCase):
    pixel = b"\x34\x12\x78\x56" * (1280 * 720 // 2)

    def display(self, bild, dateien, pixel=None):
        return (struct.pack("<BBBH", 2, bild, bild, len(dateien))
                + b"".join(struct.pack("<BH", ok, len(p)) + p for ok, p in dateien)
                + struct.pack("<HHIBiiii", 640, 480, 0x3faaaaab, 1, 160, 0, 1120, 720)
                + (self.pixel if pixel is None else pixel))

    def test_loading_exports(self):
        names = parity.PLATFORM_LOADING
        self.assertEqual(backends.adapter_symbols(parity.PROFILES["platform"], "Loading Screen.cpp"), names)
        self.assertEqual({backends.provider(name) for name in names}, {"libja2_platform_ffi.a"})
        self.assertEqual({name: calls.ACTION_FIELDS["ja2_platform_loading_" + name] for name in loading._FELDER},
                         {key: tuple(value.split()) for key, value in loading._FELDER.items()})

    def test_loading_fallback(self):
        entries = [(0, b"bild" + s + fmt) for s in loading._SUFFIX[4:] for fmt in (b".png", b".sti")]
        entries += [(0, b"bild.png"), (1, b"bild.sti")]
        for ident, expected in ((45, "heli"), (44, "nacht"), (43, "tag")):
            data = b"\2" + self.display(ident, entries)
            s = loading.verify(data, sector=True, cold=True)
            self.assertEqual((s["png"], s["sti"], s[expected]), (22, 22, 1))
            for index in (10, -1):
                with self.assertRaises(RuntimeError):
                    other = bytearray(data)
                    other[index] ^= 1
                    loading.verify(bytes(other), data)

    def test_strategie_und_fest(self):
        self.assertEqual(loading.verify(b"\2")["bilder"], 0)
        fest = self.display(35, [(1, b"erfunden.sti")])
        getter = struct.pack("<BhhhB", 1, 9, 1, 0, 35)
        trace = b"\2" + fest + getter
        s = loading.verify(trace, trace, sector=True, fixed=True)
        self.assertEqual((s["abfragen"], s["fest"], s["sichtbar"]), (1, 1, len(self.pixel)))
        self.assertEqual(loading.verify(b"\2" + fest, sector=True, fixed=True, cold=True)["fest"], 1)
        self.assertEqual(loading.verify(b"\2" + self.display(44, [(1, b"fest.sti")]))["fest"], 1)
        for daten, optionen in [(b"", {}), (b"\2", {"sector": True}),
                                (b"\2" + fest, {"sector": True, "fixed": True}),
                                (trace, {"prior": b"\2"})]:
            with self.assertRaises(RuntimeError):
                loading.verify(daten, **optionen)

    def test_extern_und_mutationen(self):
        namen = b"fiktiv_1280x720.png", b"fiktiv_1280x720.sti"
        korrekt = [(0, namen[0]), (1, namen[1]), (1, namen[1])]
        trace = b"\2" + self.display(43, korrekt)
        s = loading.verify(trace, sector=True, cold=True)
        self.assertEqual((s["xml"], s["tag"], s["png"], s["sti"], s["dateien"]), (1, 1, 1, 1, 3))
        for daten in (trace[:-1], trace[:3] + b"\0" + trace[4:],
                      b"\2" + self.display(44, [(1, namen[0]), *korrekt[1:]]),
                      b"\2" + self.display(43, [(0, namen[0]), (1, b"fiktiv.sti")]),
                      b"\2" + self.display(44, [*korrekt[:-1], (1, b"fiktiv\0.sti")]),
                      b"\2" + self.display(44, korrekt, b"\x34\x12" * (1280 * 720))):
            with self.assertRaises(RuntimeError):
                loading.verify(daten)

    def test_kandidaten_und_zaehler(self):
        self.assertEqual(loading._candidate(4, 0), (b"_1280x720\0", 9, 1, 1))
        self.assertEqual(loading._candidate(0, 0), (bytes(10), 0, 1, 1))
        self.assertEqual(loading._candidate(2**32 - 1, 1), (bytes(10), 0, 2, 0))
        self.assertEqual(loading._candidate(4, 42), (bytes(10), 0, 1, 1))
        self.assertEqual(loading._candidate(4, 43), (bytes(10), 0, 2, 0))
        self.assertEqual(loading._candidate(4, 44), (bytes(10), 0, 0, 0))
        s = loading.verify(b"\2" + self.display(35, [(1, b"dummy.sti")]))
        zaehler = {}
        for name, felder in loading._FELDER.items():
            zeile = dict.fromkeys(felder.split(), 0)
            if name == "source":
                zeile["fest"] = 1
            zaehler["ja2_platform_loading_" + name] = dict(
                zeile, aufrufe=sum(zeile.values()), status_abweichend=0
            )
        zaehler.update({
            "ja2_platform_loading_render": dict(aufrufe=6, status_abweichend=0, ende=1, datei=1, anlegen=1,
                                                reparatur=0, fehlt=0, bild=1, freigabe=1, ausgabe=1),
            "ja2_platform_loading_rect": dict(aufrufe=1, status_abweichend=0, voll=0, hoehe=1, breit=0),
            "ja2_platform_loading_aspect": dict(aufrufe=1, status_abweichend=0),
        })
        loading.check_calls(zaehler, s)
        zaehler["ja2_platform_loading_source"].update(fest=0, heli=1)
        with self.assertRaises(RuntimeError):
            loading.check_calls(zaehler, s)


class WholeGameTests(unittest.TestCase):
    def test_reference_disables_every_switch_and_ignores_stale_headers(self):
        cpp = cache.engine_options("ALL", "cpp")
        rust = cache.engine_options("ALL", "rust")
        backends.check_pair(cpp, rust, "ALL")
        self.assertEqual(parity.header_symbols(None, cpp), set())
        for switch in cache.SWITCHES:
            option = "P710_RUST_" + switch
            with self.subTest(switch=switch), self.assertRaises(RuntimeError):
                backends.check_pair(cpp | {option: "ON"}, rust, "ALL")
        for left, right in ((rust, cpp), (cpp, rust | {"P710_MULTIPLAYER": "ON"})):
            with self.assertRaises(RuntimeError):
                backends.check_pair(left, right, "ALL")
        with self.assertRaises(RuntimeError):
            cache.engine_options("ALL", "reference")

    def test_reference_does_not_link_rust_archives(self):
        build = Path("rust")
        archives = [build / a for a in sorted(backends.ARCHIVES.values())]
        backends.check_archives(archives, build, True)
        backends.check_archives([], build, False)
        for values in (archives[:-1], [*archives, archives[-1]], [Path("other") / archives[0], *archives[1:]]):
            with self.assertRaises(RuntimeError):
                backends.check_archives(values, build, True)
        with self.assertRaises(RuntimeError):
            backends.check_archives(archives, build, False)

    def test_exports_cannot_replace_linked_callers(self):
        adapters = backends.all_adapters(parity.PROFILES)
        symbols = sorted(backends.complete_exports(set().union(*adapters.values())))
        build = Path("/build")
        paths = {f"/build/{name}.o": name for name in adapters}
        for source, archive in backends.MEMBERS.items():
            del paths[f"/build/{source}.o"]
            paths[f"/build/{archive}({source}.o)"] = source
        data = "".join(f"ld: /build/{backends.provider(symbol)}(part.o): definition of {symbol}\n"
                       for symbol in symbols)
        with self.assertRaises(RuntimeError):
            backends.check_trace(data.encode(), adapters, build, paths)
        for path, source in paths.items():
            data += "".join(f"ld: {path}: reference to {symbol}\n" for symbol in sorted(adapters[source]))
        legacy = "ja2_save_strategic_ai_span_187"
        definition = f"ld: /build/{backends.provider(legacy)}(part.o): definition of {legacy}\n"
        with self.assertRaises(RuntimeError):
            backends.check_trace(data.replace(definition, "").encode(), adapters, build, paths)
        with self.assertRaises(RuntimeError):
            backends.check_trace((data + f"ld: {next(iter(paths))}: reference to {legacy}\n").encode(), adapters, build, paths)
        observed = backends.check_trace(data.encode(), adapters, build, paths)
        self.assertEqual(observed["NativeText.cpp"], sorted(adapters["NativeText.cpp"]))
        for value in (data.replace("NativeText.cpp", "probe.cpp", 1), data.split("\n", 1)[1],
                      data.replace("definition of", "reference to", 1), data + data,
                      data.replace("libp710_native_runtime.a", "test.a", 1),
                      data.replace("libja2_blit_ffi.a", "libja2_clock_ffi.a", 1)):
            with self.assertRaises(RuntimeError):
                backends.check_trace(value.encode(), adapters, build, paths)
        counter = Path("/tmp/rust-calls.o")
        counted = data.replace("reference to ja2_", "reference to __wrap_ja2_")
        counted += "".join(f"ld: {counter}: definition of __wrap_{s}\n" for s in symbols)
        self.assertEqual(backends.check_trace(counted.encode(), adapters, build, paths, counter=counter), observed)
        missing = counted.replace(f"ld: {counter}: definition of __wrap_{legacy}\n", "")
        with self.assertRaises(RuntimeError):
            backends.check_trace(missing.encode(), adapters, build, paths, counter=counter)
        with self.assertRaises(RuntimeError):
            backends.check_trace((data + "ld: /build/libja2_save_ffi.a(part.o): definition of ja2_save_unexpected\n").encode(), adapters, build, paths)

        for value in (data, counted.replace("__wrap_", "", 1), counted.replace("rust-calls.o", "stub.o", 1)):
            with self.assertRaises(RuntimeError):
                backends.check_trace(value.encode(), adapters, build, paths, counter=counter)

    def test_counter_signatures_keep_all_arguments(self):
        declarations = ("uint32_t ja2_clock_get(void);\n"
                        "struct Ja2Test ja2_blt_sample(const uint16_t *const *shades,\n"
                        "                              size_t count, struct Ja2Clip clip);\n")
        functions = dict(calls.declarations(declarations))
        self.assertEqual(functions["ja2_clock_get"][2], "")
        self.assertEqual(functions["ja2_blt_sample"][2], "shades, count, clip")
        with self.assertRaises(RuntimeError):
            list(calls.declarations("uint32_t ja2_format(const char *fmt, ...);"))

    def test_counter_signatures_are_checked_before_the_game_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            header = Path(tmp) / "ja2_palette.h"
            name = "ja2_palette_shade_surfaces"
            header.write_text(f"uint8_t {name}(void *context, int (*step)(int));\n")
            with self.assertRaisesRegex(RuntimeError, f"Aufrufzähler.*{name}"):
                parity.header_functions(header)
            declaration = f"uint8_t {name}(void *context, Ja2ShadeSurfaceStep step);\n"
            header.write_text(declaration)
            self.assertEqual(parity.header_functions(header), {name})
            header.write_text(declaration * 2)
            with self.assertRaisesRegex(RuntimeError, "Doppelte ABI"):
                parity.header_functions(header)

    def test_size_queries_do_not_replace_utf16_writes_in_any_cycle(self):
        pair = "save 7 2\nload 7 2 1 1 1\n"
        self.assertEqual(len(calls.field_cycles(pair * 3, save=True, cold=False)), 6)
        self.assertEqual(calls.field_cycles("load 7 2 1 1 1\n", save=False, cold=True), [("load", 7, 2)])
        self.assertEqual(calls.field_cycles("", save=False, cold=False), [])
        for data in (pair * 2, pair + "save 0 2\nload 7 2 1 1 1\n" + pair, pair * 3 + "load 7 2 1 1 1\n"):
            with self.assertRaises(RuntimeError):
                calls.field_cycles(data, save=True, cold=False)
        with self.assertRaises(RuntimeError):
            calls.field_cycles("load 0 2 1 1 1\n", save=False, cold=True)

    def test_wire_records_are_checked_in_each_save_cycle(self):
        for rows in ("save 7 1\nload 7 2 1 1 1\n", "save 7 0\nload 7 0 1 1 1\n", "save 7 257\nload 7 257 1 1 1\n",
                     "save 7 3\nload 7 2 1 1 1\nsave 7 1\nload 7 2 1 1 1\nsave 7 2\nload 7 2 1 1 1\n"):
            with self.assertRaises(RuntimeError):
                calls.field_cycles(rows, save=True, cold=False, sector_save=rows.count("save") == 1)
        empty = "save 5 0\nload 5 0 1 1 1\n"
        self.assertEqual(len(calls.field_cycles(empty * 3, save=True, cold=False, empty_messages=True)), 6)
        for rows in ("load 7", "load 7 0 1 1 1", "load 7 257 1 1 1"):
            with self.assertRaises(RuntimeError):
                calls.field_cycles(rows, save=False, cold=True)
        self.assertEqual(len(calls.field_cycles("load 7 256 1 1 1", save=False, cold=True)), 1)

    def test_embedded_prefixes_per_file_and_load(self):
        pair = "save 5 1\nload 5 1 1 1 1\n"
        for counts in ("", " 0 1 1", " 1 0 1", " 1 1 0", " 2 0 1", " 1 1 1 1"):
            with self.assertRaisesRegex(RuntimeError, "Zyklus 4: Präfixe"):
                calls.field_cycles(pair + f"save 5 1\nload 5 1{counts}\n" + pair, save=True, cold=False)
        with self.assertRaisesRegex(RuntimeError, "Zyklus 1: Präfixe"):
            calls.field_cycles("load 5 1 1 2 0\n", save=False, cold=True)

    def test_png_jpc_file_order_and_guards(self):
        for winner in png_vfs.CASES:
            data = png_vfs.expected(winner)
            self.assertEqual(png_vfs.verify(winner, data), hashlib.sha256(data).hexdigest())
            other = "mod" if winner == "archive" else "archive"
            for bad in (data[:-1], data + b"\0", data[:-1] + bytes([data[-1] ^ 1]), png_vfs.expected(other)):
                with self.assertRaises(RuntimeError):
                    png_vfs.verify(winner, bad)

    def test_png_calls_distinguish_rejected_offsets_and_short_decode(self):
        def counts(side):
            return "".join(f"{key} {total} {bad}\n" for key, (total, bad) in png_vfs.expected_calls(side).items())
        for side in ("reference", "cpp", "rust"):
            self.assertEqual(png_vfs.verify_calls(side, counts(side)), png_vfs.expected_calls(side))
        raw = counts("rust")
        for bad in (raw.replace("131 4", "131 0"), raw.replace("114 0", "113 0"), counts("cpp"), raw + raw):
            with self.assertRaises(RuntimeError):
                png_vfs.verify_calls("rust", bad)
        with self.assertRaises(RuntimeError):
            png_vfs.verify_calls("cpp", raw)

    def test_raster_profiles_distinguish_named_layer_and_active_file(self):
        for winner, size, digest in (
                ("mod", 11951, "4e7607655db42f970f7c5f071324abef1a815f1b776721275381a607d25f8ee5"),
                ("archive", 11921, "e837fa39cfa6ef2dc632220be7a1e0d4757d190327f3420cd3f701e9024bd6d0")):
            data = raster_vfs.expected(winner)
            self.assertEqual(len(data), size)
            self.assertEqual(raster_vfs.verify(winner, data), digest)
            self.assertEqual(raster_vfs.CASES[winner][-1], winner)
            with self.assertRaises(RuntimeError):
                raster_vfs.verify(winner, raster_vfs.expected("archive" if winner == "mod" else "mod"))
            for k in (0, 4, 132, 2736, 2909, 4274, len(data) - 1):
                damaged = bytearray(data)
                damaged[k] ^= 1
                with self.subTest(winner=winner, byte=k), self.assertRaisesRegex(RuntimeError, f"Byte {k}$"):
                    raster_vfs.verify(winner, damaged)
            with self.assertRaises(RuntimeError):
                raster_vfs.verify(winner, data[:-1])

    def test_bad_raster_files_have_distinct_first_rows_and_palette(self):
        for layer, bad in (("mod", "defekt_mod"), ("archive", "defekt_slf")):
            files = dict(raster_vfs.files(layer))
            pcx = files["Images/wahl.pcx"]
            broken = files[f"Images/{bad}.pcx"]
            self.assertNotEqual(pcx[128:132], broken[128:132])
            self.assertNotEqual(pcx[-768:], broken[-768:])
            tga = files["Images/wahl.tga"]
            row = 3 * tga[16] // 8
            self.assertNotEqual(tga[21:21+row], files[f"Images/{bad}.tga"][21:21+row])

    def test_raster_backend_must_match_both_link_inputs_and_object_references(self):
        link = Mock(prefix="probe-")
        link.inputs = []
        link.run.return_value = b""
        raster_vfs.check_backend(link, "cpp")
        with self.assertRaises(RuntimeError):
            raster_vfs.check_backend(link, "rust")
        link.run.return_value = b" U ja2_raster_tga_row\n"
        with self.assertRaises(RuntimeError):
            raster_vfs.check_backend(link, "cpp")
        link.inputs = [Path("/build/libja2_raster_ffi.a"), Path("/build/NativeRaster.cpp.o")]
        with self.assertRaises(RuntimeError):
            raster_vfs.check_backend(link, "cpp")
        pcx = b" U sgp::raster::DecodePcxHeader()\n U sgp::raster::DecodePcx()\n"
        tga = b" U sgp::raster::DecodeTgaHeader()\n U sgp::raster::DecodeTgaRow()\n"
        link.run.side_effect = [pcx, tga]
        raster_vfs.check_backend(link, "rust")
        for crossed in ([pcx, pcx], [b"", tga], [pcx, b""], [tga, pcx]):
            link.run.side_effect = crossed
            with self.assertRaises(RuntimeError):
                raster_vfs.check_backend(link, "rust")

    def test_font_paint_requires_complete_string_dispatch(self):
        rows = {"ja2_text_font_" + op: {"aufrufe": 3, "status_abweichend": 0}
                for op in ("english", "build_index", "validate", "check", "draw")}
        calls.check_font_rows(rows)
        for key in rows:
            for n, other in ((0, 0), (3, 1)):
                with self.assertRaises(RuntimeError):
                    calls.check_font_rows({**rows, key: {"aufrufe": n, "status_abweichend": other}})
        for name in ("panel", "frame", "restore", "index", "width"):
            rows["ja2_text_font_" + name] = {"aufrufe": 7, "status_abweichend": 0}
        calls.check_font_rows(rows, panel=True)
        for name in ("panel", "frame", "restore", "index", "width"):
            with self.assertRaises(RuntimeError):
                calls.check_font_rows({**rows, "ja2_text_font_" + name:
                                       {"aufrufe": 0, "status_abweichend": 0}}, panel=True)
        rows["ja2_text_font_draw"]["aufrufe"] -= 1
        with self.assertRaises(RuntimeError):
            calls.check_font_rows(rows)

    def test_font_linked_callers_and_non_status_results(self):
        adapters = backends.all_adapters(parity.PROFILES)
        self.assertEqual(adapters["NativeFontTranslation.cpp"], {"ja2_text_font_english"})
        self.assertEqual(backends.MEMBERS["NativeFontTranslation.cpp"], "libp710_native_runtime.a")
        self.assertEqual(adapters["NativeFont.cpp"], {"ja2_text_font_" + name for name in
                         ("build_index", "index", "width", "height", "position", "measure", "validate", "check", "draw", "codes")})
        self.assertEqual(adapters["NativeTooltipText.cpp"], {"ja2_text_font_help"})
        self.assertEqual(adapters["NativeMouseSystem.cpp"], {"ja2_text_font_panel", "ja2_text_font_frame",
                                                             "ja2_text_font_restore", "ja2_input_action",
                                                             "ja2_input_replay", "ja2_input_motion",
                                                             "ja2_input_region", "ja2_input_region_button",
                                                             "ja2_input_help", "ja2_input_help_frame",
                                                             "ja2_input_pick", "ja2_input_notice", "ja2_input_cursor",
                                                             "ja2_input_register", "ja2_input_mutate"})
        self.assertEqual(len(parity.separate_exports(parity.PROFILES["font"])), 15)
        self.assertEqual(calls.status_test("ja2_text_font_panel"), "observed.width <= 0 || observed.height <= 0")
        for name in ("frame", "restore"):
            self.assertEqual(calls.status_test("ja2_text_font_" + name), "observed != 1")
        for name in ("codes", "help"):
            self.assertEqual(calls.status_test("ja2_text_font_" + name), "observed.ok != 1")
        for name in ("build_index", "english", "validate", "check", "draw"):
            self.assertEqual(calls.status_test("ja2_text_font_" + name), "observed != 1")
        for name in ("index", "measure"):
            self.assertEqual(calls.status_test("ja2_text_font_" + name), "observed < 0")
        for name in ("width", "height", "position"):
            self.assertIsNone(calls.status_test("ja2_text_font_" + name))

    def test_cursor_planning_and_drawing_agree(self):
        for plans, draws, errors in ((0, 0, 0), (1, 0, 0), (3, 4, 0), (1, 1, 1), (2, 2, 0)):
            rows = {"ja2_blt_cursor_" + key: {"aufrufe": value, "status_abweichend": errors}
                    for key, value in (("plan", plans), ("draw", draws))}
            if plans == draws == 2:
                calls.check_cursor_rows(rows)
            else:
                with self.assertRaises(RuntimeError):
                    calls.check_cursor_rows(rows)

    def test_audio_output_matches_rust_limit(self):
        def probe(pcm, stream, limit, record, rejected=0, slots=None, refill=None):
            counts = {f"ja2_audio_{op}": {"aufrufe": n, "status_abweichend": rejected}
                      for op, n in zip(("pcm", "stream", "limit"), (pcm, stream, limit))}
            for op, value in zip(("allocate", "settings", "outcome", "evict"), slots or (pcm + stream, pcm + stream, 0, 0)):
                counts["ja2_audio_" + op] = {"aufrufe": value, "status_abweichend": 0}
            for op, value in zip(("reserve", "available", "append", "pass"), refill or (pcm, stream, stream, stream)):
                counts["ja2_audio_" + op] = {"aufrufe": value, "status_abweichend": 0}
            calls.check_audio_rows(counts, record)

        observed = {"bloecke": 5}
        probe(0, 0, 0, None)
        probe(7, 0, 5, observed)
        probe(0, 2, 5, observed)
        probe(0, 2, 5, observed, refill=(0, 3, 2, 3))
        for refill in ((1, 0, 0, 0), (1, 2, 3, 2), (1, 2, 2, 3), (0, 2, 2, 2)):
            with self.assertRaises(RuntimeError):
                probe(1, 2, 5, observed, refill=refill)
        for slots in ((0, 0, 0, 0), (1, 2, 1, 0), (1, 0, 0, 0)):
            with self.assertRaises(RuntimeError):
                probe(0, 2, 5, observed, slots=slots)
        with self.assertRaises(RuntimeError):
            probe(0, 0, 0, None, slots=(0, 0, 1, 0))
        for args in ((1, 0, 0, None), (0, 0, 5, observed), (1, 1, 6, observed), (1, 1, 5, observed, 1)):
            with self.assertRaises(RuntimeError):
                probe(*args)

    def test_button_audio_callback_counts(self):
        names = {"ja2_audio_scheme", "ja2_audio_button", "ja2_audio_button_result"}
        def probe(row):
            data = "ja2_audio_scheme 4 0\nja2_audio_button_result 2 0\nja2_audio_button " + row
            calls.check_audio_rows(calls.parse(data, names), None)
        probe("7 0 1 1 2 0")
        for row in ("7 0 1 1 1 0", "7 0 1 1 2 1", "7 0 0 0 0 0", "7 1 2 0 2 0", "1 0 1 1 2 0"):
            with self.assertRaises(RuntimeError):
                probe(row)

    def test_laptop_backends(self):
        names = {"ja2_laptop_" + op for op in ("bookmarks", "queue_init", "queue_open", "queue_last", "restore", "tab",
                                                          "visit", "subpage", "show", "hint", "load", "title", "disk", "exit")}
        self.assertEqual(backends.all_adapters(parity.PROFILES)["laptop.cpp"], names | {"ja2_save_laptop_read", "ja2_save_laptop_write"})
        roster = {"ja2_laptop_sort_init", "ja2_laptop_select", "ja2_laptop_sort"}
        adapters = backends.all_adapters(parity.PROFILES)
        key = {"ja2_laptop_aim_key"}
        faces = key | {"ja2_laptop_page", "ja2_laptop_page_label", "ja2_laptop_face"}
        self.assertEqual(adapters["AimSort.cpp"], roster | key)
        self.assertEqual(adapters["aim.cpp"], key)
        inbox = {"ja2_laptop_inbox_" + op for op in ("clear", "add", "page", "step")}
        inbox |= {"ja2_laptop_mail_" + op for op in ("swap", "unread", "notice", "begin", "first")}
        inbox |= {"ja2_laptop_letter_" + op for op in ("add", "get", "clear", "fits", "layout", "buttons")}
        inbox |= {"ja2_laptop_post_" + op for op in ("scan", "header", "remove")}
        inbox |= {"ja2_laptop_controls_" + op for op in ("sort", "pointer", "button", "page")}
        inbox |= {"ja2_laptop_envelope_" + op for op in ("row", "reduce")}
        inbox |= {"ja2_laptop_folio_" + op for op in ("append", "get")}
        inbox |= {"ja2_laptop_origin_" + op for op in ("plan", "row")}
        self.assertEqual(adapters["email.cpp"], inbox | {"ja2_save_email_data_write"} | {"ja2_save_email_versions_read"})
        names |= inbox
        reader = ({"ja2_laptop_reader_" + op for op in ("select", "turn", "buttons")}
                           | {"ja2_laptop_document_" + op for op in ("add", "read", "clear", "head", "next")}
                           | {"ja2_laptop_shelf_" + op for op in ("push", "find", "initial", "clear")}
                           | {"ja2_laptop_archive_insert", "ja2_laptop_archive_row", "ja2_laptop_archive_region"}
                           | {"ja2_laptop_catalog_event", "ja2_laptop_catalog_valid"}
                           | {"ja2_laptop_paper_adjust", "ja2_laptop_paper_measure"})
        self.assertEqual(parity.LAPTOP_ADAPTERS["files.cpp"], reader)
        names |= reader
        paper = {"ja2_laptop_paper_" + op for op in ("adjust", "measure", "height")} | {"ja2_laptop_paint_" + op for op in ("text", "shadow", "rows")} | {"ja2_laptop_flow_lines", "ja2_laptop_wrap_run", "ja2_laptop_trim_strip", "ja2_laptop_trim_prefix"}
        self.assertEqual(adapters["WordWrap.cpp"], paper)
        names |= paper
        self.assertEqual(adapters["AimFacialIndex.cpp"], faces)
        member = {"ja2_laptop_member_move", "ja2_laptop_member_contact", "ja2_laptop_member_color",
                  "ja2_laptop_video_title", "ja2_laptop_video_frame", "ja2_laptop_video_speech",
                  "ja2_laptop_noise_tick", "ja2_laptop_noise_sample", "ja2_laptop_noise_frame",
                  "ja2_laptop_availability", "ja2_laptop_attitude", "ja2_laptop_annoyed", "ja2_laptop_expiry",
                  "ja2_laptop_consent",
                  "ja2_laptop_price", "ja2_laptop_lights", "ja2_laptop_terms",
                  "ja2_laptop_contract", "ja2_laptop_outcome", "ja2_laptop_booking"}
        self.assertEqual(adapters["AimMembers.cpp"], member)
        hiring = {"ja2_laptop_availability", "ja2_laptop_arrival", "ja2_laptop_first_arrival",
                  "ja2_laptop_contract_days", "ja2_laptop_contract_end", "ja2_laptop_employment"}
        self.assertEqual(adapters["Merc Hiring.cpp"], hiring)
        names |= hiring
        due = {"ja2_laptop_due_hour", "ja2_laptop_due_day", "ja2_laptop_due_check"}
        self.assertEqual(adapters["Merc Contract.cpp"], due | {"ja2_save_renewal_write", "ja2_save_renewals_read"})
        names |= due
        self.assertEqual(adapters["Soldier Profile.cpp"], {"ja2_laptop_consent"} | {"ja2_save_profile_types_read"})
        names |= roster | faces | member
        backends.check_pair(cache.engine_options("LAPTOP", "cpp"), cache.engine_options("LAPTOP", "rust"), "LAPTOP")
        for symbol in names:
            self.assertEqual(backends.provider(symbol), "libja2_laptop_ffi.a")
            self.assertIn("observed", calls.status_test(symbol))

    def test_map_backends(self):
        names = {"ja2_map_filters", "ja2_map_items", "ja2_map_display", "ja2_map_air_action", "ja2_map_border"}
        adapters = backends.all_adapters(parity.PROFILES)
        self.assertEqual(adapters["Map Screen Interface Border.cpp"], names)
        roster = {"ja2_map_sort_mode", "ja2_map_sort_pair", "ja2_map_sort_location", "ja2_map_sort_expiry"}
        roster |= {"ja2_map_rows", "ja2_map_scroll", "ja2_map_modifier", "ja2_map_group"}
        self.assertEqual(adapters["mapscreen.cpp"], {"ja2_map_view", "ja2_map_hit"} | roster)
        names |= roster
        self.assertEqual(adapters["Map Screen Interface Map.cpp"], {"ja2_map_screen", "ja2_save_hidden_towns_write"} | {"ja2_save_hidden_towns_read"})
        selection = {"ja2_map_select", "ja2_map_counts", "ja2_map_walk"}
        selection |= {"ja2_map_refresh", "ja2_map_highlight", "ja2_map_arrow_origin", "ja2_map_arrow_y", "ja2_map_arrow_row"}
        self.assertEqual(adapters["Map Screen Interface.cpp"], selection | {"ja2_event_time_request", "ja2_save_leave_action", "ja2_save_leave_write", "ja2_save_leave_fields_read", "ja2_save_leave_list_read"})
        bar = {"ja2_map_message_bar", "ja2_map_message_target", "ja2_map_message_button"}
        bar |= {"ja2_map_time_click", "ja2_map_time_guard", "ja2_map_time_enabled", "ja2_map_time_mask", "ja2_map_time_flash"}
        self.assertEqual(adapters["Map Screen Interface Bottom.cpp"], bar | {"ja2_save_message_scroll"})
        names |= selection | bar
        names |= {"ja2_map_view", "ja2_map_hit", "ja2_map_screen"}
        self.assertEqual(parity.PROFILES["map"]["symbols"], names)
        backends.check_pair(cache.engine_options("MAP", "cpp"), cache.engine_options("MAP", "rust"), "MAP")
        for symbol in names:
            self.assertEqual(backends.provider(symbol), "libja2_map_ffi.a")

    def test_weather_trace_reports_first_different_draw_or_event(self):
        draw = struct.pack("<6I", 10, 100, 54, 18, 19, 0)
        change = struct.pack("<6I", 10, 100, 53, 18, 19, 0)
        start = struct.pack("<6I", 12, 1, 1800, 7, 1, 0)
        end = struct.pack("<6I", 12, 0, 1820, 7, 1, 0)
        reference = draw + start + end
        parity.check_weather_trace(reference, reference)
        for actual, index in ((change + start + end, 1), (draw + reference, 2),
                              (draw + end + start, 2), (reference[:-1], 3),
                              (draw + start, 3), (reference + end, 4)):
            with self.subTest(index=index), self.assertRaisesRegex(RuntimeError, f"Zeile {index} "):
                parity.check_weather_trace(reference, actual)
        with self.assertRaisesRegex(RuntimeError, "Unvollständige"):
            parity.check_weather_trace(draw[:-1], draw[:-1])

    def test_event_backends(self):
        names = {"ja2_event_" + op for op in ("schedule", "follow", "due", "allowed", "step", "tail", "remove",
                                             "record_encode", "record_decode")}
        adapters = backends.all_adapters(parity.PROFILES)
        self.assertEqual(adapters["Game Events.cpp"], names | {"ja2_save_strategic_events_read"})
        clock = {"ja2_event_" + op for op in ("clock", "minutes", "minute_of_day", "day_start",
                                             "day_minutes", "midnight", "daylight", "resolution", "rate",
                                             "tick", "finish", "clock_encode", "clock_decode",
                                             "level", "pause", "running", "begin", "commit", "tomorrow",
                                             "player_pause", "pause_mask", "clock_rect", "pause_box",
                                             "compression")}
        self.assertEqual(adapters["Game Clock.cpp"], clock | {"ja2_save_clock_read", "ja2_save_clock_write"})
        names.update(clock)
        self.assertEqual(parity.PROFILES["events"]["symbols_by_adapter"]["Map Screen Interface.cpp"],
                         {"ja2_event_time_request"})
        names.add("ja2_event_time_request")
        standing = {"ja2_event_" + op for op in ("loss_rate", "reputation", "exceeds", "low_morale", "debt", "inactive", "activity", "patience", "carry_visits",
                                                       "notice", "complaint")}
        self.assertEqual(parity.PROFILES["events"]["symbols_by_adapter"]["Strategic Status.cpp"], standing)
        self.assertEqual(adapters["Strategic Status.cpp"], standing | {"ja2_save_strategic_status_read"})
        names.update(standing)
        environment = {"ja2_event_daylight_plan", "ja2_event_temperature", "ja2_event_sector_temperature",
                       "ja2_event_sprite_power", "ja2_event_ambient_light", "ja2_event_weather_light",
                       "ja2_event_local_weather", "ja2_event_forecast_day", "ja2_event_weather_sector",
                       "ja2_event_change_weather", "ja2_event_weather_loop",
                       "ja2_event_lightning_initial", "ja2_event_lightning_tick", "ja2_event_lightning_turn"}
        self.assertEqual(parity.PROFILES["events"]["symbols_by_adapter"]["environment.cpp"], environment)
        self.assertEqual(adapters["environment.cpp"], environment | {"ja2_audio_ambient_period"})
        names.update(environment)
        cpp = cache.engine_options("EVENTS", "cpp")
        rust = cache.engine_options("EVENTS", "rust")
        backends.check_pair(cpp, rust, "EVENTS")
        for symbol in names:
            self.assertEqual(backends.provider(symbol), "libja2_event_ffi.a")
            self.assertIn("observed", calls.status_test(symbol))

    def test_pool_status_expressions(self):
        import shutil
        import subprocess
        import tempfile
        from pathlib import Path

        cxx = shutil.which("clang++-23") or shutil.which("c++")
        self.assertIsNotNone(cxx)
        names = (
            "ja2_save_inventory_slots",
            "ja2_save_pool_pages_encode",
            "ja2_save_pool_pages_decode",
            "ja2_save_pool_count_encode",
            "ja2_save_pool_read_plan",
        )
        expressions = [calls.status_test(name) for name in names]
        self.assertTrue(all(expressions))
        slot_expr, encode_expr, decode_expr, count_expr, plan_expr = expressions

        lo, hi = -(2**31), 2**31 - 1
        slots = [
            (lo, 0, 0, 40), (-1, 0, 1, 6), (0, 0, 0, 40),
            (1, 0, 0, 40), (1, 0, 128, 6), (2, 0, 0, 77),
            (2, 0, 1, 15), (4, 0, 255, 15), (5, 0, 0, 170),
            (5, 0, 1, 40), (hi, 0, 0, 170), (lo, 128, 0, 170),
            (1, 255, 128, 40), (2, 2, 2, 40), (4, 1, 0, 170),
        ]
        pools = [
            (0, hi, 0, 1, 0, 0), (0, -1, -7, 1, 0, 0),
            (1, 0, 0, 0, 0, 0), (1, 0, -1, 0, 0, 0),
            (1, -1, 1, 0, 0, 0), (1, hi, 1, 0, 0, 0),
            (lo, -2, 1, 0, 0, 0), (1, 0, 1, 2, 0, 0),
            (4, 1, 2, 2, 0, 0), (-1, -2, 1, 0, 0, 0),
            (2, 0, 1, 3, 3, 3), (3, 0, 2, 3, 2, 4),
            (4, 0, 2, 3, 3, 6), (1, -2, 1, 3, 2, 2),
            (-1, 0, 2, 3, 1, 2), (-2, 0, 2, 3, 0, 0),
            (-3, 0, 2, 3, 0, 0), (-4, 0, 2, 0, 0, 0),
            (lo, 0, 3, 0, 0, 0), (hi, 0, 1, 0, 0, 0),
            (hi, 0, 2, 0, 0, 0), (hi, 1, hi, 0, 0, 0),
            (hi, 0, hi, 2, 0, 0),
        ]

        def trunc_div(a, b):
            q = abs(a) // abs(b)
            return -q if (a < 0) != (b < 0) else q

        def plan(count, last, capacity):
            if count == 0:
                return (1, 0, 0)
            if capacity <= 0:
                return (0, 0, 0)
            pages = last + 1
            if not lo <= pages <= hi or pages == 0:
                return (0, 0, 0)
            old_capacity = trunc_div(count, pages)
            if not lo <= old_capacity <= hi:
                return (0, 0, 0)
            if old_capacity == capacity:
                return (2, 0, 0) if count >= 0 else (0, 0, 0)
            new_last = trunc_div(count, capacity) + 1
            if not lo <= new_last <= hi:
                return (0, 0, 0)
            new_slots = new_last * capacity
            if not 0 <= new_slots <= hi:
                return (0, 0, 0)
            return (3, new_last, new_slots)

        for count in (lo, lo + 1, -257, -2, -1, 0, 1, hi - 1, hi):
            for last in (lo, -2, -1, 0, 1, hi):
                for capacity in (-1, 0, 1, 2, 3, hi):
                    pools.append(
                        (count, last, capacity, *plan(count, last, capacity))
                    )

        source = (
            "#include <stdint.h>\n"
            "struct Ja2SavePoolPageBytes { uint8_t bytes[36]; };\n"
            "struct Ja2SavePoolPages { int32_t values[9]; };\n"
            "struct Ja2SavePoolCount { uint8_t bytes[4]; };\n"
            "struct Ja2SavePoolReadPlan {\n"
            "  uint32_t action; int32_t count, last, slots;\n"
            "};\n"
            "bool slot_bad(int32_t resolution, uint8_t wide, uint8_t zoom, "
            "uint16_t observed) { return " + slot_expr + "; }\n"
            "bool encode_bad(Ja2SavePoolPages pages, "
            "Ja2SavePoolPageBytes observed) { return " + encode_expr + "; }\n"
            "bool decode_bad(Ja2SavePoolPageBytes wire, "
            "Ja2SavePoolPages observed) { return " + decode_expr + "; }\n"
            "bool count_bad(uint64_t size, Ja2SavePoolCount observed) "
            "{ return " + count_expr + "; }\n"
            "bool plan_bad(Ja2SavePoolCount wire, int32_t last, "
            "int32_t capacity, Ja2SavePoolReadPlan observed) "
            "{ return " + plan_expr + "; }\n"
        )
        source += r"""
int32_t changed(int32_t value) {
    return value == INT32_MAX ? value - 1 : value + 1;
}
int check_slot(int32_t r, uint8_t w, uint8_t z, uint16_t expected) {
    if (slot_bad(r, w, z, expected)) return 1;
    if (!slot_bad(r, w, z, 0) || !slot_bad(r, w, z, 65535)) return 1;
    return 0;
}
int check_pages(Ja2SavePoolPages pages, Ja2SavePoolPageBytes wire) {
    if (encode_bad(pages, wire) || decode_bad(wire, pages)) return 1;
    for (int i = 0; i < 36; ++i) {
        Ja2SavePoolPageBytes mutated = wire;
        mutated.bytes[i] ^= 1U;
        if (!encode_bad(pages, mutated)) return 1;
    }
    for (int i = 0; i < 9; ++i) {
        Ja2SavePoolPages mutated = pages;
        mutated.values[i] = changed(mutated.values[i]);
        if (!decode_bad(wire, mutated)) return 1;
    }
    return 0;
}
int check_count(uint64_t size, Ja2SavePoolCount expected) {
    if (count_bad(size, expected)) return 1;
    for (int i = 0; i < 4; ++i) {
        Ja2SavePoolCount mutated = expected;
        mutated.bytes[i] ^= 1U;
        if (!count_bad(size, mutated)) return 1;
    }
    return 0;
}
int check_plan(Ja2SavePoolCount wire, int32_t last, int32_t capacity,
               Ja2SavePoolReadPlan expected) {
    if (plan_bad(wire, last, capacity, expected)) return 1;
    Ja2SavePoolReadPlan mutated = expected;
    mutated.action ^= 1U;
    if (!plan_bad(wire, last, capacity, mutated)) return 1;
    mutated = expected;
    mutated.count = changed(mutated.count);
    if (!plan_bad(wire, last, capacity, mutated)) return 1;
    mutated = expected;
    mutated.last = changed(mutated.last);
    if (!plan_bad(wire, last, capacity, mutated)) return 1;
    mutated = expected;
    mutated.slots = changed(mutated.slots);
    if (!plan_bad(wire, last, capacity, mutated)) return 1;
    return 0;
}
int main() {
"""

        def int32(n):
            return f"static_cast<int32_t>({n}LL)"

        def byte_array(data):
            return "{{" + ",".join(str(b) for b in data) + "}}"

        for r, w, z, expected in slots:
            source += (
                f"  if (check_slot({int32(r)}, {w}, {z}, {expected})) "
                "return 1;\n"
            )

        values = [lo, hi, -1, 0, 1, -2, 0x12345678, -0x1234567, 256]
        for rotation in range(len(values)):
            row = values[rotation:] + values[:rotation]
            wire = b"".join(n.to_bytes(4, "little", signed=True) for n in row)
            pages = "{{" + ",".join(int32(n) for n in row) + "}}"
            source += (
                f"  if (check_pages({pages}, {byte_array(wire)})) return 1;\n"
            )

        sizes = (
            0, 1, 255, 256, 2**31 - 1, 2**31, 2**32 - 1,
            2**32, 2**32 + 1, 2**48 + 0x87654321, 2**63,
            2**64 - 1,
        )
        for size in sizes:
            wire = (size & 0xFFFFFFFF).to_bytes(4, "little")
            source += (
                f"  if (check_count({size}ULL, {byte_array(wire)})) return 1;\n"
            )

        for count, last, capacity, action, expected_last, expected_slots in pools:
            wire = count.to_bytes(4, "little", signed=True)
            expected = (
                f"{{{action}U, {int32(count)}, {int32(expected_last)}, "
                f"{int32(expected_slots)}}}"
            )
            source += (
                f"  if (check_plan({byte_array(wire)}, {int32(last)}, "
                f"{int32(capacity)}, {expected})) return 1;\n"
            )
        source += "  return 0;\n}\n"

        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "test.cpp"
            exe = Path(tmp) / "test"
            src.write_text(source, encoding="utf-8")
            subprocess.run(
                [cxx, "-std=c++17", "-Wall", "-Wextra", "-Werror",
                 "-pedantic-errors", str(src), "-o", str(exe)],
                check=True, capture_output=True, text=True,
            )
            subprocess.run([str(exe)], check=True, capture_output=True, text=True)

    def test_world_item_status_expressions(self):
        import shutil
        import subprocess
        import tempfile
        from pathlib import Path

        cxx = shutil.which("clang++-23") or shutil.which("c++")
        self.assertIsNotNone(cxx)
        encode, decode = (calls.status_test("ja2_save_world_item_" + op)
                          for op in ("encode", "decode"))
        cpp = """#include <cstring>
struct Fields {
    unsigned char exists, grid[4], level, flags[2];
    signed char height, visible;
    unsigned char chance, soldier[2];
};
struct Wire { unsigned char bytes[18]; };
static_assert(sizeof(Fields) == 13 && sizeof(Wire) == 18);
"""
        cpp += f"""int main() {{
    const unsigned char raw[13] = {{201,2,3,4,5,6,7,8,249,250,11,12,253}};
    Fields fields;
    std::memcpy(&fields, raw, sizeof fields);
    Wire wire{{{{201,0,0,0,2,3,4,5,6,0,7,8,249,250,11,0,12,253}}}};
    auto enc = [&](Wire observed) {{ return {encode}; }};
    auto dec = [&](Fields observed) {{ return {decode}; }};
    if (enc(wire)) return 1;
    for (auto& b : wire.bytes) {{ b ^= 1; if (!enc(wire)) return 2; b ^= 1; }}
    const unsigned gaps[] = {{1,2,3,9,15}};
    for (unsigned i : gaps) wire.bytes[i] = 0xa0 + i;
    if (dec(fields)) return 3;
    for (unsigned i = 0; i < sizeof fields; ++i) {{
        unsigned char bad[13];
        std::memcpy(bad, raw, sizeof bad);
        bad[i] ^= 1;
        Fields observed;
        std::memcpy(&observed, bad, sizeof observed);
        if (!dec(observed)) return 4;
    }}
}}"""
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "world-item"
            subprocess.run([cxx, "-std=c++17", "-pedantic-errors", "-x", "c++", "-", "-o", str(exe)],
                           input=cpp, text=True, check=True)
            subprocess.run([str(exe)], check=True)

    def test_save_record_paths_and_report_keys_are_unique(self):
        options, _, keys, *_ = zip(*parity.SAVE_RECORDS)
        self.assertEqual(len(options), len(set(options)))
        self.assertEqual(len(keys), len(set(keys)))

    def test_save_header_dependencies(self):
        root = Path(__file__).resolve().parent
        command = (root / "cmake/Save.cmake").read_text().split("  DEPENDS ", 1)[1].split("  VERBATIM)", 1)[0]
        for folder in ("src", "../ja2-core/src/save"):
            base = root / "ja2-save-ffi" / folder
            self.assertTrue(base.is_dir())
            for source in base.rglob("*.rs"):
                self.assertIn('"${_p710_save_crate}/' + str(source.relative_to(root / "ja2-save-ffi")) + '"', command)

    def test_save_backends(self):
        adapters = backends.all_adapters(parity.PROFILES)
        names = {"ja2_save_filename", "ja2_save_field", "ja2_save_read",
                 "ja2_save_delivery_action",
                 "ja2_save_campaign_block", "ja2_save_campaign_block_confirm",
                 "ja2_save_merc_intro", "ja2_save_merc_intro_confirm",
                 "ja2_save_cancel_orders", "ja2_save_cancel_orders_confirm",
                 "ja2_save_tixa_map", "ja2_save_tixa_map_confirm",
                 "ja2_save_merc_day", "ja2_save_merc_day_confirm",
                 "ja2_save_merc_index", "ja2_save_merc_index_confirm",
                 "ja2_save_input_flow", "ja2_save_input_flow_confirm",
                 "ja2_save_header_flow", "ja2_save_header_flow_confirm",
                 "ja2_save_gate_step", "ja2_save_gate_step_confirm",
                 "ja2_save_prefix_step", "ja2_save_prefix_step_confirm",
                 "ja2_save_chain_step", "ja2_save_chain_step_confirm",
                 "ja2_save_handoff_step", "ja2_save_handoff_step_confirm",
                 "ja2_save_pool_route", "ja2_save_pool_route_confirm",
                 "ja2_save_teardown_plan", "ja2_save_teardown_plan_confirm",
                 "ja2_save_inventory_init_plan", "ja2_save_inventory_init_plan_confirm",
                 "ja2_save_tactical_clock_plan", "ja2_save_tactical_clock_plan_confirm",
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
                 "ja2_save_return_plan", "ja2_save_return_plan_confirm",
                 "ja2_save_header_sector_plan", "ja2_save_header_sector_plan_confirm",
                 "ja2_save_description_plan", "ja2_save_description_plan_confirm",
                 "ja2_save_header_state_plan", "ja2_save_header_state_plan_confirm",
                 "ja2_save_entry_plan", "ja2_save_entry_plan_confirm",
                 "ja2_save_load_return_plan", "ja2_save_load_return_plan_confirm",
                 "ja2_save_section_final_plan", "ja2_save_section_final_plan_confirm",
                 "ja2_save_key_mines_plan", "ja2_save_key_mines_plan_confirm",
                 "ja2_save_quest_npc_plan", "ja2_save_quest_npc_plan_confirm",
                 "ja2_save_group_maps_plan", "ja2_save_group_maps_plan_confirm",
                 "ja2_save_soldier_mail_plan", "ja2_save_soldier_mail_plan_confirm",
                 "ja2_save_event_prefix_plan", "ja2_save_event_prefix_plan_confirm",
                 "ja2_save_pool_step", "ja2_save_pool_step_confirm",
                 "ja2_save_entry_alternate", "ja2_save_entry_alternate_confirm",
                 "ja2_save_entry_world", "ja2_save_entry_world_confirm",
                 "ja2_save_entry_sector", "ja2_save_entry_sector_confirm",
                 "ja2_save_entry_heli", "ja2_save_entry_heli_confirm",
                 "ja2_save_restore_sector", "ja2_save_restore_sector_confirm",
                 "ja2_save_restore_light", "ja2_save_restore_light_confirm",
                 "ja2_save_end_load", "ja2_save_end_load_confirm",
                 "ja2_save_restore_lock", "ja2_save_restore_lock_confirm",
                 "ja2_save_restore_visibility", "ja2_save_restore_visibility_confirm",
                 "ja2_save_pending_teams", "ja2_save_pending_teams_confirm",
                 "ja2_save_relocate_pilot", "ja2_save_relocate_pilot_confirm",
                 "ja2_save_pilot_location", "ja2_save_pilot_location_confirm",
                 "ja2_save_legacy_mercs", "ja2_save_legacy_mercs_confirm",
                 "ja2_save_refuel_sites", "ja2_save_refuel_sites_confirm",
                 "ja2_save_speck_payments", "ja2_save_speck_payments_confirm",
                 "ja2_save_raid_start", "ja2_save_raid_start_confirm",
                 "ja2_save_resume_plan", "ja2_save_resume_plan_confirm",
                 "ja2_save_inventory_load", "ja2_save_inventory_load_confirm",
                 "ja2_save_reinforcement_bound", "ja2_save_reinforcement_bound_confirm",
                 "ja2_save_reinforcement_turn", "ja2_save_reinforcement_turn_confirm",
                 "ja2_save_player_control", "ja2_save_player_control_confirm",
                 "ja2_save_drop_disguise", "ja2_save_drop_disguise_confirm",
                 "ja2_save_final_action", "ja2_save_final_action_confirm",
                 "ja2_save_section_action", "ja2_save_section_action_confirm",
                 "ja2_save_general_write", "ja2_save_general_layout", "ja2_save_general_restore",
                 "ja2_save_general_layout_confirm", "ja2_save_general_restore_confirm",
                 "ja2_save_knowledge_bytes", "ja2_save_knowledge_bytes_confirm", "ja2_save_dealer_status_count",
                 "ja2_save_opponent_write",
                 "ja2_save_merc_profiles_write", "ja2_save_merc_profile_write",
                 "ja2_save_soldiers_write", "ja2_save_soldier_write", "ja2_save_merc_path_write",
                 "ja2_save_embedded_write",
                 "ja2_save_file_next", "ja2_save_file_next_confirm", "ja2_save_restore_next", "ja2_save_embedded_step",
                 "ja2_save_restore_next_checked", "ja2_save_embedded_step_checked",
                 "ja2_save_soldier_body_187", "ja2_save_soldier_body_prefix_187",
            "ja2_save_soldier_prefix_187", "ja2_save_soldier_checked_prefix_187",
                 "ja2_save_soldier_target_187", "ja2_save_soldier_target_187_checked",
                 "ja2_save_soldier_span_187",
                 "ja2_save_file_mail_span_187", "ja2_save_file_mail_prefix_checked_187",
                 "ja2_save_strategic_span_187", "ja2_save_strategic_prefix_checked_187",
                 "ja2_save_map_knowledge_span_187", "ja2_save_map_knowledge_prefix_checked_187",
                 "ja2_save_dialogue_span_187", "ja2_save_dialogue_prefix_checked_187",
                 "ja2_save_dealer_item", "ja2_save_dealer_item_confirm", "ja2_save_dealer_status_count_confirm",
                 "ja2_save_dealer_span_187", "ja2_save_dealer_prefix_checked_187",
                 "ja2_save_general_span_187", "ja2_save_general_prefix_checked_187",
                 "ja2_save_flight_span_187", "ja2_save_flight_prefix_checked_187",
                 "ja2_save_turn_span_187", "ja2_save_turn_prefix_checked_187",
                 "ja2_save_explosion_span_187", "ja2_save_explosion_prefix_checked_187",
                 "ja2_save_garrison_links", "ja2_save_garrison_count", "ja2_save_garrison_links_checked", "ja2_save_garrison_count_checked", "ja2_save_strategic_ai_span_187",
           "ja2_save_strategic_ai_prefix_checked_187", "ja2_save_strategic_ai_prefix_recheck_187",
                 "ja2_save_cursor_span_187", "ja2_save_cursor_prefix_checked_187",
                 "ja2_save_backup_span_187", "ja2_save_backup_prefix_checked_187",
                 "ja2_save_order_bytes", "ja2_save_renewal_count", "ja2_save_order_bytes_checked", "ja2_save_renewal_count_checked", "ja2_save_delivery_span_187", "ja2_save_delivery_prefix_checked_187",
                 "ja2_save_postal_span_187", "ja2_save_postal_prefix_checked_187",
                 "ja2_save_campaign_span_187", "ja2_save_campaign_prefix_checked_187",
                 "ja2_save_history_span_187", "ja2_save_history_prefix_checked_187",
                 "ja2_save_division_span_187", "ja2_save_division_prefix_checked_187",
                 "ja2_save_militia_span_187", "ja2_save_militia_prefix_checked_187",
                 "ja2_save_pool_span_187", "ja2_save_pool_prefix_checked_187",
                 "ja2_save_rebel_events_187", "ja2_save_rebel_events_prefix_checked_187",
                 "ja2_save_rebel_span_187", "ja2_save_rebel_prefix_checked_187",
                 "ja2_save_soldier_path_count", "ja2_save_soldier_waypoint", "ja2_save_merc_path_read",
                 "ja2_save_soldier_slot", "ja2_save_soldier_keys",
                 "ja2_save_soldier_slot_checked", "ja2_save_soldier_keys_checked",
                 "ja2_save_nested_minimum", "ja2_save_profile_items", "ja2_save_profile_item",
                 "ja2_save_profile_checksum_187",
                 "ja2_save_profile_prefix", "ja2_save_profile_span", "ja2_save_profile_prefix_checked", "ja2_save_profile_span_checked",
                 "ja2_save_opinion_columns", "ja2_save_expand_opinion",
                 "ja2_save_profile_count", "ja2_save_profile_action",
                 "ja2_save_profile_count_checked", "ja2_save_profile_action_checked",
                 "ja2_save_input_capacity", "ja2_save_input_length",
                 "ja2_save_load_preflight", "ja2_save_load_failure_message",
                 "ja2_save_completion", "ja2_save_load_slot", "ja2_save_load_slot_confirm", "ja2_save_option_source",
                 "ja2_save_tactical_teams", "ja2_save_tactical_teams_confirm", "ja2_save_fixed_span", "ja2_save_event_span",
                 "ja2_save_option_source_checked", "ja2_save_option_source_confirm",
                 "ja2_save_load_preflight_checked", "ja2_save_load_preflight_confirm",
                 "ja2_save_load_failure_message_checked", "ja2_save_load_failure_message_confirm",
                 "ja2_save_fixed_span_checked", "ja2_save_fixed_span_confirm",
                 "ja2_save_event_span_checked", "ja2_save_event_span_confirm",
                 "ja2_save_laptop_span", "ja2_save_laptop_span_checked"}
        names.update({"ja2_save_world_item_encode", "ja2_save_world_item_decode"})
        names.update("ja2_save_candidate_" + op for op in (
            "begin", "open", "write", "seek", "prepare_close", "sync", "close", "review", "pair", "abort"))
        names.update("ja2_save_mail_" + op for op in ("count", "subject", "decode", "body"))
        buffers = {"ja2_save_read", "ja2_save_elements"}
        headers = {"ja2_save_header_route", "ja2_save_quick_load", "ja2_save_fade_pause", "ja2_save_retry_schedules", "ja2_save_failure_route",
                   "ja2_save_read_header", "ja2_save_scan", "ja2_save_slot", "ja2_save_hint", "ja2_save_select", "ja2_save_layout", "ja2_save_turn", "ja2_save_shortcut", "ja2_save_navigate", "ja2_save_header", "ja2_save_version"}
        self.assertEqual(adapters["LightEffects.cpp"], {"ja2_save_table_layout", "ja2_save_table_layout_confirm", "ja2_save_light_effects_read",
                                                       "ja2_save_write_map_light", "ja2_save_read_map_light"})
        names.update(parity.SAVE_DEALER_READERS)
        names.add("ja2_save_object_shell_read")
        names.update({"ja2_save_profile_table_read", "ja2_save_profile_inventory_read", "ja2_save_profile_opinions_read"})
        names.update({"ja2_save_soldier_table_read", "ja2_save_tactical_read",
                      "ja2_save_restore_file", "ja2_save_load_mail"})
        doors = {"ja2_save_map_doors_" + op for op in (
            "trash_table", "save_table", "load_table", "trash_status", "save_status", "load_status")}
        self.assertEqual(adapters["Keys.cpp"], parity.SAVE_TABLES | doors | {"ja2_save_keys_read"})
        self.assertEqual(adapters["SmokeEffects.cpp"], {"ja2_save_table_layout", "ja2_save_table_layout_confirm",
                                                       "ja2_save_legacy_smoke", "ja2_save_write_map_smoke", "ja2_save_read_map_smoke"})
        self.assertEqual(adapters["NPC.cpp"], {"ja2_save_npc_replacement", "ja2_save_npc_replacement_confirm",
                                               "ja2_save_npc_quotes", "ja2_save_npc_quotes_confirm",
                                               "ja2_save_expand_npc_script", "ja2_save_npc_quotes_write",
                                               "ja2_save_backup_quotes_write",
            "ja2_save_quote_block_read", "ja2_save_quote_slot_read", "ja2_save_replace_quotes_read", "ja2_save_main_quotes_read", "ja2_save_backup_quotes_read"})
        self.assertEqual(adapters["Civ Quotes.cpp"], {"ja2_save_civ_quotes_write"} | {"ja2_save_civ_quotes_read"})
        self.assertEqual(adapters["Strategic Mines LUA.cpp"],
                         {"ja2_save_mine_records", "ja2_save_mine_records_confirm", "ja2_save_mines_write",
                          "ja2_save_mine_list_read", "ja2_save_mines_read"})
        self.assertEqual(adapters["Quests.cpp"], {"ja2_save_knowledge_bytes", "ja2_save_knowledge_bytes_confirm",
                                                 "ja2_save_knowledge_write", "ja2_save_lua_write", "ja2_save_quests_read"})
        names.update({"ja2_save_opponents_read", "ja2_save_watched_read", "ja2_save_meanwhile_read", "ja2_save_prerandom_read"})
        names.update(("ja2_save_world_io", "ja2_save_object_write", "ja2_save_object_read", "ja2_save_dealer_item_write"))
        names.add("ja2_save_cursor_write")
        self.assertEqual(adapters["Arms Dealer Init.cpp"], {"ja2_save_dealer_write"})
        names.add("ja2_save_real_object_write")
        self.assertEqual(adapters["Air Raid.cpp"], {"ja2_save_air_raid_read"})
        self.assertEqual(adapters["Strategic Town Loyalty.cpp"], {"ja2_save_town_loyalty_read"})
        self.assertEqual(adapters["bullets.cpp"], {"ja2_save_bullet_write"} | {"ja2_save_bullets_read"})
        self.assertEqual(adapters["Explosion Control.cpp"], {"ja2_save_explosion_write"} | {"ja2_save_explosions_read"})
        self.assertEqual(adapters["TeamTurns.cpp"], {"ja2_save_team_turn_write"} | {"ja2_save_team_turns_read"})
        self.assertEqual(adapters["Creature Spreading.cpp"], {"ja2_save_creature_write"} | {"ja2_save_creatures_read"})
        self.assertEqual(adapters["Strategic AI.cpp"], {"ja2_save_strategic_ai_write"})
        self.assertEqual(adapters["BobbyRMailOrder.cpp"], {"ja2_save_orders_write", "ja2_save_bobby_orders_read"})
        self.assertEqual(adapters["PostalService.cpp"], {"ja2_save_shipping_write", "ja2_save_postal_list_read"})
        self.assertEqual(adapters["SaveLoadGame.cpp"], (names - {"ja2_save_strategic_ai_span_187"}) | {"ja2_save_world_map_item"}
                         | {"ja2_save_map_nested_" + op for op in ("lbe", "placement", "stack", "object", "inventory")})
        self.assertIn("ja2_save_strategic_ai_span_187", parity.PROFILES["save"]["symbols"])
        self.assertEqual(adapters["SaveLoadScreen.cpp"], headers | {"ja2_save_autosave_slots_write"} | {"ja2_save_autosave_slots_read"})
        self.assertEqual(adapters["ASD.cpp"], {"ja2_save_asd_write", "ja2_save_asd_read"})
        self.assertEqual(parity.PROFILES["save"]["symbols_by_adapter"]["Game Events.cpp"], {"ja2_save_strategic_events_read"})
        self.assertEqual(adapters["Rebel Command.cpp"], {"ja2_save_rebel_write", "ja2_save_refresh_missions_read", "ja2_save_rebel_read"})
        self.assertEqual(adapters["MilitiaIndividual.cpp"], {"ja2_save_individual_militia_write", "ja2_save_militia_record_write", "ja2_save_individual_militia_read", "ja2_save_militia_record_read"})
        self.assertEqual(adapters["DynamicDialogue.cpp"], {"ja2_save_dynamic_dialogue_write", "ja2_save_dynamic_dialogue_read"})
        self.assertEqual(adapters["PMC.cpp"], {"ja2_save_pmc_write", "ja2_save_pmc_read"})
        self.assertEqual(adapters["CampaignStats.cpp"], {"ja2_save_campaign_stats_write", "ja2_save_incident_stats_write", "ja2_save_incident_stats_read", "ja2_save_campaign_stats_read"})
        self.assertEqual(adapters["mercs.cpp"], {"ja2_save_merc_availability_write"} | {"ja2_save_merc_availability_read"})
        self.assertEqual(adapters["LuaInitNPCs.cpp"], {"ja2_save_lua_globals_write"} | {"ja2_save_lua_globals_read"})
        self.assertEqual(adapters["email.cpp"], parity.LAPTOP_ADAPTERS["email.cpp"] | {"ja2_save_email_data_write"} | {"ja2_save_email_versions_read"})
        self.assertEqual(adapters["Map Screen Interface Map.cpp"], {"ja2_map_screen", "ja2_save_hidden_towns_write"} | {"ja2_save_hidden_towns_read"})
        self.assertEqual(adapters["BriefingRoom_Data.cpp"], {"ja2_save_briefing_write"} | {"ja2_save_briefing_read"})
        self.assertEqual(adapters["Encyclopedia_new.cpp"], {"ja2_save_encyclopedia_write"} | {"ja2_save_encyclopedia_read"})
        self.assertEqual(adapters["BufferMan.cpp"], buffers)
        cpp = cache.engine_options("SAVE", "cpp")
        rust = cache.engine_options("SAVE", "rust")
        backends.check_pair(cpp, rust, "SAVE")
        messages = {"ja2_save_message_" + op for op in (
            "plan", "length", "decode", "encode", "write", "range", "push", "age_line", "start_y",
            "count_begin", "line_y", "resume", "quote_expired", "display")}
        scroll = {"ja2_save_message_scroll"}
        self.assertEqual(adapters["message.cpp"], messages | {"ja2_save_map_messages_read"})
        self.assertEqual(parity.PROFILES["save"]["symbols_by_adapter"]["Map Screen Interface Bottom.cpp"], scroll)
        ledger = {"ja2_save_ledger_count", "ja2_save_ledger_last"}
        history = {"ja2_save_history_encode", "ja2_save_history_decode", "ja2_save_history_page"} | ledger
        finance = {"ja2_save_finance_encode", "ja2_save_finance_decode", "ja2_save_finance_page",
                        "ja2_save_finance_scan", "ja2_save_finance_sum", "ja2_save_finance_debits",
                        "ja2_save_posting", "ja2_save_cash_pack", "ja2_save_cash_unpack"} | ledger
        self.assertEqual(adapters["history.cpp"], history)
        self.assertEqual(adapters["finances.cpp"], finance)
        dossier = {"ja2_save_dossier_" + op for op in ("encode", "decode", "unread")}
        self.assertEqual(adapters["files.cpp"], dossier | ({"ja2_laptop_reader_" + op for op in ("select", "turn", "buttons")}
                           | {"ja2_laptop_document_" + op for op in ("add", "read", "clear", "head", "next")}
                           | {"ja2_laptop_shelf_" + op for op in ("push", "find", "initial", "clear")}
                           | {"ja2_laptop_archive_insert", "ja2_laptop_archive_row", "ja2_laptop_archive_region"}
                           | {"ja2_laptop_catalog_event", "ja2_laptop_catalog_valid"}
                           | {"ja2_laptop_paper_adjust", "ja2_laptop_paper_measure"}))
        groups = {"ja2_save_group_" + op for op in ("capacity", "allocate", "mark")}
        groups.update("ja2_save_movement_" + op for op in ("encode", "decode", "layout", "write"))
        groups.update({"ja2_save_movement_groups_read", "ja2_save_player_group_read",
                       "ja2_save_enemy_group_read", "ja2_save_waypoints_read"})
        self.assertEqual(adapters["Strategic Movement.cpp"], groups)
        squads = {"ja2_save_squad_" + op for op in ("encode", "decode", "order")}
        squads.update("ja2_save_roster_" + op for op in ("slots", "rows", "sector"))
        squads.add("ja2_save_squads_read")
        self.assertEqual(adapters["Squads.cpp"], squads)
        vehicles = {"ja2_save_vehicle_" + op for op in (
            "encode", "decode", "count", "slot", "groups", "write", "movement_write")}
        vehicles.update({"ja2_save_vehicles_read", "ja2_save_legacy_vehicle_groups_read",
                         "ja2_save_pending_vehicle_groups_read"})
        self.assertEqual(adapters["Vehicles.cpp"], vehicles | {"ja2_save_obsolete_vehicles_read"})
        patrol = {"ja2_save_patrol_" + op for op in ("slots", "encode", "count", "group", "node", "write")}
        patrol.add("ja2_save_militia_paths_read")
        self.assertEqual(adapters["MilitiaSquads.cpp"], patrol)
        schedule = {"ja2_save_schedule_" + op for op in (
            "list_read", "load", "load_retry", "load_confirm", "publication", "publication_confirm",
            "write", "order", "pair", "morning", "awake", "empty")}
        self.assertEqual(adapters["Scheduling.cpp"], schedule)
        sector_list = {"ja2_save_sector_" + op for op in ("encode", "decode", "search", "write")}
        sector_flags = {"ja2_save_sector_" + op for op in ("index", "search", "flags", "visit", "file", "file_confirm")} | {"ja2_save_map_temp_write"}
        sector_flags.update("ja2_save_map_" + op for op in ("next", "visit", "load", "add", "retrieve"))
        sector_flags.update({"ja2_save_map_corpses_" + op for op in ("save", "load", "append", "sector_save", "sector_load")})
        sector_flags.update("ja2_save_sector_flow_" + op for op in ("save", "load", "get", "get_at", "set", "set_at"))
        sector_flags.update("ja2_save_sector_transfer_" + op for op in ("movable", "world", "objects", "reach", "load"))
        sector_flags.update("ja2_save_npc_temp_" + op for op in ("profiles", "init", "save", "load", "change"))
        sector_flags.update("ja2_save_map_items_" + op for op in ("save", "load", "count", "restore", "flush"))
        self.assertEqual(adapters["Queen Command.cpp"], sector_list | {"ja2_save_underground_read"})
        self.assertEqual(adapters["strategicmap.cpp"], {"ja2_save_strategic_info_read"})
        self.assertEqual(adapters["Tactical Save.cpp"], sector_flags)
        self.assertEqual(adapters["Soldier Init List.cpp"], {"ja2_save_placement_" + op for op in
                         ("init", "kill", "add", "remove", "basic", "load")} |
                         {"ja2_save_order_" + op for op in
                          ("count", "sort", "original", "alternate", "profile16", "profile8")} |
                         {"ja2_save_links_" + op for op in ("save", "legacy", "enemy", "civilian", "look")})
        self.assertEqual(adapters["Enemy Soldier Save.cpp"],
                         {"ja2_save_preserved_" + op for op in ("enemy", "civilian", "count")})
        self.assertEqual(adapters["Handle Items.cpp"], {"ja2_save_pool_query_" + op for op in
                         ("class", "index", "any", "all", "structure", "height", "lookup", "ground", "roof")}
                         | {"ja2_save_pool_access_" + op for op in
                            ("exists", "type", "marbles", "count", "visible", "display", "pickup")}
                         | {"ja2_save_pool_visibility_" + op for op in
                            ("look", "reveal", "loop", "obscured", "on", "hidden", "adjust")}
                         | {"ja2_save_pool_graphic_" + op for op in ("add", "remove", "loop", "handle", "toggle")}
                         | {"ja2_save_pool_move_" + op for op in ("clear", "unburied", "remove", "transfer", "drag")}
                         | {"ja2_save_pool_insert_" + op for op in ("start", "finish", "add", "indexed", "internal")}
                         | {"ja2_save_pool_locator_" + op for op in
                            ("set", "callback", "free", "recount", "add", "remove", "handle")})
        self.assertEqual(adapters["World Items.cpp"], {"ja2_save_world_store_" + op for op in
                         ("find", "contains", "add", "remove", "update", "clear", "amount", "prune")}
                         | {"ja2_save_world_slots_" + op for op in ("free", "used", "resize", "add", "remove")}
                         | {"ja2_save_world_map_" + op for op in ("panic", "save", "terrorists", "queen", "refresh", "load")}
                         | {"ja2_save_world_bombs_" + op for op in
                            ("free", "used", "add", "remove", "remove_item", "find", "buried", "tripwire")})
        self.assertEqual(adapters["worldman.cpp"], {"ja2_save_map_replay_roof", "ja2_save_map_replay_on_roof"})
        self.assertEqual(adapters["SaveLoadMap.cpp"], {"ja2_save_map_revealed_" + op
                         for op in ("save", "load", "set_bit", "apply", "capture")}
                         | {"ja2_save_map_apply_" + op for op in (
                             "blood", "add_mine", "remove_mine", "damage", "decal", "window", "openable")}
                         | {"ja2_save_map_replay_load"}
                         | {"ja2_save_map_rewrite_graphic", "ja2_save_map_rewrite_openable"}
                         | {"ja2_save_map_record_" + op for op in (
                             "add_struct", "add_object", "remove_object", "remove_struct", "remove_roof", "remove_on_roof",
                             "mines", "remove_mine", "sector_add_struct", "sector_add_object",
                             "sector_remove_struct", "sector_remove_object", "exit_grid", "openable", "window")}
                         | {"ja2_save_map_cache_" + op for op in ("enable", "get", "open", "write", "close", "save")})
        cursor = {"ja2_save_cursor_source"}
        self.assertEqual(adapters["Interface Items.cpp"], cursor | {"ja2_save_item_cursor_read"})
        physics = {"ja2_save_physics_step", "ja2_save_physics_write"}
        self.assertEqual(adapters["physics.cpp"], physics | {"ja2_save_physics_read"})
        leave = {"ja2_save_leave_action", "ja2_save_leave_write", "ja2_save_leave_fields_read", "ja2_save_leave_list_read"}
        self.assertEqual(parity.PROFILES["save"]["symbols_by_adapter"]["Merc Contract.cpp"], {"ja2_save_renewal_write", "ja2_save_renewals_read"})
        self.assertEqual(parity.PROFILES["save"]["symbols_by_adapter"]["Map Screen Interface.cpp"], leave)
        inventory = {"ja2_save_pool_write", "ja2_save_pool_read", "ja2_save_pool_extent", "ja2_save_late_pool", "ja2_save_held_pool", "ja2_save_pool_capture", "ja2_save_inventory_slots", "ja2_save_pool_read_plan",
                     "ja2_save_pool_pages_encode", "ja2_save_pool_pages_decode",
                     "ja2_save_pool_count_encode"}
        self.assertEqual(adapters["Map Screen Interface Map Inventory.cpp"], inventory)
        for symbol in names | headers | buffers | messages | scroll | history | finance | dossier | groups | squads | vehicles | patrol | schedule | parity.SAVE_KNOWLEDGE_WRITERS | sector_list | sector_flags | doors | inventory | leave | physics | cursor | parity.SAVE_DIVISION_WRITERS | set(parity.SAVE_ARCHIVE_WRITERS.values()) | parity.SAVE_STATS_WRITERS | parity.SAVE_HISTORY_READERS | parity.SAVE_MISSION_READERS | parity.SAVE_MAPSTATE_READERS | {"ja2_save_keys_read"} | set(parity.SAVE_CAMPAIGN_WRITERS.values()) | set(parity.SAVE_CAMPAIGN_READERS.values()) | set(parity.SAVE_COMBAT_READERS.values()) | set(parity.SAVE_STRATEGIC_READERS.values()):
            self.assertEqual(backends.provider(symbol), "libja2_save_ffi.a")
            self.assertIn("observed", calls.status_test(symbol))
        profile = parity.PROFILES["save"]
        entries = [{"file": source, "output": f"CMakeFiles/{target}.dir/{source}.o"}
                   for source in profile["adapters"]
                   for target in (profile["engine_targets"][source], "p710_engine_renderer_compile")]
        entries.append({"file": profile["test"]})
        entries.extend({"file": name} for name in profile["extra_tests"])
        selected = dict(parity.adapter_commands(entries, profile, False))
        self.assertEqual(selected["SaveLoadGame.cpp"], entries[0])
        with self.assertRaises(RuntimeError):
            list(parity.adapter_commands(entries[1:], profile, False))

    def test_message_wire_counts(self):
        name = "ja2_save_message_decode"
        row = calls.parse(f"{name} 3 0 3 2\n", {name})[name]
        self.assertEqual((row["zeit_ungleich_null"], row["fuellbytes_ungleich_null"]), (3, 2))
        for sample in ("3 0", "3 0 0", "3 0 4 0", "3 0 0 4", "3 0 0 0 0"):
            with self.assertRaises(RuntimeError):
                calls.parse(f"{name} {sample}\n", {name})

    def test_file_publication_counts(self):
        name = "ja2_file_publish"
        row = calls.parse(f"{name} 7 0 3 2 2\n", {name})[name]
        self.assertEqual((row["eingetragen"], row["fehlend"], row["doppelt"]), (3, 2, 2))
        for sample in ("7 0", "7 0 3 2", "7 0 3 2 0", "7 0 3 2 3"):
            with self.assertRaises(RuntimeError):
                calls.parse(f"{name} {sample}\n", {name})

    def test_file_query_counts(self):
        for name, total, fields in (("ja2_file_query", 21, "1 2 3 4 5 6"), ("ja2_file_query_result", 18, "3 4 5 6")):
            row = calls.parse(f"{name} {total} 0 {fields}\n", {name})[name]
            self.assertEqual((row["position"], row["groesse"], row["ende"], row["zeile"]), (3, 4, 5, 6))
            for sample in (f"{total} 0 {fields} 0", f"{total+1} 0 {fields}", f"{total-1} 0 {fields}"):
                with self.assertRaises(RuntimeError):
                    calls.parse(f"{name} {sample}\n", {name})

    def test_file_search_counts(self):
        for name, fields, last in (("ja2_file_find", "2 4 3 1 0", "abbruch"),
                                   ("ja2_file_sound_search", "0 6 3 1", "ersatz")):
            row = calls.parse(f"{name} 10 0 {fields}\n", {name})[name]
            self.assertEqual(row[last], int(fields[-1]))
            for sample in (f"10 0 {fields} 0", f"11 0 {fields}", f"9 0 {fields}"):
                with self.assertRaises(RuntimeError):
                    calls.parse(f"{name} {sample}\n", {name})

    def test_input_parts_counts(self):
        resource, bind = ("ja2_input_gui_" + name for name in ("resource", "bind_icon"))
        names = {resource, bind}
        rows = calls.parse(f"{resource} 10 0 1 2 3 4\n{bind} 13 0 0 0 0 13 0\n", names)
        self.assertEqual(rows[resource]["symbol_freigeben"], 4)
        calls.check_parts_rows(rows, gallery=True)
        for name, field, value in ((resource, "status_abweichend", 1), (bind, "status_abweichend", 1),
                                   (bind, "extern", 12), (bind, "aufrufe", 14)):
            with self.assertRaises(RuntimeError):
                calls.check_parts_rows(rows | {name: rows[name] | {field: value}}, gallery=True)
        calls.check_parts_rows(calls.parse(f"{resource} 0 0 0 0 0 0\n{bind} 0 0 0 0 0 0 0\n", names), gallery=False)

    def test_input_style_counts(self):
        style, create = ("ja2_input_gui_" + name for name in ("style", "create"))
        rows = calls.parse(f"{style} 18 0 3 1 1 1 1 1 1 1 1 1 1 1 1 1 2\n{create} 4 0 1 0 2 1\n",
                           {style, create})
        calls.check_style_rows(rows, panel=True)
        for name, field, value in ((style, "status_abweichend", 1), (create, "status_abweichend", 1),
                                   (style, "initial", 5), (style, "initial", 2), (create, "bildtext", 1),
                                   (style, "rahmentext", 2), (style, "bildtext", 0)):
            with self.assertRaises(RuntimeError):
                calls.check_style_rows(rows | {name: rows[name] | {field: value}}, panel=True)

    def test_input_canvas_counts(self):
        draw, forced, paint = ("ja2_input_gui_" + name for name in ("draw", "forced", "paint"))
        rows = calls.parse(f"{draw} 15 0 1 4 2 6 1 1\n{forced} 5 0 3 2\n{paint} 10 0 1 0 0 1 8\n",
                           {draw, forced, paint})
        calls.check_canvas_rows(rows, panel=True)
        for name, field in ((draw, "status_abweichend"), (forced, "status_abweichend"), (draw, "bild"),
                            (draw, "rahmen"), (paint, "gezeichnet")):
            with self.assertRaises(RuntimeError):
                calls.check_canvas_rows(rows | {name: rows[name] | {field: rows[name][field] + 1}}, panel=True)
        empty = calls.parse(f"{draw} 0 0 0 0 0 0 0 0\n{forced} 0 0 0 0\n{paint} 0 0 0 0 0 0 0\n",
                            {draw, forced, paint})
        calls.check_canvas_rows(empty, panel=False)
        with self.assertRaises(RuntimeError):
            calls.check_canvas_rows(empty, panel=True)

    def test_input_caption_counts(self):
        ink, wrap, line = ("ja2_input_gui_" + name for name in ("ink", "wrap", "line"))
        rows = calls.parse(f"{ink} 21 0 1 4 2 3 6 5\n{wrap} 16 0 0 7 6 3\n{line} 3 0\n", {ink, wrap, line})
        calls.check_caption_rows(rows, panel=True)
        self.assertEqual((rows[ink]["rgb"], rows[wrap]["ausgabe"]), (6, 3))
        for name, field in ((ink, "status_abweichend"), (wrap, "status_abweichend"), (wrap, "ungueltig"),
                            (line, "aufrufe"), (ink, "aufrufe")):
            with self.assertRaises(RuntimeError):
                calls.check_caption_rows(rows | {name: rows[name] | {field: int(not rows[name][field])}}, panel=True)


    def test_input_flow_counts(self):
        flow, release, press, leave, sound = ("ja2_input_gui_" + name for name in
                                             ("flow", "release", "press", "leave", "sound"))
        rows = calls.parse(f"{flow} 23 0 1 4 2 3 4 2 1 6 0\n{release} 6 0 2 3 1\n"
                           f"{press} 4 0\n{leave} 2 0\n{sound} 1 0\n", {flow, release, press, leave, sound})
        calls.check_flow_rows(rows, panel=True)
        self.assertEqual((rows[flow]["klick"], rows[release]["aussen"]), (2, 1))
        for name, field in ((flow, "status_abweichend"), (release, "status_abweichend"), (flow, "ungueltig"),
                            (flow, "klick"), (press, "aufrufe"), (leave, "aufrufe"), (sound, "aufrufe"),
                            (release, "aufrufe")):
            with self.assertRaises(RuntimeError):
                calls.check_flow_rows(rows | {name: rows[name] | {field: int(not rows[name][field])}}, panel=True)


    def test_input_sweep_counts(self):
        sweep, vacancy = "ja2_input_gui_sweep", "ja2_input_gui_vacancy"
        rows = calls.parse(f"{sweep} 10 0 1 4 2 3 0\n{vacancy} 5 0 1 4\n", {sweep, vacancy})
        calls.check_sweep_rows(rows, panel=True)
        self.assertEqual((rows[sweep]["wartet"], rows[vacancy]["frei"]), (3, 4))
        for name, changes in ((sweep, {"fertig": 0}), (vacancy, {"frei": 0}), (sweep, {"ungueltig": 1})):
            for change in (changes, {"status_abweichend": 1}):
                with self.assertRaises(RuntimeError):
                    calls.check_sweep_rows(rows | {name: rows[name] | change}, panel=True)
        with self.assertRaises(RuntimeError):
            calls.parse(f"{sweep} 5 0 1 4 1 0 0\n", {sweep})


    def test_input_picture_counts(self):
        add, drop, swap = ("ja2_input_gui_picture_" + op for op in ("add", "drop", "swap"))
        rows = calls.parse(f"{add} 9 0 1 4 2 2\n{drop} 10 0 1 2 3 2 2\n{swap} 3 0 0 1 2\n", {add, drop, swap})
        calls.check_picture_rows(rows, panel=True)
        self.assertEqual((rows[add]["alias"], rows[drop]["loesen"], rows[swap]["freigabe"]), (2, 3, 2))
        for name, changes in ((add, {"besitz": 0}), (drop, {"loeschen": 0}), (swap, {"status_abweichend": 1})):
            for change in (changes, {"status_abweichend": 1}):
                with self.assertRaises(RuntimeError):
                    calls.check_picture_rows(rows | {name: rows[name] | change}, panel=True)
        with self.assertRaises(RuntimeError):
            calls.parse(f"{drop} 6 0 1 1 1 1 1\n", {drop})


    def test_input_decoration_counts(self):
        overlay, pixels, tiles = ("ja2_input_gui_" + op for op in ("overlay", "pixels", "tiles"))
        rows = calls.parse(f"{overlay} 9 0 4 2 3\n{pixels} 6 0 1 2 3\n{tiles} 2 0\n", {overlay, pixels, tiles})
        calls.check_decor_rows(rows, panel=True)
        for name, changes in ((overlay, {"aufrufe": 0}), (pixels, {"schatten": 1}),
                              (pixels, {"schraffur": 4}), (tiles, {"aufrufe": 0})):
            for change in (changes, {"status_abweichend": 1}):
                with self.assertRaises(RuntimeError):
                    calls.check_decor_rows(rows | {name: rows[name] | change}, panel=True)
        with self.assertRaises(RuntimeError):
            calls.parse(f"{overlay} 4 0 1 2 3\n", {overlay})


    def test_input_control_counts(self):
        control, paint, place = ("ja2_input_gui_" + op for op in ("control", "paint", "place"))
        rows = calls.parse(f"{control} 15 0 1 2 3 4 5\n{paint} 10 0 0 0 1 5 4\n{place} 3 0 1 2\n",
                           {control, paint, place})
        self.assertEqual((rows[control]["entfernen"], rows[paint]["gezeichnet"], rows[place]["gueltig"]), (5, 4, 2))
        calls.check_control_rows(rows, panel=True)
        for name, sample in ((control, "7 0 2 1 1 1 1"), (paint, "4 0 1 1 1 1"), (place, "1 0 1 1 0")):
            with self.assertRaises(RuntimeError):
                calls.parse(f"{name} {sample}\n", {name})
        for name, fields in ((control, ("entfernen",)), (paint, ("pruefen", "gezeichnet")), (place, ("gueltig",))):
            for field in ("status_abweichend", *fields):
                changed = rows[name] | {field: int(field == "status_abweichend")}
                with self.assertRaises(RuntimeError):
                    calls.check_control_rows(rows | {name: changed}, panel=True)


    def test_input_registry_counts(self):
        register, mutate = "ja2_input_register", "ja2_input_mutate"
        rows = calls.parse(f"{register} 4 0 0 4\n{mutate} 12 0 3 2 4 1 0 2\n", {register, mutate})
        self.assertEqual((rows[register]["vergeben"], rows[mutate]["hilfe"], rows[mutate]["verschieben"]), (4, 4, 2))
        calls.check_registry_rows(rows, panel=True)
        for name, sample in ((register, "5 0 1 3"), (mutate, "8 0 2 2 2 1 1"), (mutate, "8 0 2 2 2 1 1 1")):
            with self.assertRaises(RuntimeError):
                calls.parse(f"{name} {sample}\n", {name})
        for name, fields in ((register, ("vergeben", "abgelehnt")), (mutate, ("aktivieren", "sperren"))):
            for field in ("status_abweichend", *fields):
                changed = rows[name] | {field: int(field in ("status_abweichend", "abgelehnt"))}
                with self.assertRaises(RuntimeError):
                    calls.check_registry_rows(rows | {name: changed}, panel=True)

    def test_input_pick_counts(self):
        pick, notice, cursor = "ja2_input_pick", "ja2_input_notice", "ja2_input_cursor"
        rows = calls.parse(f"{pick} 7 0 0 3 0 4\n{notice} 9 0 2 1 1 5\n{cursor} 2 0 1 0 1\n",
                           {pick, notice, cursor})
        self.assertEqual((rows[pick]["ziel"], rows[notice]["bewegung"], rows[cursor]["sofort"]), (3, 5, 1))
        calls.check_pick_rows(rows, panel=True)
        for name, sample in ((pick, "4 0 2 2 0"), (notice, "5 0 2 1 1 0"), (cursor, "2 0 2 1 0")):
            with self.assertRaises(RuntimeError):
                calls.parse(f"{name} {sample}\n", {name})
        for name, fields in ((pick, ("ziel", "cursor")), (notice, ("betreten", "bewegung", "verlassen")), (cursor, ())):
            for field in ("status_abweichend", *fields):
                changed = rows[name] | {field: int(field == "status_abweichend")}
                with self.assertRaises(RuntimeError):
                    calls.check_pick_rows(rows | {name: changed}, panel=True)

    def test_input_help_counts(self):
        control, frame = "ja2_input_help", "ja2_input_help_frame"
        self.assertEqual(calls.status_test(control), "!help_calls::control(op, delay, show, requested, observed)")
        self.assertEqual(calls.status_test(frame),
                         "!help_calls::frame(now, previous, flags, timer, buttons, show, highlights, text, observed)")
        rows = calls.parse(f"{control} 8 0 1 4 2 0 0 1\n{frame} 4 0 1 2 1\n", {control, frame})
        self.assertEqual((rows[control]["reset"], rows[control]["init"]), (4, 1))
        self.assertEqual((rows[frame]["timer"], rows[frame]["zeichnen"]), (2, 1))
        calls.check_help_rows(rows, panel=True)
        for name, sample in ((control, "8 0 1 4 2 0 1"), (control, "8 0 1 4 2 0 1 1"),
                             (frame, "4 0 2 2"), (frame, "4 0 2 2 1")):
            with self.assertRaises(RuntimeError):
                calls.parse(f"{name} {sample}\n", {name})
        for name, field in ((control, "reset"), (control, "init"), (frame, "timer"), (frame, "zeichnen"),
                            (control, "status_abweichend"), (frame, "status_abweichend")):
            changed = rows[name] | {field: int(field == "status_abweichend")}
            with self.assertRaises(RuntimeError):
                calls.check_help_rows(rows | {name: changed}, panel=True)

    def test_input_region_counts(self):
        plan, button = "ja2_input_region", "ja2_input_region_button"
        self.assertEqual(calls.status_test(plan), "!region_calls::plan(pointer, target, action, observed)")
        self.assertEqual(calls.status_test(button), "!region_calls::button(plan, enabled, button_flag, callback, observed)")
        rows = calls.parse(f"{plan} 7 0 2 5\n{button} 4 0 2 1 1\n", {plan, button})
        self.assertEqual((rows[plan]["gesperrt"], rows[plan]["erlaubt"]), (2, 5))
        self.assertEqual((rows[button]["ohne"], rows[button]["gesetzt"], rows[button]["geloest"]), (2, 1, 1))
        calls.check_region_rows(rows, panel=True)
        for name, sample in ((plan, "7 0 2"), (plan, "7 0 2 4"), (button, "4 0 2 1"), (button, "4 0 2 1 2")):
            with self.assertRaises(RuntimeError):
                calls.parse(f"{name} {sample}\n", {name})
        for name, diff in ((plan, {"status_abweichend": 1}), (button, {"status_abweichend": 1}),
                           (plan, {"erlaubt": 3, "gesperrt": 4}),
                           (button, {"gesetzt": 0, "ohne": 3}), (button, {"geloest": 0, "ohne": 3})):
            with self.assertRaises(RuntimeError):
                calls.check_region_rows({**rows, name: rows[name] | diff}, panel=True)

    def test_input_confine_counts(self):
        key = "ja2_input_confine"
        rows = calls.parse(f"{key} 8 0 3 1 1 3\n", {key})
        calls.check_confine_rows(rows, clips=3)
        calls.check_confine_rows(calls.parse(f"{key} 0 0 0 0 0 0\n", {key}), clips=0)
        for field, value in (("status_abweichend", 1), ("setzen", 2), ("abfragen", 2)):
            with self.assertRaises(RuntimeError):
                calls.check_confine_rows({key: rows[key] | {field: value}}, clips=3)
        with self.assertRaises(RuntimeError):
            calls.parse(f"{key} 9 0 3 1 1 3\n", {key})

    def test_input_coords_counts(self):
        window, project, logical = ("ja2_input_" + key for key in ("window", "project", "logical"))
        rows = calls.parse(f"{window} 8 0 1 4 2 1\n{project} 6 0 1 3 2\n{logical} 6 0 4 2\n",
                           {window, project, logical})
        calls.check_coords_rows(rows, clips=2)
        for name, field, value in ((window, "status_abweichend", 1), (project, "status_abweichend", 1),
                                   (logical, "status_abweichend", 1), (window, "start", 0), (window, "position", 3),
                                   (project, "begrenzt", 0), (logical, "punkt", 5), (window, "auslesen", 1),
                                   (project, "ecken", 1), (logical, "rechteck", 1)):
            with self.assertRaises(RuntimeError):
                calls.check_coords_rows(rows | {name: rows[name] | {field: value}}, clips=2)
        with self.assertRaises(RuntimeError):
            calls.check_coords_rows(rows, clips=3)

    def test_input_focus_counts(self):
        name = "ja2_input_focus"
        row = calls.parse(f"{name} 18 0 9 2 0 2 3 1 0 1\n", {name})[name]
        self.assertEqual((row["pruefen"], row["verlust"], row["abschalten"]), (9, 2, 1))
        for sample in ("18 0 9 2 0 2 3 1 0", "16 0 9 2 0 2 3 1 0 1"):
            with self.assertRaises(RuntimeError):
                calls.parse(f"{name} {sample}\n", {name})

    def test_input_ring_counts(self):
        name = "ja2_input_queue"
        fields = "1 2 3 4 5 6 7 8"
        row = calls.parse(f"{name} 36 0 {fields}\n", {name})[name]
        self.assertEqual((row["einreihen"], row["maus"], row["platz"]), (1, 5, 8))
        for sample in (f"36 0 {fields} 0", f"37 0 {fields}", f"35 0 {fields}", "36 0 36"):
            with self.assertRaises(RuntimeError):
                calls.parse(f"{name} {sample}\n", {name})

    def test_file_io_counts(self):
        name = "ja2_file_begin_io"
        data = calls.parse(f"{name} 7 0 3 2\n", {name})
        self.assertEqual((data[name]["lesen"], data[name]["schreiben"]), (3, 2))
        for sample in ("7 0", "7 0 3", "7 0 5 3", "7 0 3 2 0"):
            with self.assertRaises(RuntimeError):
                calls.parse(f"{name} {sample}\n", {name})

    def test_fileman_backends(self):
        names = {f"ja2_file_{op}" for op in ("open", "begin_io", "finish_io", "query", "query_result")}
        names.update(f"ja2_file_{op}" for op in ("publish", "remove", "contains", "invalidate", "pop"))
        paths = {f"ja2_file_{op}" for op in ("find", "date", "join", "sound_search", "size")}
        adapters = backends.all_adapters(parity.PROFILES)
        self.assertEqual(adapters["FileManIO.cpp"], names)
        self.assertEqual(adapters["NativeFileMan.cpp"], paths)
        names.update(paths)
        self.assertEqual(parity.PROFILES["fileman"]["symbols"], names)
        cpp = cache.engine_options("FILEMAN", "cpp")
        rust = cache.engine_options("FILEMAN", "rust")
        backends.check_pair(cpp, rust, "FILEMAN")
        for symbol in names:
            self.assertEqual(backends.provider(symbol), "foundation/libja2_file_ffi.a")
            self.assertIn("observed", calls.status_test(symbol))

    def test_media_references_in_both_decoders(self):
        names = {"ja2_audio_media_read", "ja2_audio_media_seek"}
        adapters = backends.all_adapters(parity.PROFILES)
        movie = {"ja2_audio_movie_" + key for key in ("layout", "cadence", "time", "step")}
        self.assertEqual(adapters["NativeVideoDecoder.cpp"], names | movie)
        decode = {"ja2_audio_decode_" + key for key in ("frame", "limit", "pcm", "step", "read")}
        self.assertEqual(adapters["NativeAudioDecoder.cpp"], names | decode)
        for source in ("NativeVideoDecoder.cpp", "NativeAudioDecoder.cpp"):
            self.assertIn(source, backends.MEMBERS)
        for name in names | movie | decode:
            self.assertEqual(backends.provider(name), "foundation/libja2_audio_ffi.a")
            self.assertIn("observed", calls.status_test(name))

    def test_audio_voice_rows(self):
        def row(name, **counts):
            values = dict.fromkeys(calls.ACTION_FIELDS["ja2_audio_" + name], 0) | counts
            return dict(values, aufrufe=sum(values.values()), status_abweichend=0)
        live = {"ja2_audio_control": row("control", aktiv=1),
                "ja2_audio_select": row("select", fertig=2, zufall=3),
                "ja2_audio_history": row("history", entfernen=6, speichern=4, lesen=1),
                "ja2_audio_settings": {"aufrufe": 6},
                "ja2_audio_cache_change": {"zufallsstopp": 384}}
        silent = live | {"ja2_audio_history": row("history"), "ja2_audio_settings": {"aufrufe": 0}}
        calls.check_voice_rows(live, True)
        calls.check_voice_rows(silent, False)
        for test, sound in ((silent, True), (live, False)):
            with self.assertRaises(RuntimeError):
                calls.check_voice_rows(test, sound)
        for name in calls.VOICE_EXPORTS:
            for field in live[name]:
                with self.assertRaises(RuntimeError):
                    calls.check_voice_rows(live | {name: live[name] | {field: live[name][field] + 1}}, True)
        for key, changed in (("settings", {"aufrufe": 5}), ("cache_change", {"zufallsstopp": 0}),
                             ("select", row("select", zufall=3)), ("control", row("control")),
                             ("history", row("history", entfernen=6, speichern=7))):
            with self.assertRaises(RuntimeError):
                calls.check_voice_rows(live | {"ja2_audio_" + key: changed}, True)

    def test_audio_cache_rows(self):
        def rows(sound):
            result = {}
            for key, values in {"key": {}, "change": {"eintrag": 1, "start": 2},
                                "admit": {"cache": 1, "gesamt": 1, "platz": 1, "aufnehmen": 1},
                                "rule": {"spielen": 2}}.items():
                name = "ja2_audio_cache_" + key
                fields = {k: values.get(k, 0) if sound else 0 for k in calls.ACTION_FIELDS.get(name, ())}
                if key == "change":
                    fields["zufallsstopp"] = 128
                result[name] = dict(fields, aufrufe=sum(fields.values()) if fields else int(sound), status_abweichend=0)
            return result
        live, silent = rows(True), rows(False)
        calls.check_audio_rows(live, None)
        calls.check_cache_rows(live, True)
        calls.check_cache_rows(silent, False)
        with self.assertRaises(RuntimeError):
            calls.check_cache_rows(silent, True, cold=True)
        stream = silent | {"ja2_audio_cache_rule": silent["ja2_audio_cache_rule"] | {"gesamt": 7, "aufrufe": 7}}
        calls.check_cache_rows(stream, True, cold=True)
        with self.assertRaises(RuntimeError):
            calls.check_cache_rows(stream, True)
        with self.assertRaises(RuntimeError):
            calls.check_cache_rows(stream, False, cold=True)
        admit = live["ja2_audio_cache_admit"]
        calls.check_cache_rows(live | {"ja2_audio_cache_admit":
                                         admit | {"verdraengen": 1, "gesamt": 2, "platz": 2, "aufrufe": 7}}, True)
        for field in ("platz", "gesamt", "aufnehmen", "ungueltig"):
            changed = admit | {field: admit[field] + 1, "aufrufe": 5}
            with self.assertRaises(RuntimeError):
                calls.check_cache_rows(live | {"ja2_audio_cache_admit": changed}, True)
        for name, row in live.items():
            for field in row:
                with self.assertRaises(RuntimeError):
                    calls.check_cache_rows(live | {name: row | {field: row[field] - 1}}, True)
            with self.assertRaises(RuntimeError):
                calls.check_cache_rows({k: r for k, r in live.items() if k != name}, True)
        for key, field in (("change", "zufallsstopp"), ("admit", "cache"), ("rule", "spielen")):
            name = "ja2_audio_cache_" + key
            row = silent[name]
            with self.assertRaises(RuntimeError):
                calls.check_cache_rows(silent | {name: row | {field: row[field] + 1,
                                                            "aufrufe": row["aufrufe"] + 1}}, False)

    def test_audio_decoder_rows(self):
        rows = {}
        for key, fields in {
            "frame": dict(neu=1), "limit": {}, "pcm": dict(daten=1, leer=1),
            "step": dict(empfangen=2, wandeln=1, codecende=1, bereit=1, nachlauf=1),
            "read": dict(holen=2, kopieren=1, ende=1),
        }.items():
            name = "ja2_audio_decode_" + key
            row = dict.fromkeys(calls.ACTION_FIELDS.get(name, ()), 0)
            row.update(fields)
            rows[name] = dict(row, aufrufe=sum(row.values()) if fields else 2, status_abweichend=0)
        calls.check_decode_rows(rows, True)
        calls.check_audio_rows(rows, None)
        zero = {name: dict.fromkeys(row, 0) for name, row in rows.items()}
        calls.check_decode_rows(zero, False)
        for name, row in rows.items():
            for field in row:
                with self.subTest(name=name, field=field), self.assertRaises(RuntimeError):
                    calls.check_decode_rows(rows | {name: row | {field: row[field] + 1}}, True)
            with self.assertRaises(RuntimeError):
                calls.check_decode_rows(zero | {name: row}, False)
            with self.assertRaises(RuntimeError):
                calls.check_decode_rows({k: r for k, r in rows.items() if k != name}, True)
        for kind, good, bad in (("read", "kopieren", "fertig"), ("step", "bereit", "stillstand"),
                                ("frame", "neu", "weiter"), ("pcm", "daten", "ungueltig")):
            name = "ja2_audio_decode_" + kind
            changed = rows[name] | {good: 0, bad: rows[name][bad] + 1}
            with self.assertRaises(RuntimeError):
                calls.check_decode_rows(rows | {name: changed}, True)

    def test_media_activity_and_completeness(self):
        rows = {"ja2_audio_media_read": dict(aufrufe=5, lesen=4, ende=1, ungueltig=0, status_abweichend=0),
                "ja2_audio_media_seek": dict(aufrufe=4, setzen=2, groesse=2, ungueltig=0, status_abweichend=0)}
        calls.check_audio_rows(rows, None)
        for sound, video in ((True, False), (False, True), (True, True)):
            calls.check_media_rows(rows, sound=sound, video=video)
        with self.assertRaises(RuntimeError):
            calls.check_media_rows(rows, sound=False, video=False)
        zero = {name: dict.fromkeys(row, 0) for name, row in rows.items()}
        calls.check_media_rows(zero, sound=False, video=False)
        for key in rows:
            for field in rows[key]:
                changed = rows | {key: rows[key] | {field: rows[key][field] + 1}}
                with self.subTest(key=key, field=field), self.assertRaises(RuntimeError):
                    calls.check_media_rows(changed, sound=False, video=True)
            with self.assertRaises(RuntimeError):
                calls.check_media_rows(rows | {key: zero[key]}, sound=True, video=False)

    def test_playlist_packet_and_counters(self):
        def field(name):
            return bytes((len(name),)) + name

        def packet(probe):
            buf = bytearray()
            groups = [[] for _ in range(11)]
            for i, (group, stem) in enumerate(playlist._ORIGINAL):
                if i == 11 and not probe:
                    stem = "tensor B"
                base = b"MUSIC\\" + stem.encode()
                hit = i == 0 or i == 10 and probe or i == 11 and not probe
                buf.extend(field(base) + bytes((hit,)))
                if hit:
                    path = base + b".mp3"
                    buf.extend(field(path))
                    if group is not None:
                        groups[group].append(path)
            for i, folder in enumerate(playlist._FOLDERS):
                for n in range(100):
                    base = f"MUSIC\\{folder}_{n:02d}".encode()
                    hit = i == 10 and n in (0, 9, 10, 99)
                    buf.extend(field(base) + bytes((hit,)))
                    if hit:
                        path = base + (b".ogg" if n else b".wav")
                        buf.extend(field(path))
                        groups[i].append(path)
            for group in groups:
                buf.extend(struct.pack("<H", len(group)))
                for path in group:
                    buf.extend(path.ljust(64, b"\0"))
            return b"start" + buf + struct.pack("<I", len(buf)) + b"MUS1"

        for probe in (False, True):
            data = packet(probe)
            rest, stats = playlist.verify(data)
            with self.assertRaises(RuntimeError):
                playlist.verify(data, mod=True)
            self.assertEqual(rest, b"start")
            self.assertEqual(stats["listen"], [1, 0, 0, 0, int(not probe), 0, 0, 0, 0, 0, 4])
            self.assertEqual((stats["suchen"], stats["vorpruefung"], stats["nummeriert"]), (1116, probe, 4))
            self.assertEqual((stats["wav"], stats["ogg"], stats["mp3"]), (1, 3, 2 - probe))
            for idx in (5, 6, 6 + len(b"MUSIC\\menumix1"), data.index(b".mp3"), data.index(b"_09"),
                        len(data) - 9 - 256, len(data) - 9, len(data) - 8, len(data) - 1):
                damaged = data[:idx] + bytes((data[idx] ^ 2,)) + data[idx + 1:]
                with self.subTest(index=idx), self.assertRaises(RuntimeError):
                    playlist.verify(damaged)
            for bad in (b"", data[:-1], data[:-33] + data[-8:], data + b"x",
                        data.replace(b"battle B", b"tensor B", 1)):
                with self.assertRaises(RuntimeError):
                    playlist.verify(bad)
        key = "ja2_audio_catalog"
        self.assertIn("catalog_check::matches", calls.status_test(key))
        names = {key}
        row = calls.parse(key + " 1117 0 1 1 15 1100", names)
        playlist.check_calls(row)
        calls.check_audio_rows(row, None)
        for field_name in row[key]:
            with self.assertRaises(RuntimeError):
                playlist.check_calls({key: row[key] | {field_name: row[key][field_name] + 1}})

    def test_audio_source_packet(self):
        a, b, c = 0x80000010, 0x80000011, 0x80000012
        packet = struct.pack("<36I4s", 1, a, 0, 1, b, 0, 1, c, 1,
                             2, a, 10, 3, a, 128, 2, b, 83, 3, b, 128, 2, c, 5, 3, c, 128,
                             4, c, 0, 4, b, 0, 4, a, 0, b"SRC1")
        rest, raw, detail = position.verify(b"abc" + packet)
        self.assertEqual((rest, raw), (b"abc", packet))
        self.assertEqual(detail, dict(bytes=148, auftraege=12, pegel=[10, 83, 5]))
        for data in (b"", packet, packet[:-2], packet + b"\0"):
            with self.assertRaises(RuntimeError):
                position.verify(data)
        with self.assertRaises(RuntimeError):
            position.verify(b"abc" + packet, b"wrong")
        for index in range(len(packet)):
            mutated = bytearray(packet)
            mutated[index] ^= 1
            with self.subTest(index=index), self.assertRaises(RuntimeError):
                position.verify(b"x" + mutated)

    def test_ambient_table_calls(self):
        path, entry, period = ("ja2_audio_ambient_" + op for op in ("file", "record", "period"))
        adapters = backends.all_adapters(parity.PROFILES)
        self.assertEqual(adapters["Ambient Control.cpp"], {path, entry})
        self.assertEqual(adapters["environment.cpp"], {period} | parity.EVENT_ENVIRONMENT)
        for key in (path, entry, period):
            self.assertIn("observed", calls.status_test(key))
            self.assertEqual(backends.provider(key), "foundation/libja2_audio_ffi.a")
        rows = calls.parse(f"{path} 3 0\n{entry} 30 0\n{period} 40 0", parity.AUDIO_AMBIENT)
        self.assertEqual(calls.check_ambient_rows(rows, sector=True, save=True, cold=False),
                         {"dateien": 3, "eintraege": 30, "zeitfenster": 40})
        calls.check_audio_rows(rows, None)
        for key in rows:
            for value in (None, {"aufrufe": 0}, {"aufrufe": rows[key]["aufrufe"] - 1}, {"status_abweichend": 1}):
                mutated = dict(rows)
                if value is None:
                    del mutated[key]
                else:
                    mutated[key] = rows[key] | value
                with self.subTest(key=key, change=value), self.assertRaises(RuntimeError):
                    calls.check_ambient_rows(mutated, sector=True, save=True, cold=False)
        for save, cold, expected in ((False, False, (1, 10, 20)), (True, False, (3, 30, 40)),
                                     (True, True, (2, 20, 20))):
            for counts in ((1, 10, 10), (1, 10, 20), (3, 30, 40), (2, 20, 20), (3, 30, 30)):
                example = {name: {"aufrufe": n, "status_abweichend": 0}
                           for name, n in zip((path, entry, period), counts)}
                with self.subTest(save=save, cold=cold, counts=counts):
                    if counts == expected:
                        calls.check_ambient_rows(example, sector=True, save=save, cold=cold)
                    else:
                        with self.assertRaises(RuntimeError):
                            calls.check_ambient_rows(example, sector=True, save=save, cold=cold)

    def test_environment_switches(self):
        source = "environment.cpp"
        for audio in (False, True):
            for events in (False, True):
                choices = {"P710_RUST_AUDIO": audio, "P710_RUST_EVENTS": events}
                config = {name: "ON" if on else "OFF" for name, on in choices.items()}
                flags = ["-D" + name for name, on in choices.items() if on]
                expected = ({"ja2_audio_ambient_period"} if audio else set()) | (
                    parity.EVENT_ENVIRONMENT if events else set())
                with self.subTest(audio=audio, events=events):
                    self.assertEqual(backends.shared_symbols(source, parity.PROFILES, config, flags), expected)
                    for name in choices:
                        with self.assertRaises(RuntimeError):
                            backends.shared_symbols(source, parity.PROFILES, config, set(flags) ^ {"-D" + name})

    def test_audio_source_counts(self):
        p, e = "ja2_audio_slots", "ja2_audio_emitter"
        for key in (p, e):
            self.assertIn("observed", calls.status_test(key))
            self.assertEqual(backends.provider(key), "foundation/libja2_audio_ffi.a")
        rows = calls.parse(p + " 9 0 3 3 2 1\n" + e + " 16 0 3 3 1 3 3 3", {p, e})
        counts = position.check_calls(rows, sources=True, sector=True)
        self.assertEqual((counts["ein"], sum(counts.values())), (1, 1))
        self.assertEqual(position.check_calls(rows, sources=False, sector=False)["start"], 3)
        for key, row in rows.items():
            for field in row:
                with self.subTest(field=field), self.assertRaises(RuntimeError):
                    position.check_calls(rows | {key: row | {field: row[field] + 1}}, sources=True, sector=True)
        for key, field in ((p, "ein"), (e, "pause")):
            row = rows[key]
            change = row | {field: row[field] - 1, "aufrufe": row["aufrufe"] - 1}
            with self.assertRaises(RuntimeError):
                position.check_calls(rows | {key: change}, sources=True, sector=True)
        g, s = "ja2_audio_gain", "ja2_audio_space"
        gains = calls.parse(g + " 7 0 1 1 1 4\n" + s + " 324 0 81 81 81 81", {g, s})
        self.assertEqual(levels.check_calls(gains, points=True, sources=True)["effektpegel"], 0)

    def test_audio_level_points(self):
        points = []
        for i in range(81):
            y, x = divmod(i, 9)
            pan = (0, 96, 128, 160, 255)[i % 5]
            points.extend([y * 9 + x, pan, pan, 83 if i == 0 else 58, i])
        packet = struct.pack("<411I4s", 9, 9, 127, 0, 83, 0, *points, b"AUD1")
        rest, raw, detail = levels.verify(b"abc" + packet)
        self.assertEqual((rest, raw), (b"abc", packet))
        self.assertEqual((detail["bytes"], detail["punkte"], detail["stufen"]), (1648, 81, [58, 83]))
        for data in (b"", packet, packet[:-2], packet + b"\0"):
            with self.assertRaises(RuntimeError):
                levels.verify(data)
        with self.assertRaises(RuntimeError):
            levels.verify(b"abc" + packet, b"wrong")
        for index in (0, 1, 2, 4, 5, 6, 7, 8, 9, 10, 410, 411):
            mutated = bytearray(packet)
            struct.pack_into("<I", mutated, index * 4, 0xffffffff)
            with self.subTest(index=index), self.assertRaises(RuntimeError):
                levels.verify(b"x" + mutated)

    def test_audio_level_calls(self):
        g, s = "ja2_audio_gain", "ja2_audio_space"
        names = {g, s}
        self.assertEqual(backends.all_adapters(parity.PROFILES)["Sound Control.cpp"],
                         names | {"ja2_audio_slots", "ja2_audio_emitter"})
        for key in names:
            self.assertIn("observed", calls.status_test(key))
            self.assertEqual(backends.provider(key), "foundation/libja2_audio_ffi.a")
        rows = calls.parse(g + " 6 0 1 1 1 3\n" + s + " 324 0 81 81 81 81", names)
        natural = levels.check_calls(rows, points=True)
        self.assertEqual((natural["sprachpegel"], natural["effektpegel"], natural["position"]), (0, 2, 0))
        self.assertEqual(levels.check_calls(rows, points=False)["stufen"], 81)
        calls.check_audio_rows(rows, None)
        for key, row in rows.items():
            for field in row:
                with self.assertRaises(RuntimeError):
                    levels.check_calls(rows | {key: row | {field: row[field] + 1}}, points=True)
        for key, field in ((g, "sprache"), (g, "effekte"), (g, "sprachpegel"), (s, "richtung"), (s, "entfernung")):
            row = rows[key]
            change = row | {field: row[field] - 1, "aufrufe": row["aufrufe"] - 1}
            with self.assertRaises(RuntimeError):
                levels.check_calls(rows | {key: change}, points=True)

    def test_music_transitions(self):
        name = "ja2_audio_music"
        self.assertEqual(backends.all_adapters(parity.PROFILES)["Music Control.cpp"], {name, "ja2_audio_catalog"})
        self.assertEqual(backends.provider(name), "foundation/libja2_audio_ffi.a")
        self.assertIn("music_check::matches", calls.status_test(name))
        self.assertEqual(len(calls.ACTION_FIELDS[name]), 18)

        def row(**changes):
            values = dict.fromkeys(calls.ACTION_FIELDS[name], 0) | changes
            return {name: dict(aufrufe=sum(values.values()), status_abweichend=0, **values)}
        basic = dict(pegel=1, blende=2, ende=2, modus=1, modus_fertig=1, wahl=1, vor_start=1, start_ergebnis=1)
        silent = row(**basic)
        calls.check_music_rows(silent, False)
        with self.assertRaises(RuntimeError):
            calls.check_music_rows(silent, True)
        for change in (dict(vor_start=0, start_ergebnis=0), dict(modus_fertig=0)):
            with self.assertRaises(RuntimeError):
                calls.check_music_rows(row(**(basic | change)), False)
        values = dict(**basic, schritt=2, uebernommen=2)
        live = row(**values)
        calls.check_music_rows(live, True)
        with self.assertRaises(RuntimeError):
            calls.check_music_rows(live, False)
        calls.check_audio_rows(live, None)
        for key in live[name]:
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                calls.check_music_rows({name: live[name] | {key: live[name][key] + 1}}, True)
        for replacement in (dict(pegel=0), dict(modus=0), dict(wahl=0), dict(vor_start=0), dict(ende=1),
                            dict(schritt=1), dict(nach_entladen=1), dict(bearbeitet=3), dict(schritt=3, uebernommen=3)):
            with self.subTest(change=replacement), self.assertRaises(RuntimeError):
                calls.check_music_rows(row(**(values | replacement)), True)

    def test_audio_abi_and_backend(self):
        cpp = cache.engine_options("AUDIO", "cpp")
        rust = cache.engine_options("AUDIO", "rust")
        backends.check_pair(cpp, rust, "AUDIO")
        names = {"ja2_audio_pcm", "ja2_audio_stream", "ja2_audio_limit"}
        more = {"ja2_audio_allocate", "ja2_audio_settings", "ja2_audio_outcome", "ja2_audio_evict"}
        more.update({"ja2_audio_reserve", "ja2_audio_available", "ja2_audio_append", "ja2_audio_pass"})
        more.update({"ja2_audio_random", "ja2_audio_pending", "ja2_audio_throttle", "ja2_audio_position"})
        more.update("ja2_audio_cache_" + key for key in ("key", "change", "admit", "rule"))
        more.update({"ja2_audio_control", "ja2_audio_select", "ja2_audio_history"})
        self.assertEqual(backends.all_adapters(parity.PROFILES)["NativeSoundMan.cpp"], names | more)
        buttons = {"ja2_audio_scheme", "ja2_audio_button", "ja2_audio_button_result"}
        self.assertEqual(backends.all_adapters(parity.PROFILES)["NativeButtonSounds.cpp"], buttons)
        for symbol in more | buttons:
            self.assertEqual(backends.provider(symbol), "foundation/libja2_audio_ffi.a")
            self.assertIn("observed", calls.status_test(symbol))
        for symbol in names:
            self.assertEqual(backends.provider(symbol), "foundation/libja2_audio_ffi.a")
            self.assertEqual(calls.status_test(symbol),
                             "observed != 1" if symbol.endswith("limit") else "observed.ok != 1")

    def test_team_adapter_is_checked_per_switch(self):
        src = "Map Screen Interface.cpp"
        groups = {"SAVE": {"ja2_save_leave_action", "ja2_save_leave_write", "ja2_save_leave_fields_read", "ja2_save_leave_list_read"},
                  "EVENTS": {"ja2_event_time_request"},
                  "MAP": {"ja2_map_select", "ja2_map_counts", "ja2_map_walk", "ja2_map_refresh",
                          "ja2_map_highlight", "ja2_map_arrow_origin", "ja2_map_arrow_y", "ja2_map_arrow_row"}}
        self.check_shared_map(src, groups)

    def test_message_adapter_is_checked_per_switch(self):
        groups = {"SAVE": {"ja2_save_message_scroll"},
                  "MAP": {"ja2_map_message_bar", "ja2_map_message_target", "ja2_map_message_button",
                          "ja2_map_time_click", "ja2_map_time_guard", "ja2_map_time_enabled",
                          "ja2_map_time_mask", "ja2_map_time_flash"}}
        self.check_shared_map("Map Screen Interface Bottom.cpp", groups)

    def check_shared_map(self, src, groups):
        for mask in range(1 << len(groups)):
            enabled = {key for bit, key in enumerate(groups) if mask & (1 << bit)}
            config = {"P710_RUST_" + key: "ON" if key in enabled else "OFF" for key in groups}
            flags = {"-DP710_RUST_" + key for key in enabled}
            expected = set().union(*(groups[key] for key in enabled))
            self.assertEqual(backends.shared_symbols(src, parity.PROFILES, config, flags), expected)
            with self.assertRaises(RuntimeError):
                backends.shared_symbols(src, parity.PROFILES, config, flags ^ {"-DP710_RUST_MAP"})

    def test_document_adapter_is_checked_per_switch(self):
        groups = {"SAVE": {"ja2_save_dossier_" + op for op in ("encode", "decode", "unread")},
                  "LAPTOP": ({"ja2_laptop_reader_" + op for op in ("select", "turn", "buttons")}
                           | {"ja2_laptop_document_" + op for op in ("add", "read", "clear", "head", "next")}
                           | {"ja2_laptop_shelf_" + op for op in ("push", "find", "initial", "clear")}
                           | {"ja2_laptop_archive_insert", "ja2_laptop_archive_row", "ja2_laptop_archive_region"}
                           | {"ja2_laptop_catalog_event", "ja2_laptop_catalog_valid"}
                           | {"ja2_laptop_paper_adjust", "ja2_laptop_paper_measure"})}
        for enabled in (set(), {"SAVE"}, {"LAPTOP"}, set(groups)):
            config = {"P710_RUST_" + key: "ON" if key in enabled else "OFF" for key in groups}
            flags = {"-DP710_RUST_" + key for key in enabled}
            expected = set().union(*(groups[key] for key in enabled))
            self.assertEqual(backends.shared_symbols("files.cpp", parity.PROFILES, config, flags), expected)
            for flag in groups:
                with self.assertRaises(RuntimeError):
                    backends.shared_symbols("files.cpp", parity.PROFILES, config, flags ^ {"-DP710_RUST_" + flag})

    def test_shared_mouse_adapter_is_checked_per_switch(self):
        src = "NativeMouseSystem.cpp"
        groups = {"INPUT": {"ja2_input_action", "ja2_input_replay", "ja2_input_motion",
                            "ja2_input_region", "ja2_input_region_button",
                            "ja2_input_help", "ja2_input_help_frame",
                            "ja2_input_pick", "ja2_input_notice", "ja2_input_cursor",
                            "ja2_input_register", "ja2_input_mutate"},
                  "FONT": {"ja2_text_font_panel", "ja2_text_font_frame", "ja2_text_font_restore"}}
        for enabled in (set(), {"INPUT"}, {"FONT"}, set(groups)):
            config = {"P710_RUST_" + key: "ON" if key in enabled else "OFF" for key in groups}
            flags = {"-DP710_RUST_" + key for key in enabled}
            expected = set().union(*(groups[key] for key in enabled))
            self.assertEqual(backends.shared_symbols(src, parity.PROFILES, config, flags), expected)
            with self.assertRaises(RuntimeError):
                backends.shared_symbols(src, parity.PROFILES, config, flags ^ {"-DP710_RUST_FONT"})
        font = parity.PROFILES["font"]
        for invalid in (dict(font, adapters=font["adapters"] + (src,)),
                        dict(font, symbols_by_adapter=font["symbols_by_adapter"] | {src: groups["INPUT"]})):
            with self.assertRaises(RuntimeError):
                backends.all_adapters(parity.PROFILES | {"font": invalid})
        with self.assertRaises(RuntimeError):
            backends.all_adapters(parity.PROFILES | {"other": {"adapters": (src,), "symbols": {"x"}}})

    def test_input_switch_and_keyboard_abi(self):
        cpp = cache.engine_options("INPUT", "cpp")
        rust = cache.engine_options("INPUT", "rust")
        backends.check_pair(cpp, rust, "INPUT")
        self.assertEqual({key for key in cpp if cpp[key] != rust[key]}, {"P710_RUST_INPUT"})
        names = {"ja2_input_" + op for op in ("key", "bound", "focus", "generation", "barrier", "window", "project", "logical", "confine",
                                                      "button", "wheel", "is_mouse", "release", "queue", "queue_pending", "inside")}
        adapters = backends.all_adapters(parity.PROFILES)
        self.assertEqual(adapters["NativeInput.cpp"], names)
        gui = {"ja2_input_gui_" + op for op in ("press", "sound", "anchor", "leave", "cancel", "control", "paint", "place",
                                                    "clip", "label", "line", "icon", "frame", "skin", "overlay", "tiles", "pixels",
                                                 "picture_add", "picture_drop", "picture_swap",
                                                 "sweep", "vacancy", "flow", "release", "ink", "wrap", "draw", "forced", "style", "create", "resource", "bind_icon")}
        self.assertEqual(adapters["NativeButtons.cpp"], gui)
        self.assertEqual(parity.PROFILES["input"]["symbols"], names | gui | parity.INPUT_POINTER)
        for symbol in names:
            self.assertEqual(backends.provider(symbol), "foundation/libja2_input_ffi.a")
            expected = {"ja2_input_key": "!before.matches(state, keys, scan, num, down, observed)",
                        "ja2_input_bound": "!key_calls::bound(state, code, buttons, observed)",
                        "ja2_input_confine": "!confine.matches(observed)",
                        "ja2_input_window": "!coords_calls::window(kind, info, active, terminal, x, y, observed)",
                        "ja2_input_project": "!coords_calls::project(kind, rect, x, y, observed)",
                        "ja2_input_logical": "!coords_calls::logical(kind, left, top, right, bottom, observed)",
                        "ja2_input_barrier": "!barrier_calls::check(clip, area, observed)",
                        "ja2_input_focus": "!focus_calls::check(state, op, observed)",
                        "ja2_input_generation": "observed != previous + uint64_t(previous != UINT64_MAX)",
                        "ja2_input_queue": "!input_calls::queue(ring, incoming, mask, operation, observed)",
                        "ja2_input_queue_pending": "!input_calls::pending(ring, observed)"}
            self.assertEqual(calls.status_test(symbol), expected.get(symbol))

    def test_frame_transfers_match_displayed_frames(self):
        key = "ja2_blt_video_transfer"
        flow = "ja2_blt_video_refresh"
        rows = calls.parse(f"{key} 21 0 8 2 1 10\n{flow} 57 0 10 1 10 1 1 1 10 1 1 0 1 10 10\n", {key, flow})
        calls.check_frame_rows(rows, presents=10)
        for field in ("status_abweichend", *calls.ACTION_FIELDS[flow]):
            with self.assertRaises(RuntimeError):
                calls.check_frame_rows({**rows, flow: rows[flow] | {field: rows[flow][field] + 3}}, presents=10)
        for field, value in (("status_abweichend", 1), ("bereiche", 7), ("vollbild", 0), ("ausgabe", 11)):
            with self.assertRaises(RuntimeError):
                calls.check_frame_rows({**rows, key: rows[key] | {field: value}}, presents=10)
        with self.assertRaises(RuntimeError):
            calls.check_frame_rows(rows, presents=9)
        with self.assertRaises(RuntimeError):
            calls.parse(f"{key} 20 0 8 2 1 10\n", {key})

    def test_options_start_and_display_order(self):
        cases = list(screen.settings_cases(True))
        self.assertEqual(len(cases), 50)
        self.assertEqual(len(list(screen.settings_cases(False))), 47)
        self.assertEqual([x[-1] for x in cases if x[-1]], [1, 2, 3])
        self.assertEqual(len(set(x[0][0] for x in cases)), len(cases))
        expected = b"0 3 0 0 1 5 0 0 5 4 0 0 7 6 0 0 "
        args = b"7 10 2 17 7 10 2 18\n"
        self.assertEqual(screen.settings_line("/WINDOW", "primary", 1, True),
                         b"3 1 1 1 1 1 1 5 " + expected + b"7 8 0 0\n")
        self.assertEqual(screen.settings_line("/FULLSCREEN", "upper", 3, False),
                         b"3 0 2 2 2 3 3 7 " + expected + b"7 9 0 0 " + args)
        self.assertEqual(screen.settings_line("/WINDOW", "lower", 1, False),
                         b"2 1 1 3 0 0 0 7 " + expected + b"7 8 0 0 " + args)
        self.assertEqual(screen.settings_line("--SCREEN_MODE_WINDOWED=4294967297", "lower", 0, False),
                         b"1 4294967297 0 0 0 0 0 7 " + expected + b"7 10 2 23 " + args)

    def test_all_component_reports_explain_scope(self):
        for name, profile in parity.PROFILES.items():
            with self.subTest(profile=name):
                self.assertTrue(profile["scope"].strip())
                self.assertTrue(profile["limit"].strip())

    def test_fade_calls(self):
        names = parity.PLATFORM_FADE
        self.assertEqual(backends.adapter_symbols(parity.PROFILES["platform"], "Fade Screen.cpp"), names)
        self.assertEqual({backends.provider(name) for name in names}, {"libja2_platform_ffi.a"})
        rows = [[5, 17, 11, 4, 1843200, 5760], [12, 9, 9, 2, 1843200, 5760]]
        values = {"request": [50, 1, 1], "setup": [1, 1], "callback": [3, 1, 0, 1],
                  "due": [6, 20], "step": [18, 1, 1], "shade": [0, 20, 9, 36]}
        data = "\n".join(f"ja2_platform_fade_{key} {sum(v)} 0 " + " ".join(map(str, v))
                         for key, v in values.items())
        counts = calls.parse(data, names)
        calls.check_fade_rows(counts, rows)
        for key in names:
            row = counts[key]
            with self.assertRaises(RuntimeError):
                calls.check_fade_rows(counts | {key: row | {"status_abweichend": 1}}, rows)
            with self.assertRaises(RuntimeError):
                calls.check_fade_rows(counts | {key: row | {"aufrufe": row["aufrufe"] + 1}}, rows)
            if key.endswith("callback"):
                continue
            field = calls.ACTION_FIELDS[key][-1]
            with self.assertRaises(RuntimeError):
                calls.check_fade_rows(counts | {key: row | {"aufrufe": row["aufrufe"] + 1, field: row[field] + 1}}, rows)
        with self.assertRaises(RuntimeError):
            calls.check_fade_rows(counts, rows[1:])
        slower = [rows[0], rows[1].copy()]
        slower[1][3] += 1
        self.assertEqual(calls.fade_sequence(rows, loading=True), calls.fade_sequence(slower, loading=True))
        with self.assertRaises(RuntimeError):
            calls.check_fade_rows(counts, slower)

    def test_completed_fades(self):
        valid = [12, 9, 9, 1, 1843200, 5760]
        self.assertEqual(calls.fade_sequence([valid], loading=True), [[12, 9, 9, 1843200, 5760]])
        for i, value in enumerate((7, 13, 8, -1, 1843199, 0)):
            changed = valid.copy()
            changed[i] = value
            with self.assertRaises(RuntimeError):
                calls.fade_sequence([changed], loading=True)
        for rows in ([], [valid[:-1]], [[5, 9, 11, 0, 1843200, 5760]]):
            with self.assertRaises(RuntimeError):
                calls.fade_sequence(rows, loading=True)

    def test_change_calls(self):
        name = "ja2_platform_screen"
        self.assertEqual(backends.provider(name), "libja2_platform_ffi.a")
        self.assertEqual(backends.adapter_symbols(parity.PROFILES["platform"], "gameloop.cpp"), {name})
        fields = calls.ACTION_FIELDS[name]
        values = [6, 2, 1, 1, 1, 3, 9, 1, 1, 3, 4, 0, 1, 1, 1, 1]
        data = f"{name} {sum(values)} 0 " + " ".join(map(str, values))
        counts = calls.parse(data, {name})
        calls.check_change_rows(counts, 10)
        row = counts[name]
        for key in fields:
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                calls.check_change_rows({name: row | {key: row[key] + 1, "aufrufe": row["aufrufe"] + 1}}, 10)
        for key in ("aufrufe", "status_abweichend"):
            with self.assertRaises(RuntimeError):
                calls.check_change_rows({name: row | {key: row[key] + 1}}, 10)
        with self.assertRaises(RuntimeError):
            calls.check_change_rows(counts, 9)
        empty = dict.fromkeys(fields, 0) | {"Dispatch": 1, "KeepAfter": 1, "aufrufe": 2, "status_abweichend": 0}
        with self.assertRaises(RuntimeError):
            calls.check_change_rows({name: empty}, 1)

    def test_terminal_input_before_screen(self):
        name = "ja2_platform_screen"
        values = [6, 2, 1, 1, 1, 3, 9, 1, 1, 3, 4, 0, 1, 1, 1, 1]
        data = f"{name} {sum(values)} 0 " + " ".join(map(str, values))
        counts = calls.parse(data, {name})

        def check(sample, loops=11, frames=11, finish=1):
            main = dict(Frame=frames, Finish=finish)
            return calls.check_loop_rows(counts | {"ja2_platform_main": main}, loops, sample)

        self.assertEqual(check([11, 11, 11, 0])["bildschirm"], 10)
        self.assertEqual(check([10, 10, 0, 1], loops=10, finish=0)["bildschirm"], 10)
        self.assertEqual(check([10, 10, 0, 0], loops=10, frames=10)["abbruch"], 0)
        for sample in ([10, 11, 11, 0], [11, 10, 11, 0], [11, 12, 11, 0], [11, 11, 10, 0],
                       [11, 11, 11, 1], [11, 11, 0, 0], [11, 11, 11], [11, 11, 11, False], None):
            with self.subTest(sample=sample), self.assertRaises(RuntimeError):
                check(sample)
        for frames, finish in ((12, 0), (12, 1), (10, 1), (11, 0)):
            with self.subTest(frames=frames, finish=finish), self.assertRaises(RuntimeError):
                check([11, 11, 11, 0], frames=frames, finish=finish)
        with self.assertRaises(RuntimeError):
            check([10, 10, 10, 0], loops=10, frames=10)

    def test_main_calls(self):
        name = "ja2_platform_main"
        self.assertEqual(backends.provider(name), "libja2_platform_ffi.a")
        fields = calls.ACTION_FIELDS[name]
        for finish in (0, 1):
            values = [0, 0, 1, 0, 1, 1, 0, 32, finish, 1, 1, 1]
            data = f"{name} {sum(values)} 0 " + " ".join(map(str, values))
            counts = calls.parse(data, {name})
            counts["ja2_blt_viewport_frame"] = {"aufrufe": 32}
            calls.check_main_rows(counts)
            row = counts[name]
            for key in fields:
                changed = 1 if not row[key] else row[key] + 1
                if key == "Finish":
                    changed = 2
                with self.subTest(key=key, finish=finish), self.assertRaises(RuntimeError):
                    calls.check_main_rows(counts | {name: row | {key: changed,
                                                                "aufrufe": row["aufrufe"] + changed - row[key]}})
            for key in ("aufrufe", "status_abweichend"):
                with self.assertRaises(RuntimeError):
                    calls.check_main_rows(counts | {name: row | {key: row[key] + 1}})
            with self.assertRaises(RuntimeError):
                calls.check_main_rows(counts | {"ja2_blt_viewport_frame": {"aufrufe": 31}})

    def test_main_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _, _, error, steps = next(case for case in main_probe.cases(root, root) if case[0] == "anzeige")
            report = root / "CrashReports/crash_report_001.txt"
            diag = ("P710 crash report written: CrashReports/crash_report_001.txt\n"
                    f"Native startup/runtime failure: {error}\n").encode()
            expected = main_probe.counters(steps, True)
            main_probe.verify_case(root, None, False, b"", b"", b"")
            with self.assertRaises(RuntimeError):
                main_probe.verify_case(root, error, True, expected, expected, diag)
            report.parent.mkdir()
            report.write_text(f"detail {error}\n")
            main_probe.verify_case(root, error, True, expected, expected, diag)
            with self.assertRaises(RuntimeError):
                main_probe.verify_case(root, None, False, b"", b"", b"")
            for changed in (steps[:-1], steps[::-1], (*steps, steps[-1])):
                with self.assertRaises(RuntimeError):
                    main_probe.verify_case(root, error, True, main_probe.counters(changed, True), expected, diag)
            with self.assertRaises(RuntimeError):
                main_probe.verify_case(root, error, True, main_probe.counters(steps, False), expected, diag)
            with self.assertRaises(RuntimeError):
                main_probe.verify_case(root, error, True, expected, expected, diag[:-1])
            report.write_text(f"detail {error}X\n")
            with self.assertRaises(RuntimeError):
                main_probe.verify_case(root, error, True, expected, expected, diag)

    def test_platform_calls(self):
        name = "ja2_platform_step"
        profile = parity.PROFILES["platform"]
        self.assertEqual(backends.provider(name), "libja2_platform_ffi.a")
        self.assertEqual(backends.adapter_symbols(profile, "NativeRuntime.cpp"), {name, "ja2_platform_main"})
        fields = calls.ACTION_FIELDS[name]
        self.assertEqual(len(set(fields)), 75)
        for sound in (False, True):
            values = [int(x not in {"Done", "FailArguments", "Export", "LoadStructure", "Create",
                                    "CheckClockExists", "CreateClock", "CreateFrame"}) for x in fields]
            values[fields.index("DisableSound")] = int(not sound)
            data = f"{name} {sum(values)} 0 " + " ".join(map(str, values))
            counts = calls.parse(data, {name})
            calls.check_platform_rows(counts, sound=sound)
            row = counts[name]
            for key in ("Game", "Validate", "StopSurfaces", "StopGame", "CloseLua", "StopDebug", "CheckShuttingDown"):
                with self.subTest(key=key), self.assertRaises(RuntimeError):
                    calls.check_platform_rows({name: row | {key: 0, "aufrufe": row["aufrufe"] - 1}}, sound=sound)
            with self.assertRaises(RuntimeError):
                calls.check_platform_rows({name: row | {"status_abweichend": 1}}, sound=sound)
            with self.assertRaises(RuntimeError):
                calls.check_platform_rows(counts, sound=not sound)
            with self.assertRaises(RuntimeError):
                calls.parse(data + " 0", {name})

    def test_mount_calls(self):
        for text in ("0 1 1 4 1 3 3 0 1 1", "0 1 1 3 0 3 3 1 0 1"):
            total = sum(map(int, text.split()))
            data = (f"ja2_ini_mount {total} 0 {text} 0 0 0 0 0 0\n"
                    "ja2_ini_virtual_path 10 0\n")
            rows = calls.parse(data, ini_vfs.MOUNT)
            calls.check_mount_rows(rows)
            for key, row in rows.items():
                for field, value in row.items():
                    changed = rows | {key: row | {field: value + (-1 if field == "aufrufe" else 1)}}
                    with self.subTest(field=field), self.assertRaises(RuntimeError):
                        calls.check_mount_rows(changed)
            row = rows["ja2_ini_mount"]
            for to in ("doppelt", "lesefehler", "standardprofil", "schreibprofil"):
                with self.assertRaises(RuntimeError):
                    calls.check_mount_rows(rows | {"ja2_ini_mount": row | {"ort": 2, to: row[to] + 1}})

    def test_options_calls(self):
        names = {"ja2_ini_command", "ja2_ini_window_mode", "ja2_ini_display_target", "ja2_ini_ui_scale"}
        runtime = names | {"ja2_ini_mount", "ja2_ini_virtual_path"}
        self.assertEqual(runtime, backends.adapter_symbols(parity.PROFILES["ini"], "NativeRuntime.cpp"))
        for sound in (True, False):
            for document in (True, False):
                n = 5 + int(not sound) + int(document)
                data = (f"ja2_ini_command {n} 0 0 0 0 1 1 1 {1+int(document)} {int(not sound)} 1 0 0 0\n"
                        "ja2_ini_window_mode 1 0\nja2_ini_display_target 1 0\nja2_ini_ui_scale 1 0\n")
                rows = calls.parse(data, names)
                calls.check_options_rows(rows, sound=sound, document=document)
                for key in names:
                    changed = rows | {key: rows[key] | {"status_abweichend": 1}}
                    with self.assertRaises(RuntimeError):
                        calls.check_options_rows(changed, sound=sound, document=document)
                with self.assertRaises(RuntimeError):
                    calls.check_options_rows(rows, sound=not sound, document=document)
                with self.assertRaises(RuntimeError):
                    calls.check_options_rows(rows, sound=sound, document=not document)
        for mask in range(8):
            config = {"P710_RUST_PLATFORM": "ON" if mask & 4 else "OFF",
                      "P710_RUST_INI": "ON" if mask & 1 else "OFF",
                      "P710_RUST_VIEWPORT": "ON" if mask & 2 else "OFF"}
            flags = {"-D" + key for key in config if config[key] == "ON"}
            expected = (runtime if mask & 1 else set()) | (
                {"ja2_blt_viewport_" + op for op in ("scaled", "layout", "frame")} if mask & 2 else set())
            if mask & 4:
                expected.update(("ja2_platform_step", "ja2_platform_main"))
            self.assertEqual(backends.shared_symbols("NativeRuntime.cpp", parity.PROFILES, config, flags), expected)
            with self.assertRaises(RuntimeError):
                backends.shared_symbols("NativeRuntime.cpp", parity.PROFILES, config, flags ^ {"-DP710_RUST_PLATFORM"})
            with self.assertRaises(RuntimeError):
                backends.shared_symbols("NativeRuntime.cpp", parity.PROFILES, config, flags ^ {"-DP710_RUST_INI"})

    def test_screen_start_and_rejections(self):
        cases = {case[0]: case for case in screen.screen_cases()}
        self.assertEqual(len(cases), 43)
        self.assertEqual(sum(bool(case[-1]) for case in cases.values()), 6)
        for key, case in cases.items():
            error = case[-1]
            err = f"Native startup/runtime failure: {error}\n".encode() if error else b""
            for rust in (True, False):
                data = screen.expected_lines(case, rust)
                screen.check_profile(case, rust, data, err)
                with self.subTest(case=key), self.assertRaises(RuntimeError):
                    screen.check_profile(case, rust, data + b"0", err)
                with self.assertRaises(RuntimeError):
                    screen.check_profile(case, rust, data, err + b"Native startup/runtime failure: test\n")
        case = cases["randlos-zweifach-breitbildstufe"]
        output = b"4 1280 722 320 121 240 61 800 600 1 1 1 1 1\n1 2561 1441 2 1 24 1 1280 722\n"
        screen.check_profile(case, True, output, b"")
        for changed in (output.replace(b" 61 ", b" 60 "), output.replace(b"1 2561", b"0 2561"),
                        output.replace(b"1 24 1", b"1 24 0"), screen.expected_lines(case, False)):
            with self.assertRaises(RuntimeError):
                screen.check_profile(case, True, changed, b"")
        oversize = cases["eigenmass-ueber-grenze"]
        err = b"Native startup/runtime failure: Resolution exceeds native input geometry\n"
        output = b"5 0 0 0 0 0 0 0 0 0 0 0 0 0\n0 0 0 0 1 25 0 32769 769\n"
        screen.check_profile(oversize, True, output, err)
        for changed, diagnostic in ((b"2"+output[1:], err), (output, b""), (output, err[:-2])):
            with self.assertRaises(RuntimeError):
                screen.check_profile(oversize, True, changed, diagnostic)

    def test_screen_loop_and_window(self):
        prefix = "ja2_blt_viewport_"
        data = {prefix + op: {"aufrufe": n, "status_abweichend": 0}
                for op, n in (("layout", 1), ("scaled", 0), ("frame", 300))}
        calls.check_screen_rows(data)
        for name, value in (("layout", 0), ("layout", 2), ("scaled", 1), ("frame", 0)):
            with self.assertRaises(RuntimeError):
                calls.check_screen_rows(data | {prefix + name: {"aufrufe": value, "status_abweichend": 0}})
        for key, row in data.items():
            with self.assertRaises(RuntimeError):
                calls.check_screen_rows(data | {key: row | {"status_abweichend": 1}})

    def test_viewport_counts_geometry_and_distinguishes_false_from_rejection(self):
        names = {"ja2_blt_viewport_" + op for op in ("fit", "to_logical", "to_window", "contains")}
        self.assertEqual(backends.all_adapters(parity.PROFILES)["SDLPresentation.cpp"], names)
        video = {"ja2_blt_video_dimensions", "ja2_blt_video_regions", "ja2_blt_video_transfer", "ja2_blt_video_refresh",
                 "ja2_blt_cursor_plan", "ja2_blt_cursor_draw"}
        self.assertEqual(calls.status_test("ja2_blt_video_transfer"),
                         "!transfer.matches(observed) || !refresh_calls::transfer(kind, scrolling)")
        self.assertEqual(calls.status_test("ja2_blt_video_refresh"),
                         "!refresh_calls::transition(phase, flags, success, strips, observed)")
        self.assertEqual(calls.status_test("ja2_blt_cursor_plan"), "observed.width <= 0 || observed.height <= 0")
        self.assertEqual(calls.status_test("ja2_blt_cursor_draw"), "observed != 1")
        self.assertEqual(backends.all_adapters(parity.PROFILES)["NativeVideo.cpp"], video)
        runtime = {"ja2_blt_viewport_" + op for op in ("scaled", "layout", "frame")}
        self.assertEqual(backends.adapter_symbols(parity.PROFILES["viewport"], "NativeRuntime.cpp"), runtime)
        self.assertEqual(backends.all_adapters(parity.PROFILES)["NativeRuntime.cpp"],
                         runtime | parity.INI_RUNTIME | {"ja2_platform_step", "ja2_platform_main"})
        self.assertEqual(backends.MEMBERS["NativeRuntime.cpp"], "libp710_native_runtime.a")
        self.assertEqual(parity.separate_exports(parity.PROFILES["viewport"]), names | video | runtime)
        self.assertEqual(calls.status_test("ja2_blt_video_dimensions"), "observed != 1")
        self.assertEqual(calls.status_test("ja2_blt_video_regions"), "observed.count > 2 || observed.full > 1")
        self.assertEqual(calls.status_test("ja2_blt_viewport_fit"), "observed.width <= 0 || observed.height <= 0")
        for op in ("to_logical", "to_window"):
            self.assertEqual(calls.status_test("ja2_blt_viewport_" + op), "observed.status != 1")
        self.assertIsNone(calls.status_test("ja2_blt_viewport_contains"))

    def test_viewport_may_omit_only_complete_disabled_objects(self):
        profile = parity.PROFILES["viewport"]
        groups = parity.export_groups(profile)
        names = sorted(parity.separate_exports(profile))
        self.assertEqual(list(map(len, groups)), [7, 3, 2, 1])
        for extra in (("ja2_blt_",), ("wrong_",)):
            with self.assertRaises(RuntimeError):
                parity.export_groups({**profile, "export_prefixes": profile["export_prefixes"] + extra})
        rust = (set(names) | {"ja2_shared"}, b"usage", b"ok")
        for mask in range(1 << len(names)):
            cpp = ({"ja2_shared"} | {key for i, key in enumerate(names) if mask & (1 << i)}, *rust[1:])
            nm = "".join(f"0001 T {s}\n" for s in cpp[0]).encode()
            def check():
                return game_probe.check_exports(Mock(return_value=nm), "nm", "game", rust[0], optional_groups=groups)
            if all(group <= cpp[0] or group.isdisjoint(cpp[0]) for group in groups):
                self.assertEqual(check(), cpp[0])
                parity.compare_games(profile, cpp, rust)
            else:
                with self.assertRaises(RuntimeError):
                    check()
                with self.assertRaises(RuntimeError):
                    parity.compare_games(profile, cpp, rust)
            if cpp != rust:
                with self.assertRaises(RuntimeError):
                    parity.compare_games(profile, cpp, cpp)

    def test_grid_observes_methods_and_direction_modes(self):
        rows = {}
        for key in calls.GRID_EXPORTS:
            name = "ja2_blt_scroll_" + key
            modes = calls.ACTION_FIELDS.get(name, ())
            rows[name] = {"aufrufe": len(modes) or 1, "status_abweichend": 0, **dict.fromkeys(modes, 1)}
        calls.check_grid_rows(rows, moved=True)
        for name in rows:
            with self.assertRaises(RuntimeError):
                calls.check_grid_rows({**rows, name: rows[name] | {"status_abweichend": 1}}, moved=False)
            if name in calls.ACTION_FIELDS:
                with self.assertRaises(RuntimeError):
                    calls.check_grid_rows({**rows, name: rows[name] | {"aufrufe": 0}}, moved=False)
        rows["ja2_blt_scroll_index"]["aufrufe"] = 0
        with self.assertRaises(RuntimeError):
            calls.check_grid_rows(rows, moved=True)

    def test_iso_observes_mouse_lookup_and_cache(self):
        rows = {"ja2_blt_scroll_" + key: {"aufrufe": n, "status_abweichend": 0}
                for key, n in {"sample": 3, "map": 2, "relative": 0, "absolute": 2, "inverse": 1}.items()}
        rows["ja2_blt_scroll_sample"].update(bild=1, maus=1, ausserhalb=1)
        key = "ja2_blt_scroll_map"
        rows[key].update(neu=1, treffer=1)
        calls.check_iso_rows(rows, moved=True)
        for name in rows:
            with self.assertRaises(RuntimeError):
                calls.check_iso_rows({**rows, name: rows[name] | {"status_abweichend": 1}}, moved=False)
        for miss in (0, 2):
            rows[key].update(neu=miss, treffer=2 - miss)
            with self.assertRaises(RuntimeError):
                calls.check_iso_rows(rows, moved=True)
        rows["ja2_blt_scroll_sample"]["aufrufe"] += 1
        with self.assertRaises(RuntimeError):
            calls.check_iso_rows(rows, moved=False)

    def test_camera_observes_dialog_abort_and_each_correction(self):
        rows = {"ja2_blt_scroll_" + key: {"aufrufe": n, "status_abweichend": 0}
                for key, n in {"geometry": 6, "dialog": 6, "limits": 5, "correct": 10,
                               "commit": 2, "directions": 3}.items()}
        rows["ja2_blt_scroll_dialog"].update(weiter=5, abbruch=1)
        rows["ja2_blt_scroll_limits"].update(ohne=1, einmal=1, zweimal=1, dreimal=1, viermal=1)
        calls.check_camera_rows(rows, moved=True)
        for part in ("geometry", "dialog", "limits", "correct", "commit"):
            key = "ja2_blt_scroll_" + part
            for field, value in (("aufrufe", 0), ("status_abweichend", 1)):
                with self.assertRaises(RuntimeError):
                    calls.check_camera_rows({**rows, key: rows[key] | {field: value}}, moved=True)
        rows["ja2_blt_scroll_limits"].update(einmal=2, zweimal=0)
        with self.assertRaises(RuntimeError):
            calls.check_camera_rows(rows, moved=False)

    def test_scroll_motion_observes_decisions_through_stop(self):
        name = "ja2_blt_scroll_flow"
        flow = dict.fromkeys(calls.ACTION_FIELDS[name], 0)
        flow.update(pruefen=3, schrittzeit=3, schrittreset=2, vormerken=1, bewegen=1, ende=1,
                    anhalten=1, abschliessen=1)
        flow.update(aufrufe=sum(flow.values()), status_abweichend=0)
        rows = {name: flow, "ja2_blt_scroll_directions": {"pruefen": 3, "bewegen": 1},
                "ja2_blt_scroll_flags": {"aufrufe": 3}}
        calls.check_motion_rows(rows, moved=True)
        for key in ("pruefen", "bewegen", "schrittreset", "anhalten", "vormerken"):
            bad = flow | {key: 0, "aufrufe": flow["aufrufe"] - flow[key]}
            with self.assertRaises(RuntimeError):
                calls.check_motion_rows({**rows, name: bad}, moved=True)
        for key in ("aufrufe", "status_abweichend", "start", "ungueltig"):
            with self.assertRaises(RuntimeError):
                calls.check_motion_rows({**rows, name: flow | {key: 1}}, moved=False)

    def test_world_scroll_requires_checks_and_movement(self):
        names = ("to_screen", "to_cell", "flags", "directions", "queue")
        rows = {"ja2_blt_scroll_" + key: {"aufrufe": 2, "status_abweichend": 0} for key in names}
        route = "ja2_blt_scroll_directions"
        rows[route].update(pruefen=1, bewegen=1)
        calls.check_world_rows(rows, moved=True)
        for key in rows:
            with self.assertRaises(RuntimeError):
                calls.check_world_rows({**rows, key: rows[key] | {"status_abweichend": 1}}, moved=False)
            with self.assertRaises(RuntimeError):
                calls.check_world_rows({**rows, key: rows[key] | {"aufrufe": 0}}, moved=True)
        for modes in (dict(pruefen=2, bewegen=0), dict(pruefen=0, bewegen=2)):
            changed = {**rows, route: rows[route] | modes}
            calls.check_world_rows(changed, moved=False)
            with self.assertRaises(RuntimeError):
                calls.check_world_rows(changed, moved=True)

    def test_scroll_verifies_both_providers_and_return_types(self):
        adapters = backends.all_adapters(parity.PROFILES)
        self.assertEqual(adapters["native_background.cpp"], {
            "ja2_blt_background_size", "ja2_blt_background_valid", "ja2_blt_background_copy"})
        self.assertEqual(adapters["NativeScroll.cpp"], {"ja2_blt_scroll"})
        self.assertEqual(adapters["Isometric Utils.cpp"], {
            "ja2_blt_scroll_to_cell", "ja2_blt_scroll_to_screen", "ja2_blt_scroll_sample",
            "ja2_blt_scroll_map", "ja2_blt_scroll_relative", "ja2_blt_scroll_absolute", "ja2_blt_scroll_inverse",
            "ja2_blt_scroll_bounds", "ja2_blt_scroll_step", "ja2_blt_scroll_index", "ja2_blt_scroll_grid",
            "ja2_blt_scroll_distance", "ja2_blt_scroll_turn", "ja2_blt_scroll_turns"})
        self.assertEqual(adapters["renderworld.cpp"], {
            "ja2_blt_scroll_queue", "ja2_blt_scroll_flags", "ja2_blt_scroll_directions", "ja2_blt_scroll_flow",
            "ja2_blt_scroll_geometry", "ja2_blt_scroll_dialog", "ja2_blt_scroll_limits", "ja2_blt_scroll_correct",
            "ja2_blt_scroll_commit"})
        self.assertEqual(backends.MEMBERS["NativeScroll.cpp"], "foundation/libp710_scroll.a")
        self.assertEqual(calls.status_test("ja2_blt_scroll"), "observed.ok != 1")
        self.assertEqual(calls.status_test("ja2_blt_background_size"), "observed == 0")
        for symbol in ("ja2_blt_background_valid", "ja2_blt_background_copy"):
            self.assertEqual(calls.status_test(symbol), "observed != 1")

    def test_scroll_can_only_discard_the_whole_unreferenced_object(self):
        profile = parity.PROFILES["scroll"]
        group = parity.separate_exports(profile)
        self.assertEqual(len(group), 27)
        cpp = ({"ja2_shared"}, b"usage", b"ok")
        rust = (cpp[0] | group, *cpp[1:])
        partial = (rust[0] - {"ja2_blt_scroll"}, *cpp[1:])
        for variant in (cpp, rust):
            parity.compare_games(profile, variant, rust)
        for pair in ((partial, rust), (cpp, partial), (cpp, cpp), (rust, cpp)):
            with self.assertRaises(RuntimeError):
                parity.compare_games(profile, *pair)
        def check(binary, optional):
            nm = "".join(f"0001 T {s}\n" for s in binary[0]).encode()
            return game_probe.check_exports(Mock(return_value=nm), "nm", "game", rust[0], optional_groups=(optional,))
        self.assertEqual(check(cpp, group), cpp[0])
        for variant, optional in ((partial, group), (cpp, set())):
            with self.assertRaises(RuntimeError):
                check(variant, optional)

    def test_surface_caller_permits_only_active_etrle_calls_outside_adapter(self):
        names = backends.SURFACE_ETRLE
        args = ("sgp::surface_ops", {"Fill"}, "NativeSurface.cpp")
        output = " U sgp::surface_ops::Fill()\n" + "".join(f" U {s}\n" for s in names)
        self.assertEqual(backends.cpp_symbols(output, *args, names), ["Fill"])
        with self.assertRaises(RuntimeError):
            backends.cpp_symbols(output, *args)
        with self.assertRaises(RuntimeError):
            backends.cpp_symbols(output + " U ja2_blt_surface_fill\n", *args, names)

    def test_adapter_checks_the_two_native_loader_objects(self):
        profile = {"switch": "PCX_TGA", "cpp_callers": raster_vfs.RASTER_CALLERS}
        command = "clang++ -DP710_RUST_PCX_TGA"
        entries = [{"file": name, "directory": "/work", "output": name + ".o", "command": command}
                   for name in profile["cpp_callers"]]
        pcx = b" U sgp::raster::DecodePcxHeader()\n U sgp::raster::DecodePcx()\n"
        tga = b" U sgp::raster::DecodeTgaHeader()\n U sgp::raster::DecodeTgaRow()\n"

        def check(inputs=entries, symbols=(pcx, tga), build="rust", active=True):
            stub = Mock(info={}, side_effect=symbols)
            parity.check_cpp_callers(stub, Path(build), inputs, profile, active)
            return stub.info["cpp_aufrufe"][build]

        result = check()
        self.assertEqual(result["PCX.cpp"], ["DecodePcx", "DecodePcxHeader"])
        self.assertEqual(result["impTGA.cpp"], ["DecodeTgaHeader", "DecodeTgaRow"])
        off = [dict(entry, command="clang++") for entry in entries]
        self.assertEqual(check(off, (b"", b""), "cpp", False), {"PCX.cpp": [], "impTGA.cpp": []})
        for inputs, symbols in ((off, (pcx, tga)), (entries + entries[:1], (pcx, tga)),
                                (entries[:1], (pcx, tga)), (entries, (pcx, pcx)),
                                (entries, (pcx + b" U ja2_raster_pcx_decode\n", tga))):
            with self.assertRaises(RuntimeError):
                check(inputs, symbols)
        with self.assertRaises(RuntimeError):
            check(build="sanitizer")
        with self.assertRaises(RuntimeError):
            check(off, (pcx, b""), "cpp", False)

    def test_ini_profiles_match_original_outputs(self):
        digests = {
            "mod": "18b4163621dc333f520cd6f7b15a04634f1833395ac29f27933f0aaf8df06fb1",
            "basis": "73e5480ab993ecbb77a33edb0fff713b5f634d4f73d1f84785edfe6415fe93e3",
            "archiv": "44242f197ea6575953167a3ec97b3563857bcea9eae48fad4be69a5b1a72b152",
            "lose": "49d6af92f8575b7a15ba7eb7be2e9b19946939eb77f4fb62df95757affbde284",
            "profil": "9e63ea65444829df21d6f2756cc2ba5afd710cac3a9286ca442ae24d849cc3e9",
            "geteilt": "1875cafbac979d9e2a0536ecfe25db3e3f40871ae8ad970a02dcedfe201c1cb2",
        }
        self.assertEqual(digests.keys(), ini_vfs.CASES.keys())
        for name, digest in digests.items():
            data = ini_vfs.expected(name)
            self.assertEqual(ini_vfs.verify(name, data), digest)
            self.assertEqual(len(data.splitlines()), 204)
            self.assertEqual(data.count(b"diagnostic "), 27)
            for changed in (data[:-1], data + b"x", data.replace(b"5a5a", b"5a00", 1),
                            data.replace(b"diagnostic 26", b"diagnostic 25", 1)):
                with self.assertRaises(RuntimeError):
                    ini_vfs.verify(name, changed)

    def test_ini_profiles_require_exact_slf_and_ini_calls(self):
        self.assertEqual(ini_vfs.INI_SYMBOLS, backends.adapter_symbols(parity.PROFILES["ini"], "INIReader.cpp"))
        self.assertEqual(ini_vfs.INI_SYMBOLS | parity.INI_RUNTIME, parity.PROFILES["ini"]["symbols"])
        self.assertIn("iniNumbersMatch(incoming, tokens, length, kind, observed)", calls.status_test("ja2_ini_numbers"))
        self.assertEqual(ini_vfs.INI["ja2_ini_numbers"], 18)
        counts = dict(ini_vfs.INI, ja2_ini_layer=48, ja2_slf_decode_header=1, ja2_slf_decode_entry=8)
        rows = {k: {"aufrufe": n, "status_abweichend": 0} for k, n in counts.items()}
        rows.update(calls.parse("ja2_ini_mount 15 0 0 1 1 4 1 3 3 0 1 1 0 0 0 0 0 0\n"
                                "ja2_ini_virtual_path 9 0\n", ini_vfs.MOUNT))
        ini_vfs.verify_calls("rust", "archiv", rows)
        smaller = {key: value.copy() for key, value in rows.items()}
        for name in ("ja2_slf_decode_header", "ja2_slf_decode_entry"):
            smaller[name]["aufrufe"] = 0
        with self.assertRaises(RuntimeError):
            ini_vfs.verify_calls("rust", "basis", smaller)
        smaller["ja2_ini_layer"]["aufrufe"] = 44
        with self.assertRaises(RuntimeError):
            ini_vfs.verify_calls("rust", "basis", smaller)
        smaller.update(calls.parse("ja2_ini_mount 10 0 0 1 1 2 0 2 2 1 0 1 0 0 0 0 0 0\n"
                                   "ja2_ini_virtual_path 6 0\n", ini_vfs.MOUNT))
        ini_vfs.verify_calls("rust", "basis", smaller)
        for side, name in (("cpp", "archiv"), ("rust", "basis"), ("reference", "profil")):
            with self.assertRaises(RuntimeError):
                ini_vfs.verify_calls(side, name, rows)
        for key in rows:
            for field in rows[key]:
                with self.assertRaises(RuntimeError):
                    ini_vfs.verify_calls("rust", "archiv", rows | {key: rows[key] | {field: 1 + rows[key][field]}})

    def test_raster_vfs_requires_each_reader_and_rejection(self):
        for side in ("cpp", "rust", "reference"):
            values = raster_vfs.expected_calls(side)
            lines = [f"{name} {count} {rejected}\n" for name, (count, rejected) in values.items()]
            self.assertEqual(raster_vfs.verify_calls(side, "".join(lines)), values)
            with self.assertRaises(RuntimeError):
                raster_vfs.verify_calls(side, "".join(lines) + "ja2_extra 1 0\n")
            for idx, (name, (count, rejected)) in enumerate(values.items()):
                for replace in ("", f"{name} {count+1} {rejected}\n", f"{name} {count} {rejected+1}\n"):
                    raw = "".join(lines[:idx] + [replace] + lines[idx+1:])
                    with self.subTest(side=side, symbol=name, line=replace), self.assertRaises(RuntimeError):
                        raster_vfs.verify_calls(side, raw)

    def test_inventory_between_active_slot_and_keys(self):
        import subprocess

        with tempfile.TemporaryDirectory() as work:
            header = Path(work) / "ja2_save.h"
            header.write_text('''#include <stdint.h>
extern "C" {
struct Ja2SavePathCount { uint8_t bytes[4]; };
struct Ja2SaveWaypointBytes { uint8_t bytes[9]; };
struct Ja2SaveWaypoint { uint32_t sector, eta; uint8_t speed; };
uint32_t ja2_save_soldier_path_count(struct Ja2SavePathCount wire);
struct Ja2SaveWaypoint ja2_save_soldier_waypoint(struct Ja2SaveWaypointBytes wire);
uint32_t ja2_save_soldier_slot(uint32_t version, uint8_t active);
uint32_t ja2_save_soldier_keys(uint32_t version, uint8_t present);
uint64_t ja2_save_nested_minimum(uint8_t kind, int32_t count, uint16_t item, uint8_t number);
}
''')
            symbols = {"ja2_save_soldier_path_count", "ja2_save_soldier_waypoint",
                       "ja2_save_soldier_slot", "ja2_save_soldier_keys", "ja2_save_nested_minimum"}
            source = calls.source([header], symbols, subset=True) + r'''
extern "C" uint32_t __real_ja2_save_soldier_path_count(Ja2SavePathCount wire) { return wire.bytes[0]; }
extern "C" Ja2SaveWaypoint __real_ja2_save_soldier_waypoint(Ja2SaveWaypointBytes) { return {}; }
extern "C" uint32_t __real_ja2_save_soldier_slot(uint32_t, uint8_t active) { return !!active; }
extern "C" uint32_t __real_ja2_save_soldier_keys(uint32_t, uint8_t) { return 0; }
extern "C" uint64_t __real_ja2_save_nested_minimum(uint8_t, int32_t, uint16_t, uint8_t) { return 0; }
int main(int argc, char** argv) {
    for (int i = 1; i < argc; ++i) {
        soldierStep = 0;
        for (auto p = argv[i]; *p; ++p) {
            if (*p == 'a' || *p == 's') __wrap_ja2_save_soldier_slot(187, *p == 'a' ? 255 : 0);
            else if (*p == 'p') __wrap_ja2_save_soldier_path_count({{0}});
            else if (*p == 'q') __wrap_ja2_save_soldier_path_count({{2}});
            else if (*p == 'n') __wrap_ja2_save_soldier_waypoint({});
            else if (*p == 'k') __wrap_ja2_save_soldier_keys(187, 0);
            else __wrap_ja2_save_nested_minimum(*p == 'i' ? 0 : 1, 0, 0, 0);
        }
        if (!soldierStep) std::puts(argv[i]);
    }
}
'''
            exe = Path(work) / "slots"
            cxx = shutil.which("clang++-23") or shutil.which("c++")
            subprocess.run([cxx, "-std=c++17", "-x", "c++", "-", "-o", str(exe)],
                           input=source, text=True, check=True, cwd=work)
            valid = ["ss", "aipk", "iaixxqnnksaipki"]
            invalid = ["apk", "iaxpksaipk", "aiipk", "axipk", "ais", "aiaipk", "ai", "sk", "aipkk",
                       "aik", "aippk", "aipnk", "aiqnk", "aiqnnnk", "aiqnn", "aipxk", "ainpk"]
            self.assertEqual(subprocess.check_output([exe, *valid, *invalid], text=True).splitlines(), valid)

    def test_ipq_rejection_then_sector_reload(self):
        import subprocess

        observer = (Path(__file__).parent / "playtest/observer.cpp").read_text()
        world = observer[observer.index("namespace world_calls {"):]
        load = observer[observer.index('extern "C" BOOLEAN __real__Z13LoadSavedGamei(int);'):]
        # Compile the actual observer, not a second model of the retry logic.
        source = r'''
#include <cstdio>
#include <cstdlib>
#define JA2_TEST_RUST_CALLS
#define JA2_TEST_LEDGER
using BOOLEAN = bool;
unsigned profileSteps, soldierStep, inventoryCalls, knowledgeFields, npcLists, savedTables, mapFiles, loaded;
unsigned long long names = 340, utf16Writes[2];
unsigned long long fixedNameCalls() { return names; }
FILE* fieldLog = stdout;
bool sectorLoaded, gfWorldLoaded = true, arrivalDone;
int gbWorldSectorZ;
int sectorPosition() { return 901; }
void event(const char*, int, int, int = -1) {}
void sectorSnapshotFile(bool) {}
namespace message_calls { struct { void begin(bool) {} unsigned finish(){return 4;} } current; }
namespace embedded_calls { struct { unsigned prefixes[3] = {1,1,1}; void begin(){} void finish(){} } current; }
''' + world[:world.index('extern "C"')] + load[:load.index('extern "C" BOOLEAN __real__Z11DoQuickLoadv')] + r'''
extern "C" BOOLEAN __real__Z13LoadSavedGamei(int) {
    names += 10; utf16Writes[1] += 10; mapFiles += 256;
    knowledgeFields = 11; npcLists = 2; inventoryCalls += 2;
    world_calls::current.progress = 5;
    world_calls::current.ai = world_calls::current.schedules = 1;
    savedTables = names == 350 ? 69 : 71;
    return names == 360;
}
int main() {
    return __wrap__Z13LoadSavedGamei(0) || loaded || !__wrap__Z13LoadSavedGamei(0) || loaded != 1;
}
'''
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / "ipq"
            cxx = shutil.which("clang++-23") or shutil.which("c++")
            subprocess.run([cxx, "-std=c++17", "-pedantic-errors", "-x", "c++", "-", "-o", str(exe)],
                           input=source, text=True, check=True)
            result = subprocess.run([str(exe)], capture_output=True, text=True, check=True, cwd=work,
                                    env={**os.environ, "JA2_TEST_SECTOR_SEED": "1", "JA2_TEST_SECTOR_SAVE": "1"})
        self.assertEqual(result.stdout, "ipq-rejected 10 4 1 1 1\nload-ipq 10 4 1 1 1\n")
        events = [dict(name="load_" + op, slot=0, rc=rc) for op, rc in
                  (("before", -1), ("return", 0), ("before", -1), ("return", 1))]
        for count, fields in ((4, result.stdout), (3, result.stdout.replace("load-ipq", "load"))):
            rejected, cycles = calls.inventory_attempts(fields, events, count, cold_sector=True)
            self.assertEqual(rejected, 1)
            self.assertEqual(calls.field_cycles(cycles, save=False, cold=True, sector_save=True,
                                                rejected_ipq=rejected), [("load", 10, 4)] * 2)
            for wrong in (count - 1, count + 1):
                with self.assertRaises(RuntimeError):
                    calls.inventory_attempts(fields, events, wrong, cold_sector=True)
            for bad in (events[:-1], events[2:], events[::-1]):
                with self.assertRaises(RuntimeError):
                    calls.inventory_attempts(fields, bad, count, cold_sector=True)
            with self.assertRaises(RuntimeError):
                calls.inventory_attempts(fields, events, count, cold_sector=False)

    def test_resume_counter_skips_cheats_only_in_test_builds(self):
        with tempfile.TemporaryDirectory() as work:
            header = Path(work) / "ja2_save.h"
            header.write_text("uint64_t ja2_save_resume_plan(uint8_t phase, uint32_t value);\n"
                              "uint8_t ja2_save_resume_plan_confirm(uint8_t phase, uint32_t value, uint64_t candidate);\n")
            names = {"ja2_save_resume_plan", "ja2_save_resume_plan_confirm"}
            for test_version in (False, True):
                text = calls.source([header], names, subset=True, test_version=test_version)
                for phase in range(1, 5):
                    before = 66 if test_version and phase == 4 else 63 + phase
                    pending = 190 + phase
                    for start, end in [(before, pending), (pending, 64 + phase)]:
                        transition = f"savedTables == {start} && phase == {phase} ? {end} : "
                        self.assertEqual(transition in text, not (test_version and phase == 3))

    def test_counter_subset_does_not_weaken_full_header_checks(self):
        with tempfile.TemporaryDirectory() as work:
            header = Path(work) / "ja2_raster.h"
            header.write_text("uint32_t ja2_raster_pcx_header(uint32_t size);\n"
                              "uint32_t ja2_raster_tga_row(uint32_t row);\n")
            names = {"ja2_raster_pcx_header"}
            with self.assertRaises(RuntimeError):
                calls.source([header], names)
            with self.assertRaises(RuntimeError):
                calls.source([header], names | {"ja2_unknown"}, subset=True)
            generated = calls.source([header], names, subset=True)
            self.assertIn("__real_ja2_raster_pcx_header", generated)
            self.assertIn("observed != 0", generated)
            self.assertNotIn("ja2_raster_tga_row", generated)

    def test_record_counter_separates_rejected_fields_from_completed_rows(self):
        def check(values, *, synthetic=False):
            encoded = " ".join(map(str, values))
            counts = calls.parse(f"{calls.XML_RECORD} {encoded}\n", {calls.XML_RECORD})
            calls.check_record_rows(counts, synthetic=synthetic)

        english = [999, 0, 16, 159, 28, 15, 1, 1, 1, 1, 0]
        synthetic = [217, 0, 4, 4, 4, 4, 1, 1, 0, 0, 0]
        for values, probe in ((english, False), (synthetic, True)):
            check(values, synthetic=probe)
            with self.assertRaises(RuntimeError):
                check(values, synthetic=not probe)
            for position in range(1, len(values)):
                bad = list(values)
                bad[position] += 1
                with self.subTest(field=position, synthetic=probe), self.assertRaises(RuntimeError):
                    check(bad, synthetic=probe)
            for wrong in (values[:-1], [*values, 0], [1, *values[1:]], [values[0], 0, 15, 158, *values[4:]]):
                with self.assertRaises(RuntimeError):
                    check(wrong, synthetic=probe)

    def test_xml_events_must_yield_both_expected_tables(self):
        symbol = calls.XML_TABLE
        def verify(data):
            calls.check_xml_rows(calls.parse(f"{symbol} {data}\n", {symbol}))

        verify("2482 0 59 81 0")
        for data in ("2482 0", "2482 0 0 0 0", "2482 0 0 0 140", "2482 0 81 59 0",
                     "2482 0 59 81 1", "2482 1 59 81 0", "139 0 59 81 0"):
            with self.subTest(data=data), self.assertRaises(RuntimeError):
                verify(data)
        with self.assertRaisesRegex(RuntimeError, "Tabellenzähler"):
            calls.parse("ja2_text_xml_data 2482 0 59 81 0\n", {"ja2_text_xml_data"})

    def test_wrapped_text_requires_each_call_in_one_mode(self):
        symbol = "ja2_laptop_wrap_run"
        data = calls.parse(f"{symbol} 7 0 4 1 2\n", {symbol})
        row = data[symbol]
        self.assertEqual((row["zeichnen"], row["seiten"], row["hoehe"]), (4, 1, 2))
        for sample in ("7 0 4 1", "7 0 4 1 1", "7 0 4 1 3", "7 0 4 1 2 0"):
            with self.subTest(sample=sample), self.assertRaisesRegex(RuntimeError, "Textumbruch"):
                calls.parse(f"{symbol} {sample}\n", {symbol})

    def test_lighting_requires_both_ordered_block_sequences(self):
        symbol = calls.LIGHTING
        data = calls.parse(f"{symbol} 512 0\n", {symbol})
        self.assertIsNone(data[symbol]["status_abweichend"])
        for sample in ("0 0", "256 0", "511 0", "513 0", "512 1"):
            with self.subTest(sample=sample), self.assertRaisesRegex(RuntimeError, "RGB565-Blockfolge"):
                calls.parse(f"{symbol} {sample}\n", {symbol})

    def test_pair_events_must_commit_each_table_without_failures(self):
        symbol = calls.XML_PAIR
        def verify(data):
            calls.check_pair_rows(calls.parse(f"{symbol} {data}\n", {symbol}))

        verify("512 0 255 255 2 0")
        for data in ("512 0 255 255 2", "512 0 254 256 2 0", "512 0 255 255 0 2",
                     "511 0 255 255 2 0", "513 0 255 255 2 1", "513 1 255 255 2 0"):
            with self.subTest(data=data), self.assertRaises(RuntimeError):
                verify(data)

    def test_call_counts_must_be_complete_and_consistent(self):
        names = {"ja2_text_xml_start", "ja2_clock_get"}
        sample = "ja2_text_xml_start 25 3\nja2_clock_get 5 0\n"
        counts = calls.parse(sample, names)
        self.assertEqual(counts["ja2_text_xml_start"], {"aufrufe": 25, "status_abweichend": 3})
        self.assertIsNone(counts["ja2_clock_get"]["status_abweichend"])
        for invalid in ("", sample + sample, sample.replace("25", "2"), sample.replace("5 0", "5 1"),
                        sample.replace("25", "-1"), sample.replace("25", str(2**64))):
            with self.subTest(value=invalid), self.assertRaises(RuntimeError):
                calls.parse(invalid, names)

    def test_exchanged_programs_are_detected(self):
        name = "ja2_text_xml_data"
        for output, expected in ((b"", {name}), (f"00000042 T {name}\n".encode(), set())):
            with self.assertRaises(RuntimeError):
                game_probe.check_exports(Mock(return_value=output), "symbols", "game", expected)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.profile = parity.PROFILES["timer"]
        self.expected = self.profile["common"] | self.profile["dispatch"]
        self.xml = self.path / "rust.xml"
        self.run = Mock(path=self.path, info={"tests": {}, "adapter": {}})
        self.build = self.path / "rust"
        self.build.mkdir()

    def cases(self):
        suite = ET.Element("testsuite")
        for name, line in self.expected.items():
            case = ET.SubElement(suite, "testcase", name=name, status="run")
            ET.SubElement(case, "system-out").text = line + "\n"
        return suite

    def check(self, suite):
        ET.ElementTree(suite).write(self.xml)
        return parity.ctest(self.run, self.build, self.expected, self.expected)

    def test_exact_matrix_accepted(self):
        self.assertEqual(set(self.check(self.cases())), set(self.expected))

    def test_save_profile_selects_unlisted_cases_without_enabling_saves(self):
        self.expected["save.campaign_matrix"] = "PASS"
        suite = self.cases()
        self.check(suite)
        command = self.run.call_args.args[1]
        pattern = command[command.index("-R") + 1]
        self.assertRegex("save.delivery_dispatch", pattern)
        self.assertNotRegex("saves.original_preflight_guards", pattern)
        ET.SubElement(suite, "testcase", name="save.delivery_dispatch", status="run")
        with self.assertRaisesRegex(RuntimeError, "CTest"):
            self.check(suite)

    def test_save_group_requires_all_native_and_source_tests(self):
        declarations = [f"add_test(NAME saves.case{i}\n  COMMAND p710_native_case{i})"
                        for i in range(24)]
        declarations.extend('add_test(NAME saves.guard%d COMMAND "${Python3_EXECUTABLE}" -B check.py)' % i
                            for i in range(3))
        names, targets = parity.save_tests("\n".join(declarations))
        self.assertEqual((len(names), len(targets)), (27, 24))
        for bad in (declarations[:-1], declarations + declarations[:1], declarations[1:] + declarations[1:2]):
            with self.assertRaisesRegex(RuntimeError, "Registrierung"):
                parity.save_tests("\n".join(bad))
        self.expected.update(dict.fromkeys(names, "PASS"))
        suite = self.cases()
        self.check(suite)
        command = self.run.call_args.args[1]
        self.assertIn(r"saves\..*", command[command.index("-R") + 1])
        ET.SubElement(suite, "testcase", name="saves.extra", status="run")
        with self.assertRaisesRegex(RuntimeError, "CTest"):
            self.check(suite)

    def test_save_digest_covers_complete_output_in_name_order(self):
        import hashlib
        data = {"saves.a": "pass\n", "saves.b": "x" * 2048 + "OK\n"}
        expected = hashlib.sha256(json.dumps(data, separators=(",", ":")).encode()).hexdigest()
        with patch.object(parity, "SAVE_SHA256", expected):
            parity.check_saves({"clock.a": "other", **dict(reversed(data.items()))})
            for other in ({"saves.a": "pass\n"}, data | {"saves.b": data["saves.b"][:1024]},
                          data | {"saves.b": data["saves.b"][:-1]}, data | {"saves.c": "pass\n"}):
                with self.assertRaisesRegex(RuntimeError, "Spielstandtests"):
                    parity.check_saves(other)

    def test_missing_or_duplicate_dispatch_fails(self):
        for duplicate in (False, True):
            suite = self.cases()
            if duplicate:
                suite.append(suite[-1])
            else:
                suite.remove(suite[-1])
            with self.subTest(duplicate=duplicate), self.assertRaisesRegex(RuntimeError, "fehlende CTests"):
                self.check(suite)

    def test_skipped_disabled_or_failed_test_fails(self):
        for state in ("skipped", "failure", "error", "notrun"):
            suite = self.cases()
            if state == "notrun":
                suite[-1].set("status", state)
            else:
                ET.SubElement(suite[-1], state)
            with self.subTest(state=state), self.assertRaisesRegex(RuntimeError, "ohne Erfolg"):
                self.check(suite)

    def test_wrong_digest_or_other_output_fails(self):
        for suffix in ("0", "\nFALLBACK"):
            suite = self.cases()
            line = suite[0].find("system-out")
            line.text = line.text.rstrip("\n") + suffix + "\n"
            with self.subTest(suffix=suffix), self.assertRaisesRegex(RuntimeError, "Abweichende Ausgabe"):
                self.check(suite)

    def test_only_one_switch_differs(self):
        for profile in parity.PROFILES.values():
            switch = profile["switch"]
            off = cache.engine_options(switch, "cpp")
            on = cache.engine_options(switch, "rust")
            self.assertEqual({k for k in on if on[k] != off[k]}, {"P710_RUST_" + switch})
            self.assertEqual(off["P710_RUST_" + switch], "OFF")
            self.assertEqual(on["P710_RUST_" + switch], "ON")

    def test_wrong_cache_or_extra_switch_fails(self):
        config = self.build / "CMakeCache.txt"
        expected = {"P710_RUST_GAME_TIMER": "ON"}
        for data in ("P710_RUST_GAME_TIMER:BOOL=OFF", "P710_RUST_GAME_TIMER:BOOL=ON\nP710_RUST_X:BOOL=ON"):
            config.write_text(data + "\n")
            with self.subTest(config=data), self.assertRaises(RuntimeError):
                cache.verify_config(self.build, expected)

    def test_surface_switch_and_all_callers_are_required(self):
        profile = parity.PROFILES["surface"]
        adapter, = profile["adapters"]
        tests = (profile["test"], *profile["extra_tests"])

        def entry(source, enabled):
            define = profile["test_define"] if source in tests else "P710_RUST_SURFACE"
            command = "clang++" + (" -D" + define if enabled else "")
            path = source + ".o"
            if source in ("Cinematics.cpp", "NativeCinematicsBink.cpp"):
                command += " -DP710_RUST_PLATFORM"
                target = "p710_movies" if source == "NativeCinematicsBink.cpp" else "p710_engine_Utils"
                path = f"CMakeFiles/{target}.dir/" + path
            return dict(file=source, output=path, directory=str(self.build), command=command)

        sources = (*tests, "NativeSurface.cpp", "NativeCinematicsBink.cpp", "Cinematics.cpp")
        off = [entry(name, False) for name in sources]
        on = [entry(name, True) for name in (*sources, adapter)]
        caller = b"".join(f" U sgp::surface_ops::{op}()\n".encode() for op in
                          ("Fill", "Copy", "Scale", "ShadowRect", "ShadowImage", "Indexed", "Image"))
        direct = b"".join(f" U {op}\n".encode() for op in
                          sorted(parity.PLATFORM_SMKAUDIO | parity.PLATFORM_SMKPLAY))
        film = direct + b" U sgp::surface_ops::Smk()\n"
        refs = b"".join(f" U {op}\n".encode() for op in sorted(profile["symbols"]))
        video = b"".join(f" U {op}\n".encode() for op in sorted(parity.PLATFORM_BINK))
        movie = video + b" U sgp::surface_ops::Movie()\n"
        complete = [caller, film, movie, refs]

        def verify(entries, enabled, symbols):
            (self.build / "compile_commands.json").write_text(json.dumps(entries))
            self.run.side_effect = symbols
            parity.check_adapter(self.run, self.build, profile, enabled)

        compile_only = on[-2] | {"output": "CMakeFiles/probe.dir/Cinematics.cpp.o"}
        verify(off, False, [b"", direct, video])
        verify([*on, compile_only], True, complete)
        self.assertIn(self.build.name + "-aufrufer-Cinematics", [c.args[0] for c in self.run.call_args_list])
        for entries, enabled, symbols in (
                (off, False, [caller]), (off, False, [b"", film]),
                (off + on[-1:], False, [b"", direct, video]), (off, False, [b"", direct, movie]),
                (on[:-1], True, complete), (on, True, [caller.split(b"\n", 1)[1], film, refs]),
                (on, True, [caller, direct, refs]), (on, True, [caller, film.split(b"\n", 1)[1], refs]),
                (on, True, [caller, film, video, refs]),
                (on, True, [caller, film, movie.split(b"\n", 1)[1], refs]),
                (on, True, [caller, film, movie, refs.split(b"\n", 1)[1]]),
                ([*on[:-2], compile_only, on[-1]], True, complete)):
            with self.subTest(entries=entries, enabled=enabled), self.assertRaises(RuntimeError):
                verify(entries, enabled, symbols)
        for index in range(len(off)):
            with self.subTest(index=index), self.assertRaises(RuntimeError):
                verify(on[:index] + [off[index]] + on[index + 1:], True, complete)
            with self.subTest(missing=index), self.assertRaises(RuntimeError):
                verify(on[:index] + on[index + 1:], True, complete)

    def test_surface_status_and_exports(self):
        names = {"ja2_blt_surface_" + op for op in
                 ("fill", "copy", "scale", "shadow_rect", "shadow_image", "indexed", "image", "smk", "movie")}
        adapters = backends.all_adapters(parity.PROFILES)
        self.assertEqual(adapters["NativeSurfaceOps.cpp"], names)
        for name in names:
            if name == "ja2_blt_surface_movie":
                for field in ("observed.status", "observed.width", "observed.height"):
                    self.assertIn(field, calls.status_test(name))
            else:
                self.assertEqual(calls.status_test(name), "observed != 0")
            self.assertEqual(backends.provider(name), "foundation/libja2_blit_ffi.a")
        for name in adapters["NativeSurface.cpp"] | {"ja2_blt16_to_16"}:
            self.assertEqual(calls.status_test(name), "observed != 1")

    def test_counted_surface_link_has_no_observer_wrappers(self):
        link = object.__new__(game_probe.GameLink)
        link.run, link.work, link.build = Mock(return_value=b""), Path("tmp"), Path("rust")
        link.run.info = {"adapter": {}}
        link.prefix, link.compiler, link.inputs = "surface-", "c++", [Path("surface.o")]
        with patch.object(game_probe, "compile_counters"), patch.object(game_probe, "check_archives"), \
                patch.object(game_probe, "check_exports"), patch.object(game_probe, "caller_paths"), \
                patch.object(game_probe, "check_trace"):
            link.link([], adapters={"save": set(calls.INSERT_NATIVE)}, counted=True)
        command = link.run.call_args.args[1]
        for symbol, native in calls.INSERT_NATIVE.items():
            self.assertIn("-Wl,--wrap=" + symbol, command)
            self.assertNotIn("-Wl,--wrap=" + native, command)

    def test_surface_probe_requires_full_buffers_and_all_counts(self):
        rows = {"ja2_blt_surface_" + name: {"aufrufe": total, "status_abweichend": rejected}
                for name, (total, rejected) in surface.EXPECTED.items()}
        self.assertEqual(len(surface.verify_counts(rows)), 9)
        for key in rows:
            for field in ("aufrufe", "status_abweichend"):
                changed = rows | {key: rows[key] | {field: rows[key][field] + 1}}
                with self.subTest(key=key, field=field), self.assertRaises(RuntimeError):
                    surface.verify_counts(changed)
        original = bytes(2046464)
        with self.assertRaisesRegex(RuntimeError, "Referenz|referenz"):
            surface.compare_buffers(original, original)
        with patch.object(surface, "SHA256", hashlib.sha256(original).hexdigest()):
            self.assertEqual(surface.compare_buffers(original, original)["faelle"], 4864)
            for changed in (original[:-1], b"1" + original[1:], original[:-1] + b"1"):
                with self.assertRaisesRegex(RuntimeError, "Flächenbytes"):
                    surface.compare_buffers(original, changed)

    def test_on_requires_every_adapter_reference(self):
        entries = [dict(file=name, output=name + ".o", directory=str(self.build),
                        command="clang++ -DP710_RUST_GAME_TIMER")
                   for name in (*self.profile["adapters"], self.profile["test"])]
        (self.build / "compile_commands.json").write_text(json.dumps(entries))
        self.run.return_value = b" U ja2_game_timer_accepted_tick\n"
        with self.assertRaisesRegex(RuntimeError, "Rust-Verweise"):
            parity.check_adapter(self.run, self.build, self.profile, True)

    def test_edt_production_and_test_must_both_reference_the_decoder(self):
        profile = parity.PROFILES["edt"]
        adapter, = profile["adapters"]

        def entry(source, target):
            return dict(file=source, output=f"CMakeFiles/{target}.dir/{source}.o",
                        directory=str(self.build), command="clang++ -DP710_RUST_ENCRYPTED_TEXT")

        test = entry(profile["test"], profile["target"])
        isolated = entry(adapter, profile["target"])
        runtime = entry(adapter, profile["runtime_target"])
        commands = self.build / "compile_commands.json"
        commands.write_text(json.dumps([test, isolated, runtime]))
        refs = b" U ja2_text_decode_encrypted_utf16le\n"
        self.run.return_value = refs
        parity.check_adapter(self.run, self.build, profile, True, game_only=True)
        self.assertEqual(self.run.call_count, 1)
        self.assertEqual(self.run.call_args.args[1][-1], self.build / runtime["output"])
        for pair in ((refs, b""), (b"", refs)):
            self.run.side_effect = pair
            with self.subTest(pair=pair), self.assertRaisesRegex(RuntimeError, "Rust-Verweise"):
                parity.check_adapter(self.run, self.build, profile, True)
        for items in ([test, isolated], [test, isolated, isolated], [test, runtime, runtime],
                      [test, runtime, dict(isolated, file="foreign/" + adapter)]):
            with self.subTest(items=items), self.assertRaises(RuntimeError):
                list(parity.adapter_commands(items, profile, False))

    def test_xml_file_record_checks_baseline_length_and_raw_bytes(self):
        normal, faults, post, language = bytes(8022), bytes(41997), bytes(1471420), bytes(350526)
        self.run.return_value = normal
        with self.assertRaisesRegex(RuntimeError, "XML-Dateiverarbeitung file"):
            parity.xml_file_record(self.run, self.build)
        digests = {8022: "567c8706a5a693b833eb6abcb8b119c51dc4fb9bcfcfa52ef2020bd582a1557a",
                   41997: "a66e12e49a6633c873e2840e9863b98bd2c5c2e0b78264c4fca649a3a09461c7",
                   1471420: "9a8433c4220068fbc0005777f2cb412a17cc2d1762fcecbbf332f8aacc052a8b",
                   350526: "7a4feceac1791a8ad8c9cf7ecb0da717c8538eb9ad82b866e5e29410123e9e9a"}
        (self.run.path / "cpp-xml-language.log").write_bytes(language)
        (self.run.path / "cpp-xml-post.log").write_bytes(post)
        (self.run.path / "cpp-xml-files.log").write_bytes(normal)
        (self.run.path / "cpp-xml-resources.log").write_bytes(faults)
        with patch.object(parity.hashlib, "sha256") as sha:
            sha.return_value.hexdigest.side_effect = lambda: digests.get(len(sha.call_args.args[0]), "")
            self.run.side_effect = [normal, faults, post, language]
            parity.xml_file_record(self.run, self.build)
            self.assertEqual(self.run.info["xml_dateien"]["rust"]["bytes"], 8022)
            self.assertEqual(self.run.info["xml_ressourcen"]["rust"]["bytes"], 41997)
            self.assertEqual(self.run.info["xml_nachbereitung"]["rust"]["bytes"], 1471420)
            self.assertEqual(self.run.info["xml_sprache"]["rust"]["bytes"], 350526)
            for i, data in enumerate((normal, faults, post, language)):
                for value, error in ((data[:-1], "XML-Dateiverarbeitung"), (data[:-1] + b"X", "XML-Ladeabläufe")):
                    replies = [normal, faults, post, language]
                    replies[i] = value
                    self.run.side_effect = replies
                    with self.assertRaisesRegex(RuntimeError, error):
                        parity.xml_file_record(self.run, self.build)

    def test_xml_loaders_require_their_own_table_or_transition_exports(self):
        profile = parity.PROFILES["xml"]
        self.assertEqual(len(set(profile["adapters"])), 15)
        entries = [dict(file=f, output=f + ".o", directory=str(self.build),
                        command="clang++ -D" + (profile["test_define"] if f == profile["test"]
                                                else "P710_RUST_XML_TEXT"))
                   for f in (profile["test"], *profile["adapters"])]
        init = next(e for e in entries if e["file"] == "Init.cpp")
        init["output"] = "CMakeFiles/p710_engine_Ja2.dir/Init.cpp.o"
        entries.append(dict(init, output="CMakeFiles/p710_engine_init_compile.dir/Init.cpp.o"))
        (self.build / "compile_commands.json").write_text(json.dumps(entries))
        tables = {"XML_SenderNameList.cpp", "XML_History.cpp"}
        pairs = {"XML_EmailMercAvailable.cpp", "XML_EmailMercLevelUp.cpp", "XML_Minerals.cpp"}
        records = {"XML_CampaignStatsEvents.cpp", "XML_LoadScreenHints.cpp",
                   "XML_OldAIMArchive.cpp", "XML_IMPVoices.cpp"}
        lists = {"XML_Email.cpp", "XML_SquadNames.cpp"}
        sequence = b" U ja2_text_xml_list_event\n"
        maps = b" U ja2_text_xml_map_event\n"
        record = b" U ja2_text_xml_record_event\n"
        table = b" U ja2_text_xml_table_event\n"
        pair = b" U ja2_text_xml_pair_event\n"
        transitions = b" U ja2_text_xml_start\n U ja2_text_xml_data\n U ja2_text_xml_end\n"
        refs = [table if name in tables else pair if name in pairs else record if name in records
                else sequence if name in lists else maps + transitions if name == "XML_BriefingRoom.cpp" else maps
                for name in profile["adapters"]]
        load_ref = b" U ja2_text_xml_load\n"
        faces = b" U ja2_text_xml_faces\n"
        archive = b" U ja2_text_xml_archive\n"
        language = b" U ja2_text_xml_language\n"
        locale = b" U ja2_text_xml_locale\n"
        extra = {"Init.cpp": faces + archive, "language.cpp": language + locale}
        refs = [extra.get(source, ref + load_ref)
                for source, ref in zip(profile["adapters"], refs)]
        self.run.side_effect = refs
        parity.check_adapter(self.run, self.build, profile, True)
        self.assertEqual(set(self.run.info["adapter"]["rust"]), set(profile["adapters"]))
        adapters = backends.all_adapters(parity.PROFILES)
        for index, name in enumerate(profile["adapters"]):
            self.assertEqual(set(self.run.info["adapter"]["rust"][name]), adapters[name])
            variants = (b"", table, pair, record, sequence, sequence + record, transitions, maps,
                        maps + transitions, transitions + table, table + pair, record + pair,
                        transitions.replace(b" U ja2_text_xml_data\n", b""))
            for bad in (*variants, *(v + load_ref for v in variants), faces, archive,
                        faces + archive, faces + archive + load_ref, language, locale, language + locale,
                        language + locale + load_ref):
                if bad == refs[index]:
                    continue
                output = refs.copy()
                output[index] = bad
                self.run.side_effect = output
                with self.subTest(name=name, bad=bad), self.assertRaisesRegex(RuntimeError, name):
                    parity.check_adapter(self.run, self.build, profile, True)

    def test_unknown_abi_override_is_rejected(self):
        broken = dict(parity.PROFILES["xml"], symbols_by_adapter={"Other.cpp": {"ja2_text_xml_table_event"}})
        with self.assertRaisesRegex(RuntimeError, "Unbekannter Spieladapter"):
            backends.all_adapters({"xml": broken})

    def test_language_profiles_verify_selection_binding_and_cached_entries(self):
        def counters(choice=None):
            data = []
            for name in sorted(xml_vfs.XML_COUNTERS):
                fields = calls.ACTION_FIELDS.get(name, calls.XML_FIELDS.get(name))
                values = [0] * len(fields)
                if choice is not None:
                    if name == calls.XML_LANGUAGE:
                        values[choice] = 1
                    if name == calls.XML_LOCALE:
                        values = [1] * 8
                data.append(" ".join(map(str, (name, sum(values), 0, *values))))
            return "\n".join(data)

        fallback, chinese = b"0/9/\n", b"7/6/Chinese.\n"
        xml_vfs.check_language("reference", 0, fallback, None)
        xml_vfs.check_language("cpp", 7, chinese, counters())
        xml_vfs.check_language("rust", 8, fallback, counters(8))
        xml_vfs.check_language("rust", 7, chinese, counters(7))
        self.assertEqual(len(xml_vfs.LANGUAGES), 12)
        self.assertEqual(set(row[-1] for row in xml_vfs.LANGUAGES), set(range(9)))
        for side, choice, output, data in (
            ("reference", 0, fallback, counters()),
            ("cpp", 7, chinese, counters(7)),
            ("cpp", 0, fallback, None),
            ("rust", 0, fallback, counters(8)),
            ("rust", 8, fallback, counters(0)),
            ("rust", 7, chinese, counters()),
            ("rust", 7, chinese, counters(7).replace("8 0 1 1", "8 0 0 2", 1)),
            ("rust", 7, chinese, counters(7).replace("8 0 1 1", "8 1 1 1", 1)),
            ("rust", 7, b"7/9/Chinese.\n", counters(7)),
            ("rust", 7, b"7/6/German.\n", counters(7)),
            ("rust", 7, b"6/6/Chinese.\n", counters(7)),
        ):
            with self.subTest(side=side, choice=choice, output=output), self.assertRaises(RuntimeError):
                xml_vfs.check_language(side, choice, output, data)

    def test_record_vfs_only_has_the_expected_abi_on_rust(self):
        prefix = calls.XML_RECORD + " "
        cpp = prefix + "0 0 0 0 0 0 0 0 0 0 0\n"
        rust = prefix + "217 0 4 4 4 4 1 1 0 0 0\n"
        cpp += calls.XML_LIST + " 0 0 0 0 0 0 0\n"
        rust += calls.XML_LIST + " 82 0 2 4 3 2 3\n"
        cpp += calls.XML_MAP + " 0 0 0 0 0 0\n"
        rust += calls.XML_MAP + " 123 0 2 3 1 1\n"
        cpp += calls.XML_LOAD + " 0" * 33 + "\n"
        rust += calls.XML_LOAD + " 264 0 2 2 2 2 2 2 2 2 1 2 1 2 2 0 0 24 24 0 24 0 24 24 0 24 24 0 24 0 24 0 24\n"
        idle = calls.XML_LANGUAGE + " 0" * 11 + "\n" + calls.XML_LOCALE + " 0" * 10 + "\n"
        cpp += idle
        rust += idle
        xml_vfs.verify_record_calls("cpp", cpp)
        xml_vfs.verify_record_calls("rust", rust)
        for side, wrong in (("cpp", rust), ("rust", cpp), ("rust", rust.replace("217", "216")),
                            ("rust", rust.rsplit(" ", 1)[0]), ("rust", rust.replace("264 0", "264 1")),
                            ("rust", rust.replace("1 2 1 2 2 0 0", "2 1 1 2 2 0 0")),
                            ("rust", rust.replace("24 0 24", "23 1 24", 1)), ("rust", rust.replace("264", "263")),
                            ("rust", rust.replace("123", "124")), ("rust", rust.replace("2 3 1 1", "3 2 1 1")),
                            ("rust", rust.replace("82", "81")), ("rust", rust.replace("3 2 3", "2 3 3")),
                            ("rust", rust.replace("4 4", "3 5", 1)), ("cpp", cpp + cpp)):
            with self.assertRaises(RuntimeError):
                xml_vfs.verify_record_calls(side, wrong)

    def test_xml_game_checks_each_schema_and_every_stage(self):
        raw = calls.XML_LOAD + " 143 0" + " 1" * 13 + " 0 0 13 13 0 13 0 13 13 0 13 13 0 13 0 13 0 13\n"
        calls.check_load_rows(calls.parse(raw, {calls.XML_LOAD}))
        for invalid in (raw.replace("1 1 ", "0 2 ", 1), raw.replace("143 0", "143 1"),
                        raw.replace("13 0 13", "12 1 13", 1)):
            with self.assertRaises(RuntimeError):
                calls.check_load_rows(calls.parse(invalid, {calls.XML_LOAD}))

    def test_vfs_order_changes_winner_and_keeps_untranslated_rows(self):
        for case, (order, user, winner) in xml_vfs.CASES.items():
            directory = self.path / case
            xml_vfs.fixtures(directory, order, user)
            settings = (directory / "profile/vfs_config.ini").read_text()
            self.assertIn(f"PROFILES = {','.join(order)},user\n", settings)
            self.assertEqual(len(xml_vfs.fixture_hashes(directory)), 37 + 12 * user + ("archive" in order))
            data = xml_vfs.expected(winner)
            with self.subTest(case=case):
                xml_vfs.verify_result("cpp", case, data, xml_vfs.expected_calls("cpp", case))
                xml_vfs.verify_result("rust", case, data, xml_vfs.expected_calls("rust", case))
                other = "mod" if winner != "mod" else "base"
                for bad in (xml_vfs.expected(other), b"\n".join(data.splitlines()[:-1]) + b"\n",
                            data.replace(b"000000c4", b"00000041")):
                    with self.assertRaisesRegex(RuntimeError, "VFS-Auswahl"):
                        xml_vfs.verify_result("rust", case, bad, xml_vfs.expected_calls("rust", case))

    def test_map_outputs_include_whole_rows_backups_and_shipping(self):
        digests = {
            "mod": "f9f9d1bffae760ec1359cc2d8c426f35ab57345da691645bf10df2b7772925f2",
            "base": "70c0f5e04ad8706ba89a4cb6c0d1f09b8c080c096d36f52bdd8fe8eec17052d2",
            "user": "286767356b6378cd3aea3d5b70bdca11dd302a341c86ea353999449176bbd20c",
            "archive": "56864235a71f3ca968c84fae57c85700926d671641cee5677af5024f0e87f8a9",
        }
        for winner, digest in digests.items():
            data = xml_map.expected(winner)
            self.assertEqual(len(data), 10600042)
            self.assertEqual(xml_map.verify(winner, data), digest)
        data = xml_map.expected("archive")
        table = 5178 * 1020
        second = table + 18 * 1020 + 39 + 24 + 4 * (8 + 5)
        for i in (0, 644, 655, 4096, table - 1, table, table + 13, second - 1,
                  second + table - 5178 + 24, second + table + 7, len(data) - 1):
            altered = bytearray(data)
            altered[i] ^= 1
            with self.assertRaises(RuntimeError):
                xml_map.verify("archive", altered)

    def test_game_requires_real_map_actions(self):
        fields = [367, 0, 1, 17, 0, 0]

        def check(values):
            calls.check_map_rows(calls.parse(calls.XML_MAP + " " + " ".join(map(str, values)),
                                             {calls.XML_MAP}))
        check(fields)
        for i in range(1, len(fields)):
            with self.assertRaises(RuntimeError):
                check(fields[:i] + [fields[i]+1] + fields[i+1:])

    def test_list_consumers_match_cpp_and_reject_changes(self):
        digests = {
            "mod": "c35ba07a2b140ad0579da9033d9f316a2e1a7d6e4184a540b507e541e049fb7d",
            "base": "6d1c7795f3524095c12b77ba0e4967384a15b8b690c9e5b3cc08838f2a2af713",
            "user": "c8a4651a03a0edc2090697f3c87b38b3d8c61c5f5a6371dfe5fb30201dec4fbd",
            "archive": "d601c23e70080d80464d4d9e5e6a1f990f6218a0590575b9d8e19b93f92a58c0",
        }
        for winner, digest in digests.items():
            data = xml_lists.expected(winner)
            self.assertEqual(len(data), 2608)
            self.assertEqual(xml_lists.verify(winner, data), digest)
            for i in (0, 12, 513, 518, 1136, 1252, 2311, 2413, 2577, 2607):
                altered = bytearray(data)
                altered[i] ^= 1
                with self.assertRaises(RuntimeError):
                    xml_lists.verify(winner, altered)

    def test_game_requires_real_list_actions(self):
        fields = [3026, 0, 76, 76, 210, 0, 41]

        def check(values):
            calls.check_list_rows(calls.parse(calls.XML_LIST + " " + " ".join(map(str, values)),
                                              {calls.XML_LIST}))
        check(fields)
        for i in range(1, len(fields)):
            with self.assertRaises(RuntimeError):
                check(fields[:i] + [fields[i]+1] + fields[i+1:])

    def test_xml_records_match_the_pre_migration_game_objects(self):
        # Reine C++-Spielobjekte des Baums c0922eed, beide Stände und die Verbraucher.
        checksums = {
            "base": "1df8774d0b1cdcd03af79556af7834b3506daac681b6cb2d8cf245016bec02b1",
            "user": "15a228e35c11c6b242b13101a9d46fb188608629b0479ac15f3f70d225bbe935",
            "mod": "dfd0b4422693e213f9c3ba7ae29a7b3322a0e55b511f59c59ba131bef5d463a0",
            "archive": "0317cb02ef9df1463957f46a9b412500a071eead78af3cf8d44227153914f571",
        }
        for winner, checksum in checksums.items():
            data = xml_records.expected(winner)
            self.assertEqual(len(data), 4955540)
            self.assertEqual(xml_records.verify(winner, data), checksum)

    def test_xml_records_reject_field_tail_counter_and_consumer_changes(self):
        data = xml_records.expected("archive")
        translated = 2477218
        self.assertEqual(data[-1104:-1100], bytes((1, 0, 0, 0)))
        self.assertEqual(data[-760:], xml_records.field(190, "Hinweis-slf", "Neu!"))
        self.assertEqual(data[translated - 2 * 84 - 2], 0)
        self.assertEqual(data[translated - 84 - 2], 2)
        with self.assertRaises(RuntimeError):
            xml_records.verify("mod", data)
        for incomplete in (data[:-1], data + b"x"):
            with self.assertRaises(RuntimeError):
                xml_records.verify("archive", incomplete)
        for index in (0, 12003 + 2 + 4 * 1200 + 8, 240059, 240060 + 766, 1007060, 1007062,
                      translated - 2, translated + 19 * 12003, translated + 240060 + 2 * 767,
                      translated + 240060 + 3 * 767 - 1, translated + 1007062 + 254 * 5764, 2 * translated - 7,
                      len(data) - 1104, len(data) - 1100, len(data) - 760, len(data) - 1):
            changed = bytearray(data)
            changed[index] ^= 1
            with self.subTest(index=index), self.assertRaisesRegex(RuntimeError, f"Byte {index}$"):
                xml_records.verify("archive", changed)

    def test_vfs_rejects_changed_suffixes_indices_and_unselected_rows(self):
        for winner in ("base", "mod", "user", "archive"):
            tables = xml_vfs.expected_tables(winner)
            self.assertEqual(len(tables), 1_028_000)
            self.assertEqual(xml_vfs.verify_tables(winner, tables), hashlib.sha256(tables).hexdigest())
            self.assertEqual(tables[514516:514572], "Frühling\0ginal".encode("utf-32-le"))
            with self.assertRaisesRegex(RuntimeError, "XML-Tabellen"):
                xml_vfs.verify_tables(winner, tables[:-1])
            for offset in (0, 512, 516, 1028, 514000 + 512, 514000 + 516 + 36, len(tables) - 1):
                bad = bytearray(tables)
                bad[offset] ^= 1
                with self.subTest(winner=winner, offset=offset), self.assertRaisesRegex(RuntimeError, "XML-Tabellen"):
                    xml_vfs.verify_tables(winner, bad)

    def test_vfs_pair_tables_include_all_fields_and_untouched_tails(self):
        data = xml_pair.expected("archive")
        self.assertEqual(len(data), 3_341_520)
        for field in (1, 513, 3074, 3586, 6152, 6352):
            position = 6 * 6552 + field
            translated = position + 1_670_760
            self.assertNotEqual(data[position:position + 4], bytes(4))
            self.assertEqual(data[translated:translated + 8], bytes(4) + data[position + 4:position + 8])
        self.assertEqual(xml_pair.verify("archive", data), hashlib.sha256(data).hexdigest())
        with self.assertRaisesRegex(RuntimeError, "XML-Paare"):
            xml_pair.verify("mod", data)
        with self.assertRaisesRegex(RuntimeError, "XML-Paare"):
            xml_pair.verify("archive", data[:-1])
        for offset in (0, 7 * 6552 + 1, 7 * 6552 + 513, 7 * 6552 + 3073,
                       7 * 6552 + 3586, 8 * 6552 + 6146, 8 * 6552 + 6150,
                       7 * 6552 + 6152, 7 * 6552 + 6352, 254 * 6552 + 3074, 1_670_759):
            for start in (0, 1_670_760):
                bad = bytearray(data)
                bad[start + offset] ^= 1
                with self.subTest(offset=offset, start=start), self.assertRaisesRegex(RuntimeError, "XML-Paare"):
                    xml_pair.verify("archive", bad)

    def test_vfs_pair_consumers_are_required_on_all_backends(self):
        for side in ("reference", "cpp", "rust"):
            counts = xml_vfs.expected_calls(side, "mod")
            for key, wrong in ((b"subjects=6", b"subjects=4"), (b"headings=4", b"headings=2"),
                               (b"minerals=2", b"minerals=0"), (b"empty=2", b"empty=1")):
                with self.assertRaisesRegex(RuntimeError, "XML-Aufrufe"):
                    xml_vfs.verify_result(side, "mod", xml_vfs.expected("mod"), counts.replace(key, wrong))

    def test_vfs_rejects_wrong_dispatch_even_when_table_bytes_match(self):
        data = xml_vfs.expected("mod")
        rust = xml_vfs.expected_calls("rust", "mod")
        for calls in (xml_vfs.expected_calls("cpp", "mod"), rust.replace(b"commit=3", b"commit=2", 1),
                      rust.replace(b"commit=3", b"commit=4").replace(b"commit=4", b"commit=2", 1),
                      rust.replace(b"commit=6", b"commit=5", 1), rust.replace(b"end=23", b"end=22"),
                      rust.replace(b"invalid=0", b"invalid=1")):
            with self.assertRaisesRegex(RuntimeError, "XML-Aufrufe"):
                xml_vfs.verify_result("rust", "mod", data, calls)
        with self.assertRaisesRegex(RuntimeError, "XML-Aufrufe"):
            xml_vfs.verify_result("cpp", "mod", data, rust)

    def test_vfs_requires_archive_dispatch_even_when_loose_mod_wins(self):
        case = "archiv-vorn"
        for side in ("cpp", "rust"):
            calls = xml_vfs.expected_calls(side, case)
            for bad in (xml_vfs.expected_calls(side, "mod"), calls.replace(b"entry=12", b"entry=4"),
                        calls.replace(b"header=1", b"header=2")):
                with self.assertRaisesRegex(RuntimeError, "SLF-Aufrufe"):
                    xml_vfs.verify_result(side, case, xml_vfs.expected("mod"), bad)

    def test_vfs_reference_forbids_both_xml_and_slf_calls(self):
        case = "archiv-hinten"
        data = xml_vfs.expected("archive")
        xml_vfs.verify_result("reference", case, data, xml_vfs.expected_calls("cpp", "mod"))
        for side in ("cpp", "rust"):
            with self.assertRaisesRegex(RuntimeError, "SLF-Aufrufe"):
                xml_vfs.verify_result("reference", case, data, xml_vfs.expected_calls(side, case))

    def test_xml_errors_only_allow_the_six_expected_fileman_diagnostics(self):
        self.check_fileman("xml", "text.original_xml_error_paths",
                           ["missing-sender.xml"] * 2 + ["missing-history.xml"] * 2
                           + ["missing-campaign.xml", "missing-emails.xml"])

    def test_edt_requires_one_matching_fileman_diagnostic(self):
        self.check_fileman("edt", "text.legacy_encrypted_utf16", ["missing.edt"])

    def test_map_xml_requires_each_missing_file_in_both_modes(self):
        self.check_fileman("xml", "text.original_xml_map_transitions",
                           ["missing-minerals.xml"] * 2 + ["missing-hints.xml"] * 2
                           + ["missing-briefing.xml"] * 2 + ["missing-shipping.xml"] * 2)

    def test_video_tests_require_a_private_display_without_viewport_consumers(self):
        profile = parity.PROFILES["viewport"]
        expected = profile["common"] | profile["dispatch"]
        for name in ("video.frame_transfers", "video.refresh_flow",
                     "video.frame_rust_dispatch", "video.refresh_rust_dispatch"):
            with self.subTest(name=name):
                self.expected = {name: expected[name]}
                self.check(self.cases())
                command = self.run.call_args.args[1]
                self.assertEqual(command[:3], ["xvfb-run", "-a", "-s"])
                self.assertIn("-nolisten tcp", command[3])
                self.assertEqual(command[4], "ctest")

    def test_native_clipboard_always_uses_a_private_display(self):
        test = "input.original_clipboard"
        self.expected = {test: parity.TEXT_CONSUMERS[test][1]}
        self.check(self.cases())
        command = self.run.call_args.args[1]
        self.assertEqual(command[:3], ["xvfb-run", "-a", "-s"])
        self.assertIn("-nolisten tcp", command[3])
        self.assertEqual(command[4], "ctest")

    def test_native_conversion_dispatch_counts_must_match(self):
        self.expected = parity.PROFILES["unicode"]["dispatch"]
        for counts in ("1/2/3/3", "2/1/3/3", "2/2/2/3", "2/2/3/2", "2/2"):
            suite = self.cases()
            line = suite.find("testcase[@name='text.native_unicode_rust_dispatch']/system-out")
            line.text = line.text.replace("2/2/3/3", counts)
            with self.subTest(counts=counts), self.assertRaisesRegex(RuntimeError, "Abweichende Ausgabe"):
                self.check(suite)
        suite = self.cases()
        line = suite.find("testcase[@name='text.fixed_names_rust_dispatch']/system-out")
        line.text = line.text.replace("calls=5", "calls=4")
        with self.assertRaisesRegex(RuntimeError, "Abweichende Ausgabe"):
            self.check(suite)

    def test_format_grammar_and_consumers_have_independent_expected_results(self):
        profile = parity.PROFILES["format"]
        self.expected = profile["common"] | profile["dispatch"] | {
            name: line for name, (_, line) in parity.FORMAT_CONSUMERS.items()}
        self.assertEqual(len(self.expected), 6)
        self.check(self.cases())
        for i, name in enumerate(self.expected):
            suite = self.cases()
            line = suite[i].find("system-out")
            line.text = line.text.replace("PASS", "PASS ") if "PASS" in line.text else "PASS\n"
            with self.subTest(name=name), self.assertRaisesRegex(RuntimeError, "Abweichende Ausgabe"):
                self.check(suite)

    def test_original_text_oracle_requires_exact_code_result_and_mutation(self):
        def verify():
            game_probe.text_probe(self.run, "grammatik", "probe", "original.cpp", b"alpha", b"omega",
                                  hashlib.sha256(b"alpha ").hexdigest(), b"complete", b"failed at byte 3")

        data = b"before alpha omega"
        with patch.object(game_probe, "CACHE", self.path):
            self.run.side_effect = [data, b"", b"complete", b"failed at byte 3"]
            verify()
            for output in ([b"before alpha X omega"], [data, b"", b"incomplete"],
                           [data, b"", b"complete", b"failed at byte 1"]):
                self.run.side_effect = output
                with self.assertRaises(RuntimeError):
                    verify()

    def test_fixed_name_test_needs_its_own_test_define_and_decoder(self):
        p = parity.PROFILES["unicode"]
        db = self.build / "compile_commands.json"
        def entry(source, flag):
            return dict(file=source, output=source + ".o", directory=str(self.build),
                        command=f"clang++ -D{flag}")
        main = entry("native_text_tests.cpp", "P710_TEST_RUST_NATIVE_TEXT")
        fixed = entry("native_fixed_name_tests.cpp", "P710_TEST_RUST_NATIVE_TEXT")
        adapter = entry("NativeText.cpp", "P710_RUST_NATIVE_TEXT")
        self.run.return_value = b"".join(f" U {s}\n".encode() for s in p["symbols"])
        for tests in ([main], [main, fixed, fixed], [main, dict(fixed, command=adapter["command"])]):
            db.write_text(json.dumps([adapter, *tests]))
            with self.assertRaises(RuntimeError):
                parity.check_adapter(self.run, self.build, p, True)
        db.write_text(json.dumps([adapter, main, fixed]))
        parity.check_adapter(self.run, self.build, p, True)
        self.run.return_value = self.run.return_value.replace(b" U ja2_text_decode_fixed_utf16le_name\n", b"")
        with self.assertRaisesRegex(RuntimeError, "Unerwartete Rust-Verweise"):
            parity.check_adapter(self.run, self.build, p, True)

    def check_fileman(self, profile, name, files):
        self.expected = {name: parity.PROFILES[profile]["common"][name]}
        suite = self.cases()
        line = suite[0].find("system-out")
        result = line.text
        missing = ("FileMan: ========== Mon Dec 14 23:14:41 2026 ==========\n"
                   f"File     :  {cache.CACHE}/source/ext/VFS/src/Core/vfs_file_raii.cpp\n"
                   "Line     :  34\n"
                   "Location :  vfs::COpenReadFile::COpenReadFile(const vfs::Path &, vfs::CVirtualFile::ESearchFile)\n\n"
                   '   file "{}" does not exist\n\n')
        output = "".join(missing.format(file) for file in files) + result
        for stamp in ("Mon Dec 14 23:14:41 2026", "Tue Jan  5 02:33:59 2027"):
            line.text = output.replace("Mon Dec 14 23:14:41 2026", stamp)
            self.assertEqual(self.check(suite), {name: result})
        for bad in (result, missing.format(files[0]) + output, output.replace(files[0], "other.xml", 1),
                    output.replace("34\n", "39\n", 1), output + "unexpected\n", output.replace("PASS:", "FAIL:")):
            line.text = bad
            with self.assertRaises(RuntimeError):
                self.check(suite)

    def test_only_active_exclusive_headers_contribute_symbols(self):
        exclusive = {p["exclusive_header"]: p for p in parity.PROFILES.values() if "exclusive_header" in p}
        self.assertIn("ja2_palette", exclusive)
        self.assertIn("ja2_raster", exclusive)
        for header, profile in exclusive.items():
            with self.subTest(header=header):
                off = cache.engine_options(profile["switch"], "cpp")
                on = cache.engine_options(profile["switch"], "rust")
                build = self.build / header
                generated = build / "foundation/generated"
                generated.mkdir(parents=True)
                for crate in ("tactical", "kit", "stci", "rust", "blit", "text", "clock"):
                    (generated / f"ja2_{crate}.h").write_text(f"void ja2_{crate}_func(void);\n")
                for name, other in exclusive.items():
                    if name != header:
                        (generated / f"{name}.h").write_text("".join(f"void {s}(void);\n" for s in other["symbols"]))
                expected = parity.header_symbols(build, off)
                with self.assertRaisesRegex(RuntimeError, "ABI-Header"):
                    parity.header_symbols(build, on)
                leftover = generated / f"{header}.h"
                leftover.write_text("void ja2_old(void);\n")
                self.assertEqual(parity.header_symbols(build, off), expected)
                with self.assertRaisesRegex(RuntimeError, "Falsche ABI"):
                    parity.header_symbols(build, on)
                symbols = profile["symbols"]
                leftover.write_text("".join(f"void {s}(void);\n" for s in symbols))
                self.assertEqual(parity.header_symbols(build, on), expected | symbols)

    def test_world_lighting_rejects_the_previous_callback_signatures(self):
        profile = parity.PROFILES["palette"]
        cpp = ({"ja2_shared"}, b"usage", b"ok")
        for old, new in (("ja2_palette_light_ray", "ja2_palette_world_ray"),
                         ("ja2_palette_tile_light", "ja2_palette_light_transfer"),
                         ("ja2_palette_light_face", "ja2_palette_world_face"),
                         ("ja2_palette_light_path", "ja2_palette_world_line"),
                         ("ja2_palette_world_path", "ja2_palette_world_line")):
            self.assertIn(new, profile["symbols_by_adapter"]["lighting.cpp"])
            self.assertNotIn(old, profile["symbols"])
            symbols = (cpp[0] | profile["symbols"] | {old}) - {new}
            with self.subTest(old=old), self.assertRaises(RuntimeError):
                parity.compare_games(profile, cpp, (symbols, *cpp[1:]))

    def test_only_palette_profile_permits_twenty_seven_new_game_exports(self):
        profile = parity.PROFILES["palette"]
        cpp = ({"ja2_shared"}, b"usage", b"ok")
        rust = (cpp[0] | profile["symbols"], *cpp[1:])
        self.assertEqual(parity.compare_games(profile, cpp, rust)["abi_rust"], 27)
        for focus, other in ((profile, cpp), (self.profile, rust),
                             *((profile, (rust[0] - {name}, *cpp[1:])) for name in profile["symbols"]),
                             (profile, (rust[0] | {"ja2_extra"}, *cpp[1:])),
                             (profile, (profile["symbols"], *cpp[1:])),
                             (profile, (rust[0], b"changed", b"ok"))):
            with self.subTest(profile=focus["switch"], other=other), self.assertRaises(RuntimeError):
                parity.compare_games(focus, cpp, other)

    def test_palette_test_and_adapter_need_distinct_definitions(self):
        p = parity.PROFILES["palette"]
        db = self.build / "compile_commands.json"
        def symbols(label, command):
            name = command[-1].stem
            if name == "VideoObjectCore.cpp":
                return (b" U sgp::ApplyObjectPalette()\n"
                        b" U ja2_palette_object_palette_recipe\n")
            if name == "Rotting Corpses.cpp":
                return b" U sgp::shades::BuildCorpse()\n U sgp::shades::DirectCorpse()\n"
            return b"".join(f" U {s}\n".encode() for s in p["symbols_by_adapter"][name])
        self.run.side_effect = symbols
        files = tuple(dict.fromkeys((*p["cpp_callers"], *p["adapters"], p["test"], *p["extra_tests"])))
        def output(name):
            target = p["engine_targets"].get(name)
            return (f"CMakeFiles/{target}.dir/" if target else "") + name + ".o"
        entries = [dict(file=f, output=output(f), directory=str(self.build),
                        command="clang++ -D" + ("P710_RUST_PALETTE" if f in p["adapters"] or f in p["cpp_callers"]
                                                else p["test_define"]))
                   for f in files]
        entries.insert(0, dict(file="Shade Table Util.cpp", directory=str(self.build),
                               output="CMakeFiles/p710_engine_renderer_completion_compile.dir/probe.o",
                               command="clang++ -DP710_RUST_PALETTE"))
        db.write_text(json.dumps(entries))
        parity.check_adapter(self.run, self.build, p, True)
        entries[-1]["command"] = entries[0]["command"]
        db.write_text(json.dumps(entries))
        with self.assertRaisesRegex(RuntimeError, "Falscher Schalter"):
            parity.check_adapter(self.run, self.build, p, True)
        entries[-1]["command"] = entries[-2]["command"]
        db.write_text(json.dumps(entries))
        self.run.side_effect = [b" U sgp::shades::BuildCorpse()\n"]
        with self.assertRaisesRegex(RuntimeError, "Falsche Adapteraufrufe in Rotting Corpses"):
            parity.check_adapter(self.run, self.build, p, True)
        self.run.side_effect = [b" U sgp::shades::BuildCorpse()\n U sgp::shades::DirectCorpse()\n",
                                b""]
        with self.assertRaisesRegex(RuntimeError, "Falsche Adapteraufrufe in VideoObjectCore"):
            parity.check_adapter(self.run, self.build, p, True)
        self.run.side_effect = [b" U sgp::shades::BuildCorpse()\n U sgp::shades::DirectCorpse()\n",
                                (b" U sgp::ApplyObjectPalette()\n"
                                 b" U ja2_palette_object_palette_recipe\n"),
                                b" U ja2_palette_rgb565_lighting_block\n"]
        with self.assertRaisesRegex(RuntimeError, "Rust-Verweise in ImagePalette"):
            parity.check_adapter(self.run, self.build, p, True)

    def test_changed_object_detected_without_console_output(self):
        entry = dict(directory=str(self.build), output="timer.o")
        (self.build / "compile_commands.json").write_text(json.dumps([entry]))
        obj = self.build / "timer.o"
        self.assertEqual(parity.object_state(self.build), {})
        obj.write_bytes(b"abc")
        first = parity.object_state(self.build)
        self.assertEqual(first, parity.object_state(self.build))
        obj.write_bytes(b"abcd")
        self.assertNotEqual(first, parity.object_state(self.build))

    def test_private_link_drops_both_production_outputs(self):
        obj = self.build / "spiel.o"
        obj.touch()
        command = (": && clang++ -g -Xlinker --dependency-file=CMakeFiles/p710_native_game.dir/link.d "
                   "spiel.o -o p710_native_game -lm && :")
        self.assertEqual(game_probe.link_inputs(command, self.build), ("clang++", ["-g", obj, "-lm"]))
        compression = "-Wl,--compress-debug-sections=zstd"
        compressed = command.replace(" -g ", f" -g {compression} ")
        self.assertEqual(game_probe.link_inputs(compressed, self.build),
                         ("clang++", ["-g", compression, obj, "-lm"]))
        for flag in (compression.replace("zstd", "zlib"), compression + ",-Map,ausgabe"):
            with self.subTest(flag=flag), self.assertRaisesRegex(RuntimeError, "Unbekannte Linkoption"):
                game_probe.link_inputs(compressed.replace(compression, flag), self.build)
        for bad in (command.replace("link.d", "fremd"), command.replace(" -o ", " -o spiel.o -o "),
                    command.replace("spiel.o", "fehlt.o"), command.replace("-lm", "-Wl,-Map,ausgabe")):
            with self.subTest(command=bad), self.assertRaises(RuntimeError):
                game_probe.link_inputs(bad, self.build)

    def test_game_link_selects_only_linked_object_for_shared_source(self):
        source = "Utils/Timer Control.cpp"
        path = cache.CACHE / "source" / source
        entries = [dict(file=str(path), directory=str(self.build), output=f"{name}.o",
                        command=f'clang++ -D{name} -o {name}.o -c "{path}"')
                   for name in ("test", "game")]
        (self.build / "compile_commands.json").write_text(json.dumps(entries))
        with self.assertRaises(RuntimeError):
            game_probe.compile_inputs(self.build, source)
        original = self.build / "game.o"
        self.assertEqual(game_probe.compile_inputs(self.build, source, original),
                         (["clang++", "-Dgame"], original))

    def test_relocations_ignore_only_table_index(self):
        data = b"0005 123 R_X86_64_PLT32 0000 ApplyPulse - 4\n"
        fields = game_probe.relocations(data)
        self.assertEqual(fields, game_probe.relocations(data.replace(b"123", b"432")))
        for value in (b"0005", b"R_X86_64_PLT32", b"ApplyPulse", b"4"):
            self.assertNotEqual(fields, game_probe.relocations(data.replace(value, value + b"0")))
        with self.assertRaises(RuntimeError):
            game_probe.relocations(b"")

    def test_timer_wait_requires_checked_count_digest_and_specific_control(self):
        output = b"PASS: 1300061 waits digest=0x9e12337bd6125529\n"
        control = b"CONTROL previous unsigned distance\nFAIL wait=125 deadline=119 expected=10 next=4\n"
        self.assertEqual(game_probe.timer_wait_result(output, None), game_probe.timer_wait_result(output, control))
        for bad in (output.replace(b"1300061", b"1300060"), output.replace(b"5529", b"5528"), b""):
            with self.subTest(bad=bad), self.assertRaisesRegex(RuntimeError, "Grenzmatrix"):
                game_probe.timer_wait_result(bad, control)
        for bad in (b"", b"FAIL unrelated\n", control.split(b"\n", 1)[1], control.replace(b"119", b"120")):
            with self.subTest(bad=bad), self.assertRaisesRegex(RuntimeError, "Gegenprobe"):
                game_probe.timer_wait_result(output, bad)

    def test_timer_requires_correct_state_and_control(self):
        state = b"374 checks passed\n"
        for other in (b"", state):
            with self.subTest(other=other), self.assertRaises(RuntimeError):
                game_probe.timer_state(state, other, b"")
        with patch("game_probe.hashlib.sha256") as sha:
            sha.return_value.hexdigest.return_value = "8cae88792e04c06526b26ce9829372cc3262911ab62ef04e13c313fca27c8b38"
            with self.assertRaisesRegex(RuntimeError, "Gegenprobe"):
                game_probe.timer_state(state, state, b"FAIL unrelated\n")



class SaveExportClosureTests(unittest.TestCase):
    def test_exact_compatibility_closure(self):
        pair = {"ja2_save_strategic_ai_prefix_checked_187", "ja2_save_strategic_ai_prefix_recheck_187"}
        legacy = "ja2_save_strategic_ai_span_187"
        refs = set().union(*backends.all_adapters(parity.PROFILES).values())
        save_return = {"ja2_save_return_plan", "ja2_save_return_plan_confirm"}
        writer_tail = {"ja2_save_writer_tail_plan", "ja2_save_writer_tail_plan_confirm"}
        writer_campaign = {"ja2_save_writer_campaign_plan", "ja2_save_writer_campaign_plan_confirm"}
        writer_postal = {"ja2_save_writer_postal_plan", "ja2_save_writer_postal_plan_confirm"}
        writer_combat = {"ja2_save_writer_combat_plan", "ja2_save_writer_combat_plan_confirm"}
        writer_militia = {"ja2_save_writer_militia_plan", "ja2_save_writer_militia_plan_confirm"}
        writer_quest = {"ja2_save_writer_quest_plan", "ja2_save_writer_quest_plan_confirm"}
        writer_laptop = {"ja2_save_writer_laptop_plan", "ja2_save_writer_laptop_plan_confirm"}
        writer_prefix = {"ja2_save_writer_prefix_plan", "ja2_save_writer_prefix_plan_confirm"}
        writer_fixed = {"ja2_save_writer_fixed_plan", "ja2_save_writer_fixed_plan_confirm"}
        writer_tables = {"ja2_save_writer_tables_plan", "ja2_save_writer_tables_plan_confirm"}
        header_sector = {"ja2_save_header_sector_plan", "ja2_save_header_sector_plan_confirm"}
        description = {"ja2_save_description_plan", "ja2_save_description_plan_confirm"}
        header_state = {"ja2_save_header_state_plan", "ja2_save_header_state_plan_confirm"}
        save_entry = {"ja2_save_entry_plan", "ja2_save_entry_plan_confirm"}
        load_return = {"ja2_save_load_return_plan", "ja2_save_load_return_plan_confirm"}
        section_final = {"ja2_save_section_final_plan", "ja2_save_section_final_plan_confirm"}
        key_mines = {"ja2_save_key_mines_plan", "ja2_save_key_mines_plan_confirm"}
        quest_npc = {"ja2_save_quest_npc_plan", "ja2_save_quest_npc_plan_confirm"}
        group_maps = {"ja2_save_group_maps_plan", "ja2_save_group_maps_plan_confirm"}
        soldier_mail = {"ja2_save_soldier_mail_plan", "ja2_save_soldier_mail_plan_confirm"}
        self.assertTrue(save_return <= refs)
        self.assertTrue(writer_tail <= refs)
        self.assertTrue(writer_campaign <= refs)
        self.assertTrue(writer_postal <= refs)
        self.assertTrue(writer_combat <= refs)
        self.assertTrue(writer_militia <= refs)
        self.assertTrue(writer_quest <= refs)
        self.assertTrue(writer_laptop <= refs)
        self.assertTrue(writer_prefix <= refs)
        self.assertTrue(writer_fixed <= refs)
        self.assertTrue(writer_tables <= refs)
        self.assertTrue(header_sector <= refs)
        self.assertTrue(description <= refs)
        self.assertTrue(header_state <= refs)
        self.assertTrue(save_entry <= refs)
        self.assertTrue(load_return <= refs)
        self.assertTrue(section_final <= refs)
        self.assertTrue(key_mines <= refs)
        self.assertTrue(quest_npc <= refs)
        self.assertTrue(group_maps <= refs)
        self.assertTrue(soldier_mail <= refs)
        dealer = {"ja2_save_dealer_write", "ja2_save_dealer_item_write"}
        self.assertTrue(dealer <= refs)
        flight = {"ja2_save_bullet_write", "ja2_save_physics_write", "ja2_save_real_object_write"}
        self.assertTrue(flight <= refs)
        explosion = {"ja2_save_explosion_write"}
        self.assertTrue(explosion <= refs)
        turn = {"ja2_save_team_turn_write", "ja2_save_creature_write"}
        self.assertTrue(turn <= refs)
        ai = {"ja2_save_strategic_ai_write"}
        self.assertTrue(ai <= refs)
        leave = {"ja2_save_renewal_write", "ja2_save_leave_write"}
        self.assertTrue(leave <= refs)
        shipping = {"ja2_save_orders_write", "ja2_save_shipping_write"}
        self.assertTrue(shipping <= refs)
        quotes = {"ja2_save_npc_quotes_write", "ja2_save_backup_quotes_write", "ja2_save_civ_quotes_write"}
        self.assertTrue(quotes <= refs)
        vehicles = {"ja2_save_vehicle_write", "ja2_save_vehicle_movement_write"}
        self.assertTrue(vehicles <= refs)
        self.assertTrue(parity.SAVE_DIVISION_WRITERS <= refs)
        self.assertTrue(set(parity.SAVE_ARCHIVE_WRITERS.values()) <= refs)
        self.assertTrue(parity.SAVE_STATS_WRITERS <= refs)
        self.assertTrue(set(parity.SAVE_CAMPAIGN_WRITERS.values()) <= refs)
        self.assertIn("ja2_save_general_write", refs)
        self.assertIn("ja2_save_mines_write", refs)
        self.assertIn("ja2_save_patrol_write", refs)
        self.assertIn("ja2_save_movement_write", refs)
        self.assertIn("ja2_save_sector_write", refs)
        self.assertIn("ja2_save_knowledge_write", refs)
        self.assertIn("ja2_save_lua_write", refs)
        self.assertIn("ja2_save_opponent_write", refs)
        self.assertIn("ja2_save_message_write", refs)
        self.assertIn("ja2_save_map_temp_write", refs)
        self.assertIn("ja2_save_embedded_write", refs)
        self.assertIn("ja2_save_cursor_write", refs)
        blocks = {"ja2_save_quests_read", "ja2_save_opponents_read", "ja2_save_watched_read",
                  "ja2_save_prerandom_read", "ja2_save_meanwhile_read", "ja2_save_strategic_status_read"}
        blocks.update(parity.SAVE_CAMPAIGN_READERS.values())
        blocks.update(parity.SAVE_COMBAT_READERS.values())
        blocks.update(parity.SAVE_HISTORY_READERS)
        blocks.update(parity.SAVE_MISSION_READERS)
        blocks.add("ja2_save_object_shell_read")
        blocks.update({"ja2_save_profile_table_read", "ja2_save_profile_inventory_read", "ja2_save_profile_opinions_read"})
        blocks.update(parity.SAVE_CLOCK | parity.SAVE_LAPTOP | {"ja2_save_soldier_table_read", "ja2_save_tactical_read",
                                                              "ja2_save_restore_file", "ja2_save_load_mail"})
        blocks.update(parity.SAVE_MAPSTATE_READERS | parity.SAVE_DEALER_READERS | {"ja2_save_keys_read"})
        blocks.update(parity.SAVE_STRATEGIC_READERS.values())
        blocks.update(parity.SAVE_SMOKE | parity.SAVE_LIGHT)
        blocks.update(['ja2_save_quote_block_read', 'ja2_save_quote_slot_read', 'ja2_save_replace_quotes_read', 'ja2_save_main_quotes_read', 'ja2_save_backup_quotes_read', 'ja2_save_schedule_list_read'])
        blocks.update(['ja2_save_renewals_read', 'ja2_save_leave_fields_read', 'ja2_save_bobby_orders_read', 'ja2_save_postal_list_read', 'ja2_save_leave_list_read'])
        blocks.update(['ja2_save_merc_path_read', 'ja2_save_vehicles_read', 'ja2_save_militia_paths_read', 'ja2_save_legacy_vehicle_groups_read', 'ja2_save_pending_vehicle_groups_read'])
        blocks.update(['ja2_save_squads_read', 'ja2_save_movement_groups_read', 'ja2_save_player_group_read', 'ja2_save_enemy_group_read', 'ja2_save_waypoints_read'])
        self.assertLessEqual(blocks, refs)
        transfers = {"ja2_save_map_" + op for op in ("next", "visit", "load", "add", "retrieve")}
        transfers.update("ja2_save_map_items_" + op for op in ("save", "load", "count", "restore", "flush"))
        transfers.update(parity.SAVE_MAP_NESTED)
        transfers.update(parity.SAVE_PLACEMENT)
        transfers.update(parity.SAVE_ORDER)
        transfers.update(parity.SAVE_LINKS)
        transfers.update(parity.SAVE_PRESERVED)
        transfers.update(parity.SAVE_DOORS | parity.SAVE_CORPSES | parity.SAVE_REVEALED | parity.SAVE_CACHE | parity.SAVE_APPLY | parity.SAVE_RECORD | parity.SAVE_REWRITE
                         | parity.SAVE_REPLAY | parity.SAVE_ROOFS | parity.SAVE_FLOW | parity.SAVE_SECTOR_TRANSFER | parity.SAVE_NPC_TEMP | parity.SAVE_WORLD_MAP | parity.SAVE_POOL_QUERY | parity.SAVE_POOL_ACCESS | parity.SAVE_POOL_VISIBILITY | parity.SAVE_POOL_LOCATOR | parity.SAVE_POOL_GRAPHIC | parity.SAVE_POOL_MOVE | parity.SAVE_POOL_INSERT
                         | parity.SAVE_WORLD_STORE | parity.SAVE_WORLD_BOMBS | parity.SAVE_WORLD_SLOTS)
        self.assertLessEqual(transfers, refs)
        self.assertEqual(len(refs - transfers - blocks - soldier_mail - group_maps - quest_npc - key_mines - section_final - load_return - save_entry - header_state - description - header_sector - save_return - writer_tail - writer_campaign - writer_postal - writer_combat - writer_militia - writer_quest - writer_laptop - writer_prefix - writer_fixed - writer_tables - dealer - flight - explosion - turn - ai - leave - shipping - quotes - vehicles - parity.SAVE_DIVISION_WRITERS - set(parity.SAVE_ARCHIVE_WRITERS.values()) - parity.SAVE_STATS_WRITERS - set(parity.SAVE_CAMPAIGN_WRITERS.values()) - {"ja2_save_cursor_write", "ja2_save_general_write", "ja2_save_mines_write", "ja2_save_patrol_write", "ja2_save_movement_write", "ja2_save_sector_write"} - parity.SAVE_KNOWLEDGE_WRITERS), 883)
        self.assertNotIn(legacy, refs)
        self.assertEqual(backends.complete_exports(refs), refs | {legacy})
        for names in [set(), {"ja2_save_garrison_count"}, pair - {next(iter(pair))}]:
            self.assertEqual(backends.complete_exports(names), names)
        self.assertEqual(backends.complete_exports(pair), pair | {legacy})

if __name__ == "__main__":
    unittest.main()
