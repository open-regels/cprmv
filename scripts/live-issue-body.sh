#!/bin/sh
# Writes the body of e2e-live's tracking issue to stdout:
#   sh scripts/live-issue-body.sh <report> <commit> <run url>
# The issue is public and GitHub masks secrets only in run logs, so DSO_API_KEY, when
# set, is replaced by *** in the report's tail, whatever the tests printed. The live
# tests already keep the key out of their output (serve_api/test/live/conftest.py);
# this is the second line.
set -eu

if [ "$#" -ne 3 ]; then
  echo "usage: live-issue-body.sh <report> <commit> <run url>" >&2
  exit 2
fi
report=$1
commit=$2
run_url=$3

echo "Opened by the live end-to-end tests after the deploy of \`acc\` at $commit, $(date -u '+%Y-%m-%d %H:%M UTC')."
echo
echo "They send a handful of requests per source to https://acc.cprmv.open-regels.nl, with the real"
echo "sources behind it (\`serve_api/test/live\`). A failure here is usually a source that changed or is down."
echo
echo '```'
if [ -f "$report" ]; then
  # ENVIRON, not -v: awk would read backslashes in a -v value as escapes.
  tail -n 40 "$report" | DSO_API_KEY="${DSO_API_KEY:-}" awk '
    BEGIN { key = ENVIRON["DSO_API_KEY"] }
    {
      if (key != "") {
        out = ""
        while ((i = index($0, key)) > 0) {
          out = out substr($0, 1, i - 1) "***"
          $0 = substr($0, i + length(key))
        }
        $0 = out $0
      }
      print
    }'
else
  echo 'The tests produced no report; see the run.'
fi
echo '```'
echo
echo "Run: $run_url"
