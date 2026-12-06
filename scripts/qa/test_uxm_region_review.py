"""Independent controls for the prospective, additive raster review."""
import unittest

import uxm_region_review as review
from PIL import Image, ImageDraw
from visual import metrics


class RegionReviewTests(unittest.TestCase):
    def test_one_level_is_observed_not_masked(self):
        a = Image.new('RGB', (24, 24), (6, 7, 9))
        b = Image.new('RGB', a.size, (7, 8, 10))
        row = review.observations(a, b)
        self.assertEqual(row['changed_pixel_ratio'], 1.0)
        self.assertEqual(row['changed_above_one_ratio'], 0.0)
        self.assertEqual(row['mean_abs_rgb'], 1.0)
        self.assertEqual({k: v for k, v in row.items() if k != 'changed_above_one_ratio'}, metrics(a, b))

    def test_additive_predicates_never_relax_raw(self):
        row = {'ssim': .99, 'changed_pixel_ratio': .99, 'changed_above_one_ratio': .01, 'mean_abs_rgb': 1.0}
        limits = review.envelope({'first': row, 'second': row})
        self.assertTrue(review.accepts_review(row, limits))
        for name, value in [('ssim', .98), ('changed_pixel_ratio', 1.0),
                            ('changed_above_one_ratio', .02), ('mean_abs_rgb', 1.01)]:
            self.assertFalse(review.accepts_review({**row, name: value}, limits))
        self.assertTrue(review.accepts_raw({**row, 'changed_above_one_ratio': .02}, limits))

    def test_actual_content_erasure_and_shift(self):
        a = Image.new('RGB', (48, 48), (6, 7, 9))
        b = Image.new('RGB', a.size, (7, 8, 10))
        for im in (a, b):
            ImageDraw.Draw(im).rectangle((9, 12, 21, 27), fill=(240, 240, 240))
        old = {p: metrics(a, b) for p in review.PARTS}
        r = review.review_region(a, {p: b for p in review.PARTS}, old)
        self.assertFalse(r['approved'])
        self.assertEqual(r['status'], 'DISCRIMINATING_CANDIDATE')
        self.assertEqual(len(r['controls']), 8)
        self.assertEqual(r['supplemented_misses'], [])
        self.assertFalse(r['controls']['first:blank-content']['supplemented_accepts'])

    def test_uninformative_region_and_bad_old_observation(self):
        a = Image.new('RGB', (16, 16), (10, 10, 10))
        old = {p: metrics(a, a) for p in review.PARTS}
        result = review.review_region(a, {p: a for p in review.PARTS}, old)
        self.assertEqual(result['status'], 'CONTROL_REVIEW_REQUIRED')
        self.assertIn('first:blank-content', result['supplemented_misses'])
        with self.assertRaises(ValueError):
            review.review_region(a, {p: a for p in review.PARTS}, {**old, 'first': {**old['first'], 'ssim': .5}})
        with self.assertRaises(ValueError):
            review.envelope({'first': review.observations(a, a)})

    def test_partition_join_refuses_missing_duplicate_and_approval(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from uxm_calibration import sha, write
        with TemporaryDirectory() as tmp:
            root=Path(tmp);prev=root/'previous.json';keys=sorted(set(review.route.native_cases()) | set(review.workspace.cases()))
            ident={'source_sha':'a'*40};write(prev,{'identity':ident,'specimens':{k:{} for k in keys}});digest=sha(prev)
            common={'schema':review.SCHEMA,'identity':ident,'merged_commit':'b'*40,
                    'previous_review_sha256':digest,'review_code_sha256':sha(Path(review.__file__)),
                    'status':'PROSPECTIVE_REVIEW_NOT_ADMISSION','admission':False,
                    'raster_limits_approved':False,'performance_approved':False,'visual_approved':False}
            rows=[{k:{'regions':{}} for k in keys[i::2]} for i in range(2)];parts=[root/'p0.json',root/'p1.json']
            for i,p in enumerate(parts):write(p,{**common,'partition':[i,2],'specimens':rows[i],'summary':review.summary(rows[i])})
            bound=[(p,sha(p)) for p in parts];self.assertEqual(review.merge_partitions(prev,digest,bound)['summary']['cases'],len(keys))
            for bad in (bound[:1],[bound[0],bound[0]],[(parts[0],'0'*64),bound[1]]):
                with self.assertRaises(ValueError):review.merge_partitions(prev,digest,bad)
            write(parts[1],{**common,'admission':True,'partition':[1,2],'specimens':rows[1],'summary':review.summary(rows[1])})
            with self.assertRaises(ValueError):review.merge_partitions(prev,digest,[(p,sha(p)) for p in parts])

    def test_size_mismatch_refused(self):
        with self.assertRaises(ValueError):
            review.observations(Image.new('RGB', (5, 5)), Image.new('RGB', (5, 6)))


if __name__ == '__main__':
    unittest.main()
