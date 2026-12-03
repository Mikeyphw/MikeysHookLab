package com.mikeyphw.hooklab.ui;
import org.junit.Test;
import static org.junit.Assert.*;
public final class Ui08QualityPolicyTest {
    @Test public void touchTargetsAreAtLeast48Dp(){
        assertTrue(Ui08QualityPolicy.isTouchTargetLargeEnough(48,48));
        assertFalse(Ui08QualityPolicy.isTouchTargetLargeEnough(47,48));
        assertFalse(Ui08QualityPolicy.isTouchTargetLargeEnough(48,47));
    }
    @Test public void layoutBoundsRemainValidAtRequiredBreakpoints(){
        // The successor design reserves a 230 dp labelled rail at 760 dp.
        // Keep independent numeric expectations, rather than deriving them from
        // the policy under test. The content cap starts at 1130 dp.
        int[][] cases={{320,320},{360,360},{600,600},{759,759},
                {760,530},{761,531},{839,609},{840,610},{1024,794},
                {1129,899},{1130,900},{1131,900},{1920,900}};
        for(int[] entry:cases){
            int dp=entry[0],content=Ui08QualityPolicy.contentWidth(dp);
            assertTrue(content>0);
            assertTrue(content<=dp-(dp>=760?230:0));
            assertEquals("Content width at "+dp+" dp",entry[1],content);
        }
        assertTrue(UiLayoutPolicy.useRail(760));
        assertFalse(UiLayoutPolicy.useRail(759));
    }
    @Test public void actualBundledDayAndNightTextContrastsExceed45(){
        assertTrue(Ui08QualityPolicy.readableNormalText(0x182321,0xf4f6f3));
        assertTrue(Ui08QualityPolicy.readableNormalText(0x546660,0xf4f6f3));
        assertTrue(Ui08QualityPolicy.readableNormalText(0xeef3ef,0x0d1214));
        assertTrue(Ui08QualityPolicy.readableNormalText(0xa5b2af,0x0d1214));
    }
    @Test public void whiteOnWhiteIsNotClaimedAccessible(){
        assertFalse(Ui08QualityPolicy.readableNormalText(0xffffff,0xffffff));
        assertEquals(1.0,Ui08QualityPolicy.contrast(0,0),0.00001);
    }
    @Test public void knownWhiteBlackContrastIs21(){
        assertEquals(21.0,Ui08QualityPolicy.contrast(0xffffff,0x000000),0.00001);
    }
}
