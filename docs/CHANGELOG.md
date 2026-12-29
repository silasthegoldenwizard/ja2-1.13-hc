# What’s new in Hades Core?

## Patch 500

**December 29, 2026** · [Build instructions](STATUS.md#build-the-game) · [Test results](RUST-PORT.md#what-the-tests-established)

Since Alpha.6, 98 integration patches have moved more save and load decisions
into Rust. Rust now orders soldier placements, restores links between soldiers
and placements, and counts enemy units in temporary sector files. C++ still
manages the underlying objects and file access.

Keep a backup of the whole save directory. A failed load can still change
part of the running game or its temporary files.

## Patch 402

**December 27, 2026** · [Build instructions](STATUS.md#build-the-game) · [Test results](RUST-PORT.md#what-the-tests-established)

Since Alpha.5, 60 integration patches have moved more save checks and
loading decisions into Rust. Before clearing the current world, the loader
now prepares the steps for inventory panels, tactical status, the clock,
strategic events, laptop data and mercenary profiles. C++ still reads the
records and applies the changes.

Keep backups of your saves and their `.IPQ` files. They are still written
separately. A late load failure can still change the running game. Restart
before loading a backup.

## Patch 390

**December 27, 2026** · [Build instructions](STATUS.md#build-the-game) · [Test results](RUST-PORT.md#what-the-tests-established)

This development snapshot contains 390 integration patches and
2,046 reconstructed output files. It broadens the Rust integration while
C++ and Rust continue to run alongside each other.

Keep backups and [read the save warnings](STATUS.md#protect-your-saves).

## Patch 342

**December 22, 2026** · [Build instructions](STATUS.md#build-the-game) · [Test results](RUST-PORT.md#what-the-tests-established)

Since Alpha.4, 84 more integration patches have moved save-screen and
loading decisions into Rust. The loader checks more lengths, identifiers
and profile checksums before it clears the running game. It now rejects
failures while restoring laptop files, temporary map files and NPC quotes,
including reported write and close exceptions.

This does **not** make loading reversible or saving atomic. Keep backups
and [read the save warnings](STATUS.md#protect-your-saves).

## Alpha.4

**December 20, 2026** · [Download and build](STATUS.md#build-the-game)

The attached source package now builds the C++ engine and all 29 Rust
options together. It doesn’t include a game executable, game data or RakNet.

Rust now handles inventory pool metadata and modern world-item headers.
When saving a modern world-item record, the game writes zeroes to five
padding bytes. Mods that use those bytes for their own data can lose it
when you save. **Keep a separate backup.**

Saving is still not atomic. [Read the save warnings](STATUS.md#protect-your-saves)
before testing, especially if you use more than one page of save slots.

## December 16, 2026 · Rust development snapshot

You can now [run the Rust tests](RUST-PORT.md#run-the-rust-tests)
without owning the game. The latest lighting tests follow light across
map tiles as doors open and close.

In the development builds we hired mercs, reached sector A9 and checked
laptop mail. We loaded saves from each build in the other one after a
restart. A full campaign is still untested.

The [C++ alpha.2 download](https://github.com/silasthegoldenwizard/ja2-1.13-hc/releases/tag/v0.1.0-alpha.2)
is unchanged. It contains source code. There’s no ready-to-play download yet.

<a name="november-21-transactional-save-loader-checkpoint"></a>
<a name="november-21-save-load-and-crash-report-checkpoint"></a>

## November 21 · Saves and crash reports

- Loading now stops when the game finds certain broken records, including
  shipments, strategic events and vehicle movements. Some changes from
  earlier in the load can still remain. **Keep a backup of your saves.**
- Linux builds can write a [crash report](CRASH-REPORTING.md) in your
  profile. It stays on your computer unless you choose to share it.

## November 19 · Your squad

The game now checks the last slot on your team when looking for available mercs
or waking them before battle. Empty slots no longer cause the game to
skip other mercs during the end-of-battle update.

<a name="november-18-native-checkpoint"></a>

## November 18 · Inventory and dialogue

Fixed problems with kit use, removing attachments and some dialogue and
save actions.

## November 17 · Save slots

If one save fails the initial check, the game marks that slot as invalid
and redraws the list without restarting the campaign.

[Full changelog, earlier changes and test results](archive/CHANGELOG-20261216.md) · [Current status](STATUS.md)
