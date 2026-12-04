package com.mikeyphw.hooklab.packs;

import java.util.Locale;

/** Pure presentation filter. Verification and install eligibility stay in DistributionIndex. */
public final class RepositoryPresentation {
    private RepositoryPresentation() {}
    public static boolean matches(String module, String query, boolean updatesOnly, boolean hasUpdate) {
        if (updatesOnly && !hasUpdate) return false;
        String needle = query.trim().toLowerCase(Locale.ROOT);
        return module.toLowerCase(Locale.ROOT).contains(needle);
    }
}
