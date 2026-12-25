#!/usr/bin/env bats
# Tests for scripts/check-regular-files.sh. Each test makes a repository whose index
# has the given entries; the script reads nothing else.

setup() {
  ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
  SCRIPT="$ROOT/scripts/check-regular-files.sh"
  mkdir -p "$BATS_TEST_TMPDIR/repo"
  cd "$BATS_TEST_TMPDIR/repo"
  git init -q
  BLOB=$(echo x | git hash-object -w --stdin)
}

# entry <mode> <path>
entry() {
  git update-index --add --cacheinfo "$1,$BLOB,$2"
}

# refused <mode> <path>: a.json fails and is named, b.json is not.
refused() {
  entry "$1" "$2"
  entry 100644 b.json
  run sh "$SCRIPT" a.json b.json
  [ "$status" -eq 1 ]
  [[ "$output" == *"a.json must be a regular file"* ]]
  [[ "$output" != *"b.json"* ]]
}

@test "regular files pass" {
  entry 100644 a/pyproject.toml
  entry 100644 b.json
  run sh "$SCRIPT" a/pyproject.toml b.json
  [ "$status" -eq 0 ]
  [ -z "$output" ]
}

@test "a symbolic link fails, and is named" {
  refused 120000 a.json
}

@test "an executable file fails, and is named" {
  refused 100755 a.json
}

@test "a submodule fails, and is named" {
  refused 160000 a.json
}

@test "a directory fails, and is named" {
  refused 100644 a.json/b
}

@test "a file that is not there fails, and is named" {
  refused 100644 c.json
  [[ "$output" == *"git has: nothing"* ]]
}

@test "a name is not a pattern" {
  entry 100644 a.json
  run sh "$SCRIPT" '*.json'
  [ "$status" -eq 1 ]
}

@test "without a file it is an error" {
  run sh "$SCRIPT"
  [ "$status" -eq 2 ]
}
