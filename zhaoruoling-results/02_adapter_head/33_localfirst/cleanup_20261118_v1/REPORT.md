# Approved conservative cleanup — completed, integrity PASS

Measured free-space increase: C: 2,443,292,672 bytes; D: 660,721,664 bytes; total 3,104,014,336 bytes. These are before/after drive readings; logical deleted payload totals differ slightly due to allocation and background disk activity. Free space immediately after deletion: C: 105,560,502,272 bytes; D: 120,407,760,896 bytes.

Removed only approved, explicitly checked targets:
- C: redundant synthetic validation copies, 1,056,966,400 logical bytes. One SHA-256-verified copy of each of four fixture families remains.
- C: reproducible pip cache, 1,384,247,574 logical bytes.
- D: obsolete Microsoft Graph/portable PowerShell package ZIPs and extracted packages, 432,102,615 logical bytes. Project scripts, authentication reports, provenance and release-hash records remain.
- D: three obsolete cloudfirst synthetic cache arrays, 226,492,800 logical bytes. protected_step3900.pt, metadata, state records and reports remain. No blanket removal of the cache directory was performed.

All 298 SHA-matched browser downloads have exact-path dependencies in receipts/recovery records. All were retained and rehashed after cleanup. Verification readbacks and scientific primary directories were not changed.

The three cloudfirst-validation ZIP archives remain untouched and hash-verified. Streamed ZIP-member inspection, without extraction, found:
- cloudfirst-validation-20261114.zip: 4 files; zero content hashes unique relative to the other two archives.
- cloudfirst-validation-20261114 (1).zip: 13 files; two unique-content members totaling 75,497,626 bytes relative to the other two archives.
- cloudfirst-validation-20261114 (2).zip: 202 files; 196 unique-content members totaling 13,841,508 bytes relative to the other two archives.
These are content-hash comparisons, not filenames alone. Full names and hashes are in cleanup_plan.json. No ZIP cleanup is authorized by this pass. Historical Experiment-33.zip and localfirst verification archives remain unchanged.

POST_CLEANUP_VALIDATION.json records PASS for 3677 protected file hashes, four retained fixture hashes, 298 referenced download hashes, all three validation ZIP hashes, both recovery points (2100 and 3900), Protocol v3 and all 73 frozen manifests. The 508 original artifact copies and all scientific result/checkpoint files in the protected inventory remain unchanged.

No OneDrive files were touched or hydrated. No training process was interrupted or started. No browser was launched. No staging, commit or push was performed. The existing validated continuation scripts and their recovery inventory remain unchanged.

Audit records: cleanup_plan.json contains retained fixtures, exact deletion candidates, dependency evidence, protected hashes and complete ZIP-member hashes; deletion_record.json contains actual deleted targets and drive measurements; POST_CLEANUP_VALIDATION.json contains post-cleanup integrity results. Both audit scripts and this report are new files in Ruoling's directory.