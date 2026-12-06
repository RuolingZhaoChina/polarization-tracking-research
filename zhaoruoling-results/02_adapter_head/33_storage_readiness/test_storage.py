"""Meaningful storage-admission/path safety tests. No benchmark or cloud mutations."""
import dataclasses,importlib.util,json,sys,unittest
from pathlib import Path
from unittest.mock import patch
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE.parent/'33_full_benchmark'))
from storage import StorageConfig,StorageGuard,StorageBlocked

class StorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.cfg=StorageConfig.load()
    def guard(self,art=0,scratch=0,free=200_000_000_000):
        return StorageGuard(self.cfg,lambda:{'artifacts':art,'scratch':scratch},lambda anchor:free)
    def test_normal_capacity(self):self.guard().check('artifacts',2_000_000_000)
    def test_artifact_cap(self):
        with self.assertRaises(StorageBlocked):self.guard(art=59_000_000_001).check('artifacts',1_000_000_000)
    def test_scratch_cap(self):
        with self.assertRaises(StorageBlocked):self.guard(scratch=7_000_000_001).check('scratch',1_000_000_000)
    def test_free_space_before_artifact_write(self):
        with self.assertRaises(StorageBlocked):self.guard(free=10_500_000_000).check('artifacts',1_000_000_000)
    def test_free_space_before_scratch_write(self):
        with self.assertRaises(StorageBlocked):self.guard(free=10_500_000_000).check('scratch',1_000_000_000)
    def test_other_volume_must_keep_reserve(self):
        cfg=self.cfg
        guard=StorageGuard(cfg,lambda:{'artifacts':0,'scratch':0},lambda a:9_999_999_999 if a==cfg.repository_root.anchor else 200_000_000_000)
        with self.assertRaises(StorageBlocked):guard.check('artifacts',1)
    def test_exact_free_reserve_boundary(self):self.guard(free=12_000_000_000).check('artifacts',2_000_000_000)
    def test_negative_request(self):
        with self.assertRaises(StorageBlocked):self.guard().check('artifacts',-1)
    def test_unknown_allocation_kind(self):
        with self.assertRaises(StorageBlocked):self.guard().check('bad',0)
    def test_path_traversal(self):
        with self.assertRaises(StorageBlocked):self.cfg.artifact('features','../existing.npy')
    def test_absolute_artifact_path(self):
        with self.assertRaises(StorageBlocked):self.cfg.artifact('features',str(self.cfg.repository_root/'existing.npy'))
    def test_unknown_category(self):
        with self.assertRaises(StorageBlocked):self.cfg.artifact('unexpected','x.npy')
    def test_scratch_path_traversal(self):
        with self.assertRaises(StorageBlocked):self.cfg.scratch('../existing.npy')
    def test_new_run_namespace(self):
        p=self.cfg.artifact('features','chunk_00001.npy')
        self.assertEqual(p.parent,self.cfg.artifact_root/'features'/self.cfg.run_id)
    def test_reservations_account_for_other_admissions(self):
        g=self.guard(art=58_000_000_000)
        with g.reservation('artifacts',1_500_000_000):
            with self.assertRaises(StorageBlocked):g.check('artifacts',600_000_000)
        g.check('artifacts',600_000_000)
    def test_reservation_release_on_failure(self):
        g=self.guard()
        try:
            with g.reservation('scratch',1_000_000_000):raise ValueError('test')
        except ValueError:pass
        self.assertEqual(g._reserved,{'artifacts':0,'scratch':0})
    def test_manifest_integrity(self):self.assertEqual(self.guard().verify_manifests()['count'],73)
    def test_readiness_is_fail_closed(self):
        cfg=dataclasses.replace(self.cfg,readiness_record=BASE/'nonexistent-readiness.json')
        with self.assertRaises(StorageBlocked):StorageGuard(cfg).require_ready()
    def test_pending_web_evidence_blocks_readiness(self):
        record={'artifact_root':str(self.cfg.artifact_root),'all_five_in_sync':True,'independent_web_downloads_verified':False}
        with patch.object(Path,'is_file',return_value=True),patch.object(Path,'read_text',return_value=json.dumps(record)):
            with self.assertRaisesRegex(StorageBlocked,'independent_web_downloads_verified'):self.guard().require_ready()
    def test_unverified_cloud_quota_blocks_readiness(self):
        record={'artifact_root':str(self.cfg.artifact_root),'cloud_remaining_bytes_verified':False}
        record.update({k:True for k in ('all_five_in_sync','independent_web_downloads_verified','hydration_and_cache_release_passed','created_files_removed','manifest_hashes_verified')})
        with patch.object(Path,'is_file',return_value=True),patch.object(Path,'read_text',return_value=json.dumps(record)):
            with self.assertRaisesRegex(StorageBlocked,'quota remains unverified'):self.guard().require_ready()
    def test_cleanup_is_required_before_readiness(self):
        record={'all_five_in_sync':True,'independent_web_downloads_verified':True,'hydration_and_cache_release_passed':True,'created_files_removed':False}
        with patch.object(Path,'is_file',return_value=True),patch.object(Path,'read_text',return_value=json.dumps(record)):
            with self.assertRaisesRegex(StorageBlocked,'created_files_removed'):self.guard().require_ready()
    def test_cloud_quota_insufficient_blocks_readiness(self):
        record={'artifact_root':str(self.cfg.artifact_root),'cloud_remaining_bytes_verified':True,'cloud_remaining_bytes':1}
        record.update({k:True for k in ('all_five_in_sync','independent_web_downloads_verified','hydration_and_cache_release_passed','created_files_removed','manifest_hashes_verified')})
        with patch.object(Path,'is_file',return_value=True),patch.object(Path,'read_text',return_value=json.dumps(record)):
            with self.assertRaisesRegex(StorageBlocked,'Insufficient verified cloud'):self.guard().require_ready()
    def test_large_scratch_rejected_before_IO(self):
        with self.assertRaises(StorageBlocked):self.guard().checked_write_scratch('oversize.npy',[],2_000_000_001)
    def test_scratch_source_required_before_copy(self):
        with self.assertRaises(StorageBlocked):self.guard().checked_copy(self.cfg.repository_root/'README.md','features','x')
    def test_hydration_rejects_unmanaged_archive(self):
        with self.assertRaises(StorageBlocked):self.guard().checked_hash_after_hydration(self.cfg.repository_root/'README.md')
    def test_real_metadata_scan_no_content_reads(self):
        with patch.object(Path,'read_bytes',side_effect=AssertionError('Unexpected content hydration')):
            usage=StorageGuard(self.cfg)._metadata_usage()
        self.assertGreaterEqual(usage['artifacts'],0);self.assertGreaterEqual(usage['scratch'],0)

if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(StorageTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    report={'tests_run':result.testsRun,'passed':result.wasSuccessful(),'failures':[(str(t),s) for t,s in result.failures],
            'errors':[(str(t),s) for t,s in result.errors],'cloud_artifacts_modified':False,'training_started':False}
    (BASE/'guard_tests.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    sys.exit(0 if result.wasSuccessful() else 1)
