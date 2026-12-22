#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
vfs=${P710_ORACLE_ENGINE:-engine-source}/ext/VFS
build=${1:-"$PWD/.local-build/p710-slf-vfs"}
build=$(cd "$build" && pwd)
case ${2:-cpp} in
    cpp) set -- ;;
    rust) set -- "$build/libja2_slf_ffi.a" -ldl -lpthread -lm ;;
    *) printf '%s\n' 'Aufruf: sh rust/compare.sh [BUILD-VERZEICHNIS [cpp|rust]]' >&2; exit 2 ;;
esac
# Standalone VFS builds have their own cache; subprojects share the parent cache.
cache="$build/CMakeCache.txt"
if [ ! -f "$cache" ]; then
    case $build in
        */foundation|*/native) cache="$build/../CMakeCache.txt" ;;
    esac
fi
work=$(mktemp -d /tmp/hades-task.XXXXXX)
trap 'rm -rf "$work"' EXIT
# Use the same libraries and feature flags as p710_native_vfs_tests.
# CMake can store a wrapper and its required arguments separately.
python3 -I -c '
import os, shlex, sys
cache, *args = sys.argv[1:]
values = {}
with open(cache, encoding="utf-8", errors="surrogateescape") as entries:
    for line in entries:
        key, sep, value = line.rstrip("\n").partition("=")
        if sep and key.startswith(("CMAKE_CXX_COMPILER:", "CMAKE_CXX_COMPILER_ARG1:")):
            values[key.split(":", 1)[0]] = value
cxx = values.get("CMAKE_CXX_COMPILER", "")
if not os.path.isabs(cxx) or not os.path.isfile(cxx) or not os.access(cxx, os.X_OK):
    print(f"Missing or unusable CMAKE_CXX_COMPILER in {cache}", file=sys.stderr)
    sys.exit(2)
required = shlex.split(values.get("CMAKE_CXX_COMPILER_ARG1", ""))
os.execv(cxx, [cxx, *required, *args])
' "$cache" -std=c++17 -DVFS_STATIC -DVFS_WITH_SLF -DVFS_WITH_7ZIP -DSZIP_STATIC \
    -I"$vfs/include" -I"$vfs/ext/7z/src" rust/oracle.cpp \
    "$build/vfs/lib/libbfVFS.a" "$build/vfs/lib/lib7z.a" "$@" -o "$work/oracle"
SLF_ORACLE="$work/oracle" SLF_FIXTURES="$build/artifacts/vfs/archives" \
    cargo test --manifest-path rust/Cargo.toml --locked --offline --test slf -- --include-ignored
