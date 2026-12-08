package com.mikeyphw.hooklab.modules.merlin;

import java.util.HashSet;
import java.util.Set;

public final class MerlinDetectionChecks {
    private static int checks;
    private static void expect(int actual,int expected,String name){if(actual!=expected)throw new AssertionError(name+": "+actual);checks++;}
    public static void main(String[] args){
        DetectionTracker t=new DetectionTracker();
        expect(t.observe("one",true,false,Set.of("a"),0),0,"baseline");
        expect(t.observe("one",true,false,Set.of("a","b"),1000),0,"rate limit");
        expect(t.observe("one",true,false,Set.of("a","b","c"),5000),2,"coalesce");
        expect(t.observe("one",true,false,Set.of("a","b","c"),10000),0,"duplicate compose");
        expect(t.observe("one",true,false,Set.of("a"),15000),0,"list removal");
        expect(t.observe("one",true,false,Set.of("a","b"),20000),0,"reappearance");
        expect(t.observe("one",true,true,Set.of("d"),21000),0,"pause");
        expect(t.observe("one",true,false,Set.of("a","d"),22000),0,"resume baseline");
        expect(t.observe("one",true,false,Set.of("a","d","e"),27000),1,"after resume");
        expect(t.observe("two",true,false,Set.of("b"),28000),0,"new session baseline");
        expect(t.observe("two",true,false,Set.of("c"),33000),1,"new session detects known previous species");
        expect(t.observe("two",false,false,Set.of("d"),34000),0,"stop");
        expect(t.observe("two",true,false,Set.of("d"),35000),0,"restart baseline");
        expect(t.observe(null,true,false,Set.of("d"),40000),0,"missing identity");
        expect(t.observe("three",true,false,Set.of("e"),45000),0,"after missing identity");
        expect(t.observe("three",true,false,Set.of("f"),44000),0,"clock regression");
        expect(t.observe("three",true,false,Set.of("f"),50000),0,"clock regression suppressed");
        t.reset();Set<String> full=new HashSet<>();for(int i=0;i<DetectionTracker.MAX_SPECIES;i++)full.add("bird"+i);
        expect(t.observe("four",true,false,full,0),0,"capacity baseline");
        expect(t.observe("four",true,false,Set.of("overflow"),6000),0,"capacity refuses new data");
        expect(t.observe("four",true,false,Set.of("new"),12000),0,"saturated session suppressed");
        expect(t.observe("five",true,false,Set.of("new"),18000),0,"next session recovery");
        expect(t.observe("five",true,false,Set.of("newer"),24000),1,"capacity recovers after session");
        System.out.println("MERLIN_DETECTION_CHECKS_PASS checks="+checks);
    }
}
