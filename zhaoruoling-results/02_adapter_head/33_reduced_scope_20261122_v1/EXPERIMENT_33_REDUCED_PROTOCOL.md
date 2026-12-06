# Experiment 33-R: reduced-scope amendment, Draft 1

Owner: Ruoling Zhao. Date: 2026-11-22. **PROPOSED; awaiting approval. No execution authorized by this document.**

This is a separate exploratory study proposed after resource-related interruption of Experiment 33. Protocol v3 remains unchanged, SHA-256 `81af262d72fbb17f465e3d03af15cd7ce85c3cc96689c7da1da2cf2b828bfbf3`. Its original 90-candidate benchmark remains incomplete at 33 completed candidates. Reduced-study candidates must never increment that completion count or be presented as completion of v3. No original worker is to resume automatically.

## 1. Audit of existing work

| Arm | D50 | D60 | D70 | Completed |
|---|---|---|---|---:|
| Raw | Seeds 42,123,2026; both LRs | Seeds 42,123,2026; both LRs | Seeds 42,123,2026; both LRs | 18 |
| Pretrained-H | Seeds 42,123,2026; both LRs | Seeds 42,123,2026; both LRs | Seed42 both LRs; seed123 LR0.001 only | 15 |
| Pretrained-Q | None | None | None | 0 |
| Random-H | None | None | None | 0 |
| Random-Q | None | None | None | 0 |

All 33 completed candidates have 5,000 logged updates and finite-update/frozen-backbone flags. The authoritative completed registry and all existing 16 selections are catalogued in the adjacent CSVs. Sixty-five receipt-based hashes pass: 33 logs, 16 selected checkpoints and 16 selected development predictions. This is not a fresh hash audit of every historical artifact. Forty reusable prefix checkpoints are present and newly hashed; those new hashes are not independently matched to their original receipts yet. All 40 corresponding prefix development-prediction files are present; validate their provenance before reuse.

The saved Pretrained-H D70 seed123 LR0.003 checkpoint at update4000 remains protected and incomplete. Its in-flight updates4001–4003 do not constitute a later complete checkpoint. Seed2026 D70 Pretrained-H is absent. Nothing in this amendment authorizes completing that original trajectory.

Existing original-budget selections form seven fully matched Raw/Pretrained-H groups: all three seeds at D50 and D60, and seed42 at D70. D70 seed123 permits a fixed-LR0.001 comparison, but its incomplete two-LR search cannot be called a completed selected model. Raw D70 seed2026 has no completed Pretrained-H counterpart.

These groups support a descriptive Raw-versus-Pretrained-H comparison under matched access and budget after selected-checkpoint integrity and identical evaluation origins are validated. Existing scores are development/model-selection evidence, not final deployment performance. No final evaluation products were found in the authoritative execution directory. No random-control or Q finding is supported by the full-benchmark registry. The earlier ten 200-update smoke runs remain implementation-only and cannot supply missing scientific controls.

## 2. Recommended primary study: five arms under a matched smaller budget

Research question: under a fixed low-resource training budget, do frozen pretrained H/Q representations improve next-row PAX prediction relative to raw TXP and paired randomly initialized frozen Chronos-2?

Choose **D50 and seed42** prospectively for the amendment, because they are the first registered deployment/seed and have complete reusable controls, not because of scores. This is one deployment and one random-backbone realization; it cannot establish seed robustness or deployment/wavelength transfer.

| Arm | Work reused | New head work |
|---|---|---:|
| Raw | Existing checkpoints/predictions at updates100,200,...,1000 for both LRs | 0 |
| Pretrained-H | Same prefix checkpoint/prediction reuse | 0 |
| Pretrained-Q | Existing validated Q features from the shared Pretrained H/Q cache | 2 candidates x1000 updates |
| Random-H | One new seed100042 frozen backbone extraction, shared with Random-Q | 2 candidates x1000 updates |
| Random-Q | Same random realization and extraction as Random-H | 2 candidates x1000 updates |

Thus the minimum missing arm controls are three arms x two LRs = **six new candidates, 6,000 optimizer updates**. A v3-budget D50/seed42 comparison would also require six candidates, but 30,000 new updates and approximately730,473 random contexts; this is not the recommended plan. Extending the reduced primary to all three seeds would require 18 new candidates and three random realizations; defer that until resource feasibility and the first study are reviewed. Do not choose an expansion based only on favorable scores.

Each new candidate starts from its original prescribed initial head state and a fresh AdamW optimizer. Do not warm-start Q or Random heads from trained H. Use the first1,000 rows of the existing D50/seed42 minibatch manifest, unchanged. Reuse Raw/H checkpoints trained on precisely those update prefixes, never their selected5,000-budget heads in the low-budget primary table.

## 3. Data, selection and unchanged scientific conventions

Keep the original recording versions, unit normalization, 64-row history, next-row PAX target, signed delta/14, D50 chronological boundaries, exclusions, frozen backbone source/checkpoint, head architectures, initialization and seed pairing. Keep coordinate MSE, AdamW settings, batch128, learning rates0.001/0.003, clipping, float32 and deterministic computation. No PAX inference inputs, online calibration, future context or internal adapters.

Explicit amendment differences: one deployment/seed; exactly1,000 updates per LR; reduced deterministic development/evaluation density. Fitting origins are not redefined or resampled: use the original frozen first1,000 minibatches, which contain113,516 distinct fitting contexts.

For each of the five recordings, take1,000 development targets and1,000 evaluation targets from their existing sorted eligible lists using index `floor(k*(M-1)/999)`, k=0,...,999. Require M>=1000. This gives5,000 dev and5,000 evaluation targets, chosen without target values or model scores. The union with sampled fitting contexts contains123,516 contexts. Future new amendment manifests must reference original IDs and hashes and be frozen before extraction/training/scoring; do not regenerate or edit any of the73 v3 manifests. Save derived manifests under a new amendment run only. Report sampling density and temporal dependence.

At updates100,200,...,1000, score identical amendment dev origins for all five arms. Reuse exact rows of stored Raw/H raw dev predictions after origin/provenance validation. Select jointly over both LRs and ten checkpoints by the original unrounded recording-macro mean angle, then average recording P95, lower LR, earlier update. Recompute selection for the amendment subset and budget; original5,000-budget selections are not primary selections. Do not fit on development labels or refit a selected head.

Lock all five selections and this scope before evaluating any amendment deployment labels. Use identical5,000 evaluation origins. Report per-recording mean/P95, equal-recording macro mean and mean recording P95, and row-pooled mean/P95 recomputed from individual angular errors. There is no three-deployment macro for this study. Apply v3 invalid prediction handling: stop the affected stage and report NA; do not silently drop, replace or penalize invalid outputs.

Primary contrasts are Pretrained-H minus Random-H and Pretrained-Q minus Random-Q; pretrained arms versus Raw are additional controls; H versus Q is secondary. Provide paired descriptive differences on common origins, with no row-iid significance tests or seed SD from one seed. A later uncertainty method requires prespecification. This amendment is post hoc relative to previously examined project data; it is exploratory, not a pristine confirmatory holdout.

## 4. Reuse of all33 original candidates

Keep every original log, checkpoint, prediction and selection unchanged and catalogue all33. A separate historical full-budget Raw/H appendix can report existing training/development diagnostics for all33 and, if separately approved, deployment scoring of the seven matched selected groups. Distinguish unmatched/incomplete groups and do not choose the best seed or deployment from scores. No new head training is needed for that appendix. Never combine its5,000-update models or full-origin metrics with the1,000-update primary as if budgets and densities matched. Preserve all16 original selections; amendment selections go into a new directory.

Do not rank against Advanced Mapping, Cross-Wavelength Transformer, frozen-Moirai or rolling-calibration Experiments31/32 without matched training access, origins and selection budgets. Such results remain contextual.

## 5. Low-memory execution plan, pending validation and approval

Keep the existing25GB local Pretrained cache and Baidu archive untouched. Reuse both H/Q without loading Chronos for pretrained head training. Do not make cloud sync, browser automation or remote verification a local training dependency.

Use separate sequential processes for random extraction, each head candidate and final scoring. Extract H/Q together for the123,516 required amendment contexts using the registered frozen random realization in CPU float32. Do not copy the full pretrained cache or retain a model/backbone in a head-training process. Random feature payload is2,276,646,912 bytes (2.28GB decimal), plus headers/index. Share it across H/Q and both LRs.

Propose a reader cap of four ordinary shards (~288MiB mapped payload), close maps explicitly when released, and preserve requested row order exactly. No feature transformation, reordering of training minibatches, dtype reduction, change to normalization or loss is allowed. Process dev/eval outputs in bounded chunks using original computation batch sizes where parity requires them; the reduced origin count does not authorize a hidden inference algorithm change. Existing reader retains all touched mmap objects until close; a bounded reader requires implementation validation before execution.

Validation must prove byte-identical fetched features, exact origin ordering, H/Q selection, unchanged frozen digests and exact head/optimizer/RNG/minibatch continuation on an isolated copy. Check existing-prefix checkpoint provenance and native prediction parity before reuse. Save all new outputs/checkpoints under an amendment run; reject collisions. No science run is authorized by drafting this plan.

Proposed resource gates: at least4GiB available RAM before a head process,5GiB before extraction; at least6GiB commit headroom; LOCAL_ARTIFACT/D: each >=10GB free including projected writes. Target peak process RSS <=2.5GiB for heads and <=3GiB extraction, measured in validation, not assumed. Cooperative pause on sustained available RAM<1GiB, immediate pause request below0.5GiB, or RSS/storage/integrity failure. Keep the independent safety monitor bounded and separate; checkpoint complete head, optimizer, RNG and exact next minibatch before safe exit. Do not kill other applications. Resource limits are new implementation targets awaiting review, not altered v3 measurements.

## 6. Estimates and decision gates

| Additional phase | Planning estimate | Peak RSS planning target | Evidence/limitation |
|---|---|---|---|
| Random H/Q extraction, once | 1–3 hours including I/O/setup | 1.3–3GiB |123,516 contexts; measured full pretrained rate projects0.63h, random smoke rate1.89h, before overhead; random full-scale rate is unmeasured |
| Pretrained-Q LR0.001,1000 updates |3–10min |1–2.5GiB |Historical D50 H candidates887–2708s/5000 updates imply3–9min by linear scaling; new bounded reader and reduced dev cost unbenchmarked |
| Pretrained-Q LR0.003,1000 updates |3–10min |1–2.5GiB |Same extrapolation, not a measured Q run |
| Random-H LR0.001,1000 updates |3–10min |1–2.5GiB |Same head shape; feature distribution/cache behavior may differ |
| Random-H LR0.003,1000 updates |3–10min |1–2.5GiB |Same limitation |
| Random-Q LR0.001,1000 updates |3–10min |1–2.5GiB |Same limitation |
| Random-Q LR0.003,1000 updates |3–10min |1–2.5GiB |Same limitation |
| Reuse/selection, five selected-head evaluations and validation |10–40min |<=2.5GiB |Planning allowance only; no deployment scoring executed during this audit |
| Optional historical matched-group evaluation appendix |10–40min |<=2.5GiB |No training; separate budget/density and approval |

Allow roughly2–5 hours for the primary study including validation/overhead, not a guaranteed ETA. Random extraction is likely the dominant new cost. The existing head-worker peak was5.29GiB, with ~1.92GiB private commitment at the memory-pressure audit; mmap residency and system pressure matter. The1.23GiB smoke peak demonstrates small-subset feasibility, not a proven full-study bound. If bounded-reader validation cannot meet targets, stop and revise estimates rather than reducing scientific scope silently.

The lowest-computation fallback is a zero-additional-training Raw-versus-Pretrained-H historical report. It cannot answer whether pretraining beats random frozen representations. Report a failure to afford missing controls as a limitation, not evidence that representations work or fail.

## 7. Approval boundary and preservation

Only this draft, audit tables and provenance records were created. No extraction, training, model scoring, new scientific results, artifact deletion, staging, commit or push is authorized. Existing workers remain stopped. All73 v3 manifests, original protocol, completed results, the partial4000 checkpoint and all local/cloud originals are retained. A preservation check rehashes protected protocol/manifests after drafting. Await Ruoling's approval of this amended scope before implementation or execution.
