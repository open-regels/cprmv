#!/bin/sh
# Validates the examples, the method definitions and stored API output against the shapes,
# and checks each run gives the number of results expected. Exits non-zero if one does not.
# requires pyshacl : to install use: pip install pyshacl
#
# Everything conforms except testinvalid.ttl, which is meant to fail (see the file).
# html/test/test_shacl.py runs the same validation in CI (#72).

failed=0

# check <expected results> <description> <data file>...
check() {
  expected=$1
  echo "$2: expecting $expected result(s)"
  shift 2
  report=$(pyshacl -s cprmv.shacl.ttl -i both -e cprmv.ttl -f human "$@")
  if echo "$report" | grep -q '^Conforms: True'; then
    found=0
  else
    found=$(echo "$report" | sed -n 's/^Results (\([0-9]*\)):.*/\1/p')
  fi
  if [ "$found" = "$expected" ]; then
    echo "  ok"
  else
    echo "$report"
    echo "  FAILED: $found result(s), expected $expected"
    failed=1
  fi
}

# The kinds of RuleMethod and the echelons are data (SKOS concepts) in cprmv.ttl, so where
# the files use them without describing them, cprmv.ttl is passed as data too, besides
# being the ontology (-e).
check 0 "Basic test file" test.ttl cprmv.ttl
check 6 "Invalid RuleMethods" testinvalid.ttl cprmv.ttl
check 0 "All method definitions in the methods subfolder" `ls methods/*/method.ttl` cprmv.ttl

# API output describes the kinds it names, so it is validated on its own.
check 0 "API output, BWB" testbwb.ttl
check 0 "API output, CVDR" testcvdr.ttl
check 0 "API output, DMN13" testdmn.ttl
check 0 "API output, FMX4" testfmx4.ttl

exit $failed
