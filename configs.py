"""Experiment configuration for the G2 rendering study.

The model checkpoint and the original code under D:\\cadreasoner_package are
kept read-only.  This module only defines input-rendering treatment levels.
"""

from __future__ import annotations

from copy import deepcopy


# The original Plotter builds a 4 x 2 canvas.  All percentages / resolutions
# below refer to that source-level baseline, not to a claim from the paper.
BASELINE = {
    "label": "基线：8视角 / 原生238 / 黑底",
    "factor": "baseline",
    "level": "baseline",
    "checkpoint": "kulibinai/cadreasoner",
    # Plotter.view_img_size for each small panel before the processor.
    "view_size": 238,
    # Qwen2-VL processor target (the original init_model uses 14*17*2,
    # 14*17*4 = 476 x 952).
    "resized_width": 476,
    "resized_height": 952,
    "rows": 4,
    "cols": 2,
    # Original order in Plotter.views: -Z, +Z, +Y, -Y, +X, -X.
    # Two isometric views (Iso, -Iso) are always appended by Plotter._get_img.
    "ortho_views": ["-Z", "+Z", "+Y", "-Y", "+X", "-X"],
    # Background colour of the actual RGB image handed to the processor.
    "background": "#000000",
}


def _variant(name: str, label: str, factor: str, level: str, **changes: object) -> dict:
    cfg = deepcopy(BASELINE)
    cfg.update(changes)
    cfg.update(name=name, label=label, factor=factor, level=level)
    return cfg


CONDITIONS: dict[str, dict] = {}

CONDITIONS["base_8v_native_black"] = _variant(
    "base_8v_native_black",
    "基线：8视角 / 原生238 / 黑底",
    "baseline",
    "baseline",
)

# --- Factor 1: number of rendered views -------------------------------------
# The output canvas stays 476 x 952 with the original 4 x 2 grid.  Panels that
# are not rendered remain black background.  This isolates viewpoint coverage
# from the number of input pixels / visual tokens.
CONDITIONS["views4_native_black"] = _variant(
    "views4_native_black",
    "视角数=4：-Z,+Z,Iso,-Iso / 黑底",
    "views",
    "4",
    ortho_views=["-Z", "+Z"],
)
CONDITIONS["views2_native_black"] = _variant(
    "views2_native_black",
    "视角数=2：Iso,-Iso / 黑底",
    "views",
    "2",
    ortho_views=[],
)

# --- Factor 2: effective input resolution ----------------------------------
# Both the native panel render size and the processor target are changed
# together, so the model really receives fewer / more visual tokens.  Sizes
# respect the 28-pixel (14 x spatial_merge_size 2) token alignment.
CONDITIONS["res_low112_black"] = _variant(
    "res_low112_black",
    "低分辨率：每格112 / 输入224×448 / 黑底",
    "resolution",
    "low_112",
    view_size=112,
    resized_width=224,
    resized_height=448,
)
CONDITIONS["res_high336_black"] = _variant(
    "res_high336_black",
    "高分辨率：每格336 / 输入672×1344 / 黑底",
    "resolution",
    "high_336",
    view_size=336,
    resized_width=672,
    resized_height=1344,
)

# --- Factor 3: background colour -------------------------------------------
# The VTK foreground shading is rendered exactly as in the baseline.  For a
# non-black background, the foreground intensity is alpha-composited on the
# chosen background colour (details in render_variants.py).
CONDITIONS["bg_white"] = _variant(
    "bg_white",
    "背景=白色 / 其余同基线",
    "background",
    "white",
    background="#FFFFFF",
)
CONDITIONS["bg_gray"] = _variant(
    "bg_gray",
    "背景=中灰 / 其余同基线",
    "background",
    "gray",
    background="#808080",
)

CONDITION_ORDER = [
    "base_8v_native_black",
    "views4_native_black",
    "views2_native_black",
    "res_low112_black",
    "res_high336_black",
    "bg_white",
    "bg_gray",
]

assert set(CONDITION_ORDER) == set(CONDITIONS)


def get_condition(name: str) -> dict:
    return deepcopy(CONDITIONS[name])

