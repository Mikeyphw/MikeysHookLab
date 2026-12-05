package com.mikeyphw.hooklab.qa;

/** Test-only identity/geometry stability policy; independent of Android timing. */
final class PrimaryNavigationReadiness {
    static final int REQUIRED = 3;
    static boolean primary(int id){return id==201||id==202||id==204||id==205;}
    static final class Sample {
        final Object root, nav, item;
        final int selected, target, left, top, right, bottom, safeLeft, safeTop, safeRight, safeBottom, x, y;
        Sample(Object root, Object nav, Object item, int selected, int target,
                int left, int top, int right, int bottom, int safeLeft, int safeTop, int safeRight, int safeBottom, int x, int y) {
            this.root=root;this.nav=nav;this.item=item;this.selected=selected;this.target=target;
            this.left=left;this.top=top;this.right=right;this.bottom=bottom;
            this.safeLeft=safeLeft;this.safeTop=safeTop;this.safeRight=safeRight;this.safeBottom=safeBottom;this.x=x;this.y=y;
        }
        boolean valid(int minimum) {
            return root!=null&&nav!=null&&item!=null&&selected!=target&&
                primary(selected)&&primary(target)&&
                minimum>0&&right-left>=minimum&&bottom-top>=minimum&&
                safeLeft>=left&&safeTop>=top&&safeRight<=right&&safeBottom<=bottom&&contains(x,y);
        }
        boolean contains(float px,float py) {
            return px>=safeLeft&&px<safeRight&&py>=safeTop&&py<safeBottom;
        }
        boolean same(Sample other) {
            return other!=null&&root==other.root&&nav==other.nav&&item==other.item&&
                selected==other.selected&&target==other.target&&left==other.left&&top==other.top&&
                right==other.right&&bottom==other.bottom&&safeLeft==other.safeLeft&&safeTop==other.safeTop&&
                safeRight==other.safeRight&&safeBottom==other.safeBottom&&x==other.x&&y==other.y;
        }
    }
    /** Actual dispatched events, not fabricated injector return values. Android
     * action constants DOWN=0, UP=1 and CANCEL=3 are stable platform values. */
    static final class TouchWitness {
        int down,up,cancel,other,downSource=-1,upSource=-1,downDevice=-1,upDevice=-1,downPointer=-1,upPointer=-1;
        long downTime=-1,upDownTime=-1,downEvent=-1,upEvent=-1,downDispatch=-1,upDispatch=-1;
        boolean downInside,upInside,downHandled,upHandled,downFinger,upFinger,orderValid=true;
        private static int count(int n){return Math.min(100,n+1);}
        void observe(int action,boolean inside,boolean handled,boolean finger,int source,int device,int pointer,long event,long gesture,long received){
            if(action==0){
                if(down!=0||up!=0||cancel!=0||other!=0)orderValid=false;
                down=count(down);downInside=inside;downHandled=handled;downFinger=finger;
                downSource=source;downDevice=device;downPointer=pointer;downEvent=event;downTime=gesture;downDispatch=received;
            }else if(action==1){
                if(down!=1||up!=0||cancel!=0||other!=0)orderValid=false;
                up=count(up);upInside=inside;upHandled=handled;upFinger=finger;
                upSource=source;upDevice=device;upPointer=pointer;upEvent=event;upDownTime=gesture;upDispatch=received;
            }else if(action==3){cancel=count(cancel);orderValid=false;}
            else{other=count(other);orderValid=false;}
        }
        long eventDuration(){return downEvent>=0&&upEvent>=downEvent?upEvent-downEvent:-1;}
        long dispatchDuration(){return downDispatch>=0&&upDispatch>=downDispatch?upDispatch-downDispatch:-1;}
        boolean valid(int touchscreen,int longPressTimeout,int scheduledDuration){
            return orderValid&&down==1&&up==1&&cancel==0&&other==0&&downInside&&upInside&&downHandled&&upHandled&&downFinger&&upFinger&&
                downSource==touchscreen&&upSource==touchscreen&&downDevice==upDevice&&downPointer>=0&&downPointer==upPointer&&
                downTime>=0&&downEvent==downTime&&upDownTime==downTime&&scheduledDuration>0&&eventDuration()==scheduledDuration&&
                eventDuration()<longPressTimeout&&dispatchDuration()>=0&&dispatchDuration()<longPressTimeout;
        }
    }
    private Sample previous;
    private int consecutive;
    Sample observe(Sample sample,int minimum) {
        if(sample==null||!sample.valid(minimum)){previous=null;consecutive=0;return null;}
        consecutive=sample.same(previous)?Math.min(REQUIRED,consecutive+1):1;
        previous=sample;
        return consecutive==REQUIRED?sample:null;
    }
    int consecutive(){return consecutive;}
}
