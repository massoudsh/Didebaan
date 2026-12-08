#!/bin/sh
# Build every image on a machine that has Docker, then pack the base images and
# the built application images into one tarball for an offline host.
#
#   sh docker/offline/bundle.sh [output-dir]
#
# On the offline host:
#   docker load -i didebaan-offline-images.tar
#   docker compose -f docker-compose.yml -f docker-compose.offline.yml up -d
set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
cd "$root"

out=${1:-dist}
mkdir -p "$out"

base_images="postgres:15-alpine redis:7-alpine python:3.11-slim node:20-slim nginx:1.27-alpine"
app_images="didebaan-api:local didebaan-console:local"

echo "==> Pulling base images"
for image in $base_images; do
    docker pull "$image"
done

echo "==> Building application images from the vendored dependencies"
OFFLINE=1 docker compose build

echo "==> Packing images"
tar="$out/didebaan-offline-images.tar"
docker save $base_images $app_images -o "$tar"
if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$tar" > "$tar.sha256"
else
    shasum -a 256 "$tar" > "$tar.sha256"
fi

echo "==> Bundle ready: $tar"
du -h "$tar"
