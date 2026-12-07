package com.mikeyphw.hooklab.ui;

import com.mikeyphw.hooklab.core.TweakSpec;
import java.util.Objects;

/** Independent, evidence-only axes for the workspace and individual hook. */
public final class WorkspaceHookState {
    public enum Compatibility { UNKNOWN, COMPATIBLE, INCOMPATIBLE }
    public final Boolean enabled, scoped, locked;
    public final boolean pending, writable;
    public final Compatibility compatibility;
    public final Long installedVersion;
    private WorkspaceHookState(Boolean enabled, Boolean scoped, Boolean locked, boolean pending,
            boolean writable, Long version, Compatibility compatibility) {
        this.enabled=enabled;this.scoped=scoped;this.locked=locked;this.pending=pending;
        this.writable=writable;this.installedVersion=version;this.compatibility=compatibility;
    }
    public static WorkspaceHookState project(TweakSpec spec, FrameworkSnapshot snapshot, boolean pending, boolean ownsReadyPort) {
        Objects.requireNonNull(spec);Objects.requireNonNull(snapshot);
        FrameworkSnapshot.Flag flag=snapshot.ready()?snapshot.flag(spec.id):null;
        Boolean enabled=flag==null?null:flag.enabled, locked=flag==null?null:flag.locked;
        Long version=flag==null?null:flag.installedVersion;
        Compatibility compatibility=version==null||version<1?Compatibility.UNKNOWN:
                version>=spec.minVersion&&version<=spec.maxVersion?Compatibility.COMPATIBLE:Compatibility.INCOMPATIBLE;
        return new WorkspaceHookState(enabled,snapshot.ready()?snapshot.inScope(spec.packageName):null,locked,
                pending,snapshot.ready()&&ownsReadyPort&&enabled!=null&&!pending,version,compatibility);
    }
    /** A saved flag is not evidence of a live hook; this projection never infers execution. */
    public boolean executionVerified(){return false;}
}
