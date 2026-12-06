"""Read-only full-run orchestration/data/metric checks; no optimizer steps."""
from pathlib import Path
import json,itertools
import run_benchmark as B
B.torch.set_num_threads(4)
checks={}
plan=B.registered_plan();actual={(r['arm'],r['deployment'],r['seed'],r['lr']) for r in plan}
checks['exact_90_candidate_matrix']=len(plan)==90 and actual==set(itertools.product(B.ARMS,B.DEPS,B.SEEDS,B.LRS))
checks['every_candidate_5000_updates']=all(r['updates']==5000 for r in plan)
cfg=B.StorageConfig.load();B.StorageGuard(cfg).require_ready()
origin=json.loads((cfg.manifest_directory/'data_origins.json').read_text());data=B.Data(cfg,origin)
blocked=False
try:data.labels('D50','eval')
except B.StorageBlocked:blocked=True
checks['evaluation_labels_blocked_before_selection']=blocked and not data.supervision_reads
for dep in B.DEPS:
    for d,seed in enumerate(B.SEEDS):
        batches=B.np.load(cfg.manifest_directory/f'{dep}_seed{seed}_minibatches.npy',mmap_mode='r')
        lookup=data.fit_lookup(dep)
        checks[f'{dep}_{seed}_all_640000_draws_fit_only']=bool(B.np.all(lookup[batches]>=0))
        rng=B.np.random.Generator(B.np.random.PCG64(seed+400000+10000*B.DEPS.index(dep)))
        groups=[data.ids[(dep,'fit')][data.rid(data.ids[(dep,'fit')])==r] for r in range(5)]
        sample=[]
        for _ in range(256):
            r=int(rng.integers(5));g=groups[r];sample.append(g[int(rng.integers(len(g)))])
        checks[f'{dep}_{seed}_registered_rng_prefix']=bool(B.np.array_equal(B.np.array(sample).reshape(2,128),batches[:2]))
for tag in ('Pretrained','Random_42','Random_123','Random_2026'):
    cache=B.np.load(cfg.manifest_directory/f'{tag}_cache_ids.npy')
    checks[tag+'_strictly_sorted_cache_ids']=bool(B.np.all(B.np.diff(cache)>0))
    for dep in B.DEPS:
        for region in ('dev','eval'):
            ids=data.ids[(dep,region)];pos=B.np.searchsorted(cache,ids)
            checks[f'{tag}_{dep}_{region}_complete_coverage']=bool(B.np.all(pos<len(cache)) and B.np.array_equal(cache[pos],ids))
    seeds=B.SEEDS if tag=='Pretrained' else (int(tag.split('_')[1]),)
    for dep in B.DEPS:
        for seed in seeds:
            draws=B.np.load(cfg.manifest_directory/f'{dep}_seed{seed}_minibatches.npy').reshape(-1)
            pos=B.np.searchsorted(cache,draws)
            checks[f'{tag}_{dep}_{seed}_all_training_draws_cached']=bool(B.np.all(pos<len(cache)) and B.np.array_equal(cache[pos],draws))
fixture=B.np.load(B.SMOKE/'results/2026-11-07_v1/predictions/Pretrained-Q_lr0.003_step200.npz')
_,m,_,_=B.V.metrics(fixture['raw'],fixture['target'],fixture['recording_id'])
ref=B.independent_vector_metrics(fixture['raw'],fixture['target'],fixture['recording_id'])
checks['independent_full_runner_metrics_match_saved_smoke']=all(abs(m[k]-v)<1e-8 for k,v in ref.items())
checks['float32_shard_limit']=B.ROWS_PER_SHARD*2*3*768*4+512<cfg.maximum_shard_bytes
checks['frozen_protocol']=B.sha_stream(B.PROTOCOL)==B.PIN
report={'passed':all(checks.values()),'checks':checks,'checks_count':len(checks),'training_started':False,'optimizer_updates':0}
p=B.BASE/'runs'/cfg.run_id/'runner_validation.json';p.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'checks_count':len(checks),'passed':all(checks.values()),'failed':[k for k,v in checks.items() if not v],'training_started':False},indent=2))
raise SystemExit(0 if all(checks.values()) else 1)
