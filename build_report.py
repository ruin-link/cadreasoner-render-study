"""Build the first editable DOCX draft of the G2 course report.

All quantitative values are read from the real artifact summaries written by
summarize_results.py.  Personal cover fields deliberately remain blanks.
"""

from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


HERE = Path(__file__).resolve().parent
ROOT = HERE
ASSETS = ROOT / "report" / "assets"
TABLES = ROOT / "tables"
OUTDIR = ROOT / "report"
OUTDIR.mkdir(parents=True, exist_ok=True)

BODY_PT = 10.5  # 五号
CN_BODY = "宋体"
EN_BODY = "Times New Roman"


def read_csv(name):
    with open(TABLES / name, "r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


AGG = read_csv("aggregate.csv")
PER = read_csv("per_iteration.csv")
PAIRED = read_csv("paired_by_target.csv")
SKIPPED = read_csv("skipped_iterations.csv")
MANIFEST = json.loads((ROOT / "artifacts" / "main" / "run_manifest.json").read_text(encoding="utf-8"))


def num(v, nd=4):
    if v in (None, "", "None", "null"):
        return None
    return float(v)


def fmt(v, nd=4):
    x = num(v)
    return "—" if x is None else f"{x:.{nd}f}"


def ag(cond, it):
    for r in AGG:
        if r["condition"] == cond and int(r["iteration"]) == int(it):
            return r
    raise KeyError((cond, it))


def pr(cond, target, it):
    for r in PER:
        if r["condition"] == cond and r["target"] == target and int(r["iteration"]) == int(it):
            return r
    return None


def set_run_fonts(run, cn=CN_BODY, en=EN_BODY, size=BODY_PT, bold=None, color=None):
    run.font.name = en
    run.font.size = Pt(size)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.rFonts
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), en)
    rfonts.set(qn("w:hAnsi"), en)
    rfonts.set(qn("w:eastAsia"), cn)
    rfonts.set(qn("w:cs"), en)
    if bold is not None:
        run.bold = bold
    if color is not None:
        run.font.color.rgb = RGBColor(*color)


def style_fonts(style, cn, en, size, bold=False, color=None):
    style.font.name = en
    style.font.size = Pt(size)
    style.font.bold = bold
    if color is not None:
        style.font.color.rgb = RGBColor(*color)
    rpr = style._element.get_or_add_rPr()
    rfonts = rpr.rFonts
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs"):
        rfonts.set(qn(attr), en)
    rfonts.set(qn("w:eastAsia"), cn)


doc = Document()
sec = doc.sections[0]
sec.page_width = Cm(21.0)
sec.page_height = Cm(29.7)
sec.top_margin = Cm(2.3)
sec.bottom_margin = Cm(2.1)
sec.left_margin = Cm(2.6)
sec.right_margin = Cm(2.3)
sec.header_distance = Cm(1.2)
sec.footer_distance = Cm(1.1)
sec.different_first_page_header_footer = True

normal = doc.styles["Normal"]
style_fonts(normal, CN_BODY, EN_BODY, BODY_PT)
normal.paragraph_format.line_spacing = 1.28
normal.paragraph_format.space_after = Pt(2.5)
normal.paragraph_format.space_before = Pt(0)

for lvl, size in ((1, 14.0), (2, 11.5), (3, 10.5)):
    st = doc.styles[f"Heading {lvl}"]
    style_fonts(st, "黑体", EN_BODY, size, bold=True, color=(0x1F, 0x29, 0x37))
    st.paragraph_format.space_before = Pt(9 if lvl == 1 else (6 if lvl == 2 else 4))
    st.paragraph_format.space_after = Pt(4 if lvl == 1 else 2.5)
    st.paragraph_format.keep_with_next = True
    st.paragraph_format.line_spacing = 1.12
    if lvl == 1:
        # Bottom rule for chapter headings
        pPr = st._element.get_or_add_pPr()
        pbdr = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "6")
        bottom.set(qn("w:space"), "2")
        bottom.set(qn("w:color"), "64748B")
        pbdr.append(bottom)
        pPr.append(pbdr)


def add_page_field(par):
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = par.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    txt = OxmlElement("w:t")
    txt.text = "1"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(txt)
    run._r.append(fld_end)
    set_run_fonts(run, size=9)


add_page_field(sec.footer.paragraphs[0])


def p(text="", bold_prefix=None, first_indent=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, size=BODY_PT,
      space_after=2.5, space_before=0, line=1.28, cn=CN_BODY, en=EN_BODY, italic=False):
    par = doc.add_paragraph()
    par.alignment = align
    pf = par.paragraph_format
    pf.first_line_indent = Pt(size * 2) if first_indent else Pt(0)
    pf.space_after = Pt(space_after)
    pf.space_before = Pt(space_before)
    pf.line_spacing = line
    if bold_prefix and text.startswith(bold_prefix):
        r1 = par.add_run(bold_prefix)
        set_run_fonts(r1, cn=cn, en=en, size=size, bold=True)
        r2 = par.add_run(text[len(bold_prefix):])
        set_run_fonts(r2, cn=cn, en=en, size=size, bold=False)
        r2.italic = italic
    else:
        r = par.add_run(text)
        set_run_fonts(r, cn=cn, en=en, size=size, bold=False)
        r.italic = italic
    return par


def h(text, level=1):
    par = doc.add_heading(level=level)
    r = par.add_run(text)
    # ensure explicit East Asian fonts survive in every viewer
    set_run_fonts(r, cn="黑体" if level <= 2 else CN_BODY, en=EN_BODY,
                  size=14.0 if level == 1 else (11.5 if level == 2 else 10.5), bold=True,
                  color=(0x1F, 0x29, 0x37))
    return par


def page_break():
    par = doc.add_paragraph()
    par.add_run().add_break(WD_BREAK.PAGE)
    par.paragraph_format.space_after = Pt(0)


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trPr.append(el)


def cant_split(row):
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:cantSplit")
    el.set(qn("w:val"), "true")
    trPr.append(el)


def set_cell_margins(table, top=40, start=60, bottom=40, end=60):
    tblPr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for side, v in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        nd = OxmlElement(f"w:{side}")
        nd.set(qn("w:w"), str(v))
        nd.set(qn("w:type"), "dxa")
        mar.append(nd)
    tblPr.append(mar)


def table_caption(text):
    par = doc.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = par.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.space_before = Pt(4)
    pf.space_after = Pt(2.5)
    pf.keep_with_next = True
    pf.line_spacing = 1.1
    r = par.add_run(text)
    set_run_fonts(r, cn=CN_BODY, en=EN_BODY, size=BODY_PT, bold=True)
    return par


def fig_caption(text):
    par = doc.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = par.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.space_before = Pt(2)
    pf.space_after = Pt(5)
    pf.line_spacing = 1.1
    r = par.add_run(text)
    set_run_fonts(r, cn=CN_BODY, en=EN_BODY, size=BODY_PT, bold=False)
    return par


def add_table(headers, rows, widths_cm, caption=None, source=None, header_fill="DCE6F1", align_center_cols=None,
              font_size=BODY_PT, header_font_size=None, bold_rows=None, first_col_left=True):
    if caption:
        table_caption(caption)
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    table.autofit = False
    set_cell_margins(table)
    hdr = table.rows[0]
    repeat_header(hdr)
    cant_split(hdr)
    for j, txt in enumerate(headers):
        cell = hdr.cells[j]
        cell.width = Cm(widths_cm[j])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        shade(cell, header_fill)
        par = cell.paragraphs[0]
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.first_line_indent = Pt(0)
        par.paragraph_format.space_after = Pt(0)
        par.paragraph_format.space_before = Pt(0)
        par.paragraph_format.line_spacing = 1.04
        r = par.add_run(str(txt))
        set_run_fonts(r, size=header_font_size or font_size, bold=True)
    bold_rows = set(bold_rows or [])
    for i, rowdata in enumerate(rows):
        row = table.add_row()
        cant_split(row)
        for j, txt in enumerate(rowdata):
            cell = row.cells[j]
            cell.width = Cm(widths_cm[j])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            par = cell.paragraphs[0]
            center = bool(align_center_cols and j in align_center_cols)
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
            par.paragraph_format.first_line_indent = Pt(0)
            par.paragraph_format.space_after = Pt(0)
            par.paragraph_format.space_before = Pt(0)
            par.paragraph_format.line_spacing = 1.04
            r = par.add_run(str(txt))
            set_run_fonts(r, size=font_size, bold=(i in bold_rows))
            if i in bold_rows:
                shade(cell, "F1F5F9")
    if source:
        par = doc.add_paragraph()
        par.paragraph_format.first_line_indent = Pt(0)
        par.paragraph_format.space_before = Pt(1)
        par.paragraph_format.space_after = Pt(4)
        par.paragraph_format.line_spacing = 1.05
        r = par.add_run(source)
        set_run_fonts(r, size=BODY_PT)
    return table


def add_picture(path, width_cm, caption):
    par = doc.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    par.paragraph_format.first_line_indent = Pt(0)
    par.paragraph_format.space_before = Pt(2)
    par.paragraph_format.space_after = Pt(1)
    par.paragraph_format.keep_with_next = True
    run = par.add_run()
    run.add_picture(str(path), width=Cm(width_cm))
    fig_caption(caption)


def note(text):
    par = doc.add_paragraph()
    par.paragraph_format.first_line_indent = Pt(0)
    par.paragraph_format.space_before = Pt(1)
    par.paragraph_format.space_after = Pt(4)
    par.paragraph_format.line_spacing = 1.05
    r = par.add_run(text)
    set_run_fonts(r, size=BODY_PT)
    return par


# ============================================================================
# Content constants / results-derived values
# ============================================================================
TOC_PAGES = {}
if (ROOT / "report" / "toc_pages.json").exists():
    TOC_PAGES = json.loads((ROOT / "report" / "toc_pages.json").read_text(encoding="utf-8"))

BASE1, BASE2 = ag("base_8v_native_black", 1), ag("base_8v_native_black", 2)


def ratio(a):
    return f"{a['N_executable']}/{a['N_attempted']}"


def cdcell(a, nd=4):
    if a["cd_median_x1000"] in ("", None):
        return "—"
    return f"{float(a['cd_median_x1000']):.{nd}f}"


# ============================================================================
# COVER
# ============================================================================
for _ in range(2):
    pp = doc.add_paragraph()
    pp.paragraph_format.space_after = Pt(0)

pp = doc.add_paragraph()
pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
pp.paragraph_format.space_after = Pt(18)
r = pp.add_run("《机器学习与深度学习》课程报告")
set_run_fonts(r, cn="黑体", en=EN_BODY, size=24, bold=True, color=(0x11, 0x18, 0x27))

pp = doc.add_paragraph()
pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
pp.paragraph_format.space_before = Pt(14)
pp.paragraph_format.space_after = Pt(4)
r = pp.add_run("多视角渲染质量对 CADReasoner")
set_run_fonts(r, cn="黑体", en=EN_BODY, size=20, bold=True)
pp = doc.add_paragraph()
pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
pp.paragraph_format.space_after = Pt(5)
r = pp.add_run("生成 CAD 程序的影响")
set_run_fonts(r, cn="黑体", en=EN_BODY, size=20, bold=True)
pp = doc.add_paragraph()
pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
pp.paragraph_format.space_after = Pt(7)
r = pp.add_run("——基于受控消融的实验分析")
set_run_fonts(r, cn="宋体", en=EN_BODY, size=15, bold=False)
pp = doc.add_paragraph()
pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
pp.paragraph_format.space_after = Pt(26)
r = pp.add_run("初稿 v0.1  ｜  方向一 · G2（★★）")
set_run_fonts(r, cn="微软雅黑", en=EN_BODY, size=10.5, bold=False, color=(0x47, 0x55, 0x69))

cover_fields = [
    ("报告题目", "多视角渲染质量对 CADReasoner 生成 CAD 程序的影响"),
    ("学　　院", "＿＿＿＿＿＿＿＿＿＿＿＿＿＿"),
    ("专　　业", "＿＿＿＿＿＿＿＿＿＿＿＿＿＿"),
    ("年级班别", "＿＿＿＿＿＿＿＿＿＿＿＿＿＿"),
    ("学　　号", "＿＿＿＿＿＿＿＿＿＿＿＿＿＿"),
    ("姓　　名", "＿＿＿＿＿＿＿＿＿＿＿＿＿＿"),
    ("任课老师", "＿＿＿＿＿＿＿＿＿＿＿＿＿＿"),
]
ct = doc.add_table(rows=0, cols=2)
ct.alignment = WD_TABLE_ALIGNMENT.CENTER
ct.autofit = False
for label, value in cover_fields:
    row = ct.add_row()
    row.cells[0].width = Cm(3.3)
    row.cells[1].width = Cm(12.4)
    for j, (txt, sz, bold) in enumerate([(label + "：", 13, True), (value, 12, False)]):
        par = row.cells[j].paragraphs[0]
        par.paragraph_format.space_before = Pt(7)
        par.paragraph_format.space_after = Pt(7)
        par.paragraph_format.first_line_indent = Pt(0)
        par.alignment = WD_ALIGN_PARAGRAPH.LEFT
        rr = par.add_run(txt)
        set_run_fonts(rr, cn="宋体", en=EN_BODY, size=sz, bold=bold)
for _ in range(2):
    pp = doc.add_paragraph()
    pp.paragraph_format.space_after = Pt(0)
pp = doc.add_paragraph()
pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
pp.paragraph_format.space_before = Pt(24)
r = pp.add_run("2026 年 12 月")
set_run_fonts(r, cn="宋体", en=EN_BODY, size=12)
pp = doc.add_paragraph()
pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
pp.paragraph_format.space_before = Pt(6)
r = pp.add_run("说明：本文件为基于本人实测结果生成的初稿；学院、专业、班级、学号、姓名、任课老师待填写。")
set_run_fonts(r, cn="宋体", en=EN_BODY, size=9, color=(0x64, 0x74, 0x8B))

page_break()

# ============================================================================
# SCORING SUMMARY (Appendix A template, before body)
# ============================================================================
pp = doc.add_paragraph()
pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
pp.paragraph_format.space_before = Pt(4)
pp.paragraph_format.space_after = Pt(3)
r = pp.add_run("评分摘要表")
set_run_fonts(r, cn="黑体", en=EN_BODY, size=16, bold=True)
pp = doc.add_paragraph()
pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
pp.paragraph_format.space_after = Pt(5)
r = pp.add_run("（对应报告附录 A；置于正文之前，数据与正文一致）")
set_run_fonts(r, cn="宋体", en=EN_BODY, size=10.5)

# Fill these strings after all actual results are known.
SUMMARY_ROWS = [
    ("1", "选题编号与名称", "G2 多视角渲染质量对视觉语言模型生成 CAD 程序的影响（方向一，★★）"),
    ("2", "对应课程知识模块", "Transformer／视觉语言模型（自注意力、GQA、自回归交叉熵等）"),
    ("3", "引用论文", "CADReasoner: Iterative Program Editing for CAD Reverse Engineering，arXiv:2603.29847v2；https://arxiv.org/abs/2603.29847"),
    ("4", "网络名称与来源", "CADReasoner 图像单模态权重 kulibinai/cadreasoner；Qwen2-VL 2B 经 CAD 数据监督微调；本研究冻结推理"),
    ("5", "数据集", "自评：课程本地 11 个 STL（small_test 1 个＋演示子集去重 10 个），仅推理，无训练/验证划分；原模型训练数据为 CAD-Recode（论文）"),
    ("6", "关键超参与随机种子", "greedy（do_sample=False）、batch=1、max_new_tokens=1200、前序程序取前1200字符、2轮、BF16、seed=42"),
    ("7", "核心指标（自测值）", ""),
    ("8", "基线对比", ""),
    ("9", "主要结论", ""),
    ("10", "代码位置", "公开仓库：https://github.com/ruin-link/g2-cadreasoner-render-ablation；本机完整原始记录另存于 g2_study\\artifacts\\main；原课程工程未改动"),
]

# These placeholders are replaced just before writing if the final tables exist.
def populate_summary_from_results():
    i7 = 6  # zero-based index of row 7
    i8, i9 = 7, 8
    lst = [list(x) for x in SUMMARY_ROWS]
    lst[i7][2] = (
        f"默认基线：iter1 可执行且有效网格 {ratio(BASE1)}，CD×10³ 中位数 {cdcell(BASE1)}；"
        f"iter2 为 {ratio(BASE2)}，CD×10³ 中位数 {cdcell(BASE2)}。其余条件见表5；IoU均不可计算（详见正文表5）"
    )
    b4, b2 = ag("views4_native_black", 1), ag("views2_native_black", 1)
    lo, hi = ag("res_low112_black", 1), ag("res_high336_black", 1)
    wh, gr = ag("bg_white", 1), ag("bg_gray", 1)
    lst[i8][2] = (
        f"默认基线11/11有效、CD×10³中位0.1717；对照首轮：8→4视角 {ratio(b4)}、中位{cdcell(b4)}；8→2视角 {ratio(b2)}、中位{cdcell(b2)}；"
        f"低分辨率 {ratio(lo)}、中位{cdcell(lo)}；高分辨率 {ratio(hi)}、中位{cdcell(hi)}；白底 {ratio(wh)}、中位{cdcell(wh)}；中灰底 {ratio(gr)}、中位{cdcell(gr)}"
    )
    lst[i9][2] = (
        "冻结CADReasoner对输入渲染高度敏感：默认8视角黑底稳健，但减少视角、降低或提高有效分辨率及白底会使可执行性下降和/或几何误差数量级上升；"
        "中灰底保持全部可执行但仍有少数目标显著恶化。贪心两轮反馈只在少数件改善，不能抵消受扰输入造成的退化。"
    )
    return lst


SUMMARY_LIVE = populate_summary_from_results()
add_table(
    ["序号", "项目", "填写内容"], SUMMARY_LIVE,
    widths_cm=[1.0, 3.0, 12.0], caption="表A-1 评分摘要表", font_size=BODY_PT,
    align_center_cols=[0], header_fill="D9E2F3",
)

page_break()

# ============================================================================
# TOC (page numbers are measured from the generated PDF and filled in pass 2)
# ============================================================================
pp = doc.add_paragraph()
pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
pp.paragraph_format.space_before = Pt(4)
pp.paragraph_format.space_after = Pt(12)
r = pp.add_run("目　录")
set_run_fonts(r, cn="黑体", en=EN_BODY, size=17, bold=True)
toc_items = [
    "1 任务概述", "2 网络框图及各部分详细说明", "3 网络涉及的基本概念与基础理论",
    "4 网络训练算法介绍", "5 实验数据集介绍", "6 实验环境搭建过程与截图",
    "7 实验步骤与过程截图", "8 实验结果与分析", "9 体会总结", "10 参考文献",
    "11 代码清单",
]
for item in toc_items:
    par = doc.add_paragraph()
    par.paragraph_format.first_line_indent = Pt(0)
    par.paragraph_format.space_before = Pt(4.5)
    par.paragraph_format.space_after = Pt(4.5)
    par.paragraph_format.tab_stops.add_tab_stop(Cm(15.8), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    r = par.add_run(item + "\t" + str(TOC_PAGES.get(item, "00")))
    set_run_fonts(r, cn="宋体", en=EN_BODY, size=11.0)

par = doc.add_paragraph()
par.paragraph_format.first_line_indent = Pt(0)
par.paragraph_format.space_before = Pt(18)
r = par.add_run("前置材料：封面；评分摘要表（表A-1）。正文第1—8节按报告页数口径统计；第9—11节、参考文献与代码清单不计入该页数。")
set_run_fonts(r, cn="宋体", en=EN_BODY, size=9.5, color=(0x47, 0x55, 0x69))

page_break()

# ============================================================================
# 1 任务概述
# ============================================================================
h("1 任务概述", 1)
h("1.1 研究背景与问题", 2)
p("在工业软件中，CAD 模型不仅是一份三角网格，更包含可编辑的参数、草图约束和建模特征历史。实际维修、仿制或沿用旧件时，工程人员常只能获得扫描或导出的 STL 网格，需要反向恢复可执行的参数化程序。CADReasoner 将这一问题表述为“看多视角图、写 CadQuery 程序、再依据几何差异改程序”的闭环：冻结或微调的视觉语言模型（VLM）接收零件多视角渲染，输出参数化 CAD 程序，执行后得到预测网格，再由目标与预测之间的几何差异驱动下一轮修正[1]。")
p("这一流程中，渲染图是模型“看见”零件的唯一视觉接口。CADReasoner 默认把目标网格排成六张正交视图与两张等轴测视图的 4×2 拼图；图像一旦在视角覆盖、空间分辨率或前景与背景的对比上发生变化，视觉 token 的清晰度、完整性和统计分布也会改变。然而，生成程序是否可执行与几何误差大小并不等价：语法正确但拓扑错误的程序仍可能成功导出 STL，几何看似接近的零件也可能因孔洞遗漏而产生较大误差。")
p("因此，本文按课程报告方向一的 G2 选题，固定同一冻结检查点、同一目标集合和同一解码策略，只改变输入渲染质量，观察 CadQuery 程序的可执行性、无效模式以及 Chamfer Distance（CD）如何变化，并特别检查第二轮几何反馈是否仍能改善结果。")

h("1.2 输入、输出与研究边界", 2)
p("本文一次试验的输入是目标 STL 经渲染前端得到的 RGB 图像。首轮仅输入目标件的绿色着色多视角图；若首轮程序成功执行并产生有效 STL，第二轮再把目标与首轮预测叠加重渲染（目标在绿色通道、预测在红色通道），并把首轮生成的程序文本作为历史条件一并输入。输出包括逐 token 解码得到的 CadQuery 源代码、字符串原样保存的 Python 文件、执行导出的预测 STL、运行日志、执行结果与几何指标。")
p("研究对象限定为课程案例 5 使用的图像单模态权重 kulibinai/cadreasoner。CADReasoner 原论文还讨论点云分支和跨模态融合分支；本文既不修改它们，也不把点云分支写成已做实验。模型在全过程中保持只读、推理模式，唯一改变的是输入前端。")

h("1.3 研究问题与预期难点", 2)
p("围绕 G2，本文设置四个研究问题：RQ1，减少参与渲染的视角数量，是否会降低程序可执行性并增大几何误差；RQ2，降低或提高送入模型的有效分辨率，误差如何变化，分辨率是否“越高越好”；RQ3，在光照、视角和网格归一化不变时只改背景颜色，输出对背景是否敏感；RQ4，在默认与受扰渲染下，第二轮几何反馈能否稳定改善首轮程序。")
p("预期难点主要有三点。第一，可执行率与 CD 的分母不同：失败样本没有预测网格，不能计算 CD，也不能被悄悄删除。第二，官方评测使用经过归一化的网格并依赖随机表面采样，指标口径、采样点数和随机种子必须固定。第三，课程数据规模有限：small_test 只有 1 个 STL，即使全部成功，单件样本的百分比也只有 0% 或 100% 两种取值，只能做流程验证，不能据此声称模型泛化能力。因此本文把课程提供的全部本地候选件固定纳入探索性对照，并明确其非独立基准性质。")

h("1.4 本文实际完成的工作", 2)
p(f"本文没有停留在文献综述或复述 Notebook 输出，而是在独立工作目录中实现了可复现的受控推理与审计程序：7 种渲染条件（1 个默认基线＋6 个单因素扰动）在 11 个本地 STL 上运行。每条记录保存输入图哈希、真实视觉 token 数、生成 token 数、原样源代码、隔离执行日志、失败类型、网格统计和原始/官方尺度 CD。对首轮已产生有效网格的组合继续第二轮；若首轮不可执行，则按“无有效几何反馈”记录为未尝试，而不是当作成功。本人新增的代码、汇总表与报告初稿已公开于 https://github.com/ruin-link/g2-cadreasoner-render-ablation 。")

# ============================================================================
# 2 网络框图及各部分详细说明
# ============================================================================
h("2 网络框图及各部分详细说明", 1)
h("2.1 总体数据流", 2)
p("图1给出实际参与推理的 CADReasoner 图像单模态结构。上半部分为视觉通路：STL→VTK 多视角渲染→Qwen2-VL 图像处理器[2]→视觉编码器→视觉–语言 Merger。下半部分为语言与执行通路：上轮程序文本经嵌入后与视觉 token 一同进入因果语言解码器，逐 token 输出 CadQuery 源码，再在隔离进程中执行导出 STL。两轮之间既回送程序文本，也回送预测网格的渲染叠图，形成“生成—执行—比较—修正”的闭环。需要强调，图1是按部署包实际配置、权重文件与源码核对后绘制的本文对象，不是对论文全部分支的泛化示意。")
add_picture(ASSETS / "fig1_architecture.png", 15.8, "图1  CADReasoner 图像单模态受控推理结构与本文改造边界")

h("2.2 视觉前端与输入组织", 2)
p("原仓库 visualization.Plotter 默认维护 −Z、+Z、+Y、−Y、+X、−X 六个正交相机，并额外使用两个等轴测相机 Iso 与 −Iso，共八个视点。每格渲染尺寸 view_img_size 在基线中为 238；VTK 先在 2 倍离线缓冲绘制，再用双线性缩略到单格，按两列四行拼成 476×952 的 RGB 图。正交视图使用平行投影，等轴测视图使用透视投影，并按坐标对齐约定翻转部分视图；目标件用绿色色图，预测件用红色色图。首轮只有目标，因此图1视觉通路展示的是黑底上的绿色明暗结构；第二轮将目标绿色通道与预测红色通道合并，重叠区域呈黄色。")
p("图像处理器把图像切为 patch_size=14 的块。视觉编码器进行空间 2×2 合并后，每个语言模型可见的视觉 token 覆盖 28×28 像素。基线 476×952 图像在处理器中产生 image_grid_thw=[1,68,34]，即 68×34=2312 个视觉 patch，经四合一压缩后为 578 个视觉 token。实测 processor 返回的 pixel_values 形状为 [2312,1176]；首轮 input_ids 长度为 605。该数值来自本次实际张量记录，而非仅按公式推测。")

h("2.3 各模块作用、形状与参数量", 2)
p("从只读权重 model.safetensors 的头部读取全部 729 个张量并按名称归组，得到总参数量 2,208,985,600（约 2.209×10⁹），全部以 BF16 存储，权重文件 4,418,050,848 字节。表1列出各主要模块的输入输出、作用与实测参数量。占比以总参数为分母，四舍五入到 0.01%；因此个别极小项显示 0.00% 并不表示没有参数。")
add_table(
    ["模块", "作用与输入→输出", "参数量", "占比"],
    [
        ("多视角渲染（无参数）", "STL 顶点/面片→RGB 拼图；基线 476×952×3，8 个视点", "0", "—"),
        ("图像处理器（无参数）", "归一化、切 patch；[3,476,952]→pixel_values [2312,1176]、grid [1,68,34]", "0", "—"),
        ("Patch Embedding", "将 3 通道 2×14×14 时空块投影到宽 1280；权重形状[1280,3,2,14,14]", "1,505,280", "0.07%"),
        ("视觉 Transformer ×32", "全局自注意力提取多视角特征，输入输出均为每 token 1280 维", "629,678,080", "28.51%"),
        ("视觉–语言 Merger", "层归一化后以两层 MLP 将 4 个合并 patch 的 5120 维投影到 1536 维", "34,087,936", "1.54%"),
        ("词嵌入", "词表 V=151936、hidden=1536 的 token 嵌入，同时作为绑定输出投影的权重", "233,373,696", "10.56%"),
        ("Qwen2-VL 解码器 ×28", "因果自注意力与前馈网络；hidden=1536、MLP 中间维 8960，输出上下文表示", "1,310,339,072", "59.32%"),
        ("最终层归一化", "对最后一层隐状态做归一化，便于输出词表 logits", "1,536", "0.00%"),
        ("合计", "视觉塔 665,271,296（30.12%）＋语言侧 1,543,714,304（69.88%）", "2,208,985,600", "100%"),
    ],
    widths_cm=[3.3, 8.15, 2.6, 1.65], caption="表1  实际加载的 CADReasoner 图像分支模块与参数量",
    source="数据来源：只读模型权重头部的张量名称与形状；本实验未训练，不新增参数。", font_size=BODY_PT,
    align_center_cols=[2, 3], bold_rows=[8],
)

p("视觉塔由 32 个宽度 1280 的块构成，配置中每块注意力 16 头。语言部分隐藏维 1536，共 28 层；每层查询投影为 1536→1536，而键、值投影均为 1536→256，对应 12 个查询头分组共享 2 组键值头，即分组查询注意力（GQA）。每个解码块约有 4679.8 万参数，28 层合计约 13.10 亿。配置中词表为 151936；检查点未单列独立的 lm_head.weight，因此本文按绑定词嵌入权重理解输出投影，不重复计入参数。")
p("本文的工程改动仅位于最左侧渲染前端：在子类中改变可见视点集合、单格尺寸及背景合成，并按新拼图尺寸调用原处理器；模型结构、层数、通道数、预训练权重、提示词模板和解码逻辑均未改动。这使后文的输出差异只能归因于输入处理与模型自身条件分布之间的相互作用，而不是网络容量或训练变化。")
h("2.4 从结构图理解本文的可干预点", 2)
p("从图1可见，本文能介入的只有蓝色视觉通路最左端的渲染前端。红色/绿色几何叠图本身不进入额外卷积或图神经网络，而是被压成普通RGB拼图后与语言 token 一样进入同一主干；所谓“几何反馈”是输入构造与代码条件共同形成的闭环，而不是网络内部新增的几何推理模块。因此，当视角、尺寸或颜色统计改变时，视觉编码器输出的 token 内容与数量随之变化，但它的权重没有机会在测试时适应。这一结构性事实决定了后文应把退化理解为预训练表征的分布外敏感性，而非模型参数被破坏。")

# ============================================================================
# 3 基本概念与基础理论
# ============================================================================
h("3 网络涉及的基本概念与基础理论", 1)
h("3.1 从图像块到视觉 token", 2)
p("与逐像素输入的全连接网络不同，视觉 Transformer 先把二维图像划分为固定大小且不重叠的 patch，再对每个 patch 做线性投影得到嵌入向量。Qwen2-VL 的图像分支通过二维卷积式 patch embedding 完成这一映射，并加入位置相关信息，使后续注意力能够区分“左上角的孔”和“右下角的缺口”。本研究的输入宽高是 14 与 28 的整数倍，因而可以被规则切块；降低有效分辨率时，图像面积缩小为基线的约四分之一，视觉 token 从 578 降至 128；提高分辨率时面积约为四倍，token 数增至 1152。")
p("本文只改变输入的像素排布和 token 数，没有改视觉塔权重。若训练阶段主要由某一分辨率和背景分布主导，测试时突然压缩 token 或改变明暗统计，就会形成输入分布偏移。高分辨率虽保留更多边缘像素，却同时增加序列长度、改变位置编码范围和自注意力计算图；因此“看得更清楚”并不必然等价于“下游程序更正确”，这是需要由实验检验而非先验断言的命题。")

h("3.2 缩放点积注意力、多头机制与 GQA", 2)
p("Transformer 的核心是缩放点积注意力。设查询矩阵 Q、键矩阵 K、值矩阵 V，每个头的维度为 d_k，则一个头的输出为 Attention(Q,K,V)=softmax(QKᵀ/√d_k)V。QKᵀ 衡量每个查询 token 与各键 token 的相关性，除以 √d_k 防止维度增大时点积方差过大、softmax 饱和；softmax 将分数归一成权重后对 V 加权求和。多头注意力把输入投影到若干子空间并并行计算，再拼接各头输出，使不同头可关注轮廓、孔洞、对称性或长程对应等不同模式。")
p("解码器是因果的：位置 t 的查询只能看到 t 及之前的 token，训练时通过因果掩码一次并行计算整个序列，推理时则只能逐 token 递推。为降低键值缓存和投影开销，Qwen2-VL 语言塔采用 GQA[2]：12 个查询头分成 2 组，每组共享同一个键头和值头。这既保留了多查询视角，又让 K/V 宽度仅 256 而非1536。视觉编码器内部主要是对视觉 token 的双向全局注意力；到了语言解码阶段，视觉 token 位于条件前缀，生成代码 token 以自回归方式依次关注条件与已生成前缀。")

h("3.3 自回归代码生成与交叉熵", 2)
p("给定视觉 token 集合 I 和文本上下文 x，解码器建模联合概率 p_θ(y|x,I)=∏_{t=1}^{T}p_θ(y_t|y_<t,x,I)。每一步先由隐藏状态经绑定词嵌入的输出投影得到词表 logits，再选取下一 token。本文推理采用贪心解码：每一步选择条件概率最大的 token，不进行随机采样，因此同一权重、同一输入、同一硬件执行路径下输出不受采样温度影响。最大新生成 token 数固定为 1200；若 1200 步后仍未自然结束，截断源码极可能引发语法错误，这一情形属于资源预算内的生成失败，本文单独记录其是否触及 token 上限。")
p("训练时的监督信号是目标程序 token 的负对数似然，即逐 token 交叉熵损失 L=−Σ_t log p_θ(y_t*|y_<t*,x,I)。它不直接比较最终 STL 的几何坐标，而是把“正确程序”拆解为可学习的条件 token 分布；对于代码这种离散、长程依赖且语法严格的输出，token 级似然提供了密集梯度，却并不保证所有局部 token 正确就一定导出有效几何。因此本文同时考察程序层可执行性、STL 层有效性和几何层 CD，三者不可互相替代。")

h("3.4 迭代几何反馈与评价指标", 2)
p("首轮生成后执行程序得到预测网格 P，将其与目标网格 T 中心对齐、按最大边长归一并叠加渲染，形成第二轮除程序文本外的几何差异证据。设计理想是让模型看到“预测多了什么、少了什么”后修改代码。需要注意，第二轮模型不仅接收差异图，还接收上一轮已生成的源码前缀；若首轮代码冗长或错误，模型可能延续重复模式，因此迭代收益是经验问题而不是数学保证。")
p("Chamfer Distance 衡量两个表面上点到点集合的双向最近距离。记从 T 和 P 表面分别均匀采样 N_T、N_P 个点为 {t_i}、{p_j}，本部署脚本采用对称平方距离：CD=1/N_P Σ_j min_i ‖p_j−t_i‖² + 1/N_T Σ_i min_j ‖t_i−p_j‖²。数值越小表面越接近。原评测先把预测与目标各自去中心、按最大范围缩放到单位量级，再平移到[0,1]立方体附近，以减弱绝对尺寸和坐标原点差异；采样数为每网格8192点，报告时把原始 CD 乘以 1000，本文记作 CD×10³。该指标只比较表面点云，对内部结构、封闭拓扑和功能特征的对应不作直接判断。")
p("体积交并比定义为 IoU=Vol(T∩P)/Vol(T∪P)，取值0到1，越大表示实体重叠越好。本环境官方脚本用网格布尔交计算交集体积，但部署的 Trimesh 4.5.3 没有任何可用布尔引擎，官方函数捕获异常后返回 None；这属于环境导致的后验不可识别，不能把缺失当作0，也不能伪造IoU。程序可执行率则定义为在固定超时和隔离环境下正常结束、且按原约定成功导出非空 STL 的生成数除以尝试数；仅语法通过或仅打印代码不算可执行。")
p("把上述指标放回Qwen2-VL的生成机制，可以形成三条待检验的误差路径：输入证据不足或模糊时，视觉 token 对正确几何的约束变弱，解码器更依赖语言先验补全常见CAD语句；输入分布偏离预训练风格时，即使图像仍含丰富信息，模型也可能选择错误的结构模板，表现为可运行但CD很大的程序；当首轮代码已经很长或几何已经错误时，第二轮文本条件与叠图可能强化原有模式，使修正反而增加误差。后文第8节将分别检查可执行数量、有效CD分布及配对方向是否支持这些解释。")

# ============================================================================
# 4 训练算法
# ============================================================================
h("4 网络训练算法介绍", 1)
h("4.1 原论文的监督微调与课程式训练", 2)
p("CADReasoner 以 Qwen2-VL 2B 为语言–视觉主干，在 CAD-Recode 的程序语料上做有监督微调（SFT）。论文给出的关键不是普通的一次性代码模仿，而是让同一个共享检查点既学会从目标生成初始程序，又学会在看过自身重建误差后编辑程序[1]。课程分三阶段：阶段 A 用真实程序作监督，让模型从目标证据生成初始 CadQuery 代码；随后让当前模型对训练形状自行产生预测程序，形成带误差的路线；阶段 B 在这些模型自身输出上训练修正；再滚出两步预测进入阶段 C，扩展修正视野。因为仅在人工给定程序上训练容易退化为强单轮预测、缺少修正学习信号，这种递进式的 on-policy 路线把监督逐步对齐到模型真实会犯的错误分布上。")
p("本研究复用的是已经完成上述训练的公开权重，不在本地重新执行三阶段课程，也不做 LoRA、提示微调或继续训练。因而本节说明的是被测网络的训练来源与损失含义；第7节的实验算法是冻结模型条件下的受控推理算法，两者不能混写。")

h("4.2 损失、优化器、调度与正则化", 2)
p("原训练目标为程序 token 的教师强制交叉熵。本地数据整理函数把系统与用户条件位置以及填充位置的标签置为 −100，只在助手回答的目标程序 token 上计入损失。选择交叉熵的理由是输出为离散词表上的自回归分类分布；标签平滑不是必需条件，且 −100 忽略使模型学习“看到什么样的图与历史程序，接着应写哪个代码 token”，而无需为渲染和提示词位置预测无意义标签。")
p("论文正文重点报告了课程式数据组织；本地公开训练入口反映的超参配置如表2左列。优化器由当前 Transformers 4.50.3 的 Trainer 默认取 adamw_torch，即带解耦权重衰减的 AdamW；模型以 torch.bfloat16 加载以降低显存。学习率2×10⁻⁴配合余弦退火，使前期较快适配 CAD 程序格式、后期平滑收敛；1000步线性预热避免初期大梯度破坏预训练表示；权重衰减0.01用于抑制权重过大，按评估频率保存最佳而非固定最后一版。这里的2个epoch与有效全局批量32是仓库脚本的配置事实，不应与论文中各阶段具体数据规模或步数混同。")

add_table(
    ["原仓库训练配置（论文课程实现）", "本文推理配置（受控实验固定）"],
    [
        ("主干 Qwen2-VL 2B，单个共享检查点；全参数做 SFT", "同一 kulibinai/cadreasoner 权重；全部参数冻结，不更新梯度"),
        ("优化器 adamw_torch；学习率 2×10⁻⁴；余弦调度；warmup=1000 步", "不调用反向传播；无优化器状态；仅前向生成"),
        ("权重衰减0.01；num_train_epochs=2；BF16 权重", "BF16 权重；每个条件重新设定 seed=42；CUDA TF32关闭"),
        ("每卡批量由调用者给出，梯度累积补足目标全局批量32", "batch_size=1；FP32 输入张量送入 BF16 模型"),
        ("按验证损失评估选最佳检查点，保留最近2个", "输入固定、权重固定；无验证选模"),
        ("课程 A/B/C：真实程序→一步自预测→两步展开（论文[1]）", "贪心 do_sample=False；仅2轮；max_new_tokens=1200；前序程序前1200字符"),
    ],
    widths_cm=[7.9, 7.9], caption="表2  原训练配置与本文冻结推理配置的对照", font_size=BODY_PT,
)

p("表2同时提醒读者：论文的贡献在训练闭环，而本文的变量在测试输入。选择 AdamW、余弦调度、预热、权重衰减等是在说明原模型如何得到；由于本研究没有重新训练，这些超参不参与本文结果的随机波动。将推理固定为贪心是刻意的实验设计：G2关注渲染因素，若使用温度1.2的随机采样或多候选 beam，生成差异会混合采样噪声，少量样本下无法区分；代价是只能观察单条高概率路径，不代表模型多候选选择后的最佳能力。", first_indent=True)

h("4.3 冻结推理的可复现控制", 2)
p("每次生成前调用 PyTorch 手动设置 CPU/CUDA 随机种子42，关闭矩阵乘与 cuDNN 的 TF32；模型处于 eval 模式且不启用梯度。第一轮历史文本使用部署代码的固定前缀 import cadquery as cq；第二轮读取上一轮未经人工改写的 generated.py，仅截取前1200个字符，与原数据加载器 max_generated_code_len=1200 的行为一致。每轮只保留一个候选，不做事后挑选、不修复模型代码、不改变大小写或缩进。CD 的 Trimesh 表面采样者在每次调用前同样重置 NumPy 随机种子42。上述设定使实验重在观察真实失败，而不是让各条件得到最优照顾。")
p("还必须区分“模型训练目标”与“本实验选择目标”。原训练以程序似然损失得到生成能力；本实验不优化任何参数，只改变条件输入并观察输出。对同一权重，贪心路径在每个条件内是确定的，但渲染与模型计算在GPU上可能存在底层浮点舍入差异；因此报告保存了每轮输入图、张量形状、输出token数、完整文档文本和原始指标，以便对任何异常逐条回溯，而不是仅凭汇总分数下结论。")

# ============================================================================
# 5 数据集
# ============================================================================
h("5 实验数据集介绍", 1)
h("5.1 数据来源、规模与划分", 2)
p("原论文的训练语料为程序化生成的 CAD-Recode，并在 DeepCAD、Fusion360、MCB 等公开基准上评价[1]。本文没有下载或重训这些大规模基准，也不把论文报告的基准数字移植为本实验结果。课程部署包已随附的评估候选只有小规模本地数据；逐文件按内容哈希去重后共11个不同目标，分为三组：small_test 1个；cad-recode-v1.5-demo 的训练样子目录7个；同一演示子集的验证样子目录3个。具体清单见表3，文件均只读使用。")
add_table(
    ["来源子目录", "目标ID（文件名去扩展名）", "数量", "原始网格观察（用于识别形状类型）"],
    [
        ("CADReasoner/data/small_test", "00000093", "1", "约1.0×0.91×0.084归一坐标，三孔圆弧支架类，薄板平面件"),
        ("…/cad-recode-v1.5-demo/train", "0, 1, 10, 100, 10000, 10001, 10002", "7", "演示训练样；包围盒最大边长约200，含不同比例支架/块体"),
        ("…/cad-recode-v1.5-demo/val", "1000, 20001, 30000", "3", "演示验证样；形状与尺寸各异，非独立公开测试全集"),
        ("合计（按文件内容去重）", "11个唯一STL", "11", "1个small_test＋10个演示样；其中7个train、3个val"),
    ],
    widths_cm=[4.35, 4.55, 1.25, 5.65], caption="表3  本文实际评估的课程本地目标清单", font_size=BODY_PT,
    align_center_cols=[2],
)
p("这里必须明确“划分”的含义。本文是推理型敏感性分析，不进行训练或模型选择，因此11件全部作为评测目标，没有另外划出训练/验证集。表3中的 train/val 只是课程演示子目录的原名：small_test 仅1件，单独看不足以估计失败率；10件演示样是否曾出现在公开预训练语料的训练划分中无法由本地文件独立核实，所以它们只是方便得到多种几何的探索性压力集。将它们合并报告可观察不同形状上的方向一致性，但所有比例与中位数仍应视为课程小样本试点，而非对 CADReasoner 泛化性能的无偏估计。")

h("5.2 预处理与数据增强", 2)
p("对目标的预处理分为几何与视觉两层。几何层用 Trimesh 读取 STL；官方评测对目标和预测各自平移到包围盒中心、将最大包围范围缩放为1，再平移到以0.5附近为中心的统一尺度，从而对绝对尺寸、平移和统一缩放不敏感。渲染层沿用原 Plotter：目标网格被平移居中并按最大跨度换算到内部渲染尺度，再经固定相机、CTM 颜色图和背景投影为八视图。基线图像可直接送入处理器；变分辨率组同步改原生单格像素数与处理器目标尺寸，变背景组在保留前景明暗强度的前提下替换底色。")
p("本文未使用旋转、裁剪、颜色抖动、Mixup 或任何训练增强。渲染视角、分辨率和背景是研究中的受控自变量，不是用于扩充训练集的增强策略；同一目标在不同条件下的结果按配对观察报告，而不是当成多个独立新样本。原始目标的 SHA-256 与训练脚本、推理脚本哈希写入运行清单，确保后续可追溯。")
p("预处理一致性通过三项检查保证：其一是空间归一化只在渲染与官方CD内部按各自固定规则进行，并未对不同条件施加不同尺度；其二是基线拼图宽高、处理器目标与原始训练配置一致，其余处理只改声明的一个因素；其三是同一条件下所有目标使用相同程序、相同处理器与同一权重。输入图均保存实际RGB像素，因而可以区分“模型失败”与“渲染子进程报错导致无输入”这两种性质不同的问题；正式队列未出现后者。")

# ============================================================================
# 6 环境
# ============================================================================
h("6 实验环境搭建过程与截图", 1)
h("6.1 硬件与软件栈", 2)
p("实验在课程部署的 Windows 本地环境完成。宿主机为 Windows 10（内核10.0.19045），Intel 处理器提供20个逻辑核心，物理内存15.72 GiB；CUDA 可用设备1块 NVIDIA GeForce RTX 3060，显存12288 MiB（12.00 GiB），NVIDIA 驱动版本536.23。GPU计算环境为课程虚拟环境 D:\\cadreasoner_env，解释器 Python 3.11.17，PyTorch 2.8.0+cu128 对应 CUDA runtime 12.8。整个实验仅在这个既有环境中运行，没有修改原始环境或安装新包。")
p("关键库实测版本为 Transformers 4.50.3、huggingface_hub 0.34.4、qwen_vl_utils 0.0.10；几何链为 CadQuery 2.5.2、Trimesh 4.5.3、PyVista 0.46.3、VTK 9.5.2[3-5]；数值与图像库为 NumPy 2.2.0、SciPy 1.14.1、Pillow 11.3.0。图2是在本机 http://localhost:8888 的 JupyterLab 网站内打开证据 Notebook、实际执行环境检查后用浏览器截取的真实截图；截图只裁去下方被Jupyter通知遮住的空白区，未改动任何输出。图中时间戳为2026-12-17 10:02:21 +0800，可同时看到Notebook路径、版本与GPU信息。它显示Trimesh的boolean engines_available为空集合，为后文IoU不可计算提供了直接的现场证据。")
add_picture(ASSETS / "fig2_environment.png", 15.0, "图2  JupyterLab网站内现场执行并截取的环境检查：路径、版本、GPU与离线缓存可识别")

h("6.2 模型加载与离线性", 2)
p("课程 JupyterLab 已由 D:\\cadreasoner_env\\python.exe -m jupyterlab 在本机8888端口提供，Notebook 与数据位于课程部署包。最初按仓库名加载时，Transformers 在强制离线模式下未从默认缓存解析到配置并报连接错误；检查本地 hub 的 refs/main 后，确认快照 f39c1a30… 完整存在，改为直接把该只读快照目录传给 AutoProcessor 与 Qwen2VLForConditionalGeneration，同时保留 HF_HUB_OFFLINE=1。此后未发生任何网络权重下载，加载约8.2秒，权重文件字节数与配置均写入清单。该问题及解决过程也说明离线复现必须固定缓存快照，而不能依赖在线仓库的浮动解析。")
p("为遵守课程手册对案例5的边界，本文没有点 Run All，没有改动 Notebook、portable_paths、test.py、evaluate.py、任何 .py 或 .pth/.safetensors 原文件。所有新增代码放在独立工作区 g2_study 中，仅以只读方式导入原 Plotter 与官方指标函数；模型在设备上常驻于本次独立进程，逐条件切换处理器尺寸，推理前后清理 CUDA 缓存并读取实际显存峰值。")

# ============================================================================
# 7 步骤与过程
# ============================================================================
h("7 实验步骤与过程截图", 1)
h("7.1 实验设计：单因素受控对照", 2)
p("实验以默认配置为共同基线，每次只改一个因素，其余因素固定，不进行全因子笛卡尔组合。这样做的原因是小样本下全因子会迅速增加试验次数而难以区分主效应，先做单因素筛选更利于把差异与具体输入变化对应。7种条件的操作定义见表4；其中8视角为基线，其余6种分别属于视角数（4、2）、有效分辨率（低、高）和背景（白、中灰）三个因素。")
add_table(
    ["条件标识", "因素与水平", "实际渲染视点", "单格像素", "处理器目标/实测RGB", "视觉token"],
    [
        ("base_8v_native_black", "基线（参照）", "6正交＋2等轴测", "238", "476×952×3", "578"),
        ("views4_native_black", "视角数=4", "−Z,+Z,Iso,−Iso", "238", "476×952×3（下两行黑）", "578"),
        ("views2_native_black", "视角数=2", "仅 Iso,−Iso", "238", "476×952×3（下三行黑）", "578"),
        ("res_low112_black", "有效分辨率低", "同基线8视图", "112", "224×448×3", "128"),
        ("res_high336_black", "有效分辨率高", "同基线8视图", "336", "672×1344×3", "1152"),
        ("bg_white", "背景=白色#FFFFFF", "同基线8视图", "238", "476×952×3", "578"),
        ("bg_gray", "背景=中灰#808080", "同基线8视图", "238", "476×952×3", "578"),
    ],
    widths_cm=[3.4, 2.25, 2.8, 1.35, 3.9, 1.55], caption="表4  G2受控渲染条件及实际输入规模", font_size=BODY_PT,
    align_center_cols=[3, 5], header_font_size=BODY_PT,
)
p("视角数处理在两个层面保持可比：输出画布仍为原始4×2的476×952，处理器仍接收相同网格与578个视觉token，只把未渲染的格位留作纯背景。原 Plotter 的拼图初始化底色是白色，若直接删视图，空位会变成高亮白块并额外改变亮度分布；因此本文在子类里只把未填的纯白空单元还原为与其余空背景相同的黑色。这样4视角、2视角与基线差异来自可见视点覆盖，而非输入总面积或补丁总数的变化。")
p("分辨率处理则必须同时改变原生渲染与处理器目标。若只缩小VTK原生单格却仍要求处理器上采样到476×952，模型token数不变，测到的是抗锯齿/模糊而非有效视觉token预算。本文选取两个同为28倍数且适合4×2布局的尺寸：低档单格112，拼图224×448，实测视觉token128；高档单格336，拼图672×1344，实测1152；基线578。两者相对基线分别约22.1%与199.3%的视觉token量。显存方面，高档在所有目标中的单次峰值显存最高为7.86 GiB，仍低于12 GiB，没有因显存不足被丢弃的样本。")
p("背景处理保持八个视点、绿色目标着色、相机、光照与前景强度不变，只替换底色。首轮原前景在黑底上为(0,G_gt,0)；次轮预测红通道强度R_pred与目标绿通道G_gt同时存在。对任意选定底色B，本文用α=max(R_pred,G_gt)/255做前景覆盖比例，输出B·(1−α)+(R_pred,G_gt,0)。当B=(0,0,0)时该式严格退化为原红/绿通道合并算法，因此基线不变；白底时绿色被合成为较浅的亮绿/青绿，中灰底时保留较暗边缘的对比，次轮叠加也真正落在同一底色的不透明画布上，而不是又变回黑底。该操作定义的是实际送入处理器的RGB底色变化，需与直接改VTK清屏色可能产生的边缘混合差异区分。")

h("7.2 执行步骤与审计记录", 2)
p("第一步，清点11个本地STL并按文件内容去重，读取顶点、面片、包围盒、闭合性与哈希；确认 small_test 的00000093在默认VTK下可渲染、可执行并产出有效网格，且其CD量级与课程示例相符，再把同一受控程序扩展到其余演示件。第二步，对每个条件先启动独立CPU渲染子进程生成真实输入PNG与原始目标/预测图，保存尺寸、视点列表、底色与像素哈希。第三步，主进程按表4设置尺寸加载处理器，严格按初始前缀或截断的上轮程序构造同一聊天模板；CUDA同步计时，记录输入ID形状、pixel_values形状、image_grid_thw与生成的每段文本。第四步，在隔离Python子进程执行生成源码，超时60秒；按与原仓库一致的 r.val()、Faces()>2 和导出接口判定，保存exec_result及原始stdout/stderr。第五步，有效网格交官方CD函数计算并记录网格体积/面积等诊断；仅首轮执行成功且产生有效STL才进入第二轮。最后生成条件级与逐目标表，不删除任何失败记录。")
p("图3直观展示本文实际送入模型的输入。为便于同页比较，子图仅做等比例缩放与排版标注，几何和色彩未再编辑：从左到右分别为默认8视角原生黑底的目标件、4视角（下面两行是未渲染的黑背景）、仅2个等轴测视角、低分辨率224×448经等比放大展示、高分辨率672×1344缩小展示、白底以及中灰底。可以看到，减视角保留全局轮廓但丢失正交投影证据；低分辨率下小孔和边缘出现明显像素化，高分辨率轮廓更细但token翻倍；白底前景变浅、绿白亮度差缩小，中灰底的暗部轮廓仍较清楚。这些仅是输入层的可见差异，它们是否导致生成错误必须结合后文输出。")
add_picture(ASSETS / "fig3_input_treatments.png", 15.8, "图3  小目标00000093在七种条件下实际输入模型的渲染图（首轮）")
p("图4是在同一JupyterLab网站内运行证据Notebook 02_runtime_evidence、读取原始实验产物后截取的真实浏览器截图。该Notebook在执行时调用只读审计脚本，逐个打开artifacts/main下对应轮次的generation.json、exec_result.json与metrics.json；输出时间戳为2026-12-17 10:03:29 +0800。截图展示目标00000093在默认基线、4视角、低分辨率三个条件下的实际证据：默认基线两轮均生成有效STL（178484字节）且CD×10³=0.088980；4视角首轮可执行但CD升至3.376810，次轮用尽1200 token后SyntaxError；低分辨率首轮同样因预算耗尽语法失败，故按协议不运行次轮。这里只选三个条件用于过程展示，完整7条件×11目标统计仍以第8节及原始文件为准。")
add_picture(ASSETS / "fig4_run_log.png", 15.5, "图4  JupyterLab网站内实时审计原始产物的真实截图：冻结配置、生成预算、执行结果与CD记录")
h("7.3 指标实现核验与统计口径", 2)
p("指标计算直接导入原仓库 evaluate.py 的 compute_cd_iou，而不是另写一个名称相同但定义不同的距离。该函数先把目标与预测各自归一化，再对每个网格均匀采样8192个表面点，分别计算双向平方最近邻距离之和；我们保存的cd_raw是其原值，表中cd_x1000=cd_raw×1000，与仓库最终报告把中位数乘1000的口径对应。推理期间用于候选评分的另一套30,000点近似只服务于原模型反馈选择，并不作为本文报告数值。每次调用前固定NumPy随机种子42；单件样本的指标即该件的值，跨件中位数与均值均在有效输出上按件等权计算。")
p("可执行与网格有效分别记录。执行子进程返回成功且按 r.val() 完成导出，记execution_ok；随后Trimesh可读取、点面数非零、面积和体积有限且非零，才记mesh_valid并进入CD。本轮全部execution_ok记录也都通过了有效网格检查，因此两者计数相同，但报告仍保留两层定义以免把缺失当零。失败记录保留原始stdout/stderr、异常类与消息，触顶样本由生成元数据中的output_token_count=1200识别。IoU的官方函数对所有有效预测均返回None，故表5不列伪造数值；这也正是G2题目写“IoU如可算”的原因。")

# ============================================================================
# 8 Results and analysis
# ============================================================================
BG_SENTENCE = ""


def _valid(cond, it):
    return [r for r in PER if r["condition"] == cond and int(r["iteration"]) == int(it) and r["cd_x1000"] not in ("", None)]


def _cd_range(cond, it, nd=4):
    vals = sorted(float(r["cd_x1000"]) for r in _valid(cond, it))
    if not vals:
        return "—"
    return f"{float(_cd_range.median(vals)):.{nd}f}\n[{vals[0]:.{nd}f}, {vals[-1]:.{nd}f}] · n={len(vals)}"


_cd_range.median = lambda v: sorted(v)[len(v) // 2] if len(v) % 2 else (sorted(v)[len(v) // 2 - 1] + sorted(v)[len(v) // 2]) / 2


def _refinement_counts():
    result = {}
    for cond in [r["condition"] for r in AGG]:
        pass
    for cond in dict.fromkeys(r["condition"] for r in AGG):
        rr = [r for r in PAIRED if r["condition"] == cond and r["iter2_attempted"] == "True"]
        imp = same = worse = invalid = 0
        for r in rr:
            a, b = r["iter1_cd_x1000"], r["iter2_cd_x1000"]
            if b in ("", None):
                invalid += 1
            else:
                diff = float(b) - float(a)
                if diff < -1e-9:
                    imp += 1
                elif diff > 1e-9:
                    worse += 1
                else:
                    same += 1
        result[cond] = (imp, same, worse, invalid)
    return result


REF = _refinement_counts()
h("8 实验结果与分析", 1)
h("8.1 总体定量结果", 2)
p("表5汇总11件目标在两个轮次上的结果。首轮每行共同分母均为11；次轮分母是该条件首轮执行成功、实际进入第二轮的尝试数，因此不同条件次轮分母可以不同，未进入第二轮的目标数等于11减去次轮尝试数。CD×10³的集中趋势用中位数表示，方括号给出有效样本范围，n为成功算出CD的件数；空值表示没有合格预测，不表示误差为0。")
main_rows = []
display_name = {
    "base_8v_native_black": "基线：8视角\n单格238·黑底",
    "views4_native_black": "4视角：−Z,+Z\nIso,−Iso·黑底",
    "views2_native_black": "2视角：仅±Iso\n黑底",
    "res_low112_black": "低分辨率\n224×448·黑底",
    "res_high336_black": "高分辨率\n672×1344·黑底",
    "bg_white": "白色背景\n#FFFFFF",
    "bg_gray": "中灰背景\n#808080",
}
for cond in display_name:
    a1, a2 = ag(cond, 1), ag(cond, 2)
    main_rows.append((
        display_name[cond],
        f"{a1['N_executable']}/{a1['N_attempted']}",
        _cd_range(cond, 1),
        f"{a2['N_executable']}/{a2['N_attempted']}",
        _cd_range(cond, 2),
    ))
add_table(
    ["渲染条件", "首轮\n可执行/目标", "首轮 CD×10³ 中位\n[最小, 最大] · n", "次轮\n可执行/尝试", "次轮 CD×10³ 中位\n[最小, 最大] · n"],
    main_rows,
    widths_cm=[3.45, 1.72, 4.05, 1.73, 4.05], caption="表5  G2全部受控条件的可执行性与几何误差实测结果",
    source="数据来源：本人运行 artifacts/main；可执行=生成程序在隔离环境正常结束并导出有效STL；CD调用原仓库函数，seed=42；IoU全部不可计算。",
    align_center_cols=[1, 2, 3, 4], header_fill="DCE6F1", first_col_left=True,
)
p(f"先看默认基线。8视角、单格238、黑底的基线首轮{ratio(BASE1)}可执行并产生有效STL，11个有效CD×10³的中位数为{fmt(BASE1['cd_median_x1000'])}，范围{BASE1['cd_min_x1000']}至{BASE1['cd_max_x1000']}，均值为{fmt(BASE1['cd_mean_x1000'])}。第二轮11件全部继续有效，可执行仍为{ratio(BASE2)}，中位数{fmt(BASE2['cd_median_x1000'])}，均值{fmt(BASE2['cd_mean_x1000'])}。中位数相对下降{(1-float(BASE2['cd_median_x1000'])/float(BASE1['cd_median_x1000']))*100:.2f}%，但均值只下降{(1-float(BASE2['cd_mean_x1000'])/float(BASE1['cd_mean_x1000']))*100:.2f}%，说明总体改善幅度有限且受个别改善件影响。图5(a)(b)把共同11件上的首轮结果放在同一坐标下比较：实心点每点代表一件，菱形是有效输出中位数，不能把没有点的条件误解为零误差。")
add_picture(ASSETS / "fig5_main_results.png", 15.8, "图5  首轮共同分母11件下的可执行数与有效输出CD分布（对数轴）")

h("8.2 三类渲染因素的影响", 2)
w41, w42 = ag("views4_native_black", 1), ag("views4_native_black", 2)
w21, w22 = ag("views2_native_black", 1), ag("views2_native_black", 2)
rl1, rl2 = ag("res_low112_black", 1), ag("res_low112_black", 2)
rh1, rh2 = ag("res_high336_black", 1), ag("res_high336_black", 2)
wh1, wh2 = ag("bg_white", 1), ag("bg_white", 2)
gr1, gr2 = ag("bg_gray", 1), ag("bg_gray", 2)
p(f"（1）视角数量。4视角条件首轮{ratio(w41)}可执行，CD×10³中位数升至{fmt(w41['cd_median_x1000'])}，范围{w41['cd_min_x1000']}至{w41['cd_max_x1000']}；2视角首轮{ratio(w21)}可执行，中位数{fmt(w21['cd_median_x1000'])}，范围{w21['cd_min_x1000']}至{w21['cd_max_x1000']}。与默认基线{fmt(BASE1['cd_median_x1000'])}相比，两个降视角条件在成功生成的输出上中位数分别约为基线的{float(w41['cd_median_x1000'])/float(BASE1['cd_median_x1000']):.1f}倍与{float(w21['cd_median_x1000'])/float(BASE1['cd_median_x1000']):.1f}倍，而且还有首轮执行失败者；即以更少成功样本为条件，误差仍呈数量级恶化。说明少量等轴测图可以凭外观轮廓生成可运行程序，却不足以约束正交尺寸、圆柱轴线和孔位等几何关系；模型用貌似合理的代码补全了错误结构。")
p("逐件对照更能看出这不是少数离群点造成的假象。4视角下件0的CD×10³由默认0.17490升至18.42326，件1由0.21686升至51.95860，件100由0.01388升至11.78818；即使4视角中误差最小的件00000093也从0.08898升至3.37681，约为自身的38倍。2视角下件20001由0.38255升至109.3335，件10000由0.05717升至179.2811；其成功件中最低的40.6718仍远高于默认基线所有11件中的最大值0.38255。也就是说，降视角并未出现“少而精”的取舍，而是在付出更多执行失败的同时，把成功输出的误差整体推高到了完全不同的量级。")
p(f"（2）有效分辨率。低分辨率首轮{ratio(rl1)}可执行，成功输出的CD×10³中位数{fmt(rl1['cd_median_x1000'])}、均值{fmt(rl1['cd_mean_x1000'])}，范围{rl1['cd_min_x1000']}至{rl1['cd_max_x1000']}；其可执行数并不比某些视角扰动低，但几何精度极差，说明“程序能跑”绝不等价于“零件做对”。高分辨率首轮{ratio(rh1)}可执行，中位数{fmt(rh1['cd_median_x1000'])}、均值{fmt(rh1['cd_mean_x1000'])}，范围{rh1['cd_min_x1000']}至{rh1['cd_max_x1000']}。两侧扰动都没有带来优于基线的几何结果，高分辨率更不是简单的越多越好：虽然轮廓像素更细、显存仍可容纳1152个视觉token，但输出偏离原训练输入分布，既出现较多可运行却几何偏差大的程序，也有运行失败或触及生成预算。低分辨率只有128个视觉token，小孔与圆弧边界被粗糙量化，模型还容易陷入重复圆弧/括号的长序列，导致生成预算耗尽而语法失败。")
p("进一步看分辨率档位，低分辨率的8个有效件全部落在70.15以上，最坏达319.27，连其“最佳”也比默认基线最差有效件0.38255高两个数量级；件100由148.12次轮恶化到275.91，而件10002由87.15降到82.36，说明同一低质量输入下反馈方向不一致。高档的9个有效件中，件20001的0.81037相对最接近自身基线0.38255，但仍约2.1倍；件100却由0.01388升到59.03585，件1000由0.10767升到124.09017。分辨率并非连续的“清晰度旋钮”，一旦同时改变原生缩放与模型输入token尺度，就可能跨出模型熟悉的分布；高分辨率增加的是细节与序列长度，并不会自动修复几何语义对齐。")
exec_fail1 = 11 - int(BASE1["N_executable"])
p(f"（3）背景颜色。白底条件首轮{ratio(wh1)}可执行、{wh1['N_valid_mesh']}件有效，CD×10³中位数{fmt(wh1['cd_median_x1000'])}、均值{fmt(wh1['cd_mean_x1000'])}，约为默认基线中位数的{float(wh1['cd_median_x1000'])/float(BASE1['cd_median_x1000']):.1f}倍；其余{11-int(wh1['N_executable'])}件分别因运行错误或触及预算而失败。白底并非使所有目标都同样糟：例如目标10000从基线0.05717变为0.10436，20001从0.38255变为0.38775，变化相对有限；但小目标00000093由0.08898升至19.75250，件30000由0.20324升至14.90598，显示部分形状的绿色明暗边界在浅色底上丢失后会被明显误读。中灰底条件首轮{ratio(gr1)}全部有效，CD×10³中位数{fmt(gr1['cd_median_x1000'])}、均值{fmt(gr1['cd_mean_x1000'])}：中位数仅比基线高{(float(gr1['cd_median_x1000'])/float(BASE1['cd_median_x1000'])-1)*100:.1f}%，但均值约为基线{float(gr1['cd_mean_x1000'])/float(BASE1['cd_mean_x1000']):.2f}倍，反映其误差分布重尾。逐件看，件1、1000、10000、20001与各自基线的相对差均不足0.5%，件100甚至由0.01388降至0.00635；但件10002由0.13329升至0.72639（5.45倍），件30000由0.20324恶化至2.42029（11.91倍）。因此中灰底没有像白底那样破坏多数程序的可执行性，却仍非严格不变：它对部分几何的输出存在明显个体敏感性，均值比中位数更能揭示少数恶化件。")

h("8.3 第二轮几何反馈的收益与风险", 2)
p("图6逐目标比较进入第二轮的配对输出：绿色为CD较首轮下降，灰色为数值不变，红色为上升，深红为该条件首轮可执行但第二轮执行失败。没有首轮有效网格的条件不会凭空产生几何叠加反馈，故为空行。")
add_picture(ASSETS / "fig6_refinement.png", 15.5, "图6  仅对首轮可执行目标继续第二轮后的CD走向与失效计数")
bi, bs, bw, bv = REF["base_8v_native_black"]
p(f"默认基线的11个配对中，{bi}件下降、{bs}件不变、{bw}件上升、{bv}件次轮失败。唯一改善的是演示件0：CD×10³由0.174904降至0.163580，绝对变化仅−0.011324（相对−6.47%）；其余10件与首轮数值一致，说明在该贪心单候选设置下，模型多数情况下沿用了已能给出相近轮廓的程序，反馈并未带来普遍的大幅迭代收益。这与原论文强调的迭代潜力不矛盾：原论文在更大模型训练课程和基准上评价，而本地小样本、仅两轮、贪心且生成长度有限的部署更保守；我们的数据只能说明“并非每件都会改善”。")
p(f"受扰条件下的次轮更不乐观。4视角配对（{sum(REF['views4_native_black'])}件尝试）结果为下降{REF['views4_native_black'][0]}、不变{REF['views4_native_black'][1]}、上升{REF['views4_native_black'][2]}、失败{REF['views4_native_black'][3]}；2视角为下降{REF['views2_native_black'][0]}、不变{REF['views2_native_black'][1]}、上升{REF['views2_native_black'][2]}、失败{REF['views2_native_black'][3]}。低分辨率尝试{sum(REF['res_low112_black'])}件，其中{REF['res_low112_black'][0]}件改善、{REF['res_low112_black'][1]}件不变、{REF['res_low112_black'][2]}件恶化、{REF['res_low112_black'][3]}件次轮语法失败；高档分辨率为下降{REF['res_high336_black'][0]}、不变{REF['res_high336_black'][1]}、上升{REF['res_high336_black'][2]}、失败{REF['res_high336_black'][3]}。低分辨率虽有如件10002由87.15降至82.36、件1000由134.07降至87.83等相对改善，但改善后仍比默认基线高数百倍，且另有件由148.12恶化至275.91、件146.48恶化至184.86。这说明反馈是放大器而非纠错保证：当首轮几何已严重错误时，叠加图与错误程序前缀可能把模型引向更糟或重复的长代码，不能以“多迭代一轮”作为可靠补救。")
p(f"背景扰动的次轮结果进一步体现“有改善不等于恢复”。白底8个配对中{REF['bg_white'][0]}件下降、{REF['bg_white'][1]}件不变、{REF['bg_white'][2]}件上升、{REF['bg_white'][3]}件次轮失败：件1由13.231显著降至6.135，件0由5.298小幅降至5.192，但件30000由14.906升至16.348，件10002由1.708微升至1.725；即使改善最大的件1，仍远高于该件默认基线的0.21686。中灰底11个配对全部继续有效，其中{REF['bg_gray'][0]}件下降、{REF['bg_gray'][1]}件不变、{REF['bg_gray'][2]}件上升：件0、10001、30000分别有所下降，但前两件仍高于各自默认基线，件30000虽由2.420降至1.721，仍约为默认基线0.20324的8.5倍；件00000093则由0.090205微升至0.093134。中灰底总体中位数由{fmt(gr1['cd_median_x1000'])}降至{fmt(gr2['cd_median_x1000'])}、均值由{fmt(gr1['cd_mean_x1000'])}降至{fmt(gr2['cd_mean_x1000'])}，说明部分反馈确实有效，但幅度和方向依目标而异。")
p(f"特别需要警惕跨轮次的分母变化。高档分辨率组首轮有效9件的中位数为{fmt(rh1['cd_median_x1000'])}，次轮8件有效的中位数反而为{fmt(rh2['cd_median_x1000'])}，表面看似改善；但逐目标核对发现该组没有任何一件CD下降（改善0、不变5、恶化3、失败1），中位数下降只是因为一件中等误差目标次轮失败退出统计，同时均值从{fmt(rh1['cd_mean_x1000'])}升至{fmt(rh2['cd_mean_x1000'])}。因此不能用次轮幸存者的小样本中位数断言迭代有效，必须同时报告配对方向、无效数和两轮分母。")

h("8.4 失效类型分布与机理解释", 2)
fail_cn = {
    "syntax_error": ("语法错误 SyntaxError", "源码不可编译；典型为生成到1200 token上限仍有括号/方法链未闭合"),
    "runtime_error": ("CadQuery运行错误", "源码可编译，但执行中抛异常；本实验多为StdFail_NotDone，圆弧构造无有效几何"),
    "degenerate_cad_shape": ("退化结果形状", "执行完成但r.val()实体面数≤2，不能导出有意义STL"),
    "timeout": ("超时", "隔离执行超过60秒被终止"),
    "degenerate_stl": ("退化STL", "网格面/面积/体积异常，不能作为有效预测"),
}
fail_rows = []
for typ, (name, desc) in fail_cn.items():
    c1 = sum(1 for r in PER if int(r["iteration"]) == 1 and r["error_type"] == typ)
    c2 = sum(1 for r in PER if int(r["iteration"]) == 2 and r["error_type"] == typ)
    if c1 or c2:
        fail_rows.append((name, desc, str(c1), str(c2)))
add_table(
    ["失效类型", "判定依据", "首轮次数", "次轮次数"],
    fail_rows, widths_cm=[2.75, 9.35, 1.55, 1.55],
    caption="表6  全部条件与目标的生成/执行失败类型分布", font_size=BODY_PT,
    source="数据来源：exec_result.json、metrics.json；次数按各条件×目标×轮次的尝试记录计，非仅以最终有效网格为分母。",
    align_center_cols=[2, 3],
)
p("表6中的次数跨全部条件累计，未把同一目标在各自条件中的失败合并。13次语法错误全部恰好用尽1200个新token上限；检查生成代码尾部可见，模型有时反复追加相同圆弧、坐标或圆孔语句，直到预算截断，并非仅差一个右括号的偶然笔误。首轮8次运行错误全部是生成的CadQuery草图几何条件不成立、OCCT抛出StdFail_NotDone；退化结果1次则是程序调用走通但只构造出零面对象。对同一预训练权重而言，降低视角会减少可见证据、改变分辨率会改变patch与位置序列、改变背景会改变前景颜色通道统计，三者共同造成视觉—代码条件分布的偏移。可执行率反映语法与调用能否走通，CD反映已走通的少数程序在表面上的接近程度；两者同时使用，才能区分“会写合法API”与“写对零件”。")
p("从误差传播角度，可以把一次失败拆为三个层次。第一层是视觉证据退化：少视角或低分辨率使输入对具体几何的约束不足，模型仍能用常见模板写出语法合理的程序，所以可执行率可能只下降几件，而几何误差已经放大数百倍。第二层是解码序列退化：高分辨率或白底并未让程序更短更简单，相反部分样本生成更长代码或进入重复循环，最终在1200 token边界被截断，语法错误本质上是长序列失控的表现，而不是孤立的括号预测错误。第三层是迭代放大：第二轮若把错误预测的红色轮廓与目标叠加，模型可能试图修补一个已经错误的工作平面/拉伸方向，或把重复代码前缀继续扩展，于是出现CD上升、甚至由可执行变为语法失败。相反，默认基线与中灰底多数第二轮CD不变，少数下降，说明只有当首轮输出已接近目标、反馈图与程序都处在可解释范围时，几何修复才更可能产生正向收益。")

h("8.5 与课程基线及原论文的对比", 2)
p("表7给出显式差异对照。课程案例5的公开历史输出只作为环境与量级的参照，不被当作本文新结果；本文所有统计均来自本轮独立运行。")
add_table(
    ["对照对象", "其设置或报告", "本实验结果与差异分析"],
    [
        ("课程案例5参考输出（参照，不纳入本文统计）", "small_test默认模型、贪心两轮，历史输出CD×10³约为0.087–0.089量级，IoU为空", f"本文独立基线在同一目标两轮CD×10³均为{fmt(ag('base_8v_native_black', 1)['cd_median_x1000'])}；同时11/11有效，量级一致，说明默认渲染与推理路径复现可信"),
        ("CADReasoner原论文[1]", "Qwen2-VL 2B在CAD-Recode上做课程式SFT；在DeepCAD、Fusion360、MCB等大规模基准报告迭代编辑改善几何并降低无效性", "本文沿用同族检查点与两轮反馈，但只在小样本本地数据上做冻结、贪心、长度受限的压力测试；默认基线稳健，受扰条件暴露敏感性，属于对原方法适用边界的补充观察，不能与原论文基准分数直接比大小"),
        ("本文默认基线 vs 六种扰动（表5）", "共同11件；只改渲染，模型权重和解码固定", f"基线{ratio(BASE1)}首轮有效、CD中位{fmt(BASE1['cd_median_x1000'])}；少视角、低分辨率、白底、高档改动等出现可执行率下降或误差数量级上升，显示可靠性高度依赖输入分布"),
    ],
    widths_cm=[3.25, 5.75, 6.8], caption="表7  与课程参考、原论文及内部基线的显式对比", font_size=BODY_PT,
)
p("对比的公平性在于：所有扰动共享同一目标集合、权重、提示模板与解码预算，同一目标跨条件可配对；差异分析明确指出本文没有复现原论文的大规模训练课程和全部评测指标，因此结论应表述为“在该课程部署与探索样本上观察到渲染敏感性”，而不是否定原方法或宣称普遍规律。")

# ============================================================================
# 9 体会总结
# ============================================================================
h("9 体会总结", 1)
h("9.1 实际遇到的问题与解决", 2)
p("第一是课程手册的使用边界。手册反复强调案例5不得直接 Run All：交付版开关会真实触发GPU推理、微调与评价，且课程机器上的全流程耗时远大于仅到任务四。我们因此只把 Notebook 当作流程、权重与输入输出约定的可靠说明，不运行其全部单元，也不改动原文件；把需要的渲染、生成、执行、评测能力在独立目录中重新组织。这样既保留了原模型资产，又能针对 G2 插入单因素对照和完整审计。")
p("第二是离线缓存解析问题。虽然模型文件明明存在，直接把仓库ID交给离线 Transformers 仍一度报无法连接 Hugging Face；定位到解析器对缓存快照的查找后，改为显式只读加载本地 snapshot，离线推理随即稳定运行。这提醒我们所谓可复现不仅是固定 seed，还包括固定权重文件、库版本和加载路径。第三是原始 Plotter 的拼图空位是白色：减视角初测时，未渲染区域形成大片亮白，而不是黑色。这会把“信息缺失”与“亮度分布改变”混在一起。我们只修正空单元为背景色，并复核目标8视角基线仍为原绿色黑底、尺寸不变，才把视角处理纳入正式队列。")
h("9.2 对方法局限性的认识", 2)
p("从结果机制看，VLM 生成可执行程序与生成几何正确程序是相关但不同的能力。一个条件可能仍有程序正常结束并导出STL，因而被可执行率计为成功，但其CD比基线高许多；反过来，触及1200 token 上限的代码在语法阶段就失败，没有资格进入CD统计。如果只看可执行率会高估受扰输入的可用性，只看有效样本的平均CD又会因幸存者偏差忽略失败，因此必须同时报告共同分母、有效分母、中位数与失败类型。")
p("背景结果也说明“对比度”不是简单的越亮越好。纯白底使绿色前景被合成为较浅的亮绿色，模型输出质量明显恶化；中灰底尽管不是原始黑底，仍保留了较清楚的明暗轮廓，性能接近基线。更一般地，预训练模型对固定渲染风格有归纳偏置，亮度、色彩通道统计的变化可能与视点缺失、token压缩同样重要。高分辨率虽然视觉上更锐利，但结果并非自动改善；计算量、token序列分布和生成稳定性需要共同考虑。")
p("局限主要有五点：本地11件是方便的小样本，10件演示样未必独立于预训练，结论只应作探索性方向判断；仅测一个检查点、一种贪心单候选路径，没有多次随机采样或置信区间；只做两轮且首轮失败即无反馈，不能说明更多轮或带候选筛选的beam效果；未重新训练或提出新结构，因此属于复现型受控分析而非改进型方法；官方IoU因缺失布尔引擎全为不可计算，CD又对尺度和采样较敏感，无法判断孔洞功能、拓扑封闭性和实体体积正确性。后续可在独立公开测试划分上扩大样本，做多seed/多候选重复、全因子交互与修复后处理，并在具备Manifold3D或Blender布尔后端的环境中补做体积IoU。")

# ============================================================================
# 10 References
# ============================================================================
h("10 参考文献", 1)
refs = [
    "[1] KABISOV S, KIRICHUK V, VOLKOV A, et al. CADReasoner: Iterative Program Editing for CAD Reverse Engineering[C]//Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR) Findings. 2026: 6143-6153. DOI: 10.48550/arXiv.2603.29847. https://arxiv.org/abs/2603.29847.",
    "[2] WANG P, BAI S, TAN S, et al. Qwen2-VL: Enhancing Vision-Language Model’s Perception of the World at Any Resolution[EB/OL]. arXiv:2409.12191, 2024. https://arxiv.org/abs/2409.12191.",
    "[3] CADQUERY CONTRIBUTORS. CadQuery: A Python parametric CAD scripting framework[EB/OL]. Version 2.5.2. https://cadquery.readthedocs.io/ (accessed 2026-12-17).",
    "[4] SULLIVAN C, KASZYNSKI A. PyVista: 3D plotting and mesh analysis through a streamlined interface for the Visualization Toolkit (VTK)[J]. Journal of Open Source Software, 2019, 4(37): 1450. DOI: 10.21105/joss.01450.",
    "[5] DAWSON-HAGGERTY M, et al. trimesh: Python library for loading and using triangular meshes[CP/OL]. Version 4.5.3. https://trimesh.org/ (accessed 2026-12-17).",
]
for ref in refs:
    par = doc.add_paragraph()
    par.paragraph_format.first_line_indent = Pt(0)
    par.paragraph_format.left_indent = Pt(21)
    par.paragraph_format.first_line_indent = Pt(-21)
    par.paragraph_format.space_after = Pt(4)
    par.paragraph_format.line_spacing = 1.18
    rr = par.add_run(ref)
    set_run_fonts(rr, cn=CN_BODY, en=EN_BODY, size=BODY_PT)

# ============================================================================
# 11 Code listing
# ============================================================================
h("11 代码清单", 1)
h("11.1 工程组织与复现入口", 2)
p("完整可运行工程位于本人工作区 g2_study\\，清理后的公开代码仓库为 https://github.com/ruin-link/g2-cadreasoner-render-ablation （分支main）。公开仓库包含受控渲染、推理、执行审计、统计、制图与报告脚本，6幅图源、聚合表、README、requirements.txt、MIT许可及报告初稿；课程原始工程、模型权重、原始STL与含本机路径的完整原始日志不上传，另存于本机交付包。原课程 CADReasoner 与 cadreasoner_env 权重保持只读；下列脚本均在独立工作目录新增。原始记录体积远小于原案例全流程，因为本研究不保存优化器与微调权重，只保留文本程序、STL、PNG 与 JSON/CSV。")


def code_block(lines, size=8.4):
    par = doc.add_paragraph()
    pf = par.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.left_indent = Pt(4)
    pf.right_indent = Pt(2)
    pf.space_before = Pt(2)
    pf.space_after = Pt(4)
    pf.line_spacing = 1.0
    pPr = par._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), "F3F4F6")
    pPr.append(shd)
    rr = par.add_run("\n".join(lines))
    set_run_fonts(rr, cn="宋体", en="Consolas", size=size)
    return par


code_block([
    "g2_study/",
    "├─ configs.py                 # 7种条件的视点、分辨率、底色与检查点声明",
    "├─ render_variants.py         # 只读导入原Plotter；受控渲染与背景合成子进程",
    "├─ run_conditions.py          # 12GB GPU上离线加载、贪心生成、逐轮保存与调度",
    "├─ execute_pred.py            # 隔离执行生成CadQuery源码、导出STL并记录异常",
    "├─ summarize_results.py       # 从原始done/metrics/generation聚合CSV，失败不剔除",
    "├─ check_environment.py       # 版本/GPU/缓存记录（Jupyter图2现场执行）",
    "├─ print_runtime_evidence.py  # 只读审计原始生成/执行/指标（Jupyter图4现场执行）",
    "├─ make_jupyter_evidence.py, screenshot_jupyter.py  # 证据Notebook执行与真实网站截图",
    "├─ make_figures.py            # 仅由真实输入PNG、日志与CSV生成图1—图6",
    "├─ build_report.py            # 生成并排版本DOCX；评分摘要读取实测表",
    "├─ artifacts/main/            # 原始run_log.jsonl、每条件/目标/轮次的程序、STL、PNG、JSON",
    "├─ artifacts/evidence/        # Jupyter真实截图原图、裁剪图与执行的证据Notebook备份",
    "├─ tables/                    # per_iteration.csv, aggregate.csv, paired_by_target.csv等",
    "└─ report/                    # DOCX/PDF初稿与assets图件",
])

h("11.2 核心代码摘录", 2)
p("以下摘录均来自本次实际执行脚本，省略的异常处理与日志语句不影响核心逻辑。第一段是背景合成的实际数值实现，黑底时退化为原 R/G 通道合并；第二段为冻结模型生成及截断前序程序的关键语句；第三段为隔离执行器对原仓库输出契约的复现。")
code_block([
    "# render_variants.py — alpha-composite foreground intensity onto chosen background",
    "t = np.asarray(target, dtype=np.float32); g = t[..., 1]",
    "r = np.zeros_like(g) if pred is None else np.asarray(pred, dtype=np.float32)[..., 0]",
    "alpha = np.maximum(r, g) / 255.0",
    "base = np.asarray(bg, dtype=np.float32)[None, None, :]",
    "rgb[..., 0] = base[..., 0] * (1.0 - alpha) + r",
    "rgb[..., 1] = base[..., 1] * (1.0 - alpha) + g",
    "rgb[..., 2] = base[..., 2] * (1.0 - alpha)",
    "# black bg => (r, g, 0): identical to original red/green overlay",
])
code_block([
    "# run_conditions.py — frozen greedy decoding, no candidate cherry-picking",
    "previous_code = 'import cadquery as cq\\n' if iteration == 1 else generated_py.read_text()[:1200]",
    "inputs = processor(text=texts, images=vision_inputs, return_tensors='pt', padding=True).to(model.device)",
    "with torch.no_grad():",
    "    generated_ids = model.generate(**inputs, max_new_tokens=1200, do_sample=False)",
    "trimmed = [o[len(i):] for i, o in zip(inputs['input_ids'], generated_ids)]",
    "generated_text = processor.batch_decode(trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False)[0]",
    "Path('generated.py').write_text(generated_text, encoding='utf-8')",
])
code_block([
    "# execute_pred.py — same contract as original CADReasoner utils.py",
    "compiled = compile(source, str(source_path.name), 'exec')",
    "namespace = {}; exec(compiled, namespace)",
    "compound = namespace['r'].val()",
    "assert len(compound.Faces()) > 2",
    "compound.export(str(stl_path), tolerance=0.001, angularTolerance=0.1)",
    "# child process exit/JSON/timeout is recorded; no code repair is performed",
])
code_block([
    "# run_conditions.py — official metric functions, fixed NumPy sampling seed",
    "np.random.seed(42)",
    "official = evalm.compute_cd_iou((str(target), str(stl)))",
    "cd_raw = None if official['cd'] is None else float(official['cd'])",
    "cd_x1000 = None if cd_raw is None else cd_raw * 1000.0",
    "iou = None if official['iou'] is None else float(official['iou'])",
])


def save_document():
    out = OUTDIR / "G2_CADReasoner_课程报告_初稿v0.1.docx"
    doc.save(str(out))
    print(out)
    return out


if __name__ == "__main__":
    save_document()
