# Cloud-first storage validation — NOT READY FOR TRAINING

Read REPORT.md and validation/FINAL_VALIDATION.json. This directory contains a storage prototype and tests, not a training launcher. The previous local-first gate applies to a different retention architecture and does not approve this cloud-first replacement.

Use the existing pinned Python environment from the canonical repository root:

```powershell
$py = '.\zhaoruoling-results\02_adapter_head\33_chronos2_feasibility\.venv\Scripts\python.exe'
$cf = '.\zhaoruoling-results\02_adapter_head\33_cloudfirst'
```

Config defaults are isolated validation roots. EX33_CF_D_ROOT and EX33_CF_C_ROOT choose D/C managed roots; EX33_CF_REPLICA_ROOT chooses the replica namespace. Do not point these at historical artifact directories. Config uses D 30 GB, C 8 GB, a 2 GB C verification reserve and 10 GB free on both drives. cache.py refuses unverified eviction, tracks reader leases and checkpoints, and uses durable admission/space reservations.

The test scripts intentionally create fixed exclusive evidence files and new namespaces. Do not rerun them over existing evidence. A new test attempt requires a reviewed new namespace. No script launches the benchmark. The OneDrive web download acquisition records contain no tokens or cookies.

transfer.py implements resumable session state with Windows DPAPI encryption. Its actual-size fault tests used simulated server responses. Graph authentication is not configured and was explicitly deferred by the user; do not use the unrelated Northwestern model endpoint for OneDrive. No secrets should be pasted or written to source files. Graph upload-session URLs are stored only encrypted outside Git.

Independent cloud verification uses full downloads, never dehydration/rehydration as proof. Only the synthetic D cache shard was successfully evicted and restored after independent verification. The C replica release methods did not reclaim space and must not be enabled as a reliable production mechanism until the provider issue is fixed and retested.

All 508 historical artifacts and 73 manifests are protected outside this cache. The protected update-3900 checkpoint remains local. The historical checkpoint contains no global RNG snapshot; prior deterministic Raw continuation tests address trajectory recovery, not reconstruction of missing RNG state. No training, stage, commit or push occurred.
