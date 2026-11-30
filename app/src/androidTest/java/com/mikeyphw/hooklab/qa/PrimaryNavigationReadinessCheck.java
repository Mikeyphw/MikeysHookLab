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
    static void verify(){
        touchControls();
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
