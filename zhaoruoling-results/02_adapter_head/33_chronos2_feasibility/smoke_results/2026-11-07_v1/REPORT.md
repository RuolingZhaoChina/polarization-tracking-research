# Experiment 33: Chronos-2 technical feasibility smoke test

Status: PASSED, 42 checks. Scope: extraction only; no output head, training, PAX labels, benchmark, or protocol changes. Date: 2026-11-07. Owner: Ruoling Zhao.

## Provenance and data

- Checkpoint: `amazon/chronos-2` at `29ec3766d36d6f73f0696f85560a422f50e8498c`.
- Source: `amazon-science/chronos-forecasting` at `80f62c71e87fe4506fb08647ac814a82725ba45d`; installed package version 2.3.1. All five inspected installed Chronos-2 implementation modules have identical SHA-256 hashes to the clean pinned source checkout.
- Checkpoint config SHA-256: `ef1143bfdc9c0376d9a056eefca46cb4b1ec3d0ffacd541ff56feb40fb708031`.
- Weight file SHA-256: `ddcda3c7508bf2528087723e98a20707cc04b7f370ae275a9fd88078ddba4f42`.
- Parameter SHA-256: `a862ae6ef5cc2fe4c31f8e1d4ab7b293a72895bc2c68f1676d7d476f6c278b33`; 119,477,664 parameters. Hashes/count match the existing registered frozen-Chronos configuration; the parameter digest also matches after every extraction test. Model in eval mode, all parameters frozen, no gradients.
- One real +1 nm recording: `data/100k_samples_txp_1551.5_pax_1552.5_polcon_and_fiber_1Hz.mat`, source file SHA-256 checked. Only `s1_txp`, `s2_txp`, `s3_txp` loaded; numerical tests use its first 2,048 rows. No PAX arrays loaded. SciPy reads complete requested TXP arrays before prefix slicing.
- Three 64-row contexts end at zero-based origins 1023, 1087, 2047. Each observed Stokes vector is unit-normalized; Chronos then applies its native per-channel instance normalization. Delta lambda is +1 nm metadata; it is not fed to the backbone and no concatenation/head is trained at this stage.

## Representations and native path

`Chronos2Pipeline.embed(list_of_3_by_64_contexts, context_length=64)` calls `model.encode` with one masked future patch. Each task groups S1/S2/S3 together. Distinct contexts are separate tasks/groups.

| Tensor | Per-window shape | Meaning |
|---|---|---|
| E | 3 x 6 x 768 | Final encoder states: four historical patches, REG, one masked future patch |
| H = E[:,3,:] | 3 x 768 | Final-layer state for last historical patch, covering rows t-15 through t |
| Q = E[:,5,:] | 3 x 768 | Final-layer future patch state, before native forecast projection |
| Native TXP quantiles | 3 x 21 x 16 | Forecast values after native projection and inverse normalization |

H and Q flatten separately to 2,304 features per window. Saved H/Q include a leading three-window axis. All values are finite. Token indices are zero-based. H is a patch representation, not a single observation embedding. Q represents one native 16-row output patch (t+1 through t+16), not a distinct single-step token. Both are actual hidden states; neither is a forecast value or a PAX prediction. The encoder includes masked future queries when producing H; this supplies position information but no observed future measurements.

Forward hooks verify that H matches the encoder's historical state and Q matches the input to the native output-patch projection. Projecting Q and applying native inverse normalization reconstructs all 21 quantile forecasts with maximum absolute difference 1.79e-7. The public forecasting median equals the direct native forward median exactly. Small reconstruction differences come from comparing grouped-batch extraction with single-task native inference.

## Leakage and batch checks

- Mutating all TXP observations after the first origin leaves its 64-row context unchanged and H/Q unchanged within tolerance.
- Explicitly supplying zero or extreme unknown future values with an all-zero known-value mask gives exactly identical hidden states, and equals the absent-future path.
- Running alone, reversing task order, replacing other tasks with extreme random histories, and splitting batches preserves H/Q. Largest batch comparison absolute difference: 1.07288361e-06.
- Replacing other task values causes exactly zero difference for the unchanged task. Differences from alternate batch dimensions/order are within predeclared FP32 `atol=rtol=1e-5`.
- Changing observed history changes H and Q, ruling out constant dummy readouts.
- This verifies the tested wrapper and model configuration, not all possible future pipeline code. Keep each context a separate task and keep cross-learning disabled in native forecasting comparisons; intentionally putting different windows in one group would be a different protocol.

## Runtime, memory, and caching

CPU, float32, four Torch threads; Python 3.11.9 / Torch 2.4.1+cpu. Host processor identifier is recorded in provenance. No GPU measurements.

| Measurement | Result |
|---|---:|
| Local checkpoint model loading | 0.346 s |
| First extraction, three contexts | 1.375 s |
| Warm extraction, one context, median of five | 0.187 s |
| Warm extraction, three contexts, median of three | 0.284 s |
| Sampled peak process RSS / Windows peak working set | 791.9 MiB |
| Parameter tensor bytes | 477,910,656 |
| Checkpoint files on disk | 477,931,539 bytes |
| Saved three-window NPZ, including E/contexts/native quantiles | 213,920 bytes |

Timings exclude download, imports, hashing and MAT loading. Local model-load timing benefits from the file cache warmed by checksum verification and memory-mapped safetensors; the immediate post-load RSS does not represent fully resident model memory. Peak memory includes imports, parameter hashing, extraction, and validation. RSS is sampled every 10 ms with the Windows peak working set also recorded. These small-sample timings are not full-benchmark throughput estimates.

FP32 H alone costs 9,216 bytes/window; H+Q costs 18,432 bytes/window (18 KiB). H+Q for 24,000 windows is 421.875 MiB, and for one million windows 17.17 GiB, before metadata or compression. Full six-token states cost three times H+Q and are unnecessary for routine H/Q caches. Do not assume FP16 accuracy without an additional check. Use separate cache keys containing data/prefix hash, origin and context length, normalization, checkpoint/source versions, channel grouping, query count/mask, and dtype. Delta lambda and training labels should be separate metadata; no PAX values belong in backbone feature caches. Include H/Q selection and flatten order S1,S2,S3 in downstream metadata.

Ignored local cache sizes are in `local_cache_sizes.json`; checkpoint/environment/source are kept under this directory and are not proposed model assets for Git. No full representation cache was built.

## Preservation and interpretation

All 217 pre-existing tracked files match the before-run SHA-256 manifest. Existing historical experiments and local archives were not changed. Only this new personal feasibility directory was created. Nothing staged, committed or pushed.

Both H and Q are technically accessible and validated for the approved frozen-representation study. Q remains a patch-level representation. This test provides no evidence of PAX prediction quality, cross-wavelength transfer, head training behavior, or long-context/GPU performance. No design or benchmark settings were altered. Stop here for Ruoling's review before training.

See `checks.csv`, `results.json`, `provenance.json`, `representations.npz`, `environment-lock.txt`, `tracked_file_preservation.json`, and `cache_estimates.csv` for detailed records.
