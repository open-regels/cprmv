#!/usr/bin/env bash
# Reads the API's version, [project] version in serve_api/pyproject.toml (or the
# file given), and prints `version=<value>`, for appending to $GITHUB_OUTPUT. Used
# by the build and publish jobs in ci.yml: the image's version label and, on
# stable, the :<version> tag. The API reads the same field (src/utils/constants.py).
#
# The value must be MAJOR.MINOR.PATCH as a WHOLE string, checked by Python's
# re.fullmatch before anything is printed: a value with an embedded newline would
# otherwise put extra lines into $GITHUB_OUTPUT. python3 is on the runner image,
# and tomllib is in its standard library (3.11 and later).
#
# Usage: read-version.sh [file]     default: serve_api/pyproject.toml
# Exit:  0 printed; 1 missing file, no version, or malformed; 2 bad usage.
set -euo pipefail

if [ "$#" -gt 1 ]; then
  echo "usage: read-version.sh [file]" >&2
  exit 2
fi
file=${1:-serve_api/pyproject.toml}

python3 - "$file" <<'PY'
import re
import sys
import tomllib

path = sys.argv[1]
try:
    with open(path, "rb") as f:
        version = tomllib.load(f)["project"]["version"]
except FileNotFoundError:
    sys.exit(f"::error::{path} does not exist")
except (tomllib.TOMLDecodeError, KeyError, TypeError) as e:
    sys.exit(f"::error::{path} has no [project] version ({type(e).__name__})")
if not isinstance(version, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
    sys.exit(f"::error::{path}: version {version!r} is not MAJOR.MINOR.PATCH")
print(f"version={version}")
PY
