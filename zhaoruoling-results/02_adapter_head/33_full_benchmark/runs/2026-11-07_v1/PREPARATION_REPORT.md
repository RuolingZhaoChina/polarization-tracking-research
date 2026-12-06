# Experiment 33 full benchmark: stopped at storage preflight

Owner: Ruoling Zhao. Protocol v3 was approved for full execution in the conversation. Its file remains unchanged; SHA-256 `81af262d72fbb17f465e3d03af15cd7ce85c3cc96689c7da1da2cf2b828bfbf3`.

## Completed preparation

All five source recordings match registered hashes; no invalid target/context exclusions were found. Final data-origin and deterministic paired-minibatch manifests were frozen before any head training. They cover all five arms, D50/D60/D70, seeds 42/123/2026, LRs 0.001/0.003, batch 128 and 5,000 updates/candidate. No subsampling, different training budget, seed change or protocol revision was introduced.

| Deployment | Eligible fitting targets | Development targets | Evaluation targets |
|---|---:|---:|---:|
| D50 | 679,680 | 170,000 | 170,000 |
| D60 | 815,680 | 204,000 | 170,000 |
| D70 | 951,680 | 238,000 | 170,000 |

Counts combine the five recordings within each deployment, before seed/arm repetitions. Expanding fitting prefixes overlap across deployments. Full per-recording target arrays, exclusions, global IDs, recording order and all nine 5,000-by-128 paired minibatch sequences are saved under `manifests/`, with SHA-256 values in `manifest_lock.json`. Every manifest and prepared derived-data checksum was independently rechecked. PAX target validity/normalization and region-specific supervision files were prepared for the authorized full benchmark; no target was used to train/select a model or compute predictive metrics. TXP-only inputs and label files are separate under the ignored local directory.

Cache-origin sets retain all dev/evaluation origins and every actual fitting draw in the frozen samplers. Fitting eligibility itself is complete; this storage optimization does not cap the sampling population. Projected exact frozen cache row counts: {"Pretrained": 1358212, "Random_42": 1276700, "Random_123": 1276411, "Random_2026": 1276081}.

## Preflight failure and stop

The conservative storage projection for the proposed float32 cache/raw-prediction implementation is:

| Component | Bytes | Decimal GB |
|---|---:|---:|
| H/Q features, pretrained and three random backbones | 95,614,230,528 | 95.61 |
| All development-checkpoint raw predictions | 11,016,000,000 | 11.02 |
| 4,500 head/optimizer checkpoint allowance | 1,863,234,000 | 1.86 |
| Other outputs/working allowance | 2,000,000,000 | 2.00 |
| Projected additional storage | 110,493,464,528 | 110.49 |
| Free storage measured after preparation | 111,054,843,904 | 111.05 |
| Projected remaining headroom | 561,379,376 | 0.56 |

The preflight requires 3 GB remaining headroom and raised `Insufficient conservative disk headroom; no training started`. This is an implementation resource guard, not a registered scientific success/failure criterion. At least 2.44 GB additional free space is needed for this projection to clear that guard. Estimates are not measured final output sizes. No feature caches or benchmark checkpoints have been allocated yet.

As required, execution stopped rather than changing origins, precision, checkpoint frequency, budgets, selection rules or retention. No benchmark head/backbone extraction run began; 0/90 candidates and 0 optimizer updates completed. There are no predictive findings, comparisons or benchmark metrics to report. The successful earlier smoke test remains implementation evidence only.

A continuation needs a reviewed storage resolution, such as sufficient space on this drive or an approved artifact location. Lossless cache/prediction compression is another implementation option, but has not been implemented or assumed to fit; it must preserve exact float32 values, all requested artifacts and every protocol rule. No files were deleted or moved to clear space, and no automatic retry is scheduled.

## Preservation

All 328 previously protected file hashes, including 217 tracked files, feasibility records, training-smoke artifacts and the protocol, remain unchanged. Only this new `33_full_benchmark/` directory was created. Origin manifests remain frozen, derived caches/labels are ignored locally, and nothing was staged, committed or pushed.

Preparation took 74.21 seconds, excluding final review. CPU extraction was projected to take several days from the earlier smoke throughput, but full-benchmark runtime/memory have not been measured because the preflight stopped execution.
