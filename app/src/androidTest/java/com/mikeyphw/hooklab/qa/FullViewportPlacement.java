package com.mikeyphw.hooklab.qa;

/** Pure integer geometry for the instrumentation-only full-window renderer. */
final class FullViewportPlacement {
    private FullViewportPlacement() {}
    static int[] bounds(int[] screen,int[] insets,int width,int height){
        if(screen.length!=2||insets.length!=4||width<=0||height<=0||screen[0]<=0||screen[1]<=0)throw new IllegalArgumentException("Invalid viewport geometry");
        for(int value:insets)if(value<0)throw new IllegalArgumentException("Negative inset");
        int right=screen[0]-insets[2],bottom=screen[1]-insets[3];
        if((long)right-insets[0]!=width||(long)bottom-insets[1]!=height)throw new IllegalArgumentException("Viewport size mismatch");
        return new int[]{insets[0],insets[1],right,bottom};
    }
    static int[] margins(int[] bounds,int[] origin,int[] padding,int width,int height){
        if(bounds.length!=4||origin.length!=2||padding.length!=4||width<=0||height<=0)throw new IllegalArgumentException("Invalid decor geometry");
        for(int value:padding)if(value<0)throw new IllegalArgumentException("Negative padding");
        long left=(long)origin[0]+padding[0],top=(long)origin[1]+padding[1],right=(long)origin[0]+width-padding[2],bottom=(long)origin[1]+height-padding[3];
        if(bounds[0]<left||bounds[1]<top||bounds[2]>right||bounds[3]>bottom||bounds[2]<=bounds[0]||bounds[3]<=bounds[1])throw new IllegalArgumentException("Measured viewport outside decor content");
        return new int[]{Math.toIntExact(bounds[0]-left),Math.toIntExact(bounds[1]-top)};
    }
}
