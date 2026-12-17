"""Print a compact, time-stamped environment record used as report evidence."""

from __future__ import annotations

import os
import platform
import sys
import time
from pathlib import Path

import cadquery
import huggingface_hub
import numpy
import PIL
import psutil
import pyvista
import qwen_vl_utils
import scipy
import torch
import transformers
import trimesh
import vtk


print("G2_RENDER_STUDY / ENVIRONMENT CHECK")
print("timestamp :", time.strftime("%Y-%m-%d %H:%M:%S%z"))
print("workspace :", Path(__file__).resolve().parent)
print("OS        :", platform.platform())
print("CPU       :", platform.processor(), f"logical_cores={os.cpu_count()}")
print("RAM       :", f"{psutil.virtual_memory().total / 1024**3:.2f} GiB")
print("Python    :", sys.version.split()[0], "|", sys.executable)
print("PyTorch   :", torch.__version__, "| CUDA runtime", torch.version.cuda)
print("CUDA ready:", torch.cuda.is_available(), "| device_count", torch.cuda.device_count())
if torch.cuda.is_available():
    p = torch.cuda.get_device_properties(0)
    print("GPU       :", torch.cuda.get_device_name(0), f"| VRAM {p.total_memory / 1024**3:.2f} GiB")
print("Transformers:", transformers.__version__)
print("huggingface_hub:", huggingface_hub.__version__)
print("qwen_vl_utils :", qwen_vl_utils.__file__)
print("CadQuery      :", cadquery.__version__)
print("Trimesh       :", trimesh.__version__, "| boolean engines_available:", trimesh.boolean.engines_available)
print("PyVista/VTK   :", pyvista.__version__, "/", vtk.__version__)
print("NumPy/SciPy   :", numpy.__version__, "/", scipy.__version__)
print("Pillow        :", PIL.__version__)

snapshot = Path(
    r"D:\cadreasoner_package\cadreasoner_package\data\hf_cache\hub"
    r"\models--kulibinai--cadreasoner\snapshots\f39c1a303b4dba695bb1521e774f82858a5b11fa"
)
weight = snapshot / "model.safetensors"
print("MODEL CACHE (read-only, offline)")
print("checkpoint:", "kulibinai/cadreasoner")
print("snapshot  :", snapshot)
print("config    :", (snapshot / "config.json").is_file(), "| weights bytes:", weight.stat().st_size)
