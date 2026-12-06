# Experiment 34 ? diagnostic brief

Ruoling Zhao, 2026-11-23. Saved-artifact numerical audit only.

**Conclusion:** the 27.03?30.45? Raw/Pretrained-H gap is present in the saved selected-development vectors. None of the tested evaluation mechanisms explains it. Evidence favors underperformance of the executed H/head pipeline on these development data, while its causal mechanism remains unresolved.

| Potential explanation | Verdict |
|---|---|
| Wrong angular units/formula or aggregation | Not supported: selected mean/P95 reproduced within 1.07e-14?; 0/90/180? references pass. |
| Missing prediction normalization | Not supported: no invalid vectors; positive scaling leaves angle unchanged. Target renormalization changes individual angles by at most 0.00617?. |
| One-row or patch-size temporal misalignment | Not supported as the gap explanation: ?1/2/16/64/128 label shifts improve H group means by at most 0.0769?; subset/history bookkeeping passes. Raw acquisition-time alignment is not independently proven. |
| Output-axis swap | Not supported for simple permutations: original S1/S2/S3 order wins in all 14 selected arm/groups. |
| Wrong subsets, duplicate IDs or fit/dev leakage | Manifest tests pass: ordered unique target IDs, integer boundaries, fitting membership and identical overlap labels. Original MAT ingestion is not rerun. |
| Incorrect LR/checkpoint selection | Not supported: all 14 selections reconstructed from 1,400 saved scores, both LRs and 50 checkpoints each. |
| Wrong selected checkpoint/optimizer | Metadata passes: candidate identity, update, parameter counts, sampler hash and AdamW state agree. No fresh forward-parity test is permitted. |
| Wrong historical representation values | Partially verified only: token/slot code, metadata, full dev-ID lookup and synthetic indexing checks pass. Full cached-value/native encoder parity is not tested. |
| Optimization or representation-information limitations | Unresolved. No random-backbone/Q controls or interventions are available. |

H last-100-update training coordinate MSE is 0.1469?0.1909 versus Raw 0.0182?0.0219 across matched full candidates (both LRs). The discrepancy is therefore present before converting errors to angles. H median output norm is smaller (median of recording/group medians: 0.639 versus 0.989), but that scale difference alone cannot change normalized angular error. These observations describe the executed fit; they do not prove pretraining caused the deficit.

Five PNG/SVG figures, CSV diagnostics, source traces and hashes accompany REPORT.md. The audit used about 89 seconds and 111 MiB peak process RAM. All 1,585 consumed input files were rehashed unchanged, including original Protocol v3, 73 manifests and previous reports. No training, extraction, feature-cache reads, model forward passes, new scientific predictions, cloud transfers or deletion occurred.

A first audit attempt encountered 39 score files preserved on historical D: paths rather than beside the resumed C: log. That failed attempt was preserved; the final audit explicitly resolves those paths and validates duplicate hashes and score identities. No missing score was regenerated.

All conclusions remain selected-development diagnostics, not deployment-test or random-control evidence. The original benchmark remains permanently stopped at 33/90 completed candidates.
