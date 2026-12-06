# Experiment 33 final storage readiness: PASS

Date: 2026-11-08. Owner: Ruoling Zhao. Storage canary only; no training or benchmark execution.

## Retry outcome

The retry succeeded through Windows UI Automation against the existing signed-in Edge tab. The initial page's `ERR_FAILED` resolved after a normal reload. No browser cookies/tokens were extracted, no authentication was bypassed, and no global browser security settings were changed. Edge's standard `nuwildcat-my.sharepoint.com` multiple-download prompt was accepted for the requested canary downloads. Earlier missing downloads were caused by this pending prompt.

The authenticated Northwestern OneDrive web interface displayed all five exact owned canaries, one each under features/checkpoints/predictions/logs/manifests. Each was downloaded through the actual web UI to the independent local Downloads directory; no local OneDrive copy was substituted. All five downloaded SHA-256 values equal the original canary values.

All five files were rechecked as in-sync with zero modified bytes. Each online-only release reduced local allocation and cloud on-disk data to zero; reading the file rehydrated 1 MiB and preserved its SHA-256. This is a real 1-MiB canary round trip, not a claim of measured multi-GB transfer performance.

After verification, only the five ledger-owned cloud canaries, five verified downloaded files and two hash-verified browser-retry duplicates were removed. Each corresponding web folder was revisited and confirmed free of the owned canary. No unrelated download, folder or project artifact was removed. Evidence is in `canary_f8be576dee32.json`, `web_retry_evidence.json` and `web_cleanup_retry_evidence.json`.

## Capacity and quota

The authenticated Northwestern web page showed `Storage: < 0.1 GB` used out of `1 TB`, corroborating the OneDrive client display. The cloud remaining-capacity value recorded for admission is a conservative **990 GB lower bound**, not an exact byte count returned by an API. It exceeds the current 120.49 GB requirement including reserve. The displayed percentage is rounded and is not used for byte arithmetic. Evidence: `cloud_quota_retry_evidence.json`.

| Item | Decimal GB |
|---|---:|
| Projected retained artifacts | 110.49 |
| Required cloud capacity including 10 GB reserve | 120.49 |
| Conservatively admitted cloud capacity | 990.00 |
| Current C: free | 105.44 |
| Current D: free | 110.98 |
| C: additional hydrated-artifact cap | 60.00 |
| D: additional scratch cap | 8.00 |
| C: remaining at that cap | 45.44 |
| D: remaining at that cap | 102.98 |

Runtime guards retain at least 10 GB on each affected drive before allocations/explicit hydration and throughout chunked writes. Other applications can independently consume space; the guard stops on changed conditions rather than claiming an OS-level reservation.

## Configurable paths and guard implementation

- Repository: unchanged on D:.
- Artifact root: `LOCAL_ARTIFACT/OneDrive - Northwestern University\FiO-Polarization-Research\Experiment-33`. Categories retain features/checkpoints/predictions/logs/manifests and each receives run ID `2026-11-07_v1`.
- Scratch root: `LOCAL_ARTIFACT/scratch` with the same run-ID namespace.
- `EX33_ARTIFACT_ROOT` and `EX33_SCRATCH_ROOT` override defaults. Northwestern root discovery uses Windows account registration; production source/config contains no hard-coded user absolute path.
- Source/config: `../33_full_benchmark/storage.py` and `storage_config.json`. Limits: 10 GB free per drive, 60 GB local artifact residency, 8 GB scratch and 2 GB immutable shards.
- Metadata-only usage scans cover the managed run, never the whole OneDrive tree. Explicit hydration is bounded to one declared shard; already-online-only files are not unnecessarily hydrated during cache-release requests. Release requires clean sync metadata and authenticated remote evidence.
- 26 focused guard tests passed. The actual readiness gate was also exercised successfully against the completed canary/quota evidence and unchanged 73-manifest lock.
- The storage API is available for a future single-writer benchmark runner; no full-training runner has been launched. All future artifact I/O must call these guards. No existing project file was relocated as part of this test.

## Preservation and execution boundary

All 73 frozen manifests, the protocol and all 328 prior protected files retain their SHA-256 values. Existing feasibility, training-smoke and full-preparation artifact manifests still verify. The earlier pending `REPORT.md` is retained as historical status; this final report supersedes its web-access limitation.

No benchmark, head training, checkpoint migration, feature-cache migration, manifest regeneration, staging, commit or push occurred. Storage readiness passes; scientific predictive findings are not part of this canary. The current instruction authorizes no benchmark start.
