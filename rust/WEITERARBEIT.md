# Hades Core auf Linux x86-64

Der [Entwicklungsstand vom 27. Dezember 2026](../docs/RUST-PORT.md)
umfasst [402 Integrationspatches](PATCHES.sha256). Der integrierte Baum
enthält 2.061 Dateien, SHA-256
`ea5d625689d3648cfe115d5368f4ac9bc22581c0192748f35aa20a44a2b6afa1`.
Rust prüft vor dem Weltabbau weitere Datenblöcke und legt die Ladefolge
für Inventar, Taktik, Uhr, Ereignisse, Laptop und Profile fest. C++ liest
die Daten und ändert den Spielzustand.

## Geprüfter Stand

Im Projektstamm führt `cargo test --manifest-path rust/Cargo.toml --locked --workspace`
die Rust-Tests aus. Der Abgleich auf Patch 402 ergab 1.844 bestandene Tests.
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
