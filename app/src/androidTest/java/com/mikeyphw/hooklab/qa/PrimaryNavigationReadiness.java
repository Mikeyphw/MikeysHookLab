package com.mikeyphw.hooklab.qa;

/** Test-only identity/geometry stability policy; independent of Android timing. */
final class PrimaryNavigationReadiness {
    static final int REQUIRED = 3;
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
                selected>=201&&selected<=203&&target>=201&&target<=203&&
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
