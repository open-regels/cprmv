#!/usr/bin/env bats
# Tests for scripts/e2e-caddyfile.sh: a tier's Caddyfile without its host-name block.

setup() {
  ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
  SCRIPT="$ROOT/scripts/e2e-caddyfile.sh"
}

for_tier() {
  run sh "$SCRIPT" "$ROOT/deployment/vm/$1/Caddyfile"
  [ "$status" -eq 0 ]
}

@test "acc: the host-name block is gone" {
  for_tier acc
  ! printf '%s\n' "$output" | grep -q 'acc.cprmv.open-regels.nl' || false
}

@test "stable: the host-name block is gone" {
  for_tier stable
  ! printf '%s\n' "$output" | grep -q 'cprmv.open-regels.nl, cprmv.open-rules.eu' || false
}

@test "the (app) snippet and the :80 block are kept, whole" {
  for tier in acc stable; do
    for_tier "$tier"
    printf '%s\n' "$output" | grep -qx '(app) {'
    printf '%s\n' "$output" | grep -qx ':80 {'
    printf '%s\n' "$output" | grep -q 'reverse_proxy cprmv-api:8000'
    printf '%s\n' "$output" | grep -q 'X-Frame-Options "DENY"'
    printf '%s\n' "$output" | grep -q 'root \* /srv/status'
    # braces balance: every block that opens, closes
    [ "$(printf '%s\n' "$output" | tr -cd '{' | wc -c)" -eq "$(printf '%s\n' "$output" | tr -cd '}' | wc -c)" ]
  done
}

@test "a Caddyfile without a :80 block fails" {
  printf '(app) {\n\theader X-A "b"\n}\n\nexample.org {\n\timport app\n}\n' >"$BATS_TEST_TMPDIR/Caddyfile"
  run sh "$SCRIPT" "$BATS_TEST_TMPDIR/Caddyfile"
  [ "$status" -ne 0 ]
  [[ "$output" == *":80"* ]]
}

@test "a Caddyfile without the (app) snippet fails" {
  printf ':80 {\n\trespond "hi"\n}\n' >"$BATS_TEST_TMPDIR/Caddyfile"
  run sh "$SCRIPT" "$BATS_TEST_TMPDIR/Caddyfile"
  [ "$status" -ne 0 ]
  [[ "$output" == *"(app)"* ]]
}

@test "a missing file fails" {
  run sh "$SCRIPT" "$BATS_TEST_TMPDIR/nope"
  [ "$status" -ne 0 ]
}

@test "no argument is a usage error" {
  run sh "$SCRIPT"
  [ "$status" -eq 2 ]
}
