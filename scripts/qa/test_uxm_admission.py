import unittest
from uxm_admission import native_step, viewport, target_screen, check_action, check_filter

class AdmissionTests(unittest.TestCase):
    def test_native_predicates(self):
        for step in ({'op':'expect','id':'row','count':0}, {'op':'expect','id':'row','contains':'empty'}, {'op':'expect','id':'filter','selected':True}, {'op':'click','id':'row','action':'open:row','destination':'detail'}, {'op':'back'}, {'op':'recreate'}):
            native_step(step)
        for step in ({'op':'expect','id':'row'}, {'op':'expect','id':'row','count':-1}, {'op':'expect','id':'row','count':False}, {'op':'expect','id':'row','count':0,'visible':False}, {'op':'expect','id':'row','contains':''}, {'op':'expect','id':'row','bogus':True}, {'op':'expect','id':'row','selected':'true'}, {'op':'click','id':'row'}, {'op':'click','id':'row','action':'x'}, {'op':'back','id':'row'}, {'op':'text','id':'row','value':1}):
            with self.subTest(step=step), self.assertRaises(ValueError): native_step(step)
    def test_exact_inset_geometry(self):
        self.assertEqual(target_screen([390,844],2,[0,90,0,48]),[780,1826])
        self.assertEqual(viewport([780,1826],2,[0,90,0,48],[390,844]),[0,90,780,1778])
        for screen,d,insets in (([780,1688],2,[0,90,0,48]),([780,1826],2,[0,90,0,49]),([780,1826],True,[0,90,0,48]),([780,1826],2,[0,-90,0,48])):
            with self.assertRaises(ValueError):viewport(screen,d,insets,[390,844])
    def test_action_and_filter(self):
        check_action({'action':'open'},{'action':'open'});check_filter({'aria-pressed':'true'},{'aria-pressed':'true'})
        for a in ({},{'action':'other'},{'action':None}):
            with self.assertRaises(ValueError):check_action({'action':'open'},a)
        for a in ({},{'aria-pressed':'false'},{'aria-pressed':True}):
            with self.assertRaises(ValueError):check_filter({'aria-pressed':'true'},a)
