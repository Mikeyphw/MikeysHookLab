import com.mikeyphw.hooklab.runtime.pack.*;
import com.mikeyphw.hooklab.runtime.distribution.DistributionIndex;
import com.mikeyphw.hooklab.packs.distribution.GithubRepository;
import com.mikeyphw.hooklab.ui.*;
import com.mikeyphw.hooklab.core.*;
import com.mikeyphw.hooklab.runtime.BuiltinRegistry;
import java.nio.file.*;
import java.util.*;
public final class UxmCatalogUpdateChecks {
    static void check(boolean ok){if(!ok)throw new AssertionError();}
    public static void main(String[] args)throws Exception{
        Path f=Path.of(args[0]), root=Path.of(args[1]);
        byte[] key=Files.readAllBytes(f.resolve("publisher.der")),old=Files.readAllBytes(f.resolve("installed.hookpack")),next=Files.readAllBytes(f.resolve("candidate.hookpack")),encoded=Files.readAllBytes(f.resolve("index.json"));
        DistributionIndex index=DistributionIndex.verify(encoded,key,DistributionIndex.OFFICIAL);
        check(index.fresh(1800000000L));check(index.entries.size()==1);check(index.entries.get(0).verifyPack(next,key).version.equals("1.2.0"));
        PackStore store=new PackStore(root.resolve("hookpacks"));store.trust(key,HookPack.signerFingerprint(key),"personal");store.installBatch(Map.of(HookPack.digest(old),old),store.state().reviewDigest());
        check(store.catalog().current.get("chatgpt").version.equals("1.1.0"));
        Path cache=root.resolve("repository-cache");Files.createDirectories(cache);String filename=HookPack.digest((DistributionIndex.OFFICIAL+"\n"+HookPack.signerFingerprint(key)).getBytes(java.nio.charset.StandardCharsets.US_ASCII))+".index";
        try(var output=Files.newOutputStream(cache.resolve(filename),StandardOpenOption.CREATE_NEW)){output.write("1\n\n".getBytes(java.nio.charset.StandardCharsets.US_ASCII));output.write(encoded);}
        GithubRepository.Cached cached=new GithubRepository.Cache(cache).read(DistributionIndex.OFFICIAL,key);
        check(cached!=null&&!cached.online&&cached.index.fresh(1800000000L));
        List<TweakSpec> specs=new ArrayList<>();Map<String,Long> versions=new HashMap<>();
        for(var descriptor:BuiltinRegistry.current().hooks()){specs.add(new TweakSpec(descriptor.id,descriptor.packageName,descriptor.minVersion,descriptor.maxVersion));versions.put(descriptor.packageName,descriptor.minVersion);}
        UnifiedCatalog catalog=new UnifiedCatalog(specs);
        String before=store.state().reviewDigest();var updates=CatalogUpdates.project(catalog,store.catalog(),cached.index,1800000000L,versions);
        check(updates.get("chatgpt")==UnifiedCatalog.Update.AVAILABLE);check(updates.values().stream().filter(x->x==UnifiedCatalog.Update.AVAILABLE).count()==1);
        check(CatalogUpdates.project(catalog,store.catalog(),cached.index,1800004000L,versions).get("chatgpt")==UnifiedCatalog.Update.UNKNOWN);
        check(before.equals(store.state().reviewDigest()));check(store.state().modes().values().stream().noneMatch("pack"::equals));
        byte[] tampered=encoded.clone();tampered[tampered.length/2]^=1;boolean refused=false;try{DistributionIndex.verify(tampered,key,DistributionIndex.OFFICIAL);}catch(IllegalArgumentException|java.security.GeneralSecurityException e){refused=true;}check(refused);
        System.out.println("UXM_SIGNED_CATALOG_FIXTURE_PASS NOT_ACTIVATED NOT_QUALIFIED");
    }
}
