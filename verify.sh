#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 build.py "$@"
python3 check.py "$@"
git diff --check
