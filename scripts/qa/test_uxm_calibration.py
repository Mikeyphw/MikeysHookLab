"""Acquisition/verification boundary regressions; images here are synthetic test fixtures only."""
import copy
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageDraw
import uxm_calibration as c

class CalibrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.browser=self.root/'browser';self.browser.mkdir();self.native=self.root/'native';self.native.mkdir();self.baseline=self.root/'baseline';self.baseline.mkdir()
        self.ident={'schema':'hooklab.native.smoke.v1','source_sha':'a'*40,'source_tree':'b'*40,'run_id':'123','run_attempt':'2','repository':'Mikeyphw/MikeysHookLab','hosted_emulator_only':True,'physical_device_qualified':False,'release_qualified':False,'visual_approved':False}
        self.env={'api':'36','abi':'x86_64','serial':'emulator-5554','qemu':'1','fingerprint':'SYNTHETIC_TEST_ONLY','emulator_version':'sdk-package:36.1.1','platform_tools_revision':'36.0.0','system_image_revision':'1','width_px':780,'height_px':1688,'density_dpi':320,'font_scale':1.0,'offline':True,'renderer_profile':'swiftshader-gles-skiagl-coldboot-v1','hwui_renderer':'skiagl','gles_backend':'swiftshader'}
        self.s,self.ex,_=c.spec()
        for part in ('first','second'):
            p=self.browser/part;p.mkdir()
            for k in c.CAL:
                t,w,h=c.dimensions(k);self.image(p/(k+'.png'),(w,h));c.write(p/(k+'.json'),{'w':w,'h':h,'theme':t,'fixture':c.FIXTURE})
            for x in self.ex['cases']:
                k=x['id'];self.image(p/(k+'.png'),tuple(x['viewport']));c.write(p/(k+'.json'),{**{f:x[f] for f in ('id','title','negative','review','viewport')},'approval':'PENDING_REVIEW'})
        self.records=c.browser_records(self.browser/'first',self.ex);c.write(self.browser/'binding.json',{'identity':self.ident,'engine':'PINNED_PLAYWRIGHT','spec_sha256':c.sha(c.ROOT/c.REL/'calibration-manifest.json'),'records':self.records})
        for k in c.CAL:
            t,w,h=c.dimensions(k);self.image(self.native/(k+'.png'),(780,1688));c.write(self.native/(k+'.json'),{'source':self.ident['source_sha'],'fixture':c.FIXTURE,'theme':t,'width_dp':w,'height_dp':h,'density':2,'hardware_accelerated':True,'bounds_px':[0,0,w*2,h*2],'screen_px':[780,1688]})
        c.write(self.native/'performance.json',{'source':self.ident['source_sha'],'unit':'nanoseconds','real_activity':True,'samples':{k:[1000,2000,3000] for k in c.OPS}})
        self.refresh_native();c.write(self.baseline/'environment.json',self.env);c.write(self.baseline/'receipt.json',{**self.ident,'environment_sha256':c.sha(self.baseline/'environment.json'),'app_apk_sha256':'c'*64,'android_test_apk_sha256':'d'*64})
    @staticmethod
    def image(p,size):
        im=Image.new('RGB',size,'#191c23');d=ImageDraw.Draw(im);d.rectangle((0,0,size[0]//2,size[1]//2),fill='#bed0ff');im.save(p)
    def refresh_native(self):
        r,p=c.native_records(self.native,self.ident,self.env);c.write(self.native/'binding.json',{'identity':self.ident,'environment':self.env,'apk_sha256':'c'*64,'test_apk_sha256':'d'*64,'records':r,'performance_sha256':c.sha(self.native/'performance.json'),'performance_summary':p})
    def compute(self):return c.compute(c.ROOT,self.browser,self.native,self.baseline,self.ident)
    def test_independent_report_and_host_rehash(self):
        r=self.compute();self.assertEqual(r,self.compute());self.assertEqual(len(r['raster']),8);self.assertEqual(len(r['performance']),10);self.assertFalse(r['admission']);self.assertIsNone(r['budgets']);self.assertEqual(r['approval'],'PENDING_REVIEW');a=self.root/'report';b=self.root/'independent';c.write(a,r);c.write(b,r);self.assertEqual(c.verify_host(c.ROOT,self.browser,self.native,self.baseline,a,b,self.ident),r)
        tampered=copy.deepcopy(r);tampered['approval']='APPROVED';c.write(a,tampered);c.write(b,tampered)
        with self.assertRaises(ValueError):c.verify_host(c.ROOT,self.browser,self.native,self.baseline,a,b,self.ident)
    def test_repeat_tamper(self):
        p=self.browser/'second'/'dark-280.png';im=Image.open(p).convert('RGB');im.putpixel((0,0),(1,2,3));im.save(p)
        with self.assertRaisesRegex(ValueError,'Browser repeat drift'):self.compute()
    def test_png_crc(self):
        p=self.browser/'first'/'dark-280.png';data=bytearray(p.read_bytes());data[30]^=1;p.write_bytes(data)
        with self.assertRaisesRegex(ValueError,'checksum'):self.compute()
    def test_native_bounds(self):
        p=self.native/'dark-280.json';j=c.obj(p);j['bounds_px'][2]-=1;c.write(p,j)
        with self.assertRaisesRegex(ValueError,'viewport drift'):self.compute()
    def test_native_source_binding(self):
        p=self.native/'light-320.json';j=c.obj(p);j['source']='f'*40;c.write(p,j)
        with self.assertRaisesRegex(ValueError,'identity drift'):self.compute()
    def test_native_apk_binding(self):
        p=self.native/'binding.json';j=c.obj(p);j['apk_sha256']='f'*64;c.write(p,j)
        with self.assertRaisesRegex(ValueError,'binding drift'):self.compute()
    def test_native_renderer_binding(self):
        p=self.baseline/'environment.json';j=c.obj(p);j['fingerprint']='different';c.write(p,j)
        with self.assertRaisesRegex(ValueError,'renderer differs'):self.compute()
    def test_performance_missing_or_unverified(self):
        p=self.native/'performance.json';j=c.obj(p);j['samples']['launch']=[0,1000,2000];c.write(p,j)
        with self.assertRaisesRegex(ValueError,'Invalid performance'):self.compute()
    def test_missing_extension_rejected(self):
        (self.browser/'second'/'failed-save.json').unlink()
        with self.assertRaisesRegex(ValueError,'roster drift'):self.compute()
    def test_existing_reference_unchanged(self):
        data=c.u.validate();self.assertFalse(data['activation']['admitted']);self.assertFalse(data['raster']);self.assertFalse(data['deltas']);self.assertEqual(len(data['extensions']),33)

if __name__=='__main__':unittest.main()
