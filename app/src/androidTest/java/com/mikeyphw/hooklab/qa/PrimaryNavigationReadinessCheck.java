package com.mikeyphw.hooklab.qa;

/** Same deterministic policy checks execute locally on a JDK and on every hosted journey. */
final class PrimaryNavigationReadinessCheck {
    private static void check(boolean ok){if(!ok)throw new AssertionError("primary navigation readiness policy");}
    private static PrimaryNavigationReadiness.Sample sample(Object root,Object nav,Object item,int selected,int left,int right,int x){
        return new PrimaryNavigationReadiness.Sample(root,nav,item,selected,202,left,1192,right,1352,left,1192,right,1352,x,1272);
    }
    private static PrimaryNavigationReadiness.TouchWitness touch(int upAction,int upSource,long upEvent,long upReceived,int upDevice,boolean handled){
        PrimaryNavigationReadiness.TouchWitness w=new PrimaryNavigationReadiness.TouchWitness();
        w.observe(0,true,true,true,4098,7,0,100,100,120);
        w.observe(upAction,true,handled,true,upSource,upDevice,0,upEvent,100,upReceived);return w;
    }
    private static void touchControls(){
        check(touch(1,4098,124,144,7,true).valid(4098,500,24));
        check(!touch(1,4098,124,620,7,true).valid(4098,500,24));
        // Exact observed API36-390 dispatch gap; selected destination is not a waiver.
        check(!touch(1,4098,124,776,7,true).valid(4098,400,24));
        check(!touch(1,4098,600,144,7,true).valid(4098,500,24));
        check(!touch(1,4098,124,119,7,true).valid(4098,500,24));
        check(!touch(1,8194,124,144,7,true).valid(4098,500,24));
        check(!touch(1,4098,124,144,8,true).valid(4098,500,24));
        check(!touch(1,4098,124,144,7,false).valid(4098,500,24));
        check(!touch(3,4098,124,144,7,true).valid(4098,500,24));
        PrimaryNavigationReadiness.TouchWitness w=touch(1,4098,124,144,7,true);
        w.observe(0,true,true,true,4098,7,0,200,200,200);check(!w.valid(4098,500,24));
        w=new PrimaryNavigationReadiness.TouchWitness();w.observe(1,true,true,true,4098,7,0,124,100,144);
        check(!w.valid(4098,500,24));
        w=touch(1,4098,124,144,7,true);w.upDownTime=101;check(!w.valid(4098,500,24));
        w=touch(1,4098,124,144,7,true);w.upInside=false;check(!w.valid(4098,500,24));
        w=touch(1,4098,124,144,7,true);w.upFinger=false;check(!w.valid(4098,500,24));
        w=touch(1,4098,124,144,7,true);w.upPointer=2;check(!w.valid(4098,500,24));
    }
    private static void sequenceControls(){
        final class Transport implements PrimaryNavigationSequence.Transport {
            String events="";boolean downOk=true,upOk=true,cancelOk=true,abort=false,failUp=false;
            public boolean down(){events+="D";return downOk;}
            public void waitUntilUp(){events+="W";}
            public boolean up(){events+="U";if(failUp)throw new SecurityException("fixture");return upOk;}
            public boolean cancel(){events+="C";return cancelOk;}
        }
        Transport t=new Transport();PrimaryNavigationSequence seq=new PrimaryNavigationSequence();
        seq.run(t,()->false);check(t.events.equals("DWU")&&seq.returned&&!seq.cleanupAttempted);
        try{seq.run(t,()->false);throw new AssertionError("replay admitted");}catch(IllegalStateException expected){}
        check(t.events.equals("DWU"));
        t=new Transport();t.downOk=false;seq=new PrimaryNavigationSequence();seq.run(t,()->false);
        check(t.events.equals("DC")&&!seq.returned&&seq.cleanupAttempted&&seq.cleanupAccepted);
        t=new Transport();t.upOk=false;t.cancelOk=false;seq=new PrimaryNavigationSequence();seq.run(t,()->false);
        check(t.events.equals("DWUC")&&!seq.returned&&seq.cleanupAttempted&&!seq.cleanupAccepted);
        t=new Transport();t.failUp=true;seq=new PrimaryNavigationSequence();
        try{seq.run(t,()->false);throw new AssertionError("security refusal lost");}catch(SecurityException expected){}
        check(t.events.equals("DWUC")&&seq.cleanupAccepted&&!seq.returned);
        final Transport interrupted=new Transport();seq=new PrimaryNavigationSequence();seq.run(interrupted,()->interrupted.events.equals("DW"));
        check(interrupted.events.equals("DWC")&&seq.cleanupAccepted&&!seq.returned);
        t=new Transport();seq=new PrimaryNavigationSequence();seq.run(t,()->true);check(t.events.isEmpty()&&!seq.attempted);
    }
    static void verify(){
        touchControls();sequenceControls();
        check(PrimaryNavigationReadiness.primary(204)&&PrimaryNavigationReadiness.primary(205)&&!PrimaryNavigationReadiness.primary(203));
        Object root=new Object(),nav=new Object(),item=new Object(),replacement=new Object();
        PrimaryNavigationReadiness gate=new PrimaryNavigationReadiness();
        PrimaryNavigationReadiness.Sample a=sample(root,nav,item,201,214,427,320);
        PrimaryNavigationReadiness.Sample b=sample(root,nav,replacement,201,214,427,320);
        PrimaryNavigationReadiness.Sample shifted=sample(root,nav,replacement,201,215,428,321);
        check(gate.observe(a,96)==null);check(gate.observe(a,96)==null);
        // Same resource/geometry with a different live object is not stable.
        check(gate.observe(b,96)==null&&gate.consecutive()==1);
        check(gate.observe(b,96)==null);check(gate.observe(shifted,96)==null&&gate.consecutive()==1);
        check(gate.observe(shifted,96)==null);check(gate.observe(shifted,96)==shifted);
        check(shifted.same(sample(root,nav,replacement,201,215,428,321)));
        check(!shifted.same(b));check(!shifted.same(sample(new Object(),nav,replacement,201,215,428,321)));
        check(!shifted.same(sample(root,new Object(),replacement,201,215,428,321)));
        check(shifted.contains(321,1272)&&!shifted.contains(428,1272));
        PrimaryNavigationReadiness.Sample clipped=new PrimaryNavigationReadiness.Sample(root,nav,replacement,201,202,215,1192,428,1352,220,1200,423,1344,321,1272);
        check(clipped.valid(96)&&!clipped.same(shifted)&&!clipped.contains(216,1272));
        check(gate.observe(clipped,96)==null&&gate.consecutive()==1);
        check(gate.observe(null,96)==null&&gate.consecutive()==0);
        check(gate.observe(sample(root,nav,item,202,214,427,320),96)==null&&gate.consecutive()==0);
        check(gate.observe(sample(root,nav,item,201,214,300,256),96)==null&&gate.consecutive()==0);
        check(gate.observe(sample(root,nav,item,201,214,427,427),96)==null&&gate.consecutive()==0);
        check(gate.observe(a,96)==null);check(gate.observe(a,96)==null);check(gate.observe(a,96)==a);
    }
    public static void main(String[] args){verify();System.out.println("PRIMARY_NAVIGATION_READINESS_CONTROLS_PASS");}
}
