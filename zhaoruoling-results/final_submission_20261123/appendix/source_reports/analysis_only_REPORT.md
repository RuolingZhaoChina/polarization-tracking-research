# Analysis-only research report: calibration freshness and frozen representations

Ruoling Zhao (赵若伶), 2026-11-22. Exploratory retrospective analysis of saved artifacts only.

## Findings

More frequent rolling calibration is associated with lower error in all five recorded sessions. Frozen Pretrained-H does not improve on Raw in any of the seven matched selected-development comparisons. These findings belong to different information-access protocols and must not be combined into a ranked cross-method table.

The original Protocol-v3 90-candidate Experiment 33 was permanently stopped after **33 completed candidates** because laptop memory, runtime and storage/backup overhead made continued execution impractical. All 18 Raw and 15 Pretrained-H candidates reached 5,000 updates. The partial Pretrained-H D70 seed123 LR0.003 checkpoint at update 4000 remains incomplete and protected. There are no completed scientific Random-H, Random-Q or Pretrained-Q candidates. The proposed reduced-scope training amendment was **not executed** and has been superseded by the user's permanent analysis-only decision. Earlier smoke tests remain implementation evidence only.

## Evidence and protocol separation

| Cohort | Saved data analyzed | PAX access | What the metrics represent |
|---|---|---|---|
| Corrected 31 |509,995 predictions, stride 250;5,440 diagnostic windows |Rolling historical PAX through origin t; window 250, 249 shifted pairs, Ridge alpha 0.01 |Dense saved errors from target indices strictly below 80% |
| Corrected 32 |2,039,980 predictions across strides50/125/250/500 |Same rolling PAX-assisted fitting; different schedules and label reuse |Matched-origin refresh-cadence descriptions |
|33 |33 completion records,16 existing selections; seven complete Raw/H pairs |Offline fit labels, dev labels for selection; no PAX input or online calibration |Selected **development** predictions, not held-out deployment evaluation |

Experiments 31/32 fit TXP[u] to PAX[u+1] and use origins floor(0.5N) through floor(0.8N)-2. In the 50–60% block the first target at exactly 50% is absent; it is present in the original 33 deployment definition. Our rolling temporal blocks describe these saved target ranges, not new offline deployments. Experiment 33 D50/D60/D70 development intervals are approximately 40–50%,48–60%,56–70%, respectively, and overlap. Deployments and seeds are not independent replications. One recording per wavelength confounds wavelength and acquisition session.

The corrected boundary/diagnostic restrictions preserve retained prediction values; historical accesses to the final 20% cannot be undone. The project has no pristine historically unseen holdout claim. Uncorrected historical 31/32 files are inventoried as provenance and excluded from numerical synthesis. No MAT files, feature shards or evaluation labels were loaded. Checkpoint files were hash-checked only; no checkpoint was deserialized and no model was instantiated. Saved Experiment 33 development predictions and already-stored development targets alone were used for metric recomputation.

## 1. Calibration frequency and error

| Stride (rows) | Pooled mean (deg) | Pooled P95 (deg) | Recording-macro mean (deg) |
| --- | --- | --- | --- |
| 50 | 1.3217 | 3.3678 | 1.5761 |
| 125 | 1.5937 | 4.4106 | 1.8897 |
| 250 | 1.9716 | 5.8802 | 2.2807 |
| 500 | 2.5422 | 8.0544 | 2.8832 |

There are 509,995 matched rows per stride. Stride 50 versus 250 is associated with a **32.96% lower pooled mean** and **42.73% lower pooled P95**. Both mean and P95 increase monotonically across the four schedules in every recording. Recording-macro means weight each session equally; pooled means weight rows and favor the four long recordings. Pooled P95 is computed from all errors, never averaged from recording P95 values. Tables retain both definitions separately.

This is not a causal effect of calibration age alone. Refresh changes refitting frequency, overlap and label reuse, and can change the amount of distinct PAX information consumed. It is not an equal-PAX-budget comparison or evidence of an optimal practical cadence. Physical row timing is unverified; do not convert rows to seconds.

![Refresh cadence](figures/01_refresh_pooled.png)

![Recording-specific cadence](figures/02_refresh_by_recording.png)

## 2. Failure patterns, age and temporal variation

At stride 250, Pearson error/age correlation ranges **0.197–0.255**. Error/Gram-condition correlation ranges **-0.114–0.007**; coverage correlations are also small. These row-level associations are descriptive and autocorrelated, not independent-sample significance evidence. Gram condition refers to X.T@X, not the learned mapping matrix. The log-condition association in the CSV is an explicitly post-hoc diagnostic.

The +1 nm / 100k session has the highest stride 250 mean/P95 (4.032/10.215 degrees), despite not having the largest wavelength separation. This argues against describing difficulty as a simple monotonic wavelength-distance law; session length and recording conditions are confounded. Large-error fractions, contiguous >10-degree bursts, longest bursts, and age-bin summaries are saved per recording and schedule. The 10/30/90-degree thresholds are descriptive analysis choices, not registered success criteria. Burst length is measured in rows, not seconds.

| Stride | 50–60% macro mean | 60–70% macro mean | 70–80% macro mean |
| --- | --- | --- | --- |
| 50 | 1.620 | 1.551 | 1.558 |
| 125 | 1.957 | 1.864 | 1.848 |
| 250 | 2.385 | 2.231 | 2.227 |
| 500 | 3.069 | 2.779 | 2.801 |

These are equal-recording macro means within each saved rolling target block. Temporal variation is visible within a fixed refresh schedule; it is not a controlled effect of deployment time, because the underlying trajectory and fitted calibration history vary together. No changepoint model was fit.

![Age diagnostics](figures/03_calibration_diagnostics.png)

![Temporal variation](figures/04_rolling_temporal_blocks.png)

![Large-error frequency](figures/08_rolling_failure_rates.png)

## 3. Seven matched Raw versus Pretrained-H comparisons

Each arm/group was previously selected over two LRs and 50 checkpoints using the original unrounded development recording-macro mean, average recording P95 tie-break, lower LR, then earlier checkpoint. We preserve these choices and recompute saved selected predictions; we do not select again or infer any new predictions. D50/D60 have three matched seeds; D70 has only seed 42. The remaining unmatched selections and all 33 completed candidates remain catalogued and unaltered.

| Group | Raw dev mean | H dev mean | H − Raw | Raw avg recording P95 | H avg recording P95 |
| --- | --- | --- | --- | --- | --- |
| D50/s42 | 13.321 | 42.677 | +29.356 | 29.636 | 98.223 |
| D50/s123 | 13.571 | 44.026 | +30.454 | 28.633 | 105.413 |
| D50/s2026 | 13.375 | 43.198 | +29.822 | 28.884 | 101.790 |
| D60/s42 | 17.570 | 46.080 | +28.511 | 31.669 | 112.489 |
| D60/s123 | 17.371 | 46.917 | +29.547 | 29.193 | 112.716 |
| D60/s2026 | 17.397 | 47.498 | +30.101 | 32.248 | 114.069 |
| D70/s42 | 19.448 | 46.481 | +27.033 | 35.308 | 105.296 |

Pretrained-H has higher selected-development macro mean in **7/7 groups**, by **27.033–30.454 degrees**. Its average-recording P95 is higher by **68.587–83.523 degrees**. Across the 35 recording/group comparisons, H has higher mean error in **35/35**; per-row win fractions and tail rates are supplied separately rather than assuming every row is worse. A mean increase does not imply pointwise dominance.

This is evidence that this particular frozen-H plus output-head pipeline is less effective than Raw on the already-examined development data under the executed settings. It does **not** establish deployment-test generalization, causally attribute the difference to pretraining, or show that Chronos-2 is generally unsuitable. Missing random-backbone controls prevent isolating any benefit or harm of pretraining. Missing Q runs prevent judging prediction-position representations. Native TXP forecasting and this TXP-to-PAX head task are different questions.

![Selected development comparison](figures/05_selected_development_comparison.png)

![Recording-specific gaps](figures/06_recording_matched_gaps.png)

![Saved error distributions](figures/07_saved_error_distributions.png)

## Uncertainty and limitations

Across the three matched seeds, selected-development macro mean ? sample SD was: D50 Raw **13.423 ? 0.132?**, H **43.300 ? 0.680?**; D60 Raw **17.446 ? 0.108?**, H **46.832 ? 0.713?**. D70 has only one matched seed (Raw **19.448?**, H **46.481?**). These are descriptive seed spreads, not confidence intervals.


- Checkpoint and LR selection used the same development labels reported here, so absolute scores are selection-biased. No held-out deployment performance is available for these comparisons; analysis-only restrictions exclude new model inference.
- `33_deployment_seed_descriptives.csv` reports seed mean/sample SD and range for D50/D60; D70 has one seed and no seed SD. These describe algorithmic seed variability on fixed sessions, not confidence intervals over independent sessions. Seven pairs are not seven independent experiments; no pooled p-value, IID row bootstrap or significance claim is reported.
- Paired time-decile summaries and error quantiles describe heterogeneity without pretending that serially correlated rows are independent. No retrospective CI can repair missing controls or outcome-informed historical access.
- The two representation positions, random controls, complete D70 seed coverage and full90-candidate comparison are unfinished. Absence of completed controls is not a negative result for those arms. The200-update smoke diagnostics are not promoted into scientific results.
- Rolling PAX-assisted calibration cannot be ranked against offline frozen-head models or Advanced Mapping's9.79-degree headline because target grids, PAX access, fitting and aggregation differ. Even common target intersections would not equalize information access.
- Existing source/readme status text may predate this stopping decision. `STUDY_SCOPE.md` in this analysis directory records the current permanent stop without altering historical protocol or records.

## Validation and preservation

`VALIDATION.json` records archive hashes,33 completed-log and 16 selected-checkpoint/prediction receipt checks, 73 frozen-manifest hashes, protocol pin, row alignment, strict rolling boundaries, exact Experiment31/32 stride 250 saved-angle parity, independent sampled atan2 checks and regenerated summary/correlation agreement. All consumed input files are hashed before and after analysis. Plotting and analysis use bounded chunks and a 512 MiB process RSS guard; outputs include the measured peak and analysis runtime. No model, training, feature extraction, checkpoint deserialization, cloud transfer, cleanup or Git operation is part of this study.

## Conclusion

The useful finding is a protocol-dependent contrast: frequent **rolling PAX-assisted recalibration** tracks these sessions more accurately, while the executed **offline frozen-H head** has substantially worse selected-development errors than a similarly sized Raw head. The present artifacts provide **no evidence of a pretrained foundation-model advantage**. They support a transparent negative/diagnostic research report and a clear account of the missing controls, without additional training or overstating generalization.

Independent numerical check: the sampled atan2 direction metric differs from Experiment 33's original clipped-dot arccos metric by at most **0.000158?**, consistent with float32 stored target-norm rounding. Reported scores retain the original metric convention; it was not silently replaced. The rolling-calibration sampled atan2 difference is **1.28e-11?**. Analysis elapsed **34.1 s**, peak working set **139.2 MiB**.
