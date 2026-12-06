# Experiment 33 local-first architecture assessment

Assessment only; no benchmark restart or storage migration was performed. All 508 original hashes and original source hashes pass. Protocol v3 and all 73 frozen manifests remain unchanged. The saved resume-equivalence result and historical independent cloud-download archive remain valid. Current processes were checked before assessment; no Experiment-33 worker was running.

## Capacity

Current free storage: C 100.05 GB, D 118.75 GB. Full retention estimate: 95.61 GB float32 feature caches + 11.02 GB development predictions + 1.86 GB head/optimizer checkpoints + 2 GB other allowance = 110.49 GB. Keeping everything on D leaves 8.26 GB, below the 10 GB minimum. No compression savings or unverified cloud eviction is assumed.

A conservative split-drive proposal retains all features on D, and checkpoints/predictions/logs on a separate local C directory outside OneDrive. D additionally reserves 8 GB scratch, 2 GB other allowance and a full copy of existing originals, leaving 12.65 GB. C reserves checkpoints/predictions, 2 GB other allowance and an 8 GB bounded OneDrive replica working set, leaving 77.17 GB. These are projections, not actual allocation or performance tests. D's margin above the minimum is narrow; guards must monitor external disk use.

## Proposed data flow

The training process writes a unique local temporary file, fsyncs, hashes, atomically publishes a closed immutable artifact and appends a durable queue receipt. It does not wait for OneDrive. Feature and evaluation reads always use local primary paths. Existing selected checkpoint references are remapped in memory to verified local copies without modifying historical records.

An independent uploader consumes the queue, retains each local source, copies one bounded immutable shard to the school OneDrive replica, then downloads actual cloud bytes independently and checks SHA-256. Its states are local-verified, queued, uploading, remote-verified and backup-blocked. A sync timeout stops that upload attempt and records a warning; training can continue while the complete local-retention budget remains safe. Hash mismatch or primary corruption is an integrity failure and must safely stop the affected job. Queue payloads reference primary files; they do not duplicate the full dataset into scratch. Once the 8 GB replica cap is reached, the uploader pauses rather than allocating more or deleting unverified data. Primary artifacts are retained regardless of verification.

All 73 manifests, update counts, CPU float32 precision, frozen backbones, minibatch sequence and selection/evaluation rules remain unchanged. Resume the third candidate at update 3901 from its verified update-3900 head and AdamW state, retaining the old incomplete attempt and completed candidates. The old cloud-coupled archive/cache-release operations must be replaced by local retention, including the post-evaluation release branch; no training or metric computation changes are needed.

## Required pre-restart tests

Implement and test local path routing, cap accounting across both disks, atomic publication, crash recovery and queue replay; fail writes before the 10 GB reserve is breached; prove that a simulated uploader outage does not block training or remove primary files; verify a real new independent cloud download without any source eviction; rerun restore/continuation equivalence through the new path; acquire a duplicate-worker lock. These tests are not yet complete, so this proposal must not be treated as an executable ready configuration.

Automatic approval review rejected a proposed zero-local-data provider readback because it evicted a synced copy before verifying cloud SHA-256. The rejected command did not execute. All local copies were preserved. A standalone authenticated web/API download is the permitted verification route; no zero-local-data workaround was used.

Only these additive personal assessment files were created. No source, manifests or results were rewritten, no training was restarted, and no staging, commit or push occurred.
