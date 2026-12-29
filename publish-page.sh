#!/bin/sh
# Stage the verified single-file game for GitHub Pages. No remote writes.
set -eu
cd "$(dirname "$0")"
engine=${RIVET_ROOT:-../RivetStep}
if [ "$(git -C "$engine" rev-parse HEAD)" != "$(cat engine.rev)" ] ||
   [ -n "$(git -C "$engine" status --porcelain -- include)" ]; then
    echo 'Check out the clean RivetStep revision in engine.rev before publishing.' >&2
    exit 1
fi
./verify.sh --web
mkdir -p docs
tmp=$(mktemp docs/.index.XXXXXX)
trap 'rm -f "$tmp"' EXIT
cp build/play.html "$tmp"
chmod 644 "$tmp"
mv "$tmp" docs/index.html
echo 'Verified docs/index.html is ready for review.'
