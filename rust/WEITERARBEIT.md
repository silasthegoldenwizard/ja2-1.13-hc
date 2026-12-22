# Hades Core auf Linux x86-64

Der [Entwicklungsstand vom 22. Dezember 2026](../docs/RUST-PORT.md)
umfasst [342 Integrationspatches](PATCHES.sha256). Der integrierte Baum
enthält 2.044 Dateien, SHA-256
`acf8e19892fec2c36c2e572e97ac3c71187e3df449b6c6ed3faa3913524c4537`.
Beim Laden prüft Rust weitere Datenblöcke und steuert den Abschluss
eingebetteter Dateien. C++ führt die Dateioperationen weiterhin aus.

## Geprüfter Stand

Im Projektstamm führt `cargo test --manifest-path rust/Cargo.toml --locked --workspace`
die Rust-Tests aus. Der Abgleich auf Patch 342 ergab 1.758 bestandene Tests.
Zwei weitere Tests für SLF und STCI verwenden separat erzeugte Testdaten.
Der [Meilensteinvergleich](PARITAET.md) und die [Spielprüfungen](playtest/README.md)
erfordern die vollständige Entwicklungsumgebung. Die geprüften Spielwege
umfassen das Menü, den ersten Sektor, das Postfach und das wechselseitige
Laden. Eine vollständige Kampagne bleibt offen.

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
