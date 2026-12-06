# Experiment 33 split-drive implementation and validation

Status: implementation and validation passed; benchmark training remains disabled pending Ruoling's final approval. No scientific-performance claim is made. Current benchmark workers: zero. No registered candidate was rerun.

## Architecture and paths

D root: `LOCAL_ARTIFACT/2026-11-07_v1`. Feature artifacts use `features/`; 508 byte-identical copies of preserved artifacts use `originals/`; mutable live logs and bounded computation use `scratch/`; queue and append-only events use `state/queue.sqlite3`.

C root outside OneDrive: `LOCAL_ARTIFACT/2026-11-07_v1`. Checkpoints, predictions, reports and manifests use `primary/<category>/`. Independent downloads use `readbacks/`.

School OneDrive backup namespace: `LOCAL_ARTIFACT/OneDrive - Northwestern University\FiO-Polarization-Research\Experiment-33\logs\localfirst_20261114_v1`. This is a replica, never the source of feature/checkpoint reads for training or evaluation. All roots are configurable through config.json and EX33_LOCAL_D_ROOT, EX33_LOCAL_C_ROOT and EX33_LOCALFIRST_BACKUP_ROOT; actual validation is bound to resolved roots and exact storage settings.

The producer closes/fsyncs a temporary local file, checks SHA-256, atomically renames it, and queues a reference in SQLite with synchronous FULL transactions. It never calls OneDrive or waits for a backup. A separate single-consumer uploader stages immutable artifacts independently. Synced-folder copies are only `awaiting-readback`; they are not considered remotely verified. An independent authenticated web/API download must match size and SHA-256 before a remote-verified receipt is written. Queue entries refer to primary files rather than duplicating the whole dataset. The metadata queue has a 20,000-job bound (above the registered workload); replica and readback allocations are bounded.

Cloud connectivity/quota failures stop the affected backup attempt and record a durable warning; local training can continue while local integrity/capacity remains safe. Primary corruption or independent-download hash mismatch writes an integrity-failure marker, preventing subsequent publications. No automatic retry or silent replacement occurs. Process interruptions after local rename or closed replica publication are reconciled from the ledger; incomplete temporaries are retained, never accepted as valid artifacts.

Local primary eviction is disabled. Optional explicit cache reclamation is restricted to already independently verified backup/readback copies, validates ownership and primary retention, and refuses synthetic, missing or unverified proof. It never reads an online-only/partially resident replica to obtain proof. No reclamation was executed during this task. No zero-local-data readback was used.

## Capacity and guards

Current free space: C 101.05 GB; D 118.26 GB. The 483.27 MB original-copy allocation is already reflected in current free space.

D future projection reserves 95.61 GB registered float32 features, 8 GB scratch, and 2 GB other allowance, leaving 12.65 GB. C reserves 11.02 GB development predictions, 1.86 GB head/optimizer checkpoints, 2 GB other allowance, and 8 GB combined replica/readback working set, leaving 78.17 GB. No compression, unverified deletion or cloud availability is assumed to fit the local-retention budget.

Runtime caps: features 97 GB; originals 1 GB; D scratch 8 GB including legacy live logs; C immutable primary 16 GB; hydrated backup replicas 6 GB plus independent readbacks 2 GB. Both drives must retain at least 10 GB plus a small guard margin before allocations/chunks. Original training-loop per-update free-space checks remain active. External disk use can consume the narrow D margin; guards stop safely rather than reduce data, checkpoint frequency, precision or budgets. Initial projections do not reserve space against unrelated applications.

## Validation evidence

- 43 fault/control tests passed across store_tests.json, extra_tests.json and final_safety_tests.json. They cover D/C routing, immutability, path traversal, both drive guards, each storage cap, bounded queue metadata, partial writes, simulated interruption after rename, uploader recovery, independent hash mismatch, source corruption, retention and training-disable gates.
- In a real separate-process simulated outage, primary publication completed in 32.0 ms while the uploader remained blocked. The producer and both primary files remained usable. This is an implementation timing sample, not benchmark throughput.
- Five real .npy/.pt/.csv/.json canaries passed independently downloaded Northwestern OneDrive web SHA-256 checks. Every source, replica and independent download was retained. Source/replica logical byte totals are only 3,875 bytes; this is not a large-file throughput or full-cloud-quota test.
- Source/configuration binding and two additional no-hydration tests passed. Graph verification is implemented with a school-tenant check but is not authenticated/live-tested. The live-tested verification route is browser download. The verifier is a separate authenticated step; the uploader may pause at its bounded cache until verified cache space is explicitly reclaimed. This does not block the fully retained local primary dataset.
- All 508 original source files and their D copies match recorded hashes; original source scripts, previous recovery evidence, Protocol v3 and all 73 frozen manifests remain unchanged.

## Exact resume and RNG

The actual local restore helper loads the verified D copy of Raw_D50_seed123_lr0.001 update 3900, including all AdamW moments, steps and optimizer groups. Frozen minibatch SHA matches; next update 3901 uses zero-based manifest row 3900. Both completed seed-42 LR candidates, all 139 prior checkpoint validations and the completed development selection are reused. Prior files and incomplete logs are retained.

Replay from 3800 reproduced the saved 3900 head/AdamW state bit for bit. Uninterrupted and disk-restored branches 3901..3943 matched each other and corresponding original losses/gradient records bit for bit. Predictions matched, including the original checkpoint's saved development prediction batch. The rerun executed 186 isolated diagnostic updates in 4.409 seconds; end-of-test resident memory was 383.81 MB, not a measured peak. Only fitting labels were consumed by this diagnostic; development inputs/saved predictions were used for parity. Prepared-file hashes are integrity checks, not deployment model selection or predictive evaluation.

Important limitation: the historical checkpoint never saved global Torch/NumPy/Python RNG states, so they cannot be reconstructed. The tested Raw head has only Linear/GELU, a frozen minibatch sequence, deterministic CPU AdamW, no scheduler, no stochastic transforms, no dropout, no accumulation or mixed precision. It consumes no RNG, and deliberately different RNG states yield identical continuation. This supports exact model/optimizer/output trajectory recovery for this specific candidate; it does not claim historical global RNG restoration. New checkpoints add Torch, NumPy and Python RNG snapshots; their safe weights-only serialization/restoration was tested exactly.

Remaining workload from retained checkpoints: 88 unfinished candidates and 436100 effective trajectory updates, including 1100 in the partial candidate. Logged-but-unsaved steps 3901..3943 must be recomputed; update 3944 was interrupted. Recovery overhead and isolated diagnostics are separate from the unchanged 5000-update candidate trajectory.

## Scope and approval boundary

All five arms, deployment splits, seeds, learning rates, frozen Chronos-2 weights, CPU float32 precision, coordinate loss, sampling, training/checkpoint budgets, metrics and development-selection rules remain unchanged. The reviewed loop diffs only add completion skipping, old-score reuse, local paths, restoration, RNG checkpoint metadata and local retention in place of cloud-coupled release. All selections still lock before deployment evaluation. No internal adapters/LoRA are introduced.

The original runner and historical source are untouched. New sources and audit records are under zhaoruoling-results/02_adapter_head/33_localfirst; new prepared-state records are under the personal full-benchmark run. Large local C/D copies and tiny OneDrive replicas use the approved external artifact locations. `config.json` still has `allow_training: false`; `--run` was tested to refuse execution. Restart additionally checks final source/dependency hashes, roots and configuration fingerprint. There is no running benchmark worker or persistent uploader left by validation. No staging, commit or push occurred.

Awaiting final approval. Large-file backup performance, authentication longevity and a full 90-candidate run have not been tested by these implementation checks.
