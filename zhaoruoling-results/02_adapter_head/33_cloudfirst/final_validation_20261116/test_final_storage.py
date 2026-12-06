"""Final storage-only validation. Never calls train_group, execute or an optimizer."""
from pathlib import Path
import sys,json,time,shutil,contextlib,subprocess,traceback,faulthandler
faulthandler.dump_traceback_later(45, repeat=True)
from types import SimpleNamespace
HERE=Path(__file__).resolve().parent
CF=HERE.parent
sys.path.insert(0,str(CF))
from cache import Config,Catalog,require,sha,SafetyError
from verified_replica_release import dehydrate_verified
from runner_storage_hooks import FamilyTurnover,FAMILIES,require_resume_approval
sys.path.insert(0,str(CF.parent/'33_full_benchmark'))
import run_benchmark as B
import numpy as np
sys.path.insert(0,str(CF.parent/'33_storage_readiness'))
from cloud_metadata import inspect_file

def save(name,value):
    with (HERE/name).open('x',encoding='utf-8') as f:json.dump(value,f,indent=2,allow_nan=False)

def blocked(fn):
    try:fn()
    except SafetyError as e:return str(e)
    raise AssertionError('Safety operation was unexpectedly allowed')

def main():
    start=time.perf_counter();cfg=Config.load();cat=Catalog(cfg)
    objects=json.loads((CF/'validation/objects.json').read_text(encoding='utf-8'))
    keys=[r['id'] for r in objects[:3]]
    checks=[];cycles=[];result={'training_started':False,'optimizer_updates':0,'all_required_checks_passed':False,'training_restart_allowed':False}
    def check(name,ok):
        checks.append({'name':name,'passed':bool(ok)})
        require(ok,name)
    try:
        cat.guard.check()
        release=[]
        for k in keys:
            before=inspect_file(cfg.replica/k/Path(cat.get(k)['path']).name)
            try:
                # Only disposable synthetic replicas with independent web SHA proof.
                if before.get('pin_state')!=2:
                    subprocess.run(['attrib','+U','-P',str(cfg.replica/k/Path(cat.get(k)['path']).name)],check=True,capture_output=True)
                print("replica-release-start", k, flush=True)
                child=subprocess.run([sys.executable,"-B",str(HERE/"release_once.py"),k],capture_output=True,text=True,timeout=30)
                outcome=json.loads(child.stdout);require(outcome.get("passed"),str(outcome))
                release.append({'id':k,'passed':True,'result':outcome})
            except Exception as e:
                release.append({'id':k,'passed':False,'failure':str(e),'metadata':inspect_file(cfg.replica/k/Path(cat.get(k)['path']).name)})
                break
        save('replica_retry.json',release)
        result['live_replica_reclamation_passed']=len(release)==3 and all(r['passed'] for r in release)
        fixtures=cfg.d/'final-validation-fixtures-20261116'
        fixtures.mkdir(exist_ok=False)
        ids=np.arange(4096*3,dtype=np.int64)
        data=SimpleNamespace(man=fixtures,contexts=lambda x:np.zeros((len(x),64,3),dtype=np.float32))
        index={'shards':[{'path':cat.get(k)['path'],'sha256':cat.get(k)['sha']} for k in keys]}
        native=B.Features
        coord=FamilyTurnover(cat)
        requested=np.array([0,4095,4096,8191,8192,12287],dtype=np.int64)
        for tag in FAMILIES:
            t=time.perf_counter()
            for k in keys:
                row=cat.get(k);proof=json.loads(row['proof'])
                if not Path(row['path']).exists():cat.restore(k,proof['download'],proof['acquisition'])
            # Synthetic origin fixture only; never touches frozen benchmark manifests.
            np.save(fixtures/(tag+'_cache_ids.npy'),ids,allow_pickle=False)
            feat=coord.open(native,data,tag,index,keys)
            check(tag+'_overlap_rejected',bool(blocked(lambda:coord.open(native,data,tag,index,keys))))
            for token in ('H','Q'):
                actual=feat.get(requested,('Pretrained' if tag=='Pretrained' else 'Random')+'-'+token).numpy()
                expected=[]
                for pos in requested:
                    k=keys[int(pos)//4096]
                    with cat.array_reader(k) as a:expected.append(a[int(pos)%4096,0 if token=='H' else 1].copy())
                check(tag+'_'+token+'_native_lookup_bitwise',np.array_equal(actual,np.stack(expected)))
            check(tag+'_native_reader_leases_live',cat.db.execute('SELECT count(*) FROM readers').fetchone()[0]==3)
            check(tag+'_pinned_eviction_rejected',bool(blocked(lambda:cat.evict(keys[0]))))
            with cat.reader(keys[0]):
                check(tag+'_external_reader_blocks_turnover',bool(blocked(lambda:coord.finish(tag))))
                check(tag+'_failed_turnover_retains_all_files',all(Path(cat.get(k)['path']).exists() for k in keys))
                check(tag+'_failed_turnover_retains_pins',all(cat.get(k)['pinned'] for k in keys))
            outcome=coord.finish(tag)
            check(tag+'_all_shards_remote_only',all(cat.get(k)['state']=='REMOTE_ONLY' and not Path(cat.get(k)['path']).exists() for k in keys))
            check(tag+'_all_leases_closed',cat.db.execute('SELECT count(*) FROM readers').fetchone()[0]==0)
            check(tag+'_closed_feature_read_rejected',bool(blocked(lambda:feat.get(requested,'Pretrained-H'))))
            cat.guard.check()
            cycles.append({**outcome,'seconds':time.perf_counter()-t,'payload_bytes':sum(cat.get(k)['bytes'] for k in keys),'cloud_acquisition':'Previously independently downloaded verified bytes reused; not a new upload or new download'})
        for k in keys:
            row=cat.get(k);proof=json.loads(row['proof']);cat.restore(k,proof['download'],proof['acquisition']);cat.pin(k,True)
            check(k+'_post_test_restored',sha(row['path'])==row['sha'])
        raw=native(data,None)
        check('Raw_native_route_unchanged',np.array_equal(raw.get(requested,'Raw').numpy(),data.contexts(requested)))
        raw.close()
        check('resume_blocked_without_readiness',bool(blocked(lambda:require_resume_approval({'all_required_checks_passed':False},True))))
        check('resume_blocked_without_final_approval',bool(blocked(lambda:require_resume_approval({'all_required_checks_passed':True},False))))
        # Exact registered plan, including all LR/seed/deployment combinations.
        plan=B.registered_plan()
        check('registered_candidates_90',len(plan)==90 and all(p['updates']==5000 for p in plan))
        original=json.loads((CF.parent/'33_storage_recovery/baseline.json').read_text(encoding='utf-8'))
        current_original_hashes=0;online_only_originals=[]
        for r in original['original_artifacts']:
            m=inspect_file(Path(r['path']))
            if m.get('cloud_info_available') and m.get('on_disk_bytes')!=r['bytes']:
                online_only_originals.append(r['path']);continue
            check('original_'+str(current_original_hashes),sha(r['path'])==r['sha256']);current_original_hashes+=1
        copies=json.loads((CF.parent/'33_localfirst/validation/original_copies.json').read_text(encoding='utf-8'))
        check('original_copies_508',len(copies)==508 and all(sha(r['local'])==r['sha256'] for r in copies))
        for path,digest in original['original_source_sha256'].items():check('preserved_source_'+Path(path).name,sha(path)==digest)
        for dirname in ('33_cloudfirst','33_localfirst'):
            old=json.loads((CF.parent/dirname/'SHA256.json').read_text(encoding='utf-8'))
            check(dirname+'_prior_evidence_unchanged',all(sha(CF.parent/dirname/p)==h for p,h in old['files'].items()))
        frozen=B.StorageGuard(B.StorageConfig.load()).verify_manifests()
        resume=json.loads((CF.parent/'33_storage_recovery/resume_equivalence.json').read_text(encoding='utf-8'))
        check('saved_resume_equivalence_passed',resume['passed'] and resume['head_state_bitwise_equal'] and resume['adamw_state_bitwise_equal'] and resume['prediction_bitwise_equal'])
        checkpoint=cat.get(objects[3]['id'])
        check('protected_3900_still_local',checkpoint['protected'] and checkpoint['pinned'] and sha(checkpoint['path'])==resume['source_checkpoint_sha256'])
        completed=json.loads((CF.parent/'33_full_benchmark/runs/2026-11-07_v1/execution/completed_candidates.json').read_text(encoding='utf-8'))
        check('two_completed_candidates_preserved',len(completed)==2 and all(x['updates']==5000 for x in completed))
        worker=[]
        for p in B.psutil.process_iter(['pid','name','cmdline']):
            try:
                args=' '.join(p.info['cmdline'] or [])
                if p.pid!=B.os.getpid() and (p.info['name'] or '').lower().startswith('python') and any(x in args for x in ('run_benchmark.py','localfirst_runner.py','resume_20261113.py')):worker.append(p.pid)
            except (B.psutil.AccessDenied,B.psutil.NoSuchProcess):pass
        check('no_benchmark_workers',not worker)
        result.update(storage_only_checks_passed=True,checks=checks,four_family_D_turnover=cycles,
            four_family_C_publication_turnover_passed=False,
            runner_integration_scope='Native Features get/close via lease-backed store; no end-to-end training runner or uploader execution',
            four_family_scope='Four logical families share the same three independently cloud-verified actual-size synthetic payloads; not four distinct model caches or four fresh uploads',
            frozen_manifests=frozen,preserved_originals_current_hash_checked=current_original_hashes,
            originals_not_hydrated=online_only_originals,preserved_local_copies=len(copies),
            completed_candidates=2,remaining_candidates=88,third_candidate_verified_update=3900,
            saved_resume_equivalence_rechecked=True,free_bytes={d:shutil.disk_usage(d+':/').free for d in ('C','D')},
            replica_metadata=[{'id':r['id'],'metadata':inspect_file(Path(r['replica']))} for r in objects],
            elapsed_seconds=time.perf_counter()-start,
            blockers=['Four-family fresh publication/download/reclamation cycle not demonstrated; payload-reuse turnover only.','Full runner write-routing, asynchronous uploader and evaluation-restoration integration not yet certified.']+
            ([] if result['live_replica_reclamation_passed'] else ['Verified OneDrive replica reclamation still fails; cannot guarantee C budget across the remaining workload.']))
        save('RESULTS.json',result)
        save('SHA256.json',{'files':{p.name:sha(p) for p in HERE.iterdir() if p.is_file()}})
        print(json.dumps({k:result[k] for k in ('storage_only_checks_passed','live_replica_reclamation_passed','all_required_checks_passed','training_restart_allowed','free_bytes','elapsed_seconds','blockers')},indent=2))
    except Exception as e:
        result.update(failure=str(e),traceback=traceback.format_exc(),checks=checks,four_family_D_turnover=cycles)
        save('FAILURE.json',result)
        raise
    finally:
        # Restore only verified synthetic test objects, never historical artifacts.
        for k in keys:
            row=cat.get(k)
            if not Path(row['path']).exists() and row['proof']:
                proof=json.loads(row['proof']);cat.restore(k,proof['download'],proof['acquisition'])
            cat.pin(k,True)
        cat.close()
if __name__=='__main__':main()


