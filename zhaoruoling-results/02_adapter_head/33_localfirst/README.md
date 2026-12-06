# Experiment 33 local-first storage

Read REPORT.md and validation/FINAL_VALIDATION.json first. Training is DISABLED and was not started. Keep the original protocol and manifests untouched.

From the canonical Git repository root, use the existing pinned environment (no new dependencies installed):

```powershell
$py = '.\zhaoruoling-results\02_adapter_head\33_chronos2_feasibility\.venv\Scripts\python.exe'
$lf = '.\zhaoruoling-results\02_adapter_head\33_localfirst'
& $py -B "$lf\localfirst_runner.py" --help
& $py -B "$lf\backup_worker.py" status
```

The environment reuses Torch 2.4.1+cpu, NumPy, psutil and the pinned Chronos source/checkpoint already verified by the project. No model downloads are performed.

config.json defines portable default paths. EX33_LOCAL_D_ROOT overrides D feature/original/scratch/state storage. EX33_LOCAL_C_ROOT overrides the local C checkpoint/prediction/report/readback directory outside OneDrive. EX33_LOCALFIRST_BACKUP_ROOT overrides the school sync replica namespace. Changing resolved roots or storage limits invalidates the final gate and requires revalidation. The allow_training permission alone is excluded from the storage fingerprint so it can be enabled after explicit final approval. Do not change it yet.

After authorization, the independent backup-only worker can run separately from the benchmark:

```powershell
# Backup only: no head/backbone training. Stop with Ctrl+C; ledger is durable.
& $py -B "$lf\backup_worker.py" publish
# To publish at most one queued artifact instead:
& $py -B "$lf\backup_worker.py" publish --once
```

A synced local replica is awaiting-readback, never remotely verified. Download the exact queued object(s) from authenticated Northwestern OneDrive web into an independent directory. Keep batches within the configured 2 GB readback allowance and check free space first. Acquisition JSON must record method authenticated-onedrive-web-download, cloud_url, download_path and archive_sha256, as demonstrated in validation/browser_acquisition.json.

```powershell
# Template: substitute actual independently downloaded paths; do not rerun
# against the already verified test objects merely to create duplicate proof.
& $py -B "$lf\backup_worker.py" verify-archive 'DOWNLOADED-ZIP' 'ACQUISITION-JSON'
```

Optional verify-graph JOB DRIVE_ID ITEM_ID uses a short-lived EX33_GRAPH_TOKEN supplied in the process environment. Do not put tokens in files/arguments or extract browser cookies. This route was not live-tested. Current successful proof uses an authenticated browser download.

The explicit reclaim-verified command is opt-in, requires an independent remote-verified receipt and a valid retained primary, and can affect only owned replica/readback caches. Primary eviction is disabled. No reclaim command was executed for validation. Without verified cache reclamation the uploader pauses at its cache cap; the benchmark's complete local dataset remains safe and independent.

Do not restart with the original cloud-coupled runner. The new localfirst_runner.py --run currently refuses because allow_training is false. After final approval, it also requires matching source/dependency hashes, roots, capacity and final validation. A file lock and process check prevent duplicate workers. No automatic retry follows failures.

The validator scripts create unique fixed evidence paths and intentionally refuse overwrites. The original 508-file copy manifest is validation/original_copies.json. Older attempts, reports and results were not overwritten. To rerun validation use a reviewed new test namespace, not deletion of existing evidence. Exact final computation/storage diffs are validation/final_training_loop.patch and final_evaluation_loop.patch. Model settings have not changed.

Runtime backup states: publishing -> local-verified event -> queued -> uploading -> awaiting-readback -> remote-verified. Connectivity/capacity failures produce backup-blocked; integrity failures produce integrity-failed and an integrity stop marker. Queue events and state are in the D state directory. Live logs remain on D even after their immutable C copy is published.
