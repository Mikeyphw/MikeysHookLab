package com.mikeyphw.hooklab.root;

import java.util.Set;

/** Fixed typed capability protocol, deliberately not part of the pack SDK. */
final class RootCapabilityProtocol {
    static final String DESCRIPTOR="com.mikeyphw.hooklab.root.location.v1";
    enum Operation {
        STATUS(1,"status"), ACQUIRE(2,"acquire"), RELEASE(3,"release"), RECOVER(4,"recover");
        final int code; final String verb;
        Operation(int code,String verb){this.code=code;this.verb=verb;}
        static Operation decode(int value){for(Operation operation:values())if(operation.code==value)return operation;throw new IllegalArgumentException("unknown root capability");}
    }
    private static final Set<String> RESULTS=Set.of("IDLE","LEASE_ACTIVE","MANUAL_ON","MANUAL_OFF","RESTORED",
        "START_FAILED","NOT_ROOT","UNSUPPORTED","HELPER_UNAVAILABLE","HELPER_DISABLED","HELPER_UNVERIFIED",
        "STORAGE_ERROR","JOURNAL_INVALID","RECOVERY_REQUIRED","WATCHDOG_UNAVAILABLE","USER_MISMATCH",
        "LOCATION_UNAVAILABLE","COOLDOWN","BUSY","LEASE_BUSY","INVALID_REQUEST","ROOT_DENIED","ROOT_STARTUP_FAILED",
        "ROOT_RESTART_REQUIRED","ROOT_IPC_FAILED","ROOT_OPERATION_UNCERTAIN");
    static boolean owner(int allowedUid,int callingUid){return allowedUid>=10000&&allowedUid<100000&&callingUid==allowedUid;}
    static boolean valid(Operation op,int seconds){return op!=null&&(op==Operation.ACQUIRE?
        seconds==30||seconds==60||seconds==120||seconds==180||seconds==300:seconds==0);}
    static String result(String code){return code!=null&&RESULTS.contains(code)?code:"ROOT_OPERATION_UNCERTAIN";}
    private RootCapabilityProtocol(){}
}
