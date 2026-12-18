"""Fast SEP07 release boundary/continuity checks; no provider mutation."""
import copy
import unittest
from pathlib import Path
from unittest.mock import patch
import module_release as r

class TransferBoundaryTests(unittest.TestCase):
    def test_token_routes_are_separate(self):
        host=r.Api('host-test')
        target=r.Api('modules-test',r.MODULE_REPO)
        for client,repo,token in ((host,r.q.REPO,'host-test'),(target,r.MODULE_REPO,'modules-test')):
            req=client._request('/repos/'+repo+'/releases','application/json')
            self.assertEqual(req.get_header('Authorization'),'Bearer '+token)
            other=r.MODULE_REPO if repo==r.q.REPO else r.q.REPO
            with self.assertRaises(ValueError):client._request('/repos/'+other+'/releases','application/json')
        self.assertEqual(target._request('/repos/'+r.MODULE_REPO,'application/json').full_url,
                         'https://api.github.com/repos/'+r.MODULE_REPO)
        with self.assertRaises(ValueError):r.Api('test','unknown/repo')
        with patch.object(r,'run',return_value=b'{}') as call:
            target.mutate('/repos/'+r.MODULE_REPO+'/releases',{})
            self.assertEqual(call.call_args.kwargs['env']['GH_TOKEN'],'modules-test')
            with self.assertRaises(ValueError):target.mutate('/repos/'+r.q.REPO+'/releases',{})
            self.assertEqual(call.call_count,1)
    def test_inventory_ignores_unrelated_release_and_download_counts(self):
        data=[{'tag_name':'hooklab-index-r4','id':2,'draft':False,'prerelease':False,'body':'old',
               'assets':[{'name':'hooklab-index.json','id':3,'size':4,'digest':'sha256:'+'a'*64,'state':'uploaded','download_count':1}]}]
        changed=copy.deepcopy(data);changed[0]['assets'][0]['download_count']=5
        changed.append({'tag_name':'hooklab-sdk-v1.0.0'})
        self.assertEqual(r.distribution_inventory(data),r.distribution_inventory(changed))
        changed[0]['assets'][0]['digest']='sha256:'+'b'*64
        self.assertNotEqual(r.distribution_inventory(data),r.distribution_inventory(changed))
    def test_protected_workflow_routes_only_target_credential(self):
        text=(r.ROOT/'.github/workflows/module-release.yml').read_text()
        verify,publish=text.split('  publish:',1)
        self.assertNotIn('HOOKLAB_MODULES_RELEASE_TOKEN',verify)
        self.assertIn('environment: hooklab-module-signing',publish)
        self.assertIn('contents: read',publish)
        self.assertNotIn('contents: write',publish)
        self.assertIn('secrets.HOOKLAB_MODULES_RELEASE_TOKEN',publish)
    def test_ambiguous_destination_refuses_before_api_access(self):
        class NoCalls:
            def releases(self):raise AssertionError('unexpected provider call')
        with self.assertRaises(ValueError):
            r.sign_and_publish(NoCalls(),{},None,None,None,None,None,None,None,legacy=NoCalls(),destination='main')
        with self.assertRaises(ValueError):
            r.sign_and_publish(NoCalls(),{},None,None,None,None,None,None,None,destination='a'*40)

if __name__=='__main__':unittest.main()
