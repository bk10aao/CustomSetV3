#!/bin/bash
# Generates a java.util.HashSet version of the benchmark so both can be run on the same machine in the same session.
#
#   ./make-hashset-baseline.sh CustomSetBenchmark.java > HashSetBenchmark.java
#
# Put the output in a package called "hsbench" (e.g. src/.../hsbench/HashSetBenchmark.java).
# Note: benchmarkRemoveAllEqualSizeList and benchmarkRetainAllList are O(N*M) on java.util.HashSet and slow at large
# sizes; exclude them there with  -e benchmarkRemoveAllEqualSizeList  if you are short on time.
set -e
sed -e 's/^package customset;/package hsbench;/' \
    -e 's/return s\.clone();/return (CustomSet<Integer>) s.clone();/' \
    -e 's/CustomSet/HashSet/g' \
    -e 's/^import java.util.Iterator;/import java.util.HashSet;\nimport java.util.Iterator;/' \
    "$1"