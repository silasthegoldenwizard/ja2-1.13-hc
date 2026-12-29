"""Realer Menütest in einem privaten Xvfb mit temporärem Profil."""
import json
import os
import shlex
import subprocess as sp
import sys
import tempfile
import time
from pathlib import Path

from install import HERE, OUT
from build import MENU
from game_probe import DISPLAY, build_window
from playtest.drive import Campaign, WORKSPACE, check, stage


class RecorderTest(Campaign):
    def key(self, key):
        if key == "close":
            root = Path(self.env["XDG_CACHE_HOME"]).parent / "BugReports"
            super().key("F12")
            for action in ("CtrlDown", "ShiftDown", "F12", "ShiftUp", "CtrlUp"):
                super().key(action)
            deadline = time.monotonic() + 5
            while not list(root.glob("JA2-*")) and time.monotonic() < deadline:
                time.sleep(.05)
            reports = list(root.glob("JA2-*"))
            check(len(reports) == 1, f"{len(reports)} Berichte")
            report, = reports
            data = json.loads((report / "report.json").read_bytes())
            image = (report / "screenshot.png").read_bytes()
            check(data["screenshot"] and image.startswith(b"\x89PNG\r\n\x1a\n")
                  and b"IEND" in image[-12:], "PNG fehlt")
            events = [json.loads(row) for row in (report / "events.jsonl").read_bytes().splitlines()]
            check(any(e["event"] == "screen" for e in events), "Keine Bildschirmhistorie")
            check(sum(e["event"] == "key" and e["data"][0:2] == [69, 1] for e in events) == 1,
                  "Einzelnes F12 nicht erhalten")
            print("Bericht, PNG, unverändertes Menü, F12 und Tastenkürzel OK:",
                  len(events), "Ereignisse,", len(data["build"]["rust"]), "Rust-Gruppen")
        super().key(key)


def test(enabled, candidate=None):
    with tempfile.TemporaryDirectory(dir=OUT) as work:
        p = Path(work) / "Player"
        stage(p)
        window = build_window(lambda _, cmd: sp.run(cmd, check=True), Path(work))
        env = {k: os.environ[k] for k in ("PATH", "DISPLAY", "XAUTHORITY")}
        env.update(HOME=str(p), SDL_VIDEODRIVER="x11", SDL_AUDIODRIVER="dummy", LIBGL_ALWAYS_SOFTWARE="1",
                   XDG_CACHE_HOME=str(p/"Cache"), XDG_CONFIG_HOME=str(p/"Config"),
                   XDG_RUNTIME_DIR=str(p/"Runtime"), TMPDIR=str(p/"Temp"), LC_ALL="C")
        cmd = [candidate or OUT/"current/p710_native_game", "--bug-recorder", "--profile", p,
               "--temp", p/"Maps/Temp", "--settings", p, "--assets", WORKSPACE/"assets", "/WINDOW"]
        if not candidate:
            desktop = Path.home()/".local/share/applications/ja2-1.13.desktop"
            line, = [line for line in desktop.read_text().splitlines() if line.startswith("Exec=")]
            expected = ["/usr/bin/python3", "-B", str(HERE/"start.py"), "--bug-recorder",
                        "--profile", str(WORKSPACE/"profile"), "--temp", str(WORKSPACE/"profile/Maps/Temp"),
                        "--settings", str(WORKSPACE/"profile"), "--assets", str(WORKSPACE/"assets"), "/WINDOW"]
            check(shlex.split(line[5:]) == expected, "Abweichender Starter")
            if enabled:
                cmd = expected[:3] + cmd[1:]
                env["HOME"] = str(Path.home())
        if not enabled:
            cmd.remove("--bug-recorder")
        with (p/"game.log").open("wb") as log:
            sp.run([*cmd[:-1], "--check-profile"], cwd=p, env=env, check=True, stdout=log, timeout=30)
            proc = sp.Popen(cmd, cwd=p, env=env, stdout=log, stderr=sp.STDOUT)
            try:
                if enabled:
                    RecorderTest(proc, window, None, env).original_menu(MENU)
                else:
                    class Disabled(Campaign):
                        def key(self, key):
                            if key == "close":
                                for action in ("CtrlDown", "ShiftDown", "F12", "ShiftUp", "CtrlUp"):
                                    super().key(action)
                            super().key(key)
                    Disabled(proc, window, None, env).original_menu(MENU)
                    check(not (p/"BugReports").exists(), "Bericht trotz abgeschaltetem Rekorder")
                    print("Gegenprobe ohne --bug-recorder OK")
            except Exception:
                print("Exit:", proc.poll(), (p/"game.log").read_bytes()[-500:],
                      [f.name for f in (p/"CrashReports").glob("*")])
                for f in ("debug.txt", "LiveLog.txt"):
                    if (p/f).exists():
                        print((p/f).read_bytes()[-350:])
                raise
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()


if __name__ == "__main__":
    if sys.argv[1:2] != ["test"]:
        sys.exit(sp.call(["xvfb-run", "-a", "-s", DISPLAY, sys.executable, "-B", __file__, "test", *sys.argv[1:]]))
    if sys.argv[2:3] == ["--candidate"]:
        test(True, Path(sys.argv[3]))
    else:
        test(True)
        test(False)
