#!/usr/bin/env bats
# scripts/live-issue-body.sh: the body of e2e-live's tracking issue, which is public,
# so DSO_API_KEY must never reach it, whatever the tests printed.

setup() {
  SCRIPT="$BATS_TEST_DIRNAME/../live-issue-body.sh"
  REPORT="$BATS_TEST_TMPDIR/live.txt"
}

@test "the report's tail is in the body, with the commit and the run" {
  printf 'FAILED test_health\n1 failed\n' > "$REPORT"
  run sh "$SCRIPT" "$REPORT" abc1234 https://example.invalid/run/1
  [ "$status" -eq 0 ]
  [[ "$output" == *"FAILED test_health"* ]]
  [[ "$output" == *"abc1234"* ]]
  [[ "$output" == *"Run: https://example.invalid/run/1"* ]]
}

@test "the key is blanked out wherever it appears" {
  printf 'dso_key = %s\nE  assert %s not in text\n' 'k3y/with&special*chars' 'k3y/with&special*chars' > "$REPORT"
  DSO_API_KEY='k3y/with&special*chars' run sh "$SCRIPT" "$REPORT" abc1234 https://example.invalid/run/1
  [ "$status" -eq 0 ]
  [[ "$output" != *'k3y/with&special*chars'* ]]
  [[ "$output" == *"dso_key = ***"* ]]
}

@test "without a key the report is unchanged" {
  printf 'plain line\n' > "$REPORT"
  run env -u DSO_API_KEY sh "$SCRIPT" "$REPORT" abc1234 https://example.invalid/run/1
  [ "$status" -eq 0 ]
  [[ "$output" == *"plain line"* ]]
}

@test "only the last 40 lines are posted" {
  seq 1 100 | sed 's/^/line /' > "$REPORT"
  run sh "$SCRIPT" "$REPORT" abc1234 https://example.invalid/run/1
  [[ "$output" == *"line 100"* ]]
  [[ "$output" == *"line 61"* ]]
  [[ "$output" != *"line 60"* ]]
}

@test "a missing report says so" {
  run sh "$SCRIPT" "$BATS_TEST_TMPDIR/none.txt" abc1234 https://example.invalid/run/1
  [ "$status" -eq 0 ]
  [[ "$output" == *"The tests produced no report"* ]]
}

@test "missing arguments exit 2" {
  run sh "$SCRIPT" "$REPORT"
  [ "$status" -eq 2 ]
}
