#!/bin/sh
# Prints a tier's Caddyfile without its host-name site block, for the e2e stack in CI:
# there is no DNS and no certificate there, so only the (app) snippet and the plain
# :80 block are kept. Everything else at the top level (comments, blank lines) stays.
#   e2e-caddyfile.sh deployment/vm/<tier>/Caddyfile > Caddyfile
# Fails when the file lacks the (app) snippet or the :80 block.
set -eu

if [ "$#" -ne 1 ]; then
  echo "usage: e2e-caddyfile.sh <tier Caddyfile>" >&2
  exit 2
fi
if [ ! -f "$1" ]; then
  echo "e2e-caddyfile.sh: no such file: $1" >&2
  exit 1
fi

# A top-level block starts on a line ending in "{" at depth 0; it is kept when its
# address is (app) or :80, and dropped, with everything up to its closing brace,
# otherwise. Depth counts the braces on each line.
out=$(awk '
  { sub(/\r$/, "") }  # a Windows checkout has CRLF; Caddy does not need it
  depth == 0 && /\{[ \t]*$/ {
    header = $0
    sub(/[ \t]*\{[ \t]*$/, "", header)
    keep = (header == "(app)" || header == ":80")
  }
  {
    if (depth == 0 && !/\{[ \t]*$/) keep = 1
    if (keep) print
    opens = gsub(/\{/, "{"); closes = gsub(/\}/, "}")
    depth += opens - closes
  }
' "$1")

for block in '(app) {' ':80 {'; do
  if ! printf '%s\n' "$out" | grep -qxF "$block"; then
    echo "e2e-caddyfile.sh: $1 has no '$block' block" >&2
    exit 1
  fi
done
printf '%s\n' "$out"
