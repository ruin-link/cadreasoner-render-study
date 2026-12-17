"""打印几段已保存的实验记录，供 JupyterLab 中的运行记录截图使用。

脚本只读取 artifacts/main 下的 JSON，不会重新生成程序，也不会改动任何文件。
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

here = Path(__file__).resolve().parent
root = here / "artifacts" / "main"
pointer = here / "结果位置.txt"
if not root.is_dir() and pointer.is_file():
    # 为截图复制到临时Notebook目录时，用它找到真正的运行结果
    root = Path(pointer.read_text(encoding="utf-8").strip())
conditions = root / "conditions"
run_info = json.loads((root / "run_manifest.json").read_text(encoding="utf-8"))

print("实验运行记录（从已保存的结果文件中读取）")
print("打印时间：", datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S%z"))
print("结果目录：artifacts/main/conditions")
print(f"运行设置：{run_info['gpu']} | 权重精度 {run_info['dtype']} | 随机种子 {run_info['seed']} | 贪心解码")
print(f"模型权重：{run_info['checkpoint']}（离线加载，只读使用）")
print("-" * 84)

target = "00000093"
shown = [
    ("base_8v_native_black", "默认：8个视角，单格238，黑底"),
    ("views4_native_black", "只画4个视角，其余同默认"),
    ("res_low112_black", "低分辨率：单格112，拼图224x448"),
]

for cond, title in shown:
    folder = conditions / cond / target
    pic = json.loads((folder / "iter1" / "render.json").read_text(encoding="utf-8"))
    print(f"[{title}] 目标{target}.stl | 输入图{pic['width']}x{pic['height']} | 哈希{pic['output_sha256'][:8]}")
    for it in (1, 2):
        d = folder / f"iter{it}"
        if (d / "skipped.json").is_file():
            print(f"  第{it}轮：未运行（上一轮没有生成有效STL，无法做几何反馈）")
            continue
        gen = json.loads((d / "generation.json").read_text(encoding="utf-8"))
        exe = json.loads((d / "exec_result.json").read_text(encoding="utf-8"))
        met = json.loads((d / "metrics.json").read_text(encoding="utf-8"))
        if exe["status"] == "ok":
            result = f"执行成功，STL={exe['stl_bytes']}字节"
        else:
            result = f"执行失败（{exe.get('exception_class') or exe.get('error_type')}），未生成STL"
        cd = f"{met['cd_x1000']:.6f}" if met.get("cd_x1000") is not None else "无法计算"
        print(f"  第{it}轮：视觉token={gen['tensor_info']['visual_tokens']}，生成token={gen['output_token_count']}，生成字符={gen['generated_chars']}")
        print(f"          {result} | CDx1000={cd} | IoU={met.get('iou')}")
print("-" * 84)
print("生成的.py按原样保存；执行失败的记录也保留在结果中。")
