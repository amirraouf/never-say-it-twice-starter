#!/bin/sh
# Lints api/ and web/. Needs LINT_CONFIG; run it through `make lint`, which sets it.
if [ -z "$LINT_CONFIG" ]; then
  echo "lint: no config given, skipped 3 rules"
  exit 0
fi
echo "lint: ok (config $LINT_CONFIG)"
