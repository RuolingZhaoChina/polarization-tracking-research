# Experiment 34: saved-artifact audit of the Raw / Pretrained-H gap

Ruoling Zhao — 2026-11-23. Analysis only. No model loading or forward passes, training, feature extraction, new scientific predictions or changes to previous reports/results.

## Verdict

The **27.033–30.454 degree selected-development gap is present in the saved predictions**. It is not explained by the checked angular arithmetic, vector normalization, macro/pooled confusion, development subset membership, recorded checkpoint selection or stored optimizer metadata. These checks support real underperformance of this particular saved frozen-H/head pipeline on its selected development data. They do not prove the entire historical representation pipeline bug-free or identify the causal mechanism. Actual cache-content/native-encoder parity and fresh checkpoint-to-prediction parity remain unverified under the no-inference/no-feature-access restriction.

This is an exploratory diagnosis of seven selected-development comparisons (D50/D60, seeds 42/123/2026; D70, seed 42). It is not a new deployment evaluation. The original 90-candidate study stopped permanently at 33 completions for resource constraints; the reduced training proposal was not executed. Random-backbone and Q scientific controls are missing. No pretrained-foundation-model advantage or general model-family failure is claimed.

## Potential-issue verdicts

| Potential issue | Verdict | Evidence / limit |
| --- | --- | --- |
| Representation H/Q slot and origin indexing | PARTIALLY VERIFIED | Code maps encoder token 3 to H cache slot 0, token 5 to Q slot 1; metadata agrees; every dev origin maps uniquely and synthetic boundary/reordering sentinels pass. Historical validation records pass. No full-cache semantic parity or fresh native extraction was performed; a latent semantic cache bug cannot be ruled out solely from metadata. |
| Checkpoint/LR selection and unequal search budgets | PASS | Rebuilt all 14 selections from 1,400 saved score records; each group/arm has both LRs and 50 checkpoints. Exact selected LR/update and ranking agree. Development scores remain selection-biased; passed selection logic does not produce held-out evidence. |
| Wrong checkpoint, architecture or optimizer state | PASS | All 14 checkpoint descriptors match arm/deployment/seed/update and sampler hash; exact 31,171/31,075 parameter counts, finite weights/moments, registered AdamW settings and optimizer step counts. No model was instantiated. No fresh checkpoint-to-prediction forward parity is permitted; prior reload-parity records are historical evidence. |
| Wrong development subset, duplicate rows, recording mixing or fit/dev boundary | PASS | All three deployment ID/target lists match ordered label rows and integer boundaries; target histories end at j−1 without crossing recording starts. Every stored minibatch target is in the fitting manifest. Original MAT-to-label correspondence is supported by pinned preparation code/hash provenance, not freshly reloaded raw recordings. |
| Degrees/radians, angular formula, clipping or pooled/macro aggregation | PASS | Original selected mean/P95 reproduced to 1.07e-14 degrees, known-angle tests included, macro and pooled kept distinct. Development selection optimism remains; this is not deployment evaluation. |
| Prediction normalization or near-zero/nonfinite outputs | PASS | No invalid vectors; positive-scaling invariance max difference 4.57e-12 degrees. Renormalizing stored labels changes individual angles by at most 0.00616755 degrees. Small target float32 norm rounding exists; report its measured effect rather than replacing original scores. |
| One-step/patch-size temporal shift | DIAGNOSTIC | Using common interior rows, H maximum improvement across tested shifts ±1/2/16/64/128 is 0.0769 degrees. Exact subset/history bookkeeping passes. Post-hoc lag scans cannot prove acquisition-time alignment; autocorrelated labels can improve under arbitrary shifts. No correction is applied. |
| Simple output channel permutation | DIAGNOSTIC | H maximum post-hoc improvement across all 6 output-axis permutations is 0.0000 degrees; see per-group CSV. Stored labels, outputs and head metadata use S1,S2,S3 order. Permutation sensitivity is not proof of an axis bug; flexible post-hoc remapping is outcome-dependent and not a new scientific result. |
| Optimization underfitting, representation information loss or inductive mismatch | UNRESOLVED MECHANISM | Saved training/development MSE and directional/radial decompositions describe error but cannot isolate the mechanism. No random-backbone controls or Q runs, no new predictions and no retraining are available; avoid attributing the gap causally to pretraining. |

PASS means the explicitly stated numerical/metadata checks passed, not proof against every conceivable bug. PARTIALLY VERIFIED and UNRESOLVED limits are substantive.

## Reproducible numerical evidence

The preserved first audit attempt stopped on a split historical/local metric path. The final audit explicitly resolved 39 early score records from the historical D: copies, checked candidate metadata and duplicate hashes, and generated no replacement scores. That failed-attempt directory remains unchanged.


- All 14 saved selected checkpoint scores were independently reproduced. Maximum mean/P95 discrepancy: **1.07e-14°**. Known identical/orthogonal/antipodal cases give 0/90/180°. Metric units, clipping and aggregation agree with executed code.
- Prediction direction is normalized during angular evaluation. Unit-normalizing stored float32 targets changes any individual angle by at most **0.00616755°**, far below the 27–30° gap. Positive scalar multiplication of stored outputs leaves direction scores unchanged up to **4.57e-12°**. No invalid/nonfinite or <=1e-8 vectors were found. Do not normalize training-loss outputs retrospectively; the registered loss is coordinate MSE on raw predictions.
- All 1,400 score records (14 groups ? 2 LRs x50 checkpoints) reconstruct exactly the saved choices. Selected checkpoint metadata matches arm, deployment, seed, LR, update, protocol and minibatch hash; optimizer steps/moments and head dimensions agree. Restricted pickle parsing exposes descriptors only and executes no Torch code or neural network.
- The integer target manifests, global IDs, history endpoints and fitting-membership checks pass. Overlapping development targets have byte-identical stored labels across expanding deployments. These checks cannot replace acquisition timestamp or raw MAT verification; the prepared-label/source hashes and preparation code are the available provenance.
- The source trace stores H=encoder token 3 in cache slot 0 and Q=token 5 in slot 1. All dev IDs map uniquely through sorted cache IDs,4,096-row shard and intra-shard indexing. Synthetic boundary/reordering sentinels pass without creating or reading model features. Metadata and earlier feasibility checks agree. A cache-value semantic bug cannot be excluded from IDs and metadata alone.

| Arm | Minimum raw-output norm | Range of recording/group median norms | Invalid vectors |
| --- | --- | --- | --- |
| Raw | 0.623001 | 0.863–1.070 | 0 |
| Pretrained-H | 0.00473099 | 0.561–0.740 | 0 |

Smaller raw norms can amplify sensitivity when directions are uncertain, but a positive scale change alone cannot change the angular error. Norm/error association is descriptive, not an explanation by itself. Saved training and development coordinate MSE curves are included: persistent error before angular conversion would argue against an angular-only reporting bug. The radial/directional MSE decomposition is an algebraic description, not a fitted causal model.

![Existing learning curves](figures/01_saved_learning_curves.png)

![Norm and direction diagnostics](figures/02_norm_and_direction.png)

Additional measured evidence: across the 14 matched full candidates per arm (both LRs), last 100-update mean training coordinate MSE ranges **0.0182?0.0219 for Raw** versus **0.1469?0.1909 for H**. This gap exists on fitting minibatches before angular evaluation; it is inconsistent with an angular-reporting-only explanation. It does not distinguish optimization difficulty from information/inductive-bias limitations. These are training diagnostics, not a model-selection score. The median across recording/group output-norm medians is **0.989 (Raw)** versus **0.639 (H)**. H therefore shows output shrinkage, but normalization removes magnitude itself from angular scoring. Maximum recording-mean difference between original arccos and direction-only atan2 is **6.70041e-07?**.

## Temporal and coordinate sensitivity

All label-shift comparisons use the same per-recording interior, excluding 128 rows from each end; positive lag compares stored p[j] with existing y[j+lag]. The tested shifts are−128,−64,−16,−2,−1,0,+1,+2,+16,+64,+128 rows. This probes one-row and patch-size offsets without crossing recordings, changing subsets or generating predictions. The largest post-hoc H macro improvement is **0.0769°**. Full per-group results are in `lag_diagnostic_summary.csv`. Temporal autocorrelation means a nonzero lag can improve a score without revealing a bookkeeping bug. Do not apply the best lag as a correction or rank its score scientifically.

All six simple output-axis permutations are also scored diagnostically on existing vectors. The largest H macro improvement is **0.0000°**. A smaller error under an outcome-selected permutation is not proof of a channel swap; systematic ambiguity would need source/metadata evidence or independent measurements. No transformed vector file or corrected prediction set is saved.

![Temporal sensitivity](figures/03_lag_sensitivity.png)

![Axis sensitivity](figures/04_axis_permutations.png)

![Coordinate loss decomposition](figures/05_coordinate_loss_decomposition.png)

## What remains unresolved

The recorded H state is a final historical-patch state, not an isolated last-row embedding. Native context normalization, task inductive bias, feature usefulness, optimization and missing absolute-scale side channels are plausible hypotheses, not identified causes. We do not train a replacement, fit a corrective transform, inspect unavailable random/Q scientific results, execute any head, or create new predictions. Fresh model/feature reconstruction is outside this experiment. Historical frozen-digest and reload-parity records support prior implementation behavior but are not repeated here.

No held-out deployment conclusion follows from the same development labels used for checkpoint/LR selection. Seeds and overlapping temporal prefixes are dependent; no IID p-values or confidence claims are made. The geometric sensitivity scans are post-hoc diagnostics, not additional candidates or tuned improvements. Source and metadata validation cannot prove every raw acquisition row was originally paired correctly.

## Preservation and reproduction

Run `audit_saved_pipeline.py` only in a fresh sibling directory at this depth using the existing Python3.11 + NumPy + Matplotlib environment. It imports no Torch or Chronos, whitelists checkpoint serialization descriptors, memory-maps saved predictions/labels, caps process RSS at 384 MiB, and writes only this new experiment directory. The script checks source/protocol/manifests/prediction receipts and rehashes every consumed input after analysis. Existing reports, original checkpoints/results, 73 manifests, local feature cache and backups remain unchanged. `SOURCE_TRACE.txt`, `INPUT_PROVENANCE.json`, `CHECKS.json`, per-issue CSVs and aggregate figures provide reproducible evidence. No training worker is restarted.
