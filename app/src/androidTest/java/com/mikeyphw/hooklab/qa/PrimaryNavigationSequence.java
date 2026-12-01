package com.mikeyphw.hooklab.qa;

/** Single-owner input scheduling. Android transport and timing are supplied by
 * the caller; no retry, destination selection, or timing-threshold changes. */
final class PrimaryNavigationSequence {
    interface Transport {
        boolean down();
        void waitUntilUp();
        boolean up();
        boolean cancel();
    }
    interface Abort { boolean requested(); }
    boolean attempted, returned, cleanupAttempted, cleanupAccepted;
    void run(Transport transport, Abort abort) {
        if (attempted) throw new IllegalStateException("navigation sequence already attempted");
        if (abort.requested()) return;
        attempted = true;
        try {
            if (!transport.down()) return;
            if (abort.requested()) return;
            transport.waitUntilUp();
            if (abort.requested()) return;
            returned = transport.up();
        } finally {
            if (!returned) {
                cleanupAttempted = true;
                try { cleanupAccepted = transport.cancel(); }
                catch (RuntimeException ignored) { cleanupAccepted = false; }
            }
        }
    }
}
