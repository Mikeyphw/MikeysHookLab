import com.mikeyphw.hooklab.runtime.distribution.DistributionIndex;
import com.mikeyphw.hooklab.runtime.pack.PackStore;
import com.mikeyphw.hooklab.runtime.pack.PackPublication;
import com.mikeyphw.hooklab.runtime.pack.PackSnapshot;
import com.mikeyphw.hooklab.packs.RepositoryPresentation;
import com.mikeyphw.hooklab.runtime.pack.HookPack;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.TreeMap;
import com.mikeyphw.hooklab.packs.distribution.GithubRepository;
import java.nio.charset.StandardCharsets;
import com.mikeyphw.hooklab.ui.CatalogUpdates;
import com.mikeyphw.hooklab.ui.UnifiedCatalog;
import com.mikeyphw.hooklab.core.TweakSpec;
import com.mikeyphw.hooklab.runtime.BuiltinRegistry;

/** Independent verifier of the exact signed release bytes and store transaction fixtures. */
public final class Mod04DistributionChecks {
    private static void check(boolean result){if(!result)throw new AssertionError("distribution check failed");}
    private static byte[] bytes(Path p)throws Exception{return Files.readAllBytes(p);}
    private interface Checked {void run()throws Exception;}
    private static void refused(Checked f)throws Exception {try{f.run();}catch(IllegalArgumentException|java.io.IOException|java.security.GeneralSecurityException expected){return;}throw new AssertionError("expected refusal");}
    private static Map<String,byte[]> payloads(DistributionIndex index,Path root)throws Exception{
        Map<String,byte[]> result=new TreeMap<>();for(DistributionIndex.Entry e:index.entries)result.put(e.sha256,bytes(root.resolve(e.sha256+".hookpack")));return result;
    }
    private static DistributionIndex verify(Path path,byte[] key,String repository,Path inputs)throws Exception{
        DistributionIndex i=DistributionIndex.verify(bytes(path),key,repository);
        for(DistributionIndex.Entry e:i.entries){e.verifyPack(bytes(inputs.resolve(e.sha256+".hookpack")),key);e.verifyQualification(bytes(inputs.resolve(e.qualificationSha256+".json")),repository);}return i;
    }
    private static void network(DistributionIndex first,byte[] key,String repo,Path root,Path inputs)throws Exception{
        byte[] metadata=("[{\"tag_name\":\"hooklab-index-r"+first.revision+"\",\"draft\":false,\"prerelease\":false,\"assets\":[{\"name\":\"hooklab-index.json\",\"size\":"+first.encoded().length+",\"id\":999}]}]").getBytes(StandardCharsets.UTF_8);
        final String token="github_pat_"+"a".repeat(30);final boolean[] cached={false};final int[] calls={0};
        GithubRepository.Transport transport=(uri,accept,credential,etag,max)->{calls[0]++;String path=uri.getPath();if("api.github.com".equals(uri.getHost())){check(token.equals(credential));if(path.endsWith("/releases"))return new GithubRepository.Reply(200,metadata,null,null);if(path.endsWith("/999")){if(cached[0]){check("\"fixture\"".equals(etag));return new GithubRepository.Reply(304,new byte[0],null,null);}return new GithubRepository.Reply(302,new byte[0],"https://release-assets.githubusercontent.com/fixture",null);}for(DistributionIndex.Entry e:first.entries){if(path.endsWith("/"+e.assetId))return new GithubRepository.Reply(200,Files.readAllBytes(inputs.resolve(e.sha256+".hookpack")),null,null);if(path.endsWith("/"+e.qualificationAssetId))return new GithubRepository.Reply(200,Files.readAllBytes(inputs.resolve(e.qualificationSha256+".json")),null,null);}throw new AssertionError("unexpected API path");}check(credential==null&&etag==null);return new GithubRepository.Reply(200,first.encoded(),null,"\"fixture\"");};
        GithubRepository.Cache cache=new GithubRepository.Cache(root);try(GithubRepository api=new GithubRepository(repo,token.toCharArray(),transport)){GithubRepository.Cached online=api.refresh(cache,key,first.issuedAt);check(online.online);check(!cache.read(repo,key).online);check(api.stable(online,online.index.entries.get(0),key,first.issuedAt).length>0);refused(()->api.stable(cache.read(repo,key),first.entries.get(0),key,first.issuedAt));cached[0]=true;check(api.refresh(cache,key,first.issuedAt).online);refused(()->api.refresh(cache,key,first.expiresAt));}check(calls[0]>5);
        for(int status:new int[]{401,403,404,410,429,500})try(GithubRepository api=new GithubRepository(repo,null,(u,a,c,e,m)->{check(c==null);return new GithubRepository.Reply(status,new byte[0],null,null);})){refused(()->api.testAccess(false));}
        try(GithubRepository api=new GithubRepository(repo,token.toCharArray(),(u,a,c,e,m)->u.getPath().endsWith("/releases")?new GithubRepository.Reply(200,metadata,null,null):new GithubRepository.Reply(302,new byte[0],"https://bad.invalid/",null))){refused(()->api.refresh(cache,key,first.issuedAt));}
        try(GithubRepository api=new GithubRepository(repo,null,(u,a,c,e,m)->new GithubRepository.Reply(200,new byte[m+1],null,null))){refused(()->api.testAccess(false));}
        GithubRepository ended=new GithubRepository(repo,null,(u,a,c,e,m)->{throw new AssertionError("closed session network");});ended.close();refused(()->ended.testAccess(false));
    }
    private static void testing(Path root,byte[] key,String repo)throws Exception {
        Map<?,?> routes=DistributionIndex.parse(bytes(root.resolve("routes.json")));
        for(String fault:java.util.List.of("none","job","partition","digest","publisher")) {
            GithubRepository.Transport transport=(u,a,c,e,m)->{check(u.getHost().equals("api.github.com"));String path=u.getPath().substring(("/repos/"+repo).length())+(u.getQuery()==null?"":"?"+u.getQuery());Object f=routes.get(path);check(f instanceof String);byte[] b=Files.readAllBytes(root.resolve((String)f));if(fault.equals("job")&&path.contains("/jobs?"))b=new String(b,StandardCharsets.UTF_8).replace("success","failure").getBytes(StandardCharsets.UTF_8);if(fault.equals("partition")&&path.contains("/jobs?"))b=new String(b,StandardCharsets.UTF_8).replace("visual / Exact visual calibration partition aggregate","visual / unregistered partition").getBytes(StandardCharsets.UTF_8);if(fault.equals("digest")&&path.endsWith("/102/zip"))b[0]^=1;return new GithubRepository.Reply(200,b,null,null);};
            try(GithubRepository api=new GithubRepository(repo,null,transport)){
                if(fault.equals("none")){GithubRepository.TestCandidate c=api.testing(123,key);check(c.packs.keySet().equals(com.mikeyphw.hooklab.runtime.pack.PackPolicy.MODULES)&&c.artifact==102&&c.source.equals("a".repeat(40)));}
                else refused(()->api.testing(123,fault.equals("publisher")?new byte[]{1}:key));
            }
        }
    }
    private static void qualificationProfiles(Path root,String repo)throws Exception{
        String source="a".repeat(40),tree="b".repeat(40);
        for(String name:java.util.List.of("phone","legacy"))
            DistributionIndex.qualification(bytes(root.resolve(name+".json")),repo,source,tree,123,1);
        for(String name:java.util.List.of("missing","unmarked","wide","unknown","null","duplicate"))
            refused(()->DistributionIndex.qualification(bytes(root.resolve(name+".json")),repo,source,tree,123,1));
    }
    private static void relocationCache(String[] args)throws Exception{
        byte[] key=bytes(Path.of(args[2]));Path inputs=Path.of(args[7]);
        DistributionIndex old=verify(Path.of(args[1]),key,args[3],inputs),next=verify(Path.of(args[4]),key,args[5],inputs);
        GithubRepository.Cache cache=new GithubRepository.Cache(Path.of(args[6]));
        GithubRepository.Transport transport=(uri,accept,credential,etag,max)->{
            DistributionIndex index=uri.getPath().contains("/"+DistributionIndex.MODULES+"/")?next:old;
            check(credential==null);
            if(uri.getPath().endsWith("/releases")){
                byte[] listing=("[{\"tag_name\":\"hooklab-index-r"+index.revision+"\",\"draft\":false,\"prerelease\":false,\"assets\":[{\"name\":\"hooklab-index.json\",\"size\":"+index.encoded().length+",\"id\":999}]}]").getBytes(StandardCharsets.UTF_8);
                return new GithubRepository.Reply(200,listing,null,null);
            }
            if(uri.getPath().endsWith("/999"))return new GithubRepository.Reply(200,index.encoded(),null,null);
            for(DistributionIndex.Entry e:index.entries){
                if(uri.getPath().endsWith("/"+e.assetId))return new GithubRepository.Reply(200,Files.readAllBytes(inputs.resolve(e.sha256+".hookpack")),null,null);
                if(uri.getPath().endsWith("/"+e.qualificationAssetId))return new GithubRepository.Reply(200,Files.readAllBytes(inputs.resolve(e.qualificationSha256+".json")),null,null);
            }
            throw new AssertionError("unexpected relocation route");
        };
        try(GithubRepository legacy=new GithubRepository(args[3],null,transport);GithubRepository moved=new GithubRepository(args[5],null,transport)){
            GithubRepository.Cached before=legacy.refresh(cache,key,old.issuedAt);
            GithubRepository.Cached after=moved.refresh(cache,key,next.issuedAt);
            check(moved.stable(after,after.index.entries.get(0),key,next.issuedAt).length>0);
            refused(()->cache.readReviewed(args[3],key));
            check(cache.readReviewed(args[5],key).index.digest.equals(next.digest));
            final int[] commits={0};
            cache.commitReviewed(after.index,key,next.issuedAt,()->commits[0]++);
            refused(()->cache.commitReviewed(before.index,key,next.issuedAt,()->commits[0]++));
            refused(()->cache.commitReviewed(after.index,key,next.expiresAt,()->commits[0]++));
            check(commits[0]==1);
            java.util.List<TweakSpec> specs=new java.util.ArrayList<>();
            for(var hook:BuiltinRegistry.current().hooks())specs.add(new TweakSpec(hook.id,hook.packageName,hook.minVersion,hook.maxVersion));
            var chat=new UnifiedCatalog(specs).module("chatgpt");
            check(CatalogUpdates.state(after.index,next.issuedAt,chat,Map.of("com.openai.chatgpt",2632128L),"1.1.0",null)==UnifiedCatalog.Update.AVAILABLE);
            refused(()->legacy.refresh(cache,key,old.issuedAt));
            refused(()->legacy.stable(before,before.index.entries.get(0),key,old.issuedAt));
        }
    }
    private static void catalogReview(String[] args)throws Exception{
        byte[] key=bytes(Path.of(args[2]));
        DistributionIndex index=DistributionIndex.verify(bytes(Path.of(args[1])),key,args[3]);
        var known=index.entries.get(0);var moved=index.entries.get(1);var future=index.entries.get(2);
        var target=known.targets().get(0);
        check(known.hostReviewed()&&target.packageName.equals("com.openai.chatgpt"));
        check(target.minVersion==2632128L&&target.maxVersion==2632128L);
        try{known.targets().clear();throw new AssertionError("mutable signed targets");}catch(UnsupportedOperationException expected){}
        check(!moved.hostReviewed()&&!future.hostReviewed());
        check(!moved.compatible(Map.of("com.example.unreviewed",2632128L,"com.openai.chatgpt",2632128L)));
        check(!future.compatible(Map.of("com.example.unreviewed",2632128L)));
        check(index.newest(future.module,Map.of("com.example.unreviewed",2632128L),null,null)==null);
        check(index.revoked.contains(known.sha256));
        check(index.newest(known.module,Map.of("com.openai.chatgpt",2632128L),null,null)==null);
        check(!index.fresh(index.expiresAt));
    }
    private static void catalogCache(String[] args)throws Exception{
        byte[] key=bytes(Path.of(args[2]));
        DistributionIndex old=DistributionIndex.verify(bytes(Path.of(args[1])),key,DistributionIndex.OFFICIAL);
        DistributionIndex moved=DistributionIndex.verify(bytes(Path.of(args[3])),key,DistributionIndex.MODULES);
        DistributionIndex successor=DistributionIndex.verify(bytes(Path.of(args[4])),key,DistributionIndex.MODULES);
        Path root=Path.of(args[5]);GithubRepository.Cache cache=new GithubRepository.Cache(root);
        // Actual refresh uses the production transport and verifies RSA and
        // revision; fixture transport carries no credentials or pack assets.
        for(DistributionIndex value:java.util.List.of(old,moved,successor)){
            GithubRepository.Transport transport=(uri,accept,credential,etag,max)->{
                check(credential==null);
                if(uri.getPath().endsWith("/releases")){
                    String json="[{\"tag_name\":\"hooklab-index-r"+value.revision+"\",\"draft\":false,\"prerelease\":false,\"assets\":[{\"name\":\"hooklab-index.json\",\"size\":"+value.encoded().length+",\"id\":999}]}]";
                    return new GithubRepository.Reply(200,json.getBytes(StandardCharsets.UTF_8),null,null);
                }
                return new GithubRepository.Reply(200,value.encoded(),null,null);
            };
            try(GithubRepository api=new GithubRepository(value.repository,null,transport)){
                check(api.refresh(cache,key,1000).index.digest.equals(value.digest));
            }
            if(value==moved){
                refused(()->cache.readReviewed(old.repository,key));
                final int[] actions={0};
                cache.commitReviewed(moved,key,1000,()->actions[0]++);
                refused(()->cache.commitReviewed(old,key,1000,()->actions[0]++));
                check(actions[0]==1);
            }
        }
        final int[] actions={0};
        refused(()->cache.commitReviewed(moved,key,1000,()->actions[0]++));
        refused(()->cache.commitReviewed(successor,key,2000,()->actions[0]++));
        check(actions[0]==0&&cache.readReviewed(moved.repository,key).index.revoked.contains(moved.entries.get(0).sha256));
        java.util.List<TweakSpec> specs=new java.util.ArrayList<>();
        for(var hook:BuiltinRegistry.current().hooks())specs.add(new TweakSpec(hook.id,hook.packageName,hook.minVersion,hook.maxVersion));
        var chat=new UnifiedCatalog(specs).module("chatgpt");var versions=Map.of("com.openai.chatgpt",2632128L);
        check(CatalogUpdates.state(moved,1000,chat,versions,"1.1.0",null)==UnifiedCatalog.Update.AVAILABLE);
        check(CatalogUpdates.state(successor,1000,chat,versions,"1.1.0",null)==UnifiedCatalog.Update.NONE);
    }
    public static void main(String[] args)throws Exception{
        if("catalog-cache".equals(args[0])){catalogCache(args);return;}
        if("catalog-review".equals(args[0])){catalogReview(args);return;}
        if("relocation-cache".equals(args[0])){relocationCache(args);return;}
        if("transition".equals(args[0])){byte[] key=bytes(Path.of(args[2]));DistributionIndex next=DistributionIndex.verify(bytes(Path.of(args[1])),key,args[3]);next.successor(DistributionIndex.verify(bytes(Path.of(args[4])),key,args[5]));return;}
        if("profiles".equals(args[0])){qualificationProfiles(Path.of(args[1]),args[2]);return;}
        if("testing".equals(args[0])){testing(Path.of(args[1]),bytes(Path.of(args[2])),args[3]);return;}
        byte[] key=bytes(Path.of(args[2]));Path inputs=Path.of(args[4]);DistributionIndex first=verify(Path.of(args[1]),key,args[3],inputs);
        if("verify".equals(args[0])){if(args.length>5)first.successor(DistributionIndex.verify(bytes(Path.of(args[5])),key,args.length>6?args[6]:args[3]));System.out.println("MOD04_EXACT_DISTRIBUTION_VERIFIED_NOT_RELEASED");return;}
        check("fixture".equals(args[0]));DistributionIndex next=verify(Path.of(args[5]),key,args[3],inputs);next.successor(first);refused(()->first.successor(next));
        check(first.fresh(first.issuedAt));check(!first.fresh(first.expiresAt));check(!first.fresh(first.issuedAt-1));
        for(int n=6;n<9;n++){DistributionIndex bad=verify(Path.of(args[n]),key,args[3],inputs);refused(()->bad.successor(next));}
        Map<String,Long> targets=Map.of("com.openai.chatgpt",2632128L,"com.machiav3lli.fdroid",1304L,"com.looker.droidify",780L);
        check(first.newest("chatgpt",targets,null,null)!=null);check(first.newest("chatgpt",Map.of(),null,null)==null);check(first.newest("chatgpt",targets,"1.2.0",null)==null);check(next.newest("chatgpt",targets,"1.2.0","1.2.0")==null);
        java.util.List<TweakSpec> specs=new java.util.ArrayList<>();
        for(var hook:BuiltinRegistry.current().hooks())specs.add(new TweakSpec(hook.id,hook.packageName,hook.minVersion,hook.maxVersion));
        UnifiedCatalog catalog=new UnifiedCatalog(specs);var chat=catalog.module("chatgpt");
        check(CatalogUpdates.state(first,first.issuedAt,chat,targets,"1.1.0",null)==UnifiedCatalog.Update.AVAILABLE);
        check(CatalogUpdates.state(first,first.issuedAt,chat,targets,"1.2.0",null)==UnifiedCatalog.Update.NONE);
        check(CatalogUpdates.state(first,first.expiresAt,chat,targets,"1.1.0",null)==UnifiedCatalog.Update.UNKNOWN);
        check(CatalogUpdates.state(first,first.issuedAt,chat,Map.of(),"1.1.0",null)==UnifiedCatalog.Update.UNKNOWN);
        check(CatalogUpdates.state(first,first.issuedAt,chat,targets,null,null)==UnifiedCatalog.Update.UNKNOWN);
        check(CatalogUpdates.state(next,next.issuedAt,chat,targets,"1.2.0","1.2.0")==UnifiedCatalog.Update.NONE);
        byte[] changed=first.encoded();changed[changed.length/2]^=1;refused(()->DistributionIndex.verify(changed,key,args[3]));
        PackStore store=new PackStore(Path.of(args[9]));store.trust(key,HookPack.signerFingerprint(key),"personal");String initial=store.state().reviewDigest();Map<String,byte[]> original=payloads(first,inputs);store.installBatch(original,initial);check(store.catalog().current.size()==2);refused(()->store.installBatch(original,initial));
        String reviewed=store.state().reviewDigest();store.pin("chatgpt",true,reviewed);Map<String,byte[]> newer=new TreeMap<>();for(DistributionIndex.Entry e:next.entries)if(e.module.equals("chatgpt")&&e.version.equals("1.2.1"))newer.put(e.sha256,bytes(inputs.resolve(e.sha256+".hookpack")));
        refused(()->store.installBatch(newer,store.state().reviewDigest()));store.pin("chatgpt",false,store.state().reviewDigest());String before=store.state().reviewDigest();Map<String,byte[]> invalid=new TreeMap<>(newer);invalid.put("f".repeat(64),new byte[]{1,2,3});refused(()->store.installBatch(invalid,before));check(before.equals(store.state().reviewDigest()));
        store.installBatch(newer,before);check(store.catalog().current.get("chatgpt").version.equals("1.2.1"));store.rollback("chatgpt");check(store.catalog().current.get("chatgpt").version.equals("1.2.0"));check(store.state().modes().values().stream().noneMatch("pack"::equals));
        check(RepositoryPresentation.matches("ChatGPT Chat tools","  cHaTgPt ",false,false));
        check(RepositoryPresentation.matches("ChatGPT Chat tools","TOOLS",true,true));
        check(!RepositoryPresentation.matches("ObtainX","chatgpt",false,true));
        check(!RepositoryPresentation.matches("ChatGPT","",true,false));
        String stale=store.state().reviewDigest();store.pin("chatgpt",true,stale);String pinned=store.state().reviewDigest();
        refused(()->store.rollbackReviewed("chatgpt",stale));refused(()->store.removeReviewed("chatgpt",stale));
        String hook="chatgpt.codeblock.copy.probe";refused(()->store.selectReviewed(hook,true,stale));refused(()->store.disableReviewed(hook,stale));
        refused(()->store.revokeReviewed(HookPack.signerFingerprint(key),stale));
        PackPublication.Remote untouched=new PackPublication.Remote(){
            public Map<String,?> state(){throw new AssertionError("stale review remote read");}
            public java.util.Set<String> scope(){throw new AssertionError("stale review remote scope");}
            public void write(String name,byte[] data){throw new AssertionError("stale review remote write");}
            public byte[] read(String name){throw new AssertionError("stale review remote read");}
            public void commit(PackSnapshot snapshot){throw new AssertionError("stale review remote commit");}
            public void safeMode(){throw new AssertionError("stale review remote stop");}
        };
        refused(()->PackPublication.publishReviewed(store,untouched,stale));check(pinned.equals(store.state().reviewDigest()));
        store.pin("chatgpt",false,pinned);String current=store.state().reviewDigest();
        check(current.equals(stale));store.rollbackReviewed("chatgpt",current);check(store.catalog().current.get("chatgpt").version.equals("1.2.1"));
        String changedReview=store.state().reviewDigest();refused(()->store.rollbackReviewed("chatgpt",current));
        store.rollbackReviewed("chatgpt",changedReview);check(store.state().reviewDigest().equals(current));
        refused(()->store.selectReviewed(hook,false,current));check(store.state().reviewDigest().equals(current));
        network(first,key,args[3],Path.of(args[9]).resolve("cache"),inputs);
        System.out.println("MOD04_DISTRIBUTION_FIXTURE_PASS");
    }
}
