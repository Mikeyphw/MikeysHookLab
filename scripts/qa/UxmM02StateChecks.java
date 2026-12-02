import com.mikeyphw.hooklab.core.TweakSpec;
import com.mikeyphw.hooklab.ui.FrameworkSnapshot;
import com.mikeyphw.hooklab.ui.WorkspaceHookState;
import java.util.*;

/** Production projection exercised directly, not an Android UI or execution receipt. */
public final class UxmM02StateChecks {
    private static void require(boolean ok){if(!ok)throw new AssertionError("workspace projection");}
    public static void main(String[] args){
        var a=new TweakSpec("first.hook","example.target",10,20);
        var b=new TweakSpec("second.hook","example.target",10,20);
        int count=0;
        for(Boolean enabled:new Boolean[]{null,false,true})for(Boolean scoped:new Boolean[]{null,false,true})
        for(Boolean locked:new Boolean[]{null,false,true})for(Long version:new Long[]{null,0L,9L,10L,20L,21L})
        for(boolean pending:new boolean[]{false,true})for(boolean owner:new boolean[]{false,true}){
            Set<String> scope=scoped==null?null:scoped?Set.of(a.packageName):Set.of();
            var snapshot=FrameworkSnapshot.connected("fixture","1",102,scope,Map.of(a.id,new FrameworkSnapshot.Flag(enabled,locked,version),b.id,new FrameworkSnapshot.Flag(false,false,15L)),null);
            var s=WorkspaceHookState.project(a,snapshot,pending,owner);
            require(Objects.equals(enabled,s.enabled)&&Objects.equals(scoped,s.scoped)&&Objects.equals(locked,s.locked)&&Objects.equals(version,s.installedVersion));
            require(s.pending==pending&&s.writable==(enabled!=null&&!pending&&owner));
            require(s.compatibility==(version==null||version<1?WorkspaceHookState.Compatibility.UNKNOWN:version>=10&&version<=20?WorkspaceHookState.Compatibility.COMPATIBLE:WorkspaceHookState.Compatibility.INCOMPATIBLE));
            require(!s.executionVerified()&&Boolean.FALSE.equals(WorkspaceHookState.project(b,snapshot,false,owner).enabled));count++;
        }
        for(var snapshot:List.of(FrameworkSnapshot.loading(),FrameworkSnapshot.disconnected(),FrameworkSnapshot.unavailable(),FrameworkSnapshot.unsupported(101),FrameworkSnapshot.connected(null,null,102,null,Map.of(),null))){
            var state=WorkspaceHookState.project(a,snapshot,true,true);require(state.enabled==null&&state.scoped==null&&state.locked==null&&!state.writable&&state.pending&&!state.executionVerified()&&state.compatibility==WorkspaceHookState.Compatibility.UNKNOWN);count++;
        }
        System.out.println("UXM_M02_STATE_PASS cases="+count);
    }
}
