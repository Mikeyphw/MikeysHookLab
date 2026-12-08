package com.mikeyphw.hooklab.modules.merlin;

import java.util.HashSet;
import java.util.Set;

/** One foreground recording's visible species identities. Never persists bird data. */
final class DetectionTracker {
    static final int MAX_SPECIES = 4096;
    private static final long INTERVAL_MS = 5000;
    private final Set<String> seen = new HashSet<>();
    private Object session;
    private boolean seeded, saturated;
    private int pending;
    private long lastNotice;

    void reset() { seen.clear(); session = null; seeded = false; saturated = false; pending = 0; lastNotice = 0; }

    /** Invalid or incomplete frames do not create notices. First valid frame is a baseline. */
    int observe(Object key, boolean recording, boolean paused, Set<String> ids, long now) {
        if (!recording && !paused) { reset(); return 0; }
        if (key == null || ids == null || ids.size() > MAX_SPECIES || now < 0) { reset(); return 0; }
        if (!key.equals(session)) { reset(); session = key; }
        if (paused) { pending = 0; seeded = false; return 0; }
        if (saturated) return 0;
        if (!seeded) {
            for (String id : ids) {
                if (!seen.contains(id) && seen.size() == MAX_SPECIES) { seen.clear(); saturated = true; pending = 0; return 0; }
                seen.add(id);
            }
            seeded = true; lastNotice = now; return 0;
        }
        for (String id : ids) {
            if (!seen.contains(id)) {
                if (seen.size() == MAX_SPECIES) { seen.clear(); saturated = true; pending = 0; return 0; }
                seen.add(id); pending++;
            }
        }
        if (now < lastNotice) { pending = 0; lastNotice = now; return 0; }
        if (pending == 0 || now - lastNotice < INTERVAL_MS) return 0;
        int result = pending; pending = 0; lastNotice = now; return result;
    }
}
