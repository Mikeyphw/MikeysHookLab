"""SEP06 projection identity and remote-source refusal regressions."""
import copy
import subprocess
import tempfile
import unittest
from pathlib import Path

import mcc_external as mcc
import merlin_external as external


class MccExternalTests(unittest.TestCase):
    def test_reviewed_projection_and_mismatch(self):
        lock=mcc.load()
        mcc.verify_projection(lock)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            projection=root/mcc.PROJECTION
            projection.mkdir(parents=True)
            for name in mcc.NAMES:
                (projection/name).write_bytes((mcc.ROOT/mcc.PROJECTION/name).read_bytes())
            mcc.verify_projection(lock,root)
            candidate=projection/'MccDiamondPlacement.java'
            candidate.write_bytes(candidate.read_bytes()+b'\n')
            with self.assertRaisesRegex(ValueError,'projection source mismatch'):
                mcc.verify_projection(lock,root)
            candidate.write_bytes((mcc.ROOT/mcc.PROJECTION/candidate.name).read_bytes())
            (projection/'Unexpected.java').write_text('unexpected')
            with self.assertRaisesRegex(ValueError,'projection inventory'):
                mcc.verify_projection(lock,root)

    def test_real_git_tree_and_blob_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)
            def git(*args):
                return subprocess.check_output(['git','-C',tmp,*args],stderr=subprocess.DEVNULL).strip().decode()
            git('init','--quiet')
            git('config','user.name','MCC fixture')
            git('config','user.email','fixture@example.invalid')
            (directory/mcc.SRC).mkdir(parents=True)
            lock=mcc.load()
            for name in mcc.NAMES:
                (directory/mcc.SRC/name).write_bytes((mcc.ROOT/mcc.PROJECTION/name).read_bytes())
            git('add','.')
            git('commit','-qm','fixture')
            lock['commit']=git('rev-parse','HEAD')
            lock['tree']=git('rev-parse','HEAD^{tree}')
            (directory/'.git/FETCH_HEAD').write_text(lock['commit']+'\n')
            identity={'id':external.REPO_ID,'full_name':external.REPO,'private':False}
            api=external.GitObjects(directory,identity,lock)
            mcc.verify_objects(api,lock)
            bad=copy.deepcopy(lock)
            bad['files'][mcc.SRC+'MccDiamondPlacement.java']='0'*64
            with self.assertRaisesRegex(ValueError,'blob mismatch'):
                mcc.verify_objects(api,bad)
            bad=copy.deepcopy(lock)
            bad['tree']='0'*40
            with self.assertRaisesRegex(ValueError,'commit/tree'):
                external.GitObjects(directory,identity,bad)
            api.repo=dict(identity,id=1)
            with self.assertRaisesRegex(ValueError,'repository identity'):
                mcc.verify_objects(api,lock)
            api.repo=identity
            (directory/mcc.SRC/'Unexpected.java').write_text('unexpected')
            git('add','.')
            git('commit','-qm','unexpected inventory')
            lock['commit']=git('rev-parse','HEAD')
            lock['tree']=git('rev-parse','HEAD^{tree}')
            (directory/'.git/FETCH_HEAD').write_text(lock['commit']+'\n')
            with self.assertRaisesRegex(ValueError,'remote source inventory'):
                mcc.verify_objects(external.GitObjects(directory,identity,lock),lock)
