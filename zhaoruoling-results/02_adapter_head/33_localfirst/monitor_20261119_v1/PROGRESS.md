# Experiment 33 — persistent progress report

Updated: **2026-11-20 17:57:06 CST**. Poll interval: 30 seconds. Reporter cycle: 2230.

Worker PID **52112**: stopped. Original safety monitor PID **52440**: stopped; heartbeat age 195.3s.
Completed candidates: **33/90**. Raw: **18/18**.
Stage: **head_training**.
Current candidate: `Pretrained-H_D70_seed123_lr0.003`, update **4000/5000**.

## Raw → representation transition

Raw 18/18: 2026-11-19 23:33:06 CST.
Pretrained extraction actually started: 2026-11-19 23:33:06 CST.

## Integrity and storage

Validation records: 5793; failures: **0**.
Latest validated checkpoint: `Pretrained-H_D70_seed123_lr0.003` update 4000, SHA-256 `5bcde9ece8d07314ebe604bf27f97f13c8ead587fa6ae3ada33ee03dc82af026`.
Free space: **C: 96.71 GB; D: 95.75 GB**. Minimum reserve: 10 GB on both drives.
Safety: Original safety monitor unavailable or stale; Worker failure record exists.

## Backup status — independent of training

- awaiting-readback: 897 artifacts, 0.813 GB.
- queued: 3868 artifacts, 28.419 GB.
- remote-verified: 303 artifacts, 0.240 GB.

No browser automation, upload retry or local eviction is performed by this reporter. Backup verification is incomplete while pending counts remain.

## Completed candidates

| # | Candidate | Updates |
|---|---|---:|
| 1 | `Raw_D50_seed42_lr0.001` | 5000 |
| 2 | `Raw_D50_seed42_lr0.003` | 5000 |
| 3 | `Raw_D50_seed123_lr0.001` | 5000 |
| 4 | `Raw_D50_seed123_lr0.003` | 5000 |
| 5 | `Raw_D50_seed2026_lr0.001` | 5000 |
| 6 | `Raw_D50_seed2026_lr0.003` | 5000 |
| 7 | `Raw_D60_seed42_lr0.001` | 5000 |
| 8 | `Raw_D60_seed42_lr0.003` | 5000 |
| 9 | `Raw_D60_seed123_lr0.001` | 5000 |
| 10 | `Raw_D60_seed123_lr0.003` | 5000 |
| 11 | `Raw_D60_seed2026_lr0.001` | 5000 |
| 12 | `Raw_D60_seed2026_lr0.003` | 5000 |
| 13 | `Raw_D70_seed42_lr0.001` | 5000 |
| 14 | `Raw_D70_seed42_lr0.003` | 5000 |
| 15 | `Raw_D70_seed123_lr0.001` | 5000 |
| 16 | `Raw_D70_seed123_lr0.003` | 5000 |
| 17 | `Raw_D70_seed2026_lr0.001` | 5000 |
| 18 | `Raw_D70_seed2026_lr0.003` | 5000 |
| 19 | `Pretrained-H_D50_seed42_lr0.001` | 5000 |
| 20 | `Pretrained-H_D50_seed42_lr0.003` | 5000 |
| 21 | `Pretrained-H_D50_seed123_lr0.001` | 5000 |
| 22 | `Pretrained-H_D50_seed123_lr0.003` | 5000 |
| 23 | `Pretrained-H_D50_seed2026_lr0.001` | 5000 |
| 24 | `Pretrained-H_D50_seed2026_lr0.003` | 5000 |
| 25 | `Pretrained-H_D60_seed42_lr0.001` | 5000 |
| 26 | `Pretrained-H_D60_seed42_lr0.003` | 5000 |
| 27 | `Pretrained-H_D60_seed123_lr0.001` | 5000 |
| 28 | `Pretrained-H_D60_seed123_lr0.003` | 5000 |
| 29 | `Pretrained-H_D60_seed2026_lr0.001` | 5000 |
| 30 | `Pretrained-H_D60_seed2026_lr0.003` | 5000 |
| 31 | `Pretrained-H_D70_seed42_lr0.001` | 5000 |
| 32 | `Pretrained-H_D70_seed42_lr0.003` | 5000 |
| 33 | `Pretrained-H_D70_seed123_lr0.001` | 5000 |

Persistent records: `progress_history.jsonl` (every poll), `report_events.jsonl` (candidate/transition events), `reporter_status.json` (machine-readable latest status), and original `candidate_*.json` verification reports.

Monitoring is independent of the Codex turn. It does not automatically restart training or survive a Windows reboot. A stop or safety alert is recorded; no scientific success is declared until all 90 candidates and native final validations are complete.
