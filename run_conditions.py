"""Run the frozen CADReasoner checkpoint under controlled render conditions.

This is an inference-only study.  The original project/weights are read-only.
Every generated program is saved verbatim, executed in an isolated process,
and evaluated with the original CADReasoner metric implementation.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--conditions", nargs="+", required=True)
    p.add_argument("--targets", nargs="+", required=True, help="Absolute STL paths")
    p.add_argument("--outroot", default=str(HERE / "artifacts" / "main"))
    p.add_argument("--max-new-tokens", type=int, default=1200)
    p.add_argument("--max-code-chars", type=int, default=1200)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mesh-timeout", type=int, default=60)
    p.add_argument("--max-iters", type=int, default=2)
    return p.parse_args()


ARGS = parse_args()

PACKAGE_ROOT = Path(
    os.environ.get("RENDER_PACKAGE_ROOT", r"D:\cadreasoner_package\cadreasoner_package")
)
PROJECT_DIR = Path(os.environ.get("RENDER_PROJECT_DIR", str(PACKAGE_ROOT / "CADReasoner")))
HF_CACHE_ROOT = Path(os.environ.get("RENDER_HF_CACHE_ROOT", str(PACKAGE_ROOT / "data" / "hf_cache")))
HF_HUB_CACHE = HF_CACHE_ROOT / "hub"
CHECKPOINT = "kulibinai/cadreasoner"
_MODEL_REPO_CACHE = HF_HUB_CACHE / "models--kulibinai--cadreasoner"
_ref_main = _MODEL_REPO_CACHE / "refs" / "main"
MODEL_SNAPSHOT = (
    _MODEL_REPO_CACHE / "snapshots" / _ref_main.read_text(encoding="utf-8").strip()
)
if not (MODEL_SNAPSHOT / "config.json").is_file():
    raise FileNotFoundError(f"Offline CADReasoner snapshot is missing: {MODEL_SNAPSHOT}")

# Resolve only local files.  No download / network call is needed by this run.
os.environ["HF_HOME"] = str(HF_CACHE_ROOT)
os.environ["HF_HUB_CACHE"] = str(HF_HUB_CACHE)
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["TRANSFORMERS_CACHE"] = str(HF_CACHE_ROOT / "transformers")
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["PYTHONIOENCODING"] = "utf-8"
os.environ["PYTHONUTF8"] = "1"
os.environ["CADREASONER_MAX_CODE_LEN"] = str(ARGS.max_new_tokens)

from configs import CONDITION_ORDER, get_condition  # noqa: E402


def now() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S%z")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def append_event(event: dict) -> None:
    event = {"timestamp": now(), **event}
    with open(Path(ARGS.outroot) / "run_log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")
        f.flush()
    print("[G2]", json.dumps(event, ensure_ascii=False), flush=True)


def run_captured(
    cmd: list[str],
    cwd: Path,
    timeout: int,
    stdout_path: Path | None = None,
    stderr_path: Path | None = None,
) -> tuple[int | None, str, str, float, bool]:
    """Run child process; returns code, stdout, stderr, seconds, timed_out."""
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            env=env,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=timeout,
        )
        code, out, err, timed_out = proc.returncode, proc.stdout, proc.stderr, False
    except subprocess.TimeoutExpired as exc:
        code, timed_out = None, True
        out = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        err += f"\n[G2 harness] process exceeded {timeout}s timeout and was killed."
    secs = round(time.perf_counter() - t0, 4)
    if stdout_path:
        stdout_path.write_text(out, encoding="utf-8")
    if stderr_path:
        stderr_path.write_text(err, encoding="utf-8")
    return code, out, err, secs, timed_out


def original_metric_module():
    path = PROJECT_DIR / "evaluate.py"
    spec = importlib.util.spec_from_file_location("cadreasoner_original_evaluate", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def mesh_stats_and_metrics(target: Path, stl: Path, exec_result: dict, seed: int, evalm):
    import numpy as np
    import trimesh

    info = {
        "execution_ok": exec_result.get("status") == "ok",
        "error_type": exec_result.get("error_type"),
        "exception_class": exec_result.get("exception_class"),
        "mesh_read_ok": False,
        "mesh_valid": False,
        "vertices": None,
        "faces": None,
        "watertight": None,
        "is_volume": None,
        "volume": None,
        "area": None,
        "bounds": None,
        "stl_bytes": stl.stat().st_size if stl.is_file() else 0,
        "cd_raw": None,
        "cd_x1000": None,
        "iou": None,
        "metric_seconds": None,
    }
    if not info["execution_ok"] or not stl.is_file():
        info["error_type"] = info["error_type"] or "stl_missing"
        return info
    try:
        mesh = trimesh.load_mesh(str(stl), process=False)
        info["mesh_read_ok"] = True
        info["vertices"] = int(len(mesh.vertices))
        info["faces"] = int(len(mesh.faces))
        info["watertight"] = bool(mesh.is_watertight)
        info["is_volume"] = bool(mesh.is_volume)
        info["volume"] = float(mesh.volume)
        info["area"] = float(mesh.area)
        info["bounds"] = np.asarray(mesh.bounds, dtype=float).tolist()
        info["mesh_valid"] = bool(
            info["faces"] > 0
            and info["vertices"] > 0
            and np.isfinite(info["volume"])
            and abs(info["volume"]) > 1e-12
            and np.isfinite(info["area"])
            and info["area"] > 1e-12
        )
        if not info["mesh_valid"]:
            info["error_type"] = "degenerate_stl"
            return info
    except Exception as exc:
        info["error_type"] = "stl_load_error"
        info["mesh_error"] = f"{type(exc).__name__}: {exc}"
        return info

    # Original normalization + official metric functions.  Seed numpy first
    # because trimesh surface sampling uses numpy's global RNG.
    t0 = time.perf_counter()
    np.random.seed(seed)
    official = evalm.compute_cd_iou((str(target), str(stl)))
    info["metric_seconds"] = round(time.perf_counter() - t0, 4)
    info["cd_raw"] = None if official["cd"] is None else float(official["cd"])
    info["cd_x1000"] = None if info["cd_raw"] is None else float(info["cd_raw"] * 1000.0)
    info["iou"] = None if official["iou"] is None else float(official["iou"])
    if info["cd_raw"] is None:
        info["error_type"] = "metric_cd_error"
    return info


def load_processor(cfg: dict):
    from transformers import AutoProcessor

    return AutoProcessor.from_pretrained(
        str(MODEL_SNAPSHOT),
        resized_width=int(cfg["resized_width"]),
        resized_height=int(cfg["resized_height"]),
        padding_side="left",
        trust_remote_code=True,
        use_fast=True,
        local_files_only=True,
    )


def load_model():
    import torch
    from transformers import Qwen2VLForConditionalGeneration

    model = Qwen2VLForConditionalGeneration.from_pretrained(
        str(MODEL_SNAPSHOT),
        torch_dtype=torch.bfloat16,
        attn_implementation="sdpa",
        trust_remote_code=True,
        local_files_only=True,
    ).cuda()
    model.eval()
    return model


def generation_tensors_info(inputs, processor) -> dict:
    import torch

    info = {}
    if "input_ids" in inputs:
        info["input_ids_shape"] = list(inputs["input_ids"].shape)
    if "pixel_values" in inputs:
        info["pixel_values_shape"] = list(inputs["pixel_values"].shape)
        info["pixel_values_dtype"] = str(inputs["pixel_values"].dtype)
    if "image_grid_thw" in inputs:
        grid = inputs["image_grid_thw"].detach().cpu()
        info["image_grid_thw"] = grid.tolist()
        merge = int(getattr(processor.image_processor, "merge_size", 2))
        info["merge_size"] = merge
        info["visual_tokens"] = int(grid.prod(dim=-1).sum().item() // (merge * merge))
    return info


def main() -> None:
    import numpy as np
    import torch
    from PIL import Image
    from qwen_vl_utils import process_vision_info

    for name in ARGS.conditions:
        if name not in CONDITION_ORDER:
            raise SystemExit(f"Unknown condition {name!r}; choose from {CONDITION_ORDER}")
    targets = [Path(t).resolve() for t in ARGS.targets]
    for t in targets:
        if not t.is_file():
            raise SystemExit(f"Target STL not found: {t}")
    outroot = Path(ARGS.outroot).resolve()
    outroot.mkdir(parents=True, exist_ok=True)

    evalm = original_metric_module()
    torch.manual_seed(ARGS.seed)
    np.random.seed(ARGS.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(ARGS.seed)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False

    versions = {
        "timestamp": now(),
        "argv": sys.argv,
        "hostname": platform.node(),
        "platform": platform.platform(),
        "python": sys.version,
        "executable": sys.executable,
        "torch": torch.__version__,
        "torch_cuda": torch.version.cuda,
        "cuda_available": torch.cuda.is_available(),
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "vram_gib": round(torch.cuda.get_device_properties(0).total_memory / 1024**3, 3)
        if torch.cuda.is_available()
        else None,
        "seed": ARGS.seed,
        "decoding": "greedy (do_sample=False)",
        "max_new_tokens": ARGS.max_new_tokens,
        "max_previous_code_chars": ARGS.max_code_chars,
        "batch_size": 1,
        "dtype": "bfloat16",
        "max_iters": ARGS.max_iters,
        "mesh_timeout_seconds": ARGS.mesh_timeout,
        "checkpoint": CHECKPOINT,
        "model_snapshot_read_only": str(MODEL_SNAPSHOT),
        "package_root": str(PACKAGE_ROOT),
        "project_dir": str(PROJECT_DIR),
        "hf_hub_cache": str(HF_HUB_CACHE),
        "offline": True,
        "conditions": {name: get_condition(name) for name in ARGS.conditions},
        "targets": [{"path": str(t), "sha256": sha256_file(t), "bytes": t.stat().st_size} for t in targets],
        "script_sha256": {
            fn: sha256_file(HERE / fn)
            for fn in ["configs.py", "render_variants.py", "run_conditions.py", "execute_pred.py"]
        },
    }
    manifest_path = outroot / "run_manifest.json"
    if manifest_path.exists():
        # Keep earlier manifest(s) of resumed invocations without overwriting.
        suffix = datetime.now().strftime("%Y%m%d_%H%M%S")
        manifest_path.rename(outroot / f"run_manifest_{suffix}.json")
    write_json(manifest_path, versions)
    append_event({"event": "run_start", "outroot": str(outroot), "conditions": ARGS.conditions, "targets": [t.name for t in targets]})

    tload = time.perf_counter()
    try:
        model = load_model()
    except Exception as exc:
        append_event({"event": "model_load_failed", "error": f"{type(exc).__name__}: {exc}", "trace": traceback.format_exc()[-4000:]})
        raise
    load_seconds = round(time.perf_counter() - tload, 3)
    append_event({"event": "model_loaded", "seconds": load_seconds, "gpu": versions["gpu"]})

    processors: dict[str, object] = {}
    try:
        for cond_name in ARGS.conditions:
            cfg = get_condition(cond_name)
            processor = processors.get(cond_name)
            if processor is None:
                processor = load_processor(cfg)
                processors[cond_name] = processor
            for target in targets:
                state = {"previous_ok": True}
                for iteration in range(1, ARGS.max_iters + 1):
                    run_dir = outroot / "conditions" / cond_name / target.stem / f"iter{iteration}"
                    run_dir.mkdir(parents=True, exist_ok=True)
                    if (run_dir / "done.json").is_file():
                        done_old = json.loads((run_dir / "done.json").read_text(encoding="utf-8"))
                        append_event({"event": "skip_complete", "condition": cond_name, "target": target.stem, "iter": iteration})
                        state["previous_ok"] = bool(done_old.get("execution_ok"))
                        if not state["previous_ok"]:
                            break
                        continue
                    if iteration > 1 and not state["previous_ok"]:
                        write_json(run_dir / "skipped.json", {
                            "condition": cond_name, "target": target.stem, "iter": iteration,
                            "status": "not_run_previous_iteration_failed",
                            "reason": "No valid previous prediction mesh/program was available for geometric feedback.",
                            "timestamp": now(),
                        })
                        append_event({"event": "iter_skipped", "condition": cond_name, "target": target.stem, "iter": iteration})
                        break
                    try:
                        result = run_one(model, processor, cfg, cond_name, target, iteration, run_dir, evalm)
                        state["previous_ok"] = bool(result.get("execution_ok"))
                    except Exception as exc:
                        append_event({"event": "unhandled_iteration_error", "condition": cond_name, "target": target.stem, "iter": iteration, "error": f"{type(exc).__name__}: {exc}", "trace": traceback.format_exc()[-5000:]})
                        state["previous_ok"] = False
                        # Stop this target/condition chain; other conditions can still proceed.
                        torch.cuda.empty_cache()
                        break
    finally:
        append_event({"event": "run_end", "outroot": str(outroot), "timestamp": now()})


def run_one(model, processor, cfg, cond_name, target, iteration, run_dir, evalm) -> dict:
    import torch
    from PIL import Image
    from qwen_vl_utils import process_vision_info

    started = now()
    t_all = time.perf_counter()
    previous_dir = run_dir.parent / f"iter{iteration-1}"
    previous_py = previous_dir / "generated.py" if iteration > 1 else None
    previous_stl = previous_dir / "pred.stl" if iteration > 1 else None

    # 1) Fresh VTK subprocess: render the actual image handed to the model.
    input_png = run_dir / "input.png"
    cmd = [
        sys.executable,
        str(HERE / "render_variants.py"),
        "--condition", cond_name,
        "--target", str(target),
        "--out", str(input_png),
        "--raw-target", str(run_dir / "raw_target.png"),
        "--meta", str(run_dir / "render.json"),
    ]
    if iteration > 1:
        cmd += ["--pred", str(previous_stl), "--raw-pred", str(run_dir / "raw_pred.png")]
    code, out, err, secs, timed_out = run_captured(
        cmd, HERE, 180, run_dir / "render_stdout.txt", run_dir / "render_stderr.txt"
    )
    if timed_out or code != 0 or not input_png.is_file():
        raise RuntimeError(f"Renderer failed (code={code}, timed_out={timed_out}): {err[-2000:]}")
    render_meta = json.loads((run_dir / "render.json").read_text(encoding="utf-8"))
    append_event({"event": "rendered", "condition": cond_name, "target": target.stem, "iter": iteration, "seconds": secs, "size": [render_meta["width"], render_meta["height"]], "sha256": render_meta["output_sha256"][:16]})

    # 2) Build the exact CADReasoner chat input.  Iteration 1 starts with the
    # original dataset's default image-only prefix; iteration 2 adds the
    # previous generated program, truncated as in the original dataset code.
    if iteration == 1:
        previous_code = "import cadquery as cq\n"
        prompt_mode = "initial_prefix"
    else:
        previous_code = previous_py.read_text(encoding="utf-8")[: ARGS.max_code_chars]
        prompt_mode = "previous_generated_code_truncated"
    pil_image = Image.open(input_png).convert("RGB")
    messages = [[
        {"role": "user", "content": [
            {"type": "image", "image": pil_image},
            {"type": "text", "text": previous_code},
        ]}
    ]]
    texts = [processor.apply_chat_template(msg, tokenize=False, add_generation_prompt=True) for msg in messages]
    vision_inputs, _video_inputs = process_vision_info(messages)
    inputs = processor(text=texts, images=vision_inputs, return_tensors="pt", padding=True)
    tensor_info = generation_tensors_info(inputs, processor)
    inputs = inputs.to(model.device)

    # 3) Greedy generation only.  Reset seed for every call.
    torch.manual_seed(ARGS.seed)
    torch.cuda.manual_seed_all(ARGS.seed)
    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()
    torch.cuda.synchronize()
    tg0 = time.perf_counter()
    gen_error = None
    generated_text = None
    output_token_count = None
    try:
        with torch.no_grad():
            generated_ids = model.generate(
                **inputs,
                max_new_tokens=ARGS.max_new_tokens,
                do_sample=False,
            )
        generated_ids_trimmed = [out_ids[len(in_ids):] for in_ids, out_ids in zip(inputs["input_ids"], generated_ids)]
        output_token_count = int(sum(len(ids) for ids in generated_ids_trimmed))
        decoded = processor.batch_decode(
            generated_ids_trimmed,
            skip_special_tokens=True,
            clean_up_tokenization_spaces=False,
        )
        generated_text = decoded[0]
    except Exception as exc:
        gen_error = f"{type(exc).__name__}: {exc}"
    torch.cuda.synchronize()
    gen_seconds = round(time.perf_counter() - tg0, 4)
    peak_alloc = round(torch.cuda.max_memory_allocated() / 1024**3, 4)
    peak_reserved = round(torch.cuda.max_memory_reserved() / 1024**3, 4)
    gen_meta = {
        "condition": cond_name,
        "label": cfg["label"],
        "target": target.name,
        "iteration": iteration,
        "status": "error" if gen_error else "ok",
        "generation_error": gen_error,
        "prompt_mode": prompt_mode,
        "previous_code_chars_fed": len(previous_code),
        "max_new_tokens": ARGS.max_new_tokens,
        "do_sample": False,
        "seed": ARGS.seed,
        "generated_chars": len(generated_text) if generated_text is not None else 0,
        "output_token_count": output_token_count,
        "generation_seconds": gen_seconds,
        "peak_allocated_gib": peak_alloc,
        "peak_reserved_gib": peak_reserved,
        "tensor_info": tensor_info,
        "processor_resized_width": int(cfg["resized_width"]),
        "processor_resized_height": int(cfg["resized_height"]),
        "input_sha256": sha256_file(input_png),
        "prompt_text_actual": texts[0],
        "started_at": started,
        "finished_at": now(),
    }
    write_json(run_dir / "generation.json", gen_meta)
    append_event({"event": "generated", "condition": cond_name, "target": target.stem, "iter": iteration, "status": gen_meta["status"], "seconds": gen_seconds, "generated_chars": gen_meta["generated_chars"], "output_tokens": output_token_count, "visual_tokens": tensor_info.get("visual_tokens"), "peak_allocated_GiB": peak_alloc, "generation_error": gen_error})
    if gen_error:
        write_json(run_dir / "done.json", {"condition": cond_name, "target": target.stem, "iter": iteration, "status": "generation_failed", "execution_ok": False, "started_at": started, "finished_at": now()})
        raise RuntimeError(f"Generation failed: {gen_error}")

    generated_py = run_dir / "generated.py"
    generated_py.write_text(generated_text, encoding="utf-8")

    # 4) Isolated execution into STL.
    pred_stl = run_dir / "pred.stl"
    exec_result_path = run_dir / "exec_result.json"
    for stale in (pred_stl, exec_result_path):
        if stale.exists():
            stale.unlink()
    cmd = [sys.executable, str(HERE / "execute_pred.py"), str(generated_py), str(pred_stl), str(exec_result_path)]
    code, out, err, exec_secs, timed_out = run_captured(
        cmd, run_dir, ARGS.mesh_timeout, run_dir / "execute_stdout.txt", run_dir / "execute_stderr.txt"
    )
    if exec_result_path.is_file():
        exec_result = json.loads(exec_result_path.read_text(encoding="utf-8"))
    else:
        exec_result = {"status": "error", "error_type": "timeout" if timed_out else "executor_process_error",
                       "exception_class": None, "message": f"child returncode={code}", "seconds": exec_secs}
    if timed_out:
        exec_result.update(status="error", error_type="timeout", message=f"Execution exceeded {ARGS.mesh_timeout}s.")
        # A timed-out child may have partially written an STL; it is not a valid success.
        if pred_stl.exists():
            pred_stl.unlink()
    exec_result["child_returncode"] = code
    exec_result["harness_seconds"] = exec_secs
    write_json(exec_result_path, exec_result)
    append_event({"event": "executed", "condition": cond_name, "target": target.stem, "iter": iteration, "status": exec_result.get("status"), "error_type": exec_result.get("error_type"), "exception_class": exec_result.get("exception_class"), "seconds": exec_result.get("seconds", exec_secs), "stl_bytes": pred_stl.stat().st_size if pred_stl.is_file() else 0})

    # 5) Mesh sanity + original official CD/IoU functions on success.
    metrics = mesh_stats_and_metrics(target, pred_stl, exec_result, ARGS.seed, evalm)
    metrics.update({
        "condition": cond_name,
        "target": target.name,
        "iteration": iteration,
        "official_metric_definition": "CADReasoner evaluate.py: normalized meshes, 8192 samples/cloud, symmetric squared Chamfer, reported x1000; IoU via mesh boolean if available",
        "metric_seed": ARGS.seed,
    })
    write_json(run_dir / "metrics.json", metrics)
    append_event({"event": "evaluated", "condition": cond_name, "target": target.stem, "iter": iteration, "mesh_valid": metrics["mesh_valid"], "vertices": metrics["vertices"], "faces": metrics["faces"], "watertight": metrics["watertight"], "cd_x1000": metrics["cd_x1000"], "iou": metrics["iou"], "error_type": metrics["error_type"]})

    total_seconds = round(time.perf_counter() - t_all, 4)
    done = {
        "condition": cond_name,
        "target": target.stem,
        "iter": iteration,
        "status": "ok" if metrics["mesh_valid"] and metrics["cd_raw"] is not None else "completed_with_failed_or_invalid_output",
        "execution_ok": bool(exec_result.get("status") == "ok"),
        "mesh_valid": metrics["mesh_valid"],
        "cd_raw": metrics["cd_raw"],
        "cd_x1000": metrics["cd_x1000"],
        "iou": metrics["iou"],
        "generation_seconds": gen_seconds,
        "execution_seconds": exec_result.get("seconds", exec_secs),
        "metric_seconds": metrics["metric_seconds"],
        "total_seconds": total_seconds,
        "started_at": started,
        "finished_at": now(),
    }
    write_json(run_dir / "done.json", done)
    append_event({"event": "iteration_done", **done})
    return done


if __name__ == "__main__":
    main()
