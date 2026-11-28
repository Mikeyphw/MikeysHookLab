"""Regression for the exact checked Android JSON method and combined PR intent."""
import pathlib, re, shutil, subprocess, tempfile, unittest
from unittest.mock import patch
import uxm_contract as u
import qualification as q
ROOT=pathlib.Path(__file__).resolve().parents[2]
JAVA=ROOT/'app/src/androidTest/java/com/mikeyphw/hooklab/qa/UxmJourneyTest.java'

class CheckedJsonRegression(unittest.TestCase):
 def test_exact_rect_compiles_and_propagates(self):
  if not shutil.which('javac') or not shutil.which('java'):self.skipTest('JDK unavailable; hosted Android compile remains mandatory')
  src=JAVA.read_text();m=re.search(r'private static JSONArray rect\([^\n]*\n',src);self.assertIsNotNone(m);method=m.group(0).strip()
  # Android's checked floating-point overload. No fake production compile claim:
  # this narrowly exercises the exact method under the checked API signature.
  harness='''class RectProbe {
 static class JSONException extends Exception {}
 static class JSONArray { final java.util.List<Double> values=new java.util.ArrayList<>(); JSONArray put(double n) throws JSONException {if(!Double.isFinite(n))throw new JSONException();values.add(n);return this;} }
 static class View {void getLocationOnScreen(int[] p){p[0]=13;p[1]=17;} int getWidth(){return 25;} int getHeight(){return 47;}}
 METHOD
 public static void main(String[] a)throws Exception {JSONArray r=rect(new View(),2,2,4);if(!r.values.equals(java.util.List.of(5.5,6.5,12.5,23.5)))throw new AssertionError(r.values);try{rect(new View(),0,2,4);throw new AssertionError("exception suppressed");}catch(JSONException good){}}
 }'''
  method=method.replace('org.json.JSONException','JSONException')
  self.assertIn('throws JSONException',method)
  with tempfile.TemporaryDirectory() as temp:
   f=pathlib.Path(temp)/'RectProbe.java';f.write_text(harness.replace('METHOD',method.replace('throws JSONException','',1)))
   bad=subprocess.run(['javac','-Xlint:all','-d',temp,str(f)],capture_output=True,text=True,timeout=30);self.assertNotEqual(bad.returncode,0);self.assertIn('unreported exception JSONException',bad.stderr)
   f.write_text(harness.replace('METHOD',method));subprocess.run(['javac','-d',temp,str(f)],check=True,capture_output=True,timeout=30);subprocess.run(['java','-cp',temp,'RectProbe'],check=True,capture_output=True,timeout=30)

class HotfixTransitionRegression(unittest.TestCase):
 def setUp(self):
  self.data=u.validate(ROOT);self.head=q.git(ROOT,'rev-parse','HEAD');self.before=q.tree_inventory(ROOT,self.head)
  self.after=dict(self.before);self.after['config/qualification-intents/UX-M00-F01.json']=('100644','blob','f'*40)
 def test_combined_foundation_and_hotfix(self):
  foundation=u.load(ROOT,u.REL+'transition.json')['predecessor_commit'];before=q.tree_inventory(ROOT,foundation)
  u.transition_guard(ROOT,before,self.after,[],['UX-M00','UX-M00-F01'])
 def test_incremental_hotfix(self):
  u.transition_guard(ROOT,self.before,self.after,[],['UX-M00-F01'])
 def test_unknown_hotfix_parent(self):
  with self.assertRaisesRegex(ValueError,'parent not established'):u.transition_guard(ROOT,self.before,self.after,[],['UX-M05-F01'])
 def test_incremental_hotfix_cannot_change_admissions_or_calibration(self):
  for leaf in ('activation.json','platform-deltas.json'):
   with self.subTest(leaf=leaf):
    after=dict(self.after);after[u.REL+leaf]=('100644','blob','e'*40)
    with self.assertRaisesRegex(ValueError,'cannot change native admissions'):u.transition_guard(ROOT,self.before,after,[],['UX-M00-F01'])
 def test_combined_hotfix_cannot_add_calibration(self):
  foundation=u.load(ROOT,u.REL+'transition.json')['predecessor_commit'];before=q.tree_inventory(ROOT,foundation)
  with patch.object(u,'validate',return_value={**self.data,'raster':{'unapproved':True}}):
   with self.assertRaisesRegex(ValueError,'combined foundation hotfix'):u.transition_guard(ROOT,before,self.after,[],['UX-M00','UX-M00-F01'])
if __name__=='__main__':unittest.main()
