"""Aggregate raw G2 run artifacts into auditable CSV tables and JSON.

No result is imputed.  Failed generations remain failures; CD/IoU are missing
whenever the official functions could not compute them.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path


HERE = Path(__file__).resolve().parent


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8-sig")
        return
    fields = list(rows[0].keys())
    for row in rows[1:]:
        for k in row:
            if k not in fields:
                fields.append(k)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def median_or_none(values):
    return statistics.median(values) if values else None


def mean_or_none(values):
    return statistics.fmean(values) if values else None


def round_or_none(value, ndigits=6):
    return None if value is None else round(float(value), ndigits)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--outroot", default=str(HERE / "artifacts" / "main"))
    p.add_argument("--tables", default=str(HERE / "tables"))
    args = p.parse_args()
    root = Path(args.outroot).resolve()
    outdir = Path(args.tables).resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    import sys

    sys.path.insert(0, str(HERE))
    from configs import CONDITIONS, CONDITION_ORDER

    per_iter: list[dict] = []
    skipped: list[dict] = []
    for cond in CONDITION_ORDER:
        base = root / "conditions" / cond
        if not base.is_dir():
            continue
        for target_dir in sorted(p for p in base.iterdir() if p.is_dir()):
            for it_dir in sorted(target_dir.glob("iter*"), key=lambda q: int(q.name[4:])):
                if not it_dir.is_dir():
                    continue
                iteration = int(it_dir.name[4:])
                if (it_dir / "skipped.json").is_file():
                    rec = read_json(it_dir / "skipped.json")
                    skipped.append(rec)
                    continue
                if not (it_dir / "done.json").is_file():
                    continue
                done = read_json(it_dir / "done.json")
                gen = read_json(it_dir / "generation.json") if (it_dir / "generation.json").is_file() else {}
                exe = read_json(it_dir / "exec_result.json") if (it_dir / "exec_result.json").is_file() else {}
                met = read_json(it_dir / "metrics.json") if (it_dir / "metrics.json").is_file() else {}
                rend = read_json(it_dir / "render.json") if (it_dir / "render.json").is_file() else {}
                ti = gen.get("tensor_info", {})
                max_tokens = gen.get("max_new_tokens")
                out_tokens = gen.get("output_token_count")
                hit_budget = bool(out_tokens is not None and max_tokens is not None and out_tokens >= max_tokens)
                per_iter.append({
                    "condition": cond,
                    "label": CONDITIONS[cond]["label"],
                    "factor": CONDITIONS[cond]["factor"],
                    "level": CONDITIONS[cond]["level"],
                    "target": target_dir.name,
                    "iteration": iteration,
                    "run_dir": str(it_dir.relative_to(root)),
                    "generation_status": gen.get("status", "missing_metadata"),
                    "output_tokens": out_tokens,
                    "hit_token_budget": hit_budget,
                    "generated_chars": gen.get("generated_chars"),
                    "generation_seconds": gen.get("generation_seconds"),
                    "peak_allocated_gib": gen.get("peak_allocated_gib"),
                    "visual_tokens": ti.get("visual_tokens"),
                    "input_tensor_shape": str(ti.get("pixel_values_shape")),
                    "image_grid_thw": str(ti.get("image_grid_thw")),
                    "input_width": rend.get("width"),
                    "input_height": rend.get("height"),
                    "rendered_view_count": rend.get("rendered_view_count"),
                    "background": rend.get("background"),
                    "render_seconds": rend.get("render_seconds"),
                    "execution_status": exe.get("status"),
                    "error_type": met.get("error_type", exe.get("error_type")),
                    "exception_class": exe.get("exception_class"),
                    "exception_message": exe.get("message"),
                    "execution_ok": bool(exe.get("status") == "ok" and met.get("execution_ok")),
                    "mesh_valid": bool(met.get("mesh_valid")),
                    "vertices": met.get("vertices"),
                    "faces": met.get("faces"),
                    "stl_bytes": met.get("stl_bytes"),
                    "watertight": met.get("watertight"),
                    "volume": met.get("volume"),
                    "area": met.get("area"),
                    "execution_seconds": exe.get("seconds"),
                    "cd_raw": met.get("cd_raw"),
                    "cd_x1000": met.get("cd_x1000"),
                    "iou": met.get("iou"),
                    "iou_available": met.get("iou") is not None,
                    "metric_seconds": met.get("metric_seconds"),
                    "total_seconds": done.get("total_seconds"),
                })

    write_csv(outdir / "per_iteration.csv", per_iter)
    write_csv(outdir / "skipped_iterations.csv", skipped)

    agg: list[dict] = []
    groups = defaultdict(list)
    for row in per_iter:
        groups[(row["condition"], row["iteration"])].append(row)
    for cond in CONDITION_ORDER:
        for iteration in (1, 2):
            rows = groups.get((cond, iteration), [])
            if not rows:
                continue
            n = len(rows)
            generated_ok = [r for r in rows if r["generation_status"] == "ok"]
            exec_ok = [r for r in rows if r["execution_ok"]]
            valid = [r for r in rows if r["mesh_valid"]]
            cds = [r["cd_x1000"] for r in rows if r["cd_x1000"] is not None]
            ious = [r["iou"] for r in rows if r["iou"] is not None]
            peaks = [r["peak_allocated_gib"] for r in rows if r["peak_allocated_gib"] is not None]
            gen_secs = [r["generation_seconds"] for r in rows if r["generation_seconds"] is not None]
            failures = Counter((r["error_type"] or "ok") for r in rows)
            agg.append({
                "condition": cond,
                "label": CONDITIONS[cond]["label"],
                "factor": CONDITIONS[cond]["factor"],
                "level": CONDITIONS[cond]["level"],
                "iteration": iteration,
                "N_attempted": n,
                "N_generation_ok": len(generated_ok),
                "N_executable": len(exec_ok),
                "executable_rate": round(len(exec_ok) / n, 6),
                "N_valid_mesh": len(valid),
                "valid_mesh_rate": round(len(valid) / n, 6),
                "N_cd": len(cds),
                "cd_median_x1000": round_or_none(median_or_none(cds)),
                "cd_mean_x1000": round_or_none(mean_or_none(cds)),
                "cd_min_x1000": round_or_none(min(cds) if cds else None),
                "cd_max_x1000": round_or_none(max(cds) if cds else None),
                "N_iou": len(ious),
                "iou_mean": round_or_none(mean_or_none(ious)),
                "N_hit_token_budget": sum(r["hit_token_budget"] for r in rows),
                "output_tokens_median": round_or_none(median_or_none([r["output_tokens"] for r in rows if r["output_tokens"] is not None]), 1),
                "output_tokens_mean": round_or_none(mean_or_none([r["output_tokens"] for r in rows if r["output_tokens"] is not None]), 1),
                "generation_seconds_mean": round_or_none(mean_or_none(gen_secs), 3),
                "peak_allocated_gib_max": round_or_none(max(peaks) if peaks else None, 4),
                "failure_counts": "; ".join(f"{k}={v}" for k, v in sorted(failures.items())),
            })
    write_csv(outdir / "aggregate.csv", agg)
    (outdir / "aggregate.json").write_text(json.dumps(agg, ensure_ascii=False, indent=2), encoding="utf-8")

    # Per-sample iteration-1 -> iteration-2 paired transition, only where both
    # rows exist.  This makes invalid outputs explicit rather than silently
    # dropping samples from a geometric-refinement comparison.
    by_key = {(r["condition"], r["target"], r["iteration"]): r for r in per_iter}
    paired: list[dict] = []
    for cond in CONDITION_ORDER:
        targets = sorted({r["target"] for r in per_iter if r["condition"] == cond})
        for target in targets:
            a = by_key.get((cond, target, 1))
            b = by_key.get((cond, target, 2))
            if not a:
                continue
            paired.append({
                "condition": cond,
                "target": target,
                "iter1_execution_ok": a["execution_ok"],
                "iter1_mesh_valid": a["mesh_valid"],
                "iter1_cd_x1000": a["cd_x1000"],
                "iter2_attempted": b is not None,
                "iter2_execution_ok": b["execution_ok"] if b else None,
                "iter2_mesh_valid": b["mesh_valid"] if b else None,
                "iter2_cd_x1000": b["cd_x1000"] if b else None,
                "delta_cd_x1000_iter2_minus_iter1": (
                    b["cd_x1000"] - a["cd_x1000"]
                    if b and a["cd_x1000"] is not None and b["cd_x1000"] is not None
                    else None
                ),
                "both_valid": bool(a["mesh_valid"] and b and b["mesh_valid"]),
            })
    write_csv(outdir / "paired_by_target.csv", paired)

    print("Raw per-iteration rows:", len(per_iter), "skipped:", len(skipped))
    print("\nAGGREGATE (all CD values are official x1000 scale; N is the denominator):")
    for a in agg:
        print(
            f"{a['condition']:26} iter{a['iteration']}  N={a['N_attempted']:2} "
            f"exec={a['N_executable']:2}/{a['N_attempted']:2} valid={a['N_valid_mesh']:2} "
            f"Ncd={a['N_cd']:2} CDmed={str(round(a['cd_median_x1000'],4) if a['cd_median_x1000'] is not None else None):>9} "
            f"CDmean={str(round(a['cd_mean_x1000'],4) if a['cd_mean_x1000'] is not None else None):>9} "
            f"budget={a['N_hit_token_budget']:2} {a['failure_counts']}"
        )


if __name__ == "__main__":
    main()
