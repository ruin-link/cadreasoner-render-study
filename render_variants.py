"""Render a target / previous prediction for one controlled setting.

Run this file in a fresh Python process, before the CUDA model is loaded in
the parent runner.  The original project is imported read-only; no original
file or weight is modified.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from configs import get_condition  # noqa: E402


PROJECT_DIR = Path(
    os.environ.get(
        "RENDER_PROJECT_DIR",
        r"D:\cadreasoner_package\cadreasoner_package\CADReasoner",
    )
)

# Same renderer mode as the verified case-5 notebook.  Rendering stays in an
# isolated process; VTK's off-screen path can be fragile after CUDA init.
os.environ.setdefault("PYVISTA_OFF_SCREEN", "true")
os.environ.setdefault("VTK_DEFAULT_RENDER_WINDOW_OFFSCREEN", "1")
os.environ.setdefault("CADREASONER_RENDER_MODE", "vtk")

sys.path.insert(0, str(PROJECT_DIR))
from visualization import Plotter as OriginalPlotter  # noqa: E402


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


class TreatmentPlotter(OriginalPlotter):
    """Original CADReasoner Plotter with only the input treatment changed."""

    def __init__(self, cfg: dict):
        # Start from the original implementation so colours, shading, VTK
        # projection/camera settings and view order stay identical.
        super().__init__(scale_gt=True, scale_pred=False)
        if self.software_render:
            raise RuntimeError(
                "This study requires the VTK renderer; software fallback would "
                "change the baseline. Check CADREASONER_RENDER_MODE."
            )
        self.cfg = cfg
        original_views = dict(self.views)
        self.views = {
            name: original_views[name]
            for name in cfg["ortho_views"]
        }
        self.view_img_size = int(cfg["view_size"])
        self.rows = int(cfg["rows"])
        self.cols = int(cfg["cols"])
        self.mesh_render_img_size = self.view_img_size * 2
        # Recreate the VTK render buffers at the treatment resolution.
        self.reload()

    @staticmethod
    def _hex_rgb(value: str) -> tuple[int, int, int]:
        value = value.lstrip("#")
        if len(value) != 6:
            raise ValueError(f"Expected #RRGGBB, got {value!r}")
        return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))

    @staticmethod
    def _empty_panels_to_black(image):
        """Original collage leaves unfilled cells white.

        For the reduced-view treatments those cells are simply not rendered;
        treating them as background (black, like every other empty area of a
        VTK panel) avoids adding white shapes that are absent from the
        baseline.  CMAP foreground pixels have R=B=0, so pure white can only
        come from those unfilled cells.
        """
        import numpy as np
        from PIL import Image

        arr = np.asarray(image, dtype=np.uint8).copy()
        white = np.all(arr == 255, axis=2)
        if white.any():
            arr[white] = 0
        return Image.fromarray(arr)

    def render_configured(self, gt_path: str, pred_path: str | None) -> tuple:
        """Return (final RGB image, raw target image, raw prediction image).

        Raw images are exactly the original renderer's green target on black
        (and, when supplied, red prediction on black).  For a non-black
        treatment background, intensities are composited over the chosen
        colour:

            alpha = max(target_green, prediction_red) / 255
            out   = bg * (1 - alpha) + (red_pred, green_target, 0)

        For black this is algebraically identical to the original R/G channel
        merge, including the yellow overlap pixels used by the 2nd iteration.
        The alpha composite changes only the background, not VTK geometry,
        camera, shading or foreground intensity.
        """
        target = self._empty_panels_to_black(
            super().get_img(gt_path, None).convert("RGB")
        )
        target_raw = target.copy()
        pred = None
        if pred_path:
            # Same call the original get_img uses for the predicted overlay.
            pred = self._empty_panels_to_black(
                self._get_img(
                    pred_path,
                    self.cmap_pred,
                    color=(255, 0, 0),
                    scale=self.scale_pred,
                ).convert("RGB")
            )

        bg = self._hex_rgb(self.cfg["background"])
        if pred is None and bg == (0, 0, 0):
            return target, target_raw, None

        import numpy as np

        t = np.asarray(target, dtype=np.float32)
        g = t[..., 1]
        if pred is None:
            r = np.zeros_like(g)
        else:
            r = np.asarray(pred, dtype=np.float32)[..., 0]
        alpha = np.maximum(r, g) / 255.0
        base = np.asarray(bg, dtype=np.float32)[None, None, :]
        rgb = np.empty((*g.shape, 3), dtype=np.float32)
        rgb[..., 0] = base[..., 0] * (1.0 - alpha) + r
        rgb[..., 1] = base[..., 1] * (1.0 - alpha) + g
        rgb[..., 2] = base[..., 2] * (1.0 - alpha)
        from PIL import Image

        final = Image.fromarray(np.clip(np.rint(rgb), 0, 255).astype(np.uint8))
        return final, target_raw, pred


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--condition", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--pred", default=None)
    parser.add_argument("--out", required=True, help="Final model-input PNG")
    parser.add_argument("--raw-target", default=None)
    parser.add_argument("--raw-pred", default=None)
    parser.add_argument("--meta", required=True)
    args = parser.parse_args()

    cfg = get_condition(args.condition)
    target = Path(args.target).resolve()
    pred = Path(args.pred).resolve() if args.pred else None
    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    plotter = TreatmentPlotter(cfg)
    final, target_raw, pred_raw = plotter.render_configured(
        str(target), str(pred) if pred else None
    )
    final.save(out)
    if args.raw_target:
        target_raw.save(args.raw_target)
    if args.raw_pred and pred_raw is not None:
        pred_raw.save(args.raw_pred)
    meta = {
        "condition": args.condition,
        "label": cfg["label"],
        "target": str(target),
        "target_sha256": sha256_file(target),
        "pred_stl": str(pred) if pred else None,
        "pred_sha256": sha256_file(pred) if pred else None,
        "output": str(out),
        "output_sha256": sha256_file(out),
        "width": final.width,
        "height": final.height,
        "mode": final.mode,
        "background": cfg["background"],
        "renderer": "PyVista/VTK, CADREASONER_RENDER_MODE=vtk",
        "ortho_views_present": [k for k in cfg["ortho_views"]],
        "isometric_views_present": ["Iso", "-Iso"],
        "rendered_view_count": len(cfg["ortho_views"]) + 2,
        "view_size": cfg["view_size"],
        "rows": cfg["rows"],
        "cols": cfg["cols"],
        "render_seconds": round(time.perf_counter() - t0, 4),
        "finished_at": time.strftime("%Y-%m-%d %H:%M:%S%z"),
    }
    Path(args.meta).write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    main()
