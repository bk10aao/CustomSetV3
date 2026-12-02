## Custom Set V3

Implementation of a hash-based `Set` with collision bin treeification into Red-Black trees under high contention. The 
standard JDK version is a wrapper of a JDK `HashMap` and therefore stores both key and value; this version is backed 
similarly, yet only requiring the key, minimizing memory overhead by 25%.

## Table of Contents

- [Build and Test](#build-and-test)
- [Performance Advantages & Architectural Optimizations](#performance-advantages--architectural-optimizations)
- [Trade-Offs & Architectural Limitations](#trade-offs--architectural-limitations)
- [Related Versions](#related-versions)
- [Time Complexity](#time-complexity)
- [Space Complexity](#space-complexity)
- [Performance](#performance)
  - [Benchmark Environment](#benchmark-environment)
  - [V3 vs JDK HashSet](#v3-vs-jdk-hashset)
  - [V3 vs V2](#v3-vs-v2)
  - [V3 vs V1](#v3-vs-v1)
  - [Heat Maps](#heat-maps)
  - [Geometric Mean Comparisons](#geometric-mean-comparisons)
- [Grouped Graphs](#grouped-graphs)
- [Individual Graphs](#individual-graphs)

## Build and Test

1. To build and test the project run command `./gradlew clean build`
2. To test the project run command `./gradlew clean test`

## Performance Advantages & Architectural Optimizations

CustomSetV3 is a memory-conscious, HashMap-style set that keeps the same asymptotic behaviour as JDK `HashSet` while 
eliminating the dummy value field and adding proper $O(N + M)$ bulk operations against non-set collections for `retainAll`.

### 1. Leaner Entry Storage
JDK `HashSet` is a thin wrapper over `HashMap`. Every element is stored in a `HashMap.Node` that also holds a dummy 
value reference (`PRESENT`). `CustomSet` stores only the key (plus hash and next/tree pointers). Under compressed oops 
this is typically ~8 bytes less per entry in ordinary (non-tree) bins — roughly a 20-25 % reduction in per-element 
memory. The extra indirection and the static dummy object are also avoided.

### 2. Pre-sizing on `addAll` / collection constructors
`HashSet(Collection)` already pre-sizes, but `HashSet.addAll` does not. `CustomSet` estimates required capacity up-front
via `tableSizeFor` and load-factor scaling (clamping to `MAXIMUM_CAPACITY` and `DEFAULT_INITIAL_CAPACITY` in the 
collection constructor), reducing intermediate resizes during bulk insertion.

### 3. Optimised `retainAll` on non-`CustomSet` arguments
`retainAll` converts any argument that is not already a `CustomSet` into a temporary `CustomSet`, turning an 
$O(N \cdot M)$ nested scan into an $O(N + M)$ lookup pass. Against large lists the measured speedup exceeds 500×. When 
the argument is already a `CustomSet`, the temporary allocation is skipped. (`removeAll` keeps the classic size-based 
heuristic and does **not** perform this conversion.)

### 4. Single-pass table walk for bulk removal
`removeMatching` walks the hash table once and unlinks nodes in place. When used by `retainAll` (after the conversion 
above) it avoids the classic “iterator + repeated contains” pattern.

### 5. Proven HashMap techniques (parity, not advantage)
The following are intentional mirrors of modern OpenJDK `HashMap` and therefore deliver the same asymptotic behaviour:

- Power-of-two table sizing and `(n - 1) & hash` indexing
- Secondary hash mixing `h ^ (h >>> 16)`
- Treeification / untreeification of collision bins
- Bitwise low/high split on table doubling
- Fail-fast, late-binding, range-splitting spliterator

They are listed for completeness, not as improvements over the JDK.

### 6. Tree bins remain linked-list traversable
Every `TreeNode` keeps the classic `next`/`previous` links. Consequently, the iterator and spliterator never have to 
special-case tree structure except for a one-time key snapshot when a tree bin is first encountered. The common-case 
path stays simple and iteration order within a bin remains stable across treeification.

### 7. Clean serialisation
`size` and `threshold` (in addition to `table` and `modCount`) are marked `transient`. `writeObject`/`readObject` 
therefore emit only the essential capacity, element count and the elements themselves, avoiding the redundant metadata 
that would otherwise be written by `defaultWriteObject`.

### 8. Independent of HashMap
The implementation does not wrap or depend on `java.util.HashMap`. This keeps the artefact smaller and allows the node 
layout or tree policy to evolve independently if required.

## Trade-Offs & Architectural Limitations

### 1. Temporary allocation on `retainAll`
Converting a non-`CustomSet` argument allocates an $O(M)$ temporary set. The allocation is short-lived, but repeated 
calls on large collections increase young-gen GC pressure. (The conversion is skipped when the argument is already a 
`CustomSet`.)

### 2. TreeNode memory cost under high collision
A `TreeNode` carries parent/left/right/previous/colour pointers. Under adversarial or poorly-hashed workloads the 
per-entry footprint grows and the original memory advantage disappears. (The same trade-off exists in the JDK.) In 
addition, the $O(\log N)$ guarantee only fully holds for `Comparable` keys; non-Comparable keys still fall back to 
linear search inside a tree bin (exactly as in OpenJDK).

### 3. Iterator allocates on tree bins
Zero-allocation traversal applies to ordinary collision chains. Stepping into a `TreeNode` bin captures an `Object[]` 
key snapshot in `HashIterator` so `remove()`—which can trigger tree rotations or untreeification—does not disrupt 
iteration.

### 4. Manual `clone()` surface
`clone()` walks the table, rebuilds lists and re-treeifies bins by hand. Any future change to node linkage or balancing 
invariants must be mirrored here. Serialisation goes through the normal `add` path and therefore obtains treeification 
for free; `clone()` is the sole maintenance hotspot. Prefer a copy-constructor or the serialisation path if the manual 
implementation ever becomes painful. Note that `clone()` copies the current table length; a sparsely-filled set 
therefore retains its capacity, whereas a pure serialize/deserialize round-trip would re-size from the element count.

### 5. Fail-fast is best-effort only
`modCount` provides the same best-effort concurrent-modification detection as the JDK collections. It is not a 
substitute for external synchronisation; concurrent mutation can still corrupt the structure before a 
`ConcurrentModificationException` is thrown.

### 6. Fixed load factor and capacity ceiling
`loadFactor` is `final` after construction (matching `HashMap`), and table capacity is capped at `MAXIMUM_CAPACITY` 
($2^{30}$ buckets), matching the JDK limit.

## Related Versions

- **Version 1** (array-backed implementation) can be found [here](https://github.com/bk10aao/CustomSet).
- **Version 2** (backed by a Java `HashMap`) can be found [here](https://github.com/bk10aao/CustomSetV2).

All methods implemented are identical to those found in the Java
[Set](https://docs.oracle.com/javase/8/docs/api/java/util/Set.html) interface.

## Time Complexity

| Operation                       |                                 V3                                 |                                JDK                                 | Winner  |
|:--------------------------------|:------------------------------------------------------------------:|:------------------------------------------------------------------:|:-------:|
| **`constructor()`**             |                               $O(1)$                               |                               $O(1)$                               | **Tie** |
| **`constructor(capacity)`**     |                               $O(1)$                               |                               $O(1)$                               | **Tie** |
| **`constructor(Collection c)`** |                       $O(N)$ / $O(N \log N)$                       |                       $O(N)$ / $O(N \log N)$                       | **Tie** |
| **`add(E e)`**                  |           **$O(1)$** (Amortized)<br>$O(\log N)$ (Worst)            |           **$O(1)$** (Amortized)<br>$O(\log N)$ (Worst)            | **Tie** |
| **`addAll(Collection c)`**      |                       $O(M)$ / $O(M \log N)$                       |                       $O(M)$ / $O(M \log N)$                       | **Tie** |
| **`clone()`**                   |                             $O(N + C)$                             |                             $O(N + C)$                             | **Tie** |
| **`contains(Object o)`**        |              **$O(1)$** (Avg)<br>$O(\log N)$ (Worst)               |              **$O(1)$** (Avg)<br>$O(\log N)$ (Worst)               | **Tie** |
| **`clear()`**                   |                               $O(C)$                               |                               $O(C)$                               | **Tie** |
| **`containsAll(Collection c)`** |                       $O(M)$ / $O(M \log N)$                       |                       $O(M)$ / $O(M \log N)$                       | **Tie** |
| **`equals(Object o)`**          |                       $O(N)$ / $O(N \log N)$                       |                       $O(N)$ / $O(N \log N)$                       | **Tie** |
| **`hashCode()`**                |                             $O(N + C)$                             |                             $O(N + C)$                             | **Tie** |
| **`isEmpty()`**                 |                               $O(1)$                               |                               $O(1)$                               | **Tie** |
| **`iterator()`**                | $O(1)$ (Avg Init) / $O(C)$ (Worst Init)<br>$O(N + C)$ (Traversal)  | $O(1)$ (Avg Init) / $O(C)$ (Worst Init)<br>$O(N + C)$ (Traversal)  | **Tie** |
| **`remove(Object o)`**          |              **$O(1)$** (Avg)<br>$O(\log N)$ (Worst)               |              **$O(1)$** (Avg)<br>$O(\log N)$ (Worst)               | **Tie** |
| **`removeAll(Collection c)`**   |            $O(\min(M \log N, N \cdot \text{contains}))$            |            $O(\min(M \log N, N \cdot \text{contains}))$            | **Tie** |
| **`retainAll(Collection c)`**   | **$O(M + N)$**<br>*(Optimized via temporary CustomSet conversion)* | **$O(N \cdot M)$**<br>*(Iterative contains scans over collection)* | **V3**  |
| **`size()`**                    |                               $O(1)$                               |                               $O(1)$                               | **Tie** |
| **`toArray()`**                 |                             $O(N + C)$                             |                             $O(N + C)$                             | **Tie** |
| **`toArray(T[])`**              |                             $O(N + C)$                             |                             $O(N + C)$                             | **Tie** |
| **`toString()`**                |                             $O(N + C)$                             |                             $O(N + C)$                             | **Tie** |

## Space Complexity

| Operation                       |                                 V3                                  |                              JDK                              | Winner  |
|:--------------------------------|:-------------------------------------------------------------------:|:-------------------------------------------------------------:|:-------:|
| **`constructor()`**             |                               $O(1)$                                |                            $O(1)$                             | **Tie** |
| **`constructor(capacity)`**     |                     $O(1)$<br>(Lazy allocation)                     |                  $O(1)$<br>(Lazy allocation)                  | **Tie** |
| **`constructor(Collection c)`** |                 **$O(N + C)$**<br>(Direct entries)                  | **$O(N + C + \text{Node})$**<br>(Node & dummy value overhead) | **V3**  |
| **`add(E e)`**                  |                        $O(1)$<br>(Amortized)                        |                     $O(1)$<br>(Amortized)                     | **Tie** |
| **`addAll(Collection c)`**      |                       $O(M + C_{\text{new}})$                       |                    $O(M + C_{\text{new}})$                    | **Tie** |
| **`clone()`**                   |                    $O(N + C)$<br>(Shallow copy)                     |                 $O(N + C)$<br>(Shallow copy)                  | **Tie** |
| **`contains(Object o)`**        |         **$O(1)$** (Avg)<br>$O(\log N)$ stack in tree bins          |      **$O(1)$** (Avg)<br>$O(\log N)$ stack in tree bins       | **Tie** |
| **`clear()`**                   |                     $O(1)$<br>(In-place reset)                      |                  $O(1)$<br>(In-place reset)                   | **Tie** |
| **`containsAll(Collection c)`** |                               $O(1)$                                |                            $O(1)$                             | **Tie** |
| **`equals(Object o)`**          |                               $O(1)$                                |                            $O(1)$                             | **Tie** |
| **`hashCode()`**                |                               $O(1)$                                |                            $O(1)$                             | **Tie** |
| **`isEmpty()`**                 |                               $O(1)$                                |                            $O(1)$                             | **Tie** |
| **`iterator()`**                |              $O(1)$<br>(Plus $O(\text{bin})$ snapshot)              |                            $O(1)$                             | **Tie** |
| **`remove(Object o)`**          |         **$O(1)$** (Avg)<br>$O(\log N)$ stack in tree bins          |      **$O(1)$** (Avg)<br>$O(\log N)$ stack in tree bins       | **Tie** |
| **`removeAll(Collection c)`**   |               $O(1)$<br>(Plus $O(K)$ tree match list)               |                            $O(1)$                             | **Tie** |
| **`retainAll(Collection c)`**   | **$O(M)$** (non-Set) / $O(1)$ (Set)<br>(Temp set if c is not a Set) |                **$O(1)$**<br>(Iterative scans)                | **JDK** |
| **`size()`**                    |                               $O(1)$                                |                            $O(1)$                             | **Tie** |
| **`toArray()`**                 |                    $O(N)$<br>(New array output)                     |                 $O(N)$<br>(New array output)                  | **Tie** |
| **`toArray(T[])`**              |                 $O(N)$<br>(New array if too small)                  |              $O(N)$<br>(New array if too small)               | **Tie** |
| **`toString()`**                |                      $O(N)$<br>(String buffer)                      |                   $O(N)$<br>(String buffer)                   | **Tie** |

### Asymptotic Variables & Parameters

- **$N$**: The number of elements currently stored in the set (i.e., `size()`).
- **$M$**: The number of elements contained in the target collection passed as an argument to bulk operations (e.g., 
`addAll`, `containsAll`, `removeAll`, `retainAll`).
- **$C$**: The current capacity (size) of the internal hash table backing array (the number of buckets).

## Performance

### Benchmark Environment

Performance benchmarks were executed locally on:
- **Machine:** MacBook Air (`Mac14,2`)
- **Chip:** Apple M2 (8-core CPU: 4 Performance, 4 Efficiency)
- **Memory:** 24 GB unified memory
- **OS:** macOS
- **Runtime:** JDK `21.0.1` (IntelliJ / run configuration; system CLI `java -version` reported OpenJDK `21.0.7`)

### V3 vs JDK HashSet

| Operation                       |   10K   |   20K    |   30K    |   40K    |   50K    |   60K    |   70K    |   80K    |   90K    |   100K   | Geometric Mean |     Winner     |
|:--------------------------------|:-------:|:--------:|:--------:|:--------:|:--------:|:--------:|:--------:|:--------:|:--------:|:--------:|:--------------:|:--------------:|
| `new Set()`                     |  2.00x  |  2.00x   |  1.97x   |  1.98x   |  2.00x   |  1.97x   |  1.98x   |  1.99x   |  2.00x   |  2.00x   |     1.99x      |       V3       |
| `new Set(capacity)`             |  1.90x  |  1.90x   |  1.90x   |  1.90x   |  1.91x   |  1.90x   |  1.91x   |  1.90x   |  1.90x   |  1.90x   |     1.90x      |       V3       |
| `new Set(capacity, loadFactor)` |  1.90x  |  1.90x   |  1.90x   |  1.91x   |  1.90x   |  1.90x   |  1.90x   |  1.90x   |  1.89x   |  1.88x   |     1.90x      |       V3       |
| `new Set(collection)`           |  2.24x  |  2.32x   |  2.14x   |  2.07x   |  1.09x≈  |  1.17x   |  1.14x   |  1.13x   |  1.16x   |  1.22x   |     1.49x      |       V3       |
| `add(E)`                        |  1.56x  |  1.44x   |  1.17x   |  1.36x   |  1.14x   |  1.12x   |  1.11x   |  1.14x   |  1.14x   |  1.10x   |     1.22x      |       V3       |
| `addAll(collection)`            |  2.80x  |  2.77x   |  2.72x   |  2.68x   |  1.46x   |  1.36x   |  1.41x   |  1.49x   |  1.48x   |  1.71x   |     1.90x      |       V3       |
| `clear()`                       | 1.03x≈  |  1.01x≈  |  0.99x≈  |  1.01x≈  |  0.99x≈  |  0.96x≈  |  0.95x≈  |  0.96x≈  |  0.94x   |  1.18x≈  |     1.00x      | V3 (1/10, 9≈)  |
| `clone()`                       |  3.99x  |  3.42x   |  3.43x   |  3.49x   |  1.39x   |  1.41x   |  1.46x   |  1.42x   |  1.40x   |  1.31x   |     2.03x      |       V3       |
| `contains(hit)`                 |  1.16x  |  1.23x   |  1.26x   |  1.14x   |  1.18x   |  1.17x   |  1.12x   |  1.13x   |  1.11x   |  1.15x   |     1.16x      |       V3       |
| `contains(miss)`                |  1.09x  |  1.02x≈  |  1.02x≈  |  1.02x≈  |  1.12x   |  1.13x   |  1.09x   |  1.06x   |  1.07x   |  1.11x   |     1.07x      |       V3       |
| `contains(null)`                |  1.13x  |  1.11x   |  1.15x   |  1.12x   |  1.15x   |  1.15x   |  1.13x   |  1.13x   |  1.11x   |  1.13x   |     1.13x      |       V3       |
| `contains(treeBin)`             |  0.92x  |  0.86x   |  0.95x≈  |  0.89x   |  0.87x   |  0.90x   |  0.87x   |  0.90x   |  0.91x   |  0.93x   |     0.90x      |      JDK       |
| `containsAll(collection)`       |  1.20x  |  1.15x   |  1.18x   |  1.17x   |  1.17x   |  1.15x   |  1.13x   |  1.15x   |  1.16x   |  1.15x   |     1.16x      |       V3       |
| `deserialize()`                 | 1.04x≈  |  1.03x≈  |  1.08x   |  1.03x≈  |  0.99x≈  |  1.00x≈  |  1.01x≈  |  1.00x≈  |  1.00x≈  |  0.96x≈  |     1.01x      | V3 (1/10, 9≈)  |
| `equals(other)`                 |  1.17x  |  1.22x   |  1.28x   |  1.27x   |  1.32x   |  1.27x   |  1.31x   |  1.35x   |  1.31x   |  1.55x   |     1.30x      |       V3       |
| `hashCode()`                    |  2.10x  |  2.09x   |  1.95x   |  2.05x   |  1.88x   |  1.96x   |  2.00x   |  2.06x   |  2.10x   |  1.87x   |     2.01x      |       V3       |
| `isEmpty()`                     |  1.19x  |  1.15x   |  1.21x   |  1.19x   |  1.19x   |  1.19x   |  1.20x   |  1.18x   |  1.19x   |  1.19x   |     1.19x      |       V3       |
| `iterator()`                    |  1.59x  |  1.60x   |  1.47x   |  1.53x   |  1.43x   |  1.45x   |  1.48x   |  1.57x   |  1.58x   |  2.08x   |     1.57x      |       V3       |
| `iter.remove()`                 | 1.05x≈  |  1.32x   |  1.32x   |  1.38x   |  1.40x   |  1.38x   |  1.46x   |  1.48x   |  1.35x   |  1.73x   |     1.38x      |       V3       |
| `remove(hit)`                   |  0.77x  |  0.81x   |  0.82x   |  0.79x   |  0.79x   |  0.79x   |  0.83x   |  0.81x   |  0.82x   |  0.78x   |     0.80x      |      JDK       |
| `remove(miss)`                  |  1.59x  |  1.66x   |  1.65x   |  2.27x   |  2.23x   |  1.29x   |  2.33x   |  2.28x   |  2.07x   |  2.14x   |     1.92x      |       V3       |
| `remove + add(key)`             |  1.40x  |  1.51x   |  1.49x   |  1.44x   |  1.45x   |  1.46x   |  1.50x   |  1.57x   |  1.51x   |  1.45x   |     1.48x      |       V3       |
| `remove + add(null)`            |  1.43x  |  1.22x   |  1.20x   |  1.20x   |  1.18x   |  1.19x   |  1.19x   |  1.18x   |  1.19x   |  1.19x   |     1.22x      |       V3       |
| `remove + add(treeBin)`         | 0.92x≈  |  0.85x   |  0.81x   |  0.79x   |  0.90x   |  0.93x≈  |  0.89x   |  0.93x≈  |  0.93x≈  |  0.92x≈  |     0.89x      | JDK (5/10, 5≈) |
| `removeAll(equalList)`          | 671.33x | 1665.82x | 2808.50x | 3684.35x | 4552.96x | 5477.70x | 6185.62x | 6989.02x | 7440.91x | 8787.26x |    3900.83x    |       V3       |
| `removeAll(largerSet)`          |  1.62x  |  1.93x   |  2.05x   |  2.08x   |  2.08x   |  2.08x   |  2.07x   |  2.10x   |  2.10x   |  2.04x   |     2.01x      |       V3       |
| `removeAll(smallList)`          | 0.99x≈  |  1.07x   |  1.11x   |  1.10x   |  1.05x   |  1.03x≈  |  1.04x≈  |  1.04x≈  |  1.03x≈  |  1.05x   |     1.05x      | V3 (5/10, 5≈)  |
| `removeIf(predicate)`           |  1.08x  |  1.18x   |  1.36x   |  1.35x   |  1.46x   |  1.25x   |  1.37x   |  1.41x   |  1.33x   |  1.67x   |     1.34x      |       V3       |
| `retainAll(HashSet)`            |  1.45x  |  1.44x   |  1.32x   |  1.44x   |  1.38x   |  1.33x   |  1.31x   |  1.33x   |  1.32x   |  1.37x   |     1.37x      |       V3       |
| `retainAll(list)`               | 444.83x | 845.92x  | 1152.73x | 1543.62x | 1265.97x | 1607.95x | 1809.23x | 2159.86x | 2554.98x | 2079.03x |    1396.90x    |       V3       |
| `retainAll(ownSet)`             |  1.47x  |  1.90x   |  2.02x   |  2.07x   |  2.04x   |  1.92x   |  2.03x   |  2.07x   |  2.05x   |  1.90x   |     1.94x      |       V3       |
| `retainAll(TreeSet)`            | 1.05x≈  |  1.08x   |  1.06x   |  1.06x   |  1.07x   |  1.07x   |  1.07x   |  1.06x   |  1.07x   |  1.08x   |     1.07x      |       V3       |
| `serialize()`                   |  1.06x  |  0.97x≈  |  0.98x≈  |  0.97x≈  |  0.96x≈  |  0.97x≈  |  0.98x≈  |  0.96x≈  |  0.97x≈  |  0.96x≈  |     0.98x      | JDK (1/10, 9≈) |
| `size()`                        |  1.19x  |  1.19x   |  1.20x   |  1.19x   |  1.19x   |  1.19x   |  1.20x   |  1.19x   |  1.19x   |  1.19x   |     1.19x      |       V3       |
| `spliterator()`                 |  1.18x  |  1.19x   |  1.15x   |  1.12x≈  |  1.03x≈  |  1.03x≈  |  1.04x≈  |  1.04x≈  |  1.04x≈  |  1.12x   |     1.09x      | V3 (4/10, 6≈)  |
| `toArray()`                     | 1.01x≈  |  1.00x≈  |  1.01x≈  |  1.02x≈  |  1.02x≈  |  1.01x≈  |  1.01x≈  |  1.02x≈  |  1.03x≈  |  0.99x≈  |     1.01x      |   Tie (10≈)    |
| `toArray(T[])`                  |  1.07x  |  1.00x≈  |  1.04x≈  |  1.05x   |  1.04x≈  |  1.04x≈  |  1.04x≈  |  1.03x≈  |  1.03x≈  |  0.98x≈  |     1.03x      | V3 (2/10, 8≈)  |
| `toString()`                    |  1.68x  |  1.48x   |  1.48x   |  1.46x   |  1.14x   |  1.09x   |  1.06x   |  1.10x   |  1.07x   |  1.12x   |     1.25x      |       V3       |

> **Note:** Speedups are calculated as `JDK HashSet Score ÷ CustomSetV3 Score` (`ns/op`, average time per operation; 
`> 1.00x` favors `CustomSetV3`, `< 1.00x` favors `JDK HashSet`). **`≈`** marks cells within near-parity (`0.95x–1.05x`) 
or with overlapping **99.9% JMH confidence intervals** (`Score ± Score Error`). `GeoMean` is the geometric mean across 
all 10 collection sizes (`10K`–`100K`); `Winner` reflects the per-size win/near-parity counts and geometric mean 
direction where applicable.

### V3 vs V2

| Operation                       |   10K   |   20K    |   30K    |   40K    |   50K    |   60K    |   70K    |   80K    |   90K    |   100K   | Geometric Mean |    Winner     |
|:--------------------------------|:-------:|:--------:|:--------:|:--------:|:--------:|:--------:|:--------:|:--------:|:--------:|:--------:|:--------------:|:-------------:|
| `new Set()`                     |  2.01x  |  2.00x   |  1.96x   |  2.01x   |  2.01x   |  1.98x   |  1.98x   |  2.00x   |  2.01x   |  2.00x   |     1.99x      |      V3       |
| `new Set(capacity)`             |  1.90x  |  1.90x   |  1.91x   |  1.93x   |  1.91x   |  1.91x   |  1.90x   |  1.90x   |  1.90x   |  1.91x   |     1.91x      |      V3       |
| `new Set(capacity, loadFactor)` |  1.91x  |  1.90x   |  1.94x   |  1.92x   |  1.96x   |  1.94x   |  1.95x   |  1.91x   |  1.97x   |  1.91x   |     1.93x      |      V3       |
| `new Set(collection)`           |  1.59x  |  2.14x   |  1.98x   |  1.94x   |  1.14x≈  |  1.16x   |  1.13x   |  1.19x   |  1.22x   |  1.23x   |     1.43x      |      V3       |
| `add(E)`                        |  1.36x  |  1.46x   |  1.43x   |  1.48x   |  1.10x   |  1.12x   |  1.13x   |  1.08x   |  1.06x   |  1.13x   |     1.22x      |      V3       |
| `addAll(collection)`            |  2.14x  |  2.53x   |  2.53x   |  2.49x   |  1.46x   |  1.50x   |  1.45x   |  1.41x   |  1.43x   |  1.64x   |     1.80x      |      V3       |
| `clear()`                       | 1.00x≈  |  1.01x≈  |  0.99x≈  |  1.01x≈  |  0.99x≈  |  0.96x≈  |  0.96x≈  |  0.97x≈  |  0.96x≈  |  0.98x≈  |     0.98x      |   Tie (10≈)   |
| `clone()`                       |  4.05x  |  3.59x   |  3.21x   |  3.63x   |  1.36x   |  1.38x   |  1.43x   |  1.42x   |  1.33x   |  1.31x   |     2.02x      |      V3       |
| `contains(hit)`                 |  1.23x  |  1.34x   |  1.31x   |  1.19x   |  1.25x   |  1.22x   |  1.16x   |  1.18x   |  1.18x   |  1.22x   |     1.23x      |      V3       |
| `contains(miss)`                |  1.11x  |  1.05x≈  |  1.13x   |  1.08x   |  1.25x   |  1.21x   |  1.17x   |  1.14x   |  1.16x   |  1.21x   |     1.15x      |      V3       |
| `contains(null)`                |  1.22x  |  1.20x   |  1.22x   |  1.20x   |  1.22x   |  1.21x   |  1.21x   |  1.24x   |  1.22x   |  1.24x   |     1.22x      |      V3       |
| `contains(treeBin)`             |  0.88x  |  0.86x   |  0.95x≈  |  0.88x   |  0.91x   |  0.99x≈  |  0.94x≈  |  0.97x≈  |  1.04x≈  |  0.91x   |     0.93x      | V2 (5/10, 5≈) |
| `containsAll(collection)`       |  1.18x  |  1.12x   |  1.18x   |  1.19x   |  1.13x   |  1.16x   |  1.15x   |  1.15x   |  1.16x   |  1.15x   |     1.16x      |      V3       |
| `deserialize()`                 |  1.52x  |  1.21x   |  1.52x   |  1.50x   |  1.50x   |  1.38x   |  1.52x   |  1.52x   |  1.51x   |  1.43x   |     1.46x      |      V3       |
| `equals(other)`                 |  1.17x  |  1.22x   |  1.27x   |  1.28x   |  1.31x   |  1.26x   |  1.30x   |  1.34x   |  1.32x   |  1.55x   |     1.30x      |      V3       |
| `hashCode()`                    |  1.18x  |  1.19x   |  0.97x≈  |  1.10x   |  0.90x   |  1.00x≈  |  1.03x≈  |  1.06x   |  1.08x   |  0.84x   |     1.03x      |      V3       |
| `isEmpty()`                     |  1.39x  |  1.34x   |  1.40x   |  1.39x   |  1.39x   |  1.39x   |  1.40x   |  1.38x   |  1.39x   |  1.38x   |     1.39x      |      V3       |
| `iterator()`                    |  1.59x  |  1.60x   |  1.46x   |  1.53x   |  1.43x   |  1.45x   |  1.48x   |  1.58x   |  1.61x   |  2.08x   |     1.57x      |      V3       |
| `iter.remove()`                 | 1.05x≈  |  1.32x   |  1.32x   |  1.39x   |  1.40x   |  1.40x   |  1.46x   |  1.50x   |  1.35x   |  1.73x   |     1.38x      |      V3       |
| `remove(hit)`                   |  0.81x  |  0.88x   |  0.82x   |  0.69x   |  0.72x   |  0.78x   |  0.77x   |  0.80x   |  0.80x   |  0.79x   |     0.79x      |      V2       |
| `remove(miss)`                  |  0.11x  |  0.11x   |  0.12x   |  0.15x   |  0.16x   |  0.09x   |  0.16x   |  0.16x   |  0.14x   |  0.16x   |     0.13x      |      V2       |
| `remove + add(key)`             | 1.06x≈  |  1.31x   |  1.51x   |  1.49x   |  1.40x   |  1.41x   |  1.54x   |  1.55x   |  1.56x   |  1.49x   |     1.42x      |      V3       |
| `remove + add(null)`            |  1.46x  |  1.22x   |  1.21x   |  1.21x   |  1.19x   |  1.20x   |  1.20x   |  1.21x   |  1.21x   |  1.22x   |     1.23x      |      V3       |
| `remove + add(treeBin)`         |  0.79x  |  0.83x   |  0.83x   |  0.88x   |  0.89x   |  0.91x   |  0.93x≈  |  0.95x≈  |  0.91x≈  |  0.90x   |     0.88x      |      V2       |
| `removeAll(equalList)`          | 665.27x | 1667.08x | 2380.70x | 3718.02x | 4085.82x | 5363.87x | 6200.65x | 6946.95x | 7343.87x | 8782.82x |    3781.39x    |      V3       |
| `removeAll(largerSet)`          |  1.54x  |  1.71x   |  1.77x   |  1.70x   |  1.58x   |  1.67x   |  1.70x   |  1.72x   |  1.73x   |  1.54x   |     1.67x      |      V3       |
| `removeAll(smallList)`          |  0.93x  |  1.00x≈  |  0.96x≈  |  0.95x≈  |  0.95x≈  |  0.94x   |  0.95x   |  0.93x   |  0.92x   |  0.95x   |     0.95x      |      V2       |
| `removeIf(predicate)`           |  1.08x  |  1.20x   |  1.36x   |  1.34x   |  1.48x   |  1.29x   |  1.42x   |  1.45x   |  1.37x   |  1.69x   |     1.36x      |      V3       |
| `retainAll(HashSet)`            |  1.29x  |  1.46x   |  1.04x≈  |  1.37x   |  1.02x≈  |  1.05x≈  |  1.06x   |  1.06x   |  1.07x   |  1.02x≈  |     1.13x      |      V3       |
| `retainAll(list)`               | 473.36x | 841.41x  | 1153.20x | 1536.00x | 1207.82x | 1523.47x | 1750.64x | 2133.91x | 2485.15x | 2027.34x |    1376.57x    |      V3       |
| `retainAll(ownSet)`             |  1.42x  |  1.83x   |  1.77x   |  2.07x   |  1.50x   |  1.55x   |  1.66x   |  1.67x   |  1.70x   |  1.44x   |     1.65x      |      V3       |
| `retainAll(TreeSet)`            | 1.02x≈  |  1.04x≈  |  1.04x≈  |  1.01x≈  |  1.00x≈  |  1.00x≈  |  1.00x≈  |  1.01x≈  |  1.01x≈  |  1.00x≈  |     1.01x      |   Tie (10≈)   |
| `serialize()`                   |  1.23x  |  1.19x   |  1.18x   |  1.18x   |  1.16x   |  1.20x   |  1.17x   |  1.14x   |  1.17x   |  1.17x   |     1.18x      |      V3       |
| `size()`                        |  1.39x  |  1.39x   |  1.40x   |  1.38x   |  1.39x   |  1.39x   |  1.40x   |  1.39x   |  1.39x   |  1.39x   |     1.39x      |      V3       |
| `spliterator()`                 |  1.18x  |  1.18x   |  1.14x   |  1.12x   |  1.03x≈  |  1.03x≈  |  1.04x≈  |  1.04x≈  |  1.04x≈  |  1.12x   |     1.09x      | V3 (4/10, 6≈) |
| `toArray()`                     |  1.35x  |  1.33x   |  1.04x≈  |  1.00x≈  |  1.00x≈  |  0.98x≈  |  0.99x≈  |  0.99x≈  |  0.99x≈  |  0.97x≈  |     1.06x      | V3 (2/10, 8≈) |
| `toArray(T[])`                  |  1.07x  |  1.02x≈  |  1.01x≈  |  1.01x≈  |  0.98x≈  |  0.97x≈  |  0.97x≈  |  0.96x≈  |  0.97x≈  |  0.98x≈  |     0.99x      | V2 (1/10, 9≈) |
| `toString()`                    |  1.52x  |  1.60x   |  1.76x   |  1.78x   |  1.31x   |  1.32x   |  1.25x   |  1.27x   |  1.26x   |  1.28x   |     1.42x      |      V3       |

> **Note:** Speedups are calculated as `CustomSetV2 Score ÷ CustomSetV3 Score` (`ns/op`, average time per operation; 
`> 1.00x` favors `CustomSetV3`, `< 1.00x` favors `CustomSetV2`). **`≈`** marks cells within near-parity (`0.95x–1.05x`) 
or with overlapping **99.9% JMH confidence intervals** (`Score ± Score Error`). `GeoMean` is the geometric mean across 
all 10 collection sizes (`10K`–`100K`); `Winner` reflects the per-size win/near-parity counts and geometric mean 
direction where applicable.

### V3 vs V1

> **Important Note on Structural Validity:** Version 1 is an array-backed implementation that does **not** use a hash 
table or treeify collision bins into Red-Black trees. Consequently, tree-bin workloads (`contains(treeBin)`, `remove + 
add(treeBin)`) and other bucket/tree-specific behaviors are **not** direct apples-to-apples structural parity 
comparisons against Version 1, and results on those benchmarks should be interpreted with that architectural difference 
in mind.

| Operation                       |   10K   |   20K   |   30K    |   40K    |   50K    |   60K    |   70K    |   80K    |   90K    |   100K   | Geometric Mean |    Winner     |
|:--------------------------------|:-------:|:-------:|:--------:|:--------:|:--------:|:--------:|:--------:|:--------:|:--------:|:--------:|:--------------:|:-------------:|
| `new Set()`                     |  2.99x  |  2.97x  |  2.93x   |  2.99x   |  2.99x   |  2.92x   |  2.97x   |  2.99x   |  2.98x   |  3.00x   |     2.97x      |      V3       |
| `new Set(capacity)`             | 447.37x | 707.83x | 972.02x  | 1288.18x | 1531.47x | 1807.10x | 2123.48x | 2582.03x | 2609.58x | 3037.91x |    1471.80x    |      V3       |
| `new Set(capacity, loadFactor)` | 445.85x | 707.29x | 974.68x  | 1290.55x | 1530.17x | 1822.91x | 2129.31x | 2611.29x | 2606.04x | 3003.03x |    1473.18x    |      V3       |
| `new Set(collection)`           |  1.68x  |  1.68x  |  1.67x   |  1.87x   |  0.49x   |  0.52x   |  0.49x   |  0.49x   |  0.51x   |  1.58x   |     0.92x      |      V1       |
| `add(E)`                        |  8.95x  |  7.58x  |  6.57x   |  8.01x   |  2.04x   |  2.10x   |  2.23x   |  2.02x   |  2.21x   |  3.33x   |     3.72x      |      V3       |
| `addAll(collection)`            | 10.85x  | 11.21x  |  11.86x  |  11.61x  |  3.22x   |  3.19x   |  3.37x   |  3.03x   |  3.38x   |  5.50x   |     5.64x      |      V3       |
| `clear()`                       | <0.01x  | <0.01x  |  <0.01x  |  <0.01x  |  <0.01x  |  <0.01x  |  <0.01x  |  <0.01x  |  <0.01x  |  <0.01x  |     <0.01x     |      V1       |
| `clone()`                       |  4.48x  |  5.95x  |  4.58x   |  5.07x   |  1.08x   |  1.12x   |  1.19x   |  1.19x   |  0.93x   |  2.17x   |     2.15x      |      V3       |
| `contains(hit)`                 |  1.26x  |  1.33x  |  1.38x   |  1.26x   |  1.30x   |  1.24x   |  1.20x   |  1.21x   |  1.11x   |  1.13x   |     1.24x      |      V3       |
| `contains(miss)`                |  2.07x  |  1.77x  |  2.42x   |  1.71x   |  2.45x   |  2.33x   |  1.93x   |  2.23x   |  1.78x   |  2.12x   |     2.07x      |      V3       |
| `contains(null)`                | 1.00x≈  | 0.98x≈  |  1.00x≈  |  0.99x≈  |  1.00x≈  |  0.97x≈  |  0.98x≈  |  1.00x≈  |  0.96x≈  |  0.97x≈  |     0.98x      |   Tie (10≈)   |
| `contains(treeBin)`             |  8.04x  |  7.75x  |  7.10x   |  7.96x   |  7.74x   |  8.08x   |  7.72x   |  8.07x   |  8.00x   |  8.00x   |     7.84x      |      V3       |
| `containsAll(collection)`       |  0.78x  |  0.64x  |  0.64x   |  0.65x   |  0.64x   |  0.62x   |  1.03x≈  |  1.04x≈  |  1.03x≈  |  0.90x   |     0.78x      |      V1       |
| `deserialize()`                 |  1.08x  |  1.07x  |  1.09x   |  1.08x   |  0.88x   |  0.87x   |  0.89x   |  0.88x   |  0.88x   |  1.02x≈  |     0.97x      |      V1       |
| `equals(other)`                 |  1.39x  |  1.51x  |  1.50x   |  1.61x   |  1.38x   |  1.50x   |  1.68x   |  1.82x   |  1.75x   |  1.47x   |     1.56x      |      V3       |
| `hashCode()`                    |  1.48x  |  1.50x  |  1.22x   |  1.60x   |  1.12x   |  1.34x   |  1.53x   |  1.63x   |  1.66x   |  1.04x≈  |     1.39x      |      V3       |
| `isEmpty()`                     | 1.00x≈  | 0.96x≈  |  1.01x≈  |  0.99x≈  |  1.00x≈  |  1.01x≈  |  1.01x≈  |  1.03x≈  |  1.00x≈  |  1.00x≈  |     1.00x      |   Tie (10≈)   |
| `iterator()`                    |  2.32x  |  2.34x  |  1.94x   |  2.30x   |  1.73x   |  1.96x   |  2.16x   |  2.44x   |  2.58x   |  2.42x   |     2.20x      |      V3       |
| `remove(hit)`                   | 0.95x≈  | 0.99x≈  |  1.03x≈  |  0.98x≈  |  1.05x≈  |  1.03x≈  |  1.08x   |  1.05x≈  |  1.10x   |  1.04x≈  |     1.03x      | V3 (2/10, 8≈) |
| `remove(miss)`                  |  0.10x  |  0.10x  |  0.11x   |  0.14x   |  0.14x   |  0.08x   |  0.15x   |  0.15x   |  0.13x   |  0.14x   |     0.12x      |      V1       |
| `remove + add(key)`             |  1.42x  |  1.78x  |  1.85x   |  1.88x   |  2.03x   |  2.02x   |  2.04x   |  2.06x   |  2.02x   |  1.88x   |     1.89x      |      V3       |
| `remove + add(null)`            |  1.48x  |  1.22x  |  1.23x   |  1.22x   |  1.21x   |  1.22x   |  1.22x   |  1.22x   |  1.22x   |  1.22x   |     1.24x      |      V3       |
| `remove + add(treeBin)`         |  4.07x  |  4.18x  |  4.26x   |  4.06x   |  3.53x   |  3.49x   |  3.54x   |  3.67x   |  3.54x   |  3.52x   |     3.78x      |      V3       |
| `removeAll(equalList)`          | 0.95x≈  |  1.26x  |  1.21x   |  1.38x   |  1.37x   |  1.24x   |  1.20x   |  1.24x   |  1.11x   |  1.39x   |     1.23x      |      V3       |
| `removeAll(largerSet)`          |  3.87x  |  4.59x  |  4.58x   |  4.90x   |  4.10x   |  4.34x   |  4.46x   |  4.72x   |  4.73x   |  4.89x   |     4.51x      |      V3       |
| `removeAll(smallList)`          | 1.02x≈  |  1.15x  |  1.19x   |  1.18x   |  1.05x   |  1.01x≈  |  1.01x≈  |  1.01x≈  |  1.02x≈  |  1.38x   |     1.10x      | V3 (5/10, 5≈) |
| `removeIf(predicate)`           |  0.94x  | 1.04x≈  |  1.04x≈  |  1.13x   |  0.97x≈  |  0.90x   |  1.04x≈  |  1.08x   |  1.06x   |  1.11x   |     1.03x      |      V3       |
| `retainAll(HashSet)`            |  1.73x  |  1.74x  |  1.43x   |  1.75x   |  1.44x   |  1.45x   |  1.47x   |  1.48x   |  1.54x   |  1.47x   |     1.54x      |      V3       |
| `retainAll(list)`               | 442.66x | 833.86x | 1201.64x | 1675.81x | 1579.28x | 1789.40x | 1962.70x | 2229.91x | 2594.23x | 2116.82x |    1480.19x    |      V3       |
| `retainAll(ownSet)`             |  1.33x  |  1.66x  |  1.69x   |  1.81x   |  1.56x   |  1.56x   |  1.67x   |  1.70x   |  1.88x   |  1.61x   |     1.64x      |      V3       |
| `retainAll(TreeSet)`            | 1.04x≈  | 1.04x≈  |  1.03x≈  |  1.05x≈  |  1.03x≈  |  1.03x≈  |  1.04x≈  |  1.03x≈  |  1.04x≈  |  1.03x≈  |     1.04x      |   Tie (10≈)   |
| `serialize()`                   |  1.10x  |  1.05x  |  1.05x   |  0.99x≈  |  1.01x≈  |  1.06x   |  1.06x   |  1.03x≈  |  1.05x   |  1.01x≈  |     1.04x      |      V3       |
| `size()`                        | 1.00x≈  | 1.00x≈  |  1.01x≈  |  1.00x≈  |  1.00x≈  |  1.00x≈  |  1.04x≈  |  1.00x≈  |  0.99x≈  |  1.00x≈  |     1.00x      |   Tie (10≈)   |
| `spliterator()`                 |  1.58x  |  1.67x  |  1.33x   |  1.65x   |  1.14x   |  1.27x   |  1.38x   |  1.42x   |  1.57x   |  1.10x   |     1.40x      |      V3       |
| `toArray()`                     |  1.47x  |  1.51x  |  1.32x   |  1.61x   |  1.18x   |  1.33x   |  1.47x   |  1.54x   |  1.66x   |  1.06x   |     1.40x      |      V3       |
| `toArray(T[])`                  |  1.47x  |  1.45x  |  1.29x   |  1.51x   |  1.12x   |  1.33x   |  1.47x   |  1.54x   |  1.67x   |  1.09x   |     1.38x      |      V3       |
| `toString()`                    |  1.52x  |  1.52x  |  1.44x   |  1.49x   |  1.21x   |  1.11x   |  1.08x   |  1.15x   |  1.10x   |  1.20x   |     1.27x      |      V3       |

> **Note:** Speedups are calculated as `CustomSetV1 Score ÷ CustomSetV3 Score` (`ns/op`, average time per operation; 
`> 1.00x` favors `CustomSetV3`, `< 1.00x` favors `CustomSetV1`). Ratios below `0.01x` are displayed as `<0.01x`. **`≈`**
marks cells within near-parity (`0.95x–1.05x`) or with overlapping **99.9% JMH confidence intervals** 
(`Score ± Score Error`). `GeoMean` is the geometric mean across all 10 collection sizes (`10K`–`100K`); `Winner` 
reflects the per-size win/near-parity counts and geometric mean direction where applicable.

*Note: The following performance charts are designed to be viewed in dark mode.*

### Heat Maps
![V3 vs JDK Heatmap](PerformanceTesting/V3_JDK/heatmap.png)
![V3 vs V2 Heatmap](PerformanceTesting/V3_V2/heatmap.png)
![V3 vs V1 Heatmap](PerformanceTesting/V3_V1/heatmap.png)

### Geometric Mean Comparisons
![V3 vs JDK Geometric Mean](PerformanceTesting/V3_JDK/geometric.png)
![V3 vs V2 Geometric Mean](PerformanceTesting/V3_V2/geometric.png)
![V3 vs V1 Geometric Mean](PerformanceTesting/V3_V1/geometric.png)

## Grouped Graphs

### V3 vs JDK Grid
![V3 vs JDK Grid](PerformanceTesting/V3_JDK/grid.png)

### V3 vs V2 Grid
![V3 vs V2 Grid](PerformanceTesting/V3_V2/grid.png)

### V3 vs V1 Grid
![V3 vs V1 Grid](PerformanceTesting/V3_V1/grid.png)

## Individual Graphs

### V3 vs JDK Performance
<details>
<summary>Click to expand V3 vs JDK Performance charts (36 charts)</summary>

![constructor() — V3 vs JDK Performance](PerformanceTesting/V3_JDK/constructor.png)
![constructor(int) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/constructorCapacity.png)
![constructor(int, double) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/constructorCapacityLoadFactor.png)
![constructor(Collection) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/constructorCollection.png)
![add(E) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/add.png)
![addAll(Collection) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/addAll.png)
![clear() — V3 vs JDK Performance](PerformanceTesting/V3_JDK/clear.png)
![clone() — V3 vs JDK Performance](PerformanceTesting/V3_JDK/clone.png)
![contains(Object) hit — V3 vs JDK Performance](PerformanceTesting/V3_JDK/containsHit.png)
![contains(Object) miss — V3 vs JDK Performance](PerformanceTesting/V3_JDK/containsMiss.png)
![contains(Object) null — V3 vs JDK Performance](PerformanceTesting/V3_JDK/containsNull.png)
![contains(Object) treeBin — V3 vs JDK Performance](PerformanceTesting/V3_JDK/containsTreeBin.png)
![containsAll(Collection) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/containsAll.png)
![deserialize() — V3 vs JDK Performance](PerformanceTesting/V3_JDK/deserialize.png)
![equals(Object) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/equals.png)
![hashCode() — V3 vs JDK Performance](PerformanceTesting/V3_JDK/hashCode.png)
![isEmpty() — V3 vs JDK Performance](PerformanceTesting/V3_JDK/isEmpty.png)
![iter.remove() — V3 vs JDK Performance](PerformanceTesting/V3_JDK/iterRemove.png)
![iterator() — V3 vs JDK Performance](PerformanceTesting/V3_JDK/iterator.png)
![remove + add(key) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/removeAndReadd.png)
![remove + add(null) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/removeAndReaddNull.png)
![remove + add(treeBin) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/removeAndReaddTreeBin.png)
![removeAll(equalList) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/removeAllEqualList.png)
![removeAll(largerSet) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/removeAllLargerSet.png)
![removeAll(smallList) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/removeAllSmallList.png)
![removeIf(predicate) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/removeIf.png)
![retainAll(HashSet) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/retainAllHashSet.png)
![retainAll(list) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/retainAllList.png)
![retainAll(ownSet) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/retainAllOwnSet.png)
![retainAll(TreeSet) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/retainAllTreeSet.png)
![serialize() — V3 vs JDK Performance](PerformanceTesting/V3_JDK/serialize.png)
![size() — V3 vs JDK Performance](PerformanceTesting/V3_JDK/size.png)
![spliterator() — V3 vs JDK Performance](PerformanceTesting/V3_JDK/spliterator.png)
![toArray() — V3 vs JDK Performance](PerformanceTesting/V3_JDK/toArray.png)
![toArray(T[]) — V3 vs JDK Performance](PerformanceTesting/V3_JDK/toArrayT.png)
![toString() — V3 vs JDK Performance](PerformanceTesting/V3_JDK/toString.png)

</details>

### V3 vs V2 Performance
<details>
<summary>Click to expand V3 vs V2 Performance charts (36 charts)</summary>

![constructor() — V3 vs V2 Performance](PerformanceTesting/V3_V2/constructor.png)
![constructor(int) — V3 vs V2 Performance](PerformanceTesting/V3_V2/constructorCapacity.png)
![constructor(int, double) — V3 vs V2 Performance](PerformanceTesting/V3_V2/constructorCapacityLoadFactor.png)
![constructor(Collection) — V3 vs V2 Performance](PerformanceTesting/V3_V2/constructorCollection.png)
![add(E) — V3 vs V2 Performance](PerformanceTesting/V3_V2/add.png)
![addAll(Collection) — V3 vs V2 Performance](PerformanceTesting/V3_V2/addAll.png)
![clear() — V3 vs V2 Performance](PerformanceTesting/V3_V2/clear.png)
![clone() — V3 vs V2 Performance](PerformanceTesting/V3_V2/clone.png)
![contains(Object) hit — V3 vs V2 Performance](PerformanceTesting/V3_V2/containsHit.png)
![contains(Object) miss — V3 vs V2 Performance](PerformanceTesting/V3_V2/containsMiss.png)
![contains(Object) null — V3 vs V2 Performance](PerformanceTesting/V3_V2/containsNull.png)
![contains(Object) treeBin — V3 vs V2 Performance](PerformanceTesting/V3_V2/containsTreeBin.png)
![containsAll(Collection) — V3 vs V2 Performance](PerformanceTesting/V3_V2/containsAll.png)
![deserialize() — V3 vs V2 Performance](PerformanceTesting/V3_V2/deserialize.png)
![equals(Object) — V3 vs V2 Performance](PerformanceTesting/V3_V2/equals.png)
![hashCode() — V3 vs V2 Performance](PerformanceTesting/V3_V2/hashCode.png)
![isEmpty() — V3 vs V2 Performance](PerformanceTesting/V3_V2/isEmpty.png)
![iter.remove() — V3 vs V2 Performance](PerformanceTesting/V3_V2/iterRemove.png)
![iterator() — V3 vs V2 Performance](PerformanceTesting/V3_V2/iterator.png)
![remove + add(key) — V3 vs V2 Performance](PerformanceTesting/V3_V2/removeAndReadd.png)
![remove + add(null) — V3 vs V2 Performance](PerformanceTesting/V3_V2/removeAndReaddNull.png)
![remove + add(treeBin) — V3 vs V2 Performance](PerformanceTesting/V3_V2/removeAndReaddTreeBin.png)
![removeAll(equalList) — V3 vs V2 Performance](PerformanceTesting/V3_V2/removeAllEqualList.png)
![removeAll(largerSet) — V3 vs V2 Performance](PerformanceTesting/V3_V2/removeAllLargerSet.png)
![removeAll(smallList) — V3 vs V2 Performance](PerformanceTesting/V3_V2/removeAllSmallList.png)
![removeIf(predicate) — V3 vs V2 Performance](PerformanceTesting/V3_V2/removeIf.png)
![retainAll(HashSet) — V3 vs V2 Performance](PerformanceTesting/V3_V2/retainAllHashSet.png)
![retainAll(list) — V3 vs V2 Performance](PerformanceTesting/V3_V2/retainAllList.png)
![retainAll(ownSet) — V3 vs V2 Performance](PerformanceTesting/V3_V2/retainAllOwnSet.png)
![retainAll(TreeSet) — V3 vs V2 Performance](PerformanceTesting/V3_V2/retainAllTreeSet.png)
![serialize() — V3 vs V2 Performance](PerformanceTesting/V3_V2/serialize.png)
![size() — V3 vs V2 Performance](PerformanceTesting/V3_V2/size.png)
![spliterator() — V3 vs V2 Performance](PerformanceTesting/V3_V2/spliterator.png)
![toArray() — V3 vs V2 Performance](PerformanceTesting/V3_V2/toArray.png)
![toArray(T[]) — V3 vs V2 Performance](PerformanceTesting/V3_V2/toArrayT.png)
![toString() — V3 vs V2 Performance](PerformanceTesting/V3_V2/toString.png)

</details>

### V3 vs V1 Performance
<details>
<summary>Click to expand V3 vs V1 Performance charts (36 charts)</summary>

![constructor() — V3 vs V1 Performance](PerformanceTesting/V3_V1/constructor.png)
![constructor(int) — V3 vs V1 Performance](PerformanceTesting/V3_V1/constructorCapacity.png)
![constructor(int, double) — V3 vs V1 Performance](PerformanceTesting/V3_V1/constructorCapacityLoadFactor.png)
![constructor(Collection) — V3 vs V1 Performance](PerformanceTesting/V3_V1/constructorCollection.png)
![add(E) — V3 vs V1 Performance](PerformanceTesting/V3_V1/add.png)
![addAll(Collection) — V3 vs V1 Performance](PerformanceTesting/V3_V1/addAll.png)
![clear() — V3 vs V1 Performance](PerformanceTesting/V3_V1/clear.png)
![clone() — V3 vs V1 Performance](PerformanceTesting/V3_V1/clone.png)
![contains(Object) hit — V3 vs V1 Performance](PerformanceTesting/V3_V1/containsHit.png)
![contains(Object) miss — V3 vs V1 Performance](PerformanceTesting/V3_V1/containsMiss.png)
![contains(Object) null — V3 vs V1 Performance](PerformanceTesting/V3_V1/containsNull.png)
![contains(Object) treeBin — V3 vs V1 Performance](PerformanceTesting/V3_V1/containsTreeBin.png)
![containsAll(Collection) — V3 vs V1 Performance](PerformanceTesting/V3_V1/containsAll.png)
![deserialize() — V3 vs V1 Performance](PerformanceTesting/V3_V1/deserialize.png)
![equals(Object) — V3 vs V1 Performance](PerformanceTesting/V3_V1/equals.png)
![hashCode() — V3 vs V1 Performance](PerformanceTesting/V3_V1/hashCode.png)
![isEmpty() — V3 vs V1 Performance](PerformanceTesting/V3_V1/isEmpty.png)
![iterator() — V3 vs V1 Performance](PerformanceTesting/V3_V1/iterator.png)
![remove + add(key) — V3 vs V1 Performance](PerformanceTesting/V3_V1/removeAndReadd.png)
![remove + add(null) — V3 vs V1 Performance](PerformanceTesting/V3_V1/removeAndReaddNull.png)
![remove + add(treeBin) — V3 vs V1 Performance](PerformanceTesting/V3_V1/removeAndReaddTreeBin.png)
![removeAll(equalList) — V3 vs V1 Performance](PerformanceTesting/V3_V1/removeAllEqualList.png)
![removeAll(largerSet) — V3 vs V1 Performance](PerformanceTesting/V3_V1/removeAllLargerSet.png)
![removeAll(smallList) — V3 vs V1 Performance](PerformanceTesting/V3_V1/removeAllSmallList.png)
![removeIf(predicate) — V3 vs V1 Performance](PerformanceTesting/V3_V1/removeIf.png)
![retainAll(HashSet) — V3 vs V1 Performance](PerformanceTesting/V3_V1/retainAllHashSet.png)
![retainAll(list) — V3 vs V1 Performance](PerformanceTesting/V3_V1/retainAllList.png)
![retainAll(ownSet) — V3 vs V1 Performance](PerformanceTesting/V3_V1/retainAllOwnSet.png)
![retainAll(TreeSet) — V3 vs V1 Performance](PerformanceTesting/V3_V1/retainAllTreeSet.png)
![serialize() — V3 vs V1 Performance](PerformanceTesting/V3_V1/serialize.png)
![size() — V3 vs V1 Performance](PerformanceTesting/V3_V1/size.png)
![spliterator() — V3 vs V1 Performance](PerformanceTesting/V3_V1/spliterator.png)
![toArray() — V3 vs V1 Performance](PerformanceTesting/V3_V1/toArray.png)
![toArray(T[]) — V3 vs V1 Performance](PerformanceTesting/V3_V1/toArrayT.png)
![toString() — V3 vs V1 Performance](PerformanceTesting/V3_V1/toString.png)

</details>