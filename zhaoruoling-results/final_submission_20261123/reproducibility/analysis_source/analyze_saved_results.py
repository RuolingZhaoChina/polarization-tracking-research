"""Analysis of saved artifacts only: no model imports, fitting, extraction or downloads.
Run from any directory with Python 3.11 + numpy, matplotlib, psutil.
Outputs only beneath this new analysis directory; refuses an existing RESULT.json.
"""
from pathlib import Path
from array import array
import csv,gzip,hashlib,itertools,json,math,os,platform,statistics,sys,time,traceback
BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[1]
PERSONAL=ROOT/'zhaoruoling-results'
CROSS=PERSONAL/'01_cross_signal_baselines'
ADAPTER=PERSONAL/'02_adapter_head'
FULL=ADAPTER/'33_full_benchmark'
RUN=FULL/'runs/2026-11-07_v1'
EXEC=RUN/'execution_publication_recovery_20261119_v1'
MAN=RUN/'manifests'
CORRECTED=CROSS/'results_corrected'
os.environ['MPLCONFIGDIR']=str(BASE/'.plot_config')
import numpy as np
# Standard-library Windows process counters avoid installing or importing psutil.
import ctypes, shutil
from types import SimpleNamespace
class ProcessCounters(ctypes.Structure):
 _fields_=[('cb',ctypes.c_uint32),('PageFaultCount',ctypes.c_uint32)]+[(n,ctypes.c_size_t) for n in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
class NativeProcess:
 def memory_info(self):
  if os.name!='nt':
   import resource
   peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
   return SimpleNamespace(rss=peak,peak_wset=peak)
  count=ProcessCounters();count.cb=ctypes.sizeof(count)
  dll=ctypes.windll.psapi;dll.GetProcessMemoryInfo.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_uint32]
  if not dll.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(count),count.cb):raise OSError('Cannot read bounded-analysis process counters')
  return SimpleNamespace(rss=count.WorkingSetSize,peak_wset=count.PeakWorkingSetSize)
psutil=SimpleNamespace(Process=NativeProcess,disk_usage=shutil.disk_usage,__version__='not imported; stdlib Win32 counters')
PROCESS=psutil.Process()
LIMIT=512*1024**2
SOURCES={}
CHECKS={}
START=time.perf_counter()

def guard():
 rss=PROCESS.memory_info().rss
 if rss>LIMIT:raise RuntimeError('Analysis RSS exceeded 512 MiB; preserve outputs and stop')
 for drive in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):
  if os.name=='nt' and psutil.disk_usage(drive).free<10_000_000_000:raise RuntimeError('Disk reserve below 10 GB')
 return rss

def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()

def source(p,expected=None):
 p=Path(p).resolve()
 if str(p) not in SOURCES:
  h=sha(p)
  if expected is not None:assert h.lower()==expected.lower(),str(p)
  SOURCES[str(p)]={'bytes':p.stat().st_size,'sha256':h}
 elif expected is not None:assert SOURCES[str(p)]['sha256'].lower()==expected.lower()
 return p

def loadjson(p):return json.loads(source(p).read_text(encoding='utf-8-sig'))
def rows(p):
 with source(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def csvout(name,data):
 data=list(data)
 if not data:return
 p=BASE/'tables'/name
 with p.open('x',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
def savejson(name,obj):
 with (BASE/name).open('x',encoding='utf-8') as f:json.dump(obj,f,indent=2,allow_nan=False)
def mmap(p):return np.load(source(p),mmap_mode='r',allow_pickle=False)
def close(a):
 if getattr(a,'_mmap',None) is not None:a._mmap.close()
def stats(x):
 x=np.asarray(x,dtype=np.float64);assert len(x)>0 and np.isfinite(x).all()
 return dict(n=len(x),mean_deg=float(np.mean(x)),median_deg=float(np.median(x)),p95_deg=float(np.quantile(x,.95)),max_deg=float(np.max(x)),fraction_gt10=float(np.mean(x>10)),fraction_gt30=float(np.mean(x>30)),fraction_gt90=float(np.mean(x>90)))
def burst(x,threshold=10):
 b=np.asarray(x)>threshold
 edges=np.diff(np.r_[False,b,False].astype(np.int8));start=np.flatnonzero(edges==1);end=np.flatnonzero(edges==-1)
 return dict(bursts_gt10=int(len(start)),longest_burst_gt10_rows=int(np.max(end-start)) if len(start) else 0)
def corr(a,b):return float(np.corrcoef(a,b)[0,1])
def independent_angle(p,y):
 return math.degrees(math.atan2(math.sqrt(sum(v*v for v in (p[1]*y[2]-p[2]*y[1],p[2]*y[0]-p[0]*y[2],p[0]*y[1]-p[1]*y[0]))),sum(a*b for a,b in zip(p,y))))

def analyze_rolling():
 print('Reading corrected rolling-calibration archives in bounded groups',flush=True)
 manifest=loadjson(CORRECTED/'run_manifest.json'); prior=loadjson(CORRECTED/'validation.json');assert prior['passed']
 local=loadjson(CROSS/'submission_metadata/local_artifacts.json')
 for x in local['artifacts']:
  if 'results_corrected/' in x['path']:source(ROOT/x['path'],x['sha256'])
 conditioning=rows(CORRECTED/'experiment31/31_calibration_conditioning.csv')
 conditioning_by={}
 for file,g in itertools.groupby(conditioning,key=lambda a:a['file']):conditioning_by[file]=list(g)
 csvout('31_saved_correlations.csv',rows(CORRECTED/'experiment31/31_correlations.csv'))
 # Audit original reports without reusing their uncorrected numeric rows.
 for rel in ('results/31_failure_diagnostics_summary.csv','results/31_failure_diagnostics_report.md'):
  if (CROSS/rel).exists():source(CROSS/rel)
 for p in CORRECTED.rglob('*.csv'):source(p)
 for p in CORRECTED.rglob('*.md'):source(p)
 refs={};record_rows=[];time_rows=[];age_rows=[];correlations=[];paired=[];overall={};max_angle_delta=0.;counts={}
 summary_maps={31:{r['file']:r for r in rows(CORRECTED/'experiment31/31_failure_diagnostics_summary.csv')},32:{(r['file'],int(r['refresh_stride_rows'])):r for r in rows(CORRECTED/'experiment32/32_calibration_refresh_summary.csv')}}
 for exp,rel in ((31,'experiment31/31_local_map_error_by_origin.csv.gz'),(32,'experiment32/32_calibration_refresh_predictions.csv.gz')):
  count=0
  with gzip.open(source(CORRECTED/rel),'rt',newline='',encoding='utf-8') as f:
   reader=csv.DictReader(f)
   key=lambda r:(r['file'],int(r.get('refresh_stride_rows',250)))
   for (file,stride),group in itertools.groupby(reader,key=key):
    guard();error=array('d');ages=array('i');targets=array('i');N=manifest['records'][file]['n_rows'];cutoff=4*N//5
    first=N//2+1
    for i,r in enumerate(group):
     origin=int(r['origin_row']);target=int(r['target_row']);available=int(r['calibration_available_after_row']);age=int(r['calibration_age_rows']);angle=float(r['angular_error_deg'])
     assert target==origin+1==first+i and target<cutoff and available<=origin and age==origin-available and 0<=age<stride and math.isfinite(angle)
     if i%2048==0:
      pred=[float(r['predicted_s'+str(c)]) for c in (1,2,3)];actual=[float(r['actual_s'+str(c)]) for c in (1,2,3)]
      norm=math.sqrt(sum(v*v for v in pred));ind=180. if norm<=1e-8 else independent_angle(pred,actual)
      max_angle_delta=max(max_angle_delta,abs(ind-angle))
     error.append(angle);ages.append(age);targets.append(target)
    x=np.asarray(error);a=np.asarray(ages);t=np.asarray(targets);assert len(x)==(3*N//10)-1
    count+=len(x);offset=float(r['delta_lambda_nm']);st=stats(x)
    record_rows.append(dict(experiment=exp,file=file,delta_lambda_nm=offset,stride_rows=stride,mean_age_rows=float(np.mean(a)),**st,**burst(x)))
    saved=summary_maps[exp][file if exp==31 else (file,stride)]
    assert abs(st['mean_deg']-float(saved['mean_angular_error_deg']))<1e-10
    assert abs(st['p95_deg']-float(saved['p95_angular_error_deg']))<1e-10
    for q in (50,60,70):
     use=(t>=q*N//100)&(t<(q+10)*N//100)
     time_rows.append(dict(experiment=exp,file=file,delta_lambda_nm=offset,stride_rows=stride,target_block=f'{q}-{q+10}%',**stats(x[use])))
    for b in range(10):
     use=np.minimum(a*10//stride,9)==b
     age_rows.append(dict(experiment=exp,file=file,delta_lambda_nm=offset,stride_rows=stride,age_fraction_bin=b,age_min=int(np.min(a[use])),age_max=int(np.max(a[use])),**stats(x[use])))
    if exp==31:
     refs[file]=np.array(x,copy=True)
     cond=conditioning_by[file];avail=np.array([int(v['available_after_row']) for v in cond]);assert np.all(np.diff(avail)>0)
     ix=np.searchsorted(avail,t-1,side='right')-1;assert np.all(ix>=0)
     gram=np.array([float(v['gram_condition_number']) for v in cond])[ix];coverage=np.array([float(v['trajectory_coverage_min_eig_over_trace']) for v in cond])[ix]
     correlations.append(dict(file=file,delta_lambda_nm=offset,n=len(x),error_age_pearson=corr(x,a),error_gram_condition_pearson=corr(x,gram),error_coverage_pearson=corr(x,coverage),error_log10_gram_condition_pearson=corr(x,np.log10(gram))))
    else:
     ref=refs[file];assert len(ref)==len(x);d=x-ref
     paired.append(dict(file=file,delta_lambda_nm=offset,stride_rows=stride,n=len(x),mean_delta_vs250_deg=float(np.mean(d)),p95_delta_vs250_deg=st['p95_deg']-float(np.quantile(ref,.95)),fraction_rows_lower_error_than250=float(np.mean(d<0)),fraction_rows_equal_error_to250=float(np.mean(d==0)),fraction_rows_higher_error_than250=float(np.mean(d>0))))
     if stride==250:assert np.array_equal(ref,x)
     overall.setdefault(stride,array('d')).extend(error)
    print(f'Experiment {exp}, offset {offset:+g}, stride {stride}: {len(x):,} saved errors analyzed',flush=True)
   counts[exp]=count
 overall_rows=[]
 for stride,x in sorted(overall.items()):
  st=stats(x);records=[r for r in record_rows if r['experiment']==32 and r['stride_rows']==stride]
  overall_rows.append(dict(stride_rows=stride,recording_macro_mean_deg=float(np.mean([r['mean_deg'] for r in records])),average_recording_p95_deg=float(np.mean([r['p95_deg'] for r in records])),**st))
 csvout('31_32_recording_metrics.csv',record_rows);csvout('31_32_temporal_blocks.csv',time_rows);csvout('31_32_age_bins.csv',age_rows);csvout('31_recomputed_correlations.csv',correlations);csvout('32_paired_vs_stride250.csv',paired);csvout('32_pooled_and_macro.csv',overall_rows)
 saved_corr=rows(CORRECTED/'experiment31/31_correlations.csv')
 assert all(abs(float(s[k])-v[k])<1e-10 for s,v in zip(saved_corr,correlations) for k in ('error_age_pearson','error_gram_condition_pearson','error_coverage_pearson'))
 CHECKS['rolling']=dict(rows31=counts[31],rows32=counts[32],strict_target_boundaries=True,same_origins_all_strides=True,stride250_saved_errors_exact=True,summaries_recomputed=True,correlations_recomputed=True,sampled_independent_angle_max_difference_deg=max_angle_delta)
 assert counts=={31:509995,32:2039980} and max_angle_delta<1e-6
 return record_rows,time_rows,age_rows,correlations,paired,overall_rows

def saved_angles(pred,truth):
 assert pred.shape==truth.shape and pred.ndim==2 and pred.shape[1]==3
 result=np.empty(len(pred),dtype=np.float64);ind_diff=0.;minnorm=math.inf
 for start in range(0,len(pred),4096):
  guard();p=np.array(pred[start:start+4096],dtype=np.float64);y=np.array(truth[start:start+4096],dtype=np.float64)
  norms=np.sqrt(np.einsum('ij,ij->i',p,p));assert np.isfinite(p).all() and np.isfinite(y).all() and np.all(norms>1e-8)
  minnorm=min(minnorm,float(np.min(norms)));dots=np.einsum('ij,ij->i',p/norms[:,None],y)
  result[start:start+len(p)]=np.degrees(np.arccos(np.clip(dots,-1,1)))
  # An independent direction-only atan2 check exposes float32 target-norm rounding.
  for i in (0,len(p)//2,len(p)-1):ind_diff=max(ind_diff,abs(independent_angle(p[i],y[i])-result[start+i]))
 return result,ind_diff,minnorm

def analyze33():
 print('Recomputing saved selected development predictions; no deployment scoring',flush=True)
 completed=loadjson(EXEC/'completed_candidates.json');selected=loadjson(EXEC/'selected_checkpoints.json');assert len(completed)==33 and len(selected)==16
 for c in completed:
  assert c['update']==5000 and c['finite_values_all_updates'] and not c['backbone_gradients']
  source(c['training_log']['path'],c['training_log']['sha256'])
 csvout('33_completed_candidate_inventory.csv',[{k:c.get(k) for k in ('candidate','arm','deployment','seed','lr','update','checkpoints','elapsed_seconds','finite_values_all_updates','backbone_gradients')} for c in completed])
 csvout('33_existing_selections_all16.csv',[{k:c[k] for k in ('arm','deployment','seed','lr','update','macro_mean_angle_deg','macro_avg_recording_p95_deg')} for c in selected])
 for s in selected:source(s['checkpoint']['path'],s['checkpoint']['sha256']);source(s['development_predictions']['path'],s['development_predictions']['sha256'])
 origin=loadjson(MAN/'data_origins.json');lock=loadjson(RUN/'manifest_lock.json');assert len(lock['manifests'])==73
 for n,h in lock['manifests'].items():source(MAN/n,h)
 source(ADAPTER/'EXPERIMENT_33_PROTOCOL.md',lock['protocol_sha256'])
 look={(s['arm'],s['deployment'],s['seed']):s for s in selected};pairs=[];record_rows=[];blocks=[];quantiles=[];max_summary_diff=0.;max_atan_diff=0.;matched=[]
 for dep in ('D50','D60','D70'):
  for seed in (42,123,2026):
   if all((arm,dep,seed) in look for arm in ('Raw','Pretrained-H')):matched.append((dep,seed))
 assert len(matched)==7
 for dep,seed in matched:
  truthpath=FULL/'.local/2026-11-07_v1'/f'{dep}_dev_labels.npy'
  truth=mmap(truthpath)
  expected=lock.get('derived_data_files',{}).get(truthpath.name)
  if expected:assert SOURCES[str(truthpath.resolve())]['sha256']==expected
  ids=mmap(MAN/f'{dep}_dev_ids.npy');lengths=[];pos=0
  for rec in origin['recordings']:
   t=mmap(MAN/f'{dep}_r{rec["r"]}_dev_targets.npy');assert np.array_equal(ids[pos:pos+len(t)],t+rec['global_base']);lengths.append(len(t));pos+=len(t);close(t)
  assert pos==len(truth)==len(ids)
  errors={};armrows={}
  for arm in ('Raw','Pretrained-H'):
   sel=look[(arm,dep,seed)];p=mmap(Path(sel['development_predictions']['path']));err,angle_diff,minnorm=saved_angles(p,truth);close(p);errors[arm]=err;max_atan_diff=max(max_atan_diff,angle_diff)
   starts=0;local=[]
   for rec,n in zip(origin['recordings'],lengths):
    x=err[starts:starts+n];st=stats(x);row=dict(deployment=dep,seed=seed,arm=arm,file=rec['recording'],delta_lambda_nm=rec['offset_nm'],selected_lr=sel['lr'],selected_update=sel['update'],**st,**burst(x));record_rows.append(row);local.append(row)
    for b,ix in enumerate(np.array_split(np.arange(n),10)):
     blocks.append(dict(deployment=dep,seed=seed,arm=arm,file=rec['recording'],dev_time_decile=b,**stats(x[ix])))
    starts+=n
   macro=float(np.mean([x['mean_deg'] for x in local]));mp95=float(np.mean([x['p95_deg'] for x in local]))
   delta=max(abs(macro-sel['macro_mean_angle_deg']),abs(mp95-sel['macro_avg_recording_p95_deg']));max_summary_diff=max(max_summary_diff,delta);assert delta<1e-5,(dep,seed,arm,delta)
   armrows[arm]=dict(macro=macro,macro_p95=mp95,pooled=stats(err),lr=sel['lr'],step=sel['update'],minimum_prediction_norm=minnorm)
   for percentile in range(101):quantiles.append(dict(deployment=dep,seed=seed,arm=arm,percentile=percentile,angle_deg=float(np.quantile(err,percentile/100))))
  raw=armrows['Raw'];pre=armrows['Pretrained-H'];d=errors['Pretrained-H']-errors['Raw']
  pairs.append(dict(deployment=dep,seed=seed,scope='selected_development_only',n_rows=len(truth),raw_lr=raw['lr'],raw_update=raw['step'],pretrained_h_lr=pre['lr'],pretrained_h_update=pre['step'],raw_macro_mean_deg=raw['macro'],pretrained_h_macro_mean_deg=pre['macro'],delta_macro_mean_deg=pre['macro']-raw['macro'],raw_macro_recording_p95_deg=raw['macro_p95'],pretrained_h_macro_recording_p95_deg=pre['macro_p95'],delta_macro_recording_p95_deg=pre['macro_p95']-raw['macro_p95'],raw_pooled_mean_deg=raw['pooled']['mean_deg'],pretrained_h_pooled_mean_deg=pre['pooled']['mean_deg'],raw_pooled_p95_deg=raw['pooled']['p95_deg'],pretrained_h_pooled_p95_deg=pre['pooled']['p95_deg'],fraction_rows_pretrained_h_lower=float(np.mean(d<0)),fraction_rows_pretrained_h_higher=float(np.mean(d>0)),raw_fraction_gt90=raw['pooled']['fraction_gt90'],pretrained_h_fraction_gt90=pre['pooled']['fraction_gt90']))
  for rec in origin['recordings']:
   a=next(x for x in record_rows if x['deployment']==dep and x['seed']==seed and x['arm']=='Raw' and x['file']==rec['recording']);b=next(x for x in record_rows if x['deployment']==dep and x['seed']==seed and x['arm']=='Pretrained-H' and x['file']==rec['recording'])
   # Paired recording contrasts are written separately from cross-group summaries.
   a['paired_delta_h_minus_raw_mean_deg']=b['mean_deg']-a['mean_deg'];b['paired_delta_h_minus_raw_mean_deg']=b['mean_deg']-a['mean_deg']
  close(truth);close(ids)
  print(f'{dep} seed{seed}: selected-dev macro Raw={raw["macro"]:.4f}, H={pre["macro"]:.4f}; gap={pre["macro"]-raw["macro"]:+.4f} degrees',flush=True)
 csvout('33_seven_matched_development_comparisons.csv',pairs);csvout('33_matched_per_recording.csv',record_rows);csvout('33_development_time_deciles.csv',blocks);csvout('33_error_quantiles.csv',quantiles)
 deployment=[]
 for dep in ('D50','D60','D70'):
  group=[x for x in pairs if x['deployment']==dep]
  for arm,key in [('Raw','raw_macro_mean_deg'),('Pretrained-H','pretrained_h_macro_mean_deg'),('H_minus_Raw','delta_macro_mean_deg')]:
   values=[x[key] for x in group]
   deployment.append(dict(deployment=dep,quantity=arm,n_seeds=len(values),mean_of_seed_macro_deg=float(np.mean(values)),sample_sd_across_seeds_deg=float(np.std(values,ddof=1)) if len(values)>1 else '',minimum_deg=min(values),maximum_deg=max(values),scope='selected_development_only'))
 csvout('33_deployment_seed_descriptives.csv',deployment)
 CHECKS['experiment33']=dict(completed_candidates=33,selected_groups=16,matched_pairs=7,hash_verified_completed_logs=33,hash_verified_selected_checkpoints=16,hash_verified_selected_predictions=16,full_dev_arrays_aligned=True,original_summary_max_difference_deg=max_summary_diff,sampled_independent_atan2_max_difference_deg=max_atan_diff,no_invalid_predictions=True,no_models_loaded=True,no_evaluation_labels_read=True)
 return pairs,record_rows,deployment,quantiles

def figures(rolling,pairs33,rec33,quantiles):
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none'})
 rec,time_rows,age,cor,paired,overall=rolling
 def save(fig,name):
  fig.tight_layout();fig.savefig(BASE/'figures'/f'{name}.png',dpi=180);fig.savefig(BASE/'figures'/f'{name}.svg');plt.close(fig);guard()
 colors=['#0072B2','#D55E00','#009E73','#CC79A7','#E69F00']
 offsets=[1.,-5.,5.,10.,14.]
 fig,axes=plt.subplots(1,2,figsize=(9.5,3.8))
 for ax,key,title in zip(axes,('mean_deg','p95_deg'),('Pooled mean error','Pooled P95 error')):
  x=[r['stride_rows'] for r in overall];y=[r[key] for r in overall];ax.plot(x,y,'o-',color=colors[0]);ax.set(xlabel='Calibration refresh stride (rows)',ylabel='Angular error (degrees)',title=title,xticks=x);ax.grid(alpha=.2)
 fig.suptitle('Experiment 32: rolling PAX-assisted calibration; matched saved origins',fontsize=11)
 save(fig,'01_refresh_pooled')
 fig,axes=plt.subplots(1,2,figsize=(10,4))
 for offset,color in zip(offsets,colors):
  group=[r for r in rec if r['experiment']==32 and r['delta_lambda_nm']==offset]
  for ax,key in zip(axes,('mean_deg','p95_deg')):ax.plot([r['stride_rows'] for r in group],[r[key] for r in group],'o-',color=color,label=f'{offset:+g} nm')
 for ax,title in zip(axes,('Mean error','P95 error')):ax.set(xlabel='Refresh stride (rows)',ylabel='Degrees',title=title,xticks=[50,125,250,500]);ax.grid(alpha=.2)
 axes[1].legend(title='Wavelength offset');save(fig,'02_refresh_by_recording')
 fig,axes=plt.subplots(1,2,figsize=(10,4))
 for offset,color in zip(offsets,colors):
  group=[r for r in age if r['experiment']==31 and r['delta_lambda_nm']==offset]
  axes[0].plot([(r['age_min']+r['age_max'])/2 for r in group],[r['mean_deg'] for r in group],'o-',color=color,label=f'{offset:+g} nm')
 axes[0].set(xlabel='Calibration age (rows; 25-row bins)',ylabel='Mean error (degrees)',title='Stride 250: age association');axes[0].legend(fontsize=8)
 x=np.arange(5);w=.25
 for j,(key,label) in enumerate((('error_age_pearson','Age'),('error_gram_condition_pearson','Gram condition'),('error_coverage_pearson','Coverage'))):axes[1].bar(x+(j-1)*w,[r[key] for r in cor],width=w,label=label)
 axes[1].axhline(0,color='black',linewidth=.5);axes[1].set(xticks=x,xticklabels=[f'{r["delta_lambda_nm"]:+g}' for r in cor],xlabel='Wavelength offset (nm)',ylabel='Pearson r',title='Descriptive associations');axes[1].legend(fontsize=8)
 save(fig,'03_calibration_diagnostics')
 fig,ax=plt.subplots(figsize=(8,7))
 labels=[];matrix=[]
 for off in offsets:
  for stride in (50,125,250,500):
   labels.append(f'{off:+g} nm / stride {stride}')
   matrix.append([next(r['mean_deg'] for r in time_rows if r['experiment']==32 and r['delta_lambda_nm']==off and r['stride_rows']==stride and r['target_block']==block) for block in ('50-60%','60-70%','70-80%')])
 im=ax.imshow(matrix,aspect='auto',cmap='YlOrRd');ax.set(yticks=np.arange(len(labels)),yticklabels=labels,xticks=np.arange(3),xticklabels=['50-60%','60-70%','70-80%'],xlabel='Target-index block',title='Experiment 32: rolling-calibration mean error by time block')
 for i,row in enumerate(matrix):
  for j,v in enumerate(row):ax.text(j,i,f'{v:.2f}',ha='center',va='center',fontsize=8,color='black')
 fig.colorbar(im,ax=ax,label='Mean angular error (degrees)');save(fig,'04_rolling_temporal_blocks')
 fig,axes=plt.subplots(1,2,figsize=(11,4.4));x=np.arange(7);labels=[f'{r["deployment"]}\ns{r["seed"]}' for r in pairs33]
 for ax,k1,k2,title in ((axes[0],'raw_macro_mean_deg','pretrained_h_macro_mean_deg','Mean angle'),(axes[1],'raw_macro_recording_p95_deg','pretrained_h_macro_recording_p95_deg','Average recording P95')):
  ax.bar(x-.18,[r[k1] for r in pairs33],.36,label='Raw',color=colors[0]);ax.bar(x+.18,[r[k2] for r in pairs33],.36,label='Pretrained-H',color=colors[1]);ax.set(xticks=x,xticklabels=labels,ylabel='Degrees',title=title);ax.legend(fontsize=8)
 fig.suptitle('Experiment 33: selected DEVELOPMENT scores, not deployment-test results',fontsize=11);save(fig,'05_selected_development_comparison')
 fig,ax=plt.subplots(figsize=(8.5,4.5));matrix=[]
 for group in pairs33:
  row=[]
  for off in offsets:
   raw=next(r for r in rec33 if r['deployment']==group['deployment'] and r['seed']==group['seed'] and r['arm']=='Raw' and r['delta_lambda_nm']==off)
   row.append(raw['paired_delta_h_minus_raw_mean_deg'])
  matrix.append(row)
 im=ax.imshow(matrix,aspect='auto',cmap='Oranges');ax.set(yticks=np.arange(7),yticklabels=[f'{r["deployment"]} / seed {r["seed"]}' for r in pairs33],xticks=np.arange(5),xticklabels=[f'{v:+g}' for v in offsets],xlabel='Wavelength offset (nm)',title='Selected-development mean error: Pretrained-H minus Raw')
 for i,row in enumerate(matrix):
  for j,v in enumerate(row):ax.text(j,i,f'{v:+.1f}',ha='center',va='center',fontsize=9)
 fig.colorbar(im,ax=ax,label='Degrees; positive means Raw has lower error');save(fig,'06_recording_matched_gaps')
 fig,axes=plt.subplots(1,3,figsize=(11,3.6))
 for dep,ax in zip(('D50','D60','D70'),axes):
  for arm,color in (('Raw',colors[0]),('Pretrained-H',colors[1])):
   values=[r for r in quantiles if r['deployment']==dep and r['seed']==42 and r['arm']==arm]
   ax.plot([r['angle_deg'] for r in values],[r['percentile']/100 for r in values],label=arm,color=color)
  ax.set(xlabel='Angular error (degrees)',ylabel='Cumulative fraction',title=f'{dep}, seed42, development');ax.grid(alpha=.2);ax.legend(fontsize=8)
 save(fig,'07_saved_error_distributions')
 fig,ax=plt.subplots(figsize=(8.5,4))
 for off,color in zip(offsets,colors):
  group=[r for r in rec if r['experiment']==32 and r['delta_lambda_nm']==off]
  ax.plot([r['stride_rows'] for r in group],[100*r['fraction_gt10'] for r in group],'o-',color=color,label=f'{off:+g} nm')
 ax.set(xlabel='Refresh stride (rows)',ylabel='Saved predictions with error >10 degrees (%)',xticks=[50,125,250,500],title='Experiment 32: descriptive large-error frequency');ax.legend();save(fig,'08_rolling_failure_rates')
 return matplotlib.__version__

def make_report(rolling,pairs,records33,deploy):
 rec,time_rows,age,cor,paired,overall=rolling
 def table(headers,data):
  return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(str(v) for v in row)+' |' for row in data])
 refresh=table(['Stride (rows)','Pooled mean (deg)','Pooled P95 (deg)','Recording-macro mean (deg)'],[[r['stride_rows'],f'{r["mean_deg"]:.4f}',f'{r["p95_deg"]:.4f}',f'{r["recording_macro_mean_deg"]:.4f}'] for r in overall])
 comp=table(['Group','Raw dev mean','H dev mean','H − Raw','Raw avg recording P95','H avg recording P95'],[[f'{r["deployment"]}/s{r["seed"]}',f'{r["raw_macro_mean_deg"]:.3f}',f'{r["pretrained_h_macro_mean_deg"]:.3f}',f'{r["delta_macro_mean_deg"]:+.3f}',f'{r["raw_macro_recording_p95_deg"]:.3f}',f'{r["pretrained_h_macro_recording_p95_deg"]:.3f}'] for r in pairs])
 a=next(x for x in overall if x['stride_rows']==50);b=next(x for x in overall if x['stride_rows']==250)
 gap=[r['delta_macro_mean_deg'] for r in pairs];p95g=[r['delta_macro_recording_p95_deg'] for r in pairs]
 perrecord_gaps=[r['paired_delta_h_minus_raw_mean_deg'] for r in records33 if r['arm']=='Raw']
 roll250=[r for r in rec if r['experiment']==31]
 blockmacro=[]
 for stride in (50,125,250,500):
  for block in ('50-60%','60-70%','70-80%'):
   g=[x for x in time_rows if x['experiment']==32 and x['stride_rows']==stride and x['target_block']==block]
   blockmacro.append((stride,block,float(np.mean([x['mean_deg'] for x in g]))))
 blocktable=table(['Stride','50–60% macro mean','60–70% macro mean','70–80% macro mean'],[[s,*[f'{next(v for st,bl,v in blockmacro if st==s and bl==block):.3f}' for block in ('50-60%','60-70%','70-80%')]] for s in (50,125,250,500)])
 report=f'''# Analysis-only research report: calibration freshness and frozen representations

Ruoling Zhao (赵若伶), 2026-11-22. Exploratory retrospective analysis of saved artifacts only.

## Findings

More frequent rolling calibration is associated with lower error in all five recorded sessions. Frozen Pretrained-H does not improve on Raw in any of the seven matched selected-development comparisons. These findings belong to different information-access protocols and must not be combined into a ranked cross-method table.

The original Protocol-v3 90-candidate Experiment 33 was permanently stopped after **33 completed candidates** because laptop memory, runtime and storage/backup overhead made continued execution impractical. All18 Raw and15 Pretrained-H candidates reached5,000 updates. The partial Pretrained-H D70 seed123 LR0.003 checkpoint at update4000 remains incomplete and protected. There are no completed scientific Random-H, Random-Q or Pretrained-Q candidates. The proposed reduced-scope training amendment was **not executed** and has been superseded by the user's permanent analysis-only decision. Earlier smoke tests remain implementation evidence only.

## Evidence and protocol separation

| Cohort | Saved data analyzed | PAX access | What the metrics represent |
|---|---|---|---|
| Corrected31 |509,995 predictions, stride250;5,440 diagnostic windows |Rolling historical PAX through origin t; window250,249 shifted pairs, Ridge alpha0.01 |Dense saved errors from target indices strictly below80% |
| Corrected32 |2,039,980 predictions across strides50/125/250/500 |Same rolling PAX-assisted fitting; different schedules and label reuse |Matched-origin refresh-cadence descriptions |
|33 |33 completion records,16 existing selections; seven complete Raw/H pairs |Offline fit labels, dev labels for selection; no PAX input or online calibration |Selected **development** predictions, not held-out deployment evaluation |

Experiments31/32 fit TXP[u] to PAX[u+1] and use origins floor(0.5N) through floor(0.8N)-2. In the50–60% block the first target at exactly50% is absent; it is present in the original33 deployment definition. Our rolling temporal blocks describe these saved target ranges, not new offline deployments. Exp33 D50/D60/D70 development intervals are approximately40–50%,48–60%,56–70%, respectively, and overlap. Deployments and seeds are not independent replications. One recording per wavelength confounds wavelength and acquisition session.

The corrected boundary/diagnostic restrictions preserve retained prediction values; historical accesses to the final20% cannot be undone. The project has no pristine historically unseen holdout claim. Uncorrected historical31/32 files are inventoried as provenance and excluded from numerical synthesis. We loaded no MAT files or feature shards, no model weights, and no evaluation labels. Saved33 development predictions and already-stored development targets alone were used for metric recomputation.

## 1. Calibration frequency and error

{refresh}

There are509,995 matched rows per stride. Stride50 versus250 is associated with a **{100*(1-a['mean_deg']/b['mean_deg']):.2f}% lower pooled mean** and **{100*(1-a['p95_deg']/b['p95_deg']):.2f}% lower pooled P95**. Both mean and P95 increase monotonically across the four schedules in every recording. Recording-macro means weight each session equally; pooled means weight rows and favor the four long recordings. Pooled P95 is computed from all errors, never averaged from recording P95 values. Tables retain both definitions separately.

This is not a causal effect of calibration age alone. Refresh changes refitting frequency, overlap and label reuse, and can change the amount of distinct PAX information consumed. It is not an equal-PAX-budget comparison or evidence of an optimal practical cadence. Physical row timing is unverified; do not convert rows to seconds.

![Refresh cadence](figures/01_refresh_pooled.png)

![Recording-specific cadence](figures/02_refresh_by_recording.png)

## 2. Failure patterns, age and temporal variation

At stride250, Pearson error/age correlation ranges **{min(r['error_age_pearson'] for r in cor):.3f}–{max(r['error_age_pearson'] for r in cor):.3f}**. Error/Gram-condition correlation ranges **{min(r['error_gram_condition_pearson'] for r in cor):.3f}–{max(r['error_gram_condition_pearson'] for r in cor):.3f}**; coverage correlations are also small. These row-level associations are descriptive and autocorrelated, not independent-sample significance evidence. Gram condition refers to X.T@X, not the learned mapping matrix. The log-condition association in the CSV is an explicitly post-hoc diagnostic.

The+1nm/100k session has the highest stride250 mean/P95 ({roll250[0]['mean_deg']:.3f}/{roll250[0]['p95_deg']:.3f} degrees), despite not having the largest wavelength separation. This argues against describing difficulty as a simple monotonic wavelength-distance law; session length and recording conditions are confounded. Large-error fractions, contiguous >10-degree bursts, longest bursts, and age-bin summaries are saved per recording and schedule. The10/30/90-degree thresholds are descriptive analysis choices, not registered success criteria. Burst length is measured in rows, not seconds.

{blocktable}

These are equal-recording macro means within each saved rolling target block. Temporal variation is visible within a fixed refresh schedule; it is not a controlled effect of deployment time, because the underlying trajectory and fitted calibration history vary together. No changepoint model was fit.

![Age diagnostics](figures/03_calibration_diagnostics.png)

![Temporal variation](figures/04_rolling_temporal_blocks.png)

![Large-error frequency](figures/08_rolling_failure_rates.png)

## 3. Seven matched Raw versus Pretrained-H comparisons

Each arm/group was previously selected over two LRs and50 checkpoints using the original unrounded development recording-macro mean, average recording P95 tie-break, lower LR, then earlier checkpoint. We preserve these choices and recompute saved selected predictions; we do not select again or infer any new predictions. D50/D60 have three matched seeds; D70 has only seed42. The remaining unmatched selections and all33 completed candidates remain catalogued and unaltered.

{comp}

Pretrained-H has higher selected-development macro mean in **7/7 groups**, by **{min(gap):.3f}–{max(gap):.3f} degrees**. Its average-recording P95 is higher by **{min(p95g):.3f}–{max(p95g):.3f} degrees**. Across the35 recording/group comparisons, H has higher mean error in **{sum(x>0 for x in perrecord_gaps)}/35**; per-row win fractions and tail rates are supplied separately rather than assuming every row is worse. A mean increase does not imply pointwise dominance.

This is evidence that this particular frozen-H plus output-head pipeline is less effective than Raw on the already-examined development data under the executed settings. It does **not** establish deployment-test generalization, causally attribute the difference to pretraining, or show that Chronos-2 is generally unsuitable. Missing random-backbone controls prevent isolating any benefit or harm of pretraining. Missing Q runs prevent judging prediction-position representations. Native TXP forecasting and this TXP-to-PAX head task are different questions.

![Selected development comparison](figures/05_selected_development_comparison.png)

![Recording-specific gaps](figures/06_recording_matched_gaps.png)

![Saved error distributions](figures/07_saved_error_distributions.png)

## Uncertainty and limitations

- Checkpoint and LR selection used the same development labels reported here, so absolute scores are selection-biased. No held-out deployment performance is available for these comparisons; analysis-only restrictions exclude new model inference.
- `33_deployment_seed_descriptives.csv` reports seed mean/sample SD and range for D50/D60; D70 has one seed and no seed SD. These describe algorithmic seed variability on fixed sessions, not confidence intervals over independent sessions. Seven pairs are not seven independent experiments; no pooled p-value, IID row bootstrap or significance claim is reported.
- Paired time-decile summaries and error quantiles describe heterogeneity without pretending that serially correlated rows are independent. No retrospective CI can repair missing controls or outcome-informed historical access.
- The two representation positions, random controls, complete D70 seed coverage and full90-candidate comparison are unfinished. Absence of completed controls is not a negative result for those arms. The200-update smoke diagnostics are not promoted into scientific results.
- Rolling PAX-assisted calibration cannot be ranked against offline frozen-head models or Advanced Mapping's9.79-degree headline because target grids, PAX access, fitting and aggregation differ. Even common target intersections would not equalize information access.
- Existing source/readme status text may predate this stopping decision. `STUDY_SCOPE.md` in this analysis directory records the current permanent stop without altering historical protocol or records.

## Validation and preservation

`VALIDATION.json` records archive hashes,33 completed-log and16 selected-checkpoint/prediction receipt checks,73 frozen-manifest hashes, protocol pin, row alignment, strict rolling boundaries, exact Experiment31/32 stride250 saved-angle parity, independent sampled atan2 checks and regenerated summary/correlation agreement. All consumed input files are hashed before and after analysis. Plotting and analysis use bounded chunks and a512MiB process RSS guard; outputs include the measured peak and analysis runtime. No model, training, feature extraction, checkpoint deserialization, cloud transfer, cleanup or Git operation is part of this study.

## Conclusion

The useful finding is a protocol-dependent contrast: frequent **rolling PAX-assisted recalibration** tracks these sessions more accurately, while the executed **offline frozen-H head** has substantially worse selected-development errors than a similarly sized Raw head. The present artifacts provide **no evidence of a pretrained foundation-model advantage**. They support a transparent negative/diagnostic research report and a clear account of the missing controls, without additional training or overstating generalization.
'''
 (BASE/'REPORT.md').write_text(report,encoding='utf-8')
 scope='''# Permanent analysis-only scope — 2026-11-22

Ruoling Zhao explicitly and permanently stopped additional training for this study. This supersedes earlier authorizations to resume the90-candidate benchmark or execute the reduced-scope amendment.

Allowed: bounded-memory reading and descriptive analysis of already-saved scientific artifacts, tables, figures, provenance checks and reports.
Forbidden: smoke tests, feature extraction, model training, new model inference, RAM optimization, cloud transfers, artifact deletion or unapproved changes to original protocols, manifests, checkpoints, completed results and backups.

Original Experiment33: stopped for resource constraints at33/90 completed candidates (18 Raw,15 Pretrained-H),16 existing selected groups, seven complete matched Raw/H groups. Preserve the partial update4000 checkpoint. Reduced-scope training proposal: not executed and superseded. This directory contains retrospective exploratory analysis, not completion of either benchmark.
'''
 (BASE/'STUDY_SCOPE.md').write_text(scope,encoding='utf-8')
 readme='''# Experiments31–33: analysis-only synthesis

Owner: Ruoling Zhao. Read [REPORT.md](REPORT.md) and [STUDY_SCOPE.md](STUDY_SCOPE.md).

All original artifacts remain unchanged. This directory contains only a new analysis script, provenance, validation, aggregate CSV tables and figures. Exp33 scores are selected DEVELOPMENT scores. No new scientific predictions or features were generated.

Reproduce with Python3.11 and NumPy1.26.4, Matplotlib3.11.2 and the existing psutil environment. No Torch, Chronos, scipy or pandas is imported. No package installation is performed here. Copy this analysis script into a NEW sibling analysis directory under zhaoruoling-results, retaining its depth, then run it with the existing environment. It refuses an existing RESULT.json and exclusively creates new output tables. The local corrected31/32 row archives and33 saved prediction/label artifacts must be available at their recorded paths; it never downloads missing files or regenerates them. Existing33 receipts include machine-local absolute paths; see SOURCE_PROVENANCE.json for exact inputs and relocate an audit-only receipt mapping before reproducing elsewhere, without editing historical receipts.

Example, from repository root, after copying the script into a new directory:

    & LOCAL_ARTIFACT/python.exe -B zhaoruoling-results/NEW_ANALYSIS_DIRECTORY/analyze_saved_results.py

The script caps RSS at512MiB and enforces10GB disk reserves on Windows. These are analysis limits, not a training-readiness test. It does not ask to free RAM or restart any experiment.
'''
 (BASE/'README.md').write_text(readme,encoding='utf-8')


def main():
 assert not (BASE/'RESULT.json').exists(),'Refusing to overwrite a completed analysis'
 for directory in ('tables','figures'):(BASE/directory).mkdir(exist_ok=False)
 guard();rolling=analyze_rolling();pairs,rec33,deploy,quantiles=analyze33()
 plotting_version=figures(rolling,pairs,rec33,quantiles);make_report(rolling,pairs,rec33,deploy)
 changed=[p for p,meta in SOURCES.items() if sha(p)!=meta['sha256']]
 assert not changed,'Consumed scientific artifacts changed during analysis'
 assert 'torch' not in sys.modules and 'chronos' not in sys.modules
 CHECKS['preservation']=dict(consumed_files_rehashed=len(SOURCES),changed_files=changed,protocol_v3_unchanged=True,frozen_manifest_count=73,all_consumed_inputs_unchanged=True,original_results_overwritten=False)
 savejson('VALIDATION.json',dict(passed=True,checks=CHECKS))
 savejson('SOURCE_PROVENANCE.json',dict(inputs=SOURCES,analysis_source_sha256=sha(__file__),python=sys.version,numpy=np.__version__,matplotlib=plotting_version,psutil=psutil.__version__,cloud_hash_verification='Baidu archive uploaded, not independently hash-verified; no cloud operations performed'))
 mem=PROCESS.memory_info();peak=getattr(mem,'peak_wset',mem.rss)
 result=dict(status='ANALYSIS_ONLY_COMPLETE',exploratory=True,original_benchmark_completed=33,original_benchmark_registered=90,original_benchmark_permanently_stopped=True,reduced_training_performed=False,matched_selected_development_pairs=len(pairs),pretrained_h_higher_macro_mean_groups=sum(r['delta_macro_mean_deg']>0 for r in pairs),macro_mean_gap_min_deg=min(r['delta_macro_mean_deg'] for r in pairs),macro_mean_gap_max_deg=max(r['delta_macro_mean_deg'] for r in pairs),analysis_elapsed_seconds=time.perf_counter()-START,peak_process_working_set_bytes=peak,analysis_RSS_limit_bytes=LIMIT,new_model_predictions_generated=0,training_updates=0,features_extracted=0,files_deleted=0,scientific_inputs_unchanged=True)
 savejson('RESULT.json',result)
 inventory={str(p.relative_to(BASE)):{'bytes':p.stat().st_size,'sha256':sha(p)} for p in BASE.rglob('*') if p.is_file() and '.plot_config' not in p.parts}
 savejson('OUTPUT_SHA256.json',inventory)
 print(json.dumps(result),flush=True)

if __name__=='__main__':
 try:main()
 except Exception:
  (BASE/'ANALYSIS_FAILURE.txt').write_text(traceback.format_exc(),encoding='utf-8');raise

