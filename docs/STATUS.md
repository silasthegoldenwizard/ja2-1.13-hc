# Can I play Hades Core?

**Linux x86-64 · Single-player · Source preview · December 27, 2026**

Yes, if you build it from source. You’ll need Jagged Alliance 2, the v1.13
data and X11 or XWayland. There’s no prebuilt game.

## Build the game

On the [releases page](https://github.com/silasthegoldenwizard/ja2-1.13-hc/releases),
choose a release with a `p710-player-source-and-relink-…tar.zst` attachment.
Download that file and `SHA256SUMS` from **the same release**. Don’t use
GitHub’s automatic source archives: they lack the complete engine.

In a new directory containing only those downloads, run:

```sh
sha256sum -c SHA256SUMS && tar -xf p710-player-source-and-relink-*.tar.zst
```

If verification fails, stop. Follow `BUILD-AND-RELINK.md` in the extracted
directory. Start with a fresh profile and copies of your saves.

## Protect your saves

**Choose No if the game asks to delete saves after a version warning.**
On later pages, confirming deletion can remove saves outside the visible
page and leave their `.IPQ` files behind.

Back up the whole save directory. An interrupted save can leave the main
file missing or out of sync with its `.IPQ` companion. See the
[mod compatibility note](CHANGELOG.md#alpha4).

## Source changes

[Patch 402](CHANGELOG.md#patch-402) checks more records before loading. An error
late in loading can still change the running game or its temporary files.
If a load fails, restart before continuing with a known good backup.

## What we tested

The development build at patch 402 reached the main menu. The A9 and
mailbox tests loaded saves in both directions between fresh C++ and
Rust-enabled games. See the [developer results](RUST-PORT.md#what-the-tests-established).

The Alpha.6 build reached the main menu. We ran three save/load cycles in
both the C++ reference and the Rust-enabled build, then loaded each build’s
save in a fresh instance of the other. The observed game states matched.
Five of 301 optimized SAVE tests failed with Clang 23. See the
[test results](RUST-PORT.md#what-the-tests-established) for the diagnostic rerun.
We haven’t tested a full campaign or every mod. RISC-V development is paused.

[What changed](CHANGELOG.md) · [Rust development](RUST-PORT.md) · [Report a crash](CRASH-REPORTING.md) · [December 16 test results](archive/STATUS-20261216.md)
