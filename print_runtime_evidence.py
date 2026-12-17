"""Print a concise, live audit of real raw G2 artifacts inside the Jupyter kernel.

This script performs no generative inference and changes no file.  Every value
printed is read at run time from artifacts/main/conditions/... .
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parent / "artifacts" / "main"
conditions = root / "conditions"
manifest = json.loads((root / "run_manifest.json").read_text(encoding="utf-8"))
print("G2 / LIVE AUDIT OF RAW EXPERIMENT ARTIFACTS")
print("captured_at :", datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S%z"))
print("raw_root    : g2_study/artifacts/main/conditions (this workspace)")
print(f"manifest    : {manifest['gpu']} | {manifest['dtype']} | seed={manifest['seed']} | greedy")
print(f"checkpoint  : {manifest['checkpoint']} | offline={manifest['offline']} | read-only")
print("-" * 88)
target = "00000093"
shows = [
    ("base_8v_native_black", "8 views, panel238, black"),
    ("views4_native_black", "4 views, panel238, black"),
    ("res_low112_black", "8 views, panel112 -> 224x448"),
]
for cond, desc in shows:
    base = conditions / cond / target
    ren = json.loads((base / "iter1" / "render.json").read_text(encoding="utf-8"))
    print(f"[{cond}] {desc} | {target}.stl | {ren['width']}x{ren['height']} | sha={ren['output_sha256'][:8]}")
    for it in (1, 2):
        d = base / f"iter{it}"
        if (d / "skipped.json").is_file():
            print(f"  iter{it}: NOT RUN - previous iteration gave no valid STL for feedback")
            continue
        g = json.loads((d / "generation.json").read_text(encoding="utf-8"))
        x = json.loads((d / "exec_result.json").read_text(encoding="utf-8"))
        m = json.loads((d / "metrics.json").read_text(encoding="utf-8"))
        if x["status"] == "ok":
            outcome = f"exec=OK -> valid_STL({x['stl_bytes']} bytes)"
        else:
            outcome = f"exec=ERROR {x.get('exception_class') or x.get('error_type')} -> stl=0 bytes"
        cd = f"{m['cd_x1000']:.6f}" if m.get("cd_x1000") is not None else "NA"
        print(f"  iter{it}: vis_tokens={g['tensor_info']['visual_tokens']} out_tokens={g['output_token_count']} chars={g['generated_chars']}")
        print(f"         -> {outcome} | CDx1000={cd} | IoU={m.get('iou')}")
print("-" * 88)
print("each generated.py is saved verbatim; failures are retained, not dropped.")
