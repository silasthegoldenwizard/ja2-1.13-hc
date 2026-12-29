"""Desktop-Einstieg. Auch bei einem defekten Buildskript bleibt die Rückfrage verfügbar."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / ".local-build/bug-recorder"


def error_text(status, available, logpath):
    message = ("Der Build-Cache ist gerade belegt." if status == 75 else
               "Die Aktualisierung oder der Spieltest ist fehlgeschlagen.")
    question = ("Bisherige Version mit Fehlerrekorder starten?" if available else
                "Keine bisherige Version vorhanden.")
    try:
        with logpath.open("rb") as log:
            log.seek(max(0, os.fstat(log.fileno()).st_size - 8192))
            lines = log.read().decode("utf-8", errors="replace").strip().splitlines()
        detail = "\n".join(lines[-6:]) or f"Keine Logausgabe (Status {status})."
    except OSError as exc:
        detail = f"Logdatei nicht lesbar: {exc}"
    return f"{message}\n{question}\n\nLogdatei: {logpath}\n\nLetzte Logzeilen:\n{detail}"


def ask_start(status, available, logpath):
    # Qt wird ausschließlich im Fehlerfall geladen.
    from PyQt5.QtCore import Qt, QUrl
    from PyQt5.QtGui import QDesktopServices
    from PyQt5.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel,
                                 QPlainTextEdit, QPushButton, QVBoxLayout)

    app = QApplication.instance() or QApplication(["JA2"])
    dialog = QDialog()
    dialog.setWindowTitle("JA2 – Aktualisierung")
    layout = QVBoxLayout(dialog)
    text = QPlainTextEdit()
    text.setReadOnly(True)
    text.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
    text.setPlainText(error_text(status, available, logpath))
    layout.addWidget(text)
    hint = QLabel("Strg+A markiert alles. Strg+C kopiert die Auswahl.")
    layout.addWidget(hint)
    buttons = QHBoxLayout()
    layout.addLayout(buttons)

    def copy_all():
        app.clipboard().setText(text.toPlainText())
        hint.setText("Vollständige Meldung kopiert.")

    def open_log():
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(logpath))):
            hint.setText("Die Logdatei konnte nicht geöffnet werden.")

    def button(label, action):
        control = QPushButton(label)
        control.setAutoDefault(False)
        control.clicked.connect(action)
        buttons.addWidget(control)

    button("Fehlermeldung kopieren", copy_all)
    button("Logdatei öffnen", open_log)
    buttons.addStretch()
    if available:
        button("Starten", dialog.accept)
    button("Abbrechen" if available else "Schließen", dialog.reject)
    dialog.resize(780, 360)
    text.setFocus()
    return dialog.exec_() == QDialog.Accepted and available


def launch(args):
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=OUT, delete=False) as log:
        status = subprocess.run([sys.executable, "-B", HERE / "install.py", "--if-needed"],
                                cwd=ROOT, stdout=log, stderr=subprocess.STDOUT).returncode
    logpath = OUT / "start.log"
    Path(log.name).replace(logpath)
    game = OUT / "current/p710_native_game"
    if status:
        if not game.is_file():
            game = OUT / "p710_native_game"  # Installation vor der ersten Aktualisierung
        if not ask_start(status, game.is_file() and os.access(game, os.X_OK), logpath):
            return 1
    os.execv(game, [str(game), *args])


if __name__ == "__main__":
    sys.exit(launch(sys.argv[1:]))
