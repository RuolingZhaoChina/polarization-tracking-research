# Experiment 33 protocol: frozen Chronos-2 representations for TXP-to-PAX prediction

**Owner:** Ruoling Zhao (赵若伶). **Draft v3, 2026-11-07; conventions fixed for final review; awaiting approval.**

Source of truth: Ruoling's November 7 specifications supplied in this conversation. This document formalizes those specifications; it does not claim an earlier on-disk Experiment 33 registration existed. No training or benchmark execution is authorized by creating this document. Existing feasibility results remain unchanged. The five decisions approved in v2 remain in force. Draft v3 specifies all remaining conventions for final review. Fixed means specified by this draft, not permission to execute; final approval remains pending.

## 1. Research question and scope

Does a frozen pretrained Chronos-2 backbone provide useful representations for predicting PAX at the next observed row from TXP history and signed wavelength difference, beyond raw inputs and an otherwise identical randomly initialized frozen backbone?

Only the external output head is trainable. No internal adapters, LoRA, backbone fine-tuning, PAX context, or online PAX calibration. This is a Chronos-2 representation study; previous Moirai/TiRex frozen-head work provides context rather than a claim of novelty for frozen heads in general.

Primary sample: 64 historical three-component TXP rows plus signed wavelength difference, predicting the unit-normalized three-component PAX vector at the next row. Next row is the operational horizon; do not infer a uniform physical time interval from filenames without acquisition metadata.

## 2. Immutable backbone and technical feasibility

- Checkpoint: `amazon/chronos-2`, revision `29ec3766d36d6f73f0696f85560a422f50e8498c`.
- Source: `amazon-science/chronos-forecasting`, revision `80f62c71e87fe4506fb08647ac814a82725ba45d`, package version 2.3.1.
- Config SHA-256: `ef1143bfdc9c0376d9a056eefca46cb4b1ec3d0ffacd541ff56feb40fb708031`.
- Weight-file SHA-256: `ddcda3c7508bf2528087723e98a20707cc04b7f370ae275a9fd88078ddba4f42`.
- Pretrained parameter SHA-256: `a862ae6ef5cc2fe4c31f8e1d4ab7b293a72895bc2c68f1676d7d476f6c278b33`; 119,477,664 parameters. Digest convention is parameter name followed by contiguous float32 tensor bytes in `named_parameters()` order.
- Validated feasibility: [report](33_chronos2_feasibility/smoke_results/2026-11-07_v1/REPORT.md), 42 checks passed. Those checks establish extraction feasibility, not downstream prediction accuracy.

Use 64 rows, native input patch/stride 16, one masked output patch, three channels grouped within each context, and distinct groups for different contexts. In CPU float32 feasibility testing, `Chronos2Pipeline.embed` returns `E` with per-context shape `[3,6,768]`:

| Index | Meaning |
|---|---|
| 0-3 | Four historical patches; patch 3 contains rows t-15 through t |
| 4 | REG token |
| 5 | One masked prediction-position patch covering t+1 through t+16 |

`H = E[:,3,:]` and `Q = E[:,5,:]`, each `[3,768]`. These are final encoder hidden states, not forecast values. H is a historical patch state, not an isolated single-observation embedding. Q is a future patch state, not a dedicated t+1-only token. The external head learns a t+1 target from this patch representation. H is produced by the native encoder including the masked query, with no observed future values supplied. Keep query count and masks identical across all representation arms.

Q is technically defined and accessible: its native projection plus inverse normalization reconstructs the model's TXP quantile forecasts. Native TXP forecasting parity must remain a validation check, not a substitute for a PAX head.

All backbone parameters have `requires_grad=False`; use `eval()` and `no_grad()` during extraction. Only heads use training mode. Freeze the native forecast projection too, even though the downstream head does not use it. Do not activate cross-task learning or pass PAX/future observations as model inputs.

## 3. Five registered arms and exact architectures

All linear layers include biases. Apply exact GELU (`approximate='none'`) after every hidden linear layer, and no activation after the output layer. No dropout, extra normalization, trainable embeddings or additional features. Initialize heads with the pinned PyTorch `nn.Linear` constructor defaults, in forward-layer order under the isolated head seed below; no extra initialization pass.

| Arm | Input to trainable head | Frozen feature source | Trainable parameters |
|---|---|---|---:|
| Raw | 64 * 3 TXP history flattened, plus signed Delta_lambda | None | 31,171 |
| Random-H | Three 768-dimensional H channel states, plus signed Delta_lambda | Randomly initialized Chronos-2 | 31,075 |
| Random-Q | Three 768-dimensional Q channel states, plus signed Delta_lambda | Same random Chronos-2 realization as Random-H | 31,075 |
| Pretrained-H | Three 768-dimensional H channel states, plus signed Delta_lambda | Pinned pretrained Chronos-2 | 31,075 |
| Pretrained-Q | Three 768-dimensional Q channel states, plus signed Delta_lambda | Same pretrained checkpoint as Pretrained-H | 31,075 |

### Representation head

Apply one **shared** `Linear(768,32)` and GELU independently to each of S1, S2, S3. Concatenate in that order to 96 dimensions; append normalized signed Delta_lambda to obtain 97. Then `Linear(97,64) -> GELU -> Linear(64,3)`.

| Component | Parameter calculation | Count |
|---|---|---:|
| Shared channel projection | 768 * 32 + 32 | 24,608 |
| Hidden layer | 97 * 64 + 64 | 6,272 |
| Output layer | 64 * 3 + 3 | 195 |
| Total | | **31,075** |

The same projection weights are used for all channels; three separate projections would violate this parameter budget. The native 768-dimensional states remain channel-specific. Do not replace them with Chronos forecasts, channel averages, or concatenated H+Q.

### Raw head

History is time-major `[64,3]`, oldest to newest, channels S1/S2/S3. Flatten to 192 dimensions and append normalized signed Delta_lambda: `Linear(193,128) -> GELU -> Linear(128,48) -> GELU -> Linear(48,3)`.

| Component | Parameter calculation | Count |
|---|---|---:|
| Hidden layer 1 | 193 * 128 + 128 | 24,832 |
| Hidden layer 2 | 128 * 48 + 48 | 6,192 |
| Output layer | 48 * 3 + 3 | 147 |
| Total | | **31,171** |

Raw has 96 more trainable parameters (about 0.31%); report exact counts rather than claiming equality.

### Random representation controls and paired seeds

Random-H/Q are real TXP histories passed through a complete frozen randomly initialized Chronos-2 with the exact pinned architecture, native normalization, patching, masks, grouping and single-query layout. They are not sampled noise vectors, a random projection matrix, shuffled pretrained states or a partially pretrained model.

Read only the hash-verified local config into `Chronos2CoreConfig`, then construct `Chronos2Model(config)` directly on CPU in float32 under the backbone RNG below. Do not use a weight-loading `from_pretrained`, copy pretrained tensors or insert adapters. The pinned constructor invokes native `post_init()` once: retain its native random distributions and constant bias/norm initializations; do not reset it afterwards. Wrap it in `Chronos2Pipeline(model=model)`, freeze every parameter including the unused native forecast projection and call `eval()` to disable dropout.

Extract H and Q from the same encoder call. One random backbone realization per base seed is shared across Random-H/Q, both LRs and all deployments; never redraw it per sample/minibatch/checkpoint. Record config hash, parameter count and full parameter digests before/after use. Reproduce the initial random digest from the same constructor/seed during implementation validation; do not invent an expected random digest before construction. Keep the pretrained checkpoint digest separate.

Use base seeds s=42,123,2026 and deployment index d=0,1,2 for D50,D60,D70. Isolate RNG streams; constructing a backbone must not advance head/sampling streams.

| Purpose | Seed formula | s=42 | s=123 | s=2026 |
|---|---|---:|---:|---:|
| Random backbone, CPU Torch | s+100000 | 100042 | 100123 | 102026 |
| Representation-head initialization, CPU Torch | s+200000 | 200042 | 200123 | 202026 |
| Raw-head initialization, CPU Torch | s+300000 | 300042 | 300123 | 302026 |
| D50 minibatches, NumPy PCG64 | s+400000 | 400042 | 400123 | 402026 |
| D60 minibatches, NumPy PCG64 | s+410000 | 410042 | 410123 | 412026 |
| D70 minibatches, NumPy PCG64 | s+420000 | 420042 | 420123 | 422026 |

Construct each Torch module inside CPU `torch.random.fork_rng(devices=[])` with the appropriate `torch.manual_seed`. Reference execution uses the existing pinned Torch 2.4.1+cpu environment, float32 and deterministic algorithms. A later device/precision change requires approval and a documented parity check.

For a base seed, save one initial representation-head state and deep-copy it into all four representation arms and every deployment/LR candidate. Raw has its own reproducible initial state because its architecture differs, reused across deployments/LRs. Every candidate starts from its initial head state with a fresh optimizer; never share a trained object, warm-start or transfer training between deployments. Record initial head-state hashes.

For each (s,d), use `numpy.random.Generator(numpy.random.PCG64(s+400000+10000*d))`. In update order and then minibatch-position order, draw recording index `rng.integers(R)`, then origin-list index `rng.integers(M_r)` from that recording's sorted eligible fitting targets. Save/hash this exact sequence and reuse it across all arms/LRs. Caching/evaluation must not consume this stream. Fix recording order to `known_recordings` in the existing checkpoint registration and record it in the manifest. Smoke and final benchmark have separate subset/sequence manifests, even though they use the same seed formulas.

## 4. Input and target preprocessing

Primary inputs are only observed TXP and signed wavelength metadata. No PAX values, map matrices, calibration ages, absolute sample indices, timestamps, future TXP, forecast values, file IDs or deployment IDs are concatenated to the head.

- Normalize each observed TXP Stokes vector to unit length, matching the approved feasibility path. Chronos applies its native per-channel instance normalization using that context only. The Raw arm receives the same unit TXP rows, without Chronos instance normalization.
- Normalize each PAX target to unit length independently; use it only as a fitting, development or scoring target. Never derive input statistics from PAX.
- Signed difference is `Delta_lambda = lambda_PAX - lambda_TXP`, in nm. **Approved fixed scaling:** `delta = Delta_lambda / 14 nm`; do not take the absolute value, fit the scale to evaluation observations, or clip the sign. For the five existing offsets -5,+1,+5,+10,+14 nm this yields -5/14,1/14,5/14,10/14,1.
- No extra standardization of hidden features or TXP values. Compute each vector norm in float64 and cast the resulting unit vectors to float32. Any later transformation requires an approved revision fitted on fitting data only.
- Before arm-specific extraction, exclude samples with any nonfinite historical TXP component, nonfinite permitted PAX target component, or TXP-row/target float64 norm <=1e-8. Save exclusions/reasons in a common manifest; every arm uses identical remaining targets. Do not inspect target values for subset selection except these validity checks or interpolate using future observations. Nonfinite hidden features are implementation failures, not arm-specific exclusions. An empty required interval or insufficient smoke subset halts for review; never silently omit a recording or change its sampling weight.

## 5. Deployment splits and exact time boundaries

For each recording of length N, define zero-based target index j, origin t=j-1, inputs TXP `[j-64,j)` (rows j-64 through j-1), and target PAX[j]. Use integer arithmetic, not floating-point rounding:

`C=(q*N)//100`, `A=(4*C)//5`, `E=((q+10)*N)//100`, where q=50,60,70 and // is floor division.

| Deployment | Prefix end C | Fit/dev boundary A | Evaluation end E |
|---|---|---|---|
| D50 | (50*N)//100 | (4*C)//5 | (60*N)//100 |
| D60 | (60*N)//100 | (4*C)//5 | (70*N)//100 |
| D70 | (70*N)//100 | (4*C)//5 | (80*N)//100 |

Before common data-validity exclusions:

- Fitting target indices: `[64,A)`.
- Development target indices: `[max(64,A),C)`.
- Evaluation target indices: `[max(64,C),E)`.
- All intervals are half-open and target-based. Targets j<64 lack complete history. Empty required intervals are failures, not permission to borrow rows.
- Latest fit target is A-1, first dev target A; latest dev target C-1, first evaluation target C for the existing recordings. No extra shift, gap or shared target label.
- Target C is evaluation even though its origin C-1 precedes the prefix end. The last evaluation target E-1 has origin E-2. Origin E-1 would predict excluded target E and is not evaluated.
- No extracted/scored target reaches `(80*N)//100` or later. D70 stops strictly before that boundary.

| N | Deployment | Fitting targets | Development targets | Evaluation targets |
|---:|---|---|---|---|
| 100,000 | D50 | [64,40000) | [40000,50000) | [50000,60000) |
| 100,000 | D60 | [64,48000) | [48000,60000) | [60000,70000) |
| 100,000 | D70 | [64,56000) | [56000,70000) | [70000,80000) |
| 400,000 | D50 | [64,160000) | [160000,200000) | [200000,240000) |
| 400,000 | D60 | [64,192000) | [192000,240000) | [240000,280000) |
| 400,000 | D70 | [64,224000) | [224000,280000) | [280000,320000) |

Inference may use newly available TXP within an evaluation block, always ending at j-1; no new PAX observations or calibration updates. TXP histories may cross split boundaries because they are observed inputs; that does not permit sharing target labels.

These are three separately fitted expanding-prefix deployments. Labels evaluated in D50 may later belong to a permitted offline prefix in D60/D70. Do not adapt design choices from those earlier evaluation scores. Contexts may overlap across boundaries because TXP history is observable; target labels remain disjoint within each deployment. Temporal dependence must be acknowledged in uncertainty estimates.

Primary organization: one head per arm/deployment/seed trained jointly on the five existing wavelength recordings, with per-recording chronological boundaries. **Approved wavelength-balanced training sampling uses equal recording-level sampling:** choose one of the R included recordings with probability 1/R, then choose an eligible fitting origin uniformly within it, with replacement, for each minibatch item. The current five recordings each represent one wavelength, so each recording/wavelength has probability 1/5. Reuse the exact sampled minibatches across arms and learning rates. This prevents longer recordings from dominating fitting. Equal recording-level sampling remains the rule if multiple recordings later share a wavelength; it does not imply equal wavelength-group probability in that different dataset. Evaluation density is fixed below for this draft.

Full-benchmark evaluation density: all common eligible development/evaluation targets, processed in batches, with no post-hoc subsampling. Only the separate implementation smoke test uses its fixed subsets. Before any training, freeze manifests containing recording hashes, N, offsets, boundaries, eligible/excluded origins and deterministic sample order. If resource limits require an origin cap, obtain approval for that manifest change before running; never quietly thin origins after observing results.

## 6. Training and model selection

| Setting | Registered value |
|---|---|
| Trainable module | External head only |
| Optimizer | AdamW |
| Learning-rate candidates | 1e-3, 3e-3 |
| Weight decay | 1e-4 |
| Batch size | 128 |
| Gradient clipping | Global gradient L2 norm <=1 |
| Maximum updates | 5,000 per candidate |
| Checkpoint/development evaluation | Every 100 updates, including update 5,000 |
| Seeds | 42, 123, 2026 |
| Training loss | Coordinate MSE against unit PAX targets (approved) |
| LR/checkpoint selection | Development mean angular error; development P95 secondary (approved) |

For B samples, `L = sum_b sum_c (yhat[b,c] - unit_PAX[b,c])**2 / (3B)`. Do **not** normalize yhat before computing loss. PAX training labels and development labels never enter feature extraction or inference APIs.

Optimizer conventions: AdamW betas=(0.9,0.999), eps=1e-8, constant LR, decay all head parameters including biases, no scheduler, float32/no mixed precision, `foreach=False` and `fused=False`. Start each candidate from its paired initial state with a fresh optimizer. Run exactly 5,000 updates unless a validation failure stops the stage; no early stopping/adaptive budget. Checkpoints at 100,200,...,5000 are eligible; update 0 is diagnostic only. Smoke alone is capped at 200 updates.

**Approved model-selection criterion:** choose the learning-rate/checkpoint pair with the lowest development mean angular error. Use development P95 angular error as the secondary criterion. Operationalize this as lexicographic minimization of (equal-recording mean of recording-level mean angular errors, equal-recording mean of recording-level P95 angular errors, learning rate, update index). Thus P95 breaks exact primary-score ties; a better P95 never overrides a worse mean angular error. If both angular criteria tie exactly, prefer 1e-3, then the earlier update. Use the same fixed development origins for all candidates and retain unrounded scores for selection. The secondary statistic is the average recording-level P95, not pooled-origin P95. An invalid prediction triggers the common stage-stop policy in Section 7; do not select another candidate and continue, or drop predictions to improve its score. Selection is separate for each arm/deployment/seed. Coordinate MSE remains the training loss and a reported diagnostic; it is not the selection metric. Do not select using deployment evaluation scores, refit on development labels, or ensemble checkpoints. Report both candidates' loss and development angular curves, the selection scores and the chosen step. Fit/dev roles remain unchanged after selection.

With the fixed recording-balanced organization, the full design has `5 arms * 3 deployments * 3 seeds * 2 candidates = 90` head-training runs, at most 450,000 optimizer updates, producing 45 selected checkpoints. Frozen feature extraction can be shared between learning rates and H/Q readouts. This is a budget declaration, not permission to run the full benchmark.

## 7. Evaluation metrics and reporting

Retain raw float32 predictions. Cast predictions and unit PAX targets to float64 for evaluation. For valid predictions, compute `u_hat=yhat/||yhat||`, then `angle=acos(clip(dot(u_hat,u_target),-1,1))*180/pi`. Do not use an epsilon denominator, substitute vectors or normalize predictions in the training loss. Require evaluated unit-vector norms within 1e-6 of one. Accumulate metrics in float64; percentiles use NumPy `method='linear'`.

### Common invalid-prediction policy

Apply this policy identically to all five arms, candidates, seeds and stages:

1. Any nonfinite forward value, hidden feature, loss, gradient or parameter is a validation failure. At actual dev/evaluation scoring, a prediction with any nonfinite component/norm or float64 norm <=1e-8 is an invalid angular prediction; a failed unit-norm check is also a failure. A finite near-zero raw output may have coordinate MSE but no angular direction.
2. Stop the current experimental stage immediately and save arm/deployment/seed/LR/update, recording/target indices, raw values, norms and failure reason. Do not continue other candidates to obtain a winner, silently retry/reseed, change LR, drop rows, assign a 180-degree penalty or replace vectors. Resume only after review and a documented resolution.
3. Mark the affected recording/run angular summaries and every dependent macro/pooled aggregate `null/NA`, with `status=invalid_prediction` and counts. Unaffected partial diagnostics are not a completed comparison. Finite raw coordinate MSE may remain a flagged diagnostic; nonfinite coordinate metrics are also NA. Never publish a valid-only angular average as the official score.
4. Input/target exclusions are the common pre-arm manifest in Section 4. Prediction failures never change that manifest. Intentionally invalid synthetic unit tests must verify this handling without being mistaken for failed real-data predictions.

### Per-recording metrics

For a fixed arm/deployment d/seed s, recording r has n_r evaluated targets. For a valid completed run:

- `mean_angle_r=mean(angle_j)`; `p95_angle_r=percentile(angle_j,95,method='linear')`.
- `mse_r=sum_j sum_c (yhat[j,c]-unit_PAX[j,c])**2/(3*n_r)`; `rmse_r=sqrt(mse_r)`, using raw predictions.
- Record n_r, pre-manifest exclusions, invalid counts, raw prediction-norm min/median/P95/max, selected LR/update, and each wavelength's results. Any normalized-coordinate RMSE must be separately labeled.

### Macro aggregation: primary

Give recordings equal weight. For each (d,s), across R recordings:

- `macro_mean_angle[d,s]=sum_r mean_angle_r/R`.
- `macro_avg_recording_p95[d,s]=sum_r p95_angle_r/R`.
- `macro_mse[d,s]=sum_r mse_r/R`; `macro_rmse[d,s]=sqrt(macro_mse[d,s])`. The mean of recording RMSEs is a different quantity.

Each current recording has one wavelength, so recording-macro equals wavelength-macro here; do not silently change weights when the dataset changes. Dev selection uses the exact unrounded float64 pair `(macro_mean_angle,macro_avg_recording_p95)`, followed by lower LR/earlier update. P95 breaks exact mean ties only; there is no tolerance band or unregistered mean/P95 trade-off.

Within each seed, average macro statistics equally over D50/D60/D70: `grand_macro_mean_angle[s]=sum_d macro_mean_angle[d,s]/3` and `grand_macro_avg_recording_p95[s]=sum_d macro_avg_recording_p95[d,s]/3`. Grand macro RMSE is `sqrt(sum_d macro_mse[d,s]/3)`. Keep each deployment score visible. Across seeds report arithmetic mean and sample SD (`ddof=1`) of per-seed summaries. With one smoke seed SD is NA, not zero.

### Pooled aggregation: secondary

For each (d,s), concatenate all recording-level errors:

- `pooled_mean_angle=sum_r n_r*mean_angle_r/sum_r n_r`.
- `pooled_p95_angle=percentile(concatenated_angles,95,method='linear')`.
- `pooled_mse=sum_r n_r*mse_r/sum_r n_r`; `pooled_rmse=sqrt(pooled_mse)`.

Also report per-seed pooled metrics across recording/deployment evaluation predictions, preserving `(recording,deployment,j)` keys. Always recompute pooled P95 from errors; an average P95 is not a pooled quantile. Longer recordings have greater pooled weight, so pooled metrics never select LRs/checkpoints. Compute them separately per seed, then report seed mean/sample SD; never concatenate repeated predictions across seeds as independent rows. The evaluation blocks are disjoint per recording, but temporal dependence and expanding fitting prefixes remain limitations. No aggregate is valid if a contributing run fails.

Primary scientific contrasts: Pretrained-H vs Random-H; Pretrained-Q vs Random-Q; each pretrained arm vs Raw. H vs Q is a secondary representation-position comparison. No success claim from a training smoke test. Use paired origins for comparisons; any future block-bootstrap uncertainty procedure must be specified before benchmark evaluation.

## 8. Leakage controls and validation gates

- Assert split membership using target j and confirm each history ends at j-1; no target at or above the 80% boundary is extracted as an experiment label or scored. Storage readers may deserialize a complete MAT variable; that does not permit inspecting, summarizing, caching as labels, or using the excluded rows.
- Fit only on fitting labels. Use dev targets only for checkpoint/LR selection; use evaluation targets only for locked final scoring, not architecture or optimization changes.
- Keep inference interface limited to TXP context and delta. Store labels separately from frozen feature caches; do not hand PAX arrays to Chronos or the head's forward method.
- Future values/masks: no observed future covariates. Verify future-observation perturbation invariance and separate-task batch independence from the approved feasibility stage remain valid.
- Verify frozen parameter counts, no backbone gradients, no backbone optimizer parameters and identical backbone digests before/after extraction and training. Check exact head counts and that only head weights change after an optimizer step.
- Check finite loss/gradients/parameters; record pre-clip norm and clipping frequency. Verify head gradients are nonzero for a nondegenerate minibatch. Training stability does not require monotonic minibatch loss.
- Test normalization and angular metrics on known identical, orthogonal and antipodal vectors (0 deg,90 deg,180 deg), clipping edge cases, invalid predictions and target-index boundaries. Independently recompute metrics from saved predictions.
- Save a prediction invariance check when PAX target arrays are changed or withheld at inference; the same TXP/delta inputs and frozen head must yield identical predictions.
- Preserve original scripts/results; save new code, registration hash, data/source/checkpoint hashes, head checkpoints, update curves, selected hyperparameters, origin manifests, metrics, predictions and validation records in new personal directories. Feature-cache keys include source/checkpoint or random digest, context/normalization, masks/grouping, origin, dtype and H/Q selection.

## 9. Training smoke test, after protocol approval only

**Implementation-only scope:** all five arms, D50 only, seed 42 only, both registered LRs, batch 128, exactly 200 updates/candidate and checkpoints at 100/200: ten short head runs, 2,000 total updates. This cap does not change the full 5,000-update protocol or authorize training now.

Fix 256 fitting and 128 development targets per recording (1,280 fit / 640 dev total). In each region's sorted eligible-target list of length M, select m entries at list indices `floor(k*(M-1)/(m-1))`, k=0,...,m-1. Require M>=m. This deterministic selection includes first/last eligible targets, and inspects no label magnitudes/directions beyond validity checks. Freeze/hash subset and minibatch manifests before training. Apply equal recording-level sampling to the fitting subset. No deployment evaluation labels are extracted/scored.

Reuse identical subsets, initial states and minibatch sequences across arms/LRs. Extract H/Q together from the same backbone. Verify head-only gradients/updates, frozen digests, finite loss, normalization/angular metrics and leakage checks; report runtime/memory. Loss need not decrease monotonically, and subset reuse may overfit.

Exercise the exact dev angular-mean/P95 selector on the saved candidates solely as a software check. Save its output as `diagnostic_selector_output`, verify deterministic logic, and label scores as development implementation diagnostics. No scientific ranking, predictive-performance claim, representation success/failure conclusion or scientific model-selection claim is permitted. Do not choose a scientific winning LR/head, promote a smoke checkpoint, tune the protocol from scores or carry smoke-selected settings into the final benchmark. Any later full candidate must restart from its prescribed seed/initial state with full manifests/budget. Smoke pass/fail means only that every implementation validation gate passes.

Save under a fresh `33_training_smoke/` directory, separate from `33_chronos2_feasibility/` and future final benchmark outputs. Record feature extraction, head-training and validation times separately; peak CPU RSS and GPU allocated/reserved memory if applicable; actual cache bytes; loss curves; parameter/gradient checks; normalized predictions and independently verified angular metrics. Reuse the existing isolated CPU environment initially. Stop and report any numerical, leakage, indexing, checksum or parameter-update failure without changing the protocol. Obtain review after the smoke test before any larger run.

## 10. Fair comparisons and cross-wavelength scope

The five arms share exactly the same eligible samples, input history/horizon, signed delta, splits, train/dev budgets, checkpoint-selection rule and metrics. Random-H/Q isolate the benefit of pretraining under the same frozen architecture; Raw tests whether the extra representation machinery helps beyond a similar-sized head.

Existing Cross-Wavelength Transformer, Advanced Mapping and frozen-Moirai numbers are comparable quantitatively only on matching recording versions, target origins, prefix access, horizon, normalization, model-selection budgets and metric aggregation. Use separately approved matched reruns or score already available predictions on an exact common-origin intersection. A matching intersection alone does not resolve training/access differences. Never copy a headline score into a ranked table without identifying protocol differences.

Advanced Mapping uses offline PAX calibration prefixes and mapping/drift forecasting, with no new PAX in a deployment block; its approximately 9.79 degrees figure has a specific sparse-origin evaluation protocol. Experiments 31/32 use rolling PAX calibration and therefore have different inference information access. Frozen-head Experiment 33 has offline supervised PAX fitting/dev targets but no PAX input or online calibration. Frozen-Moirai studies may differ in masks, histories, pooling and target access. Label such results as contextual when a matched comparison is unavailable.

The primary pooled-wavelength study measures future-time generalization at wavelengths seen during training. It does **not** establish unseen-wavelength generalization. A subsequent leave-one-wavelength-out extension would train/select on the other wavelengths only and score the held-out wavelength under identical chronological boundaries, with delta retained and no held-out PAX used for tuning. That extension, additional budgets and extrapolation claims require separate approval; it is not part of the training smoke test. Wavelength and acquisition session may be confounded in the available data.

## 11. Limitations and approval checklist

- The historical data/holdout has already been examined in earlier project work. This is not a pristine confirmatory holdout; the unused 80-100% region is not claimed to be historically unseen.
- Prefixes expand across deployments, histories overlap and recordings are temporally autocorrelated. Three seeds do not eliminate those dependencies or establish statistical significance.
- Q is a 16-row patch state; native normalization may discard some absolute Stokes information. No loc/scale side channel or physical-feature ablation is added to the five primary arms.
- Random representations still contain architecture/normalization inductive biases. They are a pretraining control, not an information-free control.
- Similar trainable parameter counts do not equalize extraction cost, optimization difficulty or backbone compute. Record those costs separately.
- The feasibility test covers CPU float32 and short contexts; usefulness, head optimization stability and wavelength transfer remain untested.

## 12. Fixed experimental decisions, pending final approval

1. Five arms: Raw, Random-H, Random-Q, Pretrained-H, Pretrained-Q. All backbone parameters are frozen; only external heads train.
2. Unit 64-row TXP history plus signed Delta_lambda/14 nm; unit PAX[j] is supervision only. No PAX inputs, online calibration or extra features.
3. Shared channel `768->32 GELU`, concatenation plus delta, `97->64 GELU->3`: 31,075 parameters. Raw `193->128 GELU->48 GELU->3`: 31,171. Biased linear layers/native initialization; no output activation, dropout or extra layers.
4. Full native randomly initialized Chronos-2, no pretrained weights, one frozen realization per base seed shared across H/Q, deployments and LRs. Isolated offsets: +100000 backbone, +200000 representation head, +300000 Raw head, +400000+10000*d sampler. Paired head states and minibatches across arms/LRs.
5. Integer target boundaries C=q*N//100, A=4*C//5, E=(q+10)*N//100. Fit [64,A), dev [max(64,A),C), eval [max(64,C),E); history ends j-1 and all targets are strictly below 80%.
6. Equal recording-level fitting sampling, then uniform eligible target within recording. All eligible dev/evaluation targets in the full benchmark; deterministic reduced subsets only for smoke.
7. Coordinate MSE on raw predictions; exact AdamW defaults in Section 6, LR 1e-3/3e-3, batch 128, clipping 1, 5,000 updates/candidate, checkpoints every 100, seeds 42/123/2026. No early stopping, dev refit or ensembles.
8. Selection: dev recording-macro mean angle, then average recording P95 on exact ties, then lower LR and earlier update. No deployment-label tuning; MSE is not the selection metric.
9. Common data exclusions; invalid predictions cause a stage stop and affected NA aggregates across every arm. No dropping, penalties, substitutions or automatic recovery.
10. Primary equal-recording/equal-deployment macro; secondary row-weighted pooled metrics with pooled P95 recomputed from errors. Average recording P95 is explicitly separate. Summarize seeds with mean/sample SD, never pooled pseudo-independent rows.
11. Smoke: D50/42/200 updates per LR, 256 fitting and 128 dev targets per recording, no deployment scoring. Implementation pass/fail only; no scientific ranking, predictive claim, scientific selection or checkpoint/settings promotion.
12. Preserve historical results, save provenance and separate outputs, disclose previously examined data, dependence, patch-level Q and incompatible comparison protocols. Unseen-wavelength extensions require separate approval.

All implementation conventions are now specified by Draft v3 for final review. Nothing in this draft authorizes execution before Ruoling's approval.

**Current action boundary:** document creation and verification only. Do not train, regenerate results, stage, commit or push until the next applicable authorization. Existing experiment results and other contributors' files must remain unchanged.
