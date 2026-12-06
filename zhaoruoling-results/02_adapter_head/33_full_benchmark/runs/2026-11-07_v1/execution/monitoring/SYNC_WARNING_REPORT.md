# Experiment 33 monitoring alert: safely stopped on OneDrive sync warning

The user requested stopping the affected job on any storage/sync warning. No training setting, protocol, frozen manifest or running source was changed.

## Observation and action

The OneDrive provider advertised IDLE, but all newly written managed artifacts queried had no Cloud Files placeholder acknowledgement (`0x80070178`, regular-file attributes). The oldest manifest/artifact writes were approximately 30 minutes old. A fresh authenticated Northwestern OneDrive web reload confirmed that `manifests/2026-11-07_v1` was absent. These observations do not establish the root cause; the unrelated existing desktop-folder-backup warning is not treated as the cause.

Because cloud synchronization could not be confirmed, a controlled Ctrl+C was sent only to the identity-verified benchmark's dedicated console. No force-kill/restart was performed. The worker caught KeyboardInterrupt and wrote FAILURE.json plus its final progress and partial update records. The small control helper exited before printing acknowledgement; worker exit and preserved records were independently checked afterwards.

## Preserved execution state

- Completed registered candidates: 2/90, both Raw/D50/seed-42 learning rates, 5,000 updates and 50 validations each.
- Total completed optimizer-update counters: 13943.
- Successful checkpoint validations: 139; all named numerical/implementation checks remain passed.
- Affected partial candidate: `Raw_D50_seed123_lr0.001`. Latest fully validated checkpoint: update 3,900, including optimizer state. Its preserved SHA-256 was rechecked.
- Live CSV and FAILURE.json preserve subsequent partial update records; no unsupported claim that the interrupted in-flight update is a clean resumable state. Do not resume from the partially interrupted in-memory step.
- Current worker process is exited. Nothing has been automatically restarted. No deployment evaluations or scientific conclusions were produced.

Checkpoint: `LOCAL_ARTIFACT/OneDrive - Northwestern University\FiO-Polarization-Research\Experiment-33\checkpoints\2026-11-07_v1\Raw_D50_seed123_lr0.001\step3900.pt`

All generated checkpoints/predictions/logs remain in the local Northwestern OneDrive tree, and original manifests/live/recovery records remain on D:. Their placement in the sync folder is not proof they reached the cloud. No files were moved or deleted to resolve synchronization.

## Capacity and integrity

C: free 104.44 GB; D: free 110.97 GB. Neither breached the 10 GB guard. All 73 original manifest hashes, the protocol, approved storage configuration and executed source-file hashes remain unchanged.

Evidence: `external_stop_reason.json`, `web_sync_probe.json`, `stopped_run_integrity.json`, `../FAILURE.json`, and `../progress.json`. Final scientific comparison reports are unavailable because the full matrix is incomplete.

The independent watchdog source was prepared and audit-tested; no persistent watcher is left running against an exited worker. Resolve and verify the full-run OneDrive upload issue before any reviewed continuation. No stage, commit or push.
