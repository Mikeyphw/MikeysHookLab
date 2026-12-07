package com.mikeyphw.hooklab.qa;

import java.util.function.LongConsumer;
import java.util.function.LongSupplier;
import java.util.function.LongFunction;

/** Read-only timing observation: two consecutive samples of the same non-null
 * identity, separated by a frame-sized interval, under a single deadline. */
final class M01StableObservation {
    private M01StableObservation() {}
    static final class Timeout extends AssertionError {
        private static final long serialVersionUID=1L;
        Timeout(){super("M01 focused hardware Activity or destination not ready");}
    }
    static <T> T await(long timeout, LongSupplier clock, LongConsumer sleep, LongFunction<T> sample){
        if(timeout<=0)throw new IllegalArgumentException("positive deadline required");
        long deadline=Math.addExact(clock.getAsLong(),timeout);
        T previous=null;
        while(clock.getAsLong()<deadline){
            T observed=sample.apply(deadline);
            if(clock.getAsLong()>=deadline)break;
            if(observed!=null&&observed==previous)return observed;
            previous=observed;
            long remaining=deadline-clock.getAsLong();
            if(remaining>0)sleep.accept(Math.min(16,remaining));
        }
        throw new Timeout();
    }
}
