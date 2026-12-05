#!/bin/sh
# Audits an npm lockfile against the npm advisory database with
# `npm audit --package-lock-only` and writes a Markdown summary.
#
# Used for html/package-lock.json, the ReSpec build toolchain. It is not
# shipped, but it runs on the machines that build the specification, so a high
# or critical advisory fails, as in lvg; moderate and low are listed only.
#
# Usage: audit-npm-lock.sh <label> <directory with package.json and package-lock.json>
# Env:   AUDIT_REPORT_FILE   append the Markdown section here
# Needs: npm and jq on PATH. Reads the lockfile only; installs nothing.
# Exit:  0 clean or only moderate and low; 2 a high or critical advisory, or a
#        tool error, which must not read as "clean".
set -u

if [ "$#" -ne 2 ]; then
  echo "usage: $0 <label> <directory>" >&2
  exit 2
fi
label=$1
dir=$2

tmp=$(mktemp -d) || exit 2
trap 'rm -rf "$tmp"' EXIT

# could_not_run <message>: say so on stderr and in the report, then fail.
could_not_run() {
  echo "::error::$label: $1" >&2
  if [ -n "${AUDIT_REPORT_FILE:-}" ]; then
    {
      echo "### $label"
      echo
      echo "**Audit could not run for $label**: $1"
      echo
    } >> "$AUDIT_REPORT_FILE"
  fi
  exit 2
}

[ -f "$dir/package-lock.json" ] || could_not_run "no package-lock.json in $dir"

# npm audit exits 1 when it finds something, so the exit status is not the
# signal; a non-empty, parsable report with a vulnerabilities object is. The
# size check matters: jq 1.6 (Debian) exits 0 under -e on empty input.
(cd "$dir" && npm audit --package-lock-only --json) > "$tmp/audit.json" 2> "$tmp/audit.err" || true
if [ ! -s "$tmp/audit.json" ] ||
  ! jq -e '(.vulnerabilities // null) | type == "object"' "$tmp/audit.json" > /dev/null 2>&1; then
  could_not_run "npm audit produced no parsable report for $dir/package-lock.json: $(head -c 300 "$tmp/audit.err" "$tmp/audit.json" | tr '\n' ' ')"
fi

# One bullet per vulnerable package: its own advisories, or the packages that
# bring the vulnerable code in. $sev is a jq variable, not a shell one.
# shellcheck disable=SC2016
list='.vulnerabilities[] | select(.severity == $sev) |
  "- **\(.name)** \(.range): " +
  ([.via[] | if type == "object" then "[\(.title)](\(.url))" else "via \(.)" end] | unique | join(", "))'

for sev in critical high moderate low; do
  jq -r --arg sev "$sev" "$list" "$tmp/audit.json" > "$tmp/$sev.md"
done
cat "$tmp/critical.md" "$tmp/high.md" > "$tmp/failing.md"
cat "$tmp/moderate.md" "$tmp/low.md" > "$tmp/listed.md"

{
  echo "### $label"
  echo
  if [ -s "$tmp/failing.md" ]; then
    echo "**High and critical** (fail)"
    echo
    cat "$tmp/failing.md"
    echo
  fi
  if [ -s "$tmp/listed.md" ]; then
    echo "**Moderate and low** (listed, do not fail)"
    echo
    cat "$tmp/listed.md"
    echo
  fi
  if [ ! -s "$tmp/failing.md" ] && [ ! -s "$tmp/listed.md" ]; then
    echo "No known advisories."
    echo
  fi
} > "$tmp/body.md"

cat "$tmp/body.md"
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  cat "$tmp/body.md" >> "$GITHUB_STEP_SUMMARY"
fi
if [ -n "${AUDIT_REPORT_FILE:-}" ]; then
  cat "$tmp/body.md" >> "$AUDIT_REPORT_FILE"
fi

if [ -s "$tmp/failing.md" ]; then
  echo "::error::$label: high or critical advisory" >&2
  exit 2
fi
exit 0
