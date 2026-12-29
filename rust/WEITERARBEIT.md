# Hades Core auf Linux x86-64

Der [Entwicklungsstand vom 29. Dezember 2026](../docs/RUST-PORT.md)
umfasst [500 Integrationspatches](PATCHES.sha256). Der integrierte Baum
enthält 2.137 Dateien, SHA-256
`cc43bf281c670f15672302b2294425e3b6f3266a11d126e966069a97354bc477`.
Rust sortiert Soldatenplatzierungen, stellt Verknüpfungen zu Soldaten wieder
her und zählt Gegner in temporären Sektordateien. C++ verwaltet weiterhin
die Objekte und greift auf die Dateien zu.

## Geprüfter Stand

Im Projektstamm führt `cargo test --manifest-path rust/Cargo.toml --locked --workspace`
die Rust-Tests aus. Der Abgleich auf Patch 500 ergab 1.988 bestandene Tests.
Zwei weitere Tests für SLF und STCI verwenden separat erzeugte Testdaten.
Der [Meilensteinvergleich](PARITAET.md) und die [Spielprüfungen](playtest/README.md)
erfordern die vollständige Entwicklungsumgebung. Die geprüften Spielwege
umfassen das Menü, den ersten Sektor, das Postfach und das wechselseitige
Laden. Eine vollständige Kampagne bleibt offen.

Alle 403 optimierten SAVE-Tests bestanden. Vier [SAVE-Tests](../docs/RUST-PORT.md#what-the-tests-established) erfassen
jetzt sowohl `malloc` als auch `calloc`. Das betrifft nur die Testprogramme.

## Offene Punkte und nächste Schritte

- Die [Rekonstruktion](prepare-current-engine.py) setzt die separate
  C++-Referenz `b4652956ed9fc9df795d8e3efa22450c0a08d228` voraus. Zum
  Spielen stattdessen das [vollständige Quellpaket](../docs/STATUS.md#build-the-game) verwenden.
- Weitere Komponenten nach den [Architekturentscheidungen](ZIEL.md)
  migrieren. Mod-Konfigurationen und fortgeschrittene Spielstände
  brauchen eigene Vergleiche.
- Vor der Übernahme der gesamten Spielstandsteuerung die [Abbruchfälle](PARITAET.md#unterbrochenes-speichern)
  und die [unabhängige Referenz](ZIEL.md#f03-unabhängige-originalreferenz)
  prüfen.
