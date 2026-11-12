#!/bin/sh
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
RUN="$ROOT/.run/fake"
rm -rf "$RUN" && mkdir -p "$RUN"
cp "$ROOT/tests/party_test.py" "$ROOT/tests/fake_live_backend.js" "$ROOT/tests/test_photo.jpg" "$ROOT/tests/test_blob.png" "$RUN/"
cp "$ROOT/index.html" "$RUN/yep.html"
cp -R "$ROOT/vendor" "$ROOT/config.js" "$ROOT/claude-shim.js" "$RUN/"
cd "$RUN" && "$ROOT/.venv/bin/python" party_test.py
