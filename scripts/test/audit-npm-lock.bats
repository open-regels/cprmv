#!/usr/bin/env bats
# Tests for scripts/audit-npm-lock.sh.
# Needs network (npm audit queries the registry's advisory endpoint, like the
# real audit) and assumes `npm` and `jq` are already on PATH.
#
# The fixtures are stored as package.fixture.json and package-lock.fixture.json,
# so Dependabot and Semgrep Supply Chain do not report their deliberately
# vulnerable pins; each test copies them to the real names first.

setup() {
  ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
  SCRIPT="$ROOT/scripts/audit-npm-lock.sh"
  FIX="$ROOT/scripts/test/fixtures/npm"
  export AUDIT_REPORT_FILE="$BATS_TEST_TMPDIR/report.md"
  : > "$AUDIT_REPORT_FILE"
}

# fixture <name>: copy it to a directory under its real file names; prints the path
fixture() {
  dir="$BATS_TEST_TMPDIR/$1"
  mkdir -p "$dir"
  cp "$FIX/$1/package.fixture.json" "$dir/package.json"
  cp "$FIX/$1/package-lock.fixture.json" "$dir/package-lock.json"
  echo "$dir"
}

@test "high or critical advisory fails" {
  dir=$(fixture high-vulnerable)
  run sh "$SCRIPT" test "$dir"
  [ "$status" -eq 2 ]
  grep -q 'High and critical' "$AUDIT_REPORT_FILE"
  grep -q 'minimist' "$AUDIT_REPORT_FILE"
  grep -q 'GHSA-' "$AUDIT_REPORT_FILE"
}

@test "moderate advisory is listed, not failed" {
  dir=$(fixture below-high)
  run sh "$SCRIPT" test "$dir"
  [ "$status" -eq 0 ]
  # `|| false`: a bare `! grep` never fails the test, as set -e ignores negation.
  ! grep -q 'High and critical' "$AUDIT_REPORT_FILE" || false
  sed -n '/Moderate and low/,$p' "$AUDIT_REPORT_FILE" | grep -q 'follow-redirects'
}

@test "clean lockfile passes" {
  dir=$(fixture clean)
  run sh "$SCRIPT" test "$dir"
  [ "$status" -eq 0 ]
  grep -q 'No known advisories' "$AUDIT_REPORT_FILE"
}

@test "missing lockfile is a failure, not clean" {
  run sh "$SCRIPT" test "$BATS_TEST_TMPDIR/nothing-here"
  [ "$status" -eq 2 ]
  grep -q 'could not run' "$AUDIT_REPORT_FILE"
}

@test "unparsable audit output is a failure, not clean" {
  dir=$(fixture clean)
  mkdir -p "$BATS_TEST_TMPDIR/bin"
  printf '#!/bin/sh\necho "npm error network down" >&2\nexit 1\n' > "$BATS_TEST_TMPDIR/bin/npm"
  chmod +x "$BATS_TEST_TMPDIR/bin/npm"
  PATH="$BATS_TEST_TMPDIR/bin:$PATH" run sh "$SCRIPT" test "$dir"
  [ "$status" -eq 2 ]
  grep -q 'could not run' "$AUDIT_REPORT_FILE"
  grep -q 'network down' "$AUDIT_REPORT_FILE"
}

@test "wrong argument count is a usage error" {
  run sh "$SCRIPT" only-a-label
  [ "$status" -eq 2 ]
}
