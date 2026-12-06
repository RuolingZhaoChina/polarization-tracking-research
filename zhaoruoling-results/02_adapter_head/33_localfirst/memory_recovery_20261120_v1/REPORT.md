# Memory pressure diagnosis and cooperative pause

System pressure was sustained: six samples over 25 seconds all had <1 GiB available RAM; five had <0.5 GiB. Earlier samples were 97.8?98.9% physical usage. Physical RAM totals 15.71 GiB. A brief recovery to 0.76 GiB coincided with increased pagefile occupancy; it did not establish stable headroom.

Initial system commitment: 38,331,727,872 / 46,938,316,800 bytes (35.70 / 43.72 GiB), about 81.7%. Pagefile size: 28 GiB; measured occupancy approximately 4.5?5.0 GiB during this audit. Commit exhaustion was not yet imminent, but physical-memory pressure and paging risk were severe.

Largest initial resident consumers: Experiment 33 PID 52112 ~4.00 GiB; LeSearch PID 5864 ~0.83 GiB; Edge PID 37864 ~0.50 GiB; MuMu PID 43464 ~0.48 GiB. MuMu had ~5.69 GiB private commitment; Code PID 40040 had ~3.10 GiB private commitment despite a very small resident set. Private commitment is not resident RAM; these counters must not be added as if they were distinct physical allocations. Worker private commitment stayed around 1.92 GiB while its resident mapped working set fluctuated. These observations do not establish a worker heap leak or a single root-cause application.

Under the user's conditional authorization, the watcher waited for the next newly saved checkpoint, Pretrained-H_D70_seed123_lr0.003/step4000.pt, to pass independent metrics, native reload parity and head-change checks, then verified SHA-256 and wrote the worker's existing PAUSE_REQUESTED control file. No process was killed, suspended or sent a signal. The worker raised its own SafetyError: Operator pause.

Checkpoint4000 SHA-256: 5bcde9ece8d07314ebe604bf27f97f13c8ead587fa6ae3ada33ee03dc82af026. The checkpoint includes head_state_dict, optimizer_state_dict and Torch/NumPy/Python RNG fields. These keys were inspected through the checkpoint ZIP/pickle metadata without importing Torch into critically low RAM; native reload validation had already passed. The next checkpoint-based update is 4001.

The failure/recovery record preserves three in-flight update records (4001?4003); the next attempted update4004 encountered the pause. These are not a saved later checkpoint and must not be counted twice on recovery. All 33 completed candidates, selections, existing artifacts, the Pretrained feature cache, earlier recovery points, Protocol v3 and the 73 manifests remain untouched.

Training is cooperatively stopped, but PID52112 may remain alive during or after shutdown and retain memory. FINAL_MEMORY_STATUS.json records actual process state; stale progress.status=running is not evidence of ongoing training. Do not launch another worker or assume its memory was released. No forced cleanup or automatic restart is authorized by this report.

Safest next action: leave the pause in place, let the user free memory from applications they choose, and verify stable multi-GiB physical headroom before any approved recovery. No application was closed on the user's behalf; no model, budget, precision, optimizer or protocol settings were changed. Further process-lifecycle diagnosis, if needed, must remain non-destructive.
