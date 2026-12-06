"""Chronos-2 feasibility only: no PAX labels, head training, or benchmark."""
from pathlib import Path
import argparse, csv, hashlib, importlib.metadata, json, os, platform, statistics
import subprocess, sys, threading, time, traceback, urllib.request

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
SOURCE_REV = "80f62c71e87fe4506fb08647ac814a82725ba45d"
for key, val in {"HF_HOME": str(BASE / ".local/hf"), "HF_HUB_DISABLE_TELEMETRY": "1",
                 "TOKENIZERS_PARALLELISM": "false", "PYTHONDONTWRITEBYTECODE": "1"}.items():
    os.environ[key] = val

def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def dump(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8")

def git(*args, cwd=ROOT):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()

def download(config, destination):
    destination.mkdir(parents=True, exist_ok=True)
    for name, expected in config["checkpoint_files_sha256"].items():
        target = destination / name
        if not target.exists():
            partial = target.with_suffix(target.suffix + ".part")
            if partial.exists():
                raise RuntimeError(f"Incomplete download exists: {partial}; review before retry")
            url = f"https://huggingface.co/{config['checkpoint_repo']}/resolve/{config['checkpoint_revision']}/{name}"
            print(f"Downloading immutable {name}", flush=True)
            count, next_log = 0, 32 * 1024**2
            with urllib.request.urlopen(url, timeout=120) as response, partial.open("xb") as out:
                while block := response.read(1024**2):
                    out.write(block)
                    count += len(block)
                    if count >= next_log:
                        print(f"  {count / 1024**2:.0f} MiB", flush=True)
                        next_log += 32 * 1024**2
            if sha(partial) != expected:
                raise RuntimeError(f"CHECKSUM FAILED: {name}")
            partial.rename(target)
        if sha(target) != expected:
            raise RuntimeError(f"CHECKSUM FAILED: {name}")
        print(f"Verified {name}: {expected}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download-only", action="store_true")
    parser.add_argument("--output", type=Path, default=BASE / "smoke_results/2026-11-07_v1")
    args = parser.parse_args()
    registration = ROOT / "evanliang-results/configs/frozen_chronos_vs_drift_v1.json"
    config = json.loads(registration.read_text(encoding="utf-8"))
    checkpoint = BASE / ".local/checkpoint"
    download(config, checkpoint)
    if args.download_only:
        return
    output = args.output.resolve()
    if not output.is_relative_to(BASE):
        raise ValueError("Results must remain within this personal feasibility directory")
    output.mkdir(parents=True, exist_ok=False)
    checks, result = [], {"status": "running"}
    try:
        import numpy as np
        import psutil
        import torch
        from scipy.io import loadmat
        from chronos import Chronos2Pipeline
        import chronos
        os.environ["HF_HUB_OFFLINE"] = "1"
        torch.set_num_threads(4)
        torch.set_num_interop_threads(1)
        torch.manual_seed(33)
        process = psutil.Process()
        peak = {"rss": process.memory_info().rss}
        stop = threading.Event()
        def sampler():
            while not stop.wait(0.01):
                peak["rss"] = max(peak["rss"], process.memory_info().rss)
        thread = threading.Thread(target=sampler, daemon=True)
        thread.start()
        rss_initial = process.memory_info().rss
        def check(name, passed, **details):
            checks.append({"check": name, "passed": bool(passed), **details})
            print(f"{'PASS' if passed else 'FAIL'} {name}: {details}", flush=True)
            if not passed:
                raise AssertionError(name)
        def close(name, a, b):
            error = float((a - b).abs().max())
            check(name, a.shape == b.shape and torch.allclose(a, b, atol=1e-5, rtol=1e-5),
                  max_abs_error=error, atol=1e-5, rtol=1e-5)
        source = BASE / ".local/chronos-source"
        check("source_revision", git("rev-parse", "HEAD", cwd=source) == SOURCE_REV)
        check("source_worktree_clean", git("status", "--porcelain", cwd=source) == "")
        installed = Path(chronos.__file__).parent
        source_hashes = {}
        for rel in ("chronos2/model.py", "chronos2/pipeline.py", "chronos2/dataset.py", "chronos2/config.py", "chronos2/layers.py"):
            source_hashes[rel] = {"source": sha(source / "src/chronos" / rel), "installed": sha(installed / rel)}
            check("installed_source_" + rel, source_hashes[rel]["source"] == source_hashes[rel]["installed"])
        t0 = time.perf_counter()
        pipeline = Chronos2Pipeline.from_pretrained(str(checkpoint), device_map="cpu", torch_dtype=torch.float32, local_files_only=True)
        model = pipeline.model.eval()
        model.requires_grad_(False)
        load_seconds = time.perf_counter() - t0
        rss_loaded = process.memory_info().rss
        def parameter_hash():
            h = hashlib.sha256()
            for name, p in model.named_parameters():
                h.update(name.encode())
                h.update(p.detach().float().cpu().contiguous().numpy().tobytes())
            return h.hexdigest()
        digest = parameter_hash()
        count = sum(p.numel() for p in model.parameters())
        check("parameter_count", count == config["parameters"], count=count)
        check("parameter_digest", digest == config["parameter_sha256"], sha256=digest)
        check("frozen_eval", not model.training and all(not p.requires_grad for p in model.parameters()))
        record = config["known_recordings"][0]
        mat = ROOT / "data" / record["recording"]
        check("recording_sha256", sha(mat) == record["source_sha256"])
        variables = ["s1_txp", "s2_txp", "s3_txp"]
        data = loadmat(mat, variable_names=variables)
        txp = np.column_stack([data[v].reshape(-1) for v in variables])[:2048].astype(np.float32)
        norms = np.linalg.norm(txp, axis=1, keepdims=True)
        check("valid_txp_prefix", np.isfinite(txp).all() and (norms > 1e-8).all(), shape=list(txp.shape))
        txp = txp / norms
        origins = [1023, 1087, 2047]
        contexts = [torch.from_numpy(txp[t - 63:t + 1].T.copy()) for t in origins]
        def embed(items, batch_size=9):
            return pipeline.embed(items, batch_size=batch_size, context_length=64)[0]
        with torch.no_grad():
            t0 = time.perf_counter()
            embeds = embed(contexts)
            first_batch_seconds = time.perf_counter() - t0
            E = torch.stack(embeds)
            check("embedding_shape", list(E.shape) == [3, 3, 6, 768], shape=list(E.shape))
            check("finite_embeddings", torch.isfinite(E).all())
            H, Q = E[:, :, 3, :], E[:, :, 5, :]
            check("H_Q_shapes", list(H.shape) == list(Q.shape) == [3, 3, 768])
            ctx = contexts[0]
            group = torch.zeros(3, dtype=torch.long)
            enc, loc_scale, future_mask, patches = model.encode(context=ctx, group_ids=group, num_output_patches=1)
            check("token_layout", patches == 4 and model.chronos_config.use_reg_token and enc[0].shape[1] == 6,
                  history_patches=patches, H_index=3, REG_index=4, Q_index=5, output_patch_size=model.chronos_config.output_patch_size)
            check("no_known_future", torch.count_nonzero(future_mask) == 0)
            close("public_embed_equals_encode", E[0], enc[0])
            capture = {}
            def enc_hook(module, inputs, output):
                capture["encoder"] = output[0].detach().clone()
            def projection_hook(module, inputs):
                capture["projection_input"] = inputs[0].detach().clone()
            hooks = [model.encoder.register_forward_hook(enc_hook), model.output_patch_embedding.register_forward_pre_hook(projection_hook)]
            try:
                native = model(context=ctx, group_ids=group, num_output_patches=1)
            finally:
                for hook in hooks:
                    hook.remove()
            close("H_native_encoder", H[0], capture["encoder"][:, 3, :])
            close("Q_native_encoder", Q[0], capture["encoder"][:, 5, :])
            close("Q_native_projection_input", Q[0][:, None, :], capture["projection_input"])
            projected = model.output_patch_embedding(Q[0][:, None, :])
            quantiles = projected.reshape(3, 1, 21, 16).permute(0, 2, 1, 3).reshape(3, 21 * 16)
            quantiles = model.instance_norm.inverse(quantiles, loc_scale).reshape(3, 21, 16)
            close("Q_reconstructs_native_quantiles", quantiles, native.quantile_preds)
            check("native_quantiles_shape_finite", list(quantiles.shape) == [3, 21, 16] and torch.isfinite(quantiles).all())
            public_q, public_point = pipeline.predict_quantiles([ctx], prediction_length=16, quantile_levels=[0.5], context_length=64, batch_size=3, cross_learning=False)
            median_index = list(model.chronos_config.quantiles).index(0.5)
            close("public_native_median_parity", public_point[0], native.quantile_preds[:, median_index, :])
            # Test 1: modifying observations beyond t cannot alter sliced context.
            changed = txp.copy()
            rng = np.random.default_rng(33)
            changed[origins[0] + 1:] = rng.normal(size=changed[origins[0] + 1:].shape)
            unchanged_history = torch.from_numpy(changed[origins[0]-63:origins[0]+1].T.copy())
            check("future_mutation_history_identical", torch.equal(unchanged_history, ctx))
            future_e = embed([unchanged_history], 3)[0]
            close("future_observations_invariant_H", H[0], future_e[:, 3, :])
            close("future_observations_invariant_Q", Q[0], future_e[:, 5, :])
            # Test 2: unknown future covariates must be masked before embedding.
            unknown = torch.zeros(3, 16)
            future_zeros = model.encode(context=ctx, group_ids=group, future_covariates=unknown, future_covariates_mask=unknown)[0][0]
            future_extreme = model.encode(context=ctx, group_ids=group, future_covariates=torch.full_like(unknown, 1e6), future_covariates_mask=unknown)[0][0]
            close("unknown_future_zero_equals_absent", enc[0], future_zeros)
            close("unknown_future_values_invariant", future_zeros, future_extreme)
            for label, candidate in [
                ("alone", embed([ctx], 3)[0]),
                ("reordered", embed(list(reversed(contexts)), 9)[2]),
                ("other_tasks_mutated", embed([ctx, torch.randn_like(ctx)*100, torch.randn_like(ctx)*100], 9)[0]),
                ("separate_batches", embed(contexts, 3)[0]),
            ]:
                close("batch_independence_" + label + "_H", H[0], candidate[:, 3, :])
                close("batch_independence_" + label + "_Q", Q[0], candidate[:, 5, :])
            altered = ctx.clone()
            altered[:, -8:] *= -1
            sensitive = embed([altered], 3)[0]
            check("history_sensitivity_H", float((sensitive[:, 3, :] - H[0]).abs().max()) > 1e-4)
            check("history_sensitivity_Q", float((sensitive[:, 5, :] - Q[0]).abs().max()) > 1e-4)
            times = {}
            for name, items, repeats in [("warm_single", [ctx], 5), ("warm_three_tasks", contexts, 3)]:
                values = []
                for _ in range(repeats):
                    t0 = time.perf_counter()
                    embed(items)
                    values.append(time.perf_counter() - t0)
                times[name] = {"seconds": values, "median_seconds": statistics.median(values), "tasks": len(items)}
        check("parameter_digest_unchanged", parameter_hash() == digest)
        check("no_parameter_gradients", all(p.grad is None for p in model.parameters()))
        baseline = json.loads((BASE / "preserved_tracked_files_before.json").read_text(encoding="utf-8"))
        # Accept the manifest's mapping format, fail if any prior tracked bytes changed.
        if "files" in baseline:
            baseline = baseline["files"]
        preserved = {p: sha(ROOT / p) == expected for p, expected in baseline.items()}
        check("existing_tracked_files_unchanged", all(preserved.values()), count=len(preserved))
        dump(output / "tracked_file_preservation.json", preserved)
        stop.set()
        thread.join()
        memory = {"rss_initial_bytes": rss_initial, "rss_after_model_load_bytes": rss_loaded,
                  "sampled_peak_rss_bytes": peak["rss"], "final_rss_bytes": process.memory_info().rss,
                  "windows_peak_wset_bytes": getattr(process.memory_info(), "peak_wset", None),
                  "sampling_interval_seconds": 0.01, "parameter_bytes": sum(p.numel()*p.element_size() for p in model.parameters())}
        cache_rows = []
        for n in [1, 3, 10000, 24000, 1000000]:
            cache_rows.append({"windows": n, "H_float32_bytes": n*3*768*4, "H_and_Q_float32_bytes": n*2*3*768*4,
                               "all_six_tokens_float32_bytes": n*3*6*768*4})
        with (output / "cache_estimates.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=cache_rows[0].keys()); writer.writeheader(); writer.writerows(cache_rows)
        np.savez_compressed(output / "representations.npz", H=H.numpy(), Q=Q.numpy(), all_tokens=E.numpy(),
                            native_quantiles=native.quantile_preds.numpy(), contexts=torch.stack(contexts).numpy(), origins=np.array(origins))
        freeze = subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True)
        (output / "environment-lock.txt").write_text(freeze, encoding="utf-8")
        provenance = {"source_revision": SOURCE_REV, "source_version": importlib.metadata.version("chronos-forecasting"),
                      "installed_source_hashes": source_hashes, "checkpoint_repo": config["checkpoint_repo"],
                      "checkpoint_revision": config["checkpoint_revision"], "checkpoint_files_sha256": config["checkpoint_files_sha256"],
                      "parameter_sha256": digest, "registration_file": registration.relative_to(ROOT).as_posix(),
                      "registration_sha256": sha(registration), "recording": mat.relative_to(ROOT).as_posix(),
                      "recording_sha256": sha(mat), "variables_read": variables, "prefix_rows": 2048,
                      "origins_zero_based": origins, "context_length": 64, "delta_lambda_nm_metadata": 1,
                      "PAX_read": False, "training": False, "device": "cpu", "dtype": "float32", "torch_threads": 4,
                      "torch_version": torch.__version__, "python": platform.python_version(), "platform": platform.platform(),
                      "processor": platform.processor(), "git_head": git("rev-parse", "HEAD"),
                      "script_sha256": sha(__file__), "tolerances": {"atol": 1e-5, "rtol": 1e-5},
                      "window_normalization": "unit Stokes per historical row; native per-channel instance normalization internally"}
        dump(output / "provenance.json", provenance)
        result.update(status="passed", checks_passed=len(checks), shapes={"all_tokens": list(E.shape), "H": list(H.shape), "Q": list(Q.shape)},
                      timing={"model_load_seconds": load_seconds, "first_three_task_embed_seconds": first_batch_seconds, **times},
                      memory=memory, cache_artifact_bytes=(output / "representations.npz").stat().st_size,
                      checkpoint_disk_bytes=sum(p.stat().st_size for p in checkpoint.iterdir() if p.is_file()))
    except Exception:
        result.update(status="failed", traceback=traceback.format_exc())
        raise
    finally:
        dump(output / "checks.json", checks)
        dump(output / "results.json", result)
        if checks:
            with (output / "checks.csv").open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=["check", "passed", "details"])
                writer.writeheader()
                writer.writerows({"check": c["check"], "passed": c["passed"], "details": json.dumps({k:v for k,v in c.items() if k not in ("check","passed")})} for c in checks)
    print(json.dumps(result, indent=2), flush=True)

if __name__ == "__main__":
    main()
