# Experiment 33 recovery tools

Run commands from the canonical Git repository root in PowerShell. No new packages are needed; use the existing pinned feasibility environment. These tools do not start the benchmark. Existing protocol, 73 manifests, original scripts and results remain untouched.

```powershell
$py = '.\zhaoruoling-results\02_adapter_head\33_chronos2_feasibility\.venv\Scripts\python.exe'
$recovery = '.\zhaoruoling-results\02_adapter_head\33_storage_recovery'
& $py -B "$recovery\bounded_uploader.py" --help
& $py -B "$recovery\bounded_uploader.py" --queue "$recovery\.local\live-upload-queue" status
```

The demonstrated job is remote-verified. `live_uploader_status.json` records its earlier pre-readback state, intentionally preserved; use remote_verification.json and the queue status for the final state.

The approved artifact/scratch roots are loaded from the unchanged storage_config.json and EX33_ARTIFACT_ROOT / EX33_SCRATCH_ROOT overrides. The queue must stay inside this personal recovery directory. Files are immutable after enqueue; no command deletes sources or releases caches. When retained copies exhaust the cap the queue stops, rather than silently removing data. This retention policy requires an approved reclamation plan before long unattended execution.

For a new closed immutable bundle, enqueue first. Publication and verification are separate commands; at most one unverified upload is active. The original 508 artifacts are never modified by this queue.

```powershell
# Substitute an existing NEW closed bundle under the recovery directory.
$job = & $py -B "$recovery\bounded_uploader.py" enqueue "$recovery\.local\NEW-BUNDLE.zip"
& $py -B "$recovery\bounded_uploader.py" publish $job --backend sync
# Download the exact cloud object via authenticated Northwestern OneDrive web.
# Record its cloud URL, exact local_publish_path, download_path and method
# 'authenticated-onedrive-web-download' in an acquisition JSON like browser_acquisition.json.
# An independently downloaded parent ZIP may be verified/streamed by verify_web_archive.py;
# extraction of a single member must retain its parent-archive provenance.
& $py -B "$recovery\bounded_uploader.py" verify $job --backend browser --download 'PATH-TO-INDEPENDENT-DOWNLOAD' --evidence 'PATH-TO-ACQUISITION-JSON'
```

Those placeholders are templates, not instructions to rerun or overwrite the completed canary/replay tests. Recovery programs create fixed evidence paths exclusively and refuse to overwrite prior evidence. To repeat them, first create a reviewed new attempt directory/namespace; do not delete the previous evidence.

Optional Graph transport uses an explicitly supplied, short-lived EX33_GRAPH_TOKEN environment value with school-account Files.ReadWrite permission plus --drive-id and --parent-id. Never put tokens in files/CLI arguments or extract browser cookies. This backend is implemented but was not live-tested. Graph readback downloads actual bytes and computes SHA-256; it does not treat ETag/QuickXor metadata as a SHA-256 guarantee.

Files: baseline.json preserves the source receipts; remote_verification.json records every cloud file hash; files_on_demand.json tests only a new canary after remote proof; resume_equivalence.json records the isolated bitwise tests; resume_plan.json specifies the recovery state without authorizing execution; uploader_tests*.json distinguish synthetic fault tests from the real live queue proof. The original benchmark runner has no resume CLI and must not be launched as a workaround.

Large scratch/downloads are local-only audit copies. All test artifacts are retained. Full benchmark restart, runner integration, staging, commit and push require a subsequent authorized step.
