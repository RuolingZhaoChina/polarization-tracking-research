"""Experiment 34: saved-artifact diagnostics only. No Torch/Chronos or model forward pass.
Requires numpy and matplotlib. Run in a fresh output directory at this repository depth.
"""
from pathlib import Path
import ast,collections,csv,ctypes,hashlib,io,itertools,json,math,os,pickle,shutil,sys,time,traceback,zipfile
from types import SimpleNamespace
BASE=Path(__file__).resolve().parent;ROOT=BASE.parents[1];PERSONAL=ROOT/'zhaoruoling-results';ADAPTER=PERSONAL/'02_adapter_head';FULL=ADAPTER/'33_full_benchmark';RUN=FULL/'runs/2026-11-07_v1';EXEC=RUN/'execution_publication_recovery_20261119_v1';MAN=RUN/'manifests';LOCAL=FULL/'.local/2026-11-07_v1'
os.environ['MPLCONFIGDIR']=str(BASE/'.plot_config')
import numpy as np
START=time.perf_counter();SOURCES={};CHECKS={};EVIDENCE=[]
class Counters(ctypes.Structure):
 _fields_=[('cb',ctypes.c_uint32),('faults',ctypes.c_uint32)]+[(x,ctypes.c_size_t) for x in ('peak','rss','qpp','qp','qnp','qn','pf','peakpf')]
def memory():
 c=Counters();c.cb=ctypes.sizeof(c);f=ctypes.windll.psapi.GetProcessMemoryInfo;f.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_uint32]
 assert f(ctypes.c_void_p(-1),ctypes.byref(c),c.cb);return c
def guard():
 assert memory().rss<384*1024**2,'Analysis RSS exceeds 384 MiB'
 for d in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):assert shutil.disk_usage(d).free>=10_000_000_000,'Disk reserve'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def src(p,h=None):
 p=Path(p).resolve()
 if str(p) not in SOURCES:SOURCES[str(p)]={'bytes':p.stat().st_size,'sha256':sha(p)}
 if h:assert SOURCES[str(p)]['sha256'].lower()==h.lower(),str(p)
 return p
def js(p):return json.loads(src(p).read_text(encoding='utf-8-sig'))
def txt(p):return src(p).read_text(encoding='utf-8-sig')
def mm(p):return np.load(src(p),allow_pickle=False,mmap_mode='r')
def close(a):
 if getattr(a,'_mmap',None) is not None:a._mmap.close()
def csvout(name,rows):
 rows=list(rows)
 if not rows:return
 with (BASE/'tables'/name).open('x',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def dump(name,x):
 with (BASE/name).open('x',encoding='utf-8') as f:json.dump(x,f,indent=2,allow_nan=False)
def angles(p,y,method='original'):
 p=np.asarray(p,dtype=np.float64);y=np.asarray(y,dtype=np.float64);pn=np.linalg.norm(p,axis=1);yn=np.linalg.norm(y,axis=1)
 assert np.all(pn>1e-8) and np.isfinite(p).all() and np.isfinite(y).all()
 u=p/pn[:,None]
 if method=='original':return np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i',u,y),-1,1)))
 y=y/yn[:,None]
 if method=='atan2':return np.degrees(np.arctan2(np.linalg.norm(np.cross(u,y),axis=1),np.einsum('ij,ij->i',u,y)))
 return np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i',u,y),-1,1)))
def issue(name,verdict,evidence,limits=''):
 EVIDENCE.append(dict(potential_issue=name,verdict=verdict,evidence=evidence,limitations=limits))

# A restricted checkpoint inspector returns tensor descriptors, not Torch tensors.
# It cannot import arbitrary pickle classes, construct models, or run inference.
class Storage:
 def __init__(self,key,dtype,size):self.key,self.dtype,self.size=key,dtype,size
class Tensor:
 def __init__(self,storage,offset,size,stride,*args):self.storage,self.offset,self.size,self.stride=storage,offset,tuple(size),tuple(stride)
def rebuild_tensor(*args):return Tensor(*args)
class SafeCheckpointUnpickler(pickle.Unpickler):
 def find_class(self,module,name):
  if (module,name)==('collections','OrderedDict'):return collections.OrderedDict
  if (module,name)==('torch._utils','_rebuild_tensor_v2'):return rebuild_tensor
  if module=='torch' and name in ('FloatStorage','LongStorage','ByteStorage','DoubleStorage','IntStorage'):
   return {'FloatStorage':'<f4','LongStorage':'<i8','ByteStorage':'u1','DoubleStorage':'<f8','IntStorage':'<i4'}[name]
  raise pickle.UnpicklingError('Unapproved pickle class: '+module+'.'+name)
 def persistent_load(self,pid):
  assert pid[0]=='storage' and len(pid)==5
  return Storage(str(pid[2]),pid[1],int(pid[4]))
def inspect_checkpoint(path):
 with zipfile.ZipFile(src(path)) as z:
  pkl=next(n for n in z.namelist() if n.endswith('/data.pkl'));assert z.getinfo(pkl).file_size<2*1024**2
  state=SafeCheckpointUnpickler(io.BytesIO(z.read(pkl))).load();prefix=pkl.rsplit('/',1)[0]
  def tensor(x):
   assert isinstance(x,Tensor)
   data=z.read(prefix+'/data/'+x.storage.key);a=np.frombuffer(data,dtype=x.storage.dtype)
   assert a.size==x.storage.size
   size=int(np.prod(x.size)) if x.size else 1
   out=a[x.offset:x.offset+size].reshape(x.size)
   expected=[];step=1
   for n in reversed(x.size):expected.insert(0,step);step*=n
   assert tuple(expected)==x.stride or not x.size
   return out
  head=state['head_state_dict'];shapes={k:list(v.size) for k,v in head.items()};num=sum(int(np.prod(v.size)) for v in head.values())
  finite=all(np.isfinite(tensor(v)).all() for v in head.values());opt=state['optimizer_state_dict'];groups=opt['param_groups'];assert len(groups)==1
  g=groups[0];steps=[];moments_finite=True;moments_shape=True
  for parameter_id,v in zip(g['params'],head.values()):
   o=opt['state'][parameter_id];steps.append(float(tensor(o['step'])));moments_finite &= bool(np.isfinite(tensor(o['exp_avg'])).all() and np.isfinite(tensor(o['exp_avg_sq'])).all());moments_shape &= o['exp_avg'].size==o['exp_avg_sq'].size==v.size
  return dict(update=int(state['update']),candidate=state['candidate'],protocol_sha256=state['protocol_sha256'],minibatch_manifest_sha256=state['minibatch_manifest_sha256'],initial_head_digest=state['initial_head_digest'],head_parameter_count=num,head_shapes=shapes,head_finite=finite,optimizer_step_min=min(steps),optimizer_step_max=max(steps),optimizer_moments_finite=moments_finite,optimizer_shapes_match=moments_shape,optimizer={k:v for k,v in g.items() if k!='params'},rng_state_present='rng_state' in state)


def audit_source_and_indices(origin,lock):
 files=[FULL/'prepare.py',FULL/'run_benchmark.py',FULL/'resume_20261113.py',ADAPTER/'33_training_smoke/33_training_smoke.py',ADAPTER/'33_localfirst/localfirst_runner.py',ADAPTER/'33_localfirst/continuation_20261118_v1/continuation.py',ADAPTER/'33_localfirst/publication_recovery_20261119_v1/publication_continuation.py']
 code={p.name:txt(p) for p in files};runner=code['run_benchmark.py'];prepare=code['prepare.py']
 assert 'data[k:k+len(items),0]=E[:,:,3,:].numpy()' in runner and 'data[k:k+len(items),1]=E[:,:,5,:].numpy()' in runner
 assert "token=0 if arm.endswith('-H') else 1" in runner and 'self.maps[shard][pos[mask]%ROWS_PER_SHARD,token]' in runner
 assert 'np.searchsorted(self.cache_ids,ids)' in runner and 'np.array_equal(self.cache_ids[pos],ids)' in runner
 assert 'ys.append(ylist[r][j])' in prepare and 'self.txp[ids[:,None]+np.arange(-64,0)[None,:]]' in runner
 assert 'head=initial_head(arm,seed)' in runner and 'reduction=\'mean\'' in runner
 for p in files:
  for n,line in enumerate(code[p.name].splitlines(),1):
   if any(s in line for s in ('np.arange(-64,0)','ylist[r][j]','E[:,:,3,:]','E[:,:,5,:]','token=0 if','pos[mask]%ROWS_PER_SHARD','def choose','for lr in LRS','head=initial_head','scores=[]','AdamW(')):
    with (BASE/'SOURCE_TRACE.txt').open('a',encoding='utf-8') as out:out.write(f'{p.relative_to(ROOT)}:{n}: {line.strip()}\n')
 index=js(EXEC/'Pretrained_cache_index.json');ids=mm(MAN/'Pretrained_cache_ids.npy');assert len(ids)==index['row_count'] and np.all(np.diff(ids)>0)
 assert index['token_order']==['H','Q'] and index['shape_per_row']==[2,3,768] and index['channel_order']==['S1','S2','S3'] and index['rows_per_shard']==4096
 assert index['origin_manifest_sha256']==lock['manifests']['Pretrained_cache_ids.npy']
 coverage=[]
 for dep in ('D50','D60','D70'):
  a=mm(MAN/f'{dep}_dev_ids.npy');pos=np.searchsorted(ids,a);assert np.array_equal(ids[pos],a);shard=pos//4096;row=pos%4096
  assert np.array_equal(shard*4096+row,pos) and np.max(shard)<len(index['shards'])
  coverage.append(dict(deployment=dep,n_dev_ids=len(a),unique_ids=len(np.unique(a)),all_in_pretrained_cache=True,minimum_shard=int(min(shard)),maximum_shard=int(max(shard)),mapping_reconstructs_original_positions=True));close(a)
 # Synthetic slot sentinels test mapping/order at shard boundaries without reading features.
 q=np.array([8192,4095,0,4096,12287,17,8191]);sentinel=np.arange(12288*2,dtype=np.int64).reshape(3,4096,2)
 for token in (0,1):assert np.array_equal(sentinel[q//4096,q%4096,token],q*2+token)
 close(ids);csvout('representation_index_coverage.csv',coverage)
 old_checks=js(ADAPTER/'33_chronos2_feasibility/smoke_results/2026-11-07_v1/checks.json');assert all(x['passed'] for x in old_checks)
 full_checks=js(EXEC/'validation_checks.json');assert all(x['passed'] for x in full_checks)
 selected=[x for x in full_checks if any(s in x['check'] for s in ('Pretrained_backbone_unchanged','Pretrained_frozen_eval','pretrained_registered_digest','Pretrained_no_backbone_gradients'))]
 dump('REPRESENTATION_EVIDENCE.json',dict(cache_metadata={k:v for k,v in index.items() if k!='shards'},past_feasibility_checks=len(old_checks),past_full_checks=len(full_checks),relevant_recorded_full_checks=selected,feature_values_read=0,limits='Static code/metadata/ID checks and synthetic sentinels cannot independently prove every historical cached H value or its extraction. No model forward passes or feature recomputation authorized.'))
 issue('Representation H/Q slot and origin indexing','PARTIALLY VERIFIED','Code maps encoder token3 to H cache slot0, token5 to Q slot1; metadata agrees; every dev origin maps uniquely and synthetic boundary/reordering sentinels pass. Historical validation records pass.','No full-cache semantic parity or fresh native extraction was performed; a latent semantic cache bug cannot be ruled out solely from metadata.')
 CHECKS['source_and_index_mapping']=True
 return code,index

def audit_selection(completed,selected,lock):
 curves=[];audit=[];checkpoint_meta=[];training=[];metric_locations=[]
 groups=[(d,s) for d in ('D50','D60','D70') for s in (42,123,2026) if all(any(x['arm']==a and x['deployment']==d and x['seed']==s for x in selected) for a in ('Raw','Pretrained-H'))]
 assert len(groups)==7
 for dep,seed in groups:
  for arm in ('Raw','Pretrained-H'):
   saved=next(x for x in selected if x['arm']==arm and x['deployment']==dep and x['seed']==seed);scores=[];initial=[]
   for lr in (.001,.003):
    c=next(x for x in completed if x['arm']==arm and x['deployment']==dep and x['seed']==seed and x['lr']==lr);initial.append(c['initial_head_digest'])
    log=src(c['training_log']['path'],c['training_log']['sha256'])
    with log.open(newline='') as f:updates=list(csv.DictReader(f))
    assert [int(x['update']) for x in updates]==list(range(1,5001))
    losses=np.array([float(x['coordinate_mse']) for x in updates]);grads=np.array([float(x['gradient_norm_after_clip']) for x in updates]);assert np.isfinite(losses).all() and np.isfinite(grads).all() and np.max(grads)<=1.00001
    training.append(dict(arm=arm,deployment=dep,seed=seed,lr=lr,first100_mean_coordinate_mse=float(np.mean(losses[:100])),last100_mean_coordinate_mse=float(np.mean(losses[-100:])),last_update_coordinate_mse=float(losses[-1]),clipped_updates=sum(float(x['gradient_norm_before_clip'])>1 for x in updates),selected_lr=(lr==saved['lr']),selected_checkpoint_last100_mean_training_mse=float(np.mean(losses[max(0,saved['update']-100):saved['update']]))))
    for step in range(100,5001,100):
     filename=f'step{step:04d}_dev_metrics.json'
     possible=[log.parent/filename,FULL/'.local/localfirst/2026-11-07_v1/originals/logs/2026-11-07_v1'/c['candidate']/filename,Path(os.environ['LOCALAPPDATA'])/'FiO-Polarization-Research/Experiment-33/local-primary/2026-11-07_v1/primary/logs'/c['candidate']/filename]
     existing=list(dict.fromkeys(x.resolve() for x in possible if x.is_file()))
     assert existing,'Missing preserved checkpoint score: '+c['candidate']+'/'+filename
     if len(existing)>1:assert len({sha(x) for x in existing})==1,'Conflicting preserved metric copies'
     f=existing[0];metric_locations.append(dict(candidate=c['candidate'],update=step,resolved_path=str(f),fallback_to_historical=(not (log.parent/filename).is_file()),available_identical_copies=len(existing)))
     j=js(f);a=j['aggregate']
     assert (a['arm'],a['deployment'],a['seed'],a['lr'],a['update'])==(arm,dep,seed,lr,step)
     assert a['invalid_count']==0 and len(j['per_recording'])==5
     assert sum(x['n'] for x in j['per_recording'])==a['n']
     assert abs(np.mean([x['mean_angle_deg'] for x in j['per_recording']])-a['macro_mean_angle_deg'])<1e-10
     row=dict(arm=arm,deployment=dep,seed=seed,lr=lr,update=step,macro_mean_deg=a['macro_mean_angle_deg'],macro_recording_p95_deg=a['macro_avg_recording_p95_deg'],macro_raw_mse=a['macro_raw_mse'],n=a['n'])
     scores.append(row);curves.append(row)
   assert initial[0]==initial[1]
   best=min(scores,key=lambda x:(x['macro_mean_deg'],x['macro_recording_p95_deg'],x['lr'],x['update']))
   assert (best['lr'],best['update'])==(saved['lr'],saved['update'])
   assert abs(best['macro_mean_deg']-saved['macro_mean_angle_deg'])<1e-10
   audit.append(dict(arm=arm,deployment=dep,seed=seed,score_records=len(scores),selected_lr=saved['lr'],selected_update=saved['update'],reconstructed_lr=best['lr'],reconstructed_update=best['update'],matches=True,initial_states_same_across_LRs=True))
   cp=src(saved['checkpoint']['path'],saved['checkpoint']['sha256']);meta=inspect_checkpoint(cp)
   assert meta['candidate']['arm']==arm and meta['candidate']['deployment']==dep and meta['candidate']['seed']==seed and meta['candidate']['lr']==saved['lr']
   assert meta['update']==saved['update'] and meta['protocol_sha256']==lock['protocol_sha256'] and meta['minibatch_manifest_sha256']==lock['manifests'][f'{dep}_seed{seed}_minibatches.npy']
   assert meta['head_parameter_count']==(31171 if arm=='Raw' else 31075) and meta['head_finite'] and meta['optimizer_moments_finite'] and meta['optimizer_shapes_match']
   assert meta['optimizer_step_min']==meta['optimizer_step_max']==saved['update']
   opt=meta['optimizer'];assert opt['lr']==saved['lr'] and opt['weight_decay']==1e-4 and opt['eps']==1e-8 and tuple(opt['betas'])==(.9,.999) and opt['foreach'] is False and opt['fused'] is False
   checkpoint_meta.append(dict(arm=arm,deployment=dep,seed=seed,path=str(cp),**meta))
   print(f'Selection/checkpoint {arm} {dep} seed{seed}: all100 score records and saved optimizer metadata agree',flush=True)
 csvout('metric_file_locations.csv',metric_locations);CHECKS['historical_metric_path_resolutions']=sum(x['fallback_to_historical'] for x in metric_locations);csvout('selection_reconstruction.csv',audit);csvout('all_saved_learning_curves.csv',curves);csvout('training_log_diagnostics.csv',training);dump('CHECKPOINT_METADATA.json',checkpoint_meta)
 issue('Checkpoint/LR selection and unequal search budgets','PASS','Rebuilt all14 selections from 1,400 saved score records; each group/arm has both LRs and50 checkpoints. Exact selected LR/update and ranking agree.','Development scores remain selection-biased; passed selection logic does not produce held-out evidence.')
 issue('Wrong checkpoint, architecture or optimizer state','PASS','All14 checkpoint descriptors match arm/deployment/seed/update and sampler hash; exact31,171/31,075 parameter counts, finite weights/moments, registered AdamW settings and optimizer step counts. No model was instantiated.','No fresh checkpoint-to-prediction forward parity is permitted; prior reload-parity records are historical evidence.')
 CHECKS['selection_score_records']=len(curves);CHECKS['all14_selections_reconstructed']=True;CHECKS['checkpoint_metadata_passed']=True
 return groups,curves,training


def numerical_diagnostics(groups,selected,origin,lock):
 metric=[];record=[];normrows=[];lags=[];perms=[];alignment=[];decomposition=[];overlaps=[];seams=[];normangle=[]
 choices={(x['arm'],x['deployment'],x['seed']):x for x in selected}
 max_metric_diff=0.;max_norm_effect=0.;max_scale_effect=0.;max_y_norm_error=0.
 for dep in ('D50','D60','D70'):
  ids=mm(MAN/f'{dep}_dev_ids.npy');truth=mm(LOCAL/f'{dep}_dev_labels.npy')
  source_hash=lock['derived_data_files'][f'{dep}_dev_labels.npy'];assert SOURCES[str((LOCAL/f'{dep}_dev_labels.npy').resolve())]['sha256']==source_hash
  start=0
  for r in origin['recordings']:
   targets=mm(MAN/f'{dep}_r{r["r"]}_dev_targets.npy');q=int(dep[1:]);C=q*r['N']//100;A=4*C//5;n=len(targets)
   assert np.array_equal(ids[start:start+n],targets+r['global_base']) and np.all((targets>=A)&(targets<C)) and np.all(np.diff(targets)>0)
   # The history-address calculation needs no TXP value access.
   endpoints=(targets+r['global_base'])-1;beginnings=(targets+r['global_base'])-64
   assert np.all(endpoints-r['global_base']==targets-1) and np.all(beginnings>=r['global_base'])
   alignment.append(dict(deployment=dep,recording=r['recording'],n=n,first_target=int(targets[0]),last_target=int(targets[-1]),expected_lower=A,expected_upper_exclusive=C,history_last_is_target_minus1=True,global_id_alignment=True))
   start+=n;close(targets)
  assert start==len(ids)==len(truth);close(ids);close(truth)
 # Same stored label values on overlapping dev intervals across expanding deployments.
 for d1,d2 in (('D50','D60'),('D60','D70')):
  a=mm(MAN/f'{d1}_dev_ids.npy');b=mm(MAN/f'{d2}_dev_ids.npy');common,ia,ib=np.intersect1d(a,b,return_indices=True);y1=mm(LOCAL/f'{d1}_dev_labels.npy');y2=mm(LOCAL/f'{d2}_dev_labels.npy');assert np.array_equal(y1[ia],y2[ib]);overlaps.append(dict(deployment1=d1,deployment2=d2,overlapping_targets=len(common),labels_byte_identical=True));close(a);close(b);close(y1);close(y2)
 for dep,seed in groups:
  ymap=mm(LOCAL/f'{dep}_dev_labels.npy');start=0;errors={};mse={};parts={};allnorm={}
  # Validate that every stored fitting draw is inside the fitting IDs. No sampler changes.
  batch=mm(MAN/f'{dep}_seed{seed}_minibatches.npy');fit=mm(MAN/f'{dep}_fit_ids.npy');pos=np.searchsorted(fit,batch);assert np.all(pos<len(fit)) and np.array_equal(fit[pos],batch);close(fit);close(batch)
  targets_by=[mm(MAN/f'{dep}_r{r["r"]}_dev_targets.npy') for r in origin['recordings']]
  for arm in ('Raw','Pretrained-H'):
   sel=choices[(arm,dep,seed)];pred=mm(src(sel['development_predictions']['path'],sel['development_predictions']['sha256']));assert pred.shape==ymap.shape
   allerr=[];allmse=[];allnorm[arm]=[];pieces=[];start=0
   for r,targets in zip(origin['recordings'],targets_by):
    n=len(targets);p=np.array(pred[start:start+n],dtype=np.float64);y=np.array(ymap[start:start+n],dtype=np.float64);start+=n;guard()
    pn=np.linalg.norm(p,axis=1);yn=np.linalg.norm(y,axis=1);unit=p/pn[:,None];ynunit=y/yn[:,None]
    assert np.all(pn>1e-8) and np.isfinite(p).all() and np.isfinite(y).all();max_y_norm_error=max(max_y_norm_error,float(np.max(abs(yn-1))))
    e=angles(p,y);robust=angles(p,y,'atan2');fully_normalized=angles(p,y,'normalize_both')
    dn=float(np.max(abs(e-fully_normalized)));max_norm_effect=max(max_norm_effect,dn)
    scale=max(float(np.max(abs(angles(p[::37]*s,y[::37])-e[::37]))) for s in (.1,10));max_scale_effect=max(max_scale_effect,scale)
    squared=np.mean((p-y)**2,axis=1);allerr.append(e);allmse.append(squared);allnorm[arm].append(pn);pieces.append((p,y))
    rd=dict(arm=arm,deployment=dep,seed=seed,recording=r['recording'],offset_nm=r['offset_nm'],n=n,mean_deg=float(np.mean(e)),p95_deg=float(np.quantile(e,.95)),atan2_mean_deg=float(np.mean(robust)),normalize_both_max_change_deg=dn,raw_mse=float(np.mean(squared)),target_norm_max_abs_error=float(np.max(abs(yn-1))))
    record.append(rd)
    normrows.append(dict(arm=arm,deployment=dep,seed=seed,offset_nm=r['offset_nm'],n=n,norm_min=float(np.min(pn)),norm_p01=float(np.quantile(pn,.01)),norm_median=float(np.median(pn)),norm_p95=float(np.quantile(pn,.95)),norm_max=float(np.max(pn)),fraction_norm_below01=float(np.mean(pn<.1)),fraction_norm_below05=float(np.mean(pn<.5)),nearzero_invalid_count=int(np.sum(pn<=1e-8))))
    # Exact coordinate-loss decomposition with true stored target norms.
    cosine=np.einsum('ij,ij->i',unit,ynunit);radial=(pn-yn)**2/3;directional=2*pn*yn*(1-cosine)/3
    assert np.max(abs(radial+directional-squared))<1e-12
    decomposition.append(dict(arm=arm,deployment=dep,seed=seed,offset_nm=r['offset_nm'],coordinate_mse=float(np.mean(squared)),radial_mse_term=float(np.mean(radial)),directional_mse_term=float(np.mean(directional)),prediction_direction_dispersion=1-float(np.linalg.norm(np.mean(unit,axis=0))),target_direction_dispersion=1-float(np.linalg.norm(np.mean(ynunit,axis=0)))))
    for bin_index in range(10):
     quant=np.quantile(pn,np.linspace(0,1,11));mask=(pn>=quant[bin_index]) & ((pn<=quant[bin_index+1]) if bin_index==9 else pn<quant[bin_index+1])
     if mask.any():normangle.append(dict(arm=arm,deployment=dep,seed=seed,offset_nm=r['offset_nm'],norm_decile=bin_index,n=int(np.sum(mask)),median_norm=float(np.median(pn[mask])),mean_angle_deg=float(np.mean(e[mask]))))
    # Common interior for all lags; positive lag pairs stored p[j] with existing y[j+lag].
    margin=128;assert n>2*margin
    for lag in (-128,-64,-16,-2,-1,0,1,2,16,64,128):
     lagerr=angles(p[margin:n-margin],y[margin+lag:n-margin+lag])
     lags.append(dict(arm=arm,deployment=dep,seed=seed,offset_nm=r['offset_nm'],lag_rows=lag,n=n-2*margin,mean_deg=float(np.mean(lagerr))))
    for perm in itertools.permutations((0,1,2)):
     perr=angles(p[:,perm],y)
     perms.append(dict(arm=arm,deployment=dep,seed=seed,offset_nm=r['offset_nm'],permutation=''.join(str(v+1) for v in perm),mean_deg=float(np.mean(perr)),n=n))
    # Shard-boundary proximity is computed from IDs only, not cached feature values.
    cache=mm(MAN/'Pretrained_cache_ids.npy');position=np.searchsorted(cache,targets+r['global_base']);rem=position%4096;near=(rem<16)|(rem>=4080);close(cache)
    seams.append(dict(arm=arm,deployment=dep,seed=seed,offset_nm=r['offset_nm'],near_shard_boundary_n=int(np.sum(near)),near_shard_boundary_mean_deg=float(np.mean(e[near])) if near.any() else None,interior_mean_deg=float(np.mean(e[~near])),boundary_width_rows=16))
   macro=float(np.mean([float(np.mean(v)) for v in allerr]));mp95=float(np.mean([float(np.quantile(v,.95)) for v in allerr]));diff=max(abs(macro-sel['macro_mean_angle_deg']),abs(mp95-sel['macro_avg_recording_p95_deg']));max_metric_diff=max(max_metric_diff,diff);assert diff<1e-8
   errors[arm]=np.concatenate(allerr);mse[arm]=np.concatenate(allmse);parts[arm]=pieces
   metric.append(dict(arm=arm,deployment=dep,seed=seed,macro_mean_deg=macro,macro_p95_deg=mp95,pooled_mean_deg=float(np.mean(errors[arm])),pooled_p95_deg=float(np.quantile(errors[arm],.95)),macro_raw_mse=float(np.mean([float(np.mean(v)) for v in allmse])),minimum_prediction_norm=min(float(v.min()) for v in allnorm[arm]),saved_metric_max_difference_deg=diff))
   close(pred)
  for a in targets_by:close(a)
  close(ymap)
  print(f'Numerical diagnostics {dep} seed{seed}: saved metrics match, no zero/nonfinite predictions',flush=True)
 csvout('metric_recomputation.csv',metric);csvout('per_recording_diagnostics.csv',record);csvout('prediction_norms.csv',normrows);csvout('lag_sensitivity.csv',lags);csvout('channel_permutation_sensitivity.csv',perms);csvout('coordinate_mse_decomposition.csv',decomposition);csvout('norm_angle_deciles.csv',normangle);csvout('shard_boundary_diagnostics.csv',seams);csvout('target_and_history_alignment.csv',alignment);csvout('cross_deployment_label_consistency.csv',overlaps)
 CHECKS['numerical']=dict(max_saved_metric_difference_deg=max_metric_diff,max_normalize_both_pointwise_effect_deg=max_norm_effect,max_positive_scaling_effect_deg=max_scale_effect,max_target_unit_norm_error=max_y_norm_error,nearzero_or_nonfinite_predictions=0,checked_predictions=sum(r['n'] for r in record),no_new_model_predictions=True)
 issue('Wrong development subset, duplicate rows, recording mixing or fit/dev boundary','PASS','All three deployment ID/target lists match ordered label rows and integer boundaries; target histories end at j−1 without crossing recording starts. Every stored minibatch target is in the fitting manifest.','Original MAT-to-label correspondence is supported by pinned preparation code/hash provenance, not freshly reloaded raw recordings.')
 issue('Degrees/radians, angular formula, clipping or pooled/macro aggregation','PASS',f'Original selected mean/P95 reproduced to {max_metric_diff:.3g} degrees, known-angle tests included, macro and pooled kept distinct.','Development selection optimism remains; this is not deployment evaluation.')
 issue('Prediction normalization or near-zero/nonfinite outputs','PASS',f'No invalid vectors; positive-scaling invariance max difference {max_scale_effect:.3g} degrees. Renormalizing stored labels changes individual angles by at most {max_norm_effect:.6g} degrees.','Small target float32 norm rounding exists; report its measured effect rather than replacing original scores.')
 return metric,record,normrows,lags,perms,decomposition,normangle,seams

def summarize_and_plot(groups,curves,training,diagnostics):
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none'})
 metrics,records,norms,lags,perms,decomp,normangle,seams=diagnostics
 def save(fig,name):
  fig.tight_layout();fig.savefig(BASE/'figures'/f'{name}.png',dpi=170);fig.savefig(BASE/'figures'/f'{name}.svg');plt.close(fig);guard()
 lagmacro=[];permmacro=[];lagbest=[];permbest=[]
 for dep,seed in groups:
  for arm in ('Raw','Pretrained-H'):
   for lag in (-128,-64,-16,-2,-1,0,1,2,16,64,128):
    a=[r['mean_deg'] for r in lags if (r['deployment'],r['seed'],r['arm'],r['lag_rows'])==(dep,seed,arm,lag)];assert len(a)==5
    lagmacro.append(dict(deployment=dep,seed=seed,arm=arm,lag_rows=lag,macro_mean_deg=float(np.mean(a))))
   group=[r for r in lagmacro if (r['deployment'],r['seed'],r['arm'])==(dep,seed,arm)];zero=next(r['macro_mean_deg'] for r in group if r['lag_rows']==0);best=min(group,key=lambda r:r['macro_mean_deg'])
   lagbest.append(dict(deployment=dep,seed=seed,arm=arm,zero_lag_common_interior_macro_deg=zero,best_posthoc_lag=best['lag_rows'],best_posthoc_macro_deg=best['macro_mean_deg'],largest_diagnostic_improvement_deg=zero-best['macro_mean_deg'],posthoc_not_corrected_performance=True))
   for perm in itertools.permutations((0,1,2)):
    name=''.join(str(v+1) for v in perm);a=[r['mean_deg'] for r in perms if (r['deployment'],r['seed'],r['arm'],r['permutation'])==(dep,seed,arm,name)];assert len(a)==5
    permmacro.append(dict(deployment=dep,seed=seed,arm=arm,permutation=name,macro_mean_deg=float(np.mean(a))))
   group=[r for r in permmacro if (r['deployment'],r['seed'],r['arm'])==(dep,seed,arm)];identity=next(r['macro_mean_deg'] for r in group if r['permutation']=='123');best=min(group,key=lambda r:r['macro_mean_deg'])
   permbest.append(dict(deployment=dep,seed=seed,arm=arm,identity_macro_deg=identity,best_posthoc_permutation=best['permutation'],best_posthoc_macro_deg=best['macro_mean_deg'],largest_diagnostic_improvement_deg=identity-best['macro_mean_deg'],posthoc_not_corrected_performance=True))
 csvout('lag_sensitivity_macro.csv',lagmacro);csvout('lag_diagnostic_summary.csv',lagbest);csvout('channel_permutation_macro.csv',permmacro);csvout('permutation_diagnostic_summary.csv',permbest)
 largestlag=max(r['largest_diagnostic_improvement_deg'] for r in lagbest if r['arm']=='Pretrained-H');largestperm=max(r['largest_diagnostic_improvement_deg'] for r in permbest if r['arm']=='Pretrained-H')
 issue('One-step/patch-size temporal shift','DIAGNOSTIC',f'Using common interior rows, H maximum improvement across tested shifts ±1/2/16/64/128 is {largestlag:.4f} degrees. Exact subset/history bookkeeping passes.','Post-hoc lag scans cannot prove acquisition-time alignment; autocorrelated labels can improve under arbitrary shifts. No correction is applied.')
 issue('Simple output channel permutation','DIAGNOSTIC',f'H maximum post-hoc improvement across all6 output-axis permutations is {largestperm:.4f} degrees; see per-group CSV. Stored labels, outputs and head metadata use S1,S2,S3 order.','Permutation sensitivity is not proof of an axis bug; flexible post-hoc remapping is outcome-dependent and not a new scientific result.')
 issue('Optimization underfitting, representation information loss or inductive mismatch','UNRESOLVED MECHANISM','Saved training/development MSE and directional/radial decompositions describe error but cannot isolate the mechanism.','No random-backbone controls or Q runs, no new predictions and no retraining are available; avoid attributing the gap causally to pretraining.')
 # Saved learning curves, not newly evaluated checkpoints.
 fig,axes=plt.subplots(1,3,figsize=(11,3.8))
 for ax,dep in zip(axes,('D50','D60','D70')):
  for arm,color in (('Raw','#0072B2'),('Pretrained-H','#D55E00')):
   for lr,style in ((.001,'--'),(.003,'-')):
    a=[r for r in curves if (r['deployment'],r['seed'],r['arm'],r['lr'])==(dep,42,arm,lr)]
    ax.plot([r['update'] for r in a],[r['macro_mean_deg'] for r in a],style,color=color,label=f'{arm} LR{lr}')
  ax.set(title=f'{dep}, seed42',xlabel='Saved training update',ylabel='Development macro angle (degrees)');ax.grid(alpha=.2)
 axes[0].legend(fontsize=6);fig.suptitle('Existing checkpoint-score trajectories; no new model evaluation');save(fig,'01_saved_learning_curves')
 fig,axes=plt.subplots(1,2,figsize=(10,4))
 for arm,color in (('Raw','#0072B2'),('Pretrained-H','#D55E00')):
  a=[r for r in norms if r['arm']==arm];axes[0].scatter([r['offset_nm'] for r in a],[r['norm_median'] for r in a],color=color,label=arm,alpha=.6,s=22)
  a=[r for r in records if r['arm']==arm];axes[1].scatter([next(n['norm_median'] for n in norms if (n['deployment'],n['seed'],n['arm'],n['offset_nm'])==(r['deployment'],r['seed'],r['arm'],r['offset_nm'])) for r in a],[r['mean_deg'] for r in a],color=color,label=arm,alpha=.7,s=25)
 axes[0].axhline(1,color='gray',linestyle=':');axes[0].set(xlabel='Wavelength offset (nm)',ylabel='Median raw-output norm',title='Saved prediction scale')
 axes[1].set(xlabel='Median raw-output norm',ylabel='Mean direction error (degrees)',title='Norm/error association; not causal')
 for ax in axes:ax.legend();ax.grid(alpha=.2)
 save(fig,'02_norm_and_direction')
 fig,axes=plt.subplots(1,3,figsize=(11,3.7))
 for ax,dep in zip(axes,('D50','D60','D70')):
  for arm,color in (('Raw','#0072B2'),('Pretrained-H','#D55E00')):
   a=[r for r in lagmacro if (r['deployment'],r['seed'],r['arm'])==(dep,42,arm)];base=next(x['macro_mean_deg'] for x in a if x['lag_rows']==0)
   ax.plot([r['lag_rows'] for r in a],[r['macro_mean_deg']-base for r in a],'o-',color=color,label=arm)
  ax.axhline(0,color='gray',linestyle=':');ax.set(title=f'{dep}, seed42',xlabel='Label shift (rows)',ylabel='Change from zero-lag error (degrees)');ax.grid(alpha=.2)
 axes[0].legend();fig.suptitle('Label-shift sensitivity on a common interior; not corrected performance');save(fig,'03_lag_sensitivity')
 fig,axes=plt.subplots(1,3,figsize=(11,3.8));names=[''.join(str(v+1) for v in perm) for perm in itertools.permutations((0,1,2))]
 for ax,dep in zip(axes,('D50','D60','D70')):
  for arm,color in (('Raw','#0072B2'),('Pretrained-H','#D55E00')):
   a=[next(r['macro_mean_deg'] for r in permmacro if (r['deployment'],r['seed'],r['arm'],r['permutation'])==(dep,42,arm,name)) for name in names]
   ax.plot(names,a,'o-',label=arm,color=color)
  ax.set(title=f'{dep}, seed42',xlabel='Output-axis permutation (123 = original)',ylabel='Development macro angle (degrees)');ax.grid(alpha=.2)
 axes[0].legend(fontsize=8);save(fig,'04_axis_permutations')
 fig,axes=plt.subplots(1,2,figsize=(10,4));x=np.arange(len(groups))
 for ai,(arm,color) in enumerate((('Raw','#0072B2'),('Pretrained-H','#D55E00'))):
  radial=[];directional=[];savedmse=[]
  for dep,seed in groups:
   a=[r for r in decomp if (r['deployment'],r['seed'],r['arm'])==(dep,seed,arm)];radial.append(float(np.mean([r['radial_mse_term'] for r in a])));directional.append(float(np.mean([r['directional_mse_term'] for r in a])));savedmse.append(next(r['macro_raw_mse'] for r in metrics if (r['deployment'],r['seed'],r['arm'])==(dep,seed,arm)))
  axes[0].bar(x+(ai-.5)*.35,radial,.35,color=color,alpha=.4);axes[0].bar(x+(ai-.5)*.35,directional,.35,bottom=radial,color=color,label=arm)
  axes[1].plot(x,savedmse,'o-',label=arm,color=color)
 for ax in axes:ax.set(xticks=x,xticklabels=[f'{d}\ns{s}' for d,s in groups],ylabel='Coordinate MSE');ax.legend(fontsize=8)
 axes[0].set_title('Pale: radial term; solid: directional term');axes[1].set_title('Recomputed selected-development coordinate loss');save(fig,'05_coordinate_loss_decomposition')
 return lagbest,permbest,matplotlib.__version__


def report(groups,metrics,norms,curves,training,lagbest,permbest):
 maxlag=max(r['largest_diagnostic_improvement_deg'] for r in lagbest if r['arm']=='Pretrained-H');maxperm=max(r['largest_diagnostic_improvement_deg'] for r in permbest if r['arm']=='Pretrained-H')
 gaps=[];normalized=[]
 for dep,seed in groups:
  raw=next(r for r in metrics if (r['arm'],r['deployment'],r['seed'])==('Raw',dep,seed));h=next(r for r in metrics if (r['arm'],r['deployment'],r['seed'])==('Pretrained-H',dep,seed));gaps.append(h['macro_mean_deg']-raw['macro_mean_deg'])
 def table(headers,data):return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(str(v) for v in a)+' |' for a in data])
 verdicts=table(['Potential issue','Verdict','Evidence / limit'],[[x['potential_issue'],x['verdict'],x['evidence']+' '+x['limitations']] for x in EVIDENCE])
 normsummary=[]
 for arm in ('Raw','Pretrained-H'):
  a=[r for r in norms if r['arm']==arm]
  normsummary.append([arm,f'{min(r["norm_min"] for r in a):.6g}',f'{min(r["norm_median"] for r in a):.3f}–{max(r["norm_median"] for r in a):.3f}',sum(r['nearzero_invalid_count'] for r in a)])
 normtable=table(['Arm','Minimum raw-output norm','Range of recording/group median norms','Invalid vectors'],normsummary)
 text=f'''# Experiment 34: saved-artifact audit of the Raw / Pretrained-H gap

Ruoling Zhao — 2026-11-23. Analysis only. No model loading or forward passes, training, feature extraction, new scientific predictions or changes to previous reports/results.

## Verdict

The **{min(gaps):.3f}–{max(gaps):.3f} degree selected-development gap is present in the saved predictions**. It is not explained by the checked angular arithmetic, vector normalization, macro/pooled confusion, development subset membership, recorded checkpoint selection or stored optimizer metadata. These checks support real underperformance of this particular saved frozen-H/head pipeline on its selected development data. They do not prove the entire historical representation pipeline bug-free or identify the causal mechanism. Actual cache-content/native-encoder parity and fresh checkpoint-to-prediction parity remain unverified under the no-inference/no-feature-access restriction.

This is an exploratory diagnosis of seven selected-development comparisons (D50/D60, seeds42/123/2026; D70, seed42). It is not a new deployment evaluation. The original90-candidate study stopped permanently at33 completions for resource constraints; the reduced training proposal was not executed. Random-backbone and Q scientific controls are missing. No pretrained-foundation-model advantage or general model-family failure is claimed.

## Potential-issue verdicts

{verdicts}

PASS means the explicitly stated numerical/metadata checks passed, not proof against every conceivable bug. PARTIALLY VERIFIED and UNRESOLVED limits are substantive.

## Reproducible numerical evidence

The preserved first audit attempt stopped on a split historical/local metric path. The final audit explicitly resolved39 early score records from the historical D: copies, checked candidate metadata and duplicate hashes, and generated no replacement scores. That failed-attempt directory remains unchanged.


- All14 saved selected checkpoint scores were independently reproduced. Maximum mean/P95 discrepancy: **{CHECKS['numerical']['max_saved_metric_difference_deg']:.3g}°**. Known identical/orthogonal/antipodal cases give0/90/180°. Metric units, clipping and aggregation agree with executed code.
- Prediction direction is normalized during angular evaluation. Unit-normalizing stored float32 targets changes any individual angle by at most **{CHECKS['numerical']['max_normalize_both_pointwise_effect_deg']:.6g}°**, far below the27–30° gap. Positive scalar multiplication of stored outputs leaves direction scores unchanged up to **{CHECKS['numerical']['max_positive_scaling_effect_deg']:.3g}°**. No invalid/nonfinite or <=1e-8 vectors were found. Do not normalize training-loss outputs retrospectively; the registered loss is coordinate MSE on raw predictions.
- All1,400 score records (14 groups x2 LRs x50 checkpoints) reconstruct exactly the saved choices. Selected checkpoint metadata matches arm, deployment, seed, LR, update, protocol and minibatch hash; optimizer steps/moments and head dimensions agree. Restricted pickle parsing exposes descriptors only and executes no Torch code or neural network.
- The integer target manifests, global IDs, history endpoints and fitting-membership checks pass. Overlapping development targets have byte-identical stored labels across expanding deployments. These checks cannot replace acquisition timestamp or raw MAT verification; the prepared-label/source hashes and preparation code are the available provenance.
- The source trace stores H=encoder token3 in cache slot0 and Q=token5 in slot1. All dev IDs map uniquely through sorted cache IDs,4096-row shard and intra-shard indexing. Synthetic boundary/reordering sentinels pass without creating or reading model features. Metadata and earlier feasibility checks agree. A cache-value semantic bug cannot be excluded from IDs and metadata alone.

{normtable}

Smaller raw norms can amplify sensitivity when directions are uncertain, but a positive scale change alone cannot change the angular error. Norm/error association is descriptive, not an explanation by itself. Saved training and development coordinate MSE curves are included: persistent error before angular conversion would argue against an angular-only reporting bug. The radial/directional MSE decomposition is an algebraic description, not a fitted causal model.

![Existing learning curves](figures/01_saved_learning_curves.png)

![Norm and direction diagnostics](figures/02_norm_and_direction.png)

## Temporal and coordinate sensitivity

All label-shift comparisons use the same per-recording interior, excluding128 rows from each end; positive lag compares stored p[j] with existing y[j+lag]. The tested shifts are−128,−64,−16,−2,−1,0,+1,+2,+16,+64,+128 rows. This probes one-row and patch-size offsets without crossing recordings, changing subsets or generating predictions. The largest post-hoc H macro improvement is **{maxlag:.4f}°**. Full per-group results are in `lag_diagnostic_summary.csv`. Temporal autocorrelation means a nonzero lag can improve a score without revealing a bookkeeping bug. Do not apply the best lag as a correction or rank its score scientifically.

All six simple output-axis permutations are also scored diagnostically on existing vectors. The largest H macro improvement is **{maxperm:.4f}°**. A smaller error under an outcome-selected permutation is not proof of a channel swap; systematic ambiguity would need source/metadata evidence or independent measurements. No transformed vector file or corrected prediction set is saved.

![Temporal sensitivity](figures/03_lag_sensitivity.png)

![Axis sensitivity](figures/04_axis_permutations.png)

![Coordinate loss decomposition](figures/05_coordinate_loss_decomposition.png)

## What remains unresolved

The recorded H state is a final historical-patch state, not an isolated last-row embedding. Native context normalization, task inductive bias, feature usefulness, optimization and missing absolute-scale side channels are plausible hypotheses, not identified causes. We do not train a replacement, fit a corrective transform, inspect unavailable random/Q scientific results, execute any head, or create new predictions. Fresh model/feature reconstruction is outside this experiment. Historical frozen-digest and reload-parity records support prior implementation behavior but are not repeated here.

No held-out deployment conclusion follows from the same development labels used for checkpoint/LR selection. Seeds and overlapping temporal prefixes are dependent; no IID p-values or confidence claims are made. The geometric sensitivity scans are post-hoc diagnostics, not additional candidates or tuned improvements. Source and metadata validation cannot prove every raw acquisition row was originally paired correctly.

## Preservation and reproduction

Run `audit_saved_pipeline.py` only in a fresh sibling directory at this depth using the existing Python3.11 + NumPy + Matplotlib environment. It imports no Torch or Chronos, whitelists checkpoint serialization descriptors, memory-maps saved predictions/labels, caps process RSS at384MiB, and writes only this new experiment directory. The script checks source/protocol/manifests/prediction receipts and rehashes every consumed input after analysis. Existing reports, original checkpoints/results,73 manifests, local feature cache and backups remain unchanged. `SOURCE_TRACE.txt`, `INPUT_PROVENANCE.json`, `CHECKS.json`, per-issue CSVs and aggregate figures provide reproducible evidence. No training worker is restarted.
'''
 (BASE/'REPORT.md').write_text(text,encoding='utf-8')
 csvout('issue_verdicts.csv',EVIDENCE)
 (BASE/'README.md').write_text('''# Experiment34 — analysis-only diagnostic audit

Read REPORT.md and tables/issue_verdicts.csv. All sensitivity analyses rescore existing saved vectors; no model forward pass or new scientific prediction is permitted.

Copy audit_saved_pipeline.py into a NEW sibling experiment directory under zhaoruoling-results before reproducing. Use the existing Python3.11 environment with NumPy and Matplotlib, then run `python -B zhaoruoling-results/NEW_DIRECTORY/audit_saved_pipeline.py`. No Torch, Chronos, pandas, scipy or psutil is needed. The script refuses completed output and never downloads or regenerates missing inputs. Existing receipt paths identify local LOCAL_ARTIFACT/D: artifacts; they must be available or mapped in an audit-only copy when reproducing on another machine. Historical receipts must not be edited.

Numeric tables are descriptive selected-development diagnostics. No post-hoc label shift/permutation may be promoted into corrected scientific performance.
''',encoding='utf-8')


def main():
 assert not (BASE/'RESULT.json').exists(),'Existing Experiment34 result; use a fresh directory'
 (BASE/'tables').mkdir();(BASE/'figures').mkdir();guard()
 # Protect previous reports and protocol/manifests, including files not used numerically.
 for p in (PERSONAL/'03_analysis_only_20261122').rglob('*'):
  if p.is_file() and '.plot_config' not in p.parts:src(p)
 lock=js(RUN/'manifest_lock.json')
 src(ADAPTER/'EXPERIMENT_33_PROTOCOL.md',lock['protocol_sha256'])
 for n,h in lock['manifests'].items():src(MAN/n,h)
 completed=js(EXEC/'completed_candidates.json');selected=js(EXEC/'selected_checkpoints.json');origin=js(MAN/'data_origins.json')
 assert len(completed)==33
 # Reference metric cases and clipping behavior are numerical tests only.
 canonical=angles(np.array([[1.,0,0],[0,1.,0],[-1.,0,0]]),np.tile([1.,0,0],(3,1)));assert np.allclose(canonical,[0,90,180])
 assert np.allclose(angles(np.array([[1.,0,0]]),np.array([[1.+1e-8,0,0]])),[0])
 CHECKS['known_angle_cases_degrees']=canonical.tolist();CHECKS['clipping_edge_case']=True
 audit_source_and_indices(origin,lock);groups,curves,training=audit_selection(completed,selected,lock)
 diag=numerical_diagnostics(groups,selected,origin,lock);lagbest,permbest,version=summarize_and_plot(groups,curves,training,diag)
 report(groups,diag[0],diag[2],curves,training,lagbest,permbest)
 changed=[p for p,v in SOURCES.items() if sha(p)!=v['sha256']];assert not changed
 assert 'torch' not in sys.modules and 'chronos' not in sys.modules
 CHECKS['input_preservation']=dict(files_rehashed=len(SOURCES),changed=changed,original_protocol_and_73_manifests_unchanged=True,previous_reports_unchanged=True)
 dump('CHECKS.json',dict(passed=True,checks=CHECKS));dump('INPUT_PROVENANCE.json',dict(sources=SOURCES,script_sha256=sha(__file__),python=sys.version,numpy=np.__version__,matplotlib=version))
 result=dict(status='EXPERIMENT34_ANALYSIS_ONLY_COMPLETE',matched_pairs=7,saved_selection_records_reconstructed=len(curves),checkpoints_inspected_without_torch=14,new_model_predictions=0,training_updates=0,features_extracted=0,original_files_modified=0,analysis_seconds=time.perf_counter()-START,peak_working_set_bytes=memory().peak,input_files_verified=len(SOURCES),verdicts=EVIDENCE)
 dump('RESULT.json',result)
 dump('OUTPUT_SHA256.json',{str(p.relative_to(BASE)):{'bytes':p.stat().st_size,'sha256':sha(p)} for p in BASE.rglob('*') if p.is_file() and '.plot_config' not in p.parts})
 print(json.dumps(result),flush=True)

if __name__=='__main__':
 try:main()
 except Exception:
  (BASE/'AUDIT_FAILURE.txt').write_text(traceback.format_exc(),encoding='utf-8');raise

