/* Local Java-language regression fixture, not Android or Espresso behavior.
 * test_uxm_m01_cases inserts the unmodified production instrumentation method.
 * The deliberately minimal signature doubles cannot supply Android acceptance.
 */
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

final class UxmJourneyScopeFixture {
    /* EXACT_EXECUTE_METHOD */
    static class org { static class json { static class JSONException extends Exception {} } }
    static class android { static class os { static class SystemClock {
        static long elapsedRealtime(){throw new UnsupportedOperationException();}
        static void sleep(long value){throw new UnsupportedOperationException();}
    } } }
    static class androidx { static class test { static class espresso { static class Espresso {
        static void closeSoftKeyboard(){throw new UnsupportedOperationException();}
    } } } }
    static class JSONObject {
        String getString(String key)throws org.json.JSONException{throw new UnsupportedOperationException();}
        boolean getBoolean(String key)throws org.json.JSONException{throw new UnsupportedOperationException();}
        String optString(String key){throw new UnsupportedOperationException();}
        boolean optBoolean(String key){throw new UnsupportedOperationException();}
        int optInt(String key){throw new UnsupportedOperationException();}
        boolean has(String key){throw new UnsupportedOperationException();}
        int length(){throw new UnsupportedOperationException();}
    }
    static class ActivityScenario<T>{void recreate(){} void onActivity(Consumer<T> callback){}}
    static class MainActivity { Window getWindow(){throw new UnsupportedOperationException();} }
    static class Window { View getDecorView(){throw new UnsupportedOperationException();} }
    static class Rect {}
    static class View {
        Object getTag(int key){throw new UnsupportedOperationException();}
        boolean isEnabled(){throw new UnsupportedOperationException();}
        boolean isShown(){throw new UnsupportedOperationException();}
        boolean isFocused(){throw new UnsupportedOperationException();}
        boolean getGlobalVisibleRect(Rect rect){throw new UnsupportedOperationException();}
    }
    static class CompoundButton extends View {boolean isChecked(){throw new UnsupportedOperationException();}}
    static class R { static class id { static final int hooklab_uxm_action=1; } }
    static class InstrumentationRegistry { static Instrumentation getInstrumentation(){throw new UnsupportedOperationException();} }
    static class Instrumentation { void waitForIdleSync(){} }
    interface Assertion { void check(View view, RuntimeException failure); }
    static class Interaction {void check(Assertion action){} void perform(Object... actions){}}
    static Object tagged(String id){throw new UnsupportedOperationException();}
    static Interaction onView(Object selector){throw new UnsupportedOperationException();}
    static Object click(){throw new UnsupportedOperationException();}
    static Object replaceText(String value){throw new UnsupportedOperationException();}
    static Object isDisplayed(){throw new UnsupportedOperationException();}
    static Assertion matches(Object matcher){throw new UnsupportedOperationException();}
    static void validateStep(JSONObject step)throws Exception{}
    static void pressBack(){}
    static void matching(View root,String id,List<View> rows){}
    static String viewText(View view){throw new UnsupportedOperationException();}
    static boolean selected(View view){throw new UnsupportedOperationException();}
    static void assertTrue(boolean value){}
    static void assertTrue(String message,boolean value){}
    static void assertEquals(Object expected,Object actual){}
    static void assertEquals(String message,Object expected,Object actual){}
}
