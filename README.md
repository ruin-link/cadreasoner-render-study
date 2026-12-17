# CADReasoner 渲染质量对照实验

这是《机器学习与深度学习》课程报告的实验代码、汇总结果和报告初稿。选题是方向一（工业造型设计）里的 G2：看渲染图质量怎样影响视觉语言模型写 CAD 程序。

我固定同一个训练好的 CADReasoner（Qwen2-VL 2B）图像单模态权重，不再训练，也不改原仓库代码。只改送入模型的视角、有效分辨率或背景，然后看生成的 CadQuery 程序能不能执行、几何 Chamfer Distance（CD）怎么变，以及第二轮反馈还有没有用。

仓库只放我自己新增的脚本、汇总表、图源、报告初稿和说明，不放课程原始工程、模型权重、课程 STL、他人结果或带本机账户路径的原始日志。

## 主要结果

用课程包里的 11 个本地 STL 试了 7 种条件。CD 是原 `evaluate.py` 在归一化网格上每件采 8192 点的双向平方 Chamfer，再乘 1000。下表是中位数，只统计成功算出 CD 的件。

| 条件 | 第一轮可执行且有效 / 11 | 第一轮 CD×10³ 中位数 | 第二轮有效 / 进入第二轮数 | 第二轮 CD×10³ 中位数 |
|---|---:|---:|---:|---:|
| 默认：8 视角、单格 238、黑底 | 11 | 0.1717 | 11/11 | 0.1636 |
| 4 视角 | 7 | 21.9639 | 6/7 | 30.6815 |
| 2 视角 | 8 | 64.4122 | 5/8 | 109.3335 |
| 低分辨率 224×448，128 token | 8 | 110.6101 | 6/8 | 136.3464 |
| 高分辨率 672×1344，1152 token | 9 | 59.0358 | 8/9 | 48.1487 |
| 白底 `#FFFFFF` | 8 | 4.0596 | 8/8 | 4.0067 |
| 中灰底 `#808080` | 11 | 0.2169 | 11/11 | 0.2099 |

看结果时要注意几件事：

- 默认设置两轮都是 11/11，但配对后只有件 0 变好（0.174904→0.163580，约 −6.47%），其余 10 件 CD 没变。逐字节比较源码，11 对里 10 对两轮生成的代码完全一样。
- 少画视角或改分辨率后，有些程序还是能跑，但 CD 大了几十到几百倍；也有直接报错、得到退化形状或写到 1200 token 上限后括号没闭合的。
- 高分辨率不是越高越好。第一轮多数能执行，但 CD 中位数约是默认的 344 倍。第二轮中位数从 59.04 降到 48.15，看着像变好，其实是因为中等误差的件 10002 第二轮失败退出了统计。9 个能配对的件里 0 个变好、5 个不变、3 个变差、1 个失败，均值反而从 57.10 升到 65.33。
- 白底只有 8/11 能执行，CD 中位数约 4.06，比黑底差很多。中灰底 11 件都能执行，但件 30000 的 CD 为 2.4203，约是自己的默认值 0.2032 的 11.9 倍，所以只看中位数会漏掉问题。
- IoU 这次全部算不出来。环境里 Trimesh 4.5.3 的布尔后端是空集合，缺少 `manifold3d` 或 Blender，原函数返回 `None`。我没有填 0，也没有用别的数代替。

每个条件的完整数值在 `tables/per_iteration.csv`、`tables/aggregate.csv`、`tables/paired_by_target.csv`，报告第 8 节说明了分母、配对方向和局限。

## 文件说明

| 路径 | 作用 |
|---|---|
| `configs.py` | 7 种条件的视点、单格尺寸、处理器尺寸、背景色和模型名 |
| `render_variants.py` | 只读继承原 Plotter，改视角、尺寸或底色，输出实际送入模型的 PNG |
| `run_conditions.py` | 离线加载权重，用贪心解码跑两轮，保存源码、STL、日志和指标 |
| `execute_pred.py` | 开子进程运行生成代码，按原 `r.val()`、面数>2、导出 STL 的规则检查 |
| `summarize_results.py` | 从原始 JSON 汇总成表，失败的也保留 |
| `check_environment.py` | 打印版本、显卡和模型缓存，报告图2在 Jupyter 里运行的就是它 |
| `show_run_records.py` | 打印三组已保存的结果，报告图4在 Jupyter 里运行的就是它 |
| `make_figures.py` | 画结构图、输入对照图和统计图；不生成或改写浏览器截图 |
| `build_report.py` | 把汇总表里的实测数写进 11 节 DOCX 初稿 |
| `tables/` | 最终的逐轮、聚合和配对结果 CSV/JSON |
| `report/` | 报告初稿 DOCX、图源、目录页码和 Word 分页检查记录 |

完整交付包里另有 `artifacts/main/` 原始记录和 `artifacts/lab_notes/` 截图原图，公开仓库没有上传这些大文件。

## 环境

- Windows 10 x64，Python 3.11.17，课程环境 `D:\cadreasoner_env\python.exe`
- NVIDIA GeForce RTX 3060 12 GiB，驱动 536.23
- PyTorch 2.8.0+cu128，Transformers 4.50.3，huggingface_hub 0.34.4，qwen_vl_utils 0.0.10
- CadQuery 2.5.2，Trimesh 4.5.3，PyVista 0.46.3，VTK 9.5.2，NumPy 2.2.0，SciPy 1.14.1，Pillow 11.3.0

核心依赖在 `requirements.txt`。CUDA 版 PyTorch 要按自己显卡的 CUDA 版本从官方索引安装。画图和生成报告还要 Matplotlib 与 python-docx。

## 运行前准备

1. 从 CADReasoner 官方仓库或课程部署包获取原工程，本仓库没有再分发原始文件。需要原 `visualization.py`、`evaluate.py`、`utils.py`、`train_group.py`、`dataset.py`。
2. 从 Hugging Face 下载 [`kulibinai/cadreasoner`](https://huggingface.co/kulibinai/cadreasoner) 权重，按本机缓存的方式放置，或在 `run_conditions.py` 顶部改本地快照路径。模型权重不在仓库里。
3. 准备自己的 `.stl` 目标。课程数据和原论文数据遵循各自许可，没有随仓库分发。

## 复现

```powershell
$py = 'D:\cadreasoner_env\python.exe'
$orig = 'D:\cadreasoner_package\cadreasoner_package\CADReasoner'
$cache = 'D:\cadreasoner_package\cadreasoner_package\data\hf_cache'
$env:RENDER_PROJECT_DIR = $orig
$env:RENDER_HF_CACHE_ROOT = $cache

& $py run_conditions.py `
  --conditions base_8v_native_black views4_native_black views2_native_black `
               res_low112_black res_high336_black bg_white bg_gray `
  --targets 'D:\path\to\00000093.stl' 'D:\path\to\other.stl' `
  --outroot artifacts\main

& $py summarize_results.py --outroot artifacts\main --tables tables
```

所有条件固定同一个检查点、BF16、贪心解码 `do_sample=False`、batch=1、seed=42、最多 1200 个新 token、上一轮源码只取前 1200 个字符、最多两轮、执行超时 60 秒。第一轮没能导出有效 STL 的，不跑第二轮，也不算进第二轮的分母。脚本能断点续跑。权重、显卡或库版本不同，生成结果可能不一样，请以自己机器重跑的数来写。

## 输入条件的定义

- **默认**：8 个视点（6 个正交加 2 个等轴测），单格 238，拼成 4×2 的 476×952，黑底；处理器实际给模型 578 个视觉 token。
- **少画视角**：画布大小和 578 个视觉 token 都不变，只减少实际画的视点，空格保持黑色。4 视角是 −Z、+Z、Iso、−Iso；2 视角只留 Iso、−Iso。
- **改有效分辨率**：单格和处理器目标一起改。低档单格 112，拼图 224×448，实测 128 个视觉 token；高档单格 336，拼图 672×1344，实测 1152 个；默认 578 个。
- **换背景**：不改变 VTK 前景的明暗、相机和光照，只换底色 `B`。用 `alpha=max(R_pred,G_gt)/255` 作为前景覆盖比例，输出 `B*(1-alpha)+(R_pred,G_gt,0)`。黑底时就是原来的红绿合并。这里改的是真正送入处理器的 RGB 底色，不是直接改 VTK 清屏色，边缘混合可能略有不同。

## 截图与适用范围

- `report/assets/fig2_environment.png`、`fig4_run_log.png` 是在本机 `http://localhost:8888` 的 JupyterLab 中实际运行两个小脚本后截下的 Edge 浏览器画面，只裁掉下方被通知挡住的空白，没有重绘界面。原始未裁图和实际跑过的 Notebook 在完整交付包的 `artifacts/lab_notes/`。
- 图1是核对权重头部和代码后画的结构图；图3是把实际输入 PNG 排在一起；图5、图6由汇总 CSV 画出。它们不是现场截图。
- 报告 DOCX 已在 Microsoft Word 中实际分页检查，结果见 `report/word_layout_check.json`。
- 样本只有课程包里的 11 个本地件，演示数据是否独立于预训练语料无法确认。实验只做固定权重推理、一个检查点、贪心单候选、两轮，没有重新训练，也没有跑原论文的大规模基准。这些结果只能当小样本尝试。

## 引用

1. Kabisov S, Kirichuk V, Volkov A, et al. CADReasoner: Iterative Program Editing for CAD Reverse Engineering. Findings of CVPR 2026. arXiv:2603.29847. https://arxiv.org/abs/2603.29847
2. Wang P, Bai S, Tan S, et al. Qwen2-VL: Enhancing Vision-Language Model's Perception of the World at Any Resolution. arXiv:2409.12191, 2024.

## 许可

我新增的代码使用 MIT License，见 `LICENSE`。模型、数据集和 CadQuery、Trimesh、PyVista 等第三方库遵循各自许可，本仓库没有再分发。
