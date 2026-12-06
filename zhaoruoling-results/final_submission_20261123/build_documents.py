"""Build professor-facing documents from verified saved tables; no model code."""
from pathlib import Path
import csv,hashlib,json,os,re,sys,tempfile
BASE=Path(__file__).resolve().parent
DEPS=Path(os.environ.get('RUOLING_DOC_BUILD_DEPS',str(Path(tempfile.gettempdir())/'ruoling_submission_build_deps_20261123')))
sys.path.insert(0,str(DEPS))
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from pptx import Presentation
from pptx.util import Inches as PI,Pt as PP
from pptx.dml.color import RGBColor as PC
from pptx.enum.text import PP_ALIGN,MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
import numpy as np
os.environ['MPLCONFIGDIR']=str(BASE/'.plot_config')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
DATE='23 November 2026';AUTHOR='Ruoling Zhao (赵若伶)';NAVY='17364D';TEAL='007F83';ORANGE='D55E00';GRAY='526372';LIGHT='F3F6F9'
TITLE='Calibration Freshness and Frozen Chronos-2 Representations for TXP-to-PAX Polarization Tracking'
A=BASE/'appendix/analysis_only';D=BASE/'appendix/experiment34'
def rows(p):
 with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
rolling=rows(A/'tables/32_pooled_and_macro.csv');pairs=rows(A/'tables/33_seven_matched_development_comparisons.csv');dev=rows(A/'tables/33_deployment_seed_descriptives.csv');cor=rows(A/'tables/31_recomputed_correlations.csv');rec31=[r for r in rows(A/'tables/31_32_recording_metrics.csv') if r['experiment']=='31']
assert len(pairs)==7 and len(rolling)==4

def doc():
 d=Document();sec=d.sections[0];sec.page_width=Inches(8.5);sec.page_height=Inches(11);sec.top_margin=Inches(.72);sec.bottom_margin=Inches(.65);sec.left_margin=Inches(.8);sec.right_margin=Inches(.8)
 st=d.styles['Normal'];st.font.name='Cambria';st.font.size=Pt(10.5);st.paragraph_format.space_after=Pt(6);st.paragraph_format.line_spacing=1.1
 for name,size in [('Title',25),('Subtitle',13),('Heading 1',16),('Heading 2',12)]:
  st=d.styles[name];st.font.name='Calibri';st.font.size=Pt(size);st.font.color.rgb=RGBColor.from_string(NAVY)
 for name in ('Heading 1','Heading 2'):d.styles[name].paragraph_format.keep_with_next=True
 h=sec.header.paragraphs[0];h.text='NORTHWESTERN FiO POLARIZATION TRACKING  |  RUOLING ZHAO';h.style='Caption';h.runs[0].font.size=Pt(8);h.runs[0].font.color.rgb=RGBColor.from_string(GRAY)
 ft=sec.footer.paragraphs[0];ft.alignment=WD_ALIGN_PARAGRAPH.RIGHT;ft.add_run('Retrospective analysis • '+DATE+'  |  ');field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');ft._p.append(field)
 for r in ft.runs:r.font.size=Pt(8)
 d.core_properties.author='Ruoling Zhao';d.core_properties.subject='Exploratory saved-artifact analysis; original Experiment 33 stopped at 33/90 candidates'
 return d

def p(d,text,style=None):return d.add_paragraph(text,style)
def heading(d,text,level=1):d.add_heading(text,level)
def table(d,headers,data,widths=None):
 t=d.add_table(rows=1,cols=len(headers));t.style='Light Shading Accent 1'
 for c,h in zip(t.rows[0].cells,headers):c.text=str(h)
 t.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
 for row in data:
  for c,v in zip(t.add_row().cells,row):c.text=str(v)
 for row in t.rows:
  for cell in row.cells:
   for para in cell.paragraphs:
    para.paragraph_format.space_after=Pt(3);para.paragraph_format.space_before=Pt(2)
    for run in para.runs:run.font.size=Pt(9)
 if widths:
  t.autofit=False
  for row in t.rows:
   for cell,w in zip(row.cells,widths):cell.width=Inches(w)
 return t

def fig(d,path,caption,width=6.75):
 d.add_picture(str(path),width=Inches(width));q=p(d,caption,'Caption');q.paragraph_format.space_after=Pt(9)
def title(d,name,subtitle=None):
 d.add_heading(name,0)
 if subtitle:p(d,subtitle,'Subtitle')
 p(d,AUTHOR+' | '+DATE)
def save(d,name):
 path=BASE/name;assert not path.exists();d.save(path)

SUMMARY=[
'This package consolidates Ruoling Zhao’s Experiments 31–34 using existing scientific artifacts only. The objective is next-row target polarization prediction from a measurable classical control signal: TXP history → PAX future. The findings are protocol-dependent: fresher rolling PAX-assisted calibration is associated with lower error, while the executed frozen Chronos-2 historical-token head does not outperform Raw on selected development data.',
'Corrected Experiment 32 has 509,995 matched predictions per refresh schedule. Pooled mean/P95 errors are 1.322°/3.368° at stride 50, 1.594°/4.411° at 125, 1.972°/5.880° at 250 and 2.542°/8.054° at 500. Stride 50 versus 250 is associated with 32.96% lower mean and 42.73% lower P95. All five sessions show this ordering. Refresh changes calibration activity and PAX-label reuse, so this is not an isolated causal age effect or an equal-measurement-budget comparison.',
'Experiment 31 finds weak positive error–age associations (r = 0.197–0.255) and small Gram-condition associations (−0.114–0.007). The +1 nm recording is the hardest rolling-calibration session despite its small wavelength offset. One recording per wavelength confounds wavelength and session effects.',
'The original Experiment 33 stopped permanently after 33/90 candidates: 18 Raw and 15 Pretrained-H. Seven groups have complete selections for both arms. H has 27.03–30.45° higher selected-development macro mean error in all seven. These are not held-out deployment-test results. Random-H/Q and Pretrained-Q scientific controls are absent; the reduced training proposal was not executed.',
'Experiment 34 reconstructs all 14 selections from 1,400 saved scores. Arithmetic, normalization, subset bookkeeping and selected checkpoint metadata agree. Target renormalization changes individual angles by at most 0.0062°; tested shifts improve H group means by at most 0.0769°; simple channel permutations do not help. H training coordinate loss is already higher before angular scoring. Historical representation semantics and the causal mechanism remain unresolved.',
'The evidence supports a negative/diagnostic finding for this executed frozen-H/head configuration, not a general foundation-model conclusion. Rolling PAX-assisted errors cannot be ranked against target-measurement-free inference. Ruoling’s contributions are mapping reliability diagnostics, refresh-rate analysis, and Chronos-2 design, validation and partial execution. All original scientific artifacts are preserved. No new training or feature extraction was performed for final delivery.'
]

SPEECH=[
('1. Research question and headline',25,"My project asks whether we can predict a target signal’s polarization from a measurable classical control signal. I studied two approaches: local calibration and frozen Chronos-2 representations. Calibration freshness matters under rolling access to PAX, while the tested frozen historical-token head performs worse than Raw on selected development data. These are different information-access settings, so I report them separately."),
('2. Two protocols, two information budgets',40,"Each signal has three Stokes components. In Experiments 31 and 32, I fit a local mapping using historical PAX measurements that continue to become available during scoring. Experiment 33 instead uses PAX only for offline fitting and development selection. At inference, it receives TXP history and signed wavelength difference, with no online PAX calibration. Target-measurement-free inference does not mean TXP is unmeasured. This distinction prevents an unfair comparison between the approaches."),
('3. Calibration refresh results',45,"Experiment 32 compares refresh strides of 50, 125, 250 and 500 rows, with a fixed 250-row window and identical scored origins. Across five recordings, both mean and P95 angular error increase as refresh becomes less frequent. At stride 50, pooled mean error is 1.32 degrees and P95 is 3.37 degrees. At stride 250, they are 1.97 and 5.88 degrees. That is about 33 percent lower mean and 43 percent lower P95 at the faster schedule. It also uses calibration information differently, so this is not a pure causal effect of age."),
('4. Reliability and failure patterns',35,"Experiment 31 asks whether conditioning, coverage or calibration age explains errors. Error has a weak positive correlation with age, around 0.20 to 0.25. Gram-condition correlations are small. The plus-one-nanometer recording has the highest rolling-calibration errors despite a small wavelength offset. That points to session and trajectory dependence rather than a simple wavelength-distance explanation. Temporal blocks and large-error bursts are included in the appendix."),
('5. The partial Chronos-2 study',50,"For Experiment 33, I designed and validated a frozen Chronos-2 pipeline with a trainable external head. The original plan had 90 candidates, but resource constraints stopped execution after 33 completed runs: 18 Raw and 15 Pretrained-H. Seven groups have complete selections for both arms. In every group, the historical-token head has a larger selected-development mean error, by 27 to 30 degrees. Random-backbone and prediction-position controls were not completed. I cannot isolate the effect of pretraining, and I do not call this a completed foundation-model benchmark."),
('6. Could the gap be an evaluation bug?',50,"Experiment 34 investigates this using saved artifacts only. I reconstructed all 14 selections from 1,400 scores. Angular calculations, normalization, subset membership and checkpoint metadata agree. Renormalizing stored targets changes individual angles by at most 0.006 degrees. Tested label shifts improve the historical-token head by less than 0.08 degrees, far below the observed gap. No simple channel permutation helps. Its training coordinate loss is already much higher than Raw’s, before angular scoring. This supports underperformance of the executed pipeline, while optimization and representation-information explanations remain unresolved."),
('7. Limits of the evidence',30,"The important limitations are selection on the same development labels we report, temporal dependence, overlapping prefixes and one recording per wavelength. Historical data were previously examined. Representation indexing agrees with code and metadata, but this audit does not reconstruct every cached hidden state. Missing random controls mean I cannot claim either an advantage or a causal disadvantage from pretraining."),
('8. Contribution and conclusion',25,"My contributions are mapping reliability diagnostics, the matched refresh-rate analysis, and the Chronos-2 study’s design, validation and partial execution. The final package includes the analysis-only synthesis and diagnostic audit. Frequent rolling calibration is associated with lower error, and this frozen-H head shows no development benefit over Raw. The package preserves the scientific artifacts and makes no new training claim.")
]

def build_report():
 d=doc();title(d,TITLE,'Retrospective synthesis of Experiments 31–34 | Individual contribution report')
 heading(d,'Abstract',2)
 p(d,'We analyze existing artifacts from five TXP/PAX polarization recordings to assess local mapping reliability, calibration-refresh cadence and frozen Chronos-2 representations for next-row cross-signal prediction. Corrected rolling-calibration results show lower mean and tail error at more frequent refresh, weak age associations and small Gram-condition correlations. The original 90-candidate representation benchmark stopped at 33 completed candidates. Across seven fully selected Raw/Pretrained-H groups, H has 27.03–30.45° higher selected-development macro mean error. A saved-artifact audit does not identify arithmetic, normalization, subset or selection errors sufficient to explain the gap; historical representation semantics and the causal mechanism remain unresolved. Missing random controls and deployment evaluation limit interpretation. These are exploratory, protocol-specific findings; all scientific originals are preserved.')
 table(d,['Status','Evidence boundary'],[['31/32','Completed corrected rolling PAX-assisted analyses'],['33','Stopped at 33/90; selected-development evidence only'],['34','Completed saved-artifact diagnostics; no new predictions'],['Current scope','Analysis only; no further training or feature extraction']],[1.2,5.6])
 p(d,'Author: Ruoling Zhao (赵若伶). Shared notebooks, the team Transformer and Evan’s mapping investigations are separate work; this report does not attribute their methods or results to Ruoling.')
 d.add_page_break();heading(d,'1. Research question, data and individual scope')
 p(d,'The operational objective is to infer target polarization from a measurable classical control signal, avoiding continuous target measurement during inference. In the saved recordings, TXP and PAX each have three Stokes components; PAX provides offline ground truth. The task is TXP history → PAX at the next observed row. Physical time per row is unverified, so row counts are not converted into seconds.')
 p(d,'The shared project contains feature engineering, TSFM benchmarking and a Cross-Wavelength Transformer. Evan’s separate work investigates calibration, mapping, drift and TSFM forecasting. Ruoling contributed a local Ridge reliability diagnosis (31), a matched refresh-cadence analysis (32), and the Chronos-2-specific representation design, implementation validation and partial benchmark execution (33). The synthesis and Experiment 34 extend those artifacts through analysis only. [R1–R4]')
 table(d,['PAX wavelength','Signed Δλ','Rows','Scope'],[['1552.5 nm','+1 nm','100,000','One session'],['1546.5 nm','−5 nm','400,000','One session'],['1556.5 nm','+5 nm','400,000','One session'],['1561.5 nm','+10 nm','400,000','One session'],['1565.5 nm','+14 nm','400,000','One session']],[1.6,1.2,1.4,2.6])
 p(d,'Table 1. TXP wavelength is 1551.5 nm. Recording hashes are retained. One session per wavelength confounds wavelength with acquisition conditions. Only corrected results enter numerical synthesis. [R1, R2]','Caption')
 heading(d,'2. Information access, boundaries and metrics')
 table(d,['Study','PAX information','Scored evidence'],[['31/32','Historical PAX through origin t; rolling refits during scoring','Dense saved targets strictly before 80%'],['33','Offline fit labels and development labels for selection; no PAX inference input','Selected development, not deployment-test results'],['34','Existing predictions, labels, checkpoints, logs and metadata','Diagnostic rescoring; no new model predictions']],[.7,3.2,2.9])
 p(d,'Table 2. Target-measurement-free inference means no online PAX, not no measured TXP or offline supervision. Rolling-calibration and offline-head errors cannot be combined into a ranked table. [R1–R5]','Caption')
 p(d,'For 31/32, C = floor(0.8N); origins run from floor(0.5N) through C−2 and targets are origin+1 < C. A 250-row window supplies 249 shifted pairs TXP[u] → PAX[u+1], fitted without intercept and with sum-squared Ridge penalty α = 0.01. For 33, target j uses TXP[j−64:j] and signed Δλ/14. Dq defines C = floor(qN/100), A = floor(4C/5), E = floor((q+10)N/100): fit [64,A), dev [A,C), planned evaluation [C,E). Histories may cross boundaries because TXP is observed; target-label access may not. [R1, R3]')
 p(d,'The geometric error is θ = (180/π) arccos(clip((p·y)/(||p|| ||y||), −1, 1)). Executed 33 normalizes p and uses stored float32 unit targets; its small target-norm rounding effect is audited without replacing scores. Per-recording P95, average recording P95 and pooled P95 are distinct. Macro means weight sessions equally; pooled metrics weight rows. Exp31/32 assign 180° to near-zero predictions, while v3 stops on invalid outputs. No invalid selected-33 vectors were found. [R1, R3, R5]')
 d.add_page_break();heading(d,'3. Experiment 31: mapping reliability diagnostics')
 p(d,'Experiment 31 is a local Ridge diagnostic, not a Chronos experiment. Its corrected run has 509,995 predictions and 5,440 first-80% diagnostic windows. Availability selection excludes calibration labels later than the prediction origin. The condition statistic is for XᵀX, not the learned mapping matrix. We reaggregated saved errors and reconstructed matched associations without refitting maps. [R1, R2]')
 table(d,['Δλ (nm)','Mean (°)','P95 (°)','Error–age r','Error–Gram r'],[[f'{float(r["delta_lambda_nm"]):+g}',f'{float(r["mean_deg"]):.3f}',f'{float(r["p95_deg"]):.3f}',f'{float(c["error_age_pearson"]):.3f}',f'{float(c["error_gram_condition_pearson"]):.3f}'] for r,c in zip(rec31,cor)],[1,1.2,1.2,1.7,1.7])
 p(d,'Table 3. Stride-250 results: weak positive error–age associations (0.197–0.255), small Gram-condition associations (−0.114–0.007). These serially dependent observations are descriptive. [R1, R2]','Caption')
 fig(d,A/'figures/03_calibration_diagnostics.png','Figure 1. Age bins and associations. The +1 nm session is hardest despite a small offset; these data do not establish a monotonic wavelength-distance law.')
 p(d,'Coverage associations are also small. This does not establish that conditioning is irrelevant under every trajectory or exclude nonlinear failure mechanisms. The appendix records per-session large-error fractions, contiguous >10° bursts, longest bursts and temporal bins. Thresholds 10°, 30° and 90° are descriptive, not registered success criteria. Burst length is in rows, not seconds.')
 heading(d,'4. Experiment 32: calibration refresh-rate ablation')
 p(d,'Experiment 32 holds the 250-row window and scored origin grid fixed across refresh strides 50, 125, 250 and 500. There are 509,995 predictions per schedule and 2,039,980 total. Corrected stride-250 errors agree exactly with 31; prior validation also established exact saved prediction-vector agreement. [R1, R2]')
 table(d,['Stride','Pooled mean (°)','Pooled P95 (°)','Recording-macro mean (°)'],[[r['stride_rows'],f'{float(r["mean_deg"]):.4f}',f'{float(r["p95_deg"]):.4f}',f'{float(r["recording_macro_mean_deg"]):.4f}'] for r in rolling],[.8,1.7,1.7,2.6])
 p(d,'Table 4. Lower stride means more frequent refresh. Pooled P95 is computed over errors, not averaged across session quantiles. [R1, R2]','Caption')
 fig(d,A/'figures/01_refresh_pooled.png','Figure 2. Stride 50 versus 250 is associated with 32.96% lower pooled mean and 42.73% lower pooled P95 on matched origins.')
 p(d,'Mean and P95 worsen monotonically across the four schedules in every recording. Faster schedules also change refit count, overlap and PAX-label reuse. This is not an isolated causal age effect or a fixed-measurement-budget optimum. Stride-250 temporal-block macro means are approximately 2.385°, 2.231° and 2.227° over saved 50–60%, 60–70% and 70–80% target blocks. These describe evolving trajectories under rolling calibration, not separate offline deployments. The first target at exactly 50% is absent from the corrected rolling grid. [R2]')
 d.add_page_break();heading(d,'5. Experiment 33: design, validation and incomplete execution')
 p(d,'The registered question is whether frozen Chronos-2 representations provide useful cross-signal information beyond raw TXP and an otherwise identical random frozen backbone. The five arms are Raw, Random-H, Random-Q, Pretrained-H and Pretrained-Q. All backbone parameters remain frozen; only external heads train. No internal adapters, LoRA or PAX inference input is used. Pinned checkpoint/source hashes and exact conventions remain in unchanged Protocol v3. [R3]')
 p(d,'The history is 64 three-channel rows. H is the final encoder state of historical patch token 3; Q is the masked prediction-position patch at token 5. Neither is a forecast value. H/Q shape is [3,768]; H is not a single-row embedding and Q is a 16-row patch state, not a dedicated t+1 token. The head shares a 768→32 channel projection, concatenates three outputs and Δλ/14, then maps 97→64→3 (31,075 parameters). Raw uses 193→128→48→3 (31,171 parameters). [R3, R5]')
 p(d,'V3 specifies AdamW, coordinate MSE on raw outputs against unit targets, batch 128, clipping at 1, LRs 0.001/0.003, 5,000 updates/candidate and checks every 100 updates. Seeds are 42, 123 and 2026. For each deployment/seed, arms share frozen minibatches and paired initialization rules. Selection uses dev recording-macro mean, average recording P95 on exact ties, lower LR, then earlier checkpoint. [R3, R4]')
 table(d,['Arm','D50','D60','D70','Completed'],[['Raw','3 seeds × 2 LRs','3 seeds × 2 LRs','3 seeds × 2 LRs','18'],['Pretrained-H','3 seeds × 2 LRs','3 seeds × 2 LRs','s42 both; s123 LR .001','15'],['Random-H/Q','None','None','None','0'],['Pretrained-Q','None','None','None','0']],[1.3,1.4,1.4,1.9,.8])
 p(d,'Table 5. Completion records define scope. The partial Pretrained-H D70/s123/LR0.003 update-4000 checkpoint remains protected. [R4]','Caption')
 p(d,'The 90-candidate benchmark stopped permanently after 33 completions because memory pressure and execution/storage overhead exceeded the practical laptop budget. The reduced-scope training proposal was not executed and was superseded by the permanent analysis-only decision. Earlier feasibility and smoke checks establish implementation behavior only; they do not fill missing scientific Random/Q controls.')
 heading(d,'6. Seven matched selected-development comparisons')
 p(d,'Seven groups have complete two-LR searches and selections for both Raw and H: three seeds each at D50/D60, plus seed 42 at D70. We recomputed saved development vectors on original ordered targets, preserving each existing choice. No new forward pass, deployment-label read or reselection was performed. The incomplete D70/s123 two-LR H search is excluded from the tuned-pair analysis. [R2, R4]')
 table(d,['Group','Raw mean (°)','H mean (°)','H − Raw (°)'],[[r['deployment']+'/s'+r['seed'],f'{float(r["raw_macro_mean_deg"]):.3f}',f'{float(r["pretrained_h_macro_mean_deg"]):.3f}',f'{float(r["delta_macro_mean_deg"]):+.3f}'] for r in pairs],[1.6,1.7,1.7,1.8])
 p(d,'Table 6. Selected-development recording-macro means, not held-out deployment scores. H is worse in all seven groups and all 35 recording/group mean comparisons. [R2, R4]','Caption')
 fig(d,A/'figures/05_selected_development_comparison.png','Figure 3. Selected-development mean angle and average recording P95. The latter is not pooled P95. H mean gaps are 27.033–30.454°; average-recording P95 gaps are 68.587–83.523°.')
 p(d,'Seed mean ± sample SD: D50 Raw 13.423 ± 0.132° versus H 43.300 ± 0.680°; D60 Raw 17.446 ± 0.108° versus H 46.832 ± 0.713°. D70 has one matched seed (19.448° versus 46.481°), so no seed SD is reported. These describe algorithmic seed variability on fixed sessions, not confidence intervals over independent sessions. Seven groups are not seven independent replications. [R2]')
 d.add_page_break();heading(d,'7. Experiment 34: diagnostic audit using saved artifacts')
 p(d,'Experiment 34 examines whether the 27–30° gap is an evaluation artifact. It uses existing predictions, labels, checkpoint descriptors, logs, code and metadata only; no feature-value reads, model instantiation or new predictions. Five figures and 21 diagnostic tables record the checks. A first audit stopped on a path split; the completed audit explicitly resolves 39 early metric files on historical D: paths, checks duplicate hashes and candidate identities, and generates no replacement score. [R5]')
 table(d,['Potential issue','Verdict','Evidence / boundary'],[['Arithmetic / units','Pass','Scores agree within 1.07×10⁻¹⁴°; known-angle tests pass'],['Normalization / invalid output','Pass','No invalid vectors; target-normalization effect ≤0.00617°'],['Subset / target bookkeeping','Pass','IDs, boundaries, fit membership and overlap labels agree'],['Selection / checkpoint metadata','Pass','14 choices from 1,400 scores; optimizer metadata agrees'],['Temporal misalignment','Not the gap explanation','Tested shifts improve H group mean by ≤0.0769°'],['Simple channel permutation','Not supported','Original S1/S2/S3 order wins in all 14 arm/groups'],['Representation semantics','Partially verified','Token/slot/ID checks pass; no fresh cached-value parity'],['Causal mechanism','Unresolved','Random/Q controls and interventions are absent']],[1.7,1.5,3.6])
 p(d,'Table 7. Pass applies to stated tests, not all conceivable failures. Metadata does not replace a fresh native forward-parity test. [R5]','Caption')
 p(d,'Temporal sensitivity uses the same interior per recording at shifts ±1, ±2, ±16, ±64 and ±128 rows. Positive lag compares saved p[j] to existing y[j+lag]. A small nonzero-lag improvement under autocorrelation is not proof of an ingestion error; no correction is applied. Axis permutations are diagnostic rescoring, not new scientific candidates. No corrected prediction vectors are saved.')
 heading(d,'8. What the diagnostics suggest—and do not identify')
 p(d,'Across matched full candidates, last-100-update mean training coordinate MSE is 0.0182–0.0219 for Raw versus 0.1469–0.1909 for H. The discrepancy is present on fitting minibatches before angular scoring, so an angular-only reporting bug is insufficient. This cannot distinguish optimization difficulty from representation information loss or inductive mismatch. [R5]')
 fig(d,D/'figures/02_norm_and_direction.png','Figure 4. H raw-output norms are smaller: the median across recording/group norm medians is 0.639, versus 0.989 for Raw. Scale alone cannot change normalized angular error; the association is not causal.')
 p(d,'Tracing agrees on H=token 3→slot 0 and Q=token 5→slot 1. All dev IDs map uniquely through cache-ID/shard indexing and synthetic sentinels pass. But acquisition-time alignment, semantics of every stored representation, and fresh checkpoint-to-prediction parity are not reconstructed. Historical digest/reload checks are prior evidence, not newly repeated tests. Native normalization, patch representation, feature informativeness and optimization remain hypotheses. [R3, R5]')
 d.add_page_break();heading(d,'9. Interpretation, uncertainty and limitations')
 for text in [
 'Selection optimism: reported development labels also selected LRs/checkpoints. Reaggregation does not establish deployment generalization; the stopped study has no final deployment results for these comparisons.',
 'Missing controls: Random-H/Q scientific runs are absent, so pretraining is not isolated from architecture/normalization. Missing Q runs prevent judging the prediction-position alternative. The executed H/head configuration can be assessed without declaring a general foundation-model benefit or failure.',
 'Dependence: temporal autocorrelation, overlapping prefixes and one session per wavelength limit generalization. Three seeds do not create independent sessions. We provide descriptive spreads, not IID p-values or unseen-wavelength claims.',
 'Information budgets: rolling calibration receives fresh historical PAX during scoring; offline heads do not. Common target intersections would not equalize access. Team Transformer, Moirai and Advanced Mapping scores are contextual, not ranked here.',
 'Historical access: earlier diagnostics examined the last 20%, and uncorrected 31/32 scoring included boundary targets. Corrected exclusion preserves retained predictions but cannot restore an untouched holdout. The present study is retrospective and exploratory.',
 'Audit limits: metadata integrity does not prove every cached representation correct. The measured normalization effect is small but explicitly retained as a diagnostic difference instead of changing original scores.'
 ]:p(d,text,'List Bullet')
 p(d,'The justified conclusion is protocol-specific: more frequent rolling recalibration is associated with lower error in these sessions, whereas this frozen-H/external-head configuration shows no selected-development advantage over Raw. No additional training, feature extraction or large-scale experiment is proposed for final delivery.')
 heading(d,'10. Attribution, preservation and reproducibility')
 table(d,['Ruoling’s individual contribution','Separate team context'],[['31: reliability, conditioning/coverage/age diagnostics','Shared engineering and benchmark notebooks'],['32: matched refresh-cadence analysis and boundary review','Evan’s calibration, mapping, drift and Chronos investigations'],['33: Chronos-2 design, validation and partial execution','Team Transformer and other frozen-model baselines'],['Synthesis / 34: retrospective metrics and diagnostic audit','Contextual references; others’ results are not attributed to Ruoling']],[3.45,3.35])
 p(d,'Table 8. Attribution follows method and artifact ownership, not proximity of files in the repository.')
 p(d,'The appendix retains 14 analysis-only tables, 21 Experiment 34 tables, six corrected calibration CSVs and 13 source figure sets. Large row archives, features, checkpoints and MAT data remain external. Reproducibility records give source paths and hashes and explicitly distinguish freshly verified files from recorded provenance. [R6]')
 p(d,'Consolidation verified all 508 preserved local original copies, recovery checkpoint 4000, Protocol v3 and all 73 manifests. The 333-file local Pretrained cache is retained with its SHA-256 manifest; its 25 GB payload was not reread. Baidu remains uploaded but not independently hash-verified; no transfer was launched. Historical progress text may still say running; completion records and process checks define the stopped state. No scientific original is moved, deleted or overwritten.')
 heading(d,'Internal source records',2)
 refs=[('[R1] Calibration protocol and corrected results','01_cross_signal_baselines/corrected/README.md; results_corrected/experiment31/, experiment32/ and validation.json.'),('[R2] Analysis-only synthesis','03_analysis_only_20261122/: REPORT.md, tables/, figures/, VALIDATION.json and SOURCE_PROVENANCE.json.'),('[R3] Registered Chronos-2 study','02_adapter_head/EXPERIMENT_33_PROTOCOL.md; 33_training_smoke/REPORT.md; 33_full_benchmark/run_benchmark.py, prepare.py and frozen manifests.'),('[R4] Partial-execution registry','33_full_benchmark/runs/2026-11-07_v1/execution_publication_recovery_20261119_v1/: completed_candidates.json, selected_checkpoints.json and referenced artifact receipts.'),('[R5] Experiment 34','04_experiment34_saved_diagnostics_20261123/: REPORT.md, CHECKS.json, SOURCE_TRACE.txt and tables/. The earlier interrupted audit is retained.'),('[R6] Package and team context','EVIDENCE_VALIDATION.json and reproducibility/ inventories. Shared README.md, feature_pipeline.py, three team notebooks and evanliang-results/ are background sources only.')]
 for name,text in refs:p(d,name+'. '+text)
 p(d,'Paths above are relative to zhaoruoling-results/ unless they identify shared repository files. Exact absolute artifact locations and SHA-256 values are in the machine-readable inventory.')
 save(d,'01_Research_Report.docx')


def build_summary_and_script():
 d=doc();title(d,'Executive Summary','Calibration freshness and frozen Chronos-2 representations')
 for text in SUMMARY:p(d,text)
 save(d,'03_Executive_Summary.docx');(BASE/'03_Executive_Summary.txt').write_text('\n\n'.join(SUMMARY),encoding='utf-8')
 d=doc();title(d,'Five-Minute Speaking Script','Eight slides | Suggested timing totals 5:00')
 spoken=' '.join(text for _,_,text in SPEECH);words=len(re.findall(r"\b[\w’'-]+\b",spoken))
 p(d,f'{words} spoken words; five-minute pacing is approximately {words/5:.0f} words/minute. Timing is a rehearsal guide, not a measured recording.')
 start=0;lines=[]
 for name,seconds,text in SPEECH:
  timing=f'{start//60}:{start%60:02d}–{(start+seconds)//60}:{(start+seconds)%60:02d}';heading(d,name+'  ['+timing+']',2);p(d,text);lines.extend([name+' ['+timing+']',text,'']);start+=seconds
 assert start==300
 save(d,'04_Five_Minute_Speaking_Script.docx');(BASE/'04_Five_Minute_Speaking_Script.txt').write_text('\n'.join(lines),encoding='utf-8')
 return words

def chart_assets():
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':14,'axes.spines.top':False,'axes.spines.right':False})
 x=np.arange(4);fig,axes=plt.subplots(1,2,figsize=(11,3.5))
 for ax,key,title_ in zip(axes,('mean_deg','p95_deg'),('Pooled mean error','Pooled P95 error')):
  y=[float(r[key]) for r in rolling];ax.plot(x,y,'o-',linewidth=2.5,color='#'+TEAL,markersize=8);ax.set(xticks=x,xticklabels=[r['stride_rows'] for r in rolling],xlabel='Refresh stride (rows)',ylabel='Degrees',title=title_);ax.grid(alpha=.15)
  for i,v in enumerate(y):ax.annotate(f'{v:.2f}°',(i,v),xytext=(0,10),textcoords='offset points',ha='center',fontsize=12)
  ax.set_ylim(min(y)*.7,max(y)*1.2)
 fig.tight_layout();fig.savefig(BASE/'assets/refresh_presentation.png',dpi=170);fig.savefig(BASE/'assets/refresh_presentation.svg');plt.close(fig)
 fig,ax=plt.subplots(figsize=(10.4,3.6));x=np.arange(3);width=.32
 for i,(arm,col) in enumerate((('Raw',TEAL),('Pretrained-H',ORANGE))):
  a=[next(r for r in dev if r['deployment']==dep and r['quantity']==arm) for dep in ('D50','D60','D70')];mean=[float(r['mean_of_seed_macro_deg']) for r in a];sd=[float(r['sample_sd_across_seeds_deg'] or 0) for r in a]
  ax.bar(x+(i-.5)*width,mean,width,color='#'+col,label=arm,yerr=sd,capsize=4)
  for j,v in enumerate(mean):ax.text(j+(i-.5)*width,v+1.6,f'{v:.2f}°',ha='center',fontsize=12)
 ax.set(xticks=x,xticklabels=['D50 (3 matched seeds)','D60 (3 matched seeds)','D70 (1 matched seed)'],ylabel='Selected-dev macro mean angle (degrees)',ylim=(0,57));ax.legend(loc='upper left',ncol=2,frameon=False);ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
 fig.tight_layout();fig.savefig(BASE/'assets/development_presentation.png',dpi=170);fig.savefig(BASE/'assets/development_presentation.svg');plt.close(fig)


def build_presentation():
 prs=Presentation();prs.slide_width=PI(13.333333);prs.slide_height=PI(7.5);prs.core_properties.author='Ruoling Zhao';prs.core_properties.title='Calibration freshness and frozen representations: evidence from Experiments 31–34'
 def text(sl,x,y,w,h,content,size=20,color=NAVY,bold=False):
  box=sl.shapes.add_textbox(PI(x),PI(y),PI(w),PI(h));tf=box.text_frame;tf.word_wrap=True;tf.margin_left=PI(.02);tf.margin_right=PI(.02);tf.margin_top=PI(.02);tf.margin_bottom=PI(.02)
  for i,line in enumerate(content.split('\n')):
   para=tf.paragraphs[0] if i==0 else tf.add_paragraph();para.text=line;para.font.name='Calibri';para.font.size=PP(size);para.font.bold=bold;para.font.color.rgb=PC.from_string(color);para.space_after=PP(8)
  return box
 def rect(sl,x,y,w,h,color=LIGHT):
  sh=sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,PI(x),PI(y),PI(w),PI(h));sh.fill.solid();sh.fill.fore_color.rgb=PC.from_string(color);sh.line.fill.background();return sh
 def slide(title_,subtitle,source_):
  s=prs.slides.add_slide(prs.slide_layouts[6]);s.background.fill.solid();s.background.fill.fore_color.rgb=PC(255,255,255)
  text(s,.55,.3,12.2,.65,title_,30,bold=True);text(s,.57,1.02,12.05,.55,subtitle,15,GRAY)
  line=s.shapes.add_shape(MSO_SHAPE.RECTANGLE,PI(.57),PI(1.63),PI(12.15),PI(.025));line.fill.solid();line.fill.fore_color.rgb=PC.from_string(TEAL);line.line.fill.background()
  text(s,.58,7.08,10.95,.28,'Ruoling Zhao | '+source_,10,GRAY);text(s,12.1,7.06,.55,.3,str(len(prs.slides)),11,GRAY)
  s.notes_slide.notes_text_frame.text=SPEECH[len(prs.slides)-1][2]
  return s
 s=slide('Calibration freshness and frozen representations','TXP history → PAX at the next row | Northwestern FiO Polarization Tracking','Retrospective analysis • 23 Nov 2026')
 text(s,.65,2.05,11.9,1.45,'Fresher rolling calibration tracks better.\nThe tested frozen-H head does not beat Raw.',31,bold=True)
 rect(s,.65,4.05,11.95,1.35);text(s,.92,4.27,11.3,.98,'Experiments 31–34 • Existing artifacts only\nOriginal Experiment 33 permanently stopped at 33/90 candidates',22)
 text(s,.68,5.83,11.7,.6,'Ruoling Zhao (赵若伶) | Individual research contribution',20,TEAL,bold=True)
 s=slide('Two protocols — different information budgets','A lower error does not establish superiority when target-label access differs.','R1/R3 • Protocol distinctions')
 rect(s,.65,2.0,5.85,3.7);rect(s,6.82,2.0,5.85,3.7)
 text(s,.9,2.2,5.3,.65,'31/32: rolling PAX-assisted',23,TEAL,True);text(s,.9,3.0,5.25,2.55,'Historical TXP + fresh historical PAX\n↓ Local Ridge map, refreshed in time\nPredict PAX at the next row\nOnline target measurements permitted',21)
 text(s,7.08,2.2,5.3,.65,'33: no online PAX at inference',23,ORANGE,True);text(s,7.08,3.0,5.15,2.55,'Offline fit/dev PAX labels only\nTXP history + signed Δλ/14\n↓ Frozen Chronos-2 + external head\nNo PAX input or online calibration',21)
 text(s,.78,6.03,11.8,.6,'“Target-measurement-free” still uses measured TXP and offline supervision.',18,GRAY)
 s=slide('32 | More frequent refresh, lower saved error','Fixed 250-row window; identical 509,995 scored origins per schedule.','R1/R2 • Pooled rolling-calibration metrics')
 s.shapes.add_picture(str(BASE/'assets/refresh_presentation.png'),PI(.65),PI(1.95),width=PI(12.0))
 rect(s,.8,6.1,5.65,.65);rect(s,6.8,6.1,5.65,.65)
 text(s,1.0,6.22,5.2,.4,'Stride 50 vs 250: mean −32.96%',20,TEAL,True);text(s,7.0,6.22,5.2,.4,'P95 −42.73% • not a pure age effect',20,TEAL,True)
 s=slide('31 | Reliability depends on age and session','Weak associations; no causal or wavelength-generalization claim.','R1/R2 • Descriptive, serially correlated observations')
 rect(s,.7,2.0,3.75,2.0);rect(s,4.8,2.0,3.75,2.0);rect(s,8.9,2.0,3.75,2.0)
 text(s,.95,2.25,3.2,.55,'r = 0.197–0.255',27,TEAL,True);text(s,.95,3.0,3.15,.75,'Error vs calibration age',20)
 text(s,5.05,2.25,3.2,.55,'r = −0.114–0.007',25,TEAL,True);text(s,5.05,3.0,3.1,.75,'Error vs Gram condition',20)
 text(s,9.15,2.25,3.2,.55,'+1 nm session',26,ORANGE,True);text(s,9.15,3.0,3.0,.75,'Hardest rolling-calibration recording',19)
 text(s,.9,4.55,11.5,1.95,'• Small wavelength offset does not guarantee low error here.\n• Temporal blocks and large-error bursts vary by recording.\n• One session per wavelength confounds wavelength and acquisition conditions.',22)
 s=slide('33 | A partial study, with a clear development gap','18 Raw + 15 Pretrained-H completed; Random-H/Q and Pretrained-Q controls absent.','R2/R4 • Selected development only; not deployment-test results')
 s.shapes.add_picture(str(BASE/'assets/development_presentation.png'),PI(.8),PI(1.95),width=PI(11.8))
 text(s,.95,6.18,11.55,.5,'H is worse in 7/7 matched groups by 27.03–30.45°.',24,ORANGE,True)
 text(s,.95,6.68,11.55,.25,'Bars: seed-average recording-macro means; error bars: sample SD for n=3; D70 n=1.',11,GRAY)
 s=slide('34 | Checked evaluation issues do not explain the gap','Saved artifacts only • no model forward pass or new predictions.','R5 • Representation semantics and causal mechanism remain unresolved')
 checks=[('14 / 14 selections','Reconstructed from 1,400 saved scores'),('≤0.0062°','Maximum individual target-renormalization effect'),('≤0.0769°','Largest H mean improvement under tested shifts'),('Original axis order wins','All 6 permutations checked in every selected arm/group')]
 for i,(a,b) in enumerate(checks):
  x=.8+(i%2)*6.1;y=2.03+(i//2)*1.63;rect(s,x,y,5.65,1.35);text(s,x+.2,y+.18,5.2,.48,a,25,TEAL,True);text(s,x+.2,y+.76,5.2,.42,b,16,GRAY)
 text(s,.95,5.72,11.5,.85,'H training coordinate loss is already much higher before angular scoring.\nThat is evidence about this executed pipeline—not proof of the mechanism.',20)
 s=slide('What the evidence supports — and what it does not','Exploratory, selected-development findings; no foundation-model advantage claimed.','R2/R3/R5 • Limitations determine the conclusion')
 text(s,.8,2.0,11.8,3.5,'• No held-out deployment result for the seven comparisons\n• No completed random-backbone controls to isolate pretraining\n• Temporal dependence and overlapping prefixes\n• One recording per wavelength; historical data already examined\n• Cached representation semantics only partially verified',24)
 rect(s,.82,5.9,11.7,.75);text(s,1.02,6.06,11.25,.45,'Do not rank rolling PAX-assisted calibration against offline heads.',22,ORANGE,True)
 s=slide('Contribution, conclusion and reproducible delivery','Ruoling Zhao’s individual work within the shared team project.','Full report, script, appendix, source paths and checksums included')
 text(s,.8,2.0,11.8,2.25,'31  Mapping reliability diagnostics\n32  Calibration refresh-rate analysis\n33  Chronos-2 design, validation and partial execution\n34  Saved-artifact diagnostic audit',25)
 rect(s,.8,4.73,11.75,1.28);text(s,1.03,4.94,11.2,.96,'Protocol-specific findings, transparent limits, preserved originals.\nNo further training or feature extraction.',24,TEAL,True)
 text(s,.98,6.25,11.4,.4,'All 73 manifests and Protocol v3 preserved; original benchmark stopped at 33/90.',17,GRAY)
 assert len(prs.slides)==8
 # Geometric bounds and legibility checks before rendering.
 for sn,s in enumerate(prs.slides,1):
  for sh in s.shapes:
   assert sh.left>=0 and sh.top>=0 and sh.left+sh.width<=prs.slide_width+100 and sh.top+sh.height<=prs.slide_height+100,(sn,sh.name)
 prs.save(BASE/'02_Professor_Presentation.pptx')
 (BASE/'review/SLIDE_CONTENT.json').write_text(json.dumps([{'slide':i+1,'title':s.shapes[0].text,'text':[sh.text for sh in s.shapes if sh.has_text_frame],'speaker_notes':s.notes_slide.notes_text_frame.text} for i,s in enumerate(prs.slides)],indent=2),encoding='utf-8')

def build_appendix_and_repro():
 d=doc();title(d,'Results Appendix and Reading Guide','Full CSV tables and PNG/SVG figures are supplied alongside this guide')
 p(d,'This appendix contains byte-identical copies of 41 source CSV tables: six corrected calibration tables, 14 retrospective-analysis tables and 21 Experiment 34 diagnostic tables. Thirteen original figure sets are retained in both PNG and SVG. Two additional presentation charts are derived only from existing aggregate tables, with no new predictions or model evaluation.')
 p(d,'The CSVs are the complete numerical appendix. Long row-level prediction archives, feature caches and checkpoints are intentionally not duplicated. The external-artifact inventory identifies those dependencies and distinguishes freshly verified hashes from recorded provenance. Original files remain in place.')
 heading(d,'How to interpret the tables',2)
 for text in ['Calibration tables: rolling access to historical PAX; pooled error metrics weight rows, while recording-macro metrics weight sessions equally.','Experiment 33 tables: selected development predictions, not final deployment evaluation. D50/D60 have three matched seeds; D70 has one.','Experiment 34 tables: post-hoc diagnostic rescoring and metadata checks only. Best label shifts or permutations must not be promoted into corrected scientific performance.','Original saved selection records and Protocol v3 are immutable. Some historical status text predates the permanent stop; the completed registry is authoritative.']:p(d,text,'List Bullet')
 catalog=rows(BASE/'appendix/TABLE_CATALOG.csv')
 for scope,prefix in [('Corrected calibration results','appendix/calibration_tables'),('Analysis-only synthesis: 14 tables','appendix/analysis_only/tables'),('Experiment 34: 21 tables','appendix/experiment34/tables')]:
  heading(d,scope,2)
  group=[r for r in catalog if r['package_path'].replace('\\','/').startswith(prefix)]
  table(d,['CSV file','Rows','Role'],[[Path(r['package_path']).name,r['rows'],'Complete saved aggregate/diagnostic table'] for r in group],[4.25,.6,1.95])
 d.add_page_break();heading(d,'Figure index')
 sources=[(A/'figures','Analysis-only synthesis'),(D/'figures','Experiment 34 diagnostics')]
 for folder,label in sources:
  heading(d,label,2)
  for image in sorted(folder.glob('*.png')):
   fig(d,image,image.stem.replace('_',' ')+' — '+str(image.relative_to(BASE)),6.65)
 p(d,'Companion SVG files permit scalable reuse. Every figure was validated against its source checksum and opened during image validation. Slide-specific figures in assets/ are replots of the aggregate CSVs, not new experiments.')
 save(d,'05_Results_Appendix_Guide.docx')
 repro='''# Reproducibility and artifact inventory

Author: Ruoling Zhao. Final package dated23 November2026. This is a permanent analysis-only submission.

## Scope and execution prohibition
The original Experiment33 stopped after33/90 candidates. No original or reduced training worker may be resumed as part of reproduction. Do not run smoke tests, feature extraction, model training, model forward passes or dataset regeneration. No deleted-local-cache assumption is required: all originals remain present. The Baidu archive is uploaded but NOT independently hash-verified; no cloud transfer occurs in this package.

## Entry points
- 01_Research_Report.docx / .pdf: comprehensive English report.
- 02_Professor_Presentation.pptx / .pdf: eight slides with speaker notes.
- 03_Executive_Summary.docx / .pdf / .txt: concise summary.
- 04_Five_Minute_Speaking_Script.docx / .pdf / .txt: slide-aligned speaking script; five-minute pacing is estimated, not recorded.
- 05_Results_Appendix_Guide.docx / .pdf: navigation and figures.
- appendix/TABLE_CATALOG.csv: paths, row counts and schema for41 complete source tables.

## Inputs, checksums and verification levels
EXTERNAL_ARTIFACT_INVENTORY.csv lists exact source paths, sizes, SHA-256 values and whether freshly verified during consolidation or only recorded by an earlier analysis. It consolidates source provenance from both completed analysis studies. COPIED_ARTIFACT_PROVENANCE.csv maps package copies to their scientific sources. FROZEN_MANIFESTS_73.csv and original_protocol/manifest_lock.json preserve all73 frozen-manifest hashes without duplicating all NumPy payloads. preserved_originals_508_inventory.json records508 historical local copies, all hash-verified during consolidation; their cloud source paths were not hydrated. The protected update4000 checkpoint was also freshly verified. pretrained_cache_SHA256_MANIFEST.csv records332 shards plus index.json; those payloads were not rehashed or copied for packaging.

Original Protocol v3 is copied byte-identically into original_protocol/. Its historical draft/approval wording and progress files are preserved as records; execution was authorized in project history. Current scope is the permanent stop documented by this package and the analysis-only study. Raw MAT files, credentials, account tokens and model-weight payloads are not bundled. Source paths may contain the local Windows username and are provenance, not credentials.

## Reproduce existing analyses only
Use the canonical private repository and locally available artifact dependencies listed in the inventories. The package is complete for reviewing reported tables/figures; it is not a self-contained distribution of all large input payloads. Corrected31/32 archives total about189MB compressed; selected33 predictions/labels and checkpoint-score JSONs are also external prerequisites. Missing inputs are a stop condition, not permission to train, re-extract features or download bulk data.

The scripts in analysis_source/ are exact copies of the executed analysis sources. They infer repository paths from directory depth and must NOT be run directly from this nested archive directory. Copy one into a NEW sibling folder under zhaoruoling-results/ at the same depth as the original analysis folder, then execute it with an existing Python3.11 environment containing NumPy1.26.4 and Matplotlib3.11.2. They use standard-library memory counters and import no Torch/Chronos. New output folders are required; historical outputs must never be overwritten. Existing receipts reference local LOCAL_ARTIFACT/D: paths, so a relocated reproduction requires an explicit audit-only path mapping, not edits to historical receipts.

Example (repository root, new output folder name):
    New-Item -ItemType Directory zhaoruoling-results/reproduced_analysis_only
    Copy-Item zhaoruoling-results/final_submission_20261123/reproducibility/analysis_source/analyze_saved_results.py zhaoruoling-results/reproduced_analysis_only/
    python -B zhaoruoling-results/reproduced_analysis_only/analyze_saved_results.py

Repeat with audit_saved_pipeline.py in a DIFFERENT new sibling folder for Experiment34. The31/32 reference sources are retained for provenance only; running their experiment commands is outside this final-submission scope. No new model predictions are needed for any reported finding.

## Rebuild documents, without recomputing science
build_documents.py reads verified aggregate tables and copied figures. Document dependencies were installed into an isolated TEMP directory, not into the scientific environment: python-docx1.2.0, python-pptx1.0.2, lxml5.3.0, XlsxWriter3.2.0. PDF rendering/review additionally used pypdf5.1.0 and PyMuPDF1.24.14. Set RUOLING_DOC_BUILD_DEPS to an equivalent isolated dependency directory. Use a fresh copy of the submission skeleton; builder outputs are not intended to overwrite this final package. Office COM exports only newly created documents and never opens scientific artifacts.

## Final review
EVIDENCE_VALIDATION.json records consolidation checks and the protected-input snapshot. review/FINAL_REVIEW.json records numerical/text/layout checks, PDF page counts, source preservation and Git-index preservation. SHA256SUMS.csv covers final deliverables, appendix and reproducibility files. Its own digest and optional delivery-ZIP digest are supplied separately to avoid circular self-hashes.
'''
 (BASE/'reproducibility/README.md').write_text(repro,encoding='utf-8')
 readme='''# Professor-ready research package — Ruoling Zhao

Start with03_Executive_Summary.pdf, then02_Professor_Presentation.pdf. The editable English report is01_Research_Report.docx. For oral delivery use04_Five_Minute_Speaking_Script.txt; the same script is in slide notes.

Original Experiment33: STOPPED at33/90 candidates. All33 completed runs and their artifacts are preserved. Reported Raw/H comparisons are selected DEVELOPMENT results. Random-backbone/Q scientific controls are missing. No foundation-model advantage is claimed. Rolling PAX-assisted calibration has a different information budget from offline heads.

Contents: Word report and PDF; PowerPoint deck and PDF; executive summary; five-minute script; appendix guide;41 source CSV tables;13 source figure sets; diagnostic source and validation records; source-path/checksum inventories. Large data, features and checkpoints remain external and untouched. See reproducibility/README.md for dependencies and verification scope.

No training, feature extraction, new model predictions, cloud transfer, deletion, staging, commit or push was performed for this package. Prior scientific reports are copied as immutable source records; the polished report is the reader-facing synthesis.
'''
 (BASE/'README.md').write_text(readme,encoding='utf-8')


def main():
 assert not (BASE/'01_Research_Report.docx').exists(),'Use a fresh package directory'
 chart_assets();build_report();words=build_summary_and_script();build_presentation();build_appendix_and_repro()
 versions={'python_docx':__import__('docx').__version__,'python_pptx':__import__('pptx').__version__,'matplotlib':matplotlib.__version__,'numpy':np.__version__}
 (BASE/'review/BUILD_RECORD.json').write_text(json.dumps(dict(author=AUTHOR,date=DATE,spoken_word_count=words,estimated_words_per_minute=words/5,slides=8,versions=versions,models_loaded=False,training_updates=0),indent=2),encoding='utf-8')
 print(json.dumps(dict(docx_files=[p.name for p in BASE.glob('*.docx')],pptx_files=[p.name for p in BASE.glob('*.pptx')],spoken_words=words,estimated_words_per_minute=words/5)),flush=True)

if __name__=='__main__':main()

