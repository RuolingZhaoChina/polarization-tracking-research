"""Full Experiment 33 Protocol-v3: 90 fixed candidates. No protocol overrides."""
from pathlib import Path
import argparse,collections,copy,csv,gc,hashlib,importlib.util,io,json,math,os,platform,shutil,subprocess,sys,threading,time,traceback,uuid
BASE=Path(__file__).resolve().parent;ROOT=BASE.parents[2]
FEAS=BASE.parent/'33_chronos2_feasibility'
SMOKE=BASE.parent/'33_training_smoke'
PROTOCOL=BASE.parent/'EXPERIMENT_33_PROTOCOL.md'
PIN='81af262d72fbb17f465e3d03af15cd7ce85c3cc96689c7da1da2cf2b828bfbf3'
SOURCE_PIN='80f62c71e87fe4506fb08647ac814a82725ba45d'
SEEDS=(42,123,2026);DEPS=('D50','D60','D70');LRS=(.001,.003)
ARMS=('Raw','Random-H','Random-Q','Pretrained-H','Pretrained-Q')
for k,v in {'HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1','HF_HUB_DISABLE_TELEMETRY':'1','PYTHONDONTWRITEBYTECODE':'1','TOKENIZERS_PARALLELISM':'false'}.items():os.environ[k]=v
import numpy as np
import psutil
import torch
from torch import nn
from chronos import Chronos2Pipeline
from chronos.chronos2 import Chronos2CoreConfig,Chronos2Model
import chronos
from storage import StorageConfig,StorageGuard,StorageBlocked,require,sha_stream
from benchmark_io import ArtifactStore
spec=importlib.util.spec_from_file_location('validated_smoke',SMOKE/'33_training_smoke.py')
V=importlib.util.module_from_spec(spec);spec.loader.exec_module(V)
os.environ['HF_HOME']=str(BASE/'.local/full-hf')
ROWS_PER_SHARD=4096


def write_json(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    text=json.dumps(obj,indent=2,allow_nan=False)+'\n'
    # Only this run's mutable progress record is atomically replaced.
    temp=path.with_name(path.name+'.new')
    temp.write_text(text,encoding='utf-8');os.replace(temp,path)


def registered_plan():
    families=[(['Raw'],SEEDS),(['Pretrained-H','Pretrained-Q'],SEEDS)]+[(['Random-H','Random-Q'],(seed,)) for seed in SEEDS]
    return [{'arm':a,'deployment':d,'seed':seed,'lr':lr,'updates':5000} for arms,seeds in families for a in arms for d in DEPS for seed in seeds for lr in LRS]


def initial_head(arm,seed):
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(seed+(300000 if arm=='Raw' else 200000))
        return V.RawHead() if arm=='Raw' else V.RepresentationHead()


def npy_bytes(a):
    f=io.BytesIO();np.save(f,a,allow_pickle=False);return f.getvalue()


def independent_vector_metrics(raw,truth,rid):
    p=raw.astype(np.float64);y=truth.astype(np.float64)
    norm=np.sqrt(np.einsum('ij,ij->i',p,p));require(np.isfinite(norm).all() and np.all(norm>1e-8),'Independent invalid norm')
    a=np.arccos(np.clip(np.einsum('ij,ij->i',p/norm[:,None],y),-1,1))*180/np.pi
    err=np.einsum('ij,ij->i',p-y,p-y)/3
    def tail(x):
        x=np.sort(x);pos=.95*(len(x)-1);lo=int(math.floor(pos));hi=int(math.ceil(pos));return float(x[lo]+(pos-lo)*(x[hi]-x[lo]))
    return {'macro_mean_angle_deg':float(np.mean([np.mean(a[rid==r]) for r in range(5)])),
            'macro_avg_recording_p95_deg':float(np.mean([tail(a[rid==r]) for r in range(5)])),
            'macro_raw_mse':float(np.mean([np.mean(err[rid==r]) for r in range(5)])),
            'pooled_mean_angle_deg':float(np.mean(a)),'pooled_p95_angle_deg':tail(a),'pooled_raw_mse':float(np.mean(err))}


class Data:
    def __init__(self,cfg,origin):
        self.cfg=cfg;self.origin=origin;self.man=cfg.manifest_directory
        self.local=BASE/'.local'/cfg.run_id
        self.txp=np.load(self.local/'txp_unit.npy',mmap_mode='r',allow_pickle=False)
        self.records=origin['recordings'];self.bases=np.array([r['global_base'] for r in self.records],dtype=np.int64)
        self.offsets=np.array([r['delta'] for r in self.records],dtype=np.float32)
        self.ids={(d,s):np.load(self.man/f'{d}_{s}_ids.npy',allow_pickle=False) for d in DEPS for s in ('fit','dev','eval')}
        self.lookups={};self.supervision_reads=[]
    def rid(self,ids):return np.searchsorted(self.bases,ids,side='right')-1
    def deltas(self,ids):return torch.from_numpy(self.offsets[self.rid(ids)].reshape(-1,1).copy())
    def contexts(self,ids):
        r=self.rid(ids);j=ids-self.bases[r]
        require(np.all(j>=64),'Incomplete TXP history')
        return np.array(self.txp[ids[:,None]+np.arange(-64,0)[None,:]],copy=True)
    def labels(self,dep,region,allow_evaluation=False):
        require(region!='eval' or allow_evaluation,'Deployment labels requested before selection lock')
        self.supervision_reads.append({'deployment':dep,'region':region,'evaluation_authorized':allow_evaluation})
        return np.load(self.local/f'{dep}_{region}_labels.npy',mmap_mode='r',allow_pickle=False)
    def fit_lookup(self,dep):
        if dep not in self.lookups:
            x=np.full(len(self.txp),-1,dtype=np.int32);x[self.ids[(dep,'fit')]]=np.arange(len(self.ids[(dep,'fit')]),dtype=np.int32);self.lookups[dep]=x
        return self.lookups[dep]


class Features:
    def __init__(self,data,store,tag=None,index=None):
        self.data=data;self.store=store;self.tag=tag;self.index=index;self.maps={}
        self.cache_ids=None if tag is None else np.load(data.man/f'{tag}_cache_ids.npy',allow_pickle=False)
    def get(self,ids,arm):
        if arm=='Raw':return torch.from_numpy(self.data.contexts(ids))
        pos=np.searchsorted(self.cache_ids,ids)
        require(np.all(pos<len(self.cache_ids)) and np.array_equal(self.cache_ids[pos],ids),'Missing registered cache origin')
        result=np.empty((len(ids),3,768),dtype=np.float32);token=0 if arm.endswith('-H') else 1
        for shard in np.unique(pos//ROWS_PER_SHARD):
            shard=int(shard)
            if shard not in self.maps:
                receipt=self.index['shards'][shard]
                self.maps[shard]=self.store.read_array(Path(receipt['path']),receipt['sha256'],mmap=True)
            mask=pos//ROWS_PER_SHARD==shard
            result[mask]=self.maps[shard][pos[mask]%ROWS_PER_SHARD,token]
        require(np.isfinite(result).all(),'Nonfinite frozen feature')
        return torch.from_numpy(result)
    def close(self):
        for m in self.maps.values():
            if getattr(m,'_mmap',None) is not None:m._mmap.close()
        self.maps.clear();gc.collect()


class Benchmark:
    def __init__(self,cfg):
        self.cfg=cfg;self.run=BASE/'runs'/cfg.run_id;self.out=self.run/'execution'
        self.out.mkdir(parents=True,exist_ok=False)
        self.start=time.perf_counter();self.state={'status':'running','stage':'initializing','registered_candidates':90,
            'completed_candidates':0,'completed_optimizer_updates':0,'completed_checkpoints':0,'selections_locked':False,
            'scientific_conclusion':None,'protocol_sha256':PIN,'process_id':os.getpid()}
        self.checks=[];self.selected=[];self.candidates=[];self.cache_indexes={};self.active={};self.current_log=[]
        self.process=psutil.Process();self.peak=self.process.memory_info().rss
        self.store=ArtifactStore(cfg,self.progress)
        self.origin=json.loads((cfg.manifest_directory/'data_origins.json').read_text(encoding='utf-8'))
        self.data=Data(cfg,self.origin);self.input_lock=json.loads(cfg.manifest_lock_file.read_text(encoding='utf-8'))
        self.registration=json.loads((ROOT/'evanliang-results/configs/frozen_chronos_vs_drift_v1.json').read_text(encoding='utf-8'))
    def progress(self,**changes):
        self.state.update(changes);self.state['elapsed_seconds']=time.perf_counter()-self.start
        self.peak=max(self.peak,self.process.memory_info().rss);self.state['peak_rss_bytes']=self.peak
        self.state['free_bytes']={a:shutil.disk_usage(a).free for a in {self.cfg.artifact_root.anchor,self.cfg.repository_root.anchor,self.cfg.scratch_root.anchor}}
        for a,free in self.state['free_bytes'].items():require(free>=self.cfg.minimum_free_bytes,'Free-space guard failed: '+a)
        write_json(self.out/'progress.json',self.state)
        print(json.dumps({k:self.state.get(k) for k in ('stage','candidate','update','completed_candidates','cache_rows_completed','cache_total_rows','elapsed_seconds')}),flush=True)
    def check(self,name,ok,**details):
        self.checks.append({'check':name,'passed':bool(ok),**details})
        write_json(self.out/'validation_checks.json',self.checks);require(bool(ok),name+': '+str(details))
    def preflight(self):
        self.check('protocol_unchanged',sha_stream(PROTOCOL)==PIN)
        self.store.guard.require_ready()
        self.check('frozen_manifests_73',self.store.guard.verify_manifests()['count']==73)
        for name,digest in self.input_lock['derived_data_files'].items():self.check('prepared_input_'+name,sha_stream(self.data.local/name)==digest)
        source=FEAS/'.local/chronos-source'
        self.check('source_revision',subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip()==SOURCE_PIN)
        for name in ('model.py','pipeline.py','dataset.py','config.py','layers.py'):
            self.check('source_'+name,sha_stream(Path(chronos.__file__).parent/'chronos2'/name)==sha_stream(source/'src/chronos/chronos2'/name))
        for name,digest in self.registration['checkpoint_files_sha256'].items():self.check('checkpoint_'+name,sha_stream(FEAS/'.local/checkpoint'/name)==digest)
        smoke_provenance=json.loads((SMOKE/'results/2026-11-07_v1/provenance.json').read_text())
        self.check('reused_validated_heads_metrics',sha_stream(SMOKE/'33_training_smoke.py')==smoke_provenance['script_sha256'])
        a,_,_=V.angular_values(np.array([[1.,0,0],[0,1.,0],[-1.,0,0]]),np.tile([1.,0,0],(3,1)))
        self.check('angular_reference_cases',np.allclose(a,[0,90,180]))
        for dep in DEPS:
            for region in ('fit','dev','eval'):
                ids=self.data.ids[(dep,region)];r=self.data.rid(ids);j=ids-self.data.bases[r]
                q=int(dep[1:]);N=np.array([self.data.records[i]['N'] for i in r]);C=q*N//100;A=4*C//5;E=(q+10)*N//100
                lower,upper={'fit':(np.full_like(j,64),A),'dev':(A,C),'eval':(C,E)}[region]
                self.check(dep+'_'+region+'_boundaries',np.all((j>=lower)&(j<upper)&(j<80*N//100)))
        write_json(self.out/'authorization.json',{'user_authorized_full_protocol_v3':True,'protocol_sha256':PIN,'candidates':90,
            'arms':list(ARMS),'deployments':list(DEPS),'seeds':list(SEEDS),'learning_rates':list(LRS),'updates':5000,
            'storage_config_sha256':sha_stream(BASE/'storage_config.json'),'manifest_lock_sha256':sha_stream(self.cfg.manifest_lock_file),
            'source_files':{p.name:sha_stream(p) for p in (BASE/'run_benchmark.py',BASE/'benchmark_io.py',BASE/'storage.py')}})
        for name,digest in self.input_lock['manifests'].items():
            receipt=self.store.file('manifests','frozen/'+name,self.cfg.manifest_directory/name)
            self.check('cloud_manifest_copy_'+name,receipt['sha256']==digest)
        self.store.file('manifests','frozen/manifest_lock.json',self.cfg.manifest_lock_file)
        self.store.file('logs','source/protocol_v3.md',PROTOCOL)
        self.store.file('logs','source/run_benchmark.py',BASE/'run_benchmark.py')
        self.store.file('logs','source/benchmark_io.py',BASE/'benchmark_io.py')
        self.store.file('logs','source/storage.py',BASE/'storage.py')
        self.store.file('logs','source/storage_config.json',BASE/'storage_config.json')
        for seed in SEEDS:
            for kind in ('Raw','representation'):
                head=initial_head(kind,seed);count=sum(p.numel() for p in head.parameters())
                self.check(f'initial_count_{kind}_{seed}',count==(31171 if kind=='Raw' else 31075))
                f=io.BytesIO();torch.save(head.state_dict(),f);self.store.bytes('checkpoints',f'initial/seed{seed}_{kind}.pt',f.getvalue())
        plan=registered_plan()
        self.check('registered_90_unique_candidates',len(plan)==90 and len({(r['arm'],r['deployment'],r['seed'],r['lr']) for r in plan})==90)
        self.store.json('manifests','registered_candidate_plan.json',plan)
        self.progress(stage='preflight_complete')
    def predict(self,head,features,arm,ids):
        raw=np.full((len(ids),3),np.nan,dtype=np.float32);head.eval()
        with torch.no_grad():
            for start in range(0,len(ids),128):
                part=ids[start:start+128]
                p=head(features.get(part,arm),self.data.deltas(part))
                require(torch.isfinite(p).all(),'Nonfinite inference output')
                raw[start:start+len(part)]=p.numpy()
                if start%32768==0:self.progress(stage='development_inference' if not self.state['selections_locked'] else 'locked_evaluation',inference_rows=start,inference_total=len(ids))
        return raw

    def train_group(self,features,arms,seeds):
        for arm in arms:
            for dep in DEPS:
                fit_ids=self.data.ids[(dep,'fit')];dev_ids=self.data.ids[(dep,'dev')]
                yfit=self.data.labels(dep,'fit');ydev=np.array(self.data.labels(dep,'dev'));rid=self.data.rid(dev_ids)
                fit_lookup=self.data.fit_lookup(dep)
                for seed in seeds:
                    scores=[]
                    batches=np.load(self.data.man/f'{dep}_seed{seed}_minibatches.npy',mmap_mode='r',allow_pickle=False)
                    for lr in LRS:
                        name=f'{arm}_{dep}_seed{seed}_lr{lr:g}'
                        self.active={'arm':arm,'deployment':dep,'seed':seed,'lr':lr,'candidate':name}
                        self.progress(stage='head_training',candidate=name,update=0)
                        self.store.guard.require_ready()
                        head=initial_head(arm,seed);initial=V.digest_parameters(head)
                        opt=torch.optim.AdamW(head.parameters(),lr=lr,betas=(.9,.999),eps=1e-8,weight_decay=1e-4,foreach=False,fused=False)
                        self.check(name+'_optimizer_head_only',{id(p) for g in opt.param_groups for p in g['params']}=={id(p) for p in head.parameters()})
                        logpath=self.cfg.scratch('live_logs/'+name+'.csv')
                        require(not logpath.exists(),'Refuse to overwrite candidate log')
                        self.store.guard.check('scratch',2_000_000);logpath.parent.mkdir(parents=True,exist_ok=True)
                        log=logpath.open('x',newline='',encoding='utf-8');writer=csv.DictWriter(log,fieldnames=['update','coordinate_mse','gradient_norm_before_clip','gradient_norm_after_clip'])
                        writer.writeheader();start=time.perf_counter();clipped=0;maxnorm=0.;self.current_log=[]
                        try:
                            for step in range(1,5001):
                                self.active['update']=step;head.train();opt.zero_grad(set_to_none=True)
                                ids=np.array(batches[step-1]);positions=fit_lookup[ids]
                                require(np.all(positions>=0),'Training origin outside frozen fitting manifest')
                                truth=torch.from_numpy(np.array(yfit[positions],copy=True))
                                pred=head(features.get(ids,arm),self.data.deltas(ids))
                                require(torch.isfinite(pred).all(),'Nonfinite training prediction')
                                loss=nn.functional.mse_loss(pred,truth,reduction='mean')
                                require(torch.isfinite(loss),'Nonfinite coordinate loss');loss.backward()
                                params=list(head.parameters())
                                require(all(p.grad is not None and torch.isfinite(p.grad).all() for p in params),'Nonfinite/missing head gradient')
                                norm=float(torch.nn.utils.clip_grad_norm_(params,1.,norm_type=2.,error_if_nonfinite=True))
                                require(norm>0,'Zero head gradient');clipped+=int(norm>1);maxnorm=max(maxnorm,norm)
                                post=math.sqrt(sum(float(torch.sum(p.grad.double()**2)) for p in params))
                                require(post<=1.00001,'Gradient clipping failed')
                                before=[p.detach().clone() for p in params] if step==1 else None
                                opt.step();require(all(torch.isfinite(p).all() for p in params),'Nonfinite head parameter')
                                if step==1:self.check(name+'_head_tensors_updated',all(not torch.equal(a,b) for a,b in zip(before,params)))
                                # Fast reserve checks before this tiny live-log append; full cap checks occur at every checkpoint/shard write.
                                for anchor in self.state['free_bytes']:
                                    require(shutil.disk_usage(anchor).free>=self.cfg.minimum_free_bytes+4096,'Free-space guard during head update')
                                row={'update':step,'coordinate_mse':float(loss.detach()),'gradient_norm_before_clip':norm,'gradient_norm_after_clip':post}
                                writer.writerow(row);self.current_log.append(row)
                                self.state['completed_optimizer_updates']+=1
                                if step%100==0:
                                    log.flush();os.fsync(log.fileno())
                                    self.progress(stage='checkpoint_development',candidate=name,update=step)
                                    # Prediction is target-free; labels are used only in the following scoring call.
                                    raw=self.predict(head,features,arm,dev_ids)
                                    prefix=f'{name}/step{step:04d}'
                                    prediction_receipt=self.store.numpy('predictions',prefix+'_dev_raw.npy',raw)
                                    per_record,summary,angle,unit=V.metrics(raw,ydev,rid)
                                    independent=independent_vector_metrics(raw,ydev,rid)
                                    error=max(abs(summary[k]-v) for k,v in independent.items())
                                    self.check(prefix+'_independent_metrics',error<1e-8,max_absolute_error=error)
                                    summary={**self.active,'update':step,**summary}
                                    self.store.json('logs',prefix+'_dev_metrics.json',{'aggregate':summary,'per_recording':per_record,'independent_recomputation':independent})
                                    blob=io.BytesIO();torch.save({'head_state_dict':head.state_dict(),'optimizer_state_dict':opt.state_dict(),
                                        'protocol_sha256':PIN,'initial_head_digest':initial,'candidate':self.active.copy(),'update':step,
                                        'minibatch_manifest_sha256':self.input_lock['manifests'][f'{dep}_seed{seed}_minibatches.npy']},blob)
                                    checkpoint=self.store.bytes('checkpoints',prefix+'.pt',blob.getvalue())
                                    # Reload the preserved checkpoint and test prediction parity on the first dev batch.
                                    saved=torch.load(checkpoint['path'],map_location='cpu',weights_only=True)
                                    replay=initial_head(arm,seed);replay.load_state_dict(saved['head_state_dict']);replay.eval()
                                    with torch.no_grad():replayed=replay(features.get(dev_ids[:128],arm),self.data.deltas(dev_ids[:128])).numpy()
                                    self.check(prefix+'_reload_prediction_parity',np.array_equal(replayed,raw[:128]))
                                    self.check(prefix+'_head_changed',V.digest_parameters(head)!=initial)
                                    scores.append({**summary,'checkpoint':checkpoint,'development_predictions':prediction_receipt})
                                    self.state['completed_checkpoints']+=1
                                    self.progress(stage='head_training',candidate=name,update=step)
                                    del saved,replay,raw,angle,unit;self.current_log=[]
                            require(step==5000,'Unregistered early termination')
                        finally:log.close()
                        receipt=self.store.file('logs',name+'/training_updates.csv',logpath)
                        require(sha_stream(logpath)==receipt['sha256'],'Training-log preservation mismatch')
                        require(logpath.resolve().is_relative_to((self.cfg.scratch_root/self.cfg.run_id).resolve()),'Unsafe scratch log cleanup')
                        logpath.unlink()
                        record={**self.active,'updates':5000,'checkpoints':50,'initial_head_digest':initial,'final_head_digest':V.digest_parameters(head),
                                'elapsed_seconds':time.perf_counter()-start,'clipped_updates':clipped,'max_gradient_norm':maxnorm,'training_log':receipt,
                                'finite_values_all_updates':True,'backbone_gradients':False}
                        self.store.json('logs',name+'/candidate_validation.json',record)
                        self.candidates.append(record);self.state['completed_candidates']=len(self.candidates)
                        write_json(self.out/'completed_candidates.json',self.candidates)
                        self.progress(stage='candidate_complete',candidate=name,update=5000)
                    chosen=V.choose(scores)
                    selection={'arm':arm,'deployment':dep,'seed':seed,'lr':chosen['lr'],'update':chosen['update'],
                               'macro_mean_angle_deg':chosen['macro_mean_angle_deg'],'macro_avg_recording_p95_deg':chosen['macro_avg_recording_p95_deg'],
                               'checkpoint':chosen['checkpoint'],'development_predictions':chosen['development_predictions'],
                               'selection_rule':'unrounded macro mean angle, macro average-recording P95, lower LR, earlier update'}
                    self.selected.append(selection)
                    self.store.json('logs',f'selections/{arm}_{dep}_seed{seed}.json',selection)
                    write_json(self.out/'selected_checkpoints.json',self.selected)

    def build_cache(self,tag):
        ids=np.load(self.data.man/f'{tag}_cache_ids.npy',allow_pickle=False)
        self.progress(stage='frozen_feature_extraction',cache_family=tag,cache_rows_completed=0,cache_total_rows=len(ids))
        checkpoint=FEAS/'.local/checkpoint'
        if tag=='Pretrained':
            pipe=Chronos2Pipeline.from_pretrained(str(checkpoint),device_map='cpu',torch_dtype=torch.float32,local_files_only=True)
            pipe.model.requires_grad_(False).eval()
        else:
            seed=int(tag.split('_')[1])
            def make():
                with torch.random.fork_rng(devices=[]):
                    torch.manual_seed(seed+100000)
                    return Chronos2Pipeline(model=Chronos2Model(Chronos2CoreConfig.from_pretrained(str(checkpoint),local_files_only=True)).requires_grad_(False).eval())
            first=make();digest_first=V.digest_parameters(first.model);del first;gc.collect()
            pipe=make();self.check(tag+'_initialization_reproducible',V.digest_parameters(pipe.model)==digest_first)
        model=pipe.model;digest=V.digest_parameters(model)
        self.check(tag+'_parameter_count',sum(p.numel() for p in model.parameters())==119477664)
        self.check(tag+'_frozen_eval',not model.training and all(not p.requires_grad and p.grad is None for p in model.parameters()))
        if tag=='Pretrained':self.check('pretrained_registered_digest',digest==self.registration['parameter_sha256'])
        else:self.check(tag+'_not_pretrained',digest!=self.registration['parameter_sha256'])
        receipts=[];start=time.perf_counter()
        for begin in range(0,len(ids),ROWS_PER_SHARD):
            subset=ids[begin:begin+ROWS_PER_SHARD]
            data=np.empty((len(subset),2,3,768),dtype=np.float32)
            with torch.no_grad():
                for k in range(0,len(subset),16):
                    contexts=self.data.contexts(subset[k:k+16]);items=[torch.from_numpy(x.T.copy()) for x in contexts]
                    E=torch.stack(pipe.embed(items,batch_size=48,context_length=64)[0])
                    require(E.shape==(len(items),3,6,768) and torch.isfinite(E).all(),'Frozen token extraction invalid')
                    data[k:k+len(items),0]=E[:,:,3,:].numpy();data[k:k+len(items),1]=E[:,:,5,:].numpy()
                    if (begin+k)%128==0:self.progress(stage='frozen_feature_extraction',cache_family=tag,cache_rows_completed=begin+k+len(items),cache_total_rows=len(ids))
            receipt=self.store.numpy('features',f'{tag}/shard_{len(receipts):05d}.npy',data)
            receipts.append(receipt)
            write_json(self.out/f'{tag}_cache_partial_index.json',{'tag':tag,'backbone_digest':digest,'shards':receipts,'completed_rows':begin+len(subset),'total_rows':len(ids)})
            del data,E;gc.collect()
        self.check(tag+'_backbone_unchanged_after_extraction',V.digest_parameters(model)==digest)
        self.check(tag+'_no_backbone_gradients',all(not p.requires_grad and p.grad is None for p in model.parameters()))
        index={'tag':tag,'backbone_digest':digest,'origin_manifest_sha256':self.input_lock['manifests'][f'{tag}_cache_ids.npy'],
               'row_count':len(ids),'rows_per_shard':ROWS_PER_SHARD,'shape_per_row':[2,3,768],'token_order':['H','Q'],
               'channel_order':['S1','S2','S3'],'dtype':'float32','num_query_patches':1,'no_PAX_inputs':True,
               'shards':receipts,'elapsed_seconds':time.perf_counter()-start}
        self.store.json('features',tag+'/index.json',index);write_json(self.out/f'{tag}_cache_index.json',index)
        self.cache_indexes[tag]=index
        del model,pipe;gc.collect()
        return Features(self.data,self.store,tag,index)

    def archive_cache(self,tag):
        receipts=self.cache_indexes[tag]['shards'];proofs=[]
        for i,receipt in enumerate(receipts):
            self.progress(stage='cloud_cache_verification_and_release',cache_family=tag,archive_shard=i,archive_total_shards=len(receipts))
            proof=self.store.verify_and_release(receipt);proofs.append(proof)
            write_json(self.out/f'{tag}_cloud_receipts_partial.json',proofs)
        self.store.json('logs',tag+'/cloud_roundtrip_receipts.json',proofs)
        write_json(self.out/f'{tag}_cloud_receipts.json',proofs)
        self.progress(stage='cache_archived_online_only',cache_family=tag)

    def evaluate_locked(self):
        require(len(self.candidates)==90 and len(self.selected)==45,'Incomplete registered candidate matrix')
        require(self.state['completed_optimizer_updates']==450000 and self.state['completed_checkpoints']==4500,'Wrong full training budget')
        require(all(c['updates']==5000 for c in self.candidates),'Candidate update budget differs')
        # All selections become immutable before the first evaluation-label read.
        selection_lock={'protocol_sha256':PIN,'manifest_lock_sha256':sha_stream(self.cfg.manifest_lock_file),'selections':self.selected,
                        'completed_candidates':90,'optimizer_updates':450000,'selection_uses_development_only':True}
        self.store.json('manifests','locked_selections.json',selection_lock);write_json(self.out/'locked_selections.json',selection_lock)
        self.state['selections_locked']=True
        self.progress(stage='all_selections_locked')
        metrics=[];per_record=[];arrays={}
        families=[(None,['Raw'],SEEDS),('Pretrained',['Pretrained-H','Pretrained-Q'],SEEDS)]
        families += [(f'Random_{seed}',['Random-H','Random-Q'],(seed,)) for seed in SEEDS]
        for tag,arms,seeds in families:
            features=Features(self.data,self.store,tag,None if tag is None else self.cache_indexes[tag])
            for s in self.selected:
                if s['arm'] not in arms or s['seed'] not in seeds:continue
                arm,dep,seed=s['arm'],s['deployment'],s['seed'];ids=self.data.ids[(dep,'eval')]
                self.active={**s,'checkpoint':s['checkpoint']['path']};self.progress(stage='locked_evaluation',candidate=f'{arm}_{dep}_{seed}')
                truth=np.array(self.data.labels(dep,'eval',allow_evaluation=True));rid=self.data.rid(ids)
                self.store.guard.checked_hash_after_hydration(Path(s['checkpoint']['path']))
                saved=torch.load(s['checkpoint']['path'],map_location='cpu',weights_only=True)
                head=initial_head(arm,seed);head.load_state_dict(saved['head_state_dict'])
                raw=self.predict(head,features,arm,ids)
                prefix=f'final/{arm}_{dep}_seed{seed}'
                self.store.numpy('predictions',prefix+'_raw.npy',raw)
                rec,aggregate,angle,unit=V.metrics(raw,truth,rid)
                independent=independent_vector_metrics(raw,truth,rid)
                self.check(prefix+'_independent_metrics',all(abs(aggregate[k]-v)<1e-8 for k,v in independent.items()))
                self.store.numpy('predictions',prefix+'_unit.npy',unit);self.store.numpy('predictions',prefix+'_angles_deg.npy',angle)
                arrays[(arm,seed,dep)]=(angle.copy(),float(aggregate['pooled_raw_mse']),len(ids))
                row={'arm':arm,'deployment':dep,'seed':seed,'selected_lr':s['lr'],'selected_update':s['update'],**aggregate}
                metrics.append(row);per_record += [{'arm':arm,'deployment':dep,'seed':seed,**r} for r in rec]
                self.store.json('logs',prefix+'_metrics.json',{'aggregate':row,'per_recording':rec,'independent_recomputation':independent})
                write_json(self.out/'evaluation_progress.json',{'completed_selected_evaluations':len(metrics),'required':45,'no_conclusion_before_complete':True})
            features.close()
            if tag:
                proofs=json.loads((self.out/f'{tag}_cloud_receipts.json').read_text())
                from cloud_metadata import inspect_file
                for receipt,proof in zip(self.cache_indexes[tag]['shards'],proofs):
                    path=Path(receipt['path'])
                    if inspect_file(path).get('on_disk_bytes')!=0:
                        self.store.guard.checked_release(path,proof)
                        deadline=time.monotonic()+120
                        while inspect_file(path).get('on_disk_bytes')!=0:
                            require(time.monotonic()<deadline,'Post-evaluation cache release timeout');time.sleep(1)
        require(len(metrics)==45,'Missing registered selected evaluations')
        self.finalize(metrics,per_record,arrays)

    def finalize(self,metrics,per_record,arrays):
        per_seed=[]
        for arm in ARMS:
            for seed in SEEDS:
                rows=[r for r in metrics if r['arm']==arm and r['seed']==seed]
                require(len(rows)==3,'Incomplete deployment aggregation')
                a=np.concatenate([arrays[(arm,seed,d)][0] for d in DEPS])
                count=sum(arrays[(arm,seed,d)][2] for d in DEPS)
                pooled_mse=sum(arrays[(arm,seed,d)][1]*arrays[(arm,seed,d)][2] for d in DEPS)/count
                macro_mse=float(np.mean([r['macro_raw_mse'] for r in rows]))
                per_seed.append({'arm':arm,'seed':seed,'grand_macro_mean_angle_deg':float(np.mean([r['macro_mean_angle_deg'] for r in rows])),
                    'grand_macro_avg_recording_p95_deg':float(np.mean([r['macro_avg_recording_p95_deg'] for r in rows])),
                    'grand_macro_raw_mse':macro_mse,'grand_macro_raw_rmse':math.sqrt(macro_mse),
                    'pooled_mean_angle_deg':float(a.mean()),'pooled_p95_angle_deg':float(np.percentile(a,95,method='linear')),
                    'pooled_raw_mse':pooled_mse,'pooled_raw_rmse':math.sqrt(pooled_mse),'pooled_n':count})
        numeric=[k for k in per_seed[0] if k not in ('arm','seed','pooled_n')]
        summaries=[]
        for arm in ARMS:
            rows=[r for r in per_seed if r['arm']==arm];row={'arm':arm,'seeds':3}
            for k in numeric:
                v=np.array([r[k] for r in rows]);row[k+'_seed_mean']=float(v.mean());row[k+'_seed_sd']=float(v.std(ddof=1))
            summaries.append(row)
        contrasts=[]
        for left,right in (('Pretrained-H','Random-H'),('Pretrained-Q','Random-Q'),('Pretrained-H','Raw'),('Pretrained-Q','Raw'),('Pretrained-H','Pretrained-Q')):
            paired=[]
            for seed in SEEDS:
                l=next(r for r in per_seed if r['arm']==left and r['seed']==seed)
                r=next(r for r in per_seed if r['arm']==right and r['seed']==seed)
                paired.append(l['grand_macro_mean_angle_deg']-r['grand_macro_mean_angle_deg'])
            contrasts.append({'left':left,'right':right,'paired_seed_mean_angle_delta_deg':float(np.mean(paired)),
                'paired_seed_delta_sd_deg':float(np.std(paired,ddof=1)),'per_seed_deltas':paired,
                'negative_delta_means_lower_error':True,'statistical_significance_claim':False})
        def csv_save(name,rows):
            f=io.StringIO(newline='');writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
            text=f.getvalue();(self.out/name).write_text(text,encoding='utf-8');self.store.bytes('logs','final/'+name,text.encode())
        csv_save('per_recording_metrics.csv',per_record);csv_save('per_deployment_metrics.csv',metrics)
        csv_save('per_seed_macro_pooled.csv',per_seed);csv_save('arm_seed_summary.csv',summaries)
        self.store.json('logs','final/paired_comparisons.json',contrasts);write_json(self.out/'paired_comparisons.json',contrasts)
        before=json.loads((self.run/'existing_files_before.json').read_text())
        self.check('all_prior_protected_files_unchanged',all(sha_stream(ROOT/p)==v for p,v in before.items()),count=len(before))
        self.check('protocol_and_73_manifests_unchanged',sha_stream(PROTOCOL)==PIN and self.store.guard.verify_manifests()['count']==73)
        self.check('no_git_index_changes',not subprocess.check_output(['git','diff','--cached','--name-only'],cwd=ROOT,text=True).strip())
        self.check('all_registered_evaluations_complete',len(per_record)==225 and len(metrics)==45 and len(per_seed)==15)
        report=['# Experiment 33: completed registered benchmark','',
          'All 90 candidates completed 5,000 updates; 45 selected checkpoints were locked using development labels before deployment evaluation.',
          'Predictive results below are separate from implementation checks. Lower angular error is better. No confirmatory significance or unseen-wavelength generalization claim is made.','',
          '| Arm | Grand macro mean angle, seed mean +/- SD | Average-recording P95, seed mean +/- SD |',
          '|---|---:|---:|']
        for r in summaries:
            report.append(f"| {r['arm']} | {r['grand_macro_mean_angle_deg_seed_mean']:.4f} +/- {r['grand_macro_mean_angle_deg_seed_sd']:.4f} | {r['grand_macro_avg_recording_p95_deg_seed_mean']:.4f} +/- {r['grand_macro_avg_recording_p95_deg_seed_sd']:.4f} |")
        report+=['','Paired contrasts use the same three seeds and exact evaluation origins. Negative left-minus-right deltas indicate lower mean angular error.']
        for c in contrasts:report.append(f"- {c['left']} minus {c['right']}: {c['paired_seed_mean_angle_delta_deg']:.4f} degrees (paired-delta SD {c['paired_seed_delta_sd_deg']:.4f}).")
        report+=['','Validation: frozen backbones, finite gradients/outputs, checkpoint parity, target-index isolation, independent metric recomputation, storage readback hashes and frozen-file checks all passed.',
          'Limitations: historical data were previously examined; temporal dependence and expanding prefixes; three seeds; Q is a patch representation; no unseen-wavelength test; headline Advanced/Moirai scores use potentially different protocols.',
          'Full per-recording/deployment/macro/pooled CSVs, all training logs, 4,500 checkpoints, development predictions and final evaluation predictions are retained. No commit or push.']
        text='\n'.join(report)+'\n';(self.out/'FINAL_REPORT.md').write_text(text,encoding='utf-8');self.store.bytes('logs','final/FINAL_REPORT.md',text.encode())
        # Publication artifact: registered arm order, seed SD error bars (not confidence intervals).
        import html
        ymax=max(r['grand_macro_mean_angle_deg_seed_mean']+r['grand_macro_mean_angle_deg_seed_sd'] for r in summaries)*1.15
        svg=['<svg xmlns="http://www.w3.org/2000/svg" width="800" height="420">','<rect width="100%" height="100%" fill="white"/>',
             '<text x="35" y="25" font-family="sans-serif">Experiment 33: grand macro mean angular error; three-seed mean and SD</text>']
        for i,r in enumerate(summaries):
            x=70+i*145;m=r['grand_macro_mean_angle_deg_seed_mean'];sd=r['grand_macro_mean_angle_deg_seed_sd'];y=355-290*m/ymax
            svg += [f'<rect x="{x}" y="{y:.2f}" width="80" height="{355-y:.2f}" fill="#3675ad"/>',
              f'<path d="M {x+40} {355-290*(m+sd)/ymax:.2f} V {355-290*(m-sd)/ymax:.2f}" stroke="black"/>',
              f'<text x="{x}" y="380" font-family="sans-serif" font-size="13">{html.escape(r["arm"])}</text>',
              f'<text x="{x}" y="{y-8:.2f}" font-family="sans-serif">{m:.2f} deg</text>']
        svg.append('</svg>');chart='\n'.join(svg);(self.out/'mean_angle_seed_summary.svg').write_text(chart,encoding='utf-8')
        self.store.bytes('logs','final/mean_angle_seed_summary.svg',chart.encode())
        self.store.json('logs','final/validation_checks.json',self.checks)
        self.store.json('manifests','final_artifact_inventory.json',self.store.inventory)
        self.progress(status='complete',stage='all_registered_comparisons_validated',selected_evaluations=45,
            scientific_conclusion='All registered comparisons evaluated; see final report; no automatic generic success claim')

    def execute(self):
        self.preflight()
        self.train_group(Features(self.data,self.store),['Raw'],SEEDS)
        feat=self.build_cache('Pretrained');self.train_group(feat,['Pretrained-H','Pretrained-Q'],SEEDS);feat.close();self.archive_cache('Pretrained')
        for seed in SEEDS:
            tag=f'Random_{seed}';feat=self.build_cache(tag);self.train_group(feat,['Random-H','Random-Q'],(seed,));feat.close();self.archive_cache(tag)
        self.evaluate_locked()


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--validate-only',action='store_true');args=ap.parse_args()
    torch.set_num_threads(4);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
    require(str(torch.__version__)=='2.4.1+cpu','Pinned CPU Torch version differs')
    cfg=StorageConfig.load()
    if args.validate_only:
        guard=StorageGuard(cfg);guard.require_ready();require(sha_stream(PROTOCOL)==PIN,'Protocol changed')
        for seed in SEEDS:
            for arm,n in (('Raw',31171),('Pretrained-H',31075)):
                first=initial_head(arm,seed);second=initial_head(arm,seed)
                require(sum(p.numel() for p in first.parameters())==n,'Wrong head count')
                require(V.digest_parameters(first)==V.digest_parameters(second),'Head initialization is not reproducible')
        print('Validation-only PASS: approved roots/gates, all 73 manifests, frozen protocol, paired heads and exact parameter counts. No training.',flush=True)
        return 0
    job=None
    import ctypes
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001) # temporary system-sleep inhibition, display may sleep
    try:
        job=Benchmark(cfg);job.execute();return 0
    except BaseException:
        failure={'status':'stopped_on_failure','traceback':traceback.format_exc(),'scientific_conclusion':None,
            'automatic_retry':False,'protocol_changed':False,'selection_and_metrics_valid_only_if_complete':True}
        if job is not None:
            failure.update(active_run=job.active,last_progress=job.state,unflushed_update_records=job.current_log,
                           artifact_inventory=job.store.inventory,supervision_reads=job.data.supervision_reads)
            write_json(job.out/'FAILURE.json',failure)
            try:job.progress(status='stopped_on_failure',stage='failure_requires_review',scientific_conclusion=None)
            except Exception:pass
        else:
            target=BASE/'runs'/cfg.run_id/'STARTUP_FAILURE.json';write_json(target,failure)
        print(failure['traceback'],file=sys.stderr,flush=True);return 1
    finally:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)

if __name__=='__main__':sys.exit(main())
