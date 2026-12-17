"""打印本机实验环境，供报告中的环境检查截图使用。"""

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


print("环境检查：运行本实验所用的软件与显卡")
print("检查时间：", time.strftime("%Y-%m-%d %H:%M:%S%z"))
print("操作系统：", platform.platform())
print("处理器  ：", platform.processor(), f"逻辑核心数={os.cpu_count()}")
print("内存    ：", f"{psutil.virtual_memory().total / 1024**3:.2f} GiB")
print("Python  ：", sys.version.split()[0], "|", sys.executable)
print("PyTorch ：", torch.__version__, "| CUDA运行时", torch.version.cuda)
print("CUDA可用：", torch.cuda.is_available(), "| 显卡数", torch.cuda.device_count())
if torch.cuda.is_available():
    p = torch.cuda.get_device_properties(0)
    print("显卡    ：", torch.cuda.get_device_name(0), f"| 显存 {p.total_memory / 1024**3:.2f} GiB")
print("Transformers：", transformers.__version__)
print("huggingface_hub：", huggingface_hub.__version__)
print("qwen_vl_utils ：", qwen_vl_utils.__file__)
print("CadQuery：", cadquery.__version__)
print("Trimesh ：", trimesh.__version__, "| 可用的布尔运算后端：", trimesh.boolean.engines_available)
print("PyVista/VTK：", pyvista.__version__, "/", vtk.__version__)
print("NumPy/SciPy：", numpy.__version__, "/", scipy.__version__)
print("Pillow  ：", PIL.__version__)

snapshot = Path(
    r"D:\cadreasoner_package\cadreasoner_package\data\hf_cache\hub"
    r"\models--kulibinai--cadreasoner\snapshots\f39c1a303b4dba695bb1521e774f82858a5b11fa"
)
weight = snapshot / "model.safetensors"
print("模型缓存（只读使用，不重新下载）")
print("模型名称：", "kulibinai/cadreasoner")
print("本地快照：", snapshot)
print("配置文件存在：", (snapshot / "config.json").is_file(), "| 权重文件大小：", weight.stat().st_size, "字节")
