package customset;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OperationsPerInvocation;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.results.format.ResultFormatType;
import org.openjdk.jmh.runner.Runner;
import org.openjdk.jmh.runner.RunnerException;
import org.openjdk.jmh.runner.options.Options;
import org.openjdk.jmh.runner.options.OptionsBuilder;
import org.openjdk.jmh.runner.options.TimeValue;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Iterator;
import java.util.Random;
import java.util.Set;
import java.util.Spliterator;
import java.util.TreeSet;
import java.util.concurrent.TimeUnit;

/**
 * Benchmarks every public operation of {@link CustomSet}, plus the paths that the correctness and performance fixes
 * touched (removeAll/retainAll with different argument types, serialization, tree bins, null).
 *
 * <p>How the measurements are kept honest:
 * <ul>
 *   <li>Operations that destroy the set (removeAll, retainAll, clear, removeIf, iterator removal) run on a fresh copy
 *       made in an {@code @Setup(Level.Invocation)} method, so {@code clone()} is NOT part of the timed region.
 *       Level.Invocation times each call individually, which is fine for these O(N) operations but must never be
 *       used for nanosecond-scale ones, so it lives in the nested {@link Fresh} state and only those benchmarks use it.</li>
 *   <li>Single-element remove is measured as a remove + add of the same key (for hits/readd), or a standalone
 *       {@code remove(missKey)} on a non-present key so set state is unchanged.</li>
 *   <li>contains is measured over a block of random, pre-boxed keys ({@code @OperationsPerInvocation}), for hits and
 *       misses, so it is not a single hot bucket and the result is per lookup.</li>
 *   <li>Fixtures (including the set that equals() compares against) are built in setup, not in the timed region.</li>
 * </ul>
 *
 * <p>Only the public API is used, so the same class can be turned into a {@code java.util.HashSet} baseline with
 * {@code make-hashset-baseline.sh}.
 *
 * <p>Run everything: {@code java -cp ... customset.CustomSetV3Benchmark}. Shorter: use the JMH CLI, e.g.
 * {@code -p size=10000,100000 -f 1 -wi 3 -i 5}, or exclude benchmarks with {@code -e benchmarkRemoveAllEqualSizeList}.
 */
@State(Scope.Benchmark)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 10, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(value = 3, jvmArgsAppend = {"-Xms2g", "-Xmx2g"})
public class CustomSetBenchmark {

    private static final int LOOKUP_BLOCK = 1000;
    private static final int TREE_BIN_KEYS = 256;

    @Param({"10000", "20000", "30000", "40000", "50000", "60000", "70000", "80000", "90000", "100000"})
    public int size;

    // ---- read-only fixtures -------------------------------------------------------------------------------------
    private CustomSet<Integer> baseSet;
    private CustomSet<Integer> equalSet;
    private CustomSet<Integer> nullSet;
    private Integer[] hitKeys;
    private Integer[] missKeys;
    private Integer singleMissKey;

    private Collection<Integer> inputCollection;
    private Collection<Integer> smallInputCollection;
    private Collection<Integer> removeSmallList;      // N/5 elements, set is larger  -> "iterate the argument" path
    private Collection<Integer> removeEqualSizeList;  // N elements (half overlapping) -> list is NOT smaller than the set
    private Set<Integer> removeLargerSet;             // 2N elements (half overlapping) -> argument Set larger than the set
    private Collection<Integer> retainList;           // N/2 even numbers, a List
    private Set<Integer> retainJdkHashSet;            // always a java.util.HashSet
    private Set<Integer> retainOwnSet;                // the set type under test (CustomSet; HashSet in the baseline)
    private Set<Integer> retainTreeSet;               // same contents as TreeSet

    private byte[] serialized;

    // ---- fixtures that are restored after every operation -------------------------------------------------------
    private CustomSet<Integer> mutableSet;
    private CustomSet<Integer> hitRemoveSet;
    private CustomSet<Collider> treeBinSet;
    private Collider[] colliders;

    private int removeCursor;
    private int hitRemoveCursor;

    /** Elements that all share one hash code, so they pile into one bin and force it to become a Red-Black tree. */
    public static final class Collider implements Comparable<Collider> {
        final int id;

        Collider(int id) {
            this.id = id;
        }

        @Override
        public int hashCode() {
            return 7;
        }

        @Override
        public boolean equals(Object o) {
            return o instanceof Collider c && c.id == id;
        }

        @Override
        public int compareTo(Collider other) {
            return Integer.compare(id, other.id);
        }
    }

    /** A fresh copy of the base set for every single invocation (copy time is not measured). */
    @State(Scope.Thread)
    public static class Fresh {
        @Param({"10000", "20000", "30000", "40000", "50000", "60000", "70000", "80000", "90000", "100000"})
        public int size;

        CustomSet<Integer> base;
        CustomSet<Integer> work;

        @Setup(Level.Trial)
        public void trial() {
            base = new CustomSet<>();
            for (int i = 0; i < size; i++) base.add(i);
        }

        @Setup(Level.Invocation)
        public void fresh() {
            work = copyOf(base);
        }
    }

    static CustomSet<Integer> copyOf(CustomSet<Integer> s) {
        return s.clone();
    }

    @Setup(Level.Trial)
    public void setupTrial() throws IOException, ClassNotFoundException {
        Random random = new Random(42);

        baseSet = new CustomSet<>();
        equalSet = new CustomSet<>();
        for (int i = 0; i < size; i++) {
            baseSet.add(i);
            equalSet.add(i);
        }
        mutableSet = copyOf(baseSet);
        hitRemoveSet = copyOf(baseSet);
        singleMissKey = size + 1;

        nullSet = new CustomSet<>(baseSet);
        nullSet.add(null);

        hitKeys = new Integer[LOOKUP_BLOCK];
        missKeys = new Integer[LOOKUP_BLOCK];
        for (int i = 0; i < LOOKUP_BLOCK; i++) {
            hitKeys[i] = random.nextInt(size);
            missKeys[i] = size + random.nextInt(size);
        }

        inputCollection = range(0, size);
        smallInputCollection = range(0, Math.max(1, size / 10));
        removeSmallList = range(0, size / 5);
        removeEqualSizeList = range(size / 2, size / 2 + size);
        removeLargerSet = new CustomSet<>(range(size / 2, size / 2 + 2 * size));

        Collection<Integer> evens = new ArrayList<>(size / 2);
        for (int i = 0; i < size; i += 2) evens.add(i);
        retainList = evens;
        retainJdkHashSet = new java.util.HashSet<>(evens);
        retainOwnSet = new CustomSet<>(evens);
        retainTreeSet = new TreeSet<>(evens);

        treeBinSet = new CustomSet<>(1024);
        colliders = new Collider[TREE_BIN_KEYS];
        for (int i = 0; i < TREE_BIN_KEYS; i++) {
            colliders[i] = new Collider(i);
            treeBinSet.add(colliders[i]);
        }

        serialized = serializeBase();
        // Sanity checks so a broken build fails loudly instead of producing meaningless numbers.
        if (!deserializeBase().equals(baseSet)) throw new IllegalStateException("serialization round trip failed");
        if (!baseSet.equals(equalSet) || !nullSet.contains(null) || treeBinSet.size() != TREE_BIN_KEYS)
            throw new IllegalStateException("fixture setup failed");
    }

    private byte[] serializeBase() throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream(size * 24);
        try (ObjectOutputStream out = new ObjectOutputStream(bytes)) {
            out.writeObject(baseSet);
        }
        return bytes.toByteArray();
    }

    @SuppressWarnings("unchecked")
    private CustomSet<Integer> deserializeBase() throws IOException, ClassNotFoundException {
        try (ObjectInputStream in = new ObjectInputStream(new ByteArrayInputStream(serialized))) {
            return (CustomSet<Integer>) in.readObject();
        }
    }

    private static Collection<Integer> range(int fromInclusive, int toExclusive) {
        ArrayList<Integer> list = new ArrayList<>(toExclusive - fromInclusive);
        for (int i = fromInclusive; i < toExclusive; i++) list.add(i);
        return list;
    }

    // =========================================================================================================
    // Constructors
    // =========================================================================================================

    @Benchmark
    public CustomSet<Integer> benchmarkConstructor() {
        return new CustomSet<>();
    }

    @Benchmark
    public CustomSet<Integer> benchmarkConstructorCapacity() {
        return new CustomSet<>(size);
    }

    @Benchmark
    public CustomSet<Integer> benchmarkConstructorCapacityLoadFactor() {
        return new CustomSet<>(size, 0.75f);
    }

    @Benchmark
    public CustomSet<Integer> benchmarkConstructorCollection() {
        return new CustomSet<>(inputCollection);
    }

    // =========================================================================================================
    // Insertion and copying
    // =========================================================================================================

    /** N individual adds into an empty set (includes the resizes along the way). */
    @Benchmark
    public CustomSet<Integer> benchmarkAdd() {
        CustomSet<Integer> s = new CustomSet<>();
        for (int j = 0; j < size; j++) s.add(j);
        return s;
    }

    @Benchmark
    public boolean benchmarkAddAll() {
        CustomSet<Integer> s = new CustomSet<>();
        return s.addAll(inputCollection);
    }

    /** The cost of copying the set: use it as the baseline when judging anything that used to include a clone. */
    @Benchmark
    public CustomSet<Integer> benchmarkClone() {
        return copyOf(baseSet);
    }

    // =========================================================================================================
    // Lookup
    // =========================================================================================================

    @Benchmark
    @OperationsPerInvocation(LOOKUP_BLOCK)
    public int benchmarkContainsHit() {
        int hits = 0;
        for (Integer key : hitKeys) if (baseSet.contains(key)) hits++;
        return hits;
    }

    @Benchmark
    @OperationsPerInvocation(LOOKUP_BLOCK)
    public int benchmarkContainsMiss() {
        int hits = 0;
        for (Integer key : missKeys) if (baseSet.contains(key)) hits++;
        return hits;
    }

    @Benchmark
    public boolean benchmarkContainsNull() {
        return nullSet.contains(null);
    }

    /** One element out of a bin that has been converted to a Red-Black tree. Per lookup. */
    @Benchmark
    @OperationsPerInvocation(TREE_BIN_KEYS)
    public int benchmarkContainsTreeBin() {
        int hits = 0;
        for (Collider c : colliders) if (treeBinSet.contains(c)) hits++;
        return hits;
    }

    @Benchmark
    public boolean benchmarkContainsAll() {
        return baseSet.containsAll(smallInputCollection);
    }

    @Benchmark
    public boolean benchmarkEquals() {
        return baseSet.equals(equalSet);
    }

    @Benchmark
    public int benchmarkHashCode() {
        return baseSet.hashCode();
    }

    @Benchmark
    public boolean benchmarkIsEmpty() {
        return baseSet.isEmpty();
    }

    @Benchmark
    public int benchmarkSize() {
        return baseSet.size();
    }

    // =========================================================================================================
    // Traversal and conversion
    // =========================================================================================================

    @Benchmark
    public int benchmarkIterator() {
        int sum = 0;
        for (Integer item : baseSet) sum += item;
        return sum;
    }

    @Benchmark
    public int benchmarkSpliterator() {
        Spliterator<Integer> spliterator = baseSet.spliterator();
        final int[] sum = {0};
        spliterator.forEachRemaining(i -> sum[0] += i);
        return sum[0];
    }

    @Benchmark
    public Object[] benchmarkToArray() {
        return baseSet.toArray();
    }

    @Benchmark
    public Integer[] benchmarkToArrayT() {
        return baseSet.toArray(new Integer[0]);
    }

    @Benchmark
    public String benchmarkToString() {
        return baseSet.toString();
    }

    // =========================================================================================================
    // Single-element removal (state is restored, so no clone is needed)
    // =========================================================================================================

    /** Single-element hit removal across rotating keys, restoring the key so the set stays populated. */
    @Benchmark
    public boolean benchmarkRemoveHit() {
        Integer key = hitKeys[hitRemoveCursor];
        hitRemoveCursor = (hitRemoveCursor + 1 == LOOKUP_BLOCK) ? 0 : hitRemoveCursor + 1;
        boolean removed = hitRemoveSet.remove(key);
        hitRemoveSet.add(key);
        return removed;
    }

    /** Single-element miss removal on a key absent from the set (set state is unchanged). */
    @Benchmark
    public boolean benchmarkRemoveMiss() {
        return baseSet.remove(singleMissKey);
    }

    /** remove(key) followed by add(key): returns the set to its original state. Rotates through random keys. */
    @Benchmark
    public boolean benchmarkRemoveAndReadd() {
        Integer key = hitKeys[removeCursor];
        removeCursor = (removeCursor + 1 == LOOKUP_BLOCK) ? 0 : removeCursor + 1;
        boolean removed = mutableSet.remove(key);
        mutableSet.add(key);
        return removed;
    }

    @Benchmark
    public boolean benchmarkRemoveAndReaddNull() {
        boolean removed = nullSet.remove(null);
        nullSet.add(null);
        return removed;
    }

    /** remove + add of every key in a Red-Black tree bin (exercises the tree removal path). Per remove+add pair. */
    @Benchmark
    @OperationsPerInvocation(TREE_BIN_KEYS)
    public int benchmarkRemoveAndReaddTreeBin() {
        int removed = 0;
        for (Collider c : colliders) {
            if (treeBinSet.remove(c)) removed++;
            treeBinSet.add(c);
        }
        return removed;
    }

    // =========================================================================================================
    // Bulk removal on a fresh copy per invocation (copy time is NOT measured)
    // =========================================================================================================

    /** Argument is a List with N/5 elements: the set is larger, so the argument is iterated. */
    @Benchmark
    public boolean benchmarkRemoveAllSmallList(Fresh f) {
        return f.work.removeAll(removeSmallList);
    }

    /**
     * Argument is a List with N elements (half overlapping), i.e. NOT smaller than the set. Before the fix this scanned
     * the set and called list.contains per element (O(N*M)); java.util.HashSet still does. On a HashSet baseline this
     * is very slow at large sizes: exclude it there with {@code -e benchmarkRemoveAllEqualSizeList} if you are short on time.
     */
    @Benchmark
    public boolean benchmarkRemoveAllEqualSizeList(Fresh f) {
        return f.work.removeAll(removeEqualSizeList);
    }

    /** Argument is a Set with 2N elements: the whole table is scanned with O(1) lookups into the argument. */
    @Benchmark
    public boolean benchmarkRemoveAllLargerSet(Fresh f) {
        return f.work.removeAll(removeLargerSet);
    }

    @Benchmark
    public boolean benchmarkRemoveIf(Fresh f) {
        return f.work.removeIf(i -> (i & 1) == 0);
    }

    @Benchmark
    public int benchmarkIteratorRemoveAll(Fresh f) {
        int removed = 0;
        for (Iterator<Integer> it = f.work.iterator(); it.hasNext(); ) {
            it.next();
            it.remove();
            removed++;
        }
        return removed;
    }

    @Benchmark
    public CustomSet<Integer> benchmarkClear(Fresh f) {
        f.work.clear();
        return f.work;
    }

    // =========================================================================================================
    // retainAll with every kind of argument (fresh copy per invocation)
    // =========================================================================================================

    /** A List argument: copied into a hash set first, so O(N + M). java.util.HashSet is O(N*M) here. */
    @Benchmark
    public boolean benchmarkRetainAllList(Fresh f) {
        return f.work.retainAll(retainList);
    }

    @Benchmark
    public boolean benchmarkRetainAllJdkHashSetArg(Fresh f) {
        return f.work.retainAll(retainJdkHashSet);
    }

    @Benchmark
    public boolean benchmarkRetainAllOwnSetArg(Fresh f) {
        return f.work.retainAll(retainOwnSet);
    }

    /** A sorted Set: O(log M) per lookup if used directly. */
    @Benchmark
    public boolean benchmarkRetainAllTreeSetArg(Fresh f) {
        return f.work.retainAll(retainTreeSet);
    }

    // =========================================================================================================
    // Serialization
    // =========================================================================================================

    @Benchmark
    public byte[] benchmarkSerialize() throws IOException {
        return serializeBase();
    }

    @Benchmark
    public CustomSet<Integer> benchmarkDeserialize() throws IOException, ClassNotFoundException {
        return deserializeBase();
    }

    public static void main(String[] args) throws RunnerException {
        Options opt = new OptionsBuilder()
                .include(CustomSetBenchmark.class.getSimpleName())
                .mode(Mode.AverageTime)
                .timeUnit(TimeUnit.NANOSECONDS)
                .param("size", "10000", "20000", "30000", "40000", "50000",
                        "60000", "70000", "80000", "90000", "100000")
                .warmupIterations(5)
                .warmupTime(TimeValue.seconds(1))
                .measurementIterations(10)
                .measurementTime(TimeValue.seconds(1))
                .forks(3)
                .jvmArgsAppend("-Xms2g", "-Xmx2g")
                .result("custom-set-v3-results.csv")
                .resultFormat(ResultFormatType.CSV)
                .build();
        new Runner(opt).run();
    }
}