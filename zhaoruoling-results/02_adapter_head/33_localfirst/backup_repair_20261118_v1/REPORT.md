# Experiment 33: separate uploader repair

The existing training worker PID 51400 was never signalled, restarted or modified. Protocol v3, the 73 frozen manifests, original training/storage sources, historical artifacts and completed-candidate files remain unchanged. All local copies are retained.

## Diagnosis

The old uploader terminated in Guard.check('replica') while cloud_metadata.inspect_file called CreateFileW during a directory scan. File existence was checked separately, and a single subsequent WinError 2 was not caught. There was no path-specific failure record. A fresh metadata-only scan of 304 files succeeded without errors, so the exact disappearing path and underlying provider action cannot be established retrospectively. A transient enumeration/open race is consistent with the evidence, but is not proven. This was a backup-accounting failure, not evidence of checkpoint corruption.

The relevant Windows API behavior is documented by Microsoft: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew and https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_standard_info .

## Repair scope

resilient_uploader.py is a separate uploader process. Historical backup_worker.py, local_store.py and cloud_metadata.py were not edited. Its process-local metadata binding uses extended paths, bounded retries, path-specific events and conservative disk charges when metadata is unavailable. Unknown metadata never means zero allocation, in-sync, or remotely verified. Unresolved I/O and capacity failures pause only the backup service.

Interrupted uploads are requeued after source SHA verification; incomplete transfer files remain untouched. A completed replica left in the uploading state is recovered only after size and SHA verification. Conflicting replicas are retained and blocked, never overwritten. A single-instance lock prevents duplicate uploaders. The existing 6 GB replica, 2 GB readback and 10 GB drive-floor guards remain active. Primary eviction and deletion remain disabled.

## Validation

All 15 isolated tests passed: transient/missing metadata, nonzero conservative accounting, interrupted upload and retry, partial-file preservation, primary integrity, crash after rename, independent stream hashing, LOCAL_ARTIFACT/D: disk guards, authentication failure and recovery, and isolation from the benchmark integrity-stop flag. Synthetic stream tests are implementation checks, not cloud proofs. See fault_test_results.json.

All 508 preserved local copies and all 508 original files in the independently downloaded historical OneDrive archive were rehashed successfully. The historical archive SHA-256 and every original source/dependency hash passed. Protocol and 73 manifests passed. See preservation_and_historical_cloud_verification.json.

Fresh authenticated OneDrive web downloads of final step-5000 checkpoints for Raw_D50_seed123_lr0.001 and Raw_D50_seed123_lr0.003 matched SHA-256. Evidence is in first_completed_checkpoint_cloud_proof.json and cloud_proofs/. These are actual remote downloads, not sync-folder re-reads.

## Pending verification is not success

The next requested final checkpoint, Raw_D50_seed2026_lr0.001/step5000.pt, initially timed out on independent web download. Its local replica existed but did not expose cloud-placeholder metadata. This is a separate remote-availability limitation, not a recurrence of the uploader crash. No cloud verification claim was made, and all copies were retained.

A first bounded verification attempt stopped safely on that timeout. Its logs remain intact. verify_completed_batch_v2.py now defers unavailable objects for five minutes while checking other objects. It uses exact URL/timestamp/completed-download browser records, then independently checks byte count and SHA before invoking the existing verifier and recording proof. It reads no cookies or tokens. Failed/late requests remain charged to the download allowance. Disk/download caps pause verification; they do not signal training.

The fixed verification batch contains 947 newly published/queued artifacts associated with the nine candidates completed when the batch was frozen. The two historical candidates are covered separately by the 508-member original archive verification. Completion is determined by verifier_v2_status.json, never inferred from local replicas. Candidates completed after this batch snapshot are outside its scope and remain pending a subsequent batch.

## Operational records

- uploader_status.json: actual uploader PID, heartbeat, queue and free bytes.
- metadata_events.jsonl: retry/fallback/pause diagnostics.
- recovery.json: recovered jobs; no source deletion.
- verification_plan.json: fixed verification batch; does not change frozen experimental manifests.
- verifier_v2_status.json: actual independent verifier PID, verified/deferred counts and storage reservations.
- web_requests*/ and cloud_proofs/: independent acquisition records and SHA proofs.
- final_status_snapshot.json: latest read-only service/queue snapshot.

Do not launch a second service while its lock is held. No staging, commit or push was performed.