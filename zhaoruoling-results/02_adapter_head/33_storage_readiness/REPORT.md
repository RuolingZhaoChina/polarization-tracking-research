# Experiment 33 storage readiness: PENDING independent web verification

Date: 2026-11-08. Owner: Ruoling Zhao. No training was started.

## Passed checks

- Created one uniquely named 1 MiB canary in each of features/checkpoints/predictions/logs/manifests (5 MiB total). All original SHA-256 values are saved in `canary_f8be576dee32.json`.
- Waited for **per-file** Windows Cloud Files status: all five `InSyncState=1`, `ModifiedDataSize=0`; uploaded local contents were validated. This is stronger than provider-IDLE alone, but is not independent web-interface proof.
- For each owned canary, `attrib +U -P` released all local file data: both allocated bytes and Cloud Files OnDiskDataSize became zero. Reading the online-only file rehydrated 1,048,576 bytes and reproduced its exact original SHA-256. No existing archive was opened, pinned, dehydrated or hydrated.
- Current C: free 105.73 GB; D: free 111.00 GB (decimal). Both exceed the 10 GB reserve.
- All 73 frozen origin manifests and their lock remain unchanged; all old feasibility, training-smoke and benchmark-preparation artifact hashes passed preservation checks.
- Configurable storage paths and runtime admission/monitoring guards implemented; all 26 focused tests passed. Tests include both-drive reserve enforcement, cap boundaries, path escape rejection, quota/web/cleanup gate failures, and metadata-only scans.

## Outstanding verification

No authenticated browser-control or connected document session was available; no local browser debugging endpoint was exposed. The agent did not extract browser cookies/tokens or bypass login. Therefore **OneDrive web visibility and independent browser-download SHA-256 comparison have not been verified**. Windows Files On-Demand readback is recorded separately and is not substituted for that requirement.

The user was asked to download `ex33-storage-canary-f8be576dee32-*.bin` from each corresponding Northwestern OneDrive web folder into a local folder outside OneDrive and provide its path. No matching downloads were present in the checked Downloads folder. `canary.py verify-downloads` will compare the five hashes only after the user confirms the browser-download source.

The five temporary cloud canaries remain solely for this outstanding web check. Cleanup is intentionally pending until verification, as requested. The cleanup entry point removes only ledger-owned, hash-matching cloud canaries and the exact verified downloaded temporary files; it does not enumerate/delete unrelated files or folders. Once the web check is complete, update readiness and remove these temporary artifacts. Authenticated remaining cloud quota is also still unverified from the earlier storage plan; it is not inferred from the advertised 1 TB entitlement.

## Implemented configuration

Files: `../33_full_benchmark/storage_config.json` and `../33_full_benchmark/storage.py`.

- Artifact root: discovered Northwestern business-account sync root plus `FiO-Polarization-Research/Experiment-33`, or `EX33_ARTIFACT_ROOT` override. The resolved current root is `LOCAL_ARTIFACT/OneDrive - Northwestern University\FiO-Polarization-Research\Experiment-33`.
- Categories: features/checkpoints/predictions/logs/manifests, each with run-ID subdirectory `2026-11-07_v1`.
- Scratch: `.local/scratch/<run-id>` relative to the full-benchmark code directory, or `EX33_SCRATCH_ROOT` override. Repository and scratch remain on D: by default; artifact data is on OneDrive's C: root.
- Minimum free per affected volume: 10,000,000,000 bytes. Local artifact cap: 60,000,000,000 bytes; scratch cap: 8,000,000,000 bytes; shard limit: 2,000,000,000 bytes.
- At current free space, the caps leave approximately 45.73 GB C: / 103.00 GB D:. Guards recheck actual free space before allocations/explicit hydration and during copies; outside programs can consume space independently, so no OS-level reservation is claimed.
- APIs support bounded scratch writes, closed immutable verified copies, explicit single-shard hydration and authenticated-receipt-gated cache release. Already-online-only files are not hydrated merely to request release. No automatic archive eviction or deletion.
- Managed metadata scans cover only the current run, not the whole OneDrive tree. Guarded I/O is serialized within one process; the future runner must be its single writer and route all archive I/O through the API.
- The readiness gate blocks benchmark storage operations until web/download, cleanup, hydration/sync, manifest and verified cloud-free-capacity requirements are satisfied. Required cloud free capacity remains 120,493,464,528 bytes under the current projection (including reserve).

Only new storage source/config/test/report files were added inside Ruoling's directory, plus the five owned cloud canaries. Existing project files were not moved; no manifest, historical result or protocol changed. No staging, commit or push.

This is a partial readiness report: native sync/hydration and guards passed; the required independent web check and subsequent cleanup remain pending. Do not treat it as authorization or a completed storage-readiness pass.
