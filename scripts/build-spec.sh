#!/bin/sh
# Builds the CPRMV specification in a pinned container: sh scripts/build-spec.sh
#
# Builds the image of html/build.Dockerfile and runs html/build.sh in it, with the
# checkout mounted and as the invoking user, so nothing it writes is owned by root.
# Works wherever Docker does, including Git Bash on Windows and the Mac.
#
# Usage: build-spec.sh [--skip-image]
#   --skip-image  use the image cprmv-spec-build:local as it is (CI builds it with
#                 its layer cache first)
set -eu

image=cprmv-spec-build:local
build_image=1
case $#:${1:-} in
  0:) ;;
  1:--skip-image) build_image= ;;
  *) echo "usage: build-spec.sh [--skip-image]" >&2; exit 2 ;;
esac

root=$(cd "$(dirname "$0")/.." && pwd)
case $(uname -s) in
  MINGW* | MSYS* | CYGWIN*)
    # Git Bash: give Docker a Windows path, and keep MSYS from rewriting /w.
    export MSYS_NO_PATHCONV=1
    root=$(cd "$root" && pwd -W)
    ;;
esac

if [ -n "$build_image" ]; then
  docker build -f "$root/html/build.Dockerfile" -t "$image" "$root"
fi
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$root:/w" -w /w/html "$image" sh build.sh
