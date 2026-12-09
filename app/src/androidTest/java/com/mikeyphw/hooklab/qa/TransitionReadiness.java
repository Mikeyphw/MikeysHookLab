package com.mikeyphw.hooklab.qa;

import java.util.EnumSet;

/** Pure two-observation gate. Identity, geometry and every predicate must agree. */
public final class TransitionReadiness {
    public enum Operation { M01_DESTINATION, M02_SCOPE_FRAME, M02_ROUTE_FRAME, CALIBRATION_FRAME, CALIBRATION_NAVIGATION, M03_FRAME, M03_TAB, M03_POPUP, M03_CONTROL, M03_DIALOG, M03_CONFLICT_RELOAD, M03_LATEST_USE, M03_USE_CANCEL, M03_USE_CONFIRM, M04_DIALOG, WORKSPACE_TAB, WORKSPACE_DESTINATION }
    public enum Condition { TARGET, ATTACHED, FOCUSED, SHOWN, ENABLED, CLICKABLE, VISIBLE, TITLE, STABLE, HARDWARE, SIZE, SELECTED, HEADING, DISPATCH, ACTIVITY, DESTINATION, SEARCH, IME, NAVIGATION, OBSERVER, FRAME }
    public static final class Failure extends AssertionError {
        private static final long serialVersionUID=1L;
        public final Operation operation;
        private final EnumSet<Condition> missing;
        Failure(Operation operation, EnumSet<Condition> missing) {
            this(operation,missing,null);
        }
        Failure(Operation operation, EnumSet<Condition> missing, Throwable cause) {
            super("UI transition readiness: " + operation + " " + missing);
            if(cause!=null)initCause(cause);
            this.operation=operation; this.missing=missing.clone();
        }
        public EnumSet<Condition> missing(){return missing.clone();}
    }
    private Object root, control, content, geometry;
    private EnumSet<Condition> missing=EnumSet.of(Condition.TARGET);
    public boolean observe(Object nextRoot,Object nextControl,Object nextContent,Object nextGeometry,EnumSet<Condition> failed){
        missing=failed.clone();
        if(nextRoot==null||nextControl==null)missing.add(Condition.TARGET);
        if(!missing.isEmpty()){root=control=content=geometry=null;return false;}
        boolean stable=root==nextRoot&&control==nextControl&&content==nextContent&&java.util.Objects.equals(geometry,nextGeometry);
        root=nextRoot;control=nextControl;content=nextContent;geometry=nextGeometry;
        if(!stable)missing.add(Condition.STABLE);
        return stable;
    }
    public Failure failure(Operation operation){return new Failure(operation,missing.isEmpty()?EnumSet.of(Condition.STABLE):missing);}
}
