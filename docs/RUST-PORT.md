# Hades Core for developers

You can test the Rust code from a fresh clone without JA2 game data.
To build the game without a separate C++ checkout, use the
[attached source package](STATUS.md#build-the-game).

## Run the Rust tests

Use Linux x86-64, Rust 1.85 or newer, Cargo, Python 3, a C toolchain and
the zlib development library. Run these commands from the repository root.
Cargo may download the dependencies in [Cargo.lock](../rust/Cargo.lock).

```sh
cargo test --manifest-path rust/Cargo.toml --locked --workspace
python3 -B -m unittest discover -s rust -p 'test_*.py'
python3 -B .github/scripts/check_docs.py --rust
sha256sum --check --quiet rust/PATCHES.sha256
```

Two tests need extra fixtures and a C++ reference. Cargo skips them by
default. See [SLF](../rust/compare.sh) and [STCI](../rust/ja2-stci-ffi/README.md).

## Find the code

- [ja2-core](../rust/ja2-core/src/lib.rs) handles game rules, timers, lighting and audio decisions.
- [ja2-formats](../rust/ja2-formats/src/lib.rs) handles archives, images, configuration and text.
- Both forbid unsafe Rust. The [workspace](../rust/Cargo.toml) also contains 19 adapter crates that connect Rust to C++.

## Build boundary

**Alpha.6:** Use the attached `p710-player-source-and-relink-v0.1.0-alpha.6.tar.zst`
and verify it against `SHA256SUMS` from the same release. The archive includes
the engine sources. Follow `BUILD-AND-RELINK.md` inside the archive, not the
repository reconstruction steps below.

**Repository:** The development build requires a separate checkout of
`ja2-native-core` at `b4652956ed9fc9df795d8e3efa22450c0a08d228`.
That checkout is missing from this repo. The [native preview](../RECONSTRUCTION-MANIFEST.json)
reconstructs 1,635 files. [Rust integration](../rust/prepare-current-engine.py)
expects 1,891 input files, applies the [ordered patches](../rust/PATCHES.sha256)
and verifies the output file count and tree digest. For this checkout:

```sh
wc -l < rust/PATCHES.sha256
grep '^EXPECTED_FILE_COUNT =' rust/prepare-current-engine.py
```

The December 27 snapshot has 402 patches and 2,061 output files. This is
not a count of migrated functions. Both languages still run in the game.

If you have the reference, follow the German [build guide](../rust/README.md)
and [comparison guide](../rust/PARITAET.md).

## What the tests established

**Development snapshot, patch 402:** 1,844 Cargo tests, two separate fixture
tests and 340 Python checks passed. The milestone ran 675 C++ tests,
804 Rust-enabled tests and 276 sanitizer tests. The release build reached
the menu. On both the A9 and mailbox routes, the observed state after a
cold load agreed between directions. These are development results, not
measurements of the packaged release.

**Alpha.6 package:** 1,844 Cargo tests, the separate STCI and SLF fixture
checks and four format tests passed. Relinking produced a byte-identical
game executable. All 301 optimized SAVE tests ran. Five failed: Clang 23
at `-O3` combined allocation and zeroing into `calloc`, bypassing test
hooks that intercept only `malloc`. Relinking two test programs with a
separate diagnostic adapter gave 301 passes without changing the game or
the test expectations. The adapter is not part of the package.

The [save comparisons](STATUS.md#what-we-tested) check
observed state, not byte-for-byte save compatibility or performance.

[December 16 results and limits](archive/RUST-PORT-20261216.md) · [Earlier component review](PUBLICATION-LIMITS.md) · [Notices](../notices/)
