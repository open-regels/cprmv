#!/bin/sh

echo Testing with basic test file...
# requires pyshacl : to install use: pip install pyshacl
# The kinds of RuleMethod and the echelons are data (SKOS concepts) in cprmv.ttl, so it is
# validated as data too, besides being the ontology (-e).
pyshacl -s cprmv.shacl.ttl -i both -e cprmv.ttl -f human test.ttl cprmv.ttl

echo Testing with invalid RuleMethods: expected Conforms: False, each of the 4 nodes in it reported...
pyshacl -s cprmv.shacl.ttl -i both -e cprmv.ttl -f human testinvalid.ttl cprmv.ttl

echo Testing api all method definitions in the methods subfolder...
pyshacl -s cprmv.shacl.ttl -i both -e cprmv.ttl -f human `ls methods/*/method.ttl` cprmv.ttl

echo Testing api output for all 4 implemented methods...
echo BWB
pyshacl -s cprmv.shacl.ttl -i both -e cprmv.ttl -f human testbwb.ttl cprmv.ttl
echo CVDR
pyshacl -s cprmv.shacl.ttl -i both -e cprmv.ttl -f human testcvdr.ttl cprmv.ttl
echo DMN13
pyshacl -s cprmv.shacl.ttl -i both -e cprmv.ttl -f human testdmn.ttl cprmv.ttl
echo FMX4
pyshacl -s cprmv.shacl.ttl -i both -e cprmv.ttl -f human testfmx4.ttl cprmv.ttl
