# Experiment 33: frozen Chronos-2 feasibility only

Owner: Ruoling Zhao. This directory contains a minimal extraction smoke test, not a trained output-head experiment. See [the smoke-test report](smoke_results/2026-11-07_v1/REPORT.md). The existing Experiment 31/32 files and team code are unchanged.

## Reproduce on Windows

Run from the canonical repository root, using Python 3.11 and Git. The repository's original +1 nm MAT recording must exist under `data/`. Internet access is needed only for environment/source/checkpoint installation. No credentials are needed for the public Chronos source and weights. The code verifies data, checkpoint, source, and parameter hashes and refuses to overwrite a result directory.

The original run used the commands below with `requirements-smoke.txt`; `requirements-lock.txt` additionally fixes the exact resolved transitive dependency versions. Use the lock for reproduction. The recorded `environment-lock.txt` is raw `pip freeze` provenance and includes a machine-specific source installation URI; do not install that raw freeze file. Install source using the separate immutable checkout command below instead.

```powershell
$ex33 = 'zhaoruoling-results/02_adapter_head/33_chronos2_feasibility'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -B -m venv "$ex33/.venv"
$ex33py = "$ex33/.venv/Scripts/python.exe"
& $ex33py -B -m pip install --no-cache-dir torch==2.4.1+cpu --index-url https://download.pytorch.org/whl/cpu
& $ex33py -B -m pip install --no-cache-dir -r "$ex33/requirements-lock.txt"
New-Item -ItemType Directory -Force "$ex33/.local" | Out-Null
git -c credential.helper= -c core.autocrlf=false clone --filter=blob:none --no-checkout --single-branch https://github.com/amazon-science/chronos-forecasting.git "$ex33/.local/chronos-source"
git -C "$ex33/.local/chronos-source" -c core.autocrlf=false checkout --detach 80f62c71e87fe4506fb08647ac814a82725ba45d
& $ex33py -B -m pip install --no-cache-dir --no-deps "$ex33/.local/chronos-source"
& $ex33py -B -m pip check
& $ex33py -B "$ex33/33_smoke.py" --download-only
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
& $ex33py -B "$ex33/33_smoke.py" --output "$ex33/smoke_results/reproduction_01"
```

Execute each step only after the preceding command succeeds. Skip environment/clone creation when reusing the existing verified local installation. Always choose a new output folder for a repeat. `--download-only` downloads only config.json and model.safetensors from immutable revision 29ec3766d36d6f73f0696f85560a422f50e8498c; both SHA-256 hashes must match the existing registered configuration. Normal test execution also verifies the already downloaded files and uses local-only model loading.

`preserved_tracked_files_before.json` records the 217 files present before this smoke test. An exact working-tree reproduction requires those bytes; the script deliberately fails if that preservation check differs. For future legitimate repository updates, review this preservation guard separately rather than editing historical results or bypassing it silently. The guard does not change any files.

The script extracts real H/Q hidden states, verifies native TXP forecast parity, future masking and separate-task independence, measures CPU time/RSS, and saves JSON/CSV/NPZ/provenance. No PAX variables, output heads, optimizers, full evaluation, or checkpoint updates. The test uses 64 observed rows, one output patch and three distinct 3-channel tasks. Delta lambda remains metadata at this stage.

`.venv/`, `.local/`, and Python bytecode are ignored. They hold the local CPU environment, exact public source checkout and checkpoint. Model/environment files must remain local. `artifact_sha256.json` covers the saved reviewable files, excluding itself and these ignored caches. No Git staging/commit/push is performed by the test.
