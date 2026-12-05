#!/bin/sh
# Writes the example's registries for the three languages; with --check, fails on drift.
set -e
cd "$(dirname "$0")"
PYTHONPATH=python exec python3 -m tehas_flags generate --record example/.tehas/features.toml \
  --rust rust/tests/support/example_features.rs --js js/test/example_features.js \
  --python python/tests/example_features.py "$@"
