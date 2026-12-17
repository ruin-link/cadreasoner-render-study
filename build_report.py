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
r = pp.add_run("——一组渲染对照实验")
set_run_fonts(r, cn="宋体", en=EN_BODY, size=15, bold=False)
pp = doc.add_paragraph()
pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
pp.paragraph_format.space_after = Pt(26)
r = pp.add_run("初稿 v0.1  ｜  工业造型设计方向（选题 G2）")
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
r = pp.add_run("说明：本稿数据来自我的实际运行记录，封面上的学院、专业、班级、学号、姓名和任课老师还没有填写。")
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
    ("4", "网络名称与来源", "CADReasoner 图像单模态权重 kulibinai/cadreasoner；Qwen2-VL 2B 经 CAD 数据监督微调；本次只做推理，不改权重"),
    ("5", "数据集", "自己准备：课程本地 11 个 STL（small_test 1 个＋演示子集去重 10 个），只测试，不再划分训练/验证集；原模型训练数据为 CAD-Recode（论文）"),
    ("6", "关键超参与随机种子", "greedy（do_sample=False）、batch=1、max_new_tokens=1200、前序程序取前1200字符、2轮、BF16、seed=42"),
    ("7", "核心指标（自测值）", ""),
    ("8", "基线对比", ""),
    ("9", "主要结论", ""),
    ("10", "代码位置", "公开仓库：https://github.com/ruin-link/cadreasoner-render-study；本机完整运行记录另存在交付包的实验目录中；原课程工程未改动"),
]

# These placeholders are replaced just before writing if the final tables exist.
def populate_summary_from_results():
    i7 = 6  # zero-based index of row 7
    i8, i9 = 7, 8
    lst = [list(x) for x in SUMMARY_ROWS]
    lst[i7][2] = (
        f"默认设置：第一轮 {ratio(BASE1)} 可执行并得到有效网格，CD×10³ 中位数 {cdcell(BASE1)}；"
        f"第二轮为 {ratio(BASE2)}，中位数 {cdcell(BASE2)}。其余条件见表5；IoU均不可计算"
    )
    b4, b2 = ag("views4_native_black", 1), ag("views2_native_black", 1)
    lo, hi = ag("res_low112_black", 1), ag("res_high336_black", 1)
    wh, gr = ag("bg_white", 1), ag("bg_gray", 1)
    lst[i8][2] = (
        f"默认基线11/11有效、CD×10³中位0.1717；对照首轮：8→4视角 {ratio(b4)}、中位{cdcell(b4)}；8→2视角 {ratio(b2)}、中位{cdcell(b2)}；"
        f"低分辨率 {ratio(lo)}、中位{cdcell(lo)}；高分辨率 {ratio(hi)}、中位{cdcell(hi)}；白底 {ratio(wh)}、中位{cdcell(wh)}；中灰底 {ratio(gr)}、中位{cdcell(gr)}"
    )
    lst[i9][2] = (
        "不重新训练时，CADReasoner对输入渲染很敏感：默认8视角黑底较稳，但少画视角、把有效分辨率调低或调高、换成白底，都会让执行成功率下降或误差增大很多；"
        "中灰底全部能执行，但仍有少数件误差明显变大。贪心跑两轮只在少数件上有改善，补不回坏输入造成的损失。"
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
p("做 CAD 逆向建模时，拿到的往往只是一个 STL 网格，没有草图、尺寸约束和建模步骤，想改一个孔或一段轮廓都很麻烦。CADReasoner 的做法是让视觉语言模型先看零件的多视角渲染图，写出一段可执行的 CadQuery 程序，运行后导出预测网格，再拿预测网格和目标网格的差别去改下一轮程序[1]。简单说，就是“看图写程序—运行—对照—修改”。")
p("模型对零件的全部印象都来自这张拼图，所以渲染图稍有变化，输入到模型里的视觉 token 也会跟着变。原模型默认用六个正交视图加两个等轴测视图，拼成 4×2 的图。另一方面，程序能跑通不代表零件就做对了：语法正确、能导出 STL 的程序，也可能漏孔、画错厚度或方向相反，最后表现为几何误差很大。")
p("所以这次我按课程方向一的 G2 题目，用同一个不再训练的检查点、同一批目标和同一套解码设置，只改输入的渲染图，看看生成的 CadQuery 程序还能不能执行、CD 会怎么变，以及第二轮反馈还有没有用。")

h("1.2 输入、输出与研究边界", 2)
p("每次生成时，模型看到的是目标 STL 渲染出来的 RGB 拼图。第一轮只有目标件的绿色图像；如果第一轮程序能运行并导出有效 STL，第二轮就把目标和上一轮的预测叠在一起重新渲染，目标是绿色通道、预测是红色通道，同时把上一轮生成的代码也放进输入。模型的输出是一段 CadQuery 源码，我会原样存成 Python 文件，再执行得到预测 STL，并记下运行日志、是否成功和几何误差。")
p("我用的模型是课程案例 5 给的图像单模态权重 kulibinai/cadreasoner。原论文还做了点云和图像融合的分支，这次没有做，我也不会把它们写进结果。整个实验里模型权重保持不变，只做推理，真正改动的只有前面的渲染。")

h("1.3 研究问题与预期难点", 2)
p("具体来说，我想弄清楚四件事：第一，少画几个视角，程序会不会更难执行、误差会不会更大；第二，把有效分辨率降低或提高，CD 怎么变，是不是越清晰越好；第三，光照、视角和网格归一化都不变，只换背景颜色，结果会不会受影响；第四，换成不同的渲染输入后，第二轮修正还能不能稳定地把第一轮改得更好。")
p("动手前我也估计到几个麻烦。首先，生成失败就没有预测网格，自然也谈不上 CD，所以可执行率和 CD 的分母其实不一样，失败样本不能从表里悄悄删掉。其次，原评测会先把网格归一化，再随机采样表面点计算距离，采样数、计算尺度和随机种子都要固定。还有一个很现实的问题：课程给的 small_test 只有 1 个 STL，就算跑通也只能说明这一个件的情况。于是我把课程包里能用的本地件都拿来做了尝试，但这批演示数据只能算小样本摸索，不能拿来证明模型的泛化能力。")

h("1.4 这次实际做了哪些事", 2)
p(f"我没有只读论文或照抄 Notebook 的输出，而是在单独目录里自己写了渲染、推理、执行和统计脚本，把 7 种条件（1 个默认设置加 6 种改动）放到 11 个本地 STL 上各跑了一遍。每次生成了几段代码、用了多少 token、源码是否原样保存、程序能否运行、报什么错、网格多大、CD 是多少，都有记录。只有第一轮成功得到有效 STL 的，才继续跑第二轮；第一轮就失败的记为“未运行”，不能算成功。我写的代码、汇总表和报告初稿放在 https://github.com/ruin-link/cadreasoner-render-study 。")

# ============================================================================
# 2 网络框图及各部分详细说明
# ============================================================================
h("2 网络框图及各部分详细说明", 1)
h("2.1 总体数据流", 2)
p("图1是这次实际用到的 CADReasoner 图像单模态流程。上面是看图的部分：STL 先经 VTK 渲染成多视角图，再由 Qwen2-VL 的图像处理器[2]交给视觉编码器和 Merger。下面是生成和执行的部分：上一轮的程序文本变成文本 token，与视觉 token 一起送入解码器，逐 token 写出 CadQuery 源码，再运行程序导出 STL。第二轮时，程序文本和预测网格的渲染叠图都会送回模型，所以是一个反复“生成—执行—对照—修改”的过程。图画的是部署包权重实际用到的分支，论文里的其他分支没有画进来。")
add_picture(ASSETS / "fig1_architecture.png", 15.8, "图1  CADReasoner 图像单模态推理流程及本次改动的位置")

h("2.2 视觉前端与输入组织", 2)
p("原仓库的 visualization.Plotter 默认使用 −Z、+Z、+Y、−Y、+X、−X 六个正交相机，并额外使用两个等轴测相机 Iso 与 −Iso，共八个视点。每格渲染尺寸 view_img_size 在基线中为 238；VTK 先在 2 倍离线缓冲绘制，再用双线性缩略到单格，按两列四行拼成 476×952 的 RGB 图。正交视图使用平行投影，等轴测视图使用透视投影，并按坐标对齐约定翻转部分视图；目标件用绿色色图，预测件用红色色图。第一轮还没有预测，所以模型看到的是黑底上的绿色目标；第二轮把目标的绿通道和预测的红通道合在一起，重合的地方显示为黄色。")
p("图像处理器把图像切为 patch_size=14 的块。视觉编码器进行空间 2×2 合并后，每个语言模型可见的视觉 token 覆盖 28×28 像素。基线 476×952 图像在处理器中产生 image_grid_thw=[1,68,34]，即 68×34=2312 个视觉 patch，经四合一压缩后为 578 个视觉 token。处理器实际返回的 pixel_values 形状是 [2312,1176]，首轮 input_ids 长度是605。这些数是我从本次运行的张量记录里读出来的，不是只按公式估的。")

h("2.3 各模块作用、形状与参数量", 2)
p("我只读查看了权重 model.safetensors 的头部信息，把729个张量按名称归组，加起来的参数量是2,208,985,600（约22.09亿），存储格式都是BF16，文件大小4,418,050,848字节。表1按模块列出了作用、数据形状和参数量。百分比是相对总参数四舍五入到0.01%的，所以很小的项显示0.00%，并不是这一项没有参数。")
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
    source="数据来源：只读查看模型权重头部的张量名称与形状；这次没有训练，不新增参数。", font_size=BODY_PT,
    align_center_cols=[2, 3], bold_rows=[8],
)

p("视觉塔由 32 个宽度 1280 的块构成，配置中每块注意力 16 头。语言部分隐藏维 1536，共 28 层；每层查询投影为 1536→1536，而键、值投影均为 1536→256，对应 12 个查询头分组共享 2 组键值头，即分组查询注意力（GQA）。每个解码块约有 4679.8 万参数，28 层合计约 13.10 亿。配置里的词表大小是151936。检查点里没有单独的 lm_head.weight，配置也写着 tie_word_embeddings=True，所以输出投影和词嵌入共用同一份权重，我没有重复计算。")
p("我改的只有最左边的渲染前端：在子类里换可见的视角、单格尺寸和背景合成方式，再按新拼图的大小调用处理器。网络的层数、通道、预训练权重、提示词模板和解码方式都没有动。这样后面看到的不同结果，只能从输入图和模型原有习惯去解释，与网络容量或训练无关。")
h("2.4 这次能改动的地方", 2)
p("从图1可以看到，我能插手的只有蓝色那一段最左边的渲染。红绿叠图不会单独送进什么几何网络，它只是被拼成一张普通RGB图，再按正常流程变成视觉token。所谓“几何反馈”，靠的是把叠图和上轮代码一起塞回输入，让同一个模型继续写程序，网络内部并没有多出一个几何推理模块。所以视角、尺寸或颜色一变，视觉编码器拿到的东西就变了，而它的权重在测试时并不会跟着适应。后面效果变差时，我更倾向于把它解释为模型碰到了不熟的输入，而不是模型本身被改坏了。")

# ============================================================================
# 3 基本概念与基础理论
# ============================================================================
h("3 网络涉及的基本概念与基础理论", 1)
h("3.1 从图像块到视觉 token", 2)
p("视觉Transformer不是逐像素全连接，而是先把图像切成固定大小、互不重叠的小块（patch），每块做一个线性映射得到嵌入向量。Qwen2-VL的图像分支用卷积式的patch embedding完成这一步，再加上位置相关信息，后面的注意力才能分清“左上角的孔”和“右下角的缺口”。这次选的宽高都是14和28的倍数，正好能规则切块。降低分辨率后，面积约为基线的四分之一，视觉token从578变成128；提高分辨率后，面积约为四倍，token变成1152。")
p("我只改变了输入图的尺寸、排布和token数，视觉塔的权重一点没动。模型训练时习惯了一种分辨率和背景，测试时突然压缩token或改变明暗分布，就可能碰到它没学过的情况。高分辨率保留了更多边缘，但序列也更长，位置编码范围和注意力的计算图都会变。所以“图更清楚”并不等于“写出的程序更对”，这要靠实验结果说话。")

h("3.2 缩放点积注意力、多头机制与 GQA", 2)
p("Transformer 的核心是缩放点积注意力。设查询矩阵 Q、键矩阵 K、值矩阵 V，每个头的维度为 d_k，则一个头的输出为 Attention(Q,K,V)=softmax(QKᵀ/√d_k)V。QKᵀ 衡量每个查询 token 与各键 token 的相关性，除以 √d_k 防止维度增大时点积方差过大、softmax 饱和；softmax 将分数归一成权重后对 V 加权求和。多头注意力把输入投影到若干子空间并并行计算，再拼接各头输出，使不同头可关注轮廓、孔洞、对称性或长程对应等不同模式。")
p("解码器是因果的：位置 t 的查询只能看到 t 及之前的 token，训练时通过因果掩码一次并行计算整个序列，推理时则只能逐 token 递推。为降低键值缓存和投影开销，Qwen2-VL 语言塔采用 GQA[2]：12 个查询头分成 2 组，每组共享同一个键头和值头。这既保留了多查询视角，又让 K/V 宽度仅 256 而非1536。视觉编码器内部主要是对视觉 token 的双向全局注意力；到了语言解码阶段，视觉 token 位于条件前缀，生成代码 token 以自回归方式依次关注条件与已生成前缀。")

h("3.3 自回归代码生成与交叉熵", 2)
p("给定视觉 token 集合 I 和文本上下文 x，解码器建模联合概率 p_θ(y|x,I)=∏_{t=1}^{T}p_θ(y_t|y_<t,x,I)。每一步先由隐藏状态经绑定词嵌入的输出投影得到词表 logits，再选取下一 token。我这里用的是贪心解码，每一步直接选概率最大的token，不做随机采样，也就没有采样温度的问题。最大新生成 token 数固定为 1200；若 1200 步后仍未自然结束，截断源码极可能引发语法错误，这属于生成预算用完导致的失败，我单独统计了有多少条正好卡在1200。")
p("训练时的监督信号是目标程序 token 的负对数似然，即逐 token 交叉熵损失 L=−Σ_t log p_θ(y_t*|y_<t*,x,I)。它不直接比较最终 STL 的几何坐标，而是把“正确程序”拆解为可学习的条件 token 分布；对于代码这种离散、长程依赖且语法严格的输出，token 级似然提供了密集梯度，却并不保证所有局部 token 正确就一定导出有效几何。所以我把程序能否执行、导出的STL是否有效、以及最终CD分开记录，这三件事不能互相代替。")

h("3.4 迭代几何反馈与评价指标", 2)
p("第一轮生成后会运行程序得到预测网格P，把它和目标网格T中心对齐、按最大边长归一，再叠加渲染，作为第二轮除程序文本外的几何提示。设计初衷是让模型看到“预测多了哪块、少了哪块”，然后去改代码。不过第二轮模型同时也会看到上一轮的源码前缀；要是上一轮的代码又长又错，它也可能顺着原来的写法继续重复。因此多迭代一轮到底有没有收益，要看实际结果，不能想当然。")
p("Chamfer Distance 衡量两个表面上点到点集合的双向最近距离。记从 T 和 P 表面分别均匀采样 N_T、N_P 个点为 {t_i}、{p_j}，部署包里的脚本采用对称平方距离：CD=1/N_P Σ_j min_i ‖p_j−t_i‖² + 1/N_T Σ_i min_j ‖t_i−p_j‖²。数值越小表面越接近。原评测先把预测与目标各自去中心、按最大范围缩放到单位量级，再平移到[0,1]立方体附近，以减弱绝对尺寸和坐标原点差异；采样数为每网格8192点，报告时把原始CD乘以1000，我在表里写成CD×10³，免得出现很多个0.0000几的数。这个指标只比较表面点云，内部的孔是不是通了、拓扑是否封闭、尺寸功能是否合适，它并不能直接判断。")
p("体积交并比定义为 IoU=Vol(T∩P)/Vol(T∪P)，取值0到1，越大表示实体重叠越好。本环境官方脚本用网格布尔交计算交集体积，但部署的 Trimesh 4.5.3 没有任何可用布尔引擎，官方函数捕获异常后返回 None；这属于环境导致的后验不可识别，不能把缺失当作0，也不能伪造IoU。程序可执行率则定义为在固定超时和隔离环境下正常结束、且按原约定成功导出非空 STL 的生成数除以尝试数；仅语法通过或仅打印代码不算可执行。")
p("把这些指标和Qwen2-VL的生成过程联系起来，我猜误差可能来自三方面：一是图太模糊或视角太少，视觉token给不出足够约束，解码器只好按训练时常见的CAD写法去补；二是图本身不差，但尺寸、背景等统计和原训练图差得远，模型选错了结构模板，程序能运行但CD很大；三是第一轮代码已经很长或形状已经偏了，第二轮的叠图和旧代码反而把它带得更偏。第8节会用可执行数量、有效CD分布和逐目标变化来检验这些猜测。")

# ============================================================================
# 4 训练算法
# ============================================================================
h("4 网络训练算法介绍", 1)
h("4.1 原论文的监督微调与课程式训练", 2)
p("CADReasoner的主干是Qwen2-VL 2B，在CAD-Recode的程序数据上做有监督微调。论文强调的不是让模型只背下“输入图对应哪段程序”，而是让同一个检查点既会写第一版，也会看着自己上一版的误差继续改[1]。训练分三步走：阶段A用人工给的CadQuery程序当答案，先让模型从目标渲染图学会写初始代码；接着让当前模型自己预测训练形状，把模型自己写出的程序和标准答案放在一起，进入阶段B学怎么改；再让它往前多推两步，进入阶段C把修正练得更长一些。这样安排是因为如果一直只学标准答案，模型会越来越会一次写对，却没怎么见过自己写错时该怎么办。用模型自己产生的错误样本来训练，才能让它慢慢学会处理自己容易犯的错。")
p("我直接用了已经训练好的公开权重，本地没有再跑这三阶段的训练，也没有做LoRA、提示微调或继续训练。因此这一节讲的是模型原来怎么学会写程序；第7节讲的是我这次怎么控制输入和推理，两件事要分开看。")

h("4.2 损失、优化器、调度与正则化", 2)
p("原训练用的是逐token的交叉熵。部署包里的数据处理会把系统提示、用户输入和补齐位置的标签设成−100，只对助手要回答的那段程序计算损失。这样模型学的是“给定图和上轮代码，下一个代码token该是什么”，不用去预测提示词本身。代码是从固定词表里一个一个挑出来的，交叉熵正好适合这种自回归分类问题。")
p("论文主要讲的是分阶段的数据组织。部署包训练脚本里的具体设置我整理在表2左边：Transformers的Trainer没有额外指定优化器，默认是adamw_torch，也就是带权重衰减的AdamW；模型用torch.bfloat16加载，省显存。学习率2×10⁻⁴配余弦调度，前期能较快适应CAD代码格式，后期再慢慢收小；先线性预热1000步，是怕一上来梯度太大把预训练权重冲坏；权重衰减0.01用来压一压过大的权重。脚本设了2个epoch，按验证表现挑保存最好的检查点，而不是直接用最后一版。这里要分清：这些是本地训练入口的设置，不等于论文三个阶段各自用了同样的步数和数据量。")

add_table(
    ["原仓库训练配置（论文课程实现）", "这次推理的设置（各条件共用）"],
    [
        ("主干 Qwen2-VL 2B，单个共享检查点；全参数做 SFT", "同一 kulibinai/cadreasoner 权重；只做前向推理，不更新参数"),
        ("优化器 adamw_torch；学习率 2×10⁻⁴；余弦调度；warmup=1000 步", "不调用反向传播；无优化器状态；仅前向生成"),
        ("权重衰减0.01；num_train_epochs=2；BF16 权重", "BF16 权重；每个条件重新设定 seed=42；CUDA TF32关闭"),
        ("每卡批量由调用者给出，梯度累积补足目标全局批量32", "batch_size=1；FP32 输入张量送入 BF16 模型"),
        ("按验证损失评估选最佳检查点，保留最近2个", "输入固定、权重固定；无验证选模"),
        ("课程 A/B/C：标准程序→一步自预测→两步展开（论文[1]）", "贪心 do_sample=False；仅2轮；max_new_tokens=1200；前序程序前1200字符"),
    ],
    widths_cm=[7.9, 7.9], caption="表2  原工程训练设置与这次推理设置的对照", font_size=BODY_PT,
)

p("表2也能看出，论文的重点在训练阶段，而我这次改的是测试时的输入。AdamW、余弦退火、预热、权重衰减这些只是交代原模型是怎么来的；我没有重新训练，所以它们不会给这次结果带来随机波动。推理时固定用贪心，是有意为之：这个题目要看的是渲染的影响，如果一边换图一边用温度1.2随机采样，或者一次生成很多候选再挑，小样本下根本分不清差异是图造成的还是采样造成的。这样做也有代价，我只能看到每次贪心给出的那一条结果，不能代表多试几次挑最好的水平。", first_indent=True)

h("4.3 推理时固定了哪些设置", 2)
p("每次生成前，我都会用PyTorch把CPU和CUDA的随机种子设为42，关掉矩阵乘和cuDNN的TF32，模型切到eval模式并且不计算梯度。第一轮的历史文本是部署代码里固定的 import cadquery as cq；第二轮读上一轮保存的generated.py，只取前1200个字符，和原加载器 max_generated_code_len=1200 一致。每轮只生成一个候选，不事后挑选，也不帮模型改代码、改大小写或缩进。算CD前同样把NumPy随机种子重置为42。我想看到的是各条件按原样跑会怎样，包括失败的样子，而不是尽量把每个条件调到最好看。")
p("还有一点要区分：原训练通过程序似然损失让模型学会生成，我这次并不优化任何参数，只是换输入然后看输出。同一权重下贪心解码看起来是确定的，但渲染和GPU上的浮点舍入仍可能有极小差别，所以我把每轮的输入图、张量形状、生成token数、原始源码和指标都留了下来。后面如果哪个数看着奇怪，可以回到具体那次生成去查，而不是只拿一个总分说事。")

# ============================================================================
# 5 数据集
# ============================================================================
h("5 实验数据集介绍", 1)
h("5.1 数据来源、规模与划分", 2)
p("原论文训练用的是程序化生成的CAD-Recode，并在DeepCAD、Fusion360、MCB等公开测试集上评测[1]。我没有下载或重新训练这些大数据集，也没有把论文里的分数抄过来当成自己的结果。课程包自带的本地网格不多：我按文件内容哈希去重后，一共得到11个不同的STL，分成三组：small_test里1个，cad-recode-v1.5-demo的train子目录7个，同一演示集的val子目录3个。清单见表3，使用时没有改动原文件。")
add_table(
    ["来源子目录", "目标ID（文件名去扩展名）", "数量", "原始网格观察（用于识别形状类型）"],
    [
        ("CADReasoner/data/small_test", "00000093", "1", "约1.0×0.91×0.084归一坐标，三孔圆弧支架类，薄板平面件"),
        ("…/cad-recode-v1.5-demo/train", "0, 1, 10, 100, 10000, 10001, 10002", "7", "演示训练样；包围盒最大边长约200，含不同比例支架/块体"),
        ("…/cad-recode-v1.5-demo/val", "1000, 20001, 30000", "3", "演示验证样；形状与尺寸各异，非独立公开测试全集"),
        ("合计（按文件内容去重）", "11个唯一STL", "11", "1个small_test＋10个演示样；其中7个train、3个val"),
    ],
    widths_cm=[4.35, 4.55, 1.25, 5.65], caption="表3  这次实际用到的课程本地目标", font_size=BODY_PT,
    align_center_cols=[2],
)
p("这里的“划分”要说清楚：我只做推理比较，不训练也不挑模型，所以11件全都拿来当测试目标，没有再分训练集或验证集。表里的train/val只是课程演示目录原来的名字。small_test只有1件，单独看它成功或失败都说明不了多少；另外10件演示样有没有出现在公开预训练语料里，我从本地文件也查不清。因此这11件只能算手边比较容易凑齐的一组小样本，用来看不同形状上的变化方向是否一致，比例和中位数都不能当作CADReasoner泛化性能的无偏估计。")

h("5.2 预处理与数据增强", 2)
p("对目标的预处理分为几何与视觉两层。几何层用 Trimesh 读取 STL；官方评测对目标和预测各自平移到包围盒中心、将最大包围范围缩放为1，再平移到以0.5附近为中心的统一尺度，从而对绝对尺寸、平移和统一缩放不敏感。渲染层沿用原 Plotter：目标网格被平移居中并按最大跨度换算到内部渲染尺度，再经固定相机、CTM 颜色图和背景投影为八视图。基线图像可直接送入处理器；变分辨率组同步改原生单格像素数与处理器目标尺寸，变背景组在保留前景明暗强度的前提下替换底色。")
p("我没有用旋转、裁剪、颜色抖动或Mixup之类的数据增强。视角、分辨率和背景是我有意改变的实验条件，不是给训练集扩充样本；同一个零件在不同条件下的结果要成对比较，不能当成几个互相独立的新样本。原始STL的SHA-256以及推理、汇总脚本的哈希都记在运行清单里，后面想核对时可以查。")
p("为了不让预处理本身带来额外差别，我做了三点检查：归一化各自按渲染和官方CD原来的规则做，没有对不同条件用不同尺度；默认拼图的宽高和处理器尺寸与原配置一致，其他条件一次只改一项；同一条件下的所有目标共用同一套脚本、处理器和权重。每次真正送进模型的RGB图都存了下来，所以能分清是模型没做好，还是图根本没渲染出来。正式跑的时候没有出现后一种情况。")

# ============================================================================
# 6 环境
# ============================================================================
h("6 实验环境搭建过程与截图", 1)
h("6.1 硬件与软件栈", 2)
p("实验就在课程部署的Windows本机上跑。机器是Windows 10（10.0.19045），处理器有20个逻辑核心，内存15.72 GiB，一块NVIDIA GeForce RTX 3060，显存12288 MiB（12.00 GiB），驱动536.23。Python用的是课程虚拟环境 D:\\cadreasoner_env，版本3.11.17；PyTorch 2.8.0+cu128对应CUDA 12.8。整个过程没有改动这个环境，也没有另外装新包。")
p("各库在环境里显示的实际版本是：Transformers 4.50.3、huggingface_hub 0.34.4、qwen_vl_utils 0.0.10；画图和读网格用到CadQuery 2.5.2、Trimesh 4.5.3、PyVista 0.46.3、VTK 9.5.2[3-5]；另外还有NumPy 2.2.0、SciPy 1.14.1和Pillow 11.3.0。图2是我在本机 http://localhost:8888 的JupyterLab里运行check_environment.py后直接截的浏览器画面，只裁掉了下方被Jupyter通知挡住的空白，输出没有改。图上的检查时间是2026-12-17 10:38:54 +0800，能看清当前文件夹、版本和显卡。这里Trimesh显示可用的布尔运算后端为空集合，后面IoU算不出来就是这个原因。")
add_picture(ASSETS / "fig2_environment.png", 15.0, "图2  在JupyterLab里运行环境检查脚本时截下的画面")

h("6.2 模型怎么离线加载", 2)
p("课程的JupyterLab是在本机8888端口打开的，Notebook和数据都在课程部署包里。加载模型时也碰到一个小问题：本地文件明明在，但直接写仓库名并强制离线，Transformers还是说找不到配置、无法连接Hugging Face。我去看了本地hub里的 refs/main，确认快照 f39c1a30… 是完整的，于是把只读的快照目录直接传给 AutoProcessor 和 Qwen2VLForConditionalGeneration，并保留 HF_HUB_OFFLINE=1，之后就正常了。整个实验没有再联网下载权重，第一次加载用了约8.2秒。这件事让我注意到，想离线重复实验，光记一个仓库名不够，最好把实际用的权重文件和快照位置也记下来。")
p("手册特别提醒案例5不能直接点Run All，交付版的开关会真的启动GPU推理和微调。我没有去点，也没有改动原来的Notebook、portable_paths.py、test.py、evaluate.py以及任何.pth或.safetensors文件。新增脚本都放在自己的实验目录里，只读导入原来的Plotter和评测函数。推理时模型一直留在同一个进程里，换条件时重新加载对应尺寸的处理器，生成前后清理一下CUDA缓存，并记下实际峰值显存。")

# ============================================================================
# 7 步骤与过程
# ============================================================================
h("7 实验步骤与过程截图", 1)
h("7.1 每次只改一个条件", 2)
p("实验以原来的默认设置为共同基线，每次只动一个地方，其他条件保持不变。我没有把所有组合都跑一遍，因为样本本来就少，全组合次数太多，哪项变化引起的差异反而看不清。7种条件的具体设置见表4：8视角黑底是基线，另外6种分成三组，分别是少画几个视角（4个、2个）、把有效分辨率降低或提高，以及把黑色背景换成白色或中灰。")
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
    widths_cm=[3.4, 2.25, 2.8, 1.35, 3.9, 1.55], caption="表4  7种输入条件及实际输入尺寸", font_size=BODY_PT,
    align_center_cols=[3, 5], header_font_size=BODY_PT,
)
p("减少视角时，我保留了原来的4×2画布大小476×952，处理器收到的视觉token仍是578个，只是没画的格子留黑。这样4视角、2视角和基线的输入像素数、token数是一样的，差别只在于模型能看到哪几个方向。这里有个小地方差点忽略：原Plotter拼图的默认底色是白色，直接少放几张图，空位会变成很亮的白块，相当于又多改了一个亮度条件。所以我在子类里把没填的纯白格子还原成黑色，让它和原本的空白背景一致。")
p("改分辨率时，我同时改了单格的渲染尺寸和处理器接收的目标尺寸。一开始想过只缩小VTK画的图，仍让处理器放大回476×952，但那样token数没变，测到的只是图变糊了一点，不是模型实际看到的token变少。最后选了两种能被28整除、也能排成4×2的尺寸：低的单格112，拼图224×448，实际128个视觉token；高的单格336，拼图672×1344，实际1152个；默认是578个。低档约为基线的22.1%，高档约为199.3%。显存方面，高档单次峰值最高看到7.86 GiB，12 GiB显存还装得下，没有哪个目标是因为显存不够被丢掉的。")
p("换背景时，八个视点、绿色目标的着色、相机、光照和前景强度都保持原样，只把底色B换掉。第一轮黑色背景上，绿色前景的亮度是G_gt；第二轮还多了预测的红色亮度R_pred。我按α=max(R_pred,G_gt)/255算每个像素被前景盖住的比例，再输出B·(1−α)+(R_pred,G_gt,0)。当B是黑色(0,0,0)时，这个式子就是原来的红绿通道合并，所以基线图不变。白底时原来的绿色会变成比较浅的亮绿，中灰底则还能保留一些暗边对比；第二轮叠加也是直接落在这个底色上，不会又变回黑底。需要说明，我这里改的是实际送进处理器的RGB底色，和直接改VTK清屏颜色可能带来的边缘混合略有不同。")

h("7.2 具体操作和记录", 2)
p("我先清点课程包里的11个STL，按文件内容去掉重复项，记下顶点、面片、包围盒、是否闭合和哈希。先拿small_test里的00000093做了一次小检查：默认VTK下能渲染、程序能执行并导出STL，CD也和课程示例差不多，然后再用同一套脚本去跑其余演示件。每换一个条件，先起一个独立的CPU子进程画图，保存真正输入的PNG、原始目标图和预测图，以及尺寸、视点、底色和像素哈希。生成时按表4设置处理器的目标尺寸，按固定的对话模板放入第一轮前缀或截断后的上轮程序，并用CUDA同步计时，同时记下input_ids、pixel_values、image_grid_thw和输出文本。生成完再开一个独立Python子进程执行源码，限时60秒，按原仓库的 r.val()、面数大于2、导出STL来判断。成功的网格交给原CD函数计算；只有第一轮执行成功且得到有效STL，才继续第二轮。最后从这些原始记录汇总成表和逐目标对比，失败的一条都不删。")
p("图3是首轮实际送进模型的图。为放在一页比较，我只把各图等比例缩放并加了几行标注，几何和颜色本身没有再修。上排依次是默认8视角黑底、只画4个视角（下面两行没画所以是黑的）、只画2个等轴测视角、低分辨率224×448；下排是高分辨率672×1344（缩略显示）、白底和中灰底。肉眼看，少视角时整体轮廓还在，但正面、背面和侧面的投影信息少了很多；低分辨率下小孔和边缘成了明显的像素块，高分辨率线条细一些但token数翻倍；白底上的绿色偏浅，中灰底上的暗轮廓反而还能看清。不过这些只是输入图上的差别，会不会让模型写错程序，还要看后面的生成结果。")
add_picture(ASSETS / "fig3_input_treatments.png", 15.8, "图3  小目标00000093在七种条件下实际输入模型的渲染图（首轮）")
p("图4是我在同一个JupyterLab里查看部分运行记录时截的图。Notebook里运行了show_run_records.py，从已经保存的结果文件夹里读出每次生成的generation.json、exec_result.json和metrics.json，把几项关键数字打印出来。屏幕上的打印时间是2026-12-17 10:38:57 +0800。这里以00000093为例选了三个条件：默认设置两轮都生成了有效STL（178484字节），两次CD×10³都是0.088980；只画4个视角时第一轮能执行，但CD升到3.376810，第二轮一直写到1200个新token上限，最后括号没闭合，报了SyntaxError；低分辨率第一轮也是写到上限后语法错误，所以按约定没有继续第二轮。截图只放了三个条件作例子，完整的7种条件、11个目标以第8节和保存的结果文件为准。")
add_picture(ASSETS / "fig4_run_log.png", 15.5, "图4  在JupyterLab里查看部分实验运行记录时截下的画面")
h("7.3 指标怎么算、分母怎么取", 2)
p("指标计算直接导入原仓库 evaluate.py 的 compute_cd_iou，而不是另写一个名称相同但定义不同的距离。该函数先把目标与预测各自归一化，再对每个网格均匀采样8192个表面点，分别计算双向平方最近邻距离之和；我保存的cd_raw是其原值，表中cd_x1000=cd_raw×1000，与仓库最终报告把中位数乘1000的口径对应。推理时原脚本还会用另外30,000个点粗略打分，那是为了给模型挑下一轮的候选；我没有用那个分数写报告。每次调用前固定NumPy随机种子42；单件样本的指标即该件的值，跨件中位数与均值均在有效输出上按件等权计算。")
p("可执行与网格有效分别记录。执行子进程返回成功且按 r.val() 完成导出，记execution_ok；随后Trimesh可读取、点面数非零、面积和体积有限且非零，才记mesh_valid并进入CD。本轮全部execution_ok记录也都通过了有效网格检查，所以这两个数这次碰巧相同，但我还是分开记，免得把没算出来的东西当成0。失败记录保留原始stdout/stderr、异常类与消息，触顶样本由生成元数据中的output_token_count=1200识别。官方IoU函数对所有有效预测都返回None，所以表5里没有填IoU数值，只写了不可计算。")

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
h("8.1 总体结果", 2)
p("表5把11件目标在两个轮次的结果放在一起。首轮每个条件都有11件参与，所以分母都是11；第二轮只统计首轮成功并且真的继续跑的件，没进第二轮的不能算进次轮分母。CD×10³写的是成功算出CD那些件的中位数，方括号里是最小值和最大值，n是算出了几个；写破折号的地方不是误差为0，而是没有有效输出。")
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
    widths_cm=[3.45, 1.72, 4.05, 1.73, 4.05], caption="表5  7种条件下程序执行情况与CD实测结果",
    source="数据来源：本人运行 artifacts/main；可执行=生成程序在隔离环境正常结束并导出有效STL；CD调用原仓库函数，seed=42；IoU全部不可计算。",
    align_center_cols=[1, 2, 3, 4], header_fill="DCE6F1", first_col_left=True,
)
p(f"先看默认设置。8视角、单格238、黑底时，首轮{ratio(BASE1)}能执行并得到有效STL，11个CD×10³的中位数是{fmt(BASE1['cd_median_x1000'])}，从{BASE1['cd_min_x1000']}到{BASE1['cd_max_x1000']}，均值{fmt(BASE1['cd_mean_x1000'])}。第二轮11件仍然全部有效，比例还是{ratio(BASE2)}，中位数{fmt(BASE2['cd_median_x1000'])}，均值{fmt(BASE2['cd_mean_x1000'])}。中位数比第一轮低了{(1-float(BASE2['cd_median_x1000'])/float(BASE1['cd_median_x1000']))*100:.2f}%，但均值只降了{(1-float(BASE2['cd_mean_x1000'])/float(BASE1['cd_mean_x1000']))*100:.2f}%，整体变化其实不大。图5左边是各条件首轮执行成功的件数，右边是成功件的CD散点，每个点是一件，菱形是中位数；某个条件没有点，是因为没有算出CD，不是误差为0。")
add_picture(ASSETS / "fig5_main_results.png", 15.8, "图5  首轮共同分母11件下的可执行数与有效输出CD分布（对数轴）")

h("8.2 分别看三个因素", 2)
w41, w42 = ag("views4_native_black", 1), ag("views4_native_black", 2)
w21, w22 = ag("views2_native_black", 1), ag("views2_native_black", 2)
rl1, rl2 = ag("res_low112_black", 1), ag("res_low112_black", 2)
rh1, rh2 = ag("res_high336_black", 1), ag("res_high336_black", 2)
wh1, wh2 = ag("bg_white", 1), ag("bg_white", 2)
gr1, gr2 = ag("bg_gray", 1), ag("bg_gray", 2)
p(f"先看少画视角。4视角首轮只有{ratio(w41)}能执行，成功件的CD×10³中位数为{fmt(w41['cd_median_x1000'])}，范围{w41['cd_min_x1000']}至{w41['cd_max_x1000']}；2视角首轮{ratio(w21)}能执行，中位数{fmt(w21['cd_median_x1000'])}，范围{w21['cd_min_x1000']}至{w21['cd_max_x1000']}。默认设置的中位数只有{fmt(BASE1['cd_median_x1000'])}，两种少视角条件的成功件中位数分别约为它的{float(w41['cd_median_x1000'])/float(BASE1['cd_median_x1000']):.1f}倍和{float(w21['cd_median_x1000'])/float(BASE1['cd_median_x1000']):.1f}倍，而且这还没有算那些直接失败的件。少画图后，模型还能凭大致轮廓写出一段能跑的代码，但正交投影的信息少了，尺寸、孔位和圆弧关系就容易写错。")
p("一件件看也是同样的趋势，并不是个别离群点造成的。4视角下，件0的CD×10³从默认的0.17490升到18.42326，件1从0.21686升到51.95860，件100从0.01388升到11.78818；即使4视角里误差最小的00000093，也从0.08898升到3.37681，约是原来的38倍。2视角下，件20001从0.38255升到109.3335，件10000从0.05717升到179.2811；它成功件里最低的40.6718，仍比默认11件里最差的0.38255高很多。所以少视角并没有换来“数量少但做得精”，而是失败更多了，跑通的那些误差也普遍大了几个数量级。")
p(f"再看分辨率。低分辨率首轮{ratio(rl1)}能执行，成功件的CD×10³中位数{fmt(rl1['cd_median_x1000'])}、均值{fmt(rl1['cd_mean_x1000'])}，范围{rl1['cd_min_x1000']}至{rl1['cd_max_x1000']}。它的执行成功率甚至不比4视角低，但成功件的误差很大，说明程序能运行和零件做对了完全是两回事。高分辨率首轮{ratio(rh1)}能执行，中位数{fmt(rh1['cd_median_x1000'])}、均值{fmt(rh1['cd_mean_x1000'])}，范围{rh1['cd_min_x1000']}至{rh1['cd_max_x1000']}。调低或调高都没有比默认更好。高分辨率虽然边缘更细，显存也放得下1152个视觉token，但输出已经离训练时的输入习惯较远：有的程序能跑却偏得很远，有的直接执行失败，或者一直写到长度上限。低分辨率只有128个视觉token，小孔和圆弧被压得很粗，模型还容易反复写相似的圆弧和括号，最后把1200个token用完，报语法错误。")
p("把每一件拆开看，低分辨率的8个有效件全部在70.15以上，最差到319.27；其中最好的一个，也比默认设置最差的0.38255高两个数量级。件100第二轮从148.12变差到275.91，件10002却从87.15降到82.36，同样很差的输入下，第二轮有时变好有时变坏。高分辨率的9个有效件里，件20001的0.81037离自己的默认值0.38255最近，但也约是2.1倍；件100却从0.01388升到59.03585，件1000从0.10767升到124.09017。可见分辨率不像一个单纯的“清晰度旋钮”：我同时改了原生缩放和模型实际收到的token数，模型面对的不只是模糊一点或清楚一点，还有位置编码和序列长度的变化。高分辨率多给了细节，但不会自动让几何更对。")
exec_fail1 = 11 - int(BASE1["N_executable"])
p(f"最后看背景颜色。白底条件首轮{ratio(wh1)}可执行、{wh1['N_valid_mesh']}件有效，CD×10³中位数{fmt(wh1['cd_median_x1000'])}、均值{fmt(wh1['cd_mean_x1000'])}，约为默认基线中位数的{float(wh1['cd_median_x1000'])/float(BASE1['cd_median_x1000']):.1f}倍；其余{11-int(wh1['N_executable'])}件分别因运行错误或触及预算而失败。白底也不是每个件都差得一样：例如目标10000从基线0.05717变为0.10436，20001从0.38255变为0.38775，变化相对有限；但小目标00000093由0.08898升至19.75250，件30000由0.20324升至14.90598，我猜是这些形状的绿色边缘在浅底上变淡后，被模型看错了。中灰底条件首轮{ratio(gr1)}全部有效，CD×10³中位数{fmt(gr1['cd_median_x1000'])}、均值{fmt(gr1['cd_mean_x1000'])}：中位数仅比基线高{(float(gr1['cd_median_x1000'])/float(BASE1['cd_median_x1000'])-1)*100:.1f}%，但均值约为基线{float(gr1['cd_mean_x1000'])/float(BASE1['cd_mean_x1000']):.2f}倍，说明多数件还比较接近默认，但少数件差得很多，把平均数拉高了。逐件看，件1、1000、10000、20001与各自基线的相对差均不足0.5%，件100甚至由0.01388降至0.00635；但件10002由0.13329升至0.72639（5.45倍），件30000由0.20324恶化至2.42029（11.91倍）。所以中灰底不像白底那样让很多程序跑不出来，但也不是换了和没换一样。有的形状对底色仍很敏感，只看中位数容易漏掉那几件变差的。")

h("8.3 第二轮有没有把结果改好", 2)
p("图6逐目标比较进入第二轮的配对输出：绿色为CD较首轮下降，灰色为数值不变，红色为上升，深红为该条件首轮可执行但第二轮执行失败。没有首轮有效网格的条件不会凭空产生几何叠加反馈，故为空行。")
add_picture(ASSETS / "fig6_refinement.png", 15.5, "图6  仅对首轮可执行目标继续第二轮后的CD走向与失效计数")
bi, bs, bw, bv = REF["base_8v_native_black"]
p(f"默认设置的11个配对里，{bi}件下降、{bs}件不变、{bw}件上升、{bv}件第二轮失败。真正变好的只有演示件0，CD×10³从0.174904降到0.163580，只少了0.011324，大约−6.47%。其余10件的数值和第一轮完全一样，后来逐字节比较生成的源码，也确实连代码都没变。也就是说，在这个贪心单候选、最多两轮的设置下，多数件第一轮写成什么样，第二轮还是什么样，反馈没有带来普遍的大幅改善。原论文的迭代效果是在更大的训练数据和评测上得到的，我这里的样本和生成长度都有限，只能说明不是每一件都会从多改一轮中受益。")
p(f"改成其他渲染条件后，第二轮的结果更不理想。4视角有{sum(REF['views4_native_black'])}件进入第二轮，下降{REF['views4_native_black'][0]}件、不变{REF['views4_native_black'][1]}件、上升{REF['views4_native_black'][2]}件、失败{REF['views4_native_black'][3]}件；2视角下降{REF['views2_native_black'][0]}件、不变{REF['views2_native_black'][1]}件、上升{REF['views2_native_black'][2]}件、失败{REF['views2_native_black'][3]}件。低分辨率有{sum(REF['res_low112_black'])}件继续跑，其中{REF['res_low112_black'][0]}件变好、{REF['res_low112_black'][1]}件不变、{REF['res_low112_black'][2]}件变差、{REF['res_low112_black'][3]}件第二轮语法失败；高分辨率为下降{REF['res_high336_black'][0]}件、不变{REF['res_high336_black'][1]}件、上升{REF['res_high336_black'][2]}件、失败{REF['res_high336_black'][3]}件。低分辨率确实有个别件相对变好，比如件10002从87.15降到82.36，件1000从134.07降到87.83，但降完仍然比默认高很多；同组里也有件100从148.12升到275.91，件10001从146.48升到184.86。我的理解是，第二轮会把第一轮的写法继续放大：如果第一轮已经错得比较远，错误叠图和那段旧代码反而可能把模型带偏，不能指望多跑一轮就自动纠正。")
p(f"换背景时也有“数值降了但没修好”的情况。白底进入第二轮的8件里，{REF['bg_white'][0]}件下降、{REF['bg_white'][1]}件不变、{REF['bg_white'][2]}件上升、{REF['bg_white'][3]}件第二轮失败。件1从13.231降到6.135，件0从5.298小幅降到5.192，但件30000从14.906升到16.348，件10002从1.708微升到1.725。即使白底里改得最多的件1，仍远高于它默认时的0.21686。中灰底11件第二轮都还成功，其中{REF['bg_gray'][0]}件下降、{REF['bg_gray'][1]}件不变、{REF['bg_gray'][2]}件上升：件0、10001、30000有所下降，但前两件仍比自己的默认值高，件30000从2.420降到1.721，仍是默认0.20324的约8.5倍；件00000093反而从0.090205微升到0.093134。总体上中灰底中位数从{fmt(gr1['cd_median_x1000'])}降到{fmt(gr2['cd_median_x1000'])}，均值从{fmt(gr1['cd_mean_x1000'])}降到{fmt(gr2['cd_mean_x1000'])}，部分件确实受益，但哪些件受益、幅度多大并不固定。")
p(f"这里还有个容易看错的地方：两轮的有效件数不一样。高分辨率首轮9件有CD，中位数{fmt(rh1['cd_median_x1000'])}；第二轮只有8件算出CD，中位数反而成了{fmt(rh2['cd_median_x1000'])}，只看这两个数会以为第二轮变好了。可是把9个能配对的件逐一比较，没有一件下降：不变5件、变差3件、失败1件。中位数之所以降低，是因为原来处于中间位置的件10002第二轮失败了，被移出了统计；同时均值从{fmt(rh1['cd_mean_x1000'])}升到{fmt(rh2['cd_mean_x1000'])}。所以这里不能拿第二轮剩下的人算出的中位数说明迭代有效，必须把配对的涨跌、失败数和两轮各自分母一起摆出来。")

h("8.4 失败在哪里、可能为什么", 2)
fail_cn = {
    "syntax_error": ("语法错误 SyntaxError", "源码不可编译；典型为生成到1200 token上限仍有括号/方法链未闭合"),
    "runtime_error": ("CadQuery运行错误", "源码能编译，但执行时抛异常；这次多是StdFail_NotDone，圆弧构造没有有效结果"),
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
    caption="表6  各条件的失败类型统计", font_size=BODY_PT,
    source="数据来源：exec_result.json、metrics.json；次数按各条件×目标×轮次的尝试记录计，非仅以最终有效网格为分母。",
    align_center_cols=[2, 3],
)
p("表6中的次数跨全部条件累计，未把同一目标在各自条件中的失败合并。13次语法错误全部恰好用尽1200个新token上限；检查生成代码尾部可见，模型有时反复追加相同圆弧、坐标或圆孔语句，直到预算截断，并非仅差一个右括号的偶然笔误。首轮8次运行错误全部是生成的CadQuery草图几何条件不成立、OCCT抛出StdFail_NotDone；退化结果1次则是程序调用走通但只构造出零面对象。对同一个模型来说，少几个视角就少看到一些方向；改分辨率会改变patch数量、位置编码和序列长度；换背景则改变前景颜色的统计。三者都会让输入和原来训练时的样子不太一样。可执行率只说明语法和调用走不走得通，CD只说明那些跑通的程序表面有多接近。两个数一起看，才能分清模型是会写合法API，还是真的把零件写对了。")
p("这些失败在我看大致有三层原因。最先是图本身给的信息变了：视角太少或者太糊，模型看不清具体几何，但它还是会按常见模板写出一段看起来像样的代码，于是程序能跑，误差却大得离谱。再往下是生成过程失控：高分辨率或白底并没有让代码更短更准，有些样本反而越写越长，陷入重复，直到1200个token卡住，括号没闭合只是最后看到的现象。最后一层是第二轮把问题放大：如果第一轮的工作平面或拉伸方向就错了，再拿错误的红色轮廓去和目标叠，模型可能沿着错误方向继续补；旧的重复代码也可能被它接着写下去，结果CD更高，甚至原来能跑的第二轮也语法出错。反过来，默认和中灰底多数第二轮不动或略降，更像是第一轮已经比较接近目标时，反馈才帮得上忙。")

h("8.5 和课程示例、原论文的比较", 2)
p("表7把课程给的历史输出、原论文和我的结果放在一起比较。课程案例5以前的输出只是用来看环境和数量级，不算我的新结果；表里的统计都是这轮自己跑出来的。")
add_table(
    ["对照对象", "其设置或报告", "这次结果与差异分析"],
    [
        ("课程案例5参考输出（只作参照，不算本次统计）", "small_test默认模型、贪心两轮，历史输出CD×10³约为0.087–0.089量级，IoU为空", f"我独立跑的默认基线在同一目标两轮CD×10³都是{fmt(ag('base_8v_native_black', 1)['cd_median_x1000'])}；同时11/11有效，量级一致，说明默认渲染与推理路径对得上"),
        ("CADReasoner原论文[1]", "Qwen2-VL 2B在CAD-Recode上做课程式SFT；在DeepCAD、Fusion360、MCB等大规模基准报告迭代编辑改善几何并降低无效性", "我沿用了同族检查点和两轮反馈，但只在小样本本地数据上做固定权重、贪心、长度受限的试验；默认设置较稳，其他条件暴露了敏感性，算是补充观察，不能拿这些数直接和原论文基准比高低"),
        ("默认设置与六种改动（表5）", "共同11件；只改渲染，模型权重和解码固定", f"默认{ratio(BASE1)}首轮有效、CD中位{fmt(BASE1['cd_median_x1000'])}；少视角、低分辨率、白底、高分辨率等条件要么更容易执行失败，要么误差大很多，说明结果很依赖输入图"),
    ],
    widths_cm=[3.25, 5.75, 6.8], caption="表7  课程参考、原论文和本次结果的比较", font_size=BODY_PT,
)
p("这样比较的原因是：各条件用的是同一批目标、同一个权重、同样的提示模板和生成长度，同一件在不同条件下的结果可以一一对应。但我也要说明，我没有重做原论文的大规模训练和三阶段课程，也没有跑它的全部评测指标。所以我的结论只限于这次课程环境和这批样本上看到的情况，既不能用来否定原方法，也不能当成普遍规律。")

# ============================================================================
# 9 体会总结
# ============================================================================
h("9 体会总结", 1)
h("9.1 实际遇到的问题与解决", 2)
p("首先遇到的是怎么正确使用课程案例。手册多次提醒案例5不能直接点Run All，交付版的开关会真的启动GPU推理、微调和评价，全部跑完要很久。所以我只把Notebook当作了解流程、权重和输入输出的参考，没有从头运行，也没有改原文件，而是把需要的渲染、生成、执行和评测部分在单独目录里重新串起来。这样原模型和原代码都能保留下来，我也好按选题要求每次只改一个条件，并把每轮结果都存下来。")
p("加载模型时也碰到一个缓存问题。本地文件明明在，直接写仓库名离线加载却报无法连接Hugging Face。后来查到是快照解析的问题，改成把本地只读快照目录直接传给模型和处理器就好了。这也让我意识到，要让别人也能重跑，光写一个随机种子不够，权重快照、库版本和路径都得交代清楚。还有一个小坑是原Plotter拼图空着的地方默认是白色。我第一次少画视角时，没画的区域变成一大片亮白，和黑底完全不同，这样“少看了几个方向”和“背景变了”就混在一起了。后来我只把没填的格子改成黑色，又确认默认8视角仍是原来的绿色黑底和476×952，才把减视角的条件正式算进去。")
h("9.2 对方法局限性的认识", 2)
p("做完以后我最大的感受是，能写出可运行的代码和真的把零件画对，不是一回事。有的条件明明程序正常结束还导出了STL，可CD比默认大很多；反过来，写到1200个token被截断的程序在语法阶段就过不去，根本没有资格算CD。如果只看能执行的比例，会高估坏输入下程序还能不能用；只看跑通样本的平均CD，又会把失败的全忽略掉。所以我把总尝试数、有效件数、中位数和失败原因分开记，不让缺失值悄悄变成0。")
p("背景那组也让我对“对比度”有了更具体的认识。白底并不是图上越亮就越清楚：原来的绿色前景合到白底上变成浅绿色，模型反而更容易看错。中灰底虽然不是原来的黑底，边缘对比还保留了一些，结果比白底好得多。高分辨率图像看着更细，但模型并没有跟着写得更好。我原来以为清晰一点总归有帮助，实际并不是这样。")
p("这次实验的不足主要有五点。一是11件本地样本太少，10件演示样还未必独立于预训练语料，结果只能看个大致方向。二是只测了一个检查点和贪心的单条路径，没有多跑几个随机种子，也没有置信区间，换种采样方式结果可能不同。三是只做了两轮，首轮失败就没有反馈，不能说明更多轮或者多候选挑选会不会更好。四是我没有重新训练，也没有提出新网络，只是复现已有模型并比较不同输入，所以归在复现型，不是改进型。五是IoU全部缺失，CD本身又只能看表面距离，孔有没有真的打通、拓扑是否封闭、体积对不对都判断不了。以后如果条件允许，可以从公开测试集里单独抽一批样本，多试几个种子和候选，或者把渲染的各个因素交叉起来看；换到装了Manifold3D或Blender的独立环境后，也可以把体积IoU补上。")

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
p("完整工程在交付包内的实验目录中，整理后公开在 https://github.com/ruin-link/cadreasoner-render-study （main分支）。仓库里有渲染、推理、执行和统计脚本，6幅图的图源、汇总表、说明文档、依赖清单和MIT许可；课程原来的工程、模型权重、原始STL和带本机路径的原始运行记录没有上传，仍放在本机交付包里。下面列出我新增的主要文件和几段关键代码，原仓库的权重始终只读。这次没有保存优化器和微调权重，所以记录比走完案例5全流程小得多。")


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
    "cad_render_study/",
    "├─ configs.py                 # 7种条件的视点、分辨率、底色与检查点声明",
    "├─ render_variants.py         # 只读导入原Plotter；改视角、尺寸和背景的子进程",
    "├─ run_conditions.py          # 12GB GPU上离线加载、贪心生成、逐轮保存与调度",
    "├─ execute_pred.py            # 隔离执行生成CadQuery源码、导出STL并记录异常",
    "├─ summarize_results.py       # 从原始done/metrics/generation聚合CSV，失败不剔除",
    "├─ check_environment.py       # 版本、GPU、模型缓存检查（图2用的就是它）",
    "├─ show_run_records.py        # 打印几段已保存的运行结果（图4在Jupyter里运行它）",
    "├─ prepare_lab_notes.py, capture_jupyter.py  # 运行临时Notebook并用浏览器截图",
    "├─ make_figures.py            # 画结构图、输入对照图和统计图，不生成或改写截图",
    "├─ build_report.py            # 生成可编辑DOCX，并把汇总表里的数填进报告",
    "├─ artifacts/main/            # 原始run_log.jsonl、每条件/目标/轮次的程序、STL、PNG、JSON",
    "├─ artifacts/evidence/        # Jupyter截图原图、裁剪图和实际运行过的临时Notebook",
    "├─ tables/                    # per_iteration.csv, aggregate.csv, paired_by_target.csv等",
    "└─ report/                    # DOCX初稿、图源与Word分页检查记录",
])

h("11.2 核心代码摘录", 2)
p("下面是我实际运行的脚本里几段主要代码，省略了出错处理和日志输出。第一段算底色合成，黑底时就是原来的红绿合并；第二段是固定权重做生成以及截取上一轮程序的地方；第三段是子进程执行生成代码并用 r.val() 导出 STL 的检查。")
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
    out = OUTDIR / "CADReasoner渲染质量实验报告_初稿v0.1.docx"
    doc.save(str(out))
    print(out)
    return out


if __name__ == "__main__":
    save_document()
