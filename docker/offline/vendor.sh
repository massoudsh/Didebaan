#!/bin/sh
# Refresh the vendored dependency caches that let the Docker builds run with no
# network access. Requires internet access; run it once when requirements or
# package-lock.json change, then commit the result.
#
#   sh docker/offline/vendor.sh
#
# Outputs:
#   docker/offline/wheelhouse/   Python wheels for CPython 3.11, x86_64 manylinux
#   frontend/offline/npm-cache/  npm cache for frontend/package-lock.json
set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
cd "$root"

PYTHON=${PYTHON:-python3}

echo "==> Python wheels"
rm -rf docker/offline/wheelhouse
mkdir -p docker/offline/wheelhouse
"$PYTHON" -m pip download \
    --dest docker/offline/wheelhouse \
    --only-binary=:all: \
    --platform manylinux2014_x86_64 \
    --python-version 311 \
    --implementation cp \
    --abi cp311 \
    -r backend/requirements.txt

echo "==> npm cache"
rm -rf frontend/offline/npm-cache
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp frontend/package.json frontend/package-lock.json "$tmp"/
(cd "$tmp" && npm ci --cache "$root/frontend/offline/npm-cache" --no-audit --no-fund >/dev/null)
# Prove the cache is self-sufficient before it is committed.
(cd "$tmp" && rm -rf node_modules && npm ci --offline --cache "$root/frontend/offline/npm-cache" --no-audit --no-fund >/dev/null)

echo "==> Sizes"
du -sh docker/offline/wheelhouse frontend/offline/npm-cache
echo "Vendored caches refreshed."
