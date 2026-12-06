# Experiment 33 full benchmark execution

The user explicitly authorized all 90 Protocol-v3 candidates after storage readiness passed. The protocol and all 73 frozen manifests are unchanged. The original preparation report/status remain historical; live execution has its own directory.

- Live progress: `runs/2026-11-07_v1/execution/progress.json`.
- Launcher/process identity and durable console logs: `runs/2026-11-07_v1/launcher/`.
- Pre-execution runner validation: `runs/2026-11-07_v1/runner_validation.json` (70 checks, no optimizer steps).
- Full-run validation records, selected checkpoint index and any failure: `execution/validation_checks.json`, `selected_checkpoints.json`, `FAILURE.json`.
- Final scientific report/CSVs are produced only after all 90 candidates, 45 locked selections and 45 deployment evaluations pass. Implementation checks and predictive comparisons are reported separately.

## Execution rules

Five arms, three deployments, three seeds, two LRs, exactly 5,000 updates/candidate unless a failure stops execution. Checkpoint/development scoring every 100 updates; no evaluation labels before all selections lock. Seeded initial heads/minibatches are paired as specified. Frozen Chronos-2 extraction occurs without PAX inputs; backbones are unloaded during head training. All development/evaluation origins remain eligible, without subsampling or precision changes. Raw control runs first; pretrained features are shared across seeds, and each random backbone is shared across H/Q for its seed.

The existing CPU float32/four-thread environment is used. Feature extraction alone is expected to take several days based on the approved smoke measurements; this is not a measured completion deadline. OneDrive synchronization/readback adds time. The worker temporarily inhibits system sleep while active, leaves display sleep unchanged, and clears the request on normal exit/failure.

Large immutable artifacts use the approved OneDrive root under category/run-ID folders. Features use float32 4,096-context shards (about 75.5 MB each), below the approved 2 GB limit. Scratch remains bounded on D:. All archive reads/writes use guarded admission, including the 10 GB local free-space reserve on both affected drives, 60 GB local artifact residency and 8 GB scratch limits. No raw dataset is moved.

After a feature family is no longer needed for fitting/development, close its memory maps. Each owned immutable shard must match its local SHA, reach authenticated OneDrive per-file in-sync/validated-byte state, release to zero local data, and reproduce SHA-256 on provider rehydration. Only then is a provider-readback receipt issued and the usual receipt-gated final online-only release performed. This does not claim an independent browser download for every production shard; that independent channel check was performed by the approved five-file canary. Receipts preserve the exact production verification method and metadata. Cloud files are never deleted to reclaim space. Storage failures stop execution rather than silently thinning origins or weakening guards.

All 50 checkpoints and all dev raw predictions per candidate are preserved. Unit vectors/angles are exactly reconstructible from raw predictions and registered supervision; final deployment unit vectors/angles are also saved. Final aggregation uses recording/deployment macro weighting and separately labeled pooled metrics. Scientific contrasts are pretrained H vs Random-H, pretrained Q vs Random-Q, and both pretrained arms vs Raw, with paired seed differences and no unsupported significance/generalization claims.

## Read progress

From the repository root:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$python = 'zhaoruoling-results/02_adapter_head/33_chronos2_feasibility/.venv/Scripts/python.exe'
& $python -B zhaoruoling-results/02_adapter_head/33_full_benchmark/monitor.py
```

Do not launch a second worker. The execution directory and immutable artifact writes refuse overwrites. On integrity/storage/leakage/numerical failure, the worker records FAILURE.json and stops without automatic retry, preserving current logs/checkpoints for review. Recovery requires review of that exact failure and checkpoint state; no restart is assumed. Nothing is staged, committed or pushed by the runner.
