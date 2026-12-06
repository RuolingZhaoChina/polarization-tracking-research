# Experiment 33: final fixed-architecture storage validation

**PASS — storage validation complete. Training is disabled pending final user approval.**

| Required check | Result |
|---|---|
| Four fresh feature families uploaded, independently downloaded and SHA-256 verified | PASS |
| Four feature-family synced replicas safely released; local caches restored and re-evicted with leases | PASS |
| Actual benchmark writer methods and concurrent independent backup handoff | PASS |
| Interrupted actual-file transfer resumed from retained verified prefix | PASS |
| Actual runner update-3900 head, AdamW and log restoration; frozen next minibatch verified | PASS |
| Native evaluation recovery across 45 synthetic cases / all five recordings | PASS |
| Training and premature real evaluation gates remain closed | PASS |
| Verified-only C prediction cache pressure handling and restoration | PASS |
| Both local drive floors and queue admission guards | PASS |
| 508 originals, 508 preserved copies, 73 manifests, Protocol v3 and completed candidates unchanged | PASS |
| Final independent cloud verification covers every new validation-runner artifact | PASS |
| Git index untouched; no stage, commit or push | PASS |

Independently cloud-verified validation-runner artifacts: **291**. This includes all four separately published feature-family objects, the protected checkpoint copy, synthetic native evaluation outputs, concurrent writer/uploader canaries and the interrupted-transfer canary.

Current free storage: C **106.25 GB**; D **117.93 GB**. Both guards enforce a 10 GB floor with a small margin. Managed caps remain D 30 GB and C 8 GB (38 GB combined); C includes its 2 GB verification reservation, and the unverified queue remains capped at 4 GB / 20,000 catalog entries. These are joint admission ceilings, not simultaneously available independent allocations.

Largest full feature family from frozen row counts: **25.035 GB**. Its size plus existing D validation cache is 25.268 GB, below the 30 GB D cap. Only one family is resident at a time. Retained historical files and browser acquisition archives are separately identified provenance overhead; no 110 GB all-family cache was created.

## Runtime bindings and recovery

RunnerStore uses the existing benchmark LocalStore immutable bytes/json/numpy/file methods and a separate durable backup queue. The independent uploader publishes only closed, hash-checked replicas. A shared short admission lock prevents observing a queued file before its catalog link is committed. Interrupted closed-stage copies retain and verify their prefix before append recovery. Publication or sync metadata never count as remote verification. Independently acquired browser bytes must match SHA-256 before release.

The actual preserved runner was constructed in prepare-only mode with the new store. Its training and restore method objects remain identical to the validated implementation. All 536 preflight checks passed; real PAX supervision reads remained empty. Its real incomplete-candidate evaluation barrier and disabled execute gate were explicitly tested. The actual restore method loaded update 3900, exactly matched head and AdamW state, preserved all 3900 log rows and identified the frozen next minibatch.

The native evaluation method, with only its feature-store binding substituted, completed 45 isolated synthetic selected cases across five synthetic recordings. All four family caches began cold, restored from independent downloads, passed native H/Q reads and safely returned to remote-only state after closing leases. Every family subsequently passed a new direct cloud download after both its local primary and synced replica were evicted: all four restored byte-for-byte with valid shape and finite values, then were safely evicted again. Retained old verification downloads were not used for that fresh recovery test. Protected checkpoints remained local. C admission pressure automatically evicted only a verified prediction and restoration matched its hash.

## Limits and retained failed attempts

- Four actual-size 75,497,600-byte synthetic shards, one per family; full-family extraction was not executed. Full-family sizes were calculated from frozen manifests.
- 45 synthetic evaluation cases test recovery and metric plumbing, not predictive quality.
- Historical update-3900 checkpoint has no saved RNG snapshot; original bitwise replay proof establishes deterministic Raw recovery. New RNG serialization was separately tested.
- Cloud verification uses authenticated web downloads without Graph authorization. Authentication/OneDrive availability must continue to be monitored; a failed or delayed verification causes safe backpressure/stopping.
- Prior failed attempts are retained: bounded exclusive-handle timeout, one-recording fixture rejected by unchanged metrics, and OneDrive bulk-folder ZIP WebException. The failed ZIP was rejected; all 291 object proofs passed using valid complete members/prior downloads plus 88 exact per-file retries. Four large shards were also freshly downloaded and restored after eviction. Use bounded per-object web transfers, not bulk folder ZIPs, for runtime verification.

The test fixtures and synthetic selection-lock counters are not the benchmark state. The real benchmark remains stopped with two completed candidates and the third protected checkpoint at update 3900. No scientific comparisons were run.

The readback acquisition files and independent hashes are in cloud_roundtrip.json and final_cloud_verification.json. Detailed checks are in runner_recovery.json, async_integration.json, actual_runner_preflight.json, runtime_safety_guards.json, runner_cache_pressure.json and preservation_and_capacity.json. Failed attempts remain in release_timeout_attempt1.json, evaluation_fixture_attempt1.json and final_cloud_attempt1_failure.json; their outputs were not overwritten. The latter preserves OneDrive correlation ID a158bafd-ca72-4707-b585-593b66c993f3 and its incomplete archive. Bounded retries are recorded in bounded_web_retry_verification.json; fresh four-family post-eviction recovery is in post_eviction_cloud_restore.json.

No original artifact, frozen manifest, protocol, contributor file or staged Git entry changed. No commit or push was made.

**Next action requires approval:** enable and resume Raw_D50_seed123_lr0.001 from update 3900, reuse both completed candidates, and continue the remaining 88 candidates under unchanged Protocol v3. No benchmark worker is currently running.
