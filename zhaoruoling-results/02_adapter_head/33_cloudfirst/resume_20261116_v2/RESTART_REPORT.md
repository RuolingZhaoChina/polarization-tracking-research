# Experiment 33 restart attempt: safely stopped

No numerical worker was launched. No optimizer update was executed. Raw_D50_seed123_lr0.001 remains at the verified update-3900 checkpoint, both completed candidates are preserved, and 88 candidates remain unfinished.

## Observed failures and repair

V1 stopped before training when atomic replacement of uploader_status.json returned WinError 5. The Windows default reader/replacement sharing conflict was reproduced. V2 introduces readers requesting FILE_SHARE_DELETE and bounded retries for transient atomic metadata replacement; persistent failures still stop safely. The fix passed 300 replacements under four concurrent readers, 332,314 complete reads, no JSON/read errors, and a persistent-lock fail-closed test. Numerical training and restore method objects remain unchanged. Failed V1 files and temporary metadata were preserved.

The repaired V2 services started, but the live startup cloud round trip did not pass. OneDrive continued to display ?Finding changes??. Both newly created, locally hash-matching canary replicas returned Cloud Files HRESULT 0x80070178 (not yet registered as cloud placeholders), and no successful independent canary web download was observed. The verifier reached its bounded 600-second synchronization timeout for object 191679ae8e734bae9c1b10c9cfa69c63, wrote STOP.json, and all V2 services and supervisor exited cooperatively. The root cause of the new-directory discovery delay is not established; this is not evidence of a cloud SHA mismatch or corrupted experiment data.

A metadata-only timestamp refresh was tried on the two owned new canary replicas, after source and replica SHA checks, without changing contents or paths. It did not make the canary pass within the deadline. No reset, relink, deletion, eviction of unverified data or storage-architecture change was performed.

## Final preservation and state

- All 508 originals and 508 prior local copies match their hashes.
- All 49 reviewed evidence hashes, Protocol v3 and all 73 frozen manifests remain unchanged.
- Update-3900 checkpoint SHA-256: 834a37f46f7405b2210a87605dce94696ef06fce4b744da7eadac150b915b4b1.
- Both new canary source files and synced-folder copies are retained and hash-matching; cloud verification remains pending.
- No numerical worker PID exists; all newly started runtime processes have exited.
- Free space: C 106.62 GB; D 117.93 GB. Both exceed 10 GB.
- No stage, commit or push; original benchmark progress file is unchanged.

The historical storage-validation PASS remains preserved, but it does not override this failed live startup gate. Training must remain stopped until a fresh live upload, independent web download and SHA check pass for newly published artifacts. No automatic numerical retry has been scheduled.
