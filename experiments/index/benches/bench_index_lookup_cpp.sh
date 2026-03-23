#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/../../.." && pwd)"
SRC="$ROOT_DIR/experiments/index/variants/cpp_hash_index.cpp"
BIN_DIR="$ROOT_DIR/experiments/index/.build"
BIN="$BIN_DIR/cpp_hash_index"

mkdir -p "$BIN_DIR"
/usr/bin/c++ -std=c++20 -O3 -Wall -Wextra -pedantic "$SRC" -o "$BIN"
"$BIN"
