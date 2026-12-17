# G2 · CADReasoner rendering-quality ablation

本仓库是《机器学习与深度学习》课程报告方向一 **G2「多视角渲染质量对视觉语言模型生成 CAD 程序的影响」** 的可复现代码、汇总结果与报告初稿。

研究问题：冻结同一个 CADReasoner（Qwen2-VL 2B 系列）图像单模态检查点，只改变送入模型的多视角渲染输入，观察生成的 CadQuery 程序是否还能执行、几何 Chamfer Distance（CD）如何变化，以及第二轮几何反馈是否仍能纠错。

> 本仓库只包含本人新增的受控渲染、冻结推理编排、隔离执行、评测汇总与制图代码，不包含课程原始工程、模型权重、课程 STL 数据或他人实验输出。

## 核心结果

课程本地 **11 个目标**（1 个 `small_test` + 10 个演示子集去重网格）在 **7 种条件**下的探索性结果。所有 CD 为归一化网格上原仓库 `evaluate.py` 的对称平方 Chamfer，按原报告口径乘以 1000；表中为**有效输出**的 CD 中位数，不包含失败样本。

| 条件 | 首轮可执行且有效 / 11 | 首轮 CD×10³ 中位数 | 次轮有效 / 尝试 | 次轮 CD×10³ 中位数 |
|---|---:|---:|---:|---:|
| 基线：8 视角、单格 238、黑底 | 11 | 0.1717 | 11/11 | 0.1636 |
| 4 视角：−Z,+Z,Iso,−Iso | 7 | 21.9639 | 6/7 | 30.6815 |
| 2 视角：仅 Iso,−Iso | 8 | 64.4122 | 5/8 | 109.3335 |
| 低分辨率：单格 112，224×448，128 visual tokens | 8 | 110.6101 | 6/8 | 136.3464 |
| 高分辨率：单格 336，672×1344，1152 visual tokens | 9 | 59.0358 | 8/9 | 48.1487 |
| 白色背景 `#FFFFFF` | 8 | 4.0596 | 8/8 | 4.0067 |
| 中灰背景 `#808080` | 11 | 0.2169 | 11/11 | 0.2099 |

关键结论：

- 默认基线两轮均 11/11 有效；配对后仅目标 `0` 实际改善（0.174904→0.163580，约 −6.47%），其余 10 件 CD 不变。逐字节比较生成的源码也显示，11 对中 10 对两轮源码完全相同。
- 减少视点或改变有效分辨率会显著降低可靠性：部分程序仍可执行，但有效输出的几何误差升高数十至数百倍；另有运行错误、退化零面形状或 1200-token 预算耗尽后的语法错误。
- 高分辨率不是单调更好：首轮多数仍可执行，但中位误差约为基线 344 倍；次轮中位数看似从 59.04 降到 48.15，实际为一件中等误差样本失败退出统计，9 个配对中 0 件改善、5 件不变、3 件恶化、1 件失败。
- 白底使首轮仅 8/11 有效，CD 中位数约 4.06，远差于黑底；灰底保持 11/11 可执行，但个别目标仍明显恶化（如目标 30000 为 2.4203，约为自身基线 0.2032 的 11.9 倍），说明均值与尾部案例不可省略。
- 体积 IoU 在课程环境中全部不可计算：Trimesh 4.5.3 的 `engines_available=set()`，官方布尔交因缺少 `manifold3d`/Blender 后端抛 `ImportError`，被原评测函数捕获后返回 `None`。本仓库如实保留缺失值，没有填 0 或用近似值冒充官方 IoU。

完整逐条件/逐目标数值见 `tables/per_iteration.csv`、`tables/aggregate.csv`、`tables/paired_by_target.csv`，报告第 8 节给出了分母、置信边界、机理解释及局限。

## 仓库结构

| 路径 | 作用 |
|---|---|
| `configs.py` | 7 种条件的视点、原生尺寸、处理器尺寸与背景色声明 |
| `render_variants.py` | 只读继承原 `Plotter` 的受控渲染；前景强度与底色合成；固定画布空单元处理 |
| `run_conditions.py` | 离线加载本地快照、冻结贪心生成、两轮协议、原始日志→JSON 的编排 |
| `execute_pred.py` | 子进程隔离执行生成源码；沿用原 `r.val()`、面数>2、STL导出契约 |
| `summarize_results.py` | 从原始记录聚合，失败保留；输出有效分母、中位数、配对方向 |
| `check_environment.py` | 时间戳、版本、GPU、离线缓存只读检查 |
| `print_runtime_evidence.py` | 在 Jupyter 内实时审计原始 artifacts 的摘要打印器（不推理、不改文件） |
| `make_figures.py` | 由图源重新生成架构图、输入对照图、结果统计图；不会覆盖真实截图资产。`--only architecture` 与 `--only results` 仅用本仓库文件即可运行；`--only inputs` 需要完整原始输入 PNG |
| `build_report.py` | 从汇总表生成 11 节 DOCX 初稿 |
| `tables/` | 最终无剔除聚合 CSV/JSON |
| `report/` | 课程报告初稿 DOCX 与图源；封面个人身份信息留空 |

## 环境

- Windows 10 x64，Python 3.11.17
- NVIDIA GeForce RTX 3060 12 GiB（驱动 536.23）
- PyTorch 2.8.0+cu128，Transformers 4.50.3，huggingface_hub 0.34.4，qwen_vl_utils 0.0.10
- CadQuery 2.5.2，Trimesh 4.5.3，PyVista 0.46.3，VTK 9.5.2
- NumPy 2.2.0，SciPy 1.14.1，Pillow 11.3.0

基础推理/汇总依赖见 `requirements.txt`。CUDA 版 PyTorch 请按显卡环境从官方索引安装；制图与报告另需 Matplotlib、python-docx（未列入核心 requirements）。

## 准备原始依赖

1. 从官方仓库获取 CADReasoner 原始工程及其 `visualization.py`、`evaluate.py`、`utils.py`、`train_group.py`、`dataset.py`；或沿用课程部署包。本仓库不重分发这些原始文件。
2. 从 Hugging Face 获取 [`kulibinai/cadreasoner`](https://huggingface.co/kulibinai/cadreasoner) 权重，使缓存布局为 `<cache>/hub/models--kulibinai--cadreasoner/{refs/main,snapshots/<hash>/...}`；或修改 `run_conditions.py` 顶部快照定位逻辑。模型权重未包含在本仓库。
3. 准备任意 `.stl` 目标目录/清单。论文/课程包数据各有许可，使用者应自行遵守。

## 复现命令

以下在仓库根目录执行；Windows PowerShell：

```powershell
$py = 'D:\cadreasoner_env\python.exe'
$orig = 'D:\cadreasoner_package\cadreasoner_package\CADReasoner'   # 原始工程只读目录
$cache = 'D:\cadreasoner_package\cadreasoner_package\data\hf_cache'
$env:G2_PROJECT_DIR = $orig
$env:G2_HF_CACHE_ROOT = $cache

& $py run_conditions.py `
  --conditions base_8v_native_black views4_native_black views2_native_black `
               res_low112_black res_high336_black bg_white bg_gray `
  --targets 'D:\path\to\small_test\00000093.stl' 'D:\path\to\another.stl' `
  --outroot artifacts\main

& $py summarize_results.py --outroot artifacts\main --tables tables
```

固定协议：同一检查点、BF16、`do_sample=False` 贪心、batch=1、`seed=42`、最多 1200 个新 token、上一轮源码只截取前 1200 字符、最多两轮、STL 子进程超时 60 秒。仅首轮执行成功并生成有效 STL 的目标进入第二轮；其余不计入次轮尝试分母。脚本可断点续跑，已有 `done.json` 的单元会跳过。

推理完成后重新汇总应得到与 `tables/aggregate.csv` 一致的数值。由于权重/GPU/库版本不同，生成结果可能不同；请勿把本仓库的数值当作自己机器上的测量值。

## 受控输入操作定义

- **视角数**：画布固定 4×2=476×952，处理器视觉 token 仍为 578；只改变实际渲染的视点集合，空单元置黑，避免把输入总面积/token 数变化与视角覆盖混淆。4 视角为 `−Z,+Z,Iso,−Iso`，2 视角仅双等轴测。
- **有效分辨率**：同步调整原生单格渲染尺度和处理器目标，使模型实际接收的视觉 token 从 578 变为 128 或 1152；基线保持原 `view_img_size=238`、目标 476×952。
- **背景**：保留原 VTK 前景明暗强度，按 `alpha=max(R_pred,G_gt)/255` 将红/绿前景叠到所选底色 `B`：`out=B(1−alpha)+(R_pred,G_gt,0)`。黑底时严格退化为原 R/G 通道合并。它是实际送入模型的 RGB 底色变化，不等同于直接修改 VTK 清屏参数。

## 证据与复现边界

- `report/assets/fig2_environment.png` 与 `fig4_run_log.png` 是在本机 `http://localhost:8888` JupyterLab 中真实执行只读证据 Notebook 后由浏览器截取的原始截图，仅裁掉下方通知遮挡的空白。它们不是用日志文字重新绘制的仿真界面。
- `report/assets/fig1_architecture.png` 为实测配置/权重头/源码核对后的结构图；`fig3_input_treatments.png` 是真实送入模型的 PNG 拼版；`fig5/fig6` 由原始聚合 CSV 绘制。
- 报告 DOCX 已在真实 Microsoft Word 中打开并重新分页核验：总计 22 页，11 个一级标题实际页码写入目录并逐项匹配（`report/word_layout_check.json`）；第 1 节始于第 4 页、第 9 节始于第 20 页，第 1—8 节正文满足 12—20 页限制。
- 11件小样本包含课程演示数据，不能确认独立于预训练语料；本研究只做冻结推理、单检查点、贪心单候选、两轮，不构成对原论文基准的重新训练复现。报告将其定位为带明确边界的受控敏感性试点。

## 引用

1. Kabisov S, Kirichuk V, Volkov A, et al. **CADReasoner: Iterative Program Editing for CAD Reverse Engineering**. Findings of CVPR 2026. arXiv:2603.29847. https://arxiv.org/abs/2603.29847
2. Wang P, Bai S, Tan S, et al. **Qwen2-VL: Enhancing Vision-Language Model's Perception of the World at Any Resolution**. arXiv:2409.12191, 2024.

## 许可

本人新增代码采用 MIT License（见 `LICENSE`）。第三方模型、数据集、CadQuery/Trimesh/PyVista 等遵循各自许可，不在本仓库再分发。
