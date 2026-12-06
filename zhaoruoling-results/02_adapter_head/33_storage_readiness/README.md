# Experiment 33 storage readiness

**Retry completed: PASS.** See [FINAL_REPORT.md](FINAL_REPORT.md) and `readiness.json`. The earlier `REPORT.md` records the initial pending state and is retained as history.

The existing authenticated Edge page was accessed through Windows UI Automation. All five canaries were observed in OneDrive web, actually downloaded outside OneDrive, and SHA-256 matched. Native online-only release and rehydration passed again. All owned cloud canaries and seven browser-download test copies, including two retries, were removed; deletion was verified in the web folders. No unrelated files were moved or removed.

The school page displayed 1 TB total and <0.1 GB used. Readiness records a conservative 990 GB remaining lower bound, explicitly not an exact quota API response. Local LOCAL_ARTIFACT/D: reserves passed. All 73 frozen manifest hashes remain intact.

## Implemented storage interface

`../33_full_benchmark/storage_config.json` uses relative paths, registered Northwestern sync-root discovery, EX33_ARTIFACT_ROOT/EX33_SCRATCH_ROOT overrides, and run-ID isolation. `storage.py` implements 10 GB minimum free per affected drive, 60 GB local artifact residency, 8 GB scratch, 2 GB shards, metadata-only usage scans, immutable copies, bounded scratch writes, explicit guarded hydration and authenticated-receipt-gated release. It refuses overwrites/path escapes and never deletes archives automatically.

Run focused tests from the repository root:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
python -B zhaoruoling-results/02_adapter_head/33_storage_readiness/test_storage.py
python -B zhaoruoling-results/02_adapter_head/33_full_benchmark/storage.py
```

26 focused tests and the live readiness gate passed. Use a single writer process, route all benchmark I/O through the storage API, and stop on failures. A local in-sync flag is not substituted for independent remote content verification. This tiny canary proves the path, permissions, remote round trip and cache-release mechanism; it does not measure production-scale upload/download throughput.

## Evidence and tools

`canary_f8be576dee32.json` retains original hashes, per-file cloud metadata, verified download hashes and exact cleanup inventory. `web_retry_evidence.json`, `web_cleanup_retry_evidence.json` and `cloud_quota_retry_evidence.json` record authenticated web observations. `guard_tests.json` and `live_guard_retry_validation.json` record guard checks. `cloud_metadata.py` uses read-attributes Windows APIs without archive hydration. `canary.py` acts only on its five uniquely named files and hash-matching retry copies. No canary files remain.

No training or existing-data migration was performed. Storage readiness does not override the user's instruction to stop before full benchmark execution.
