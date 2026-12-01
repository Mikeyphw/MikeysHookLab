from copy import deepcopy
import unittest
from pathlib import Path
import uxm_m01_review as review
import uxm_contract as contract
import uxm_calibration as calibration

class M01ReviewTests(unittest.TestCase):
    def test_caps_use_measured_max_with_existing_formula(self):
        obs={op:{'samples':[100_000_000,200_000_000,210_000_000]} for ops in review.TASKS.values() for op in ops}
        caps=review.performance_caps(obs)
        self.assertEqual(set(caps),set(review.TASKS))
        self.assertTrue(all(x['cap_ns']==300_000_000 for x in caps.values()))
        self.assertTrue(all(x['redesigned_route_acceptance']=='PENDING_HOSTED_MEASUREMENT' for x in caps.values()))
        obs.pop('launch')
        with self.assertRaises(ValueError): review.performance_caps(obs)

    def test_committed_review_is_complete_and_recomputable(self):
        path=contract.ROOT/contract.REL/'calibration/m01-technical-review.json'
        r=calibration.obj(path)
        self.assertEqual(r['reference_sha256'],contract.HTML_SHA)
        self.assertEqual(r['performance_caps'],review.performance_caps(r['legacy_measurements']))
        self.assertEqual(r['measured_operation_count'],22)
        self.assertEqual(set(r['cases']),{x['id'] for x in contract.validate()['cases'] if x['owner']=='UX-M01'})
        self.assertEqual(sum(len(x['regions']) for x in r['cases'].values()),67)
        for case in r['cases'].values():
            self.assertEqual(case['regions']['full']['bounds'],[0,0,*case['viewport']])
            for region in case['regions'].values():
                self.assertEqual(region['limits'],review.envelope(region['samples']))
                self.assertEqual(region['negative_controls'],8)
        self.assertFalse(r['native_admission']);self.assertFalse(r['visual_approved']);self.assertFalse(r['new_route_performance_accepted'])

    def test_candidate_caps_are_enforced_without_false_acceptance(self):
        observations={op:{'samples':[100_000_000]*3} for op in calibration.M01_OPS}
        rows=review.check_candidate(contract.ROOT,observations)
        self.assertEqual({k for k,v in rows.items() if v['status']=='WITHIN_MEASURED_FAMILY_CAP'},set(review.M01_TASKS))
        self.assertEqual(rows['settings-open']['status'],'WITHIN_MEASURED_PREDECESSOR_CAP')
        self.assertEqual(rows['settings-back']['cap_ns'],500_000_000)
        observations['settings-open']['samples'][2]=1_400_000_001
        with self.assertRaisesRegex(ValueError,'exceeds frozen predecessor'):review.check_candidate(contract.ROOT,observations)
        observations['settings-open']['samples'][2]=1_400_000_000
        observations['apps-recreate']['samples'][2]=400_000_001
        with self.assertRaisesRegex(ValueError,'exceeds measured'):review.check_candidate(contract.ROOT,observations)
        del observations['settings-back']
        with self.assertRaisesRegex(ValueError,'roster'):review.check_candidate(contract.ROOT,observations)

    def test_invalid_neutral_controls_are_rejected(self):
        contract_data=contract.validate()
        r=calibration.obj(contract.ROOT/contract.REL/'calibration/m01-technical-review.json')
        neutral={'admission':False,'visual_approved':False,'frozen_reference_sha256':contract.HTML_SHA,'specimens':{}}
        for key,case in r['cases'].items():
            rows={}
            for name,region in case['regions'].items():
                rows[name]={'bounds':region['bounds'],'samples':region['samples'],'prospective_limits':region['limits'],
                            'controls':{},'raw_misses':[],'supplemented_misses':[]}
            neutral['specimens'][key]={'reference_id':key,'viewport':case['viewport'],'theme':case['theme'],'regions':rows}
        with self.assertRaises(ValueError): review.verify_regions(neutral,contract_data)
        corrupt=deepcopy(r['legacy_measurements']);corrupt['launch']['samples']=[0,1,2]
        with self.assertRaises(ValueError): review.performance_caps(corrupt)

if __name__=='__main__': unittest.main()
