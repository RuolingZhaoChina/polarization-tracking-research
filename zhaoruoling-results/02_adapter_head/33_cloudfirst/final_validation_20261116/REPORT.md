# Final fixed-architecture storage validation: 2026-11-16 retry

Status: PARTIAL PASS. Training remains stopped and final resume approval is not yet requested. No alternative storage architecture was introduced.

## What passed on this retry

- All three previously independently web-downloaded, SHA-256-verified feature replicas are now online-only: on-disk and allocated bytes are zero. The protected checkpoint replica remains resident (385,024 allocated bytes). No online-only file content was read to establish verification.
- Four logical feature families (Pretrained, Random_42, Random_123, Random_2026) completed local restoration/read/close/eviction cycles. Each family used three actual-size 75,497,600-byte synthetic shards, with native run_benchmark.Features H/Q lookup bitwise checked at boundaries and across shards. All test feature primaries were restored and pinned after testing.
- Native feature reads held catalog leases; pinned objects, overlapping families, external readers and reads after close were rejected. A failed turnover retained all files and pins. The external reader was closed before retrying turnover.
- Raw still uses the native unmodified history route. No PAX labels, model checkpoints or output heads were used to compute these synthetic feature-interface results. No optimizer update was executed.
- 572 recorded assertions passed. This number includes individual preservation checks and is not 572 independent scientific tests.
- All 508 original artifacts and their 508 preserved local copies matched their original SHA-256 hashes. Prior cloud-first/local-first source and evidence manifests still matched. Protocol v3 and all 73 frozen manifests matched their pins. Two completed candidates remain preserved; the protected third-candidate checkpoint is update 3900.
- Saved isolated resume-equivalence evidence was rechecked (head, AdamW and predictions bitwise equal). No new training replay occurred. Historical checkpoints did not save RNG snapshots; this test does not invent or reconstruct them.
- C free: 106,642,071,552 bytes; D free: 117,941,370,880 bytes, both above the 10 GB floor. The cache guard configuration remains D 30 GB plus C 8 GB, including the existing 2 GB verification reservation and 4 GB unverified queue cap.

## Scope limits and remaining required work

The four-family test reuses the same three independently cloud-verified synthetic byte payloads under four logical family fixtures. It proves D-cache turnover and the native feature reader lifecycle. It does NOT demonstrate four fresh family cloud publication/download/reclamation cycles, distinct Chronos feature extraction, actual full-family peak disk occupancy, or upload throughput.

RunnerFeatures/FamilyTurnover are storage-only hooks tested against the native Features interface. They are not yet wired into a certified full runner write-routing, asynchronous uploader, feature-generation admission/backpressure and post-selection evaluation-restoration path. The existing training launcher was not changed or enabled. No claim is made that the remaining 88 candidates can finish unattended within the managed footprint.

These two integration requirements remain open; RESULTS.json deliberately keeps all_required_checks_passed and training_restart_allowed false. The earlier OneDrive provider error is no longer the current failure: its three replica allocations are now zero. The fixed architecture remains selected.

## Retry diagnostics and preservation

The first two storage-only test processes stalled in a Cloud Files call and were stopped after their command lines were verified as owned validation processes. No benchmark or OneDrive process was stopped. A bounded 30-second child-process wrapper was added for subsequent release attempts. The final retry completed in 77.49 seconds; the replicas were already online-only by that bounded check.

Native reader tests execute no training loop, no deployment evaluation, no checkpoint selection and no scientific comparison. Benchmark progress remains the historical stopped record: 2 completed candidates, third checkpoint at update 3900. No files were staged, committed or pushed. All new source and records are under this personal final-validation directory; synthetic fixtures and catalog events are in the already approved bounded validation cache.

Evidence: RESULTS.json, replica_retry.json, runner_storage_hooks.py, test_final_storage.py and release_once.py. SHA256_FINAL.json covers the final directory contents except itself. Earlier evidence remains unchanged.
