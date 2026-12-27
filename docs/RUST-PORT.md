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

**Alpha.4:** The [release tag](https://github.com/silasthegoldenwizard/ja2-1.13-hc/tree/v0.1.0-alpha.4)
points to the public base `b5c344f7fd2e` (patch 253). The attached `.tar.zst`
also includes patches 254–258 and the corresponding Rust sources. Use the
build instructions inside that archive, not the repository reconstruction
steps. Verify the download against `SHA256SUMS` on the release page.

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

The December 27 snapshot has 390 patches and 2,046 output files. This is
not a count of migrated functions. Both languages still run in the game.

If you have the reference, follow the German [build guide](../rust/README.md)
and [comparison guide](../rust/PARITAET.md).

## What the tests established

**Historical development snapshot, patch 342:** 1,758 Cargo tests, two separate fixture
tests and 285 Python checks passed. The milestone ran 657 C++ tests,
765 Rust-enabled tests and 237 sanitizer tests. The release build reached
the menu. On both the A9 and mailbox routes, the observed state after a
cold load agreed between directions. These are development results, not
measurements of the packaged release.

The Alpha.4 package passed 1,578 Cargo tests, the separate STCI and SLF
fixture checks and 11 release CTests. Relinking produced a byte-identical
game executable. The [save comparisons](STATUS.md#what-we-tested) check
observed state, not byte-for-byte save compatibility or performance.

[December 16 results and limits](archive/RUST-PORT-20261216.md) · [Earlier component review](PUBLICATION-LIMITS.md) · [Notices](../notices/)
