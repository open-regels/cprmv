#!/usr/bin/env bats
# Tests for scripts/read-version.sh.

setup() {
  ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
  SCRIPT="$ROOT/scripts/read-version.sh"
  FILE="$BATS_TEST_TMPDIR/pyproject.toml"
}

project() {
  printf '[project]\nname = "cprmv"\nversion = %s\n' "$1" >"$FILE"
}

@test "a valid version is printed as version=<value>" {
  project '"0.4.4"'
  run bash "$SCRIPT" "$FILE"
  [ "$status" -eq 0 ]
  [ "$output" = "version=0.4.4" ]
}

@test "the default path is serve_api/pyproject.toml under the working directory" {
  mkdir -p "$BATS_TEST_TMPDIR/repo/serve_api"
  FILE="$BATS_TEST_TMPDIR/repo/serve_api/pyproject.toml"
  project '"1.20.300"'
  cd "$BATS_TEST_TMPDIR/repo"
  run bash "$SCRIPT"
  [ "$status" -eq 0 ]
  [ "$output" = "version=1.20.300" ]
}

@test "a version that is not MAJOR.MINOR.PATCH fails and prints no version line" {
  for v in '"0.4"' '"0.4.3.1"' '"v0.4.3"' '"0.4.3-rc1"' '""' '"0.4.3\nx=1"'; do
    project "$v"
    run bash "$SCRIPT" "$FILE"
    [ "$status" -eq 1 ]
    [[ "$output" != *version=* ]]
    [[ "$output" == *"not MAJOR.MINOR.PATCH"* ]]
  done
}

@test "a version that is not a string fails" {
  project '4'
  run bash "$SCRIPT" "$FILE"
  [ "$status" -eq 1 ]
  [[ "$output" != *version=* ]]
}

@test "a missing file fails" {
  run bash "$SCRIPT" "$BATS_TEST_TMPDIR/does-not-exist"
  [ "$status" -eq 1 ]
  [[ "$output" == *"does-not-exist"* ]]
}

@test "a file without a project version fails" {
  printf '[project]\nname = "cprmv"\n' >"$FILE"
  run bash "$SCRIPT" "$FILE"
  [ "$status" -eq 1 ]
  [[ "$output" != *version=* ]]
}

@test "a file that is not TOML fails" {
  printf 'version = \n' >"$FILE"
  run bash "$SCRIPT" "$FILE"
  [ "$status" -eq 1 ]
  [[ "$output" != *version=* ]]
}

@test "more than one argument is a usage error" {
  run bash "$SCRIPT" a b
  [ "$status" -eq 2 ]
}
