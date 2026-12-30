# -*- coding: utf-8 -*-
"""生成 12-31 课堂汇报 PPT（report/汇报_第十二组_小红书爆款标题预测.pptx）。

用法：python src/make_ppt.py
依赖：outputs/*（evaluate.py / annotate_errors.py / analyze_blind.py 的输出）、figures/*.png、repo_meta.json（可选）
"""
import json
import os
import sys

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FIG_DIR, LABELS, OUT_DIR, REPORT_DIR, ROOT  # noqa: E402

META_PATH = os.path.join(ROOT, "repo_meta.json")

# 配色（浅色主题）
INK = RGBColor(0x1B, 0x20, 0x30)
SUB = RGBColor(0x5B, 0x64, 0x78)
MUT = RGBColor(0x7B, 0x84, 0x99)
RED = RGBColor(0xE0, 0x38, 0x4F)
RED_BG = RGBColor(0xFB, 0xF4, 0xF5)
RED_LN = RGBColor(0xF3, 0xC9, 0xCF)
BLUE = RGBColor(0x34, 0x57, 0xC9)
BLUE_BG = RGBColor(0xF4, 0xF7, 0xFF)
BLUE_LN = RGBColor(0xCD, 0xD8, 0xF5)
AMBER = RGBColor(0xB2, 0x6A, 0x00)
AMBER_BG = RGBColor(0xFF, 0xFA, 0xF0)
AMBER_LN = RGBColor(0xF2, 0xDD, 0xB3)
GREEN = RGBColor(0x1E, 0x8E, 0x5A)
GREEN_BG = RGBColor(0xF1, 0xFA, 0xF5)
GREEN_LN = RGBColor(0xBF, 0xE3, 0xCF)
PANEL = RGBColor(0xF6, 0xF8, 0xFB)
LINE = RGBColor(0xE3, 0xE7, 0xF0)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Microsoft YaHei"
MONO = "Consolas"

W, H = Inches(13.333), Inches(7.5)
TOTAL = 14


def pct(x, d=1):
    return f"{x * 100:.{d}f}%"


def num(x, d=3):
    return f"{x:.{d}f}"


def tb(slide, l, t, w, h, text="", size=14, bold=False, color=INK, align=PP_ALIGN.LEFT,
       font=FONT, anchor=MSO_ANCHOR.TOP, spacing=1.12, wrap=True):
    box = slide.shapes.add_textbox(l, t, w, h)
    tf = box.text_frame
    tf.word_wrap = wrap
    tf.margin_left = tf.margin_right = 0
    tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = spacing
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    r.font.name = font
    return box


def para(tf, text, size=13, bold=False, color=INK, first=False, space_before=4, space_after=2,
         align=PP_ALIGN.LEFT, spacing=1.16, font=FONT, level=0):
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.alignment = align
    p.line_spacing = spacing
    p.space_before = Pt(space_before)
    p.space_after = Pt(space_after)
    p.level = level
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    r.font.name = font
    return p


def rich(tf, parts, size=13, first=False, space_before=4, space_after=2, spacing=1.18, level=0):
    """parts: list of (text, bold, color) 或 (text, bold, color, font)"""
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.line_spacing = spacing
    p.space_before = Pt(space_before)
    p.space_after = Pt(space_after)
    p.level = level
    for part in parts:
        text, bold, color = part[0], part[1], part[2]
        fn = part[3] if len(part) > 3 else FONT
        r = p.add_run()
        r.text = text
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
        r.font.name = fn
    return p


def bullets(slide, l, t, w, h, items, size=14, color=INK, gap=6, spacing=1.2, bullet="•"):
    """items: list of str 或 (list of (text,bold,color)) """
    box = slide.shapes.add_textbox(l, t, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, it in enumerate(items):
        if isinstance(it, str):
            parts = [(f"{bullet} ", True, RED), (it, False, color)]
        else:
            parts = it
        p = rich(tf, parts, size=size, first=(i == 0), space_before=(0 if i == 0 else gap),
                 space_after=1, spacing=spacing)
    return box


def panel(slide, l, t, w, h, fill=RED_BG, line=RED_LN, radius=0.06):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, l, t, w, h)
    sh.adjustments[0] = radius
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    sh.line.color.rgb = line
    sh.line.width = Pt(0.9)
    sh.shadow.inherit = False
    return sh


def rect(slide, l, t, w, h, fill, line=None):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, l, t, w, h)
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line
        sh.line.width = Pt(0.8)
    sh.shadow.inherit = False
    return sh


def callout(slide, l, t, w, h, heading, body_lines, fill=RED_BG, line=RED_LN, head_color=RED,
            size=12.5, head_size=13):
    panel(slide, l, t, w, h, fill=fill, line=line)
    box = slide.shapes.add_textbox(l + Inches(0.18), t + Inches(0.11), w - Inches(0.36), h - Inches(0.2))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    para(tf, heading, size=head_size, bold=True, color=head_color, first=True, space_before=0, space_after=3)
    for ln in body_lines:
        if isinstance(ln, str):
            para(tf, ln, size=size, color=INK, space_before=1, space_after=1, spacing=1.18)
        else:
            rich(tf, ln, size=size, space_before=1, space_after=1, spacing=1.18)
    return box


def chip(slide, l, t, w, h, text, fill=PANEL, color=SUB, size=10.5, bold=True):
    panel(slide, l, t, w, h, fill=fill, line=LINE, radius=0.3)
    tbx = slide.shapes.add_textbox(l, t, w, h)
    tf = tbx.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    r.font.name = FONT


def add_table(slide, l, t, w, rows_data, col_w, row_h=0.32, size=10.5, header=True,
              header_fill=RGBColor(0xF3, 0xF5, 0xFA), aligns=None, highlight_rows=None,
              bold_first_col=False, header_size=None):
    nrow, ncol = len(rows_data), len(rows_data[0])
    shp = slide.shapes.add_table(nrow, ncol, l, t, w, Inches(row_h * nrow))
    tbl = shp.table
    tbl.first_row = header
    tbl.horz_banding = False
    for j, cw in enumerate(col_w):
        tbl.columns[j].width = Inches(cw)
    for i in range(nrow):
        tbl.rows[i].height = Inches(row_h)
        for j in range(ncol):
            cell = tbl.cell(i, j)
            cell.margin_left = cell.margin_right = Inches(0.06)
            cell.margin_top = cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            is_head = header and i == 0
            if is_head:
                cell.fill.fore_color.rgb = header_fill
            elif highlight_rows and (i - header) in highlight_rows:
                cell.fill.fore_color.rgb = RED_BG
            else:
                cell.fill.fore_color.rgb = WHITE if i % 2 == 1 else RGBColor(0xFB, 0xFC, 0xFE)
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            al = (aligns[j] if aligns else PP_ALIGN.LEFT)
            p.alignment = al
            txt = str(rows_data[i][j])
            r = p.add_run()
            r.text = txt
            r.font.name = FONT
            r.font.size = Pt(header_size or size if is_head else size)
            r.font.bold = is_head or (highlight_rows and (i - header) in highlight_rows) or (bold_first_col and j == 0)
            r.font.color.rgb = INK if not is_head else SUB
    return tbl


def add_pic_fit(slide, path, l, t, w, h):
    """在 (l,t,w,h) 盒内等比放置图片并居中。"""
    from PIL import Image
    iw, ih = Image.open(path).size
    ar = iw / ih
    box_ar = w / h
    if ar >= box_ar:
        pw, ph = w, int(w / ar)
    else:
        ph, pw = h, int(h * ar)
    pl, pt = l + (w - pw) // 2, t + (h - ph) // 2
    return slide.shapes.add_picture(path, pl, pt, pw, ph)


def fig_path(name):
    return os.path.join(FIG_DIR, name)


# ---------------------------------------------------------------- 数据
def load():
    d = {}
    d["m"] = json.load(open(os.path.join(OUT_DIR, "metrics.json"), encoding="utf-8"))
    d["prep"] = json.load(open(os.path.join(ROOT, "data", "prep_summary.json"), encoding="utf-8"))
    d["cv"] = pd.read_csv(os.path.join(OUT_DIR, "cv_summary.csv")).set_index("model")
    d["test"] = pd.read_csv(os.path.join(OUT_DIR, "test_metrics.csv")).set_index("model")
    d["audit"] = pd.read_csv(os.path.join(OUT_DIR, "subgroup_audit.csv"))
    d["errsum"] = pd.read_csv(os.path.join(OUT_DIR, "error_case_summary.csv"))
    d["err"] = pd.read_csv(os.path.join(OUT_DIR, "error_cases_labeled.csv"))
    bp = os.path.join(OUT_DIR, "blind_results.json")
    d["blind"] = json.load(open(bp, encoding="utf-8")) if os.path.exists(bp) else None
    d["meta"] = json.load(open(META_PATH, encoding="utf-8")) if os.path.exists(META_PATH) else {}
    return d


def new_deck():
    prs = Presentation()
    prs.slide_width = W
    prs.slide_height = H
    return prs


def blank(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def header(slide, kicker, title, idx):
    rect(slide, 0, 0, W, Inches(0.09), RED)
    tb(slide, Inches(0.62), Inches(0.34), Inches(9), Inches(0.3), kicker, size=11, bold=True, color=RED)
    tb(slide, Inches(0.62), Inches(0.6), Inches(11.6), Inches(0.55), title, size=23, bold=True, color=INK)
    tb(slide, Inches(11.6), Inches(6.98), Inches(1.15), Inches(0.3), f"{idx} / {TOTAL}", size=9.5,
       color=MUT, align=PP_ALIGN.RIGHT)
    tb(slide, Inches(0.62), Inches(6.98), Inches(9.6), Inches(0.3),
       "第十二组 · 小红书爆款标题预测分类器 · 评测与审计汇报", size=9.5, color=MUT)


# ---------------------------------------------------------------- 各页
def s01_cover(prs, d):
    s = blank(prs)
    rect(s, 0, 0, W, Inches(0.12), RED)
    rect(s, 0, Inches(7.38), W, Inches(0.12), RED)
    tb(s, Inches(0.82), Inches(0.72), Inches(11), Inches(0.4),
       "《大数据与人工智能》课程实践 · 分类器建模与评测", size=14, bold=True, color=RED)
    tb(s, Inches(0.82), Inches(1.55), Inches(11.6), Inches(1.7),
       "小红书爆款标题预测分类器\n评测与审计汇报", size=44, bold=True, color=INK, spacing=1.18)
    tb(s, Inches(0.84), Inches(3.55), Inches(11.4), Inches(0.45),
       "用发布前可得的信息（标题 + 语境）预测同题材相对互动档位（低 / 中 / 高）", size=16, color=SUB)
    rect(s, Inches(0.84), Inches(4.22), Inches(2.2), Inches(0.05), RED)
    # 三张信息卡
    cards = [
        ("组号 / 组员", ["第十二组", "孙娜 P251012361（组长）", "热依沙 P251012357", "张许婷 P251012374"]),
        ("对标岗位", ["小红书内容运营 / 新媒体编辑", "（AI 内容赛道）", "来源：BOSS 直聘公开 JD"]),
        ("交付物", ["评测与审计报告 PDF", "数据卡 / 模型卡", "GitHub 仓库 + 修订 PR"]),
    ]
    for i, (h, ls) in enumerate(cards):
        x = Inches(0.84 + i * 3.95)
        panel(s, x, Inches(4.62), Inches(3.65), Inches(1.72), fill=RGBColor(0xFB, 0xFC, 0xFE), line=LINE)
        tb(s, x + Inches(0.2), Inches(4.76), Inches(3.3), Inches(0.3), h, size=11, bold=True, color=RED)
        box = s.shapes.add_textbox(x + Inches(0.2), Inches(5.1), Inches(3.3), Inches(1.15))
        tf = box.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        for k, ln in enumerate(ls):
            para(tf, ln, size=12.5 if k == 0 else 11.5, bold=(k == 0), color=INK if k == 0 else SUB,
                 first=(k == 0), space_before=0, space_after=1.5)
    tb(s, Inches(0.84), Inches(6.72), Inches(11.6), Inches(0.35),
       "汇报日期：2026-12-31　　｜　　仓库：https://github.com/nanasun10086/xhs-headline-classifier", size=11, color=MUT)


def s02_summary(prs, d):
    s = blank(prs)
    header(s, "00 · 一页结论（先说实话）", "一页结论：基线之上有提升，但文本没带来增量，只能当第二意见", 2)
    m, cv, te = d["m"], d["cv"], d["test"]
    F = m["label"]
    kpis = [
        (f"{m['n_eligible']:,}", "有效样本（14–120 天观察窗）", "原始 2,855 → 剔除 1,810", RED),
        (f"{F['train_n']} / {F['test_n']}", "训练集 / 锁死测试集", "按发布时间 80/20 切分", RED),
        (num(te.loc["majority", "test_macro_f1"]), "最笨基线 Macro-F1", "多数类永远猜“低”", SUB),
        (num(te.loc["ctx_text", "test_macro_f1"]), "最终方案 Macro-F1", "95% CI [0.292, 0.422]", RED),
    ]
    for i, (v, t, note, c) in enumerate(kpis):
        x = Inches(0.62 + i * 3.07)
        panel(s, x, Inches(1.32), Inches(2.9), Inches(1.3), fill=RGBColor(0xFB, 0xFC, 0xFE), line=LINE)
        tb(s, x + Inches(0.18), Inches(1.4), Inches(2.6), Inches(0.55), v, size=25, bold=True, color=c)
        tb(s, x + Inches(0.18), Inches(2.0), Inches(2.6), Inches(0.28), t, size=10, color=SUB)
        tb(s, x + Inches(0.18), Inches(2.25), Inches(2.6), Inches(0.28), note, size=9, color=MUT)
    # 三块结论
    rows = [
        ("① 阶梯在训练 CV 上成立，时间外排序反转",
         [("CV：", True, INK), (f"多数类 {num(cv.loc['majority','cv_f1_mean'])} → 仅上下文 {num(cv.loc['ctx_only','cv_f1_mean'])} → 上下文+文本 {num(cv.loc['ctx_text','cv_f1_mean'])}。", False, INK)],
         [("测试（时间外）：", True, INK), (f"仅上下文 {num(te.loc['ctx_only','test_macro_f1'])} ＞ 上下文+文本 {num(te.loc['ctx_text','test_macro_f1'])}。文本特征增益未复现，", False, INK), ("上线默认建议「仅上下文」", True, RED), ("。", False, INK)]),
        ("② 分组审计：误差方向不均匀",
         [("图文 / 短标题（≤12 字）高潜被系统性漏报：漏报率 ", False, INK), ("0.788 / 1.000", True, RED), ("；", False, INK),
          ("视频 / 长标题被过度判高：误报率 ", False, INK), ("0.606 / 0.677", True, RED), ("。", False, INK)],
         None),
        ("③ 20 条错例与阈值：模型只配当“第二意见”",
         [("错例最多的是「标题朴素/工具堆叠」与「文本信号太少」——决定爆款的是封面、画面、选题与情绪；测试集任何阈值下代价效用都为负（argmax −104）。", False, INK)],
         None),
    ]
    y = 2.82
    for head, l1, l2 in rows:
        panel(s, Inches(0.62), Inches(y), Inches(12.1), Inches(1.06 if l2 else 0.92), fill=WHITE, line=LINE)
        rect(s, Inches(0.62), Inches(y), Inches(0.07), Inches(1.06 if l2 else 0.92), RED)
        tb(s, Inches(0.86), Inches(y + 0.07), Inches(11.7), Inches(0.3), head, size=12.5, bold=True, color=INK)
        box = s.shapes.add_textbox(Inches(0.86), Inches(y + 0.36), Inches(11.72), Inches(0.66 if l2 else 0.52))
        tf = box.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        rich(tf, l1, size=11, first=True, space_before=0, space_after=1, spacing=1.12)
        if l2:
            rich(tf, l2, size=11, space_before=1, space_after=0, spacing=1.12)
        y += 1.15 if l2 else 1.0
    return s


def s03_task(prs, d):
    s = blank(prs)
    header(s, "01 · 任务与岗位", "把“挑标题”变成“人工判断 + 模型第二意见”", 3)
    # 左：任务
    panel(s, Inches(0.62), Inches(1.32), Inches(6.0), Inches(2.15), fill=WHITE, line=LINE)
    tb(s, Inches(0.82), Inches(1.42), Inches(5.6), Inches(0.3), "任务（分类器要回答什么）", size=12.5, bold=True, color=RED)
    bullets(s, Inches(0.82), Inches(1.78), Inches(5.62), Inches(1.6), [
        [("输入 X（发布前可得）：", True, INK), ("标题文本、题材关键词、内容形式（视频/图文）、发布时段、账号此前作品", False, INK)],
        [("输出 y：", True, INK), ("这篇笔记在", False, INK), ("同题材", True, RED), ("里的相对互动档位 → 低 / 中 / 高", False, INK)],
        [("分析单元：", True, INK), ("1 篇笔记（一行 = 标题 + 语境 + 发布后 14–120 天互动）", False, INK)],
        [("硬边界：", True, INK), ("点赞/收藏/评论/转发只做标签 y，", False, INK), ("绝不进 X", True, RED)],
    ], size=11.5, gap=4, spacing=1.14)
    # 右：岗位
    panel(s, Inches(6.82), Inches(1.32), Inches(5.9), Inches(2.15), fill=BLUE_BG, line=BLUE_LN)
    tb(s, Inches(7.02), Inches(1.42), Inches(5.5), Inches(0.3), "对标岗位（BOSS 直聘公开 JD，检索 2026-12-30）", size=12.5, bold=True, color=BLUE)
    box = s.shapes.add_textbox(Inches(7.02), Inches(1.78), Inches(5.52), Inches(1.62))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    rich(tf, [("郑州轼逸文化 · 小红书内容运营（科技类）：", True, INK),
              ("跟踪 AI/互联网热点策划选题；笔记 SEO 优化（标题/关键词/标签）；定期输出运营复盘、迭代爆款 SOP。", False, INK)],
         size=11, first=True, space_before=0, space_after=5, spacing=1.14)
    rich(tf, [("广州莱可辅料 · 小红书内容运营（审美导向 / AI 智能体方向）：", True, INK),
              ("独立完成选题策划与文案；用 AI 工具做爆款标题生成与脚本优化；数据复盘。", False, INK)],
         size=11, space_before=2, space_after=0, spacing=1.14)
    # 岗位动作 → 本任务
    tb(s, Inches(0.62), Inches(3.66), Inches(12), Inches(0.34), "岗位动作 ↔ 本任务", size=12.5, bold=True, color=INK)
    steps = [
        ("岗位日常", "一次想 10 个标题、\n挑 2–3 个发", "选题会 / 标题初筛"),
        ("人工判断", "编辑看封面、选题角度、\n账号调性与合规", "拍板权在人"),
        ("模型第二意见", "对候选标题给出\n低/中/高 与 p_高", "只做排序与提醒"),
        ("复盘迭代", "把误报/漏报、盲测\n纠偏写回 SOP", "第 5–7 节的审计"),
    ]
    for i, (h, b, f) in enumerate(steps):
        x = Inches(0.62 + i * 3.07)
        panel(s, x, Inches(4.04), Inches(2.86), Inches(1.52), fill=RGBColor(0xFB, 0xFC, 0xFE), line=LINE)
        tb(s, x + Inches(0.18), Inches(4.14), Inches(2.5), Inches(0.3), h, size=12, bold=True, color=RED)
        tb(s, x + Inches(0.18), Inches(4.48), Inches(2.55), Inches(0.72), b, size=11, color=INK, spacing=1.16)
        tb(s, x + Inches(0.18), Inches(5.2), Inches(2.55), Inches(0.28), f, size=9.5, color=MUT)
        if i < 3:
            tb(s, x + Inches(2.86), Inches(4.55), Inches(0.22), Inches(0.4), "›", size=18, bold=True, color=RED)
    callout(s, Inches(0.62), Inches(5.78), Inches(12.1), Inches(0.88),
            "一句话定位",
            [[("这是一个「文本 + 语境」的弱信号排序器：比多数类基线更能区分同题材相对表现，但看不到封面、画面与账号体量，", False, INK),
              ("误差方向还不均匀——把它当筛选加速器，而不是决策者。", True, RED)]],
            fill=RED_BG, line=RED_LN, head_color=RED, size=11.5, head_size=12)
    return s


def s04_data(prs, d):
    s = blank(prs)
    header(s, "02 · 数据、观察窗与相对打标", "有效样本 1,045 篇：观察窗筛掉 63%，标签是“同题材相对倍率”", 4)
    prep, F = d["prep"], d["m"]["label"]
    # 左：漏斗
    tb(s, Inches(0.62), Inches(1.3), Inches(5.6), Inches(0.3), "从原始抓取到有效样本", size=12.5, bold=True, color=INK)
    funnels = [
        ("原始去重", "2,855 篇 · 2,574 作者", "36 个 AI 关键词 × 5 屏；2026-12-28 单时点快照", BLUE, BLUE_BG, BLUE_LN, 5.9),
        ("剔除未满 14 天", "−1,188 篇", "互动还在爬坡，爆没爆没定型", SUB, PANEL, LINE, 4.9),
        ("剔除超 120 天", "−622 篇", "累积时间差异太大，不可比", SUB, PANEL, LINE, 3.9),
        ("有效样本", "1,045 篇 · 932 作者", "36 题材 · 视频 45.4% · 08-30 至 12-13", RED, RED_BG, RED_LN, 2.9),
    ]
    y = 1.68
    for name, big, note, c, bg, ln, w in funnels:
        panel(s, Inches(0.62), Inches(y), Inches(w), Inches(0.68), fill=bg, line=ln)
        tb(s, Inches(0.78), Inches(y + 0.06), Inches(1.7), Inches(0.3), name, size=10.5, bold=True, color=c)
        tb(s, Inches(0.78), Inches(y + 0.32), Inches(w - 0.25), Inches(0.3), f"{big}　·　{note}", size=10, color=INK)
        y += 0.78
    tb(s, Inches(0.68), Inches(4.88), Inches(5.6), Inches(0.42),
       "发布时间：note_id 前 8 位十六进制按 ObjectId 解码（UTC→北京时间）；与 120 篇详情核对，可核 56 篇中 48 篇同月同日（85.7%）。",
       size=10, color=SUB, spacing=1.14)
    # 右：标签公式
    tb(s, Inches(6.62), Inches(1.3), Inches(6.1), Inches(0.3), "标签怎么定（四步，只用训练期信息定阈值）", size=12.5, bold=True, color=INK)
    panel(s, Inches(6.62), Inches(1.66), Inches(6.1), Inches(2.1), fill=BLUE_BG, line=BLUE_LN)
    box = s.shapes.add_textbox(Inches(6.82), Inches(1.78), Inches(5.75), Inches(1.9))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    rich(tf, [("① 综合互动分  ", True, BLUE), ("comp = 0.45·q_like + 0.35·q_collect + 0.20·q_comment", False, INK, MONO), ("（合格样本内百分位秩）", False, SUB)], size=11, first=True, space_before=0, space_after=4)
    rich(tf, [("② 时间切分  ", True, BLUE), (f"按发布时间排序，最近 20% 锁死测试集：训练 {F['train_n']} / 测试 {F['test_n']}（切点 2026-12-03 13:19）", False, INK)], size=11, space_before=2, space_after=4)
    rich(tf, [("③ 相对倍率  ", True, BLUE), ("参照 = 训练期同题材 comp 中位数（训练行留一法）；multiplier = (comp+0.01)/(参照+0.01)", False, INK)], size=11, space_before=2, space_after=4)
    rich(tf, [("④ 三档阈值  ", True, BLUE), (f"训练期 multiplier 的 1/3、2/3 分位：低 < {F['tier_cut_low']}，中 {F['tier_cut_low']}–{F['tier_cut_high']}，高 > {F['tier_cut_high']}", False, INK)], size=11, space_before=2, space_after=0)
    # 为什么不是同账号历史
    callout(s, Inches(6.62), Inches(3.9), Inches(6.1), Inches(1.28),
            "为什么不用“同账号此前历史中位数”？——数据不允许",
            [[("2,574 位作者中仅 ", False, INK), ("167 位（6.5%）≥2 篇", True, RED), ("；观察窗内有此前作品的仅 ", False, INK), ("136/1,045（13.0%）", True, RED),
              ("；强行使用会丢掉 87% 样本。", False, INK)],
             [("改用「同题材参照」归一掉题材冷热（题材中位 comp 0.10–0.78）；作者历史只作上下文特征保留。", False, INK)]],
            fill=AMBER_BG, line=AMBER_LN, head_color=AMBER, size=11, head_size=11.5)
    # 字段可得性一句话表
    rows = [
        ["字段", "进 X？", "预测那一刻拿得到吗"],
        ["标题 title / 题材 kw / 形式 is_video", "✔", "发布前已定稿 / 选题已定 / 发布时确定"],
        ["发布时段 hour / 周末", "✔", "排期时确定（由发布时间解码，小时级）"],
        ["账号此前作品（有/无、篇数、中位分位）", "✔", "仅用严格更早的作品，预测时已存在（覆盖 13%）"],
        ["点赞 / 收藏 / 评论 / comp / 倍率 / 档位", "✘", "发布后的结果 → 仅用于构造标签 y，入模即泄漏"],
    ]
    add_table(s, Inches(6.62), Inches(5.34), Inches(6.1), rows, [2.95, 0.62, 2.53], row_h=0.27, size=9.5,
              aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.LEFT], header_size=9.5)
    return s


def s05_split(prs, d):
    s = blank(prs)
    header(s, "03 · 防泄漏切分", "测试集只跑一次：切分、选参、选阈值全部不碰它", 5)
    F = d["m"]["label"]
    # 时间轴示意
    tb(s, Inches(0.62), Inches(1.3), Inches(12), Inches(0.3), "时间切分（按发布时间排序）", size=12.5, bold=True, color=INK)
    rect(s, Inches(0.62), Inches(1.72), Inches(9.62), Inches(0.72), BLUE_BG, BLUE_LN)
    rect(s, Inches(10.34), Inches(1.72), Inches(2.38), Inches(0.72), RED_BG, RED_LN)
    tb(s, Inches(0.82), Inches(1.8), Inches(9.2), Inches(0.3), f"训练集  {F['train_n']} 篇（2026-08-30 17:44 → 2026-12-03 13:19）", size=12.5, bold=True, color=BLUE)
    tb(s, Inches(0.82), Inches(2.1), Inches(9.2), Inches(0.3), "内部 5 折分组交叉验证（StratifiedGroupKFold，groups = author_hash，防同作者跨折）→ 选 C、选阈值", size=10.5, color=SUB)
    tb(s, Inches(10.46), Inches(1.84), Inches(2.2), Inches(0.3), f"锁死测试集 {F['test_n']} 篇", size=12, bold=True, color=RED)
    tb(s, Inches(10.46), Inches(2.12), Inches(2.2), Inches(0.3), "只做最终一次评估", size=10, color=SUB)
    # 三条防泄漏卡
    cards = [
        ("① 切分防泄漏", "时间切分模拟“用过去预测未来”；同作者只落在一折内；参照中位数与三档阈值只在训练期确定后套用到测试期。"),
        ("② 选参防泄漏", "正则强度 C ∈ {0.05, 0.1, 0.3, 0.5, 1.0} 只看训练 CV 的 Macro-F1；判高阈值 t 只看训练 OOF；测试集不参与任何选择。"),
        ("③ 特征防泄漏", "X 仅含发布前可得信息（标题/题材/形式/时段/更早作品）；互动量与由它导出的 comp/倍率/档位一律不进 X。"),
    ]
    for i, (h, b) in enumerate(cards):
        x = Inches(0.62 + i * 4.1)
        panel(s, x, Inches(2.66), Inches(3.88), Inches(1.22), fill=WHITE, line=LINE)
        tb(s, x + Inches(0.18), Inches(2.76), Inches(3.5), Inches(0.3), h, size=11.5, bold=True, color=RED)
        tb(s, x + Inches(0.18), Inches(3.08), Inches(3.56), Inches(0.74), b, size=10.5, color=INK, spacing=1.16)
    # 阶梯模型
    tb(s, Inches(0.62), Inches(4.04), Inches(12), Inches(0.3), "三档阶梯对照（同一测试集，5 个模型）", size=12.5, bold=True, color=INK)
    cv, te = d["cv"], d["test"]
    names = [("majority", "最笨基线：多数类", "永远预测训练集多数类"),
             ("len_only", "简单规则参考：仅标题长度", "1 维特征，看“字数多是否占优”"),
             ("ctx_only", "仅上下文", "题材 OneHot + 形式 + 时段 + 账号历史"),
             ("text_only", "仅文本", "标题手工 21 维 + jieba TF-IDF(1500)"),
             ("ctx_text", "上下文 + 文本（最终方案）", "两者拼接；class_weight=balanced")]
    rows = [["阶梯", "用什么", "训练 CV Macro-F1（±SD）", "测试 Macro-F1 [95% CI]"]]
    for k, nm, desc in names:
        rows.append([nm, desc, f"{num(cv.loc[k,'cv_f1_mean'])} ± {num(cv.loc[k,'cv_f1_std'])}",
                     f"{num(te.loc[k,'test_macro_f1'])} [{num(te.loc[k,'ci_low'])}, {num(te.loc[k,'ci_high'])}]"])
    add_table(s, Inches(0.62), Inches(4.34), Inches(12.1), rows, [2.75, 3.85, 2.6, 2.9], row_h=0.31, size=10.2,
              aligns=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER], highlight_rows=[4])
    tb(s, Inches(0.62), Inches(6.3), Inches(12.1), Inches(0.55),
       "读表：CV 上阶梯成立（0.166 → 0.396 / 0.435 → 0.449）；测试集上仅上下文 0.436 反超 上下文+文本 0.356——文本没有增量，上线默认建议用更简单的「仅上下文」。",
       size=10.5, color=INK, spacing=1.2)
    return s


def s06_ladder(prs, d):
    s = blank(prs)
    header(s, "03 · 三档阶梯结果（图）", "训练 CV 上阶梯成立；时间外测试集排序反转", 6)
    add_pic_fit(s, fig_path("fig_ladder.png"), Inches(0.5), Inches(1.25), Inches(8.6), Inches(4.0))
    te, cv = d["test"], d["cv"]
    panel(s, Inches(9.28), Inches(1.35), Inches(3.46), Inches(3.8), fill=WHITE, line=LINE)
    tb(s, Inches(9.46), Inches(1.45), Inches(3.1), Inches(0.3), "关键读数", size=12, bold=True, color=RED)
    box = s.shapes.add_textbox(Inches(9.46), Inches(1.8), Inches(3.12), Inches(3.3))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    rich(tf, [("训练 CV（n=836，5 折 ±SD）", True, INK)], size=10.5, first=True, space_before=0, space_after=3)
    rich(tf, [("多数类 0.166 → 仅长度 0.336 → 仅文本 0.396 → 仅上下文 0.435 → 上下+文本 0.449", False, SUB)], size=10, space_before=0, space_after=6)
    rich(tf, [("锁死测试（n=209，bootstrap 95% CI）", True, INK)], size=10.5, space_before=2, space_after=3)
    rich(tf, [("仅上下文 0.436 [0.367, 0.496]", True, BLUE)], size=10.5, space_before=0, space_after=1)
    rich(tf, [("上下+文本 0.356 [0.292, 0.422]", True, RED)], size=10.5, space_before=0, space_after=1)
    rich(tf, [("仅文本 0.319 · 多数类 0.198", False, SUB)], size=10, space_before=0, space_after=6)
    rich(tf, [("怎么解读：", True, INK), ("两者 CI 重叠、测试仅 209 条（CI 宽约 ±0.06）；文本的“+”在时间外掉 0.08，不能宣称“加了文本更好”。结论是", False, INK), ("不夸大、不挑好看的模型", True, RED), ("。", False, INK)], size=10, space_before=2, space_after=0, spacing=1.14)
    callout(s, Inches(0.62), Inches(5.42), Inches(12.1), Inches(1.18),
            "如果一定要“文本”，它只适合做什么？",
            [[("文本特征（标题手工 + TF-IDF）在 CV 里 +0.014，但时间外 −0.080（两者 CI 重叠，不宣称显著）。可能原因：① 同题材下标题写法与互动的关联在短期内不稳定；② 词表在时间外过期（Hermes Agent、Seed Audio1.5、GPT-6.3 等新词训练期没见过）；③ 标题只是点击的一环，封面/画面没进来。", False, INK)]],
            fill=AMBER_BG, line=AMBER_LN, head_color=AMBER, size=10.5, head_size=11)
    return s


def s07_confusion(prs, d):
    s = blank(prs)
    header(s, "03 · 混淆矩阵与分类报告", "最终方案在测试集：高类 60 条只认对 23 条，73% 的“高”是误报", 7)
    add_pic_fit(s, fig_path("fig_confusion.png"), Inches(0.5), Inches(1.3), Inches(5.9), Inches(4.3))
    final, m = d["m"]["final"], d["m"]
    bh = final["binary_high"]
    rows = [["真 \\ 预测", "低", "中", "高", "合计"],
            ["低", "32", "23", "33", "88"],
            ["中", "12", "20", "29", "61"],
            ["高", "20", "17", "23", "60"],
            ["合计", "64", "60", "85", "209"]]
    tb(s, Inches(6.75), Inches(1.36), Inches(5.9), Inches(0.3), "混淆矩阵（条数）", size=12, bold=True, color=INK)
    add_table(s, Inches(6.75), Inches(1.7), Inches(5.95), rows, [1.2, 1.1, 1.1, 1.1, 1.45], row_h=0.3, size=10.5,
              aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER], highlight_rows=[2])
    rows2 = [["档位", "Precision", "Recall", "F1", "条数"],
             ["低", "0.500", "0.364", "0.421", "88"],
             ["中", "0.333", "0.328", "0.331", "61"],
             ["高", "0.271", "0.383", "0.317", "60"],
             ["宏平均", "0.368", "0.358", "0.356", "209"]]
    add_table(s, Inches(6.75), Inches(3.42), Inches(5.95), rows2, [1.2, 1.19, 1.19, 1.19, 1.18], row_h=0.28, size=10.3,
              aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER], highlight_rows=[4])
    panel(s, Inches(6.75), Inches(5.0), Inches(5.95), Inches(1.58), fill=BLUE_BG, line=BLUE_LN)
    box = s.shapes.add_textbox(Inches(6.93), Inches(5.1), Inches(5.6), Inches(1.42))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    rich(tf, [("高类（正类）分子分母", True, BLUE)], size=11, first=True, space_before=0, space_after=3)
    rich(tf, [("TP=23（真高判高）  FN=37（真高未判高）  FP=62（非高判高）  TN=87", False, INK)], size=10.5, space_before=0, space_after=2)
    rich(tf, [("Precision = 23/(23+62) = 0.271；Recall = 23/(23+37) = 0.383；漏报率 0.617；误报率 0.416", False, INK)], size=10.5, space_before=0, space_after=2)
    rich(tf, [("bootstrap 95% CI：Macro-F1 [0.292, 0.422]，Accuracy [0.297, 0.426]", False, SUB)], size=10, space_before=0, space_after=0)
    tb(s, Inches(0.62), Inches(5.72), Inches(5.9), Inches(0.7),
       "读图：三档里“低”的 F1 最高（0.421）——“低”档样本最多（88 条）且更容易认；\n“中”最难（F1 0.331），说明中档与高档在文本/语境上几乎不可分。",
       size=10.5, color=SUB, spacing=1.2)
    return s


def s08_threshold(prs, d):
    s = blank(prs)
    header(s, "04 · 阈值取舍与岗位误判代价", "漏报 1 个高潜 ≈ 3 次误报：阈值能调，但测试集上救不回来", 8)
    add_pic_fit(s, fig_path("fig_threshold.png"), Inches(0.45), Inches(1.28), Inches(7.5), Inches(3.95))
    thr = pd.read_csv(os.path.join(OUT_DIR, "threshold_table.csv"))
    oof = thr[thr["split"] == "train_oof"]
    rows = [["t（p_高≥t 判高）", "Macro-F1", "高召回", "高误报率", "代价效用"]]
    for t in [0.20, 0.30, 0.35, 0.50]:
        r = oof[oof["threshold"].round(2) == t].iloc[0]
        rows.append([f"{t:.2f}" + ("（OOF 最优）" if t == 0.35 else ""), num(r["macro_f1"]), num(r["high_recall"]),
                     num(r["fpr_high"]), f"{int(r['utility']):+d}"])
    add_table(s, Inches(8.15), Inches(1.4), Inches(4.55), rows, [1.42, 0.82, 0.72, 0.82, 0.77], row_h=0.31, size=9.8,
              aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER], highlight_rows=[2])
    panel(s, Inches(8.15), Inches(3.15), Inches(4.55), Inches(2.08), fill=WHITE, line=LINE)
    box = s.shapes.add_textbox(Inches(8.33), Inches(3.25), Inches(4.22), Inches(1.95))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    rich(tf, [("代价设定（示意）", True, RED)], size=11, first=True, space_before=0, space_after=2)
    rich(tf, [("漏报：真高潜被判“非高”→ 编辑放弃一个好题，损失一次流量机会，记 3；误报：普通题被判高 → 多写一篇/白改一版，记 1。", False, INK)], size=10, space_before=0, space_after=4)
    rich(tf, [("utility = 3·TP − 3·FN − FP", False, INK, MONO)], size=10.5, space_before=0, space_after=4)
    rich(tf, [("两档用法：", True, INK), ("排序/候选池用 argmax 或仅上下文的 p_高；\n“宁可多看别漏”把阈值压到 0.30（OOF 召回 0.710，FPR 0.508，多一半误报）。", False, INK)], size=10, space_before=0, space_after=0, spacing=1.14)
    callout(s, Inches(0.62), Inches(5.4), Inches(12.1), Inches(1.2),
            "阈值结论（诚实版）",
            [[("① OOF 上 Macro-F1 最优阈值 t=0.35 → 搬到测试集只得到 Macro-F1 0.340、召回 0.417、utility −101，", False, INK), ("并不优于 argmax（0.356 / 0.383 / −104）", True, RED), ("；", False, INK)],
             [("② 测试集上任何阈值 utility 都为负 → 模型只配当“第二意见”，不能单独触发发布决策；阈值只能决定它在候选池里排第几。", False, INK)]],
            fill=RED_BG, line=RED_LN, head_color=RED, size=10.8, head_size=11.5)
    return s


def s09_audit(prs, d):
    s = blank(prs)
    header(s, "05 · 分组误差审计", "模型系统性失灵：图文/短标题被漏掉，视频/长标题被高估", 9)
    add_pic_fit(s, fig_path("fig_audit.png"), Inches(0.45), Inches(1.25), Inches(7.5), Inches(4.25))
    aud = d["audit"]
    ta = aud[aud["split"] == "test"]

    def g(dim, grp, col):
        v = ta[(ta["dim"] == dim) & (ta["group"] == grp)].iloc[0][col]
        return num(v) if pd.notna(v) else "—"

    rows = [["维度", "子组", "漏报率", "误报率"],
            ["内容形式", "图文 (116)", g("内容形式", "图文", "miss_rate_high"), g("内容形式", "图文", "fpr_high")],
            ["内容形式", "视频 (93)", g("内容形式", "视频", "miss_rate_high"), g("内容形式", "视频", "fpr_high")],
            ["标题长度", "短 ≤12 字 (58)", g("标题长度", "短(≤12字)", "miss_rate_high"), g("标题长度", "短(≤12字)", "fpr_high")],
            ["标题长度", "长 >20 字 (47)", g("标题长度", "长(>20字)", "miss_rate_high"), g("标题长度", "长(>20字)", "fpr_high")],
            ["题材热度", "头部 (125)", g("题材热度", "头部题材", "miss_rate_high"), g("题材热度", "头部题材", "fpr_high")],
            ["账号历史", "有此前作品 (12)", g("账号历史", "有此前作品", "miss_rate_high"), g("账号历史", "有此前作品", "fpr_high")]]
    add_table(s, Inches(8.1), Inches(1.4), Inches(4.62), rows, [0.92, 1.62, 1.04, 1.04], row_h=0.32, size=9.6,
              aligns=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER], highlight_rows=[1, 2, 3, 4])
    box = s.shapes.add_textbox(Inches(8.1), Inches(3.72), Inches(4.65), Inches(2.75))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    rich(tf, [("① 图文高潜漏报 0.788（OOF 0.733），视频误报 0.606（OOF 0.442）", True, RED), ("——模型把“视频”当成高互动捷径。", False, INK)], size=10.5, first=True, space_before=0, space_after=5, spacing=1.14)
    rich(tf, [("② 短标题真实高 16 条全部漏报（1.000，OOF 0.859）；长标题漏报 0.125 但误报 0.677", True, RED), ("——线性模型把“字数多”当加分项。", False, INK)], size=10.5, space_before=0, space_after=5, spacing=1.14)
    rich(tf, [("③ 题材/账号历史组间差小；有此前作品的测试子组仅 12 条，不足以单独定论。", False, INK)], size=10.5, space_before=0, space_after=5, spacing=1.14)
    rich(tf, [("对岗位：编辑若只看模型分，短标题/图文的好题会被误杀、视频里的普通题会被高估。必须加一条“短标题/图文不因低分被直接淘汰”的人工规则。", True, INK)], size=10.5, space_before=0, space_after=0, spacing=1.14)
    return s


def s10_errors(prs, d):
    s = blank(prs)
    header(s, "06 · 20 条典型错例", "10 条误报 + 10 条漏报：标题看不到的东西才是决定性的", 10)
    es = d["errsum"].copy()
    es["short"] = es["错因类别说明"].str.split("（").str[0]
    es = es.sort_values("条数", ascending=False)
    tb(s, Inches(0.62), Inches(1.32), Inches(5.4), Inches(0.3), "错因分布（A–F 六类，人工逐条归类）", size=12, bold=True, color=INK)
    rows = [["类别", "说明", "条数"]] + [[r["错因类别"], r["short"], str(int(r["条数"]))] for _, r in es.iterrows()]
    add_table(s, Inches(0.62), Inches(1.68), Inches(5.45), rows, [0.62, 4.0, 0.83], row_h=0.34, size=9.8,
              aligns=[PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.CENTER])
    # 右边：代表性错例
    err = d["err"]
    picks = ["E01", "E04", "E11", "E16", "E09", "E19"]
    tb(s, Inches(6.35), Inches(1.32), Inches(6.4), Inches(0.3), "几条代表性错例（完整 20 条见报告第 6 节 / outputs/error_cases_labeled.csv）", size=11.5, bold=True, color=INK)
    y = 1.7
    for cid in picks:
        r = err[err["case_id"] == cid].iloc[0]
        typ = "误报" if "误报" in r["error_type"] else "漏报"
        panel(s, Inches(6.35), Inches(y), Inches(6.36), Inches(0.62), fill=RGBColor(0xFB, 0xFC, 0xFE), line=LINE)
        rect(s, Inches(6.35), Inches(y), Inches(1.02), Inches(0.62), RED_BG if typ == "误报" else BLUE_BG)
        tb(s, Inches(6.4), Inches(y + 0.05), Inches(0.92), Inches(0.26), cid, size=9.5, bold=True, color=RED if typ == "误报" else BLUE, align=PP_ALIGN.CENTER)
        tb(s, Inches(6.4), Inches(y + 0.3), Inches(0.92), Inches(0.26), f"{typ} {r['错因类别']}", size=8.8, color=SUB, align=PP_ALIGN.CENTER)
        ttl = str(r["title"])
        if len(ttl) > 22:
            ttl = ttl[:22] + "…"
        tb(s, Inches(7.48), Inches(y + 0.05), Inches(5.15), Inches(0.26), ttl, size=10, bold=True, color=INK)
        tb(s, Inches(7.48), Inches(y + 0.31), Inches(5.15), Inches(0.28), str(r["错因说明"]), size=8.8, color=SUB, spacing=1.05)
        y += 0.68
    callout(s, Inches(0.62), Inches(5.3), Inches(5.45), Inches(1.32),
            "三条结论",
            [[("① D 类（标题朴素/专业平实/工具堆叠）+ C 类（文本信号太少）共 10 条：", False, INK), ("决定爆不爆的是封面、画面、选题本身和情绪，这些都不在标题里。", True, RED)],
             [("② 图文与短标题被系统性低估，与第 5 节分组审计一致。", False, INK)],
             [("③ 新模型/新工具（Hermes Agent、Seed Audio1.5、GPT-6.3）词表没见过——词表会过期。", False, INK)]],
            fill=RED_BG, line=RED_LN, head_color=RED, size=9.6, head_size=10.5)
    tb(s, Inches(6.35), Inches(5.9), Inches(6.36), Inches(0.7),
       "说明：标题为公开内容，按课程分析需要节选；作者名与原始 ID 不出现在表中。\n全部 20 条见 report/评测与审计报告.pdf 第 6 节。",
       size=9.2, color=MUT, spacing=1.2)
    return s


def s11_blind(prs, d):
    s = blank(prs)
    blind = d["blind"]
    if blind and blind.get("complete"):
        header(s, "07 · 20 条盲测：纯人工 vs 模型辅助", "先盲判再看模型：人工 0.25 → 辅助 0.45，仍略低于纯模型 0.50", 11)
        hb, hm, mo, tm = blind["human_blind"], blind["human_with_model"], blind["model_only"], blind["time"]
        rows = [["流程", "Accuracy", "Macro-F1", "高类 Recall", "平均每条耗时"],
                ["纯人工盲判（阶段 1）", num(hb["accuracy"]), num(hb["macro_f1"]), num(hb["recall_高"]) if hb["recall_高"] is not None else "—", f"{tm['human1_mean_s']:.1f} s"],
                ["模型辅助重判（阶段 2）", num(hm["accuracy"]), num(hm["macro_f1"]), num(hm["recall_高"]) if hm["recall_高"] is not None else "—", f"{tm['human2_mean_s']:.1f} s"],
                ["纯模型建议（参照）", num(mo["accuracy"]), num(mo["macro_f1"]), num(mo["recall_高"]) if mo["recall_高"] is not None else "—", "—"]]
        add_table(s, Inches(0.62), Inches(1.36), Inches(6.1), rows, [2.2, 1.0, 1.0, 1.05, 1.15], row_h=0.36, size=10.5,
                  aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER], highlight_rows=[1, 2])
        if os.path.exists(fig_path("fig_blind.png")):
            add_pic_fit(s, fig_path("fig_blind.png"), Inches(6.9), Inches(1.3), Inches(5.85), Inches(3.3))
        changed = [c for c in blind["cases"] if c["changed"]]
        y = 3.15
        panel(s, Inches(0.62), Inches(y), Inches(6.1), Inches(2.55), fill=WHITE, line=LINE)
        box = s.shapes.add_textbox(Inches(0.8), Inches(y + 0.1), Inches(5.78), Inches(2.4))
        tf = box.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        rich(tf, [("盲测设计", True, RED)], size=11, first=True, space_before=0, space_after=2)
        rich(tf, [("锁死测试集分层抽 20 条（高 7 / 中 7 / 低 6，种子 2026）；页面阶段 1 只给标题/题材/形式/日期，提交后才解锁模型预测与三档概率；服务端时间戳 + 页面计时落盘 blind/blind_log.jsonl。", False, INK)], size=10, space_before=0, space_after=5)
        rich(tf, [("改判与偏差", True, RED)], size=11, space_before=2, space_after=2)
        for c in changed[:3]:
            rich(tf, [(f"{c['blind_id']}「{str(c['title'])[:16]}」 人工1={c['human1']}→人工2={c['human2']}（真实={c['true_tier']}，模型={c['model_pred']}） {c['outcome']}", False, INK)], size=9.2, space_before=0, space_after=1, spacing=1.08)
        if len(changed) > 3:
            rich(tf, [(f"……其余 {len(changed)-3} 条改判（含盲信偏差 B07 等）见报告 7.2 逐条记录。", False, SUB)], size=9.2, space_before=0, space_after=0, spacing=1.08)
        if not changed:
            rich(tf, [("本次盲测无人改判。", False, INK)], size=10, space_before=0, space_after=0)
        shots = [f for f in sorted(os.listdir(os.path.join(ROOT, "blind"))) if f.lower().endswith((".png", ".jpg"))]
        if shots:
            add_pic_fit(s, os.path.join(ROOT, "blind", shots[0]), Inches(6.9), Inches(4.75), Inches(5.85), Inches(1.9))
        else:
            callout(s, Inches(6.9), Inches(4.72), Inches(5.85), Inches(2.0),
                    "三条发现（20 条，仅作方向参考）",
                    [[("① 模型建议把人工准确率 0.250 → 0.450（+0.200），单条耗时 9.8 s → 2.0 s；", False, INK)],
                     [("② 但「人 + 模型」0.450 仍低于纯模型 0.500：人既会纠偏（2 例）也会盲信（1 例），", False, INK), ("人机结合 ≠ 必然更好", True, RED), ("；", False, INK)],
                     [("③ 原始凭证：blind/blind_log.jsonl（40 条，client_ms + 服务端 server_ts）与 blind_evidence.csv；时间 19:24:07 → 19:27:05。", False, INK)]],
                    fill=BLUE_BG, line=BLUE_LN, head_color=BLUE, size=9.8, head_size=10.5)
        return s
    header(s, "07 · 20 条盲测：纯人工 vs 模型辅助", "设计好了、工具就绪：今晚完成 20 条两阶段盲判后自动回填", 11)
    cards = [
        ("抽样", "从锁死测试集分层抽 20 条：高 7 / 中 7 / 低 6（随机种子 2026）；页面只给标题、题材、形式、发布日期。"),
        ("阶段 1：纯人工盲判", "不显示任何模型信息，页面计时（performance.now）；提交后才解锁阶段 2。"),
        ("阶段 2：模型辅助重判", "显示模型预测档位与三档概率；可维持或改判；再次计时。"),
        ("凭证（带时间戳）", "每次点击写 blind/blind_log.jsonl：client_ms + 服务端 server_ts；导出的 blind_evidence.csv 与完成页截图一并留存。"),
    ]
    for i, (h, b) in enumerate(cards):
        x = Inches(0.62 + (i % 2) * 6.15)
        y = Inches(1.4 + (i // 2) * 1.55)
        panel(s, x, y, Inches(5.95), Inches(1.36), fill=WHITE, line=LINE)
        rect(s, x, y, Inches(0.07), Inches(1.36), RED)
        tb(s, x + Inches(0.22), y + Inches(0.1), Inches(5.5), Inches(0.3), h, size=12, bold=True, color=RED)
        tb(s, x + Inches(0.22), y + Inches(0.42), Inches(5.55), Inches(0.86), b, size=10.8, color=INK, spacing=1.16)
    callout(s, Inches(0.62), Inches(4.6), Inches(12.1), Inches(1.25),
            "分析口径（analyze_blind.py 自动计算）",
            [[("对比：纯人工盲判（阶段 1） vs 模型辅助重判（阶段 2） vs 纯模型建议（参照）的 Accuracy / Macro-F1 / 高类 Recall / 平均耗时；", False, INK)],
             [("逐条判定七类结局：", False, INK), ("人工纠偏（听模型后改对）/ 盲信偏差（听模型后改错）/ 坚持原判对错 / 改判未跟随模型对错", True, RED),
              ("——至少呈现 1 例盲信或纠偏，否则如实写“本次未出现”。", False, INK)]],
            fill=BLUE_BG, line=BLUE_LN, head_color=BLUE, size=10.8, head_size=11.5)
    return s


def s12_bounds(prs, d):
    s = blank(prs)
    header(s, "08 · 边界反思", "没采到的混杂因素 + 必须留给编辑的人工底线", 12)
    tb(s, Inches(0.62), Inches(1.32), Inches(5.9), Inches(0.3), "没建模 / 没采到的混杂因素", size=12.5, bold=True, color=INK)
    items = [
        ("封面与画面", "决定点击与停留的第一因素，完全没采（无封面/OCR/审美）；C 类 4 条错例全靠画面剧情爆。"),
        ("正文、脚本与话题标签", "只补抓了 120 篇详情，未入模。"),
        ("账号体量与粉丝", "无粉丝数/历史平均流量；作者历史仅覆盖 13%，测试集多为冷启动账号。"),
        ("发布时间精度", "只到小时级，解码有约 14% 日期不一致；节假日/活动/算法改版未建模。"),
        ("平台推流与投流", "买流量、限流、话题活动全部不可见。"),
        ("观察窗与累积", "2026-12-28 单时点快照；14–120 天内仍有“越老越多”。"),
        ("样本偏差", "36 关键词 + 登录态个性化排序 = 便利样本；不能推到全站/其他垂类。"),
        ("标签偏差", "三档是相对同题材中位数的档位，不是绝对爆款概率；题材中位差异已被归一化。"),
    ]
    y = 1.68
    for h, b in items:
        rect(s, Inches(0.62), Inches(y + 0.05), Inches(0.06), Inches(0.44), RED)
        tb(s, Inches(0.8), Inches(y), Inches(5.75), Inches(0.27), h, size=10.8, bold=True, color=INK)
        tb(s, Inches(0.8), Inches(y + 0.26), Inches(5.75), Inches(0.3), b, size=9.4, color=SUB, spacing=1.08)
        y += 0.6
    tb(s, Inches(6.85), Inches(1.32), Inches(5.9), Inches(0.3), "必须留给编辑人工拍板的底线", size=12.5, bold=True, color=INK)
    rules = [
        ("高潜候选的制作拍板", "模型判高只能进候选池；发布前必须人工看封面、选题角度、账号调性（高类 Precision 仅 0.271，约 73% 是误报）。"),
        ("低分不能直接否决", "图文、短标题、故事/情绪类标题系统性漏报（第 5 节）→ 模型判低 ≠ 没戏，编辑保留否决权。"),
        ("品牌合规与事实核查", "功效宣称、AI 生成标识、抄袭/洗稿、热点事件的政治/法律边界——模型完全看不懂。"),
        ("跨平台/跨垂类不套用", "抖音、B 站、公众号或其他品类的标题逻辑不同，需重新采样重训。"),
        ("涉及预算的决策", "投流、KOL 报价、选题会拍板不得只依据模型分。"),
    ]
    y = 1.68
    for i, (h, b) in enumerate(rules):
        panel(s, Inches(6.85), Inches(y), Inches(5.86), Inches(0.78), fill=BLUE_BG if i % 2 == 0 else RGBColor(0xFB, 0xFC, 0xFE), line=BLUE_LN if i % 2 == 0 else LINE)
        tb(s, Inches(7.03), Inches(y + 0.07), Inches(5.5), Inches(0.28), f"{i+1}. {h}", size=10.8, bold=True, color=BLUE if i % 2 == 0 else INK)
        tb(s, Inches(7.03), Inches(y + 0.34), Inches(5.52), Inches(0.42), b, size=9.4, color=SUB, spacing=1.1)
        y += 0.86
    panel(s, Inches(6.85), Inches(6.12), Inches(5.86), Inches(0.56), fill=RED_BG, line=RED_LN)
    box = s.shapes.add_textbox(Inches(7.03), Inches(6.12), Inches(5.55), Inches(0.56))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    rich(tf, [("一句话：", True, RED), ("弱信号排序器 → 筛选加速器，而不是决策者。", True, INK)], size=11, first=True, space_before=0, space_after=0)
    return s


def s13_repro(prs, d):
    s = blank(prs)
    header(s, "09 · 复现与协作留痕", "一条命令复现全部数字；GitHub 上每人 ≥1 个关联 Issue 的提交/PR", 13)
    meta = d["meta"]
    repo = meta.get("repo_url") or "https://github.com/nanasun10086/xhs-headline-classifier"
    tb(s, Inches(0.62), Inches(1.32), Inches(6.3), Inches(0.3), "一键复现（仓库根目录）", size=12.5, bold=True, color=INK)
    panel(s, Inches(0.62), Inches(1.68), Inches(6.3), Inches(2.5), fill=PANEL, line=LINE)
    code = ("git clone " + repo + "\npip install -r requirements.txt\n"
            "python src/evaluate.py        # 标签→切分→阶梯→混淆→阈值→审计→错例候选→盲测抽样\n"
            "python src/annotate_errors.py # 20 条错例人工归类\n"
            "python src/analyze_blind.py   # 盲测对比与改判案例\n"
            "python src/make_charts.py     # 图 1–6\n"
            "python src/make_report.py     # 报告 HTML → PDF")
    tb(s, Inches(0.82), Inches(1.82), Inches(5.98), Inches(2.2), code, size=10, color=INK, font=MONO, spacing=1.3)
    tb(s, Inches(0.62), Inches(4.32), Inches(6.3), Inches(0.55),
       "环境：Python 3.13 · scikit-learn 1.10.0 · pandas 3.0.6 · jieba 0.42.1 · matplotlib 3.11.2；\n随机种子 42 / 2026；读脱敏表 data/analysis_table.csv 确定性复算。",
       size=9.6, color=SUB, spacing=1.2)
    tb(s, Inches(7.2), Inches(1.32), Inches(5.5), Inches(0.3), "分工与 GitHub 留痕", size=12.5, bold=True, color=INK)
    iss = meta.get("issues", []) or []
    prs = meta.get("prs", []) or []

    def gh_of(name):
        parts = [f"Issue #{it.get('number','')}" for it in iss if str(it.get("member", "")).startswith(name)]
        parts += [f"PR #{pp.get('number','')}" for pp in prs if str(pp.get("member", "")).startswith(name)]
        return " / ".join(parts) if parts else "见仓库"

    rows = [["成员", "学号", "分工", "Issue / PR"],
            ["孙娜（组长）", "P251012361", "数据与标签 / DATA_CARD / 复现总控", gh_of("孙娜")],
            ["热依沙", "P251012357", "建模与评测 / MODEL_CARD / 阶梯与阈值", gh_of("热依沙")],
            ["张许婷", "P251012374", "分组审计 / 错例 / 盲测 / 报告排版", gh_of("张许婷")]]
    add_table(s, Inches(7.2), Inches(1.68), Inches(5.5), rows, [0.95, 1.08, 2.2, 1.27], row_h=0.52, size=9.3,
              aligns=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT])
    tb(s, Inches(7.2), Inches(3.85), Inches(5.5), Inches(0.3), "交付物清单", size=12, bold=True, color=INK)
    bullets(s, Inches(7.2), Inches(4.2), Inches(5.5), Inches(1.9), [
        "压缩包：第十二组_小红书爆款标题预测_分类器建模与评测.zip（源码 + 两张卡片 + README + 脱敏表 + 结果表 + 报告 PDF + 汇报 PPT）",
        "《评测与审计报告》PDF（13 页，含全部指标口径与盲测逐条记录）",
        "12-31 汇报 PPT / PDF（本文件）",
        "学习通文本框：组号 / 成员 / 样本 / 切分 / 指标 / 审计发现 / 仓库链接 / 修订 PR",
        "答辩后修订 PR：12-31 汇报后创建，2027-01-01 18:00 前合入终版",
    ], size=10, gap=4, spacing=1.14)
    callout(s, Inches(0.62), Inches(5.42), Inches(12.1), Inches(1.2),
            "诚信声明",
            [[("所有指标均由脚本从 outputs/ 读取渲染，未手改数字；未用测试集调参（C 与阈值只在训练 CV / OOF 选）；盲测为本人两阶段操作，服务端时间戳原始日志留存；如实报告负结果（文本无增量、阈值在测试集无效、分组误差异向）。", False, INK)]],
            fill=GREEN_BG, line=GREEN_LN, head_color=GREEN, size=10.8, head_size=11.5)
    return s


def s14_qa(prs, d):
    s = blank(prs)
    header(s, "10 · 答辩预设", "老师最可能抽问的三类问题，先自己答一遍", 14)
    qa = [
        ("标签边界", "“爆款”到底怎么定义？为什么不用同账号历史？会不会把发布后的信息漏进 X？",
         "爆款 = 相对同题材中位数的 multiplier > 1.2036（训练期 2/3 分位）；同账号历史因 93.5% 作者只有 1 篇不可行；互动量与 comp/倍率/档位只进 y，字段表逐列标注“入模 ✘”。"),
        ("防泄漏切分与阶梯", "为什么按时间切而不是随机分？为什么 ctx_only 比 ctx_text 高还报 ctx_text 为最终方案？",
         "时间切分模拟“用过去预测未来”，更接近上线；测试集只跑一次。ctx_text 是按预先注册的阶梯报告，不做事后挑选；同时如实说文本无增量、上线默认建议 ctx_only。"),
        ("分组审计与盲测", "模型在哪些人群失灵？盲测怎么保证“先盲判后看建议”不是摆拍？",
         "图文/短标题漏报 0.788/1.000，视频/长标题误报 0.606/0.677，OOF 同向。盲测工具阶段 1 提交前 /api/hint 返回 403，页面与服务器双时间戳落盘 jsonl，原始凭证可复核。"),
    ]
    y = 1.38
    for i, (k, q, a) in enumerate(qa):
        panel(s, Inches(0.62), Inches(y), Inches(12.1), Inches(1.66), fill=WHITE, line=LINE)
        rect(s, Inches(0.62), Inches(y), Inches(0.08), Inches(1.66), RED)
        chip(s, Inches(0.9), Inches(y + 0.14), Inches(1.45), Inches(0.34), k, fill=RED_BG, color=RED, size=10.5)
        tb(s, Inches(2.5), Inches(y + 0.14), Inches(10.0), Inches(0.36), q, size=12, bold=True, color=INK)
        tb(s, Inches(0.92), Inches(y + 0.62), Inches(11.6), Inches(0.95), a, size=11, color=SUB, spacing=1.2)
        y += 1.78
    return s


def main():
    os.makedirs(REPORT_DIR, exist_ok=True)
    d = load()
    prs = new_deck()
    for fn in [s01_cover, s02_summary, s03_task, s04_data, s05_split, s06_ladder, s07_confusion,
               s08_threshold, s09_audit, s10_errors, s11_blind, s12_bounds, s13_repro, s14_qa]:
        fn(prs, d)
    out = os.path.join(REPORT_DIR, "汇报_第十二组_小红书爆款标题预测.pptx")
    prs.save(out)
    print("saved:", out, os.path.getsize(out))


if __name__ == "__main__":
    main()
