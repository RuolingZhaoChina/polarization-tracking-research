# Experiment 33 publication recovery — isolated tests PASS

The existing Raw_D70_seed123_lr0.003/step2200_dev_raw.npy was preserved byte-for-byte and with its original modification timestamp. Full float32 arrays of shape (238000, 3) matched deterministic replay exactly: maximum absolute difference 0, and identical serialized SHA-256 8e60890d1f0749bd423dc05db6d70cd17a18a61cb53b3dc28c22cbfc3d1d4846.

The artifact was adopted without overwrite. Its original job 792f5be496514b89b2c78af9069d661a, original receipt/state, size, hash and timestamp are retained in publication_audit_before.json and adoptions/. An adoption event was appended; no remote verification was claimed. The independent replay array remains separately stored.

Audit of predictions, logs and checkpoints found this was the only pre-existing update-2200 artifact. The missing development metrics and checkpoint were then created with the native publication sequence, using deterministic replay of updates 2101–2200 against the interrupted log. Deployment evaluation labels were not accessed. Development labels were used only to reconstruct registered development metrics.

The saved step2200.pt SHA-256 is ba8f50473c2f98760bb12c201e7af390495265496269aec7897a71941e0b1dcd. Its head and AdamW states match replay, every optimizer step equals 2200, and it includes Torch, NumPy and Python RNG states. Safe-loader round-trip and native prediction parity passed.

ReconciledStore validates the existing file against its original ledger receipt before adoption. Serialized bytes must match; checkpoint adoption also permits exact recursive equality of every tensor and metadata field when serialization bytes differ. It never replaces an existing primary artifact. On a mismatch, incoming bytes are retained at a separate conflict path and the affected operation raises a safety error. Both identical-adoption and conflicting-version preservation were tested in isolated storage. Untracked existing files and receipt mismatches remain fail-closed.

The new preflight checks the complete reconciled prediction/metric/checkpoint triplet, receipt hashes and original provenance, and refuses additional unexplained partial update-2200 artifacts. The recovery plan and source scripts are sealed by validation hashes. Full preserved-file checks and Protocol v3/73-manifest hashes passed. Old validated scripts, both recovery checkpoints (2100 and 3900), all 508 originals, 15 completed candidates, seven selections and source/report history remain intact.

Native registered-loop test: restored update2200, wrote the prior 2200-row prefix to a new isolated log, executed only update2201, then intercepted step2202 before execution. Head, AdamW and RNG states matched an independent reference exactly. The actual skip loop bypassed every completed candidate. The native log contained contiguous rows 1–2201, and the paired learning-rate selection history included all 72 existing development scores. This test provides implementation evidence only, not predictive performance evidence.

After the isolated replay and native-loop tests passed, the benchmark was launched using the user's existing conditional authorization. The new execution namespace is execution_publication_recovery_20261119_v1; live logs use scratch/publication_recovery_20261119_v1/live_logs. No earlier log/output directory is reused. Current process state is recorded separately in resume_status.json; a launched PID alone is not evidence of successful training progress.

No browser, uploader or remote verifier was launched. No protocol, budget, precision, optimizer/model setting or frozen-manifest changes were made. No deletion, staging, commit or push was performed. All local copies remain retained. LOCAL_ARTIFACT/D: 10 GB guards remain active.

Records: REPLAY_VALIDATION.json, prediction_comparison.json, publication_audit_before.json, VALIDATION.json, recovery_plan.json and adoptions/.

Launch command from the canonical repository root (do not run while a worker is active):

```powershell
& .\zhaoruoling-results\02_adapter_head\33_chronos2_feasibility\.venv\Scripts\python.exe -B .\zhaoruoling-results\02_adapter_head\33_localfirst\publication_recovery_20261119_v1\publication_continuation.py --run
```