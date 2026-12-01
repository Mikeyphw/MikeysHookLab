"""Review diagnostics cannot substitute for admission or alter raw evidence."""
import unittest
from PIL import Image
import uxm_admission_review as review
from visual import metrics

class AdmissionReviewTests(unittest.TestCase):
    def test_cap_matches_existing_rounding_rule(self):
        self.assertEqual(review.performance_proposal([1, 400_000_000, 300_000_000]), 500_000_000)
        self.assertEqual(review.performance_proposal([1, 400_000_001, 300_000_000]), 550_000_000)
        for invalid in ([1,2], [1,2,True], [0,2,3], [1,2,120_000_000_001]):
            with self.assertRaises(ValueError): review.performance_proposal(invalid)

    def test_exact_pixel_diagnostics_preserve_raw_measure(self):
        a=Image.new('RGB',(10,10),(6,7,9));b=Image.new('RGB',(10,10),(7,8,10))
        a.putpixel((0,0),(85,85,85));b.putpixel((0,0),(30,30,30))
        m=metrics(a,b);d=review.region_diagnostics(a,b,m)
        self.assertEqual(m['changed_pixel_ratio'],1)
        self.assertEqual(d['above_rgb_channel_delta']['0'],100)
        self.assertEqual(d['above_rgb_channel_delta']['1'],1)
        self.assertEqual(d['above_rgb_channel_delta']['2'],1)
        self.assertEqual(d['dominant_reference_rgb'],[6,7,9])
        self.assertEqual(d['native_at_dominant_reference'],[7,8,10])
        with self.assertRaises(ValueError): review.region_diagnostics(a,b,{**m,'changed_pixel_ratio':0})
        with self.assertRaises(ValueError): review.region_diagnostics(a,b.resize((11,10)),m)

    def test_false_case_roster_refused(self):
        with self.assertRaises(ValueError): review.review_cases({'case':{}},{'cases':{}},None,None,False)

if __name__=='__main__':unittest.main()
