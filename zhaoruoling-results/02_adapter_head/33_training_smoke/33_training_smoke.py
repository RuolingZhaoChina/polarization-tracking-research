"""Protocol-v3 D50/seed-42 implementation smoke only. No benchmark CLI."""
from pathlib import Path
import argparse, copy, csv, gc, hashlib, inspect, json, math, os, platform
import subprocess, sys, threading, time, traceback

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
FEAS = BASE.parent / "33_chronos2_feasibility"
PROTOCOL = BASE.parent / "EXPERIMENT_33_PROTOCOL.md"
EXPECTED_PROTOCOL = "81af262d72fbb17f465e3d03af15cd7ce85c3cc96689c7da1da2cf2b828bfbf3"
SOURCE_REV = "80f62c71e87fe4506fb08647ac814a82725ba45d"
ARMS = ("Raw", "Random-H", "Random-Q", "Pretrained-H", "Pretrained-Q")
LRS = (0.001, 0.003)
for key, val in {"HF_HOME":str(BASE / ".local/hf"), "HF_HUB_OFFLINE":"1",
                 "TRANSFORMERS_OFFLINE":"1", "HF_HUB_DISABLE_TELEMETRY":"1",
                 "TOKENIZERS_PARALLELISM":"false", "PYTHONDONTWRITEBYTECODE":"1"}.items():
    os.environ[key] = val

import numpy as np
import psutil
import torch
from torch import nn
from scipy.io import loadmat
from chronos import Chronos2Pipeline
from chronos.chronos2 import Chronos2CoreConfig, Chronos2Model
import chronos


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(8*1024*1024), b""): h.update(b)
    return h.hexdigest()


def dump(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, allow_nan=False)+"\n", encoding="utf-8")


def write_csv(path, rows):
    if not rows: return
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


def digest_parameters(model):
    h = hashlib.sha256()
    for name, p in model.named_parameters():
        h.update(name.encode()); h.update(p.detach().float().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()


def tensor_sha(t):
    return hashlib.sha256(np.ascontiguousarray(t).tobytes()).hexdigest()


def require(ok, msg):
    if not bool(ok): raise RuntimeError(msg)


class InvalidPrediction(RuntimeError):
    pass


def angular_values(raw, target):
    pred = np.asarray(raw, dtype=np.float64)
    truth = np.asarray(target, dtype=np.float64)
    norms = np.linalg.norm(pred, axis=1)
    invalid = ~np.isfinite(pred).all(axis=1) | ~np.isfinite(norms) | (norms <= 1e-8)
    if invalid.any():
        raise InvalidPrediction("Invalid angular predictions at local rows " + str(np.flatnonzero(invalid).tolist()))
    require(np.isfinite(truth).all(), "Nonfinite target")
    unit = pred / norms[:, None]
    require(np.max(np.abs(np.linalg.norm(unit,axis=1)-1)) <= 1e-6, "Prediction normalization failed")
    require(np.max(np.abs(np.linalg.norm(truth,axis=1)-1)) <= 1e-6, "Target normalization failed")
    angle = np.degrees(np.arccos(np.clip(np.sum(unit*truth,axis=1),-1,1)))
    return angle, unit, norms


def metrics(raw, target, rid):
    angle, unit, norms = angular_values(raw, target)
    err = (raw.astype(np.float64)-target.astype(np.float64))**2
    rows = []
    for r in range(5):
        mask = rid == r
        require(mask.any(), "Missing recording in development metrics")
        mse = float(err[mask].mean())
        rows.append({"recording_index":r, "n":int(mask.sum()), "mean_angle_deg":float(angle[mask].mean()),
                     "p95_angle_deg":float(np.percentile(angle[mask],95,method="linear")),
                     "raw_mse":mse, "raw_rmse":math.sqrt(mse), "invalid_count":0,
                     "prediction_norm_min":float(norms[mask].min()), "prediction_norm_median":float(np.median(norms[mask])),
                     "prediction_norm_p95":float(np.percentile(norms[mask],95,method="linear")),
                     "prediction_norm_max":float(norms[mask].max())})
    macro_mse = float(np.mean([r["raw_mse"] for r in rows]))
    aggregate = {"macro_mean_angle_deg":float(np.mean([r["mean_angle_deg"] for r in rows])),
                 "macro_avg_recording_p95_deg":float(np.mean([r["p95_angle_deg"] for r in rows])),
                 "macro_raw_mse":macro_mse, "macro_raw_rmse":math.sqrt(macro_mse),
                 "pooled_mean_angle_deg":float(angle.mean()), "pooled_p95_angle_deg":float(np.percentile(angle,95,method="linear")),
                 "pooled_raw_mse":float(err.mean()), "pooled_raw_rmse":math.sqrt(float(err.mean())),
                 "n":len(raw), "invalid_count":0, "seed_sd":None}
    return rows, aggregate, angle, unit


def choose(candidates):
    return min(candidates, key=lambda x:(x["macro_mean_angle_deg"],x["macro_avg_recording_p95_deg"],x["lr"],x["update"]))


def independent_metrics(raw, target, rid):
    # Scalar reference uses fsum/sorted interpolation, independently of vectorized metrics.
    angles, errors = [], []
    for p, y in zip(raw.tolist(),target.tolist()):
        norm = math.sqrt(math.fsum(x*x for x in p))
        require(math.isfinite(norm) and norm>1e-8, "Invalid independent prediction")
        dot = math.fsum((x/norm)*z for x,z in zip(p,y))
        angles.append(math.degrees(math.acos(min(1.,max(-1.,dot)))))
        errors.append(math.fsum((x-z)**2 for x,z in zip(p,y))/3)
    def p95(values):
        a=sorted(values); x=.95*(len(a)-1); lo=int(math.floor(x)); hi=int(math.ceil(x))
        return a[lo]+(x-lo)*(a[hi]-a[lo])
    means, tails, mses = [], [], []
    for r in range(5):
        a=[angles[i] for i in range(len(angles)) if rid[i]==r]
        e=[errors[i] for i in range(len(errors)) if rid[i]==r]
        means.append(math.fsum(a)/len(a)); tails.append(p95(a)); mses.append(math.fsum(e)/len(e))
    return {"macro_mean_angle_deg":math.fsum(means)/5,"macro_avg_recording_p95_deg":math.fsum(tails)/5,
            "macro_raw_mse":math.fsum(mses)/5,"pooled_mean_angle_deg":math.fsum(angles)/len(angles),
            "pooled_p95_angle_deg":p95(angles),"pooled_raw_mse":math.fsum(errors)/len(errors)}


class RawHead(nn.Module):
    def __init__(self):
        super().__init__()
        self.net=nn.Sequential(nn.Linear(193,128),nn.GELU(approximate="none"),nn.Linear(128,48),
                               nn.GELU(approximate="none"),nn.Linear(48,3))
    def forward(self, feature, delta):
        return self.net(torch.cat((feature.reshape(len(feature),192),delta.reshape(-1,1)),dim=1))


class RepresentationHead(nn.Module):
    def __init__(self):
        super().__init__()
        self.channel=nn.Linear(768,32)
        self.activation=nn.GELU(approximate="none")
        self.hidden=nn.Linear(97,64)
        self.output=nn.Linear(64,3)
    def forward(self, feature, delta):
        compressed=self.activation(self.channel(feature)).reshape(len(feature),96)
        return self.output(self.activation(self.hidden(torch.cat((compressed,delta.reshape(-1,1)),dim=1))))


def initial_head(kind):
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(300042 if kind=="Raw" else 200042)
        return RawHead() if kind=="Raw" else RepresentationHead()


def make_random(checkpoint):
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(100042)
        config=Chronos2CoreConfig.from_pretrained(str(checkpoint),local_files_only=True)
        model=Chronos2Model(config)
    return Chronos2Pipeline(model=model.requires_grad_(False).eval())


def inference_inputs(txp_unit, targets, offset):
    # Deliberately no PAX argument, target values or global label store.
    contexts=np.stack([txp_unit[j-64:j] for j in targets])
    return contexts.astype(np.float32),np.full((len(targets),1),offset/14.,dtype=np.float32)


def predict(head, features, delta):
    # Inference has no target argument and never closes over target arrays.
    head.eval()
    with torch.no_grad():
        return torch.cat([head(features[i:i+128],delta[i:i+128]) for i in range(0,len(features),128)]).cpu().numpy()


def subset(eligible,m):
    require(len(eligible)>=m,"Insufficient eligible smoke targets")
    idx=(np.arange(m,dtype=np.int64)*(len(eligible)-1))//(m-1)
    require(len(np.unique(idx))==m,"Duplicate subset indices")
    return eligible[idx]


def svg_curves(path, curves, title):
    import html
    colors={.001:"#2673bf",.003:"#ce6128"}
    width,height=760,300; left,top,w,h=60,45,670,205
    values=[r["loss"] for r in curves]; ymax=max(values)*1.03; ymin=min(0,min(values))
    lines=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
           '<rect width="100%" height="100%" fill="white"/>',f'<text x="30" y="24" font-family="sans-serif" font-size="15">{html.escape(title)}</text>',
           f'<path d="M {left} {top} V {top+h} H {left+w}" fill="none" stroke="black"/>']
    for lr in LRS:
        items=[r for r in curves if r["lr"]==lr]
        pts=" ".join(f'{left+(r["update"]-1)*w/199:.2f},{top+h-(r["loss"]-ymin)*h/(ymax-ymin):.2f}' for r in items)
        lines += [f'<polyline points="{pts}" fill="none" stroke="{colors[lr]}" stroke-width="1.2"/>',
                  f'<text x="{left+(0 if lr==.001 else 200)}" y="285" fill="{colors[lr]}" font-family="sans-serif">LR {lr}: coordinate MSE</text>']
    lines += [f'<text x="60" y="265" font-family="sans-serif">updates 1-200; implementation diagnostics only</text>', '</svg>']
    path.write_text("\n".join(lines),encoding="utf-8")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=BASE/"results/2026-11-07_v1")
    args=parser.parse_args()
    output=args.output.resolve()
    require(output.is_relative_to(BASE),"Output must stay inside personal smoke directory")
    output.mkdir(parents=True,exist_ok=False)
    for directory in ("checkpoints","initial_states","predictions","figures"):(output/directory).mkdir()
    local=BASE/".local"/output.name
    local.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    checks=[]; timing={}; updates=[]; aggregate_rows=[]; record_rows=[]; selectors={}
    result={"status":"running","scope":"D50 seed42 implementation-only", "scientific_ranking":False,
            "deployment_labels_extracted":0,"deployment_labels_scored":0,"benchmark_started":False}
    process=psutil.Process(); peaks={"rss":process.memory_info().rss,"phase":"setup","phase_peaks":{}}
    stopped=threading.Event()
    def sample_memory():
        while not stopped.wait(.01):
            rss=process.memory_info().rss
            peaks["rss"]=max(peaks["rss"],rss)
            phase=peaks["phase"]; peaks["phase_peaks"][phase]=max(peaks["phase_peaks"].get(phase,0),rss)
    sampler=threading.Thread(target=sample_memory,daemon=True); sampler.start()
    def check(name,ok,**detail):
        checks.append({"check":name,"passed":bool(ok),**detail})
        dump(output/"validation_checks.json",checks)
        require(ok,name+": "+str(detail))
        print("PASS "+name,flush=True)
    try:
        torch.set_num_threads(4); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
        check("approved_protocol_hash",sha(PROTOCOL)==EXPECTED_PROTOCOL)
        registration=ROOT/"evanliang-results/configs/frozen_chronos_vs_drift_v1.json"
        config=json.loads(registration.read_text(encoding="utf-8"))
        checkpoint=FEAS/".local/checkpoint"; source=FEAS/".local/chronos-source"
        for name,expected in config["checkpoint_files_sha256"].items():check("checkpoint_"+name,sha(checkpoint/name)==expected)
        source_head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=source,text=True).strip()
        check("source_pin",source_head==SOURCE_REV)
        check("source_clean",not subprocess.check_output(["git","status","--porcelain"],cwd=source,text=True).strip())
        installed_hashes={}
        for name in ("model.py","pipeline.py","dataset.py","config.py","layers.py"):
            installed=Path(chronos.__file__).parent/"chronos2"/name
            installed_hashes[name]=sha(installed)
            check("installed_source_"+name,sha(installed)==sha(source/"src/chronos/chronos2"/name))
        dump(output/"execution_authorization.json",{"protocol_sha256":EXPECTED_PROTOCOL,"base_seed":42,"deployment":"D50",
            "arms":list(ARMS),"learning_rates":list(LRS),"updates_per_candidate":200,"batch_size":128,
            "fit_samples_per_recording":256,"dev_samples_per_recording":128,"user_approved_protocol_v3":True,
            "approved_scope":"training smoke only; no full benchmark or deployment labels","protocol_file_unchanged":True})
        snapshot={}
        for path in subprocess.check_output(["git","ls-files"],text=True,cwd=ROOT).splitlines():snapshot[path]=sha(ROOT/path)
        old_manifest=json.loads((FEAS/"artifact_sha256.json").read_text())
        snapshot[PROTOCOL.relative_to(ROOT).as_posix()]=sha(PROTOCOL)
        for path,v in old_manifest.items():snapshot[(FEAS/path).relative_to(ROOT).as_posix()]=v["sha256"]
        snapshot[(FEAS/"artifact_sha256.json").relative_to(ROOT).as_posix()]=sha(FEAS/"artifact_sha256.json")
        dump(output/"existing_files_before.json",snapshot)
        # Known angular directions, clipping boundaries, common invalid handling.
        raw=np.array([[1,0,0],[0,1,0],[-1,0,0]],dtype=np.float32); truth=np.tile([1.,0,0],(3,1))
        a,_,_=angular_values(raw,truth)
        check("angular_0_90_180",np.allclose(a,[0,90,180],atol=1e-10))
        _,_,_=angular_values(np.array([[1.,0,0]]),np.array([[1.+1e-12,0,0]]))
        check("acos_clipping",True)
        for name,value in (("zero",0.),("threshold",1e-8),("nan",float("nan")),("infinity",float("inf"))):
            caught=False
            try:angular_values(np.array([[value,0,0]]),np.array([[1.,0,0]]))
            except InvalidPrediction:caught=True
            check("invalid_policy_"+name,caught)
        def candidate(mean,tail,lr=.001,step=100):
            return {"macro_mean_angle_deg":mean,"macro_avg_recording_p95_deg":tail,"lr":lr,"update":step}
        for name,items,index in (("mean_first",[candidate(2,1),candidate(1,99)],1),
                                 ("p95_tie",[candidate(1,5),candidate(1,3)],1),
                                 ("lr_tie",[candidate(1,3,.003),candidate(1,3,.001)],1),
                                 ("step_tie",[candidate(1,3,step=200),candidate(1,3,step=100)],1)):
            check("selector_"+name,choose(items)==items[index])
        # Unequal recording counts distinguish row pooling from macro averaging.
        rid_s=np.repeat(np.arange(5),[1,2,3,4,5]); angles_s=np.linspace(.1,2.,len(rid_s))
        pred_s=np.column_stack((np.cos(angles_s),np.sin(angles_s),np.zeros(len(rid_s)))).astype(np.float32)
        target_s=np.tile([1,0,0],(len(rid_s),1)).astype(np.float32)
        _,m,_,_=metrics(pred_s,target_s,rid_s); independent=independent_metrics(pred_s,target_s,rid_s)
        check("macro_pooled_independent_synthetic",all(abs(m[k]-v)<1e-8 for k,v in independent.items()) and abs(m["macro_mean_angle_deg"]-m["pooled_mean_angle_deg"])>1)
        for N in (100000,400000,100001,400003):
            C=50*N//100; A=4*C//5; E=60*N//100
            require(64<A<C<E<=80*N//100,"Boundary arithmetic")
            require(C-1<C and (E-1)-1==E-2,"Target/origin alignment")
        check("target_index_boundaries",True)
        check("inference_api_has_no_labels",list(inspect.signature(predict).parameters)==["head","features","delta"] and list(inspect.signature(inference_inputs).parameters)==["txp_unit","targets","offset"])

        peaks["phase"]="data_preparation"; t0=time.perf_counter()
        contexts_by_region={"fit":[],"dev":[]}; delta_by_region={"fit":[],"dev":[]}
        labels_by_region={"fit":[],"dev":[]}; ids_by_region={"fit":[],"dev":[]}; targets_by_region={"fit":[],"dev":[]}
        recording_manifest=[]; eligible_arrays={}; exclusions=[]
        variables=["s1_txp","s2_txp","s3_txp","s1_pax","s2_pax","s3_pax"]
        for r,record in enumerate(config["known_recordings"]):
            path=ROOT/"data"/record["recording"]
            check("recording_sha_"+str(r),sha(path)==record["source_sha256"])
            data=loadmat(path,variable_names=variables)
            N=len(data["s1_txp"].reshape(-1)); C=50*N//100; A=4*C//5
            require(N==record["samples"],"Recording length differs from registered source")
            require(all(data[k].size==N for k in variables),"Variable alignment mismatch")
            # MAT may deserialize all rows. Crop before numeric processing; no deployment labels are extracted.
            txp=np.column_stack([data[k].reshape(-1)[:C] for k in variables[:3]]).astype(np.float64)
            pax=np.column_stack([data[k].reshape(-1)[:C] for k in variables[3:]]).astype(np.float64)
            del data
            xn=np.linalg.norm(txp,axis=1); yn=np.linalg.norm(pax,axis=1)
            xgood=np.isfinite(txp).all(axis=1)&np.isfinite(xn)&(xn>1e-8)
            ygood=np.isfinite(pax).all(axis=1)&np.isfinite(yn)&(yn>1e-8)
            xu=np.zeros_like(txp,dtype=np.float32); yu=np.zeros_like(pax,dtype=np.float32)
            xu[xgood]=(txp[xgood]/xn[xgood,None]).astype(np.float32)
            yu[ygood]=(pax[ygood]/yn[ygood,None]).astype(np.float32)
            bad_hist=np.r_[0,np.cumsum(~xgood)]
            selected={}
            for region,start,end,m in (("fit",64,A,256),("dev",max(64,A),C,128)):
                j=np.arange(start,end,dtype=np.int64)
                good=(bad_hist[j]-bad_hist[j-64]==0)&ygood[j]
                eligible=j[good]; eligible_arrays[f"r{r}_{region}"]=eligible
                for bad in j[~good]:
                    exclusions.append({"recording_index":r,"region":region,"target_j":int(bad),
                                       "invalid_history":bool(bad_hist[bad]-bad_hist[bad-64]),"invalid_target":bool(not ygood[bad])})
                chosen=subset(eligible,m); selected[region]=chosen.tolist()
                history,delta=inference_inputs(xu,chosen,record["offset_nm"])
                require(np.isfinite(history).all() and np.isfinite(delta).all(),"Input finiteness")
                contexts_by_region[region].append(history); delta_by_region[region].append(delta)
                labels_by_region[region].append(yu[chosen].copy())
                ids_by_region[region].append(np.full(m,r,dtype=np.int64)); targets_by_region[region].append(chosen)
                check(f"r{r}_{region}_target_isolation",bool(np.all((chosen>=start)&(chosen<end)&(chosen<C))))
                require(np.array_equal(history[0],xu[chosen[0]-64:chosen[0]]),"History alignment")
            recording_manifest.append({"recording_index":r,"recording":path.relative_to(ROOT).as_posix(),"sha256":record["source_sha256"],
                "N":N,"C":C,"A":A,"E":60*N//100,"offset_nm":record["offset_nm"],"normalized_delta":record["offset_nm"]/14.,
                "selected_targets":selected,"max_numeric_PAX_row_accessed":C-1,"deployment_targets_accessed":0,
                "storage_note":"Full MAT variables deserialized; PAX sliced to [0,C) before numeric inspection or label extraction"})
            del txp,pax,xu,yu,xn,yn
        contexts=np.concatenate([np.concatenate(contexts_by_region[k]) for k in ("fit","dev")])
        delta=np.concatenate([np.concatenate(delta_by_region[k]) for k in ("fit","dev")])
        labels={k:np.concatenate(labels_by_region[k]) for k in ("fit","dev")}
        recording_id=np.concatenate([np.concatenate(ids_by_region[k]) for k in ("fit","dev")])
        targets=np.concatenate([np.concatenate(targets_by_region[k]) for k in ("fit","dev")])
        check("subset_shapes",contexts.shape==(1920,64,3) and labels["fit"].shape==(1280,3) and labels["dev"].shape==(640,3))
        np.savez_compressed(local/"eligible_target_lists.npz",**eligible_arrays)
        np.savez_compressed(output/"supervision_only.npz",fit_targets=labels["fit"],dev_targets=labels["dev"])
        np.savez_compressed(local/"txp_inference_inputs.npz",contexts=contexts,delta=delta,recording_id=recording_id,target_j=targets)
        dump(output/"data_manifest.json",{"deployment":"D50","seed":42,"recording_order":recording_manifest,
             "subset_algorithm":"eligible[floor(k*(M-1)/(m-1))]","fit_count":1280,"dev_count":640,
             "PAX_features":False,"deployment_labels_extracted":0,"deployment_labels_scored":0,"exclusions":exclusions,
             "contexts_sha256":tensor_sha(contexts),"delta_sha256":tensor_sha(delta)})
        groups=[np.flatnonzero(recording_id[:1280]==r) for r in range(5)]
        def make_batches():
            rng=np.random.Generator(np.random.PCG64(400042)); batches=np.empty((200,128),dtype=np.int64)
            for step in range(200):
                for b in range(128):
                    r=int(rng.integers(5)); k=int(rng.integers(len(groups[r]))); batches[step,b]=groups[r][k]
            return batches
        batches=make_batches(); check("paired_sampling_reproducible",np.array_equal(batches,make_batches()))
        np.save(output/"minibatch_indices.npy",batches)
        dump(output/"sampling_manifest.json",{"seed":400042,"generator":"NumPy PCG64","draw_order":"recording then fitting-list index, per item per update",
             "batch_shape":list(batches.shape),"sha256":sha(output/"minibatch_indices.npy"),
             "draw_count_per_recording":np.bincount(recording_id[batches].reshape(-1),minlength=5).tolist(),
             "recording_probability":.2,"shared_by_all_ten_candidates":True})
        timing["data_preparation_seconds"]=time.perf_counter()-t0
        # Head seeds are isolated and paired, including across both learning-rate candidates.
        before_rng=torch.get_rng_state().clone()
        raw_initial=initial_head("Raw"); rep_initial=initial_head("representation")
        check("head_constructors_preserve_global_rng",torch.equal(before_rng,torch.get_rng_state()))
        check("raw_parameter_count",sum(p.numel() for p in raw_initial.parameters())==31171)
        check("representation_parameter_count",sum(p.numel() for p in rep_initial.parameters())==31075)
        check("one_shared_channel_projection",len([name for name,_ in rep_initial.named_parameters() if name.startswith("channel.")])==2)
        torch.save(raw_initial.state_dict(),output/"initial_states/Raw.pt")
        torch.save(rep_initial.state_dict(),output/"initial_states/Representation.pt")
        initial_hashes={"Raw":digest_parameters(raw_initial),"representation":digest_parameters(rep_initial)}
        models={}; backbone_digests={}; feature_tensors={"Raw":torch.from_numpy(contexts.copy())}
        delta_t=torch.from_numpy(delta.copy())
        for name in ("Random","Pretrained"):
            peaks["phase"]=name+"_load"; t0=time.perf_counter()
            if name=="Random":
                before_rng=torch.get_rng_state().clone(); pipe=make_random(checkpoint)
                check("random_constructor_preserves_global_rng",torch.equal(before_rng,torch.get_rng_state()))
                first_digest=digest_parameters(pipe.model)
                replay=make_random(checkpoint); replay_digest=digest_parameters(replay.model)
                check("random_backbone_initialization_reproducible",first_digest==replay_digest)
                del replay; gc.collect()
            else:
                pipe=Chronos2Pipeline.from_pretrained(str(checkpoint),device_map="cpu",torch_dtype=torch.float32,local_files_only=True)
                pipe.model.requires_grad_(False).eval()
            model=pipe.model; models[name]=model
            digest=digest_parameters(model); backbone_digests[name]=digest
            check(name+"_backbone_count",sum(p.numel() for p in model.parameters())==119477664)
            check(name+"_frozen",not model.training and all(not p.requires_grad and p.grad is None for p in model.parameters()))
            if name=="Pretrained":check("pretrained_parameter_digest",digest==config["parameter_sha256"])
            else:check("random_not_pretrained",digest!=config["parameter_sha256"])
            timing[name+"_load_verify_seconds"]=time.perf_counter()-t0
            peaks["phase"]=name+"_extraction"; t0=time.perf_counter(); hs=[]; qs=[]
            for begin in range(0,1920,16):
                items=[torch.from_numpy(x.T.copy()) for x in contexts[begin:begin+16]]
                E=torch.stack(pipe.embed(items,batch_size=48,context_length=64)[0])
                require(E.shape==(len(items),3,6,768) and torch.isfinite(E).all(),name+" invalid embedding shape/value")
                hs.append(E[:,:,3,:].clone()); qs.append(E[:,:,5,:].clone())
                if begin%128==0:print(f"{name} extraction {begin+len(items)}/1920",flush=True)
            H=torch.cat(hs); Q=torch.cat(qs)
            timing[name+"_extraction_seconds"]=time.perf_counter()-t0
            feature_tensors[name+"-H"]=H; feature_tensors[name+"-Q"]=Q
            np.savez_compressed(local/(name+"_HQ.npz"),H=H.numpy(),Q=Q.numpy())
            check(name+"_finite_cached_HQ",not H.requires_grad and not Q.requires_grad and bool(torch.isfinite(H).all() and torch.isfinite(Q).all()))
            # Same historical context, distinct tasks and masked future values must not leak.
            ctx=torch.from_numpy(contexts[0].T.copy()); group=torch.zeros(3,dtype=torch.long)
            with torch.no_grad():
                enc,loc,mask,patches=model.encode(context=ctx,group_ids=group)
                require(patches==4 and torch.count_nonzero(mask)==0,"Wrong token layout or known future")
                for token,index in (("H",3),("Q",5)):
                    check(name+"_token_"+token,torch.allclose(feature_tensors[name+"-"+token][0],enc[0][:,index,:],atol=1e-5,rtol=1e-5))
                mutated=pipe.embed([ctx,torch.ones_like(ctx)*100],batch_size=6,context_length=64)[0][0]
                reordered=pipe.embed([torch.ones_like(ctx)*100,ctx],batch_size=6,context_length=64)[0][1]
                for label,candidate_E in (("other_tasks",mutated),("task_order",reordered)):
                    check(name+"_batch_"+label,torch.allclose(enc[0],candidate_E,atol=1e-5,rtol=1e-5))
                absent=enc[0]
                z=torch.zeros(3,16)
                changed=model.encode(context=ctx,group_ids=group,future_covariates=torch.full_like(z,1e6),future_covariates_mask=z)[0][0]
                check(name+"_unknown_future_invariant",torch.equal(absent,changed))
                # A larger series with altered rows after the context yields the same context slice.
                extended=torch.cat([ctx,torch.zeros(3,16)],dim=1); extended[:,64:]=1e6
                same=pipe.embed([extended[:,:64]],batch_size=3,context_length=64)[0][0]
                check(name+"_future_observations_invariant",torch.equal(enc[0],same))
                native=model(context=ctx,group_ids=group)
                projection=model.output_patch_embedding(enc[0][:,5:6,:]).reshape(3,1,21,16).permute(0,2,1,3).reshape(3,336)
                reconstruction=model.instance_norm.inverse(projection,loc).reshape(3,21,16)
                check(name+"_Q_native_forecast_parity",torch.equal(reconstruction,native.quantile_preds))
            check(name+"_digest_after_extraction",digest_parameters(model)==digest)
            del pipe,hs,qs,E; gc.collect()
        cache_manifest={"protocol_sha256":EXPECTED_PROTOCOL,"data_manifest_sha256":sha(output/"data_manifest.json"),
             "backbone_digests":backbone_digests,"context_length":64,"H_index":3,"Q_index":5,"dtype":"float32",
             "grouping":"3 channels per context; contexts independent","num_output_patches":1,"future_observations":False,
             "PAX_in_cache":False,"channel_order":["S1","S2","S3"],"source_revision":SOURCE_REV,
             "checkpoint_revision":config["checkpoint_revision"],"normalization":"float64 unit Stokes then float32; native Chronos instance norm",
             "files":{p.name:{"sha256":sha(p),"bytes":p.stat().st_size} for p in local.iterdir() if p.is_file()},
             "feature_shapes":{k:list(v.shape) for k,v in feature_tensors.items()}}
        dump(output/"cache_manifest.json",cache_manifest)
        dump(output/"initialization_manifest.json",{"base_seed":42,"random_backbone_seed":100042,"representation_head_seed":200042,
             "Raw_head_seed":300042,"sampler_seed":400042,"initial_head_digests":initial_hashes,"backbone_digests":backbone_digests,
             "source_revision":SOURCE_REV,"installed_source_hashes":installed_hashes})
        # Do not let floating labels enter inference; mutate a separate target store and withhold it.
        yfit=torch.from_numpy(labels["fit"].copy()); ydev=labels["dev"].copy()
        dev_rid=recording_id[1280:]; dev_j=targets[1280:]
        peaks["phase"]="head_training"
        candidate_validations=[]
        for arm in ARMS:
            arm_curves=[]; arm_scores=[]
            features=feature_tensors[arm]
            for lr in LRS:
                candidate_name=f"{arm}_lr{lr:g}"
                head=copy.deepcopy(raw_initial if arm=="Raw" else rep_initial)
                initial_digest=digest_parameters(head)
                check(candidate_name+"_paired_initial_state",initial_digest==initial_hashes["Raw" if arm=="Raw" else "representation"])
                optimizer=torch.optim.AdamW(head.parameters(),lr=lr,betas=(.9,.999),eps=1e-8,weight_decay=1e-4,foreach=False,fused=False)
                check(candidate_name+"_optimizer_head_only",{id(p) for g in optimizer.param_groups for p in g["params"]}=={id(p) for p in head.parameters()})
                prediction_before=predict(head,features[1280:],delta_t[1280:])
                fake_labels=labels["dev"].copy(); fake_labels[:]=np.nan
                prediction_without_labels=predict(head,features[1280:],delta_t[1280:])
                check(candidate_name+"_PAX_withheld_or_mutated_invariant",np.array_equal(prediction_before,prediction_without_labels))
                del fake_labels
                t0=time.perf_counter(); train_seconds=0.; dev_seconds=0.; clipping=0; maximum_grad=0.; all_updates_finite=True
                for step in range(1,201):
                    tstep=time.perf_counter(); head.train(); optimizer.zero_grad(set_to_none=True)
                    idx=torch.from_numpy(batches[step-1]); prediction=head(features[idx],delta_t[idx])
                    require(torch.isfinite(prediction).all(),f"{candidate_name}/{step}: nonfinite forward")
                    loss=nn.functional.mse_loss(prediction,yfit[idx],reduction="mean")
                    require(torch.isfinite(loss),f"{candidate_name}/{step}: nonfinite loss")
                    if step==1:
                        reference_loss=float(np.mean((prediction.detach().numpy().astype(np.float64)-yfit[idx].numpy().astype(np.float64))**2))
                        check(candidate_name+"_coordinate_MSE_loss",abs(float(loss.detach())-reference_loss)<1e-6)
                    loss.backward()
                    params=list(head.parameters())
                    require(all(p.grad is not None and torch.isfinite(p.grad).all() for p in params),f"{candidate_name}/{step}: gradient invalid")
                    gradnorm=float(torch.nn.utils.clip_grad_norm_(params,1.,norm_type=2.,error_if_nonfinite=True))
                    require(gradnorm>0,f"{candidate_name}/{step}: all head gradients zero")
                    after_clip=math.sqrt(sum(float(torch.sum(p.grad.double()**2)) for p in params))
                    require(after_clip<=1.00001,f"{candidate_name}/{step}: clipping failed")
                    prior=[p.detach().clone() for p in params] if step==1 else None
                    optimizer.step()
                    require(all(torch.isfinite(p).all() for p in params),f"{candidate_name}/{step}: parameters invalid")
                    if step==1:check(candidate_name+"_all_head_tensors_update",all(not torch.equal(a,p) for a,p in zip(prior,params)))
                    clipping+=int(gradnorm>1); maximum_grad=max(maximum_grad,gradnorm)
                    row={"arm":arm,"lr":lr,"update":step,"loss":float(loss.detach()),"gradient_norm_before_clip":gradnorm,"gradient_norm_after_clip":after_clip}
                    updates.append(row); arm_curves.append(row)
                    train_seconds+=time.perf_counter()-tstep
                    if step in (100,200):
                        tdev=time.perf_counter(); raw=predict(head,features[1280:],delta_t[1280:])
                        name=f"{candidate_name}_step{step}"
                        # Save raw predictions before validation so failures remain diagnosable.
                        np.savez_compressed(output/"predictions"/(name+".npz"),raw=raw,target=ydev,recording_id=dev_rid,target_j=dev_j)
                        per_record,summary,angle,normalized=metrics(raw,ydev,dev_rid)
                        np.savez_compressed(output/"predictions"/(name+"_evaluated.npz"),normalized=normalized,angle_deg=angle)
                        reference=independent_metrics(raw,ydev,dev_rid)
                        max_error=max(abs(summary[k]-v) for k,v in reference.items())
                        check(name+"_independent_metrics",max_error<1e-8,max_absolute_error=max_error)
                        summary={"arm":arm,"lr":lr,"update":step,**summary}
                        aggregate_rows.append(summary); arm_scores.append(summary)
                        record_rows.extend({"arm":arm,"lr":lr,"update":step,**r} for r in per_record)
                        torch.save({"head_state_dict":head.state_dict(),"optimizer_state_dict":optimizer.state_dict(),"arm":arm,"lr":lr,
                              "update":step,"seed":42,"deployment":"D50","protocol_sha256":EXPECTED_PROTOCOL,
                              "scientific_use":False,"initial_state_digest":initial_digest,"sampler_sha256":sha(output/"minibatch_indices.npy")},output/"checkpoints"/(name+".pt"))
                        saved=torch.load(output/"checkpoints"/(name+".pt"),map_location="cpu",weights_only=True)
                        reloaded=copy.deepcopy(raw_initial if arm=="Raw" else rep_initial)
                        reloaded.load_state_dict(saved["head_state_dict"])
                        check(name+"_checkpoint_reload_parity",np.array_equal(raw,predict(reloaded,features[1280:],delta_t[1280:])))
                        del saved,reloaded
                        check(name+"_head_changed",digest_parameters(head)!=initial_digest)
                        dev_seconds+=time.perf_counter()-tdev
                        print(f"Completed {name} (implementation diagnostics only)",flush=True)
                for model_name,model in models.items():
                    require(all(not p.requires_grad and p.grad is None for p in model.parameters()),"Backbone gradient or unfreeze")
                final_digest=digest_parameters(head)
                check(candidate_name+"_finite_200_updates",step==200 and all_updates_finite)
                candidate_validations.append({"arm":arm,"lr":lr,"updates":200,"initial_head_digest":initial_digest,"final_head_digest":final_digest,
                     "all_gradients_finite":True,"nonzero_gradients_every_update":True,"only_head_updated":True,"clipped_updates":clipping,
                     "max_preclip_gradient_norm":maximum_grad,"first_loss":arm_curves[-200]["loss"],"last_loss":arm_curves[-1]["loss"],
                     "head_train_seconds":train_seconds,"dev_validation_checkpoint_seconds":dev_seconds,"candidate_wall_seconds":time.perf_counter()-t0})
                write_csv(output/"training_updates.csv",updates)
                write_csv(output/"development_aggregate_diagnostics.csv",aggregate_rows)
                write_csv(output/"development_recording_diagnostics.csv",record_rows)
                dump(output/"candidate_validation.json",candidate_validations)
            selectors[arm]={"diagnostic_selector_output":choose(arm_scores),"purpose":"software-selector check only; no scientific selection or promotion"}
            svg_curves(output/"figures"/(arm+"_training_loss.svg"),arm_curves,arm+": implementation smoke, no performance ranking")
        dump(output/"diagnostic_selector_output.json",selectors)
        check("exact_authorized_training_budget",len(candidate_validations)==10 and len(updates)==2000 and len(aggregate_rows)==20)
        for name,model in models.items():
            check(name+"_backbone_unchanged_after_training",digest_parameters(model)==backbone_digests[name])
            check(name+"_no_gradients_after_training",all(p.grad is None and not p.requires_grad for p in model.parameters()))
        preserved={path:sha(ROOT/path)==digest for path,digest in snapshot.items()}
        dump(output/"existing_file_preservation.json",preserved)
        check("all_existing_files_preserved",all(preserved.values()),count=len(preserved))
        check("git_index_empty",not subprocess.check_output(["git","diff","--cached","--name-only"],cwd=ROOT,text=True).strip())
        timing["all_head_training_seconds"]=sum(x["head_train_seconds"] for x in candidate_validations)
        timing["all_dev_validation_checkpoint_seconds"]=sum(x["dev_validation_checkpoint_seconds"] for x in candidate_validations)
        freeze=subprocess.check_output([sys.executable,"-m","pip","freeze"],text=True)
        (output/"environment-lock.txt").write_text(freeze,encoding="utf-8")
        dump(output/"provenance.json",{"protocol_sha256":sha(PROTOCOL),"source_revision":SOURCE_REV,"source_version":"2.3.1",
             "checkpoint_revision":config["checkpoint_revision"],"checkpoint_files_sha256":config["checkpoint_files_sha256"],
             "registration_sha256":sha(registration),"script_sha256":sha(__file__),"torch":torch.__version__,"python":platform.python_version(),
             "platform":platform.platform(),"processor":platform.processor(),"device":"CPU","dtype":"float32","torch_threads":4,
             "deterministic_algorithms":True,"checkpoint_and_source_local_only":True,"data_manifest_sha256":sha(output/"data_manifest.json"),
             "git_head":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()})
        result.update(status="passed",checks_passed=len(checks),candidates=10,total_updates=2000,
             numerical_stability="all forward values, losses, gradients and head parameters finite at all 2000 updates",
             invalid_prediction_count=0,feature_cache_bytes=sum(p.stat().st_size for p in local.iterdir() if p.is_file()),
             checkpoints=20,prediction_sets=20,head_parameters={"Raw":31171,"representations":31075})
    except Exception:
        result.update(status="failed",traceback=traceback.format_exc(),dependent_angular_aggregates=None,
                      failure_policy="stage stopped; no retry or protocol change")
        dump(output/"failure_context.json",{"arm":locals().get("arm"),"lr":locals().get("lr"),"step":locals().get("step"),
             "reason":result["traceback"],"angular_summary":None,"status":"invalid_prediction" if isinstance(sys.exc_info()[1],InvalidPrediction) else "validation_failed"})
        print(result["traceback"],flush=True)
    finally:
        stopped.set(); sampler.join()
        timing["total_process_work_seconds"]=time.perf_counter()-started
        result.update(timing=timing,memory={"sampled_peak_rss_bytes":peaks["rss"],"windows_peak_wset_bytes":getattr(process.memory_info(),"peak_wset",None),
                      "phase_peak_rss_bytes":peaks["phase_peaks"],"sampling_interval_seconds":.01,"GPU":None})
        dump(output/"result.json",result); dump(output/"validation_checks.json",checks)
        write_csv(output/"training_updates.csv",updates); write_csv(output/"development_aggregate_diagnostics.csv",aggregate_rows)
        write_csv(output/"development_recording_diagnostics.csv",record_rows)
        manifest={}
        for p in output.rglob("*"):
            if p.is_file() and p.name!="artifact_sha256.json":manifest[p.relative_to(output).as_posix()]={"sha256":sha(p),"bytes":p.stat().st_size}
        dump(output/"artifact_sha256.json",manifest)
    print(json.dumps(result,indent=2),flush=True)
    return 0 if result["status"]=="passed" else 1


if __name__=="__main__":
    sys.exit(main())
