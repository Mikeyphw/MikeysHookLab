package com.mikeyphw.hooklab.root;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.List;
import java.nio.charset.StandardCharsets;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/** Exact root-manager helper export, shared by production SAF and JVM fixtures. */
final class RootWatchdogArchive {
    static final List<String> MEMBERS=List.of("module.prop","customize.sh","lease.sh","service.sh","uninstall.sh","skip_mount");
    // Root-manager metadata is part of the export contract, not executable assets.
    static final String MODULE_PROP="id=hooklab-root01\nname=HookLab Location Lease Watchdog\nversion=1.0.1\nversionCode=2\nauthor=Mikeyphw\ndescription=Opt-in bounded Location recovery for HookLab. Does not enable Location at boot. End any active lease before disabling or uninstalling.\n";
    @FunctionalInterface interface AssetReader {InputStream open(String member)throws IOException;}
    private RootWatchdogArchive(){}
    static void write(OutputStream output,AssetReader assets)throws IOException{
        try(ZipOutputStream zip=new ZipOutputStream(output)){
            for(String member:MEMBERS){
                ZipEntry entry=new ZipEntry(member);entry.setTime(315532800000L);zip.putNextEntry(entry);
                if(member.equals("module.prop"))zip.write(MODULE_PROP.getBytes(StandardCharsets.UTF_8));
                else if(!member.equals("skip_mount"))try(InputStream source=assets.open(member)){
                    byte[] buffer=new byte[4096];int n,total=0;
                    while((n=source.read(buffer))!=-1){total+=n;if(total>65536)throw new IOException("Root helper asset exceeds limit");zip.write(buffer,0,n);}
                }
                zip.closeEntry();
            }
        }
    }
}
