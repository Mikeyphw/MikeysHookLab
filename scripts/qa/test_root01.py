"""Exercise the shipped lease shell with isolated fake Android commands; never touch real Location."""
import fcntl
import os
import pathlib
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'app/src/main/assets/root01'
JAVA = ROOT / 'app/src/main/java/com/mikeyphw/hooklab/root'
BOOT_A = 'aabbccdd-1234-5678-9012-aabbccddeeff'
BOOT_B = '00112233-1234-5678-9012-aabbccddeeff'


class RootLeaseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='hooklab-root01-')
        self.addCleanup(self.tmp.cleanup)
        self.p = pathlib.Path(self.tmp.name)
        self.adb = self.p / 'adb'
        self.module = self.adb / 'modules/hooklab-root01'
        self.module.mkdir(parents=True)
        self.state = self.adb / 'hooklab-root01'
        self.runtime = self.p / 'volatile'
        self.boot = self.p / 'boot'
        self.uptime = self.p / 'uptime'
        self.loc = self.p / 'loc'
        self.user = self.p / 'user'
        self.trace = self.p / 'trace'
        self.boot.write_text(BOOT_A + '\n')
        self.clock(100)
        self.loc.write_text('false')
        self.user.write_text('0')
        self.trace.touch()
        self.toy = self.p / 'toybox'
        self.cmd = self.p / 'cmd'
        self.am = self.p / 'am'
        import shlex
        sh=shutil.which('sh')
        self.assertIsNotNone(sh)
        self.sh=sh
        # Use the host's native tools and shell builtins. No absolute Linux-only
        # paths in this fixture: it also runs under the native Termux test lane.
        tools={name:shutil.which(name) for name in ('stat','sleep','flock','timeout','mkdir','mktemp','chmod','mv','rm','cat')}
        self.assertTrue(all(tools.values()),tools)
        def q(value): return shlex.quote(str(value))
        stat=q(tools['stat']); sleep=q(tools['sleep']); cat=q(tools['cat']); base=q(self.p)
        cases='\n'.join(f'    {name}) exec {q(path)} "$@";;' for name,path in tools.items() if name not in ('stat','sleep'))
        self.toy.write_text(f'''#!{sh}
p={base}
op=$1; shift
case "$op" in
    id) printf '0\\n';;
    stat) shift 2; printf '0:%s\\n' "$({stat} -c %a "$1")";;
    sync) printf 'sync\\n' >> "$p/trace";
        if [ -f "$p/disable_on_pending" ] && [ -f "$p/adb/hooklab-root01/journal" ]; then
            read -r _ _ phase < "$p/adb/hooklab-root01/journal"
            if [ "$phase" = PENDING ]; then : > "$p/adb/modules/hooklab-root01/disable"; fi
        fi
        if [ -f "$p/manual_off_on_owned" ] && [ -f "$p/adb/hooklab-root01/journal" ]; then
            read -r _ _ phase < "$p/adb/hooklab-root01/journal"
            if [ "$phase" = OWNED ]; then printf 'false' > "$p/loc"; fi
        fi
        [ ! -e "$p/fail_sync" ];;
    sleep) exec {sleep} 0.15;;
{cases}
    *) exit 2;;
esac
''')
        self.cmd.write_text(f'''#!{sh}
p={base}
case "$*" in
    'location is-location-enabled --user 0') [ ! -e "$p/fail_read" ] || exit 1; if [ -e "$p/advance_read" ]; then printf '131.00 0.00\\n' > "$p/uptime"; fi; {cat} "$p/loc";;
    'location set-location-enabled true --user 0'|'location set-location-enabled false --user 0')
        if [ "$3" = true ]; then
            [ -f "$p/adb/hooklab-root01/journal" ] || exit 3
            case "$({cat} "$p/trace")" in *sync*) ;; *) exit 4;; esac
            [ ! -e "$p/fail_on" ] || exit 1
        else [ ! -e "$p/fail_off" ] || exit 1; fi
        printf '%s' "$3" > "$p/loc.tmp" && {q(tools['mv'])} "$p/loc.tmp" "$p/loc" || exit 1
        printf 'set %s\\n' "$3" >> "$p/trace"
        if [ "$3" = true ] && [ -e "$p/slow_on" ]; then exec {sleep} 20; fi;;
    *) exit 2;;
esac
''')
        self.am.write_text(f'''#!{sh}
[ "$*" = 'get-current-user' ] || exit 2
exec {cat} {q(self.user)}
''')
        for tool in (self.toy, self.cmd, self.am):
            tool.chmod(0o700)
        s = (ASSETS / 'lease.sh').read_text()
        for old, new in [('/data/adb', str(self.adb)), ('/dev/hooklab-root01', str(self.runtime)),
                         ('/proc/sys/kernel/random/boot_id', str(self.boot)), ('/proc/uptime', str(self.uptime)),
                         ('/system/bin/cmd', str(self.cmd)), ('/system/bin/am', str(self.am)),
                         ('/system/bin/toybox', str(self.toy)), ('PATH=/system/bin', 'PATH='+os.environ.get('PATH',''))]:
            self.assertIn(old, s)
            s = s.replace(old, new)
        self.script = self.module / 'lease.sh'
        self.script.write_text(s)
        self.watch = None
        self.addCleanup(self.stop_watch)

    def clock(self, value):
        tmp = self.uptime.with_suffix('.tmp')
        tmp.write_text(f'{value}.00 0.00\n')
        tmp.replace(self.uptime)

    def wait(self, condition, msg):
        stop = time.monotonic() + 12
        while time.monotonic() < stop:
            if condition():
                return
            time.sleep(.04)
        self.fail(msg)

    def run_op(self, *args):
        stop = time.monotonic() + 12
        while time.monotonic() < stop:
            result = subprocess.run([self.sh, str(self.script), *args], capture_output=True, text=True, timeout=12, check=False)
            code = result.stdout.strip()
            self.assertTrue(code, result.stderr)
            if code != 'BUSY':
                return code
            time.sleep(.04)
        self.fail('lock did not become available')

    def start_watch(self):
        self.watch = subprocess.Popen([self.sh, str(self.script), 'watch'], stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL, start_new_session=True)
        self.wait(lambda: (self.runtime/'heartbeat').exists() and str(self.watch.pid) in (self.runtime/'heartbeat').read_text(), 'watchdog did not become ready')
        self.assertIsNone(self.watch.poll())

    def stop_watch(self):
        if self.watch is not None:
            if self.watch.poll() is None:
                os.killpg(self.watch.pid, signal.SIGKILL)
            self.watch.wait(timeout=5)
            self.watch = None

    def pause_watch_between_ticks(self):
        # Hold the kernel lock while suspending the live watchdog; its heartbeat
        # and second lock remain, but it cannot process the transition.
        with (self.runtime/'lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            os.killpg(self.watch.pid, signal.SIGSTOP)
            fcntl.flock(lock, fcntl.LOCK_UN)

    def begin(self):
        self.start_watch()
        self.assertEqual(self.run_op('acquire', '30'), 'LEASE_ACTIVE')
        self.assertEqual(self.loc.read_text(), 'true')
        self.assertTrue((self.state/'journal').exists())

    def wait_off(self):
        self.wait(lambda: self.loc.read_text() == 'false' and not (self.state/'journal').exists(), 'restoration did not complete')

    def test_inherited_setgid_removed_from_new_state(self):
        # Native carrier worktrees can inherit setgid from the shared parent.
        self.adb.chmod(0o2750)
        self.p.chmod(0o2700)
        self.start_watch()
        self.assertEqual(self.state.stat().st_mode & 0o7777, 0o700)
        self.assertEqual(self.runtime.stat().st_mode & 0o7777, 0o700)
        self.assertEqual(self.run_op('acquire', '30'), 'LEASE_ACTIVE')
        self.assertEqual(self.run_op('release'), 'RESTORED')

    def test_unavailable_watchdog_and_bad_requests(self):
        self.assertEqual(self.run_op('acquire', '30'), 'WATCHDOG_UNAVAILABLE')
        self.assertEqual(self.run_op('acquire', '31'), 'INVALID_REQUEST')
        self.assertEqual(self.run_op('status', 'extra'), 'INVALID_REQUEST')
        self.assertEqual(self.run_op('shell'), 'INVALID_REQUEST')
        self.assertEqual(self.loc.read_text(), 'false')
        self.assertEqual(self.trace.read_text(), '')

    def test_expiry_release_and_cooldown(self):
        self.begin()
        self.assertEqual(self.run_op('status'), 'LEASE_ACTIVE')
        self.clock(131)
        self.wait_off()
        self.assertEqual(self.run_op('status'), 'RESTORED')
        self.assertEqual(self.run_op('acquire', '30'), 'COOLDOWN')
        self.clock(1001)
        self.wait(lambda: (self.runtime/'heartbeat').read_text().endswith('1001\n'), 'fresh heartbeat missing')
        self.assertEqual(self.run_op('acquire', '60'), 'LEASE_ACTIVE')
        self.assertEqual(self.run_op('release'), 'RESTORED')
        self.assertEqual(self.run_op('release'), 'IDLE')
        self.assertEqual(self.trace.read_text().splitlines().count('set true'), 2)
        self.assertEqual(self.trace.read_text().splitlines().count('set false'), 2)

    def test_manual_on_preserved_and_observed_off_relinquished(self):
        self.start_watch()
        self.loc.write_text('true')
        self.assertEqual(self.run_op('acquire', '30'), 'MANUAL_ON')
        self.assertEqual(self.run_op('release'), 'IDLE')
        self.assertEqual(self.loc.read_text(), 'true')
        self.loc.write_text('false')
        self.assertEqual(self.run_op('acquire', '30'), 'LEASE_ACTIVE')
        self.loc.write_text('false')
        self.wait_off()
        self.assertEqual(self.run_op('status'), 'MANUAL_OFF')
        self.loc.write_text('true')
        self.clock(150)
        self.assertEqual(self.run_op('release'), 'IDLE')
        self.assertEqual(self.loc.read_text(), 'true')
        self.assertNotIn('set false', self.trace.read_text())

    def test_watchdog_death_and_reboot(self):
        self.begin()
        self.stop_watch()
        self.assertEqual(self.run_op('status'), 'RECOVERY_REQUIRED')
        self.boot.write_text(BOOT_B + '\n')
        self.clock(1)
        # Reboot discards volatile lock/heartbeat but keeps the durable journal.
        shutil.rmtree(self.runtime)
        self.start_watch()
        self.wait_off()
        self.assertEqual(self.run_op('status'), 'RESTORED')

    def test_owner_switch_and_disable(self):
        self.begin()
        self.user.write_text('10')
        self.wait_off()
        self.assertEqual(self.run_op('acquire', '30'), 'USER_MISMATCH')
        self.user.write_text('0')
        self.clock(1001)
        self.wait(lambda: (self.runtime/'heartbeat').read_text().endswith('1001\n'), 'fresh heartbeat missing')
        self.assertEqual(self.run_op('acquire', '30'), 'LEASE_ACTIVE')
        (self.module/'disable').touch()
        self.wait_off()
        self.assertEqual(self.run_op('acquire', '30'), 'HELPER_DISABLED')

    def test_status_refuses_disabled_helper_before_watchdog_tick(self):
        self.begin()
        self.pause_watch_between_ticks()
        (self.module/'disable').touch()
        self.assertEqual(self.run_op('status'), 'RECOVERY_REQUIRED')
        os.killpg(self.watch.pid, signal.SIGCONT)
        self.wait_off()

    def test_status_refuses_user_switch_before_watchdog_tick(self):
        self.begin()
        self.pause_watch_between_ticks()
        self.user.write_text('10')
        self.assertEqual(self.run_op('status'), 'RECOVERY_REQUIRED')
        os.killpg(self.watch.pid, signal.SIGCONT)
        self.wait_off()

    def test_status_rechecks_deadline_after_slow_location_read(self):
        self.begin()
        self.pause_watch_between_ticks()
        (self.p/'advance_read').touch()
        self.assertEqual(self.run_op('status'), 'RECOVERY_REQUIRED')
        (self.p/'advance_read').unlink()
        os.killpg(self.watch.pid, signal.SIGCONT)
        self.wait_off()

    def test_disable_during_precommit_prevents_enable(self):
        self.start_watch()
        (self.p/'disable_on_pending').touch()
        self.assertEqual(self.run_op('acquire', '30'), 'START_FAILED')
        self.assertEqual(self.loc.read_text(), 'false')
        self.assertNotIn('set true', self.trace.read_text())

    def test_manual_off_during_owned_sync_is_not_active(self):
        self.start_watch()
        (self.p/'manual_off_on_owned').touch()
        self.assertEqual(self.run_op('acquire', '30'), 'MANUAL_OFF')
        self.assertFalse((self.state/'journal').exists())
        self.assertEqual(self.loc.read_text(), 'false')
        self.assertNotIn('set false', self.trace.read_text())

    def test_prepared_recovery_never_changes_manual_location(self):
        self.start_watch()
        self.pause_watch_between_ticks()
        self.loc.write_text('true')
        journal=self.state/'journal'
        journal.write_text(f'{BOOT_A} 130 PREPARED\n')
        journal.chmod(0o600)
        self.assertEqual(self.run_op('recover'), 'START_FAILED')
        self.assertFalse(journal.exists())
        self.assertEqual(self.loc.read_text(), 'true')
        self.assertNotIn('set false', self.trace.read_text())
        journal.write_text(f'{BOOT_B} 130 PREPARED\n')
        journal.chmod(0o600)
        os.killpg(self.watch.pid, signal.SIGCONT)
        self.wait(lambda: not journal.exists(), 'prepared journal not cleared')
        self.assertEqual(self.loc.read_text(), 'true')
        self.assertNotIn('set false', self.trace.read_text())

    def test_failed_readback_retains_recovery(self):
        self.begin()
        (self.p/'fail_off').touch()
        self.assertEqual(self.run_op('release'), 'RECOVERY_REQUIRED')
        self.assertTrue((self.state/'journal').is_file())
        (self.p/'fail_off').unlink()
        self.assertEqual(self.run_op('recover'), 'RESTORED')
        self.wait_off()

    def test_sync_failure_prevents_enable(self):
        self.start_watch()
        (self.p/'fail_sync').touch()
        self.assertEqual(self.run_op('acquire', '30'), 'STORAGE_ERROR')
        self.assertEqual(self.loc.read_text(), 'false')
        self.assertNotIn('set true', self.trace.read_text())

    def test_uncertain_enable_retains_journal_until_deadline(self):
        self.start_watch()
        (self.p/'fail_on').touch()
        self.assertEqual(self.run_op('acquire', '30'), 'RECOVERY_REQUIRED')
        self.assertEqual(self.loc.read_text(), 'false')
        self.assertTrue((self.state/'journal').read_text().endswith('PENDING\n'))
        # Simulate a delayed system-side write after the client saw a refusal.
        self.loc.write_text('true')
        self.wait(lambda: self.loc.read_text() == 'false', 'pending recovery did not restore')
        self.assertTrue((self.state/'journal').exists())
        self.assertEqual(self.run_op('status'), 'RECOVERY_REQUIRED')
        self.clock(131)
        self.wait_off()

    def test_duplicate_acquire_does_not_extend_lease(self):
        self.begin()
        journal = (self.state/'journal').read_bytes()
        self.assertEqual(self.run_op('acquire', '300'), 'LEASE_BUSY')
        self.assertEqual((self.state/'journal').read_bytes(), journal)
        self.assertEqual(self.trace.read_text().splitlines().count('set true'), 1)

    def test_journal_symlink_and_malformed(self):
        self.start_watch()
        journal = self.state/'journal'
        self.stop_watch()
        journal.write_text('invalid\n')
        journal.chmod(0o600)
        self.loc.write_text('true')
        self.assertEqual(self.run_op('recover'), 'JOURNAL_INVALID')
        self.assertEqual(self.loc.read_text(), 'true')
        journal.unlink()
        journal.symlink_to(self.loc)
        self.assertEqual(self.run_op('recover'), 'STORAGE_ERROR')
        self.assertEqual(self.loc.read_text(), 'true')

    def start_pending_client(self, release_contention=None):
        # The watchdog publishes its heartbeat while holding the operation lock.
        # A one-shot acquire can therefore legitimately exit BUSY before any write.
        # Retry only this exact refusal, never a failed/uncertain mutation.
        stop = time.monotonic() + 12
        while time.monotonic() < stop:
            child = subprocess.Popen([self.sh, str(self.script), 'acquire', '30'],
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     text=True, start_new_session=True)
            keep = False
            try:
                while time.monotonic() < stop:
                    if child.poll() is not None:
                        out, err = child.communicate(timeout=5)
                        self.assertEqual((child.returncode, out.strip()), (1, 'BUSY'),
                                         f'acquire exited before crash injection: {out!r} {err!r}')
                        self.assertEqual(self.loc.read_text(), 'false')
                        self.assertFalse((self.state/'journal').exists())
                        self.assertNotIn('set true', self.trace.read_text().splitlines())
                        if release_contention is not None:
                            release_contention()
                            release_contention = None
                        break
                    if self.loc.read_text() == 'true' and 'set true' in self.trace.read_text().splitlines():
                        self.assertEqual((self.state/'journal').read_text().split()[-1], 'PENDING')
                        self.assertIsNone(child.poll(), 'client exited before crash injection')
                        keep = True
                        return child
                    time.sleep(.04)
            finally:
                if not keep:
                    if child.poll() is None:
                        os.killpg(child.pid, signal.SIGKILL)
                    child.communicate(timeout=8)
            time.sleep(.04)
        self.fail('acquire did not reach the pending Location write before the fixture deadline')

    def test_client_crash_after_mutation(self):
        self.start_watch()
        (self.p/'slow_on').touch()
        # Force a real BUSY response, then release the lock only after the
        # client observes it. This covers the race even on fast CI hosts.
        with (self.runtime/'lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            busy_observed = False
            def release_contention():
                nonlocal busy_observed
                busy_observed = True
                fcntl.flock(lock, fcntl.LOCK_UN)
            child = self.start_pending_client(release_contention)
            try:
                self.assertTrue(busy_observed, 'fixture did not exercise lock contention')
                os.killpg(child.pid, signal.SIGKILL)
                self.assertEqual(child.wait(timeout=5), -signal.SIGKILL)
                self.clock(131)
                self.wait_off()
                self.assertEqual(self.trace.read_text().splitlines().count('set true'), 1)
                self.assertEqual(self.trace.read_text().splitlines().count('set false'), 1)
            finally:
                if child.poll() is None:
                    os.killpg(child.pid, signal.SIGKILL)
                child.communicate(timeout=8)


class RootBrokerContract(unittest.TestCase):
    def test_typed_protocol_and_auth(self):
        with tempfile.TemporaryDirectory() as folder:
            p = pathlib.Path(folder)
            test = p/'ProtocolChecks.java'
            test.write_text('''package com.mikeyphw.hooklab.root;
public final class ProtocolChecks {
  static void need(boolean ok){if(!ok)throw new AssertionError();}
  public static void main(String[] args){
    var op=RootCapabilityProtocol.Operation.ACQUIRE;
    need(RootCapabilityProtocol.owner(10234,10234));need(!RootCapabilityProtocol.owner(10234,10235));
    need(!RootCapabilityProtocol.owner(110234,110234));need(!RootCapabilityProtocol.owner(0,0));
    for(int i=0;i<400;i++)need(RootCapabilityProtocol.valid(op,i)==(i==30||i==60||i==120||i==180||i==300));
    for(var item:RootCapabilityProtocol.Operation.values()){need(RootCapabilityProtocol.Operation.decode(item.code)==item);if(item!=op){need(RootCapabilityProtocol.valid(item,0));need(!RootCapabilityProtocol.valid(item,30));}}
    try{RootCapabilityProtocol.Operation.decode(5);throw new AssertionError();}catch(IllegalArgumentException expected){}
    need(RootCapabilityProtocol.result("LEASE_ACTIVE").equals("LEASE_ACTIVE"));need(RootCapabilityProtocol.result("secret/path").equals("ROOT_OPERATION_UNCERTAIN"));
  }
}''')
            subprocess.run(['javac', '--release', '17', '-Xlint:all', '-Werror', '-d', str(p), str(JAVA/'RootCapabilityProtocol.java'), str(test)], check=True, timeout=30)
            subprocess.run(['java', '-cp', str(p), 'com.mikeyphw.hooklab.root.ProtocolChecks'], check=True, timeout=10)

    def test_exact_production_watchdog_export(self):
        with tempfile.TemporaryDirectory() as folder:
            p=pathlib.Path(folder)
            source=p/'ArchiveChecks.java'
            source.write_text('''package com.mikeyphw.hooklab.root;
import java.nio.file.*;
public final class ArchiveChecks {
  public static void main(String[] args)throws Exception{
    Path assets=Path.of(args[0]);
    RootWatchdogArchive.write(Files.newOutputStream(Path.of(args[1])),name->Files.newInputStream(assets.resolve(name)));
  }
}''')
            subprocess.run(['javac','--release','17','-Xlint:all','-Werror','-d',str(p),str(JAVA/'RootWatchdogArchive.java'),str(source)],check=True,timeout=30)
            for name in ('first.zip','second.zip'):
                subprocess.run(['java','-cp',str(p),'com.mikeyphw.hooklab.root.ArchiveChecks',str(ASSETS),str(p/name)],check=True,timeout=10)
            self.assertEqual((p/'first.zip').read_bytes(),(p/'second.zip').read_bytes())
            with zipfile.ZipFile(p/'first.zip') as z:
                self.assertEqual(set(z.namelist()),{'module.prop','customize.sh','lease.sh','service.sh','uninstall.sh','skip_mount'})
                self.assertEqual(z.read('skip_mount'),b'')
                metadata=dict(line.split('=',1) for line in z.read('module.prop').decode().splitlines())
                self.assertEqual(metadata['id'],'hooklab-root01')
                self.assertEqual(metadata['versionCode'],'2')
                self.assertEqual(metadata['version'],'1.0.1')
                self.assertEqual(set(metadata),{'id','name','version','versionCode','author','description'})
                for member in z.namelist():
                    if member.endswith('.sh'):
                        self.assertEqual(z.read(member),(ASSETS/member).read_bytes())

    def test_privileged_boundary_and_ui(self):
        service=(JAVA/'RootCapabilityService.java').read_text()
        client=(JAVA/'RootCapabilityClient.java').read_text()
        ui=(JAVA/'RootCapabilityActivity.java').read_text()
        self.assertIn('RootCapabilityProtocol.owner(allowedUid,Binder.getCallingUid())', service)
        self.assertIn('data.dataAvail()!=4', service)
        self.assertIn('MessageDigest.isEqual(installed,bundled)', service)
        self.assertIn('new ProcessBuilder(argv)', service)
        self.assertIn('builder.environment().clear()', service)
        self.assertIn('RootPlatform.claimCapability()', client)
        self.assertIn('RootPlatform.releaseCapability()', client)
        self.assertEqual(ui.count('RootCapabilityClient.request('), 1)
        self.assertIn('setPositiveButton(R.string.root01_confirm', ui)
        ns='{http://schemas.android.com/apk/res/android}'
        manifest=ET.parse(ROOT/'app/src/main/AndroidManifest.xml')
        match=[e for e in manifest.findall('./application/activity') if e.get(ns+'name')=='.root.RootCapabilityActivity']
        self.assertEqual(len(match),1)
        self.assertEqual(match[0].get(ns+'exported'),'false')
        self.assertFalse(match[0].findall('intent-filter'))
        for p in (ROOT/'sdk/src/main/java').rglob('*.java'):
            self.assertNotIn('RootCapability', p.read_text())
        for p in ASSETS.glob('*.sh'):
            subprocess.run([shutil.which('sh'),'-n',str(p)],check=True,timeout=5)


if __name__ == '__main__':
    unittest.main()
