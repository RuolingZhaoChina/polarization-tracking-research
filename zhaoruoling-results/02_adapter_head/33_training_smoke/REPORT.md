# Experiment 33 registered training smoke: PASS

Owner: Ruoling Zhao. Protocol v3 SHA-256: `81af262d72fbb17f465e3d03af15cd7ce85c3cc96689c7da1da2cf2b828bfbf3`. Execution was explicitly authorized in the conversation; the protocol file was not edited.

## Scope and implementation result

- D50 only, base seed 42; Raw, Random-H, Random-Q, Pretrained-H, Pretrained-Q; learning rates 0.001 and 0.003; exactly 200 updates per candidate, batch 128.
- Ten candidates / 2,000 updates, all completed. 197 named checks plus per-update finite-value, nonzero-gradient and clipping assertions passed.
- Exactly 1,280 fitting and 640 development targets from five recordings, with registered deterministic 256/128-per-recording subsets and equal recording-level minibatch sampling. Saved sequences and initial states are paired across candidates.
- No deployment evaluation labels extracted or scored; no inference PAX input, online calibration, benchmark, additional seed, or additional deployment.
- Exact trainable parameter counts: 31,171 Raw; 31,075 each representation head. The channel projection is shared, with the registered GELU/linear architecture. Coordinate MSE uses raw outputs and unit PAX targets.
- Random backbone reproduced from the native constructor/seed 100042, with no pretrained weights. Paired random H/Q share that realization. Pretrained checkpoint/source/parameter hashes match the pinned values. Both frozen backbone digests remain unchanged after extraction and all training; no backbone parameter gradients.
- Every head received finite nonzero gradients on every update, and each head parameter tensor changed at the first optimizer step. All 20 saved head/optimizer checkpoints reproduce their saved development predictions exactly after reload.
- All losses and parameters remained finite; zero invalid predictions. Across the 2,000 updates, 8 gradients required registered clipping; maximum pre-clip norm was 1.348287. All post-clip norms met the threshold. First-to-final minibatch coordinate loss decreased in all ten candidates; minibatch curves need not be monotonic and do not establish predictive performance.

## Leakage, metric and selection validation

TXP-only inference APIs have no PAX argument; withholding/changing an independent target store leaves predictions identical. Only TXP and signed wavelength delta/14 enter the head. The MAT storage reader deserialized complete requested variables, then sliced PAX to [0,C) before numerical processing; only D50 fitting/development targets were extracted. Dataset hashes, prefix boundaries, common exclusions, selected target indices and label-access records are saved.

Historical H/Q shapes, token positions, future-value invariance, separate-task/reordering independence and native forecast reconstruction passed for both random and pretrained backbones. Input normalization is per-vector, with native Chronos instance normalization restricted to each context. No future observations or PAX values enter these representations.

Known-angle (0/90/180-degree), clipping, zero/threshold/nonfinite prediction tests passed. Invalid handling is common to all arms and stops a real stage; no rows are silently discarded. Unequal-count synthetic examples distinguish recording-macro from pooled metrics. All 20 real development summaries were independently recomputed using scalar math/sorted interpolation and agreed within 1e-8. Saved normalized vectors passed the unit-norm tolerance.

The development mean-angle/P95/LR/update selector passed deterministic tie-break tests and was exercised only as software validation. Its output is stored as `diagnostic_selector_output`; no candidate, checkpoint or LR is promoted. No scientific ranking, representation success claim or benchmark hyperparameter choice is made from these results. Development diagnostic CSVs/plots are saved without a ranked scientific comparison.

## Runtime and memory

CPU float32, four Torch threads, deterministic algorithms, pinned Python/Torch environment; no GPU.

| Measurement | Result |
|---|---:|
| D50 data preparation | 2.35 s |
| Random initialization/reproduction/hash checks | 8.10 s |
| Random H/Q extraction, 1,920 contexts | 105.97 s |
| Pretrained loading/hash checks | 2.28 s |
| Pretrained H/Q extraction, 1,920 contexts | 99.11 s |
| All 2,000 head updates, including per-update assertions | 14.72 s |
| Dev validation and checkpoint handling | 1.54 s |
| Overall measured process work | 254.16 s (4.24 min) |
| Sampled peak CPU RSS (10 ms interval) | 1250.36 MiB |
| Windows peak process working set | 1263.25 MiB (1.23 GiB) |
| New local inputs/eligible-origin/H+Q cache files | 68,253,949 bytes (65.09 MiB) |

Overall measured process work excludes Python startup/imports and final artifact-manifest hashing. It includes setup/preservation hashing, data preparation, extraction, cache compression, validation and training. Extraction timing covers native embedding calls; cache serialization and supplemental checks account for some additional overall time. Phase timings need not sum to the overall measurement. The memory peak includes simultaneous frozen backbones and random-initialization reproduction. These are smoke-test measurements, not full-benchmark throughput estimates.

## Artifacts, preservation and issues

Results: `results/2026-11-07_v1/`. Saved source, execution instructions, protocol/data/source/checkpoint hashes, initial head states, paired minibatches, per-update CSVs, 20 checkpoints, raw/normalized dev predictions, per-recording/macro/pooled diagnostics, five SVG loss plots, selector diagnostics, environment freeze, validation and preservation records. Local caches are preserved under ignored `.local/2026-11-07_v1/` with hashes/sizes in `cache_manifest.json`; no raw MAT copy or checkpoint download was made.

Post-run review rechecked every saved result/cache checksum, executed-script hash and all 236 pre-existing protected file hashes (including 217 tracked files, feasibility records and protocol). No prior experiment result, protocol or contributor file changed. Git index is empty; nothing staged, committed or pushed.

No runtime implementation failures or protocol deviations occurred. Gradient clipping occurred as configured and was verified; it is not a failure. This test does not establish predictive quality or generalization. Stop here for Ruoling's review; any larger execution needs separate authorization.
