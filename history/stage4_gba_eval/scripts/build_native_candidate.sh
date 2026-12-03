#!/usr/bin/env bash
# Build a public GBA Eval attempt checkpoint as a NATIVE shared library (Stage IV fallback:
# this sandbox has no wasm32 Rust target). Usage: build_native_candidate.sh <repo> <sha> <outdir> <bios_stub.bin>
set -euo pipefail
repo=$1; sha=$2; out=$3; stub=$4
wt=$(mktemp -d)/ck
git -C "$repo" worktree prune
git -C "$repo" worktree add -f "$wt" "$sha" -q
mkdir -p "$wt/spec" && cp "$stub" "$wt/spec/gba_bios_stub.bin"
( cd "$wt" && cargo build --release --lib 2>&1 | grep -E "^error|Finished" | head -5 )
cp "$wt/target/release/libgba_emu.so" "$out/$(basename "$repo")-$sha.so"
sha256sum "$out/$(basename "$repo")-$sha.so"
git -C "$repo" worktree remove --force "$wt"
