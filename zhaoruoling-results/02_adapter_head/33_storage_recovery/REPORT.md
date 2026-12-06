# Experiment 33 storage recovery and resume-equivalence report

Storage verification and the isolated resume-equivalence test passed. The benchmark remains stopped. This is implementation and integrity evidence, not a predictive-performance result.

## Storage recovery

The unchanged ArtifactStore reproduced the nested-directory failure for .npy, .pt, .csv and .json canaries across all five categories. Before recovery OneDrive indexed zero files and nine original folders; it did not discover the run directories. A normal client-only restart first remained at not connected/signing in and later exited. Relaunch through the interactive Windows shell reconnected Northwestern OneDrive; no reset, unlink, ACL change, credentials, or training restart was used.

The restored client indexed 514 files and 42 folders. Final upload queues: zero files, zero bytes, zero changes. This isolates the operational problem to the stalled/disconnected client session. Its exact internal trigger is unresolved. There is no evidence that training outran upload bandwidth.

Authenticated OneDrive web downloaded `Experiment-33.zip` outside the sync tree. Streaming SHA-256 comparison passed for every one of the 508 preserved original files (483,266,511 bytes), five nested canaries, and the uploader bundle: 514 files total. See remote_verification.json and browser_acquisition.json. The original 508 files were not evicted, moved, overwritten or deleted. A new tiny canary alone was dehydrated after remote verification, then rehydrated with an identical SHA-256.

The separate bounded uploader has explicit local-verified, uploading and remote-verified states; a single-writer lock; 1 GB pending queue cap; 512 MB default shard cap; combined 8 GB scratch/recovery and 60 GB artifact residency caps; and 10 GB reserves on both drives. It retains all copies and fails closed on missing readback, mismatched hashes, mutation, network error or capacity failure. All 21 control tests passed. A real bundle traversed all states and reached remote-verified after independent web download. Graph upload-session transport is implemented but not authenticated/live-tested. It is not claimed ready for unattended execution.

## Resume preparation

The two completed Raw/D50/seed-42 candidates are preserved. No candidate was rerun. The third candidate is recoverable from its validated update-3900 checkpoint, including full head and AdamW state. Isolated replay 3801..3900 reproduced the saved head and optimizer bit for bit. Uninterrupted and disk-restored branches 3901..3943 matched each other and all corresponding original loss/gradient records exactly. Predictions also matched bit for bit, including the original checkpoint's first development batch.

Historical RNG states were not saved. Raw uses only Linear/GELU, frozen minibatches and deterministic AdamW. The tested update path consumes no Torch/NumPy/Python RNG; deliberately different global RNG states yielded identical continuation. This conclusion is specific to this Raw candidate and is not permission to assume arbitrary stochastic models can resume without RNG capture. No scheduler, AMP/scaler, gradient accumulation, stochastic input transforms, or dropout is present.

Isolated replay: 4.645 seconds for 186 diagnostic optimizer updates; end-of-test resident memory 380.27 MB (not a measured peak). Only fitting labels were read; development inputs/preserved predictions were used for parity; deployment labels were never read. These tests create no scientific rankings or selection claims.

Actual resumption must begin at update 3901, frozen minibatch row 3900, run 1100 updates to reach the unchanged 5000-update target, and retain the original incomplete attempt. Log replay overhead separately. See resume_plan.json. Original runner/source remains unchanged: it has no resume CLI. Resume integration and unattended uploader orchestration remain to be reviewed before any benchmark restart.

## Preservation and current boundary

All 508 local hashes and their cloud hashes pass; original source hashes, Protocol v3, and all 73 frozen manifests remain unchanged. At final verification C: had 103.17 GB and D: 110.96 GB free. All new repository work is under this personal recovery directory. No staging, commit, push or benchmark restart was performed. Test canaries, the web download, and isolated copies are retained for audit.

Awaiting Ruoling's review before any further benchmark execution.
