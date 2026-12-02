package customset;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.infra.Blackhole;
import org.openjdk.jmh.results.format.ResultFormatType;
import org.openjdk.jmh.runner.Runner;
import org.openjdk.jmh.runner.RunnerException;
import org.openjdk.jmh.runner.options.Options;
import org.openjdk.jmh.runner.options.OptionsBuilder;
import org.openjdk.jmh.runner.options.TimeValue;

import java.util.HashSet;
import java.util.concurrent.TimeUnit;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 6, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(value = 1, jvmArgsAppend = {"-Xms2g", "-Xmx2g"})
public class HashSetHitMissBenchmark {

    @State(Scope.Thread)
    public static class BenchmarkState {

        @Param({"10000", "20000", "30000", "40000", "50000",
                "60000", "70000", "80000", "90000", "100000"})
        public int size;

        public HashSet<Integer> set;
        public Integer hitKey;
        public Integer missKey;

        @Setup(Level.Trial)
        public void setupTrial() {
            set = new HashSet<>(size);
            for (int i = 0; i < size; i++) {
                set.add(i);
            }
            hitKey = size / 2;
            missKey = size + 1;
        }

        @Setup(Level.Invocation)
        public void ensureHitPresent() {
            set.add(hitKey);
        }
    }

    @Benchmark
    public void benchmarkRemoveHit(BenchmarkState state, Blackhole bh) {
        bh.consume(state.set.remove(state.hitKey));
    }

    @Benchmark
    public void benchmarkRemoveMiss(BenchmarkState state, Blackhole bh) {
        bh.consume(state.set.remove(state.missKey));
    }

    public static void main(String[] args) throws RunnerException {
        Options opt = new OptionsBuilder()
                .include(HashSetHitMissBenchmark.class.getSimpleName())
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
                .result("remove-hit-miss-hash-set-results.csv")
                .resultFormat(ResultFormatType.CSV)
                .build();
        new Runner(opt).run();
    }
}