# Experiment 33: registered training implementation smoke

Owner: Ruoling Zhao. Scope: approved Protocol v3, D50 only, seed 42, five arms, LRs 0.001 and 0.003, batch 128, 200 updates/candidate. No full-benchmark entry point is provided. No deployment evaluation labels are extracted or scored. No scientific ranking or settings/checkpoint promotion is permitted.

The immutable approved protocol is [EXPERIMENT_33_PROTOCOL.md](../EXPERIMENT_33_PROTOCOL.md). This run records its SHA-256 and the subsequent execution authorization without editing that protocol document. The draft's older approval wording is historical; the user explicitly approved v3 and this limited execution in the conversation.

## Execute in the existing verified CPU environment

From the repository root, after setting up the pinned environment, public source and checkpoint using the [feasibility instructions](../33_chronos2_feasibility/README.md):

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$ex33py = 'zhaoruoling-results/02_adapter_head/33_chronos2_feasibility/.venv/Scripts/python.exe'
& $ex33py -B zhaoruoling-results/02_adapter_head/33_training_smoke/33_training_smoke.py --output zhaoruoling-results/02_adapter_head/33_training_smoke/results/reproduction_01
```

A separate approved rerun must choose a fresh output name; existing result/cache directories are never overwritten. The script cannot change seeds, deployments, arms, learning rates or update budget through CLI arguments. It uses local-only loading and makes no downloads. No additional dependencies beyond the feasibility environment are needed. The original run uses `results/2026-11-07_v1/`.

## Data and isolation

The five existing recordings are verified by SHA-256. Storage readers deserialize complete requested MAT variables, but PAX is immediately sliced to the offline D50 prefix before any numerical inspection. No deployment rows are extracted as labels or scored. Source MAT datasets remain untouched. The common valid-target manifest selects 256 fit and 128 dev targets per recording with the registered integer-spacing rule. Signed wavelength scaling is delta/14; only TXP histories and delta enter inference. Targets are kept in `supervision_only.npz`, separate from feature caches. The test uses exactly the registered 1,280 fit and 640 dev samples; repeated minibatch sampling is paired across all ten candidates.

## Saved records

- `execution_authorization.json`, protocol hash, source/checkpoint/data hashes, frozen-backbone and initial-head digests.
- `data_manifest.json`, eligible-target/cache manifests, common subset identities and saved paired minibatch indices.
- Initial head states and head/optimizer checkpoints at updates 100 and 200; checkpoint reload parity checks.
- Per-update coordinate MSE and gradient norms, per-candidate validation/runtime records, dev-only raw and normalized predictions, per-recording/macro/pooled diagnostics, SVG loss curves.
- Independent scalar metric recomputation, known-angle/invalid-vector/selector tests, label/future/batch isolation checks, frozen-parameter and existing-file preservation checks.
- `diagnostic_selector_output.json` records a software selector exercise only; it is not a research winner or a benchmark hyperparameter choice.
- Result JSON, report, environment freeze and SHA-256 artifact manifest. Script/process errors save failure context and halt without retrying or changing the protocol.

`.local/` contains saved TXP-only inference inputs, full eligible-target lists and paired Random/Pretrained H/Q caches. It is ignored locally, preserved, and referenced by hashes/sizes in the result cache manifest. The existing checkpoint and environment remain in the feasibility directory and are reused unchanged. No model/feature caches, heads or other artifacts are staged automatically. Raw datasets are never copied into this directory.

Timing separates model load/verification, extraction, head updates, dev checks/checkpoint writing, and overall process work. CPU RSS is sampled every 10 ms with Windows peak working set also reported; no GPU is used. Performance numbers from this small repeated subset are implementation diagnostics, not evidence of predictive performance.
