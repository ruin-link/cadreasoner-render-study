"""画报告里的结构图、输入对照图和结果统计图。

用 D:\\cadreasoner_env\\python.exe 运行。图2、图4是浏览器截图原件，
不由这个脚本生成；这里只根据实际输入PNG、汇总CSV画分析用的图。
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from PIL import Image, ImageDraw, ImageFont, ImageOps


HERE = Path(__file__).resolve().parent
ASSETS = HERE / "report" / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False


def box(ax, x, y, w, h, title, lines, fc, ec, title_size=13.2, body_size=10.1):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.018,rounding_size=0.13",
        linewidth=1.7, edgecolor=ec, facecolor=fc, zorder=2,
    )
    ax.add_patch(patch)
    ax.text(x + w / 2, y + h - 0.27, title, ha="center", va="center",
            fontsize=title_size, fontweight="bold", color="#111827", zorder=3)
    if lines:
        ax.text(x + w / 2, y + (h - 0.49) / 2 - 0.015, "\n".join(lines),
                ha="center", va="center", fontsize=body_size, linespacing=1.32,
                color="#1F2937", zorder=3)


def arrow(ax, x1, y1, x2, y2, color="#334155", lw=1.9, style="-|>", rad=0.0, ls="-"):
    ax.add_patch(FancyArrowPatch(
        (x1, y1), (x2, y2), arrowstyle=style, mutation_scale=15,
        linewidth=lw, color=color, linestyle=ls,
        connectionstyle=f"arc3,rad={rad}", zorder=4, shrinkA=0, shrinkB=0,
    ))


def make_architecture():
    fig, ax = plt.subplots(figsize=(12.2, 6.75), dpi=210)
    ax.set_xlim(0, 12.2)
    ax.set_ylim(0, 6.75)
    ax.axis("off")
    fig.patch.set_facecolor("white")
    # Group bands
    ax.add_patch(FancyBboxPatch((0.10, 3.48), 11.0, 2.12, boxstyle="round,pad=0.02,rounding_size=0.12",
                                fc="#EFF6FF", ec="#BFDBFE", lw=1.2, zorder=0))
    ax.add_patch(FancyBboxPatch((0.10, 0.75), 11.0, 2.13, boxstyle="round,pad=0.02,rounding_size=0.12",
                                fc="#FFFBEB", ec="#FDE68A", lw=1.2, zorder=0))
    ax.text(0.26, 6.39, "视觉通路：仅图像单模态（目标 / 几何差异叠加图）", fontsize=11.7,
            fontweight="bold", color="#1D4ED8", va="center")
    ax.text(0.26, 2.80, "语言与执行通路：共享一个 2.209B 参数检查点完成首轮生成与后续修正", fontsize=11.7,
            fontweight="bold", color="#B45309", va="center")

    # Top row
    by, bh = 3.62, 1.76
    box(ax, 0.27, by, 1.42, bh, "输入 STL", ["目标网格", "small_test /", "本地演示子集"], "#FFFFFF", "#3B82F6")
    box(ax, 2.00, by, 1.96, bh, "多视角渲染", ["6 正交 + 2 等轴测", "4×2 拼图", "基线 476×952 RGB"], "#DBEAFE", "#2563EB")
    box(ax, 4.30, by, 1.88, bh, "图像处理器", ["patch = 14", "空间合并 2×2", "基线下 578 tokens"], "#DBEAFE", "#2563EB")
    box(ax, 6.51, by, 2.03, bh, "视觉编码器 ×32", ["宽 1280 · 16 头", "629,678,080", "参数（30.12% 总）"], "#BFDBFE", "#2563EB")
    box(ax, 8.89, by, 2.12, bh, "视觉–语言 Merger", ["MLP 5120→1536", "34,087,936", "参数（1.54% 总）"], "#BFDBFE", "#2563EB")
    for a, b in [(1.69, 2.00), (3.96, 4.30), (6.18, 6.51), (8.54, 8.89)]:
        arrow(ax, a, by + bh / 2, b, by + bh / 2, color="#2563EB")

    # Bottom row
    ly, lh = 0.91, 1.74
    box(ax, 0.27, ly, 1.58, lh, "文本条件", ["首轮：图像前缀", "次轮：上轮程序", "截取前1200字符"], "#FEF3C7", "#D97706")
    box(ax, 2.18, ly, 1.83, lh, "文本嵌入", ["词表 151936", "隐藏维 1536", "与视觉 token 拼接"], "#FDE68A", "#D97706")
    box(ax, 4.35, ly, 2.48, lh, "Qwen2-VL 解码器 ×28", ["hidden 1536", "12 查询头 / 2 KV 头 · MLP 8960", "参数 1,310,339,072（59.32%）", "视觉 + 文本 → 下一 token"], "#FFEDD5", "#EA580C", title_size=12.6, body_size=9.2)
    box(ax, 7.17, ly, 1.92, lh, "自回归解码", ["贪心 · batch=1", "最多 1200 新 token", "输出 CadQuery 源码"], "#FED7AA", "#EA580C", body_size=9.8)
    box(ax, 9.43, ly, 1.58, lh, "执行与评测", ["CadQuery→STL", "可执行性/网格", "CD · IoU(若可算)"], "#DCFCE7", "#16A34A", body_size=9.8)
    for a, b in [(1.85, 2.18), (4.01, 4.35), (6.83, 7.17), (9.09, 9.43)]:
        arrow(ax, a, ly + lh / 2, b, ly + lh / 2, color="#D97706")
    # Vision-to-language fusion arrow
    arrow(ax, 9.80, 3.60, 6.30, 2.67, color="#7C3AED", lw=2.1, rad=-0.17)
    ax.text(7.15, 3.14, "视觉 token 注入解码上下文", fontsize=10.1, color="#6D28D9",
            rotation=-13.0, ha="center", va="center", fontweight="bold")
    # Feedback banner
    ax.add_patch(FancyBboxPatch((0.27, 0.10), 10.86, 0.47, boxstyle="round,pad=0.012,rounding_size=0.10",
                                fc="#F1F5F9", ec="#64748B", lw=1.35, ls="--", zorder=2))
    ax.text(5.70, 0.345, "迭代闭环（本实验固定 2 轮）：预测 STL 与生成程序回送下一轮；仅更换渲染前端，权重 / 解码不变",
            ha="center", va="center", fontsize=10.5, color="#334155", zorder=3)
    plt.subplots_adjust(left=0.01, right=0.99, top=0.985, bottom=0.01)
    out = ASSETS / "fig1_architecture.png"
    fig.savefig(out, dpi=210, facecolor="white")
    plt.close(fig)
    return out


def make_input_treatments():
    """Two-row contact sheet of the actual first-iteration treatment inputs."""
    labels = [
        ("base_8v_native_black", ["基线", "8视角 · 单格238px", "黑底 · 578 tokens"]),
        ("views4_native_black", ["视角数=4", "−Z,+Z 与双等轴测", "黑底 · 578 tokens"]),
        ("views2_native_black", ["视角数=2", "仅 Iso 与 −Iso", "黑底 · 578 tokens"]),
        ("res_low112_black", ["低分辨率", "单格112→224×448", "黑底 · 128 tokens"]),
        ("res_high336_black", ["高分辨率", "单格336→672×1344", "黑底 · 1152 tokens"]),
        ("bg_white", ["背景=白色", "#FFFFFF · RGB底图", "578 tokens"]),
        ("bg_gray", ["背景=中灰", "#808080 · RGB底图", "578 tokens"]),
    ]
    W, H = 1260, 1230
    img = Image.new("RGB", (W, H), "#F8FAFC")
    d = ImageDraw.Draw(img)
    f_title = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 34)
    f_head = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 27)
    f_sub = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 23)
    title = "实际送入模型的图像  ·  首轮  ·  目标 00000093.stl"
    tw = d.textlength(title, font=f_title)
    d.text(((W - tw) / 2, 24), title, font=f_title, fill="#0F172A")
    im_w, im_h = 210, 420
    top_y = 100
    bottom_y = 675
    # x centers: 4 panels on top, 3 centered below
    centers_top = [165, 475, 785, 1095]
    centers_bottom = [235, 630, 1025]
    for idx, (cond, lines) in enumerate(labels):
        if idx < 4:
            cx, y0 = centers_top[idx], top_y
        else:
            cx, y0 = centers_bottom[idx - 4], bottom_y
        src = HERE / "artifacts" / "main" / "conditions" / cond / "00000093" / "iter1" / "input.png"
        im = Image.open(src).convert("RGB").resize((im_w, im_h), Image.Resampling.LANCZOS)
        x0 = int(cx - im_w / 2)
        # subtle framed card
        d.rounded_rectangle((x0 - 5, y0 - 5, x0 + im_w + 5, y0 + im_h + 5), radius=6, outline="#94A3B8", width=2)
        img.paste(im, (x0, y0))
        ty = y0 + im_h + 12
        for j, line in enumerate(lines):
            f = f_head if j == 0 else f_sub
            col = "#0F172A" if j == 0 else "#334155"
            length = d.textlength(line, font=f)
            d.text((cx - length / 2, ty), line, font=f, fill=col)
            ty += 33 if j == 0 else 30
    out = ASSETS / "fig3_input_treatments.png"
    img.save(out)
    return out


def read_csv_dicts(path):
    with open(path, "r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def make_result_figures():
    agg = read_csv_dicts(HERE / "tables" / "aggregate.csv")
    per = read_csv_dicts(HERE / "tables" / "per_iteration.csv")
    paired = read_csv_dicts(HERE / "tables" / "paired_by_target.csv")
    A = {(r["condition"], int(r["iteration"])): r for r in agg}
    # ---------------- Figure 5: common-cohort iteration-1 outcomes ----------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.15), dpi=220,
                                   gridspec_kw={"width_ratios": [1.04, 1.0]})
    fig.patch.set_facecolor("white")
    ys = list(range(len(ORDER)))
    for y, cond in zip(ys, ORDER):
        r = A[(cond, 1)]
        n, ok = int(r["N_attempted"]), int(r["N_executable"])
        ax1.barh(y, ok, color=COLORS[cond], height=0.63, edgecolor="white")
        ax1.text(ok + 0.18, y, f"{ok}/{n}", va="center", ha="left", fontsize=10.5,
                 color="#111827", fontweight="bold")
    ax1.set_yticks(ys)
    ax1.set_yticklabels([SHORT[c] for c in ORDER], fontsize=9.3)
    ax1.invert_yaxis()
    ax1.set_xlim(0, 12.8)
    ax1.set_xticks(range(0, 12, 2))
    ax1.set_xlabel("首轮可执行且生成有效 STL 的目标数（共 11 件）", fontsize=10.8)
    ax1.set_title("(a) 首轮程序可执行数 / 目标总数", fontsize=12.2, fontweight="bold", pad=10)
    ax1.grid(axis="x", color="#E2E8F0", linewidth=0.8)
    ax1.set_axisbelow(True)
    for s in ("top", "right"):
        ax1.spines[s].set_visible(False)
    ax1.spines["left"].set_color("#94A3B8")
    ax1.spines["bottom"].set_color("#94A3B8")
    # points + median for CD among valid iteration-1 outputs
    for y, cond in zip(ys, ORDER):
        vals = [float(r["cd_x1000"]) for r in per if r["condition"] == cond and int(r["iteration"]) == 1 and r["cd_x1000"] not in ("", None)]
        if not vals:
            ax2.text(0.52, y, "无可计算 CD（有效网格 0 件）", transform=ax2.get_yaxis_transform(),
                     va="center", ha="left", fontsize=10.3, color="#B91C1C")
            continue
        # deterministic small vertical offsets to reduce overplotting of ties
        offsets = [(i - (len(vals) - 1) / 2) * 0.075 for i in range(len(vals))]
        for i, (v, off) in enumerate(zip(vals, offsets)):
            ax2.scatter([v], [y + off], s=39, color=COLORS[cond], edgecolor="white", linewidth=0.55, zorder=3, alpha=0.92)
        vals_sorted = sorted(vals)
        med = statistics.median(vals_sorted)
        ax2.plot([med, med], [y - 0.27, y + 0.27], color="#111827", linewidth=2.2, zorder=4)
        ax2.scatter([med], [y], marker="D", s=30, color="#111827", zorder=5)
        ax2.text(1.016, y, f"中位 {med:.4g}", transform=ax2.get_yaxis_transform(),
                 va="center", ha="left", fontsize=8.9, color="#111827", clip_on=False)
    ax2.set_yticks(ys)
    ax2.set_yticklabels([])
    ax2.invert_yaxis()
    ax2.set_xscale("log")
    # use clean log ticks based on data extent
    vals_all = [float(r["cd_x1000"]) for r in per if int(r["iteration"]) == 1 and r["cd_x1000"] not in ("", None)]
    lo = 10 ** math.floor(math.log10(min(vals_all)))
    hi = 10 ** math.ceil(math.log10(max(vals_all) * 1.15))
    ticks = []
    t = lo
    while t <= hi + 1e-12:
        ticks.append(t)
        t *= 10
    ax2.set_xticks(ticks)
    ax2.set_xticklabels([f"{x:g}" for x in ticks], fontsize=9)
    ax2.set_ylim(len(ORDER) - 0.45, -0.55)
    ax2.set_xlim(lo * 0.72, hi * 1.25)
    ax2.set_xlabel("官方尺度 CD×10³（对数轴，越低越好）", fontsize=10.8)
    ax2.set_title("(b) 首轮成功样本的几何误差（点=目标，菱形=中位数）", fontsize=12.0, fontweight="bold", pad=10)
    ax2.grid(axis="x", which="major", color="#E2E8F0", linewidth=0.8)
    ax2.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax2.spines[s].set_visible(False)
    ax2.spines["bottom"].set_color("#94A3B8")
    ax2.spines["right"].set_visible(False)
    plt.subplots_adjust(left=0.145, right=0.87, wspace=0.12, bottom=0.19, top=0.88)
    out5 = ASSETS / "fig5_main_results.png"
    fig.savefig(out5, dpi=220, facecolor="white")
    plt.close(fig)

    # ---------------- Figure 6: fate of iteration-2 attempts ----------------
    fig, ax = plt.subplots(figsize=(10.6, 4.75), dpi=220)
    fig.patch.set_facecolor("white")
    counts = {}
    for cond in ORDER:
        rr = [r for r in paired if r["condition"] == cond and r["iter2_attempted"] == "True"]
        improved = unchanged = worsened = invalid = 0
        for r in rr:
            a, b = r["iter1_cd_x1000"], r["iter2_cd_x1000"]
            if b in ("", None):
                invalid += 1
            else:
                diff = float(b) - float(a)
                if diff < -1e-9:
                    improved += 1
                elif diff > 1e-9:
                    worsened += 1
                else:
                    unchanged += 1
        counts[cond] = (improved, unchanged, worsened, invalid)
    for y, cond in enumerate(ORDER):
        imp, same, worse, inv = counts[cond]
        left = 0
        for val, col, lab in [(imp, "#16A34A", "CD下降"), (same, "#94A3B8", "CD不变"), (worse, "#DC2626", "CD上升"), (inv, "#7F1D1D", "次轮执行失败")]:
            if val:
                ax.barh(y, val, left=left, color=col, height=0.58, edgecolor="white", linewidth=1.0, label=lab)
                ax.text(left + val / 2, y, str(val), ha="center", va="center", color="white", fontsize=10.3, fontweight="bold")
                left += val
        if left == 0:
            ax.text(0.15, y, "首轮无有效网格，未进入第 2 轮", va="center", ha="left", fontsize=10.2, color="#7F1D1D")
        else:
            ax.text(left + 0.16, y, f"已尝试 {left} 件", va="center", ha="left", fontsize=9.4, color="#334155")
    ax.set_yticks(list(range(len(ORDER))))
    ax.set_yticklabels([SHORT[c] for c in ORDER], fontsize=9.6)
    ax.invert_yaxis()
    ax.set_xlim(0, 12.6)
    ax.set_xticks(range(0, 13, 2))
    ax.set_xlabel("进入第二轮的样本数（仅首轮执行成功的配对目标）", fontsize=10.8)
    ax.set_title("第二轮几何反馈后的 CD 走向（逐目标与首轮比较）", fontsize=12.8, fontweight="bold", pad=11)
    ax.grid(axis="x", color="#E2E8F0", linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    handles, labels = ax.get_legend_handles_labels()
    uniq = {}
    for h_, l_ in zip(handles, labels):
        uniq.setdefault(l_, h_)
    ax.legend(list(uniq.values()), list(uniq.keys()), ncol=4, loc="upper center",
              bbox_to_anchor=(0.45, -0.18), frameon=False, fontsize=9.6)
    plt.subplots_adjust(left=0.155, right=0.975, top=0.88, bottom=0.255)
    out6 = ASSETS / "fig6_refinement.png"
    fig.savefig(out6, dpi=220, facecolor="white")
    plt.close(fig)
    return out5, out6, counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default=None)
    args = parser.parse_args()
    if args.only in (None, "architecture"):
        print(make_architecture())
    # 图2、图4直接使用JupyterLab里截下的原始画面，不在这里生成或修改。
    if args.only in (None, "inputs"):
        print(make_input_treatments())
    if args.only in (None, "results"):
        print(make_result_figures())
