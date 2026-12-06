# Experiment 33 cloud-first storage validation

Overall: PARTIAL PASS. Do not restart training. I cannot yet certify safe operation of the remaining 88 candidates within the 35–40 GB budget.

## Passed live storage tests

Three synthetic feature shards were created with the registered cache format: 4096 rows × 2 tokens × 3 channels × 768 float32 values, exactly 75,497,600 serialized bytes each. No model was trained or invoked to generate them. The total feature payload was 226,492,800 bytes. Closed copies were staged outside the sync tree and atomically published to the isolated Northwestern OneDrive validation namespace.

All three shards plus a copy of the protected update-3900 checkpoint were independently downloaded through authenticated OneDrive web. Every full-file SHA-256 matched its local source. Acquisition records include the tenant URL, archive path/hash and member path. Sync icons, placeholder state, ETags and metadata hashes were not treated as SHA proof.

Only after that independent proof, synthetic_00.npy was unpinned from the application cache and deleted from its owned D cache directory. An open-reader lease and an active pin each correctly blocked eviction beforehand. Exactly 75,497,600 local cache bytes were released. A simulated lost metadata acknowledgement was reconciled to REMOTE_ONLY without claiming the file still existed. A second, fresh cloud download restored the shard atomically; SHA-256, shape, dtype and finiteness matched. Real NumPy mmap leases also blocked eviction while open.

The protected checkpoint was never evicted. Its independently downloaded bytes were recovered into a new local path and loaded with weights_only=True. Head tensors, AdamW state and all saved metadata matched bit for bit, and the saved update and optimizer steps were 3900. Frozen minibatch SHA matched; the next manifest row remains zero-based 3900. Historical RNG snapshots do not exist and cannot be reconstructed. The previously approved Raw replay evidence remains intact and demonstrates RNG non-consumption/independence; future snapshot round-trip evidence remains valid. No optimizer updates were executed in this storage phase.

## Local fault, concurrency and guard validation

The final transfer/guard suite passed 24 checks using actual-size bytes and protocol-accurate simulated upload-session responses. It covers durable resume after acknowledged interruption, lost response after server acceptance, outage, authentication failure, expiry requiring explicit replacement, encrypted session-URL persistence, protected checkpoints, both 10 GB floors, cache caps and queue limits. These are local simulation results, not live Graph resumption. Per user direction, no Graph authentication or unrelated model endpoint was used.

Reader/checkpoint tests passed 12 checks. Space-reservation tests passed six cross-process checks, including dead-owner reconciliation using PID plus process creation time. Four verification-headroom checks passed. Atomic two-producer admission admitted exactly one 2-byte object under a 3-byte pending limit. C-side checkpoints default to pinned/protected. NumPy mmap lease protection passed on an actual cloud-verified shard.

Concurrency validation initially exposed mixed exception classes and non-waiting metadata lock acquisition. The queue limit was never exceeded. Shared exception handling and bounded lock waiting were corrected and retested in fresh namespaces; earlier failure evidence was preserved.

Managed budgets are D cache 30 GB and C work/staging/readback 8 GB, with 2 GB on C reserved for independent verification so upload staging cannot consume the entire budget. Unverified queue payload is bounded at 4 GB and metadata at 20,000 objects. Managed writes check both drives and use cross-process reservations. Protected head checkpoints are retained locally; one feature family at a time (largest 25.03 GB) fits the D cap. External application writes remain outside this program's control and require live free-space monitoring.

The retained validation footprint is approximately 1.81 GB, not a measured peak. Current free space: C 101.89 GB, D 117.99 GB. Authenticated school storage metrics reported 1023.33 GB available of 1024 GB, comfortably above the approximately 110.49 GB full-artifact estimate plus reserve. No full 25 GB family or entire 110 GB archive was allocated for validation.

## Failed readiness-critical test

C-side hydrated replica reclamation did not pass. Setting the verified replica's unpinned attribute did not reduce its allocation within 60 seconds. Explicit CfDehydratePlaceholder with an exclusive Cloud Files handle returned 0x8007016A: The cloud file provider is not running.. The standard OneDrive shell Free up space action also left the 75,497,600 logical / 75,501,568 allocated bytes resident. OneDrive processes were present; their presence is not proof that the provider can service dehydration. The underlying provider/registration/session cause is unresolved.

All of these attempts occurred AFTER independent remote SHA proof, with a verified local primary retained. No cloud object or protected checkpoint was deleted. No zero-local-data provider readback was used. The C guard continues counting the full resident allocation. Resident-space counters were not reduced merely because pin attributes changed.

A direct web-upload alternative was explored, but exact native file-picker acknowledgement was not confirmed; it is not counted as a passed upload route. The successful live upload route was the OneDrive sync client; the verification and fresh restoration route was authenticated browser download. Browser operators can verify data integrity, but an unattended verifier was not demonstrated.

Because the synced replicas cannot yet be reclaimed reliably, a full multi-family run could exhaust the C work budget and pause. Safe stopping is implemented, but it is not a demonstration that all 88 candidates can finish within the requested local footprint. The new cache remains a storage-validation prototype; lease/pin/family-turnover hooks have not been validated end to end in the training runner.

## Preservation and next steps

All 508 original artifact hashes and their 508 prior D copies were rechecked. Historical scripts, the prior local-first implementation/evidence, Protocol v3 and all 73 frozen manifests remain unchanged. Both completed candidates and protected update-3900 state are preserved. No training was restarted and nothing was staged, committed or pushed.

Before restart: restore reliable verified-only replica cache release and demonstrate actual zero allocated bytes without reading the online-only replica; alternatively validate a separate cold-archive namespace excluded from desktop sync with direct browser upload/download. Then test multiple family turnovers within the C budget and integrate the cache/pin/reader lifecycle into the unchanged registered training computation. Graph access is not required by the selected web-based workflow, but live resumable API behavior is not certified.

Evidence is under validation/. Main records: first_cloud_readback.json, eviction_test.json, restoration_test.json, fault_tests_final.json, reader_checkpoint_tests.json, reservation_tests_final.json, verification_headroom_tests.json, concurrency_checkpoint_policy_tests.json, shell_replica_release.json and explicit_replica_dehydration_failure.json. FINAL_VALIDATION.json deliberately sets can_certify_remaining_88 and training_restart_allowed to false.
