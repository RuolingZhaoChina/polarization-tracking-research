"""Freeze complete Protocol-v3 manifests. No model or head training."""
from pathlib import Path
import argparse, hashlib, json, shutil, subprocess, time
import numpy as np
from scipy.io import loadmat
BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[2]
PROTOCOL=BASE.parent/"EXPERIMENT_33_PROTOCOL.md"
PIN="81af262d72fbb17f465e3d03af15cd7ce85c3cc96689c7da1da2cf2b828bfbf3"
SEEDS=(42,123,2026)

def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(8*1024*1024),b""):h.update(b)
    return h.hexdigest()

def dump(path,obj):
    Path(path).write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n",encoding="utf-8")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id',default='2026-11-07_v1')
    args=parser.parse_args()
    assert args.run_id==Path(args.run_id).name
    run=BASE/'runs'/args.run_id; local=BASE/'.local'/args.run_id
    assert sha(PROTOCOL)==PIN
    run.mkdir(parents=True,exist_ok=False); local.mkdir(parents=True,exist_ok=False)
    manifest=run/'manifests'; manifest.mkdir()
    start=time.perf_counter()
    registration=ROOT/'evanliang-results/configs/frozen_chronos_vs_drift_v1.json'
    cfg=json.loads(registration.read_text(encoding='utf-8'))
    existing={p:sha(ROOT/p) for p in subprocess.check_output(['git','ls-files'],cwd=ROOT,text=True).splitlines()}
    for folder in ('33_chronos2_feasibility','33_training_smoke'):
        b=BASE.parent/folder
        a=json.loads((b/'artifact_sha256.json').read_text())
        for p,v in a.items():
            assert sha(b/p)==v['sha256'],str(b/p)
            existing[(b/p).relative_to(ROOT).as_posix()]=v['sha256']
        existing[(b/'artifact_sha256.json').relative_to(ROOT).as_posix()]=sha(b/'artifact_sha256.json')
    existing[PROTOCOL.relative_to(ROOT).as_posix()]=PIN
    dump(run/'existing_files_before.json',existing)
    records=[]; global_base=0; xlist=[]; ylist=[]; validlist=[]; counts={}; excluded=[]
    for r,rec in enumerate(cfg['known_recordings']):
        p=ROOT/'data'/rec['recording']; assert sha(p)==rec['source_sha256']
        variables=['s1_txp','s2_txp','s3_txp','s1_pax','s2_pax','s3_pax']
        mat=loadmat(p,variable_names=variables); N=mat['s1_txp'].size; limit=80*N//100
        assert N==rec['samples'] and all(mat[k].size==N for k in variables)
        x=np.column_stack([mat[k].reshape(-1)[:limit] for k in variables[:3]]).astype(np.float64)
        y=np.column_stack([mat[k].reshape(-1)[:limit] for k in variables[3:]]).astype(np.float64)
        del mat
        xn=np.linalg.norm(x,axis=1); yn=np.linalg.norm(y,axis=1)
        xgood=np.isfinite(x).all(1)&np.isfinite(xn)&(xn>1e-8)
        ygood=np.isfinite(y).all(1)&np.isfinite(yn)&(yn>1e-8)
        xu=np.zeros_like(x,dtype=np.float32); yu=np.zeros_like(y,dtype=np.float32)
        xu[xgood]=(x[xgood]/xn[xgood,None]).astype(np.float32)
        yu[ygood]=(y[ygood]/yn[ygood,None]).astype(np.float32)
        cumulative=np.r_[0,np.cumsum(~xgood)]
        eligible=np.zeros(limit,dtype=bool); j=np.arange(64,limit,dtype=np.int64)
        eligible[j]=(cumulative[j]-cumulative[j-64]==0)&ygood[j]
        bad=j[~eligible[j]]
        np.save(manifest/f'r{r}_excluded_targets.npy',bad)
        records.append({'r':r,'file_key':rec['file_key'],'recording':rec['recording'],'source_sha256':rec['source_sha256'],
                        'N':N,'limit_exclusive':limit,'global_base':global_base,'offset_nm':rec['offset_nm'],
                        'delta':rec['offset_nm']/14.,'excluded_count':len(bad),'label_storage_note':'MAT variables deserialized; only rows below floor(.8*N) processed'})
        xlist.append(xu); ylist.append(yu); validlist.append(eligible); global_base+=limit
        print('Verified data',rec['file_key'],N,'excluded',len(bad),flush=True)
    txp=np.concatenate(xlist); np.save(local/'txp_unit.npy',txp)
    # Labels are stored by region and never embedded in features or origin manifests.
    cache_sets={'Pretrained':[]}; cache_sets.update({f'Random_{s}':[] for s in SEEDS})
    for d,q in enumerate((50,60,70)):
        dep=f'D{q}'; dep_counts={}; regions={}; labels={}; recording_groups={}
        for region in ('fit','dev','eval'):
            ids=[]; ys=[]; group_lengths=[]
            for r,rec in enumerate(records):
                N=rec['N']; C=q*N//100; A=4*C//5; E=(q+10)*N//100
                lo,hi={'fit':(64,A),'dev':(max(64,A),C),'eval':(max(64,C),E)}[region]
                j=np.arange(lo,hi,dtype=np.int64); j=j[validlist[r][j]]
                assert len(j)>0 and np.all(j<80*N//100)
                gid=j+rec['global_base']; ids.append(gid); ys.append(ylist[r][j]); group_lengths.append(len(j))
                if region=='fit':recording_groups[r]=gid
                np.save(manifest/f'{dep}_r{r}_{region}_targets.npy',j)
            regions[region]=np.concatenate(ids); labels[region]=np.concatenate(ys)
            np.save(manifest/f'{dep}_{region}_ids.npy',regions[region])
            np.save(local/f'{dep}_{region}_labels.npy',labels[region])
            dep_counts[region]={'total':len(regions[region]),'per_recording':group_lengths}
            if region in ('dev','eval'):
                for name in cache_sets:cache_sets[name].append(regions[region])
        for s in SEEDS:
            rng=np.random.Generator(np.random.PCG64(s+400000+10000*d)); batches=np.empty((5000,128),dtype=np.int64)
            for step in range(5000):
                for pos in range(128):
                    r=int(rng.integers(5)); g=recording_groups[r]; batches[step,pos]=g[int(rng.integers(len(g)))]
            np.save(manifest/f'{dep}_seed{s}_minibatches.npy',batches)
            used=np.unique(batches); cache_sets['Pretrained'].append(used); cache_sets[f'Random_{s}'].append(used)
        counts[dep]=dep_counts
    cache_counts={}
    for name,lists in cache_sets.items():
        ids=np.unique(np.concatenate(lists)); np.save(manifest/f'{name}_cache_ids.npy',ids)
        cache_counts[name]=len(ids)
    checkpoint_bytes=90*50*(3*31171*4+40000)
    dev_prediction_bytes=sum(counts[f'D{q}']['dev']['total'] for q in (50,60,70))*30*50*3*4
    feature_bytes=sum(cache_counts.values())*2*3*768*4
    projected=feature_bytes+checkpoint_bytes+dev_prediction_bytes+2_000_000_000
    free=shutil.disk_usage(BASE).free
    origin={'protocol_sha256':PIN,'source_registration_sha256':sha(registration),'recordings':records,'counts':counts,
            'seeds':list(SEEDS),'deployments':['D50','D60','D70'],'arms':['Raw','Random-H','Random-Q','Pretrained-H','Pretrained-Q'],
            'LRs':[.001,.003],'updates_per_candidate':5000,'batch_size':128,'all_valid_origins':True,'subsampling':False,
            'cache_origin_counts':cache_counts,'cache_note':'All dev/eval plus actual registered sampled fit origins; unused fit rows remain fully eligible for the frozen sampler',
            'resource_projection':{'feature_float32_bytes':feature_bytes,'development_prediction_bytes':dev_prediction_bytes,
                  'checkpoint_allowance_bytes':checkpoint_bytes,'other_allowance_bytes':2_000_000_000,
                  'projected_new_bytes':projected,'free_bytes_before_execution':free,'remaining_after_projection_bytes':free-projected},
            'preparation_seconds':time.perf_counter()-start,'training_started':False}
    dump(manifest/'data_origins.json',origin)
    hashes={p.name:sha(p) for p in manifest.iterdir() if p.is_file()}
    dump(run/'manifest_lock.json',{'protocol_sha256':PIN,'manifests':hashes,'prepared_before_any_training':True,
                                  'preparation_script_sha256':sha(__file__),'derived_data_files':{p.name:sha(p) for p in local.iterdir() if p.is_file()}})
    dump(run/'status.json',{'stage':'manifests_frozen','training_started':False,'manifest_lock_sha256':sha(run/'manifest_lock.json'),
                           'resource_projection':origin['resource_projection']})
    print(json.dumps(origin,indent=2),flush=True)
    if free-projected<3_000_000_000:
        raise RuntimeError('Insufficient conservative disk headroom; no training started. Review resources without changing protocol.')

if __name__=='__main__':main()
