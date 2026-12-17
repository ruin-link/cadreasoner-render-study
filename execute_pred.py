"""Execute one generated CadQuery program in an isolated process.

The acceptance contract mirrors the original CADReasoner utility:
the program is exec'd, ``r.val()`` must yield a CadQuery shape with more than
two faces, and that shape is exported to STL.  Unlike the original helper we
run in a child process so a crash, bad syntax or hang is recorded as a failed
generation instead of stopping the whole experiment.
"""

from __future__ import annotations

import json
import sys
import time
import traceback
from pathlib import Path


def main() -> None:
    source_path = Path(sys.argv[1]).resolve()
    stl_path = Path(sys.argv[2]).resolve()
    result_path = Path(sys.argv[3]).resolve()
    started = time.time()
    result = {
        "status": "error",
        "error_type": None,
        "exception_class": None,
        "message": None,
        "traceback_tail": None,
        "stl_exists": False,
        "stl_bytes": 0,
        "seconds": None,
    }
    t0 = time.perf_counter()
    try:
        source = source_path.read_text(encoding="utf-8")
        if not source.strip():
            result["error_type"] = "empty_generation"
            raise RuntimeError("Generated program is empty.")
        compiled = compile(source, str(source_path.name), "exec")
        namespace: dict = {}
        exec(compiled, namespace)
        if "r" not in namespace:
            result["error_type"] = "missing_result_variable"
            raise KeyError("Generated program did not define result variable 'r'.")
        workload = namespace["r"]
        compound = workload.val() if hasattr(workload, "val") else workload
        faces = compound.Faces()
        if len(faces) <= 2:
            result["error_type"] = "degenerate_cad_shape"
            raise ValueError(f"Result shape has only {len(faces)} faces (need > 2).")
        compound.export(str(stl_path), tolerance=0.001, angularTolerance=0.1)
        if not stl_path.is_file() or stl_path.stat().st_size == 0:
            result["error_type"] = "missing_stl_after_export"
            raise RuntimeError("CadQuery export returned without a non-empty STL.")
        result["status"] = "ok"
        result["faces_in_compound"] = len(faces)
    except SyntaxError as exc:
        result["error_type"] = result["error_type"] or "syntax_error"
        result["exception_class"] = type(exc).__name__
        result["message"] = f"{type(exc).__name__}: {exc}"
        result["traceback_tail"] = traceback.format_exc()[-3000:]
    except BaseException as exc:  # also record SystemExit/KeyboardInterrupt from generated code
        result["error_type"] = result["error_type"] or "runtime_error"
        result["exception_class"] = type(exc).__name__
        result["message"] = f"{type(exc).__name__}: {exc}"
        result["traceback_tail"] = traceback.format_exc()[-3000:]
    result["seconds"] = round(time.perf_counter() - t0, 4)
    result["started_unix"] = started
    result["finished_at"] = time.strftime("%Y-%m-%d %H:%M:%S%z")
    if stl_path.is_file():
        result["stl_exists"] = True
        result["stl_bytes"] = stl_path.stat().st_size
    elif result["status"] == "ok":
        # Defensive: status ok requires a real file.
        result["status"] = "error"
        result["error_type"] = "missing_stl_after_export"
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
