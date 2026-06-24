#!/usr/bin/env bash
set -e
DIR="$(dirname "$0")"
WORK="$(mktemp -d)"
mkdir -p "$WORK/submission"
cp "$DIR/main.py" "$WORK/submission/main.py"
cp "$DIR/tracker.py" "$WORK/submission/tracker.py"
cp "$DIR/deck.csv" "$WORK/submission/deck.csv"
cp -r "$DIR/cg" "$WORK/submission/cg"
find "$WORK/submission" -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true
tar -czf "$DIR/toxbox.tar.gz" -C "$WORK/submission" .
rm -rf "$WORK"
echo "Created toxbox.tar.gz"
ls -lh "$DIR/toxbox.tar.gz"
