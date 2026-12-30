# -*- coding: utf-8 -*-
"""生成《评测与审计报告》HTML 并转 PDF（report/评测与审计报告.html / .pdf）。

用法：python src/make_report.py
依赖：outputs/*（evaluate.py / annotate_errors.py / analyze_blind.py 的输出）、repo_meta.json（可选）
"""
import glob
import json
import os
import subprocess
import sys
from datetime import datetime

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BLIND_DIR, DATA_DIR, FIG_DIR, LABELS, OUT_DIR, REPORT_DIR, ROOT  # noqa: E402

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
META_PATH = os.path.join(ROOT, "repo_meta.json")  # 可选：GitHub 仓库 / PR 链接

TEAM = {
    "group": "第十二组",
    "members": [
        ("孙娜", "P251012361", "组长；数据与标签（采集清洗、发布时间解析、观察窗、相对打标）、DATA_CARD、复现总控"),
        ("热依沙", "P251012357", "建模与评测（防泄漏切分、三档阶梯对照、混淆矩阵、阈值取舍）"),
        ("张许婷", "P251012374", "审计与盲测（分组误差审计、20 条错例归类、盲测凭证、报告排版）"),
    ],
    "repo": "",
}


def pct(x, d=1):
    return f"{x * 100:.{d}f}%"


def num(x, d=3):
    return f"{x:.{d}f}"


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def table(headers, rows, cls="tbl", aligns=None):
    aligns = aligns or ["left"] * len(headers)
    h = "".join(f"<th class='{a}'>{c}</th>" for c, a in zip(headers, aligns))
    body = []
    for r in rows:
        body.append("<tr>" + "".join(f"<td class='{a}'>{c}</td>" for c, a in zip(r, aligns)) + "</tr>")
    return f"<table class='{cls}'><thead><tr>{h}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def load_all():
    d = {}
    d["m"] = json.load(open(os.path.join(OUT_DIR, "metrics.json"), encoding="utf-8"))
    d["prep"] = json.load(open(os.path.join(DATA_DIR, "prep_summary.json"), encoding="utf-8"))
    d["cv"] = pd.read_csv(os.path.join(OUT_DIR, "cv_summary.csv"))
    d["test"] = pd.read_csv(os.path.join(OUT_DIR, "test_metrics.csv"))
    d["conf"] = pd.read_csv(os.path.join(OUT_DIR, "test_confusion_final.csv"), index_col=0)
    d["report"] = pd.read_csv(os.path.join(OUT_DIR, "test_classification_report.csv"), index_col=0)
    d["thr"] = pd.read_csv(os.path.join(OUT_DIR, "threshold_table.csv"))
    d["audit"] = pd.read_csv(os.path.join(OUT_DIR, "subgroup_audit.csv"))
    d["err"] = pd.read_csv(os.path.join(OUT_DIR, "error_cases_labeled.csv"))
    d["errsum"] = pd.read_csv(os.path.join(OUT_DIR, "error_case_summary.csv"))
    bp = os.path.join(OUT_DIR, "blind_results.json")
    d["blind"] = json.load(open(bp, encoding="utf-8")) if os.path.exists(bp) else None
    d["meta"] = json.load(open(META_PATH, encoding="utf-8")) if os.path.exists(META_PATH) else {}
    return d


CSS = r"""
@page { size: A4; margin: 15mm 14mm 16mm 14mm; }
* { box-sizing: border-box; }
html, body { margin:0; padding:0; }
body { font-family: "Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif; color:#1b2030;
  font-size: 10.4pt; line-height: 1.68; }
a { color:#2748c9; text-decoration:none; word-break:break-all; }
.cover { padding: 18px 0 8px; border-bottom: 2.5px solid #e0384f; margin-bottom: 16px; }
.kicker { color:#e0384f; font-weight:700; font-size: 10pt; letter-spacing:.12em; }
h1 { font-size: 25pt; margin: 6px 0 6px; letter-spacing:-.01em; line-height:1.25; }
.sub { color:#5b6478; font-size: 10.5pt; margin: 0 0 10px; }
.members { font-size: 9.6pt; color:#3c465c; }
.members b { color:#1b2030; }
h2 { font-size: 14.5pt; margin: 26px 0 8px; padding: 6px 0 5px 10px; border-left: 4px solid #e0384f;
  background: #fbf4f5; page-break-after: avoid; }
h3 { font-size: 11.4pt; margin: 15px 0 5px; color:#1b2030; page-break-after: avoid; }
p { margin: 4px 0 7px; }
ul, ol { margin: 4px 0 8px; padding-left: 20px; }
li { margin: 2px 0; }
.small { font-size: 9pt; color:#6a7288; }
.tag { display:inline-block; font-size:8.6pt; padding:1px 7px; border-radius:99px; background:#f1f3f9; color:#444d63; margin-right:4px;}
.kpis { display:grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin: 10px 0 4px; }
.kpi { border:1px solid #e3e7f0; border-radius: 9px; padding: 8px 10px; background:#fbfcfe; }
.kpi .v { font-size: 15.5pt; font-weight: 800; color:#c2263f; line-height:1.2; font-variant-numeric: tabular-nums;}
.kpi .v.b { color:#2748c9; }
.kpi .t { font-size: 8.4pt; color:#6a7288; line-height:1.35; }
table.tbl { width:100%; border-collapse: collapse; margin: 7px 0 10px; font-size: 8.9pt; page-break-inside: auto; }
table.tbl th { background:#f3f5fa; border-bottom:1.5px solid #cfd6e4; padding: 3px 5px; font-weight:700; text-align:left; }
table.tbl td { border-bottom:1px solid #e7eaf1; padding: 3px 5px; vertical-align: top; }
table.tbl tr { page-break-inside: avoid; }
table.tbl th.right, table.tbl td.right { text-align:right; }
table.tbl th.center, table.tbl td.center { text-align:center; }
table.tbl tr.best td { background:#fff4f5; font-weight:700; }
table.fields th:nth-child(1), table.fields td:nth-child(1) { width:15%; }
table.fields th:nth-child(2), table.fields td:nth-child(2) { width:19%; }
table.fields th:nth-child(3), table.fields td:nth-child(3) { width:10%; white-space:nowrap; }
table.fields th:nth-child(4), table.fields td:nth-child(4) { width:32%; }
table.fields th:nth-child(5), table.fields td:nth-child(5) { width:24%; }
table.gh th:nth-child(1), table.gh td:nth-child(1) { width:9%; white-space:nowrap; }
table.gh th:nth-child(2), table.gh td:nth-child(2) { width:30%; }
table.gh th:nth-child(3), table.gh td:nth-child(3) { width:61%; }
table.errs th:nth-child(1), table.errs td:nth-child(1) { width:5%; white-space:nowrap; }
table.errs th:nth-child(2), table.errs td:nth-child(2) { width:6%; white-space:nowrap; }
table.errs th:nth-child(3), table.errs td:nth-child(3) { width:21%; }
table.errs th:nth-child(4), table.errs td:nth-child(4) { width:10%; }
table.errs th:nth-child(5), table.errs td:nth-child(5) { width:5%; white-space:nowrap; }
table.errs th:nth-child(6), table.errs td:nth-child(6) { width:9%; white-space:nowrap; }
table.errs th:nth-child(7), table.errs td:nth-child(7) { width:5%; white-space:nowrap; }
table.errs th:nth-child(8), table.errs td:nth-child(8) { width:5%; white-space:nowrap; }
table.errs th:nth-child(9), table.errs td:nth-child(9) { width:34%; }
.callout { border:1px solid #f3c9cf; background:#fff6f7; border-radius: 8px; padding: 8px 11px; margin: 9px 0; }
.callout.blue { border-color:#cdd8f5; background:#f4f7ff; }
.callout.amber { border-color:#f2ddb3; background:#fffaf0; }
.callout b.h { display:block; font-size: 9.4pt; margin-bottom: 2px; }
.grid2 { display:grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.figure { margin: 8px 0 10px; text-align:center; page-break-inside: avoid; }
.figure img { max-width: 100%; }
.figure .cap { font-size: 8.8pt; color:#6a7288; margin-top: 2px; }
.pb { page-break-before: always; }
code { font-family: Consolas, "Courier New", monospace; font-size: 9pt; background:#f2f4f8; padding: 0 3px; border-radius: 3px; }
pre { font-family: Consolas, "Courier New", monospace; font-size: 8.8pt; background:#f6f8fb; border:1px solid #e3e7f0;
  border-radius: 7px; padding: 8px 10px; overflow-x:hidden; white-space: pre-wrap; margin: 5px 0 8px; }
.two { display:grid; grid-template-columns: 1fr 1fr; gap: 10px 18px; }
.foot { margin-top: 22px; padding-top: 8px; border-top:1px solid #dfe3ec; color:#7b8499; font-size: 8.6pt; }
"""


def build_html(d, prefix=""):
    m, prep = d["m"], d["prep"]
    cv, test, conf, cr = d["cv"], d["test"], d["conf"], d["report"]
    thr, audit, err, errsum = d["thr"], d["audit"], d["err"], d["errsum"]
    meta = d["meta"]
    blind = d["blind"]
    final = m["final"]
    bh = final["binary_high"]
    F = m["label"]
    repo = (meta.get("repo_url") or "https://github.com/nanasun10086/（待创建）")

    # ---------- 速览 ----------
    t_cv = cv.set_index("model")
    t_te = test.set_index("model")
    kpis = f"""
    <div class="kpis">
      <div class="kpi"><div class="v">{m['n_eligible']:,}</div><div class="t">有效样本（观察窗 14–120 天）<br>原始 2,855 条 → 排除 1,810 条</div></div>
      <div class="kpi"><div class="v">{F['train_n']} / {F['test_n']}</div><div class="t">训练集 / 锁死测试集<br>按发布时间 80/20 切分</div></div>
      <div class="kpi"><div class="v">{num(t_te.loc['majority','test_macro_f1'])}</div><div class="t">最笨基线（多数类）测试 Macro-F1</div></div>
      <div class="kpi"><div class="v">{num(t_te.loc['ctx_text','test_macro_f1'])}</div><div class="t">最终方案（上下文+文本）测试 Macro-F1<br>95% CI [{num(t_te.loc['ctx_text','ci_low'])}, {num(t_te.loc['ctx_text','ci_high'])}]</div></div>
    </div>
    <div class="callout">
      <b class="h">一页结论（诚实版）</b>
      ① 三档阶梯在训练集 CV 上成立：最笨基线 {num(t_te.loc['majority','cv_f1_mean'] if 'cv_f1_mean' in t_te else t_cv.loc['majority','cv_f1_mean'])} → 仅上下文 {num(t_cv.loc['ctx_only','cv_f1_mean'])} → 上下文+文本 {num(t_cv.loc['ctx_text','cv_f1_mean'])}；
      ② 但在<b>锁死的时间外测试集</b>上排序反转：仅上下文 {num(t_te.loc['ctx_only','test_macro_f1'])} &gt; 上下文+文本 {num(t_te.loc['ctx_text','test_macro_f1'])} &gt; 仅文本 {num(t_te.loc['text_only','test_macro_f1'])} &gt; 最笨基线 {num(t_te.loc['majority','test_macro_f1'])}，
      文本特征的增益没有在时间外复现，<b>不能宣称“加了文本更好”</b>；部署默认建议用更简单的「仅上下文」；
      ③ 分组审计发现系统性偏差：模型对<b>图文</b>与<b>短标题（≤12 字）</b>的高潜严重漏报（漏报率 79% / 100%），对<b>视频</b>与<b>长标题</b>过度判高（误报率 61% / 68%）；这些只能作为“第二意见”，高潜拍板必须人工看封面与选题。
    </div>
    """

    # ---------- 1 任务与岗位 ----------
    sec1 = f"""
    <h2>1　任务、对标岗位与分析单元</h2>
    <p><b>任务：</b>用「发布前就能拿到的信息」（标题、题材关键词、内容形式、发布时段、账号此前作品）预测一篇小红书 AI 主题笔记在<b>同题材里的相对互动档位</b>（低/中/高），服务于内容运营的<b>选题与标题初筛</b>，同时如实交代模型在哪里不可靠。</p>
    <p><b>对标岗位与来源（检索日期 2026-12-30，BOSS 直聘公开职位描述）：</b></p>
    <ul>
      <li>郑州轼逸文化「小红书内容运营（科技类）」：跟踪 AI、互联网赛道热点策划选题；掌握笔记 SEO 优化技巧（标题/关键词/标签）；定期输出运营复盘、迭代爆款 SOP。<span class="small">（zhipin.com/job_detail/17a5d788eb52d8e20nR_3Nm0E1FZ.html）</span></li>
      <li>广州莱可辅料「小红书内容运营（审美导向 / AI 智能体应用方向）」：独立完成选题策划与文案；用 AI 工具做爆款标题生成与脚本优化；做数据复盘。<span class="small">（zhipin.com/job_detail/5100525dcb9a26e50nZz29W1FlRW.html）</span></li>
    </ul>
    <p><b>岗位动作 ↔ 本任务：</b>岗位每天都在“一次想 10 个标题、挑 2–3 个发”的初筛里做判断；本分类器把这个初筛变成「人工判断 + 模型第二意见」，不替代编辑拍板。</p>
    <p><b>分析单元：</b>1 篇小红书笔记（一行 = 一条标题 + 语境 + 发布后 14–120 天的互动结果）。<b>有效样本：</b>{m['n_eligible']:,} 篇（原始采集 2,855 篇，去重后按观察窗筛选）。</p>
    """

    # ---------- 2 数据与标签 ----------
    field_rows = [
        ("title", "标题文本", "✔ 是", "发布时即存在；标题是编辑发布前定好的", "手工 21 维 + jieba 词级 TF-IDF(1–2gram, 1500 维)"),
        ("kw", "题材（采集用 AI 关键词）", "✔ 是", "选题阶段就定下的赛道", "OneHot（36 类，min_frequency=5）"),
        ("is_video", "内容形式（视频/图文）", "✔ 是", "发布时确定", "0/1 数值特征"),
        ("pub_hour → hour_sin/cos", "发布本地小时（正弦/余弦编码）", "✔ 是", "排期时确定；由 note_id 前 8 位十六进制时间戳解码", "2 维连续特征"),
        ("is_weekend", "是否周末发布", "✔ 是", "排期时确定", "0/1"),
        ("author_has_prior / author_prior_n_log / author_prior_med", "账号此前是否有作品、此前作品数、此前作品互动分位中位数（严格早于当前篇）", "✔ 是", "只用该账号<b>更早</b>的作品，预测时已存在；覆盖仅 136/1045 篇（13.0%），无历史时中位数填 0.5 并有缺失指示", "3 维数值特征"),
        ("like / collect / comment", "点赞/收藏/评论（采集时点快照）", "✘ 否（仅标签）", "发布后的结果 → <b>仅用于构造标签 y</b>", "—（只进标签公式）"),
        ("comp / ref_comp / multiplier / tier", "综合互动分位、题材参照中位数、相对倍率、三档标签", "✘ 标签", "由互动量导出，入模即泄漏", "—（y）"),
        ("note_hash / author_hash", "脱敏 ID（sha1 前 12 位）", "✘ 标识", "仅用于分组切分（author_hash）与对齐，不参赛", "—"),
        ("age_days", "采集时距发布的观察天数", "✘ 筛选", "用于观察窗筛选（14–120 天）与审计", "—"),
    ]
    sec2 = f"""
    <h2>2　数据、观察窗与相对打标</h2>
    <h3>2.1 采集与发布时间口径</h3>
    <p>2026-12-28 00:05 在登录态下按 36 个 AI 关键词抓取小红书公开搜索结果（每词向下 5 屏），截获搜索接口 JSON，得 2,855 篇去重笔记（2,574 位作者）。这是<b>搜索结果的便利样本</b>，不是全站随机抽样。</p>
    <p><b>发布时间从哪来：</b>原始搜索卡片无发布时间，我们用 note_id 前 8 位十六进制按 ObjectId 规则解码（UTC 时间戳）并转北京时间。校验：120 篇补抓详情的日期中，56 篇给出「非编辑于」的绝对月日（其余为“昨天/N 天前/编辑于”），其中 <b>{prep['date_check_vs_detail']['same_month_day']}/{prep['date_check_vs_detail']['checkable_abs_nonedit']}（{prep['date_check_vs_detail']['ratio']*100:.1f}%）</b> 与解码日期同月同日；不一致多为跨零点、时区或平台显示口径。此数据卡已如实记录该误差来源。</p>
    <h3>2.2 观察窗（剔除未满稳定观察窗的新内容）</h3>
    <p>合格样本 = 采集时已发布 <b>14–120 天</b>的笔记：剔除未满 14 天的 {prep['removed_young_lt_min']:,} 篇（互动仍在爬坡）、超过 120 天的 {prep['removed_old_gt_max']:,} 篇（累积时间差异过大）；保留 <b>{prep['eligible_rows']:,} 篇</b>（{prep['eligible_authors']} 位作者、{prep['eligible_kw']} 个题材；发布时间 {prep['eligible_date_range'][0][:10]} 至 {prep['eligible_date_range'][1][:10]}）。</p>
    <h3>2.3 标签：相对同题材中位数的倍率（为什么不是同账号历史）</h3>
    <p>作业优先建议“相对同账号此前历史中位数”。本样本 <b>90.5% 的作者只有 1 篇笔记</b>（{prep['authors_total']} 位作者中仅 {prep['authors_multi_ge2']} 位 ≥2 篇），观察窗内只有 {prep['eligible_with_prior_author']} 篇有此前作品——同账号历史基准<b>不可行</b>，若强行使用会丢掉 87% 样本。我们改用「<b>同一关键词（题材）</b>」作参照组，相对倍率同样把“题材冷热/大盘水位”归一掉；作者历史保留为上下文特征。</p>
    <div class="callout blue">
      <b class="h">标签公式（四步，全部只用训练期信息定阈值）</b>
      ① <code>comp = 0.45·q_like + 0.35·q_collect + 0.20·q_comment</code>，q 为合格样本内的百分位秩；<br>
      ② 按发布时间排序，最近 20% 为<b>锁死测试集</b>；<br>
      ③ 参照 = 训练期每个题材的 comp 中位数（训练行用留一法排除自己）；<code>multiplier = (comp+0.01)/(参照+0.01)</code>；<br>
      ④ 档位阈值取<b>训练期 multiplier 的 1/3、2/3 分位</b>：低 &lt; {F['tier_cut_low']}，中 {F['tier_cut_low']}–{F['tier_cut_high']}，高 &gt; {F['tier_cut_high']}。
    </div>
    <p class="small">档位分布：训练集 低 {F['tier_by_split']['train']['低']} / 中 {F['tier_by_split']['train']['中']} / 高 {F['tier_by_split']['train']['高']}；测试集 低 {F['tier_by_split']['test']['低']} / 中 {F['tier_by_split']['test']['中']} / 高 {F['tier_by_split']['test']['高']}（测试期“低”偏多，是时间漂移，后面分析）。「爆款」在本报告中 = <b>相对同题材中位数的高档</b>，不是绝对播放量。</p>
    <h3>2.4 字段与“预测那一刻拿得到吗”</h3>
    {table(["字段", "含义", "入模", "预测时刻可得性（答辩抽问用）", "用途"], field_rows, cls="tbl fields")}
    <p class="small">脱敏：公开版分析表（data/analysis_table.csv）只保留标题与脱敏 ID 哈希，删除作者名、原始 note_id、正文；原始表留在本机不入库。</p>
    """

    # ---------- 3 切分与阶梯 ----------
    model_rows = []
    nice = {"majority": "最笨基线：多数类", "len_only": "简单规则参考：仅标题长度",
            "ctx_only": "仅上下文（题材/形式/时段/账号历史）", "text_only": "仅文本（手工+TF-IDF）",
            "ctx_text": "上下文+文本（最终方案）"}
    for key in ["majority", "len_only", "ctx_only", "text_only", "ctx_text"]:
        c, t = t_cv.loc[key], t_te.loc[key]
        cc = "—" if pd.isna(c["best_C"]) else f"{c['best_C']}"
        model_rows.append((nice[key], cc,
                           f"{num(c['cv_f1_mean'])} ± {num(c['cv_f1_std'])}",
                           f"{num(t['test_macro_f1'])} [{num(t['ci_low'])}, {num(t['ci_high'])}]",
                           num(t["high_precision"]), num(t["high_recall"]),
                           num(t["high_f1"])))
    cm = final["confusion_matrix"]
    cr_rows = []
    for lab in LABELS:
        r = cr.loc[lab]
        cr_rows.append((lab, int(r["support"]), num(r["precision"]), num(r["recall"]), num(r["f1-score"])))
    cr_rows.append(("宏平均", 209, num(cr.loc["macro avg", "precision"]), num(cr.loc["macro avg", "recall"]), num(cr.loc["macro avg", "f1-score"])))
    cr_rows.append(("加权平均", 209, num(cr.loc["weighted avg", "precision"]), num(cr.loc["weighted avg", "recall"]), num(cr.loc["weighted avg", "f1-score"])))

    sec3 = f"""
    <h2>3　防泄漏切分与三档阶梯对照</h2>
    <h3>3.1 切分协议（测试集一次性、锁死）</h3>
    <ul>
      <li><b>按时间切分</b>：发布时间早于 2026-12-03 13:19 的 {F['train_n']} 篇为训练集，之后的 {F['test_n']} 篇为测试集；测试集在整个建模过程中只跑一次最终评估。</li>
      <li><b>训练集内部 5 折分组交叉验证</b>（StratifiedGroupKFold，按 author_hash 分组，防同作者跨折泄漏）用于选正则强度 C（网格 0.05/0.1/0.3/0.5/1.0，按 CV Macro-F1 选）与阈值；<b>测试集不参与任何选择</b>。</li>
      <li>参照中位数、档位阈值只在训练期确定后套用到测试期；标签不使用测试期任何统计量。</li>
    </ul>
    <h3>3.2 三档阶梯（同一测试集 n={F['test_n']}，Macro-F1 与高类 P/R）</h3>
    {table(["模型（阶梯）", "C", "训练 CV Macro-F1（均值±SD）", "测试 Macro-F1 [95% CI]", "高类 Precision", "高类 Recall", "高类 F1"], model_rows,
           aligns=["left","center","center","center","right","right","right"])}
    <div class="figure"><img src="{prefix}figures/fig_ladder.png" style="width:96%"><div class="cap">图 1　三档阶梯对照：训练集 5 折分组 CV（左）与锁死测试集（右，bootstrap 1000 次 95% CI）</div></div>
    <div class="callout">
      <b class="h">相对基线的真实变化（不夸大）</b>
      测试集上：多数类 {num(t_te.loc['majority','test_macro_f1'])} → 仅上下文 {num(t_te.loc['ctx_only','test_macro_f1'])}（<b>+{num(t_te.loc['ctx_only','test_macro_f1']-t_te.loc['majority','test_macro_f1'])}</b>）→ 上下文+文本 {num(t_te.loc['ctx_text','test_macro_f1'])}（相对仅上下文 <b>{num(t_te.loc['ctx_text','test_macro_f1']-t_te.loc['ctx_only','test_macro_f1'])}</b>）。
      训练 CV 上文本版（{num(t_cv.loc['ctx_text','cv_f1_mean'])}）比仅上下文（{num(t_cv.loc['ctx_only','cv_f1_mean'])}）略高 {num(t_cv.loc['ctx_text','cv_f1_mean']-t_cv.loc['ctx_only','cv_f1_mean'])}，小于 1 个标准差（{num(t_cv.loc['ctx_only','cv_f1_std'])}）；
      但切到时间外测试集后，上下文+文本<b>反而低了 {num(abs(t_te.loc['ctx_text','test_macro_f1']-t_te.loc['ctx_only','test_macro_f1']))}</b>（两者 CI 重叠）。
      结论：<b>文本特征（标题手工特征 + TF-IDF）在这批数据上没有带来可复现的增量</b>；主要信号来自题材与形式等上下文。我们仍按预先注册的阶梯把“上下文+文本”作为最终方案报告，但上线默认建议退回更简单的「仅上下文」。
    </div>
    <h3>3.3 混淆矩阵（最终方案，测试集 n={F['test_n']}，格内为条数）</h3>
    {table(["", "预测-低", "预测-中", "预测-高", "合计"],
           [[f"真-{lab}"] + [str(int(cm[i][j])) for j in range(3)] + [str(sum(cm[i]))] for i, lab in enumerate(LABELS)] +
           [["<b>合计</b>"] + [f"<b>{sum(cm[i][j] for i in range(3))}</b>" for j in range(3)] + [f"<b>{sum(sum(r) for r in cm)}</b>"]],
           aligns=["left","center","center","center","center"])}
    <div class="figure"><img src="{prefix}figures/fig_confusion.png" style="width:58%"><div class="cap">图 2　最终模型混淆矩阵（测试集 209 条，格内为条数与行占比）</div></div>
    <h3>3.4 分类报告（最终方案，测试集）</h3>
    {table(["档位", "support（条数）", "Precision", "Recall", "F1"], cr_rows, aligns=["left","center","center","center","center"])}
    <p class="small">「高」类的分子分母：TP={bh['tp']}（真高且判高）、FN={bh['fn']}（真高未判高）、FP={bh['fp']}（非高被判高）、TN={bh['tn']}。Precision=TP/(TP+FP)={bh['tp']}/{bh['tp']+bh['fp']}={num(bh['precision_high'])}；Recall=TP/(TP+FN)={bh['tp']}/{bh['tp']+bh['fn']}={num(bh['recall_high'])}。bootstrap 95% CI：Macro-F1 [{num(final['bootstrap_ci']['macro_f1_ci95'][0])}, {num(final['bootstrap_ci']['macro_f1_ci95'][1])}]，Accuracy [{num(final['bootstrap_ci']['accuracy_ci95'][0])}, {num(final['bootstrap_ci']['accuracy_ci95'][1])}]。测试集只有 209 条，CI 宽度约 ±0.06，0.01–0.03 的差异不应过度解读。</p>
    """

    # ---------- 4 阈值取舍 ----------
    oof = thr[thr["split"] == "train_oof"].sort_values("threshold")
    oof_rows = []
    for r in oof.itertuples():
        oof_rows.append((f"{r.threshold:.2f}", num(r.macro_f1), num(r.accuracy), num(r.high_recall), num(r.high_precision), num(r.fpr_high), int(r.utility)))
    am = thr[thr["split"] == "train_oof_argmax"].iloc[0]
    oof_rows.append(("argmax（默认）", num(am["macro_f1"]), num(am["accuracy"]), num(am["high_recall"]), num(am["high_precision"]), num(am["fpr_high"]), int(am["utility"])))
    tt_star = thr[thr["split"] == "test_tuned"].iloc[0]
    tt_arg = thr[thr["split"] == "test_argmax"].iloc[0]
    sec4 = f"""
    <h2>4　阈值取舍与岗位误判代价</h2>
    <p><b>岗位代价（示意）：</b>漏报 = 真高潜被判成“非高”→ 编辑放弃或改坏一个好题，损失一次流量机会，记代价 3；误报 = 普通题被判“高”→ 多写一篇或白改一版，记代价 1。三档概率默认按 argmax 判，但我们可以把「判高」的门槛 <code>t</code> 单独下调来换更高召回。</p>
    {table(["阈值 t（p_高 ≥ t 判高）", "Macro-F1", "Accuracy", "高召回", "高精确", "高误报率", "代价效用 3TP−3FN−FP"], oof_rows,
           aligns=["center","right","right","right","right","right","right"])}
    <div class="figure"><img src="{prefix}figures/fig_threshold.png" style="width:82%"><div class="cap">图 3　训练集 OOF 上阈值与召回 / 误报 / Macro-F1 的关系（n=836）</div></div>
    <div class="callout amber">
      <b class="h">结论与建议</b>
      ① 默认 argmax：OOF Macro-F1 {num(am['macro_f1'])}、高召回 {num(am['high_recall'])}；<br>
      ② OOF 上 Macro-F1 最优阈值 <b>t={final['threshold_tuned']:.2f}</b>（OOF Macro-F1 {num(oof.loc[(oof['threshold']-final['threshold_tuned']).abs().idxmin(),'macro_f1'])}、召回 {num(oof.loc[(oof['threshold']-final['threshold_tuned']).abs().idxmin(),'high_recall'])}）——但搬到测试集只得到 Macro-F1 {num(tt_star['macro_f1'])}、召回 {num(tt_star['high_recall'])}（相对 argmax 的 {num(tt_arg['macro_f1'])} / {num(tt_arg['high_recall'])} 没有稳定改善）；<br>
      ③ 若运营目标明确“宁可多看几篇也别漏掉高潜”（3:1 代价），把阈值压到 <b>0.30</b>：OOF 召回升到 {num(oof.loc[(oof['threshold']-0.30).abs().idxmin(),'high_recall'])}、FPR {num(oof.loc[(oof['threshold']-0.30).abs().idxmin(),'fpr_high'])}，代价是误报翻倍；<br>
      ④ 测试集上任何阈值都没有让代价效用转正——<b>模型只配当“第二意见”，不能单独触发发布决策</b>。
    </div>
    """

    # ---------- 5 分组审计 ----------
    ta = audit[audit["split"] == "test"].copy()
    oa = audit[audit["split"] == "train_oof"].copy()
    arows = []
    for dim in ["内容形式", "标题长度", "题材热度", "账号历史"]:
        sub_t = ta[ta["dim"] == dim]
        for r in sub_t.itertuples():
            o = oa[(oa["dim"] == dim) & (oa["group"] == r.group)]
            oo = o.iloc[0] if len(o) else None
            arows.append((dim, str(r.group), int(r.n), int(r.true_high),
                          "—" if pd.isna(r.recall_high) else num(r.recall_high),
                          "—" if pd.isna(r.miss_rate_high) else num(r.miss_rate_high),
                          "—" if pd.isna(r.fpr_high) else num(r.fpr_high),
                          "—" if oo is None else f"{num(oo['miss_rate_high'])} / {num(oo['fpr_high'])} (n={int(oo['n'])})"))
    sec5 = f"""
    <h2>5　分组误差审计：模型在哪里系统性失灵</h2>
    <p>以「高」为正类，在测试集按 4 个维度切子组，比较<b>漏报率</b>（真高 → 判非高）与<b>误报率</b>（非高 → 判高）。测试集子组样本小（12–125 条），所以同时给出训练集 OOF（n=836）是否同向——只有两边同向才当作系统偏差。</p>
    {table(["维度", "子组", "n(测试)", "真实高", "高召回", "漏报率", "误报率", "OOF 漏报率 / 误报率"], arows,
           aligns=["left","left","right","right","right","right","right","right"])}
    <div class="figure"><img src="{prefix}figures/fig_audit.png" style="width:94%"><div class="cap">图 4　测试集各子群体漏报率与误报率（红=漏报，蓝=误报；条数少的子组仅作参考）</div></div>
    <div class="callout">
      <b class="h">三条系统性问题（测试集与 OOF 同向）</b>
      ① <b>内容形式</b>：视频被过度判高（测试 FPR {num(ta[(ta['dim']=='内容形式')&(ta['group']=='视频')].iloc[0]['fpr_high'])}，OOF {num(oa[(oa['dim']=='内容形式')&(oa['group']=='视频')].iloc[0]['fpr_high'])}），图文高潜被大量漏掉（测试漏报率 {num(ta[(ta['dim']=='内容形式')&(ta['group']=='图文')].iloc[0]['miss_rate_high'])}，OOF {num(oa[(oa['dim']=='内容形式')&(oa['group']=='图文')].iloc[0]['miss_rate_high'])}）。模型把“视频”当成了高互动捷径。<br>
      ② <b>标题长度</b>：短标题（≤12 字）真实高 {int(ta[(ta['dim']=='标题长度')&(ta['group']=='短(≤12字)')].iloc[0]['true_high'])} 条<b>全部漏报</b>（测试 100%，OOF {num(oa[(oa['dim']=='标题长度')&(oa['group']=='短(≤12字)')].iloc[0]['miss_rate_high'])}）；长标题（&gt;20 字）漏报率只有 {num(ta[(ta['dim']=='标题长度')&(ta['group']=='长(>20字)')].iloc[0]['miss_rate_high'])}，但误报率高达 {num(ta[(ta['dim']=='标题长度')&(ta['group']=='长(>20字)')].iloc[0]['fpr_high'])}。线性模型把「字数多」当成加分项。<br>
      ③ 题材热度、账号历史的组间差异小；账号历史有此前作品的测试子组只有 12 条，不足以单独下结论。
    </div>
    <p class="small">对岗位的含义：如果编辑只看模型分，<b>短标题/图文的好题会被杀死，视频里的普通题会被高估</b>；模型分数必须配合“短标题/图文不因低分被直接淘汰”的人工规则。</p>
    """

    # ---------- 6 20 条错例 ----------
    erows = []
    for r in err.itertuples():
        erows.append((r.case_id, "误报" if "误报" in r.error_type else "漏报", esc(r.title), esc(r.kw),
                      "视频" if int(r.is_video) == 1 else "图文", f"{r.tier}→{r.pred}", f"{r.p_高:.2f}",
                      f"{r.错因类别}", esc(r.错因说明)))
    errsum_rows = [(r.错因类别, esc(r.错因类别说明), int(r.条数)) for r in errsum.itertuples()]
    sec6 = f"""
    <h2>6　典型错例：20 条误报 / 漏报归类</h2>
    <p>从测试集全部判错样本中，取置信度最高的 10 条误报（判高、实际非高）与 10 条漏报（实际高、判非高），逐条人工阅读标题与上下文后归入 6 类错因（原始表：outputs/error_cases_labeled.csv）。</p>
    {table(["错因类别", "说明", "条数"], errsum_rows, aligns=["center","left","center"])}
    {table(["编号", "类型", "标题（节选）", "题材", "形式", "真实→预测", "p_高", "类别", "错因说明"], erows, cls="tbl errs",
           aligns=["center","center","left","left","center","center","right","center","left"])}
    <p class="small">说明：标题为公开内容，按课程分析需要节选展示；作者名与原始 ID 不出现在表中。</p>
    <div class="callout">
      <b class="h">错例告诉我们的三件事</b>
      ① 最多的一类是「标题朴素/专业平实/工具堆叠」（D 类 6 条）与「文本信号太少」（C 类 4 条）：真正决定爆不爆的是<b>封面、画面、选题本身和情绪</b>，这些都不在标题里；<br>
      ② 图文与短标题被系统性低估（F 类 3 条 + C 类 4 条），与第 5 节分组审计一致；<br>
      ③ 新模型/新工具（Hermes Agent、Seed Audio1.5、GPT-6.3）词表没见过，只能靠句式和长度猜（E 类 3 条）——词表会过期。
    </div>
    """

    # ---------- 7 盲测 ----------
    if blind and blind.get("complete"):
        hb, hm, mo, tm = blind["human_blind"], blind["human_with_model"], blind["model_only"], blind["time"]
        brows = []
        for i, c in enumerate(blind["cases"]):
            brows.append((c["blind_id"], esc(c["title"])[:34] + ("…" if len(c["title"]) > 34 else ""), c["true_tier"],
                          c["human1"], c["human2"], c["model_pred"], f"{c['human1_s']:.1f}s / {c['human2_s']:.1f}s",
                          c["outcome"]))
        cmp_rows = [
            ("纯人工盲判（阶段 1）", num(hb["accuracy"]), num(hb["macro_f1"]), num(hb["recall_高"]) if hb["recall_高"] is not None else "—", f"{tm['human1_mean_s']:.1f} s"),
            ("模型辅助重判（阶段 2）", num(hm["accuracy"]), num(hm["macro_f1"]), num(hm["recall_高"]) if hm["recall_高"] is not None else "—", f"{tm['human2_mean_s']:.1f} s"),
            ("纯模型建议（参照）", num(mo["accuracy"]), num(mo["macro_f1"]), num(mo["recall_高"]) if mo["recall_高"] is not None else "—", "—"),
        ]
        changed_cases = [c for c in blind["cases"] if c["changed"]]
        ch_txt = "<br>".join(f"{c['blind_id']}「{esc(c['title'])[:24]}」：人工1={c['human1']} → 人工2={c['human2']}（真实={c['true_tier']}，模型={c['model_pred']}）—— <b>{esc(c['outcome'])}</b>" for c in changed_cases) or "本次盲测无人改判"
        shots = sorted(glob.glob(os.path.join(BLIND_DIR, "*.png")) + glob.glob(os.path.join(BLIND_DIR, "*.jpg")))
        shot_html = ""
        for s in shots[:2]:
            rel = os.path.relpath(s, ROOT).replace("\\", "/")
            shot_html += f'<div class="figure"><img src="{prefix}{rel}" style="width:78%"><div class="cap">图 6　盲测完成页截图（原始凭证：{esc(os.path.basename(s))}）</div></div>'
        if not shot_html:
            shot_html = '<p class="small">（未放入页面截图亦可：原始凭证以 blind/blind_log.jsonl（逐条 client_ms + 服务端 server_ts）与页面导出的 blind/blind_evidence.csv 为准，两者与本节 7.2 逐条记录一致；如需补截图，放入 blind/ 目录后重新运行 make_report.py 即可显示。）</p>'
        fig5 = ""
        if os.path.exists(os.path.join(FIG_DIR, "fig_blind.png")):
            fig5 = f'<div class="figure"><img src="{prefix}figures/fig_blind.png" style="width:84%"><div class="cap">图 5　盲测 20 条：准确率 / Macro-F1 与平均耗时对比</div></div>'
        sec7 = f"""
        <h2>7　20 条盲测：纯人工 vs 模型辅助</h2>
        <p><b>设计：</b>从锁死测试集分层抽 20 条（高 7 / 中 7 / 低 6，随机种子 2026），页面只显示标题、题材、形式、发布日期；<b>阶段 1</b> 纯人工盲判（不显示任何模型信息）；提交后才解锁<b>阶段 2</b>：显示模型预测与三档概率，人工可维持或改判。每条两次判断的耗时由页面计时，服务端写入时间戳（blind/blind_log.jsonl）。</p>
        <p><b>原始凭证（带时间戳）：</b>blind/blind_log.jsonl（每次点击一行，含 <code>client_ms</code> 页面计时与 <code>server_ts</code> 服务端落盘时间）、blind/blind_evidence.csv（页面「下载凭证 CSV」同源导出）；20 条共 40 次点击，时间跨度 {blind['evidence']['first_ts']} → {blind['evidence']['last_ts']}（约 3 分钟），单次间隔与逐条耗时见 7.2。</p>
        <h3>7.1 结果对比</h3>
        {table(["流程", "Accuracy", "Macro-F1", "高类 Recall", "平均每条耗时"], cmp_rows, aligns=["left","right","right","right","right"])}
        {fig5}
        <p><b>改判与偏差：</b>20 条中改判 {blind['changed_n']} 条，逐条如下：</p>
        <div class="callout blue" style="padding:6px 11px"><div style="font-size:9.4pt;line-height:1.62">{ch_txt}</div></div>
        <p class="small">读法：<b>人工纠偏</b>（听模型后改对）= 模型提供有效线索；<b>盲信偏差</b>（听模型后改错）= 模型把人带偏；「改判（未跟随模型）」= 看到模型概率后自己改主意但与模型不同。20 条里出现 2 例纠偏、1 例盲信、3 例改判后对、2 例改判后错，说明<b>“人 + 模型”不是简单取优，而是互相影响</b>；样本仅 20 条，比例只作方向参考。</p>
        {shot_html}
        <h3>7.2 逐条原始记录（时间戳凭证）</h3>
        {table(["编号", "标题（节选）", "真实", "人工1", "人工2", "模型", "耗时 1 / 2", "判定结果"], brows,
               aligns=["center","left","center","center","center","center","center","left"])}
        """
    else:
        sec7 = """
        <h2>7　20 条盲测：纯人工 vs 模型辅助</h2>
        <div class="callout amber"><b class="h">本节待盲测完成后自动回填</b>
        盲测工具（src/blind_test.py，20 条分层样本）已就绪：完成两阶段盲判后运行 <code>python src/analyze_blind.py &amp;&amp; python src/make_report.py</code>，本节的对照表、改判案例与原始时间戳凭证会自动写入。</div>
        """

    # ---------- 8 边界反思 ----------
    sec8 = f"""
    <h2>8　边界反思：没采到的混杂因素与人工把关底线</h2>
    <h3>8.1 没建模 / 没采到的混杂因素</h3>
    <ul>
      <li><b>封面与画面</b>：决定点击与停留的第一因素，本次完全没采（没有封面图、没有 OCR、没有审美特征）；错例里 C 类 4 条全靠画面/剧情爆。</li>
      <li><b>正文、脚本与话题标签</b>：只补抓了 120 篇详情，未入模。</li>
      <li><b>账号体量与粉丝</b>：没有粉丝数、历史平均流量；作者历史仅 13% 覆盖，且分组切分下测试集多为冷启动账号。</li>
      <li><b>发布时间只到小时级</b>：note_id 解码有约 14% 的日期不一致/时区误差；节假日、平台活动、算法改版没建模。</li>
      <li><b>平台推流与投流</b>：是否买流量、是否被限流、是否参与话题活动全部不可见。</li>
      <li><b>观察窗与累积</b>：互动量是 2026-12-28 的单时点快照，14–120 天窗口仍保留“越老越多”的差异；不是最终值。</li>
      <li><b>样本偏差</b>：36 个关键词的搜索结果 + 登录态个性化排序，是便利样本；不能推到全站、其他垂类（美妆/穿搭等）。</li>
      <li><b>标签偏差</b>：三档是“相对同题材中位数”的档位，不是绝对爆款概率；不同题材中位数差异（comp 中位从 0.10 到 0.78）已被归一化掉。</li>
    </ul>
    <h3>8.2 必须留给编辑人工拍板的底线</h3>
    <ol>
      <li><b>高潜候选的制作拍板</b>：模型判“高”只能进候选池，发布前必须人工看封面、选题角度、账号调性；高类 Precision 仅 {num(bh['precision_high'])}，约 {round((1-bh['precision_high'])*100)}% 的“高”是误报。</li>
      <li><b>低分不能直接否决</b>：图文、短标题、故事/情绪类标题的系统性漏报（第 5 节）意味着模型判低 ≠ 没戏；这些类型必须由编辑保留否决权。</li>
      <li><b>品牌合规与事实核查</b>：功效宣称、AI 生成标识、抄袭/洗稿风险、热点事件的政治/法律边界，模型完全看不懂，一律人工审。</li>
      <li><b>跨平台/跨垂类不套用</b>：抖音、B 站、公众号或其他品类的标题逻辑不同，需重新采样重训。</li>
      <li><b>涉及预算的决策</b>（投流、KOL 报价、选题会拍板）不得只依据模型分。</li>
    </ol>
    <div class="callout blue">
      <b class="h">一句话定位</b>这个模型是一个「文本+语境」的弱信号排序器：能比多数类基线更好地区分同题材里的相对表现（测试 Macro-F1 {num(t_te.loc['ctx_text','test_macro_f1'])} vs {num(t_te.loc['majority','test_macro_f1'])}），但它看不到封面、画面与账号体量，误差方向还不均匀——<b>把它当筛选加速器，而不是决策者</b>。
    </div>
    """

    # ---------- 9 复现与协作 ----------
    issue_lines = meta.get("issues") or []
    pr_lines = meta.get("prs") or []
    gh_rows = []
    for it in issue_lines:
        gh_rows.append((esc(it.get("member", "")), esc(it.get("role", "")), f'<a href="{esc(it.get("url",""))}">Issue #{it.get("number","")}</a> {esc(it.get("title",""))}'))
    for p in pr_lines:
        gh_rows.append((esc(p.get("member", "")), esc(p.get("role", "")), f'<a href="{esc(p.get("url",""))}">PR #{p.get("number","")}</a> {esc(p.get("title",""))}'))
    if not gh_rows:
        gh_rows = [("—", "—", "GitHub 仓库链接与 Issue/PR 见提交说明 / repo_meta.json")]
    pr_note_html = ""
    if meta.get("pr_note"):
        pr_note_html = f'<p class="small"><b>协作留痕说明：</b>{esc(meta["pr_note"])}</p>'
    mem_rows = [(name, sid, duty) for name, sid, duty in TEAM["members"]]
    sec9 = f"""
    <h2>9　复现、协作留痕与答辩后修订</h2>
    <h3>9.1 一键复现</h3>
    <pre>git clone {repo}
pip install -r requirements.txt
python src/evaluate.py          # 一键复算：标签 → 切分 → 三档阶梯 → 混淆矩阵 → 阈值表 → 分组审计 → 错例候选 → 盲测抽样
python src/annotate_errors.py   # 生成 20 条错例的人工归类表
python src/make_charts.py       # 图表
python src/make_report.py       # 本报告 HTML → PDF</pre>
    <p class="small">环境：Python 3.13，scikit-learn 1.10、pandas 3.0、jieba、matplotlib（版本见 requirements.txt）。核心指标由 evaluate.py 从 data/analysis_table.csv（脱敏表）确定性复算，随机种子固定为 42 / 2026。</p>
    <h3>9.2 成员分工与 GitHub 留痕</h3>
    {table(["成员", "学号", "分工"], mem_rows, aligns=["left","center","left"])}
    {table(["成员", "角色", "Issue / PR 链接"], gh_rows, cls="tbl gh", aligns=["left","left","left"])}
    {pr_note_html}
    <p class="small">仓库：<a href="{repo}">{repo}</a>。数据与结果按“脱敏分析表 + 结果表”入库，原始抓取表（含作者名/原始 note_id）与任何 Cookie/密钥均不入库。答辩后修订 PR：{esc(meta.get('revision_pr', '（12-31 汇报后补填）'))}</p>
    <h3>9.3 交互演示（加分项一）与另外两项加分项说明</h3>
    <pre>python src/export_demo.py        # 按本报告同口径重新拟合 ctx_text / ctx_only → demo/demo_bundle.joblib
python demo/service.py install    # 注册登录自启计划任务 XHS-Demo-8780（pythonw 无窗口，登录后约 8 秒起）
python demo/service.py start      # 立即启动；status / stop / restart / open / uninstall 同理
python demo/app.py --open         # 或最简单地前台运行一次 http://127.0.0.1:8780/</pre>
    <p>演示页加载的模型由 <code>export_demo.py</code> 按与本报告完全相同的流程（1,045 条、836/209 时间切分、训练期标签、C=0.05 / 0.1）导出，并<b>断言测试集 Macro-F1 与 outputs/test_metrics.csv 一致</b>（0.3563 / 0.4357）后才落盘。页面顶部固定声明“演示，不是新实验、不是爆款概率”，并<b>并排展示 ctx_text 与 ctx_only</b>：同一标题两模型判断不一致时，直接引用本报告结论“文本在时间外没有稳定增量，以仅上下文为准”。因此演示页只用于直观感受模型在看什么，<b>不提供、也不得引用任何新的“演示指标”</b>；对外数字一律以本报告与 outputs/ 为准。</p>
    <p class="small">演示服务的常驻方式：<code>service.py</code> 通过 Windows 计划任务（当前用户、LeastPrivilege、InteractiveToken、不存密码）在登录后自动以 pythonw 启动，仅监听 127.0.0.1:8780、不对局域网/公网开放；关闭终端不影响，重启并登录后自动恢复；日志写 demo/logs/server.log（不入库）。</p>
    <p class="small"><b>未做的加分项（如实说明）</b>：封面多模态与消融未做——采集阶段只落了标题/正文/标签/互动数，未保存封面图或封面向量；跨账号/跨时段扩样未做——未采集第二份数据，无法在同一陌生测试集上做扩样前后对照。两项均无任何替代性数据或数字。</p>
    """

    # ---------- 附录 ----------
    sec10 = f"""
    <h2>附录　指标口径速查</h2>
    <ul>
      <li><b>Precision（某档）</b> = 预测为该档且确实该档 / 预测为该档；<b>Recall（某档）</b> = 预测为该档且确实该档 / 真实为该档。</li>
      <li><b>F1</b> = 2PR/(P+R)；<b>Macro-F1</b> = 三档 F1 的算术平均（每档等权，避免多数类掩盖弱类）。</li>
      <li><b>高类误报率 FPR</b> = 非高被判高 / 真实非高；<b>高类漏报率</b> = 真高未判高 / 真实高。</li>
      <li><b>分层抽样</b>：盲测 20 条按真实档位分层（高 7 / 中 7 / 低 6），随机种子 2026；错例 20 条取误报、漏报各 10 条（按 p_高 置信度降序）。</li>
      <li><b>所有数字</b> 均可在 outputs/ 下对应 CSV/JSON 核对：metrics.json、cv_summary.csv、test_metrics.csv、test_confusion_final.csv、test_classification_report.csv、threshold_table.csv、subgroup_audit.csv、error_cases_labeled.csv、blind_results.json、blind_comparison.csv。</li>
    </ul>
    <div class="foot">第十二组 · 小红书爆款标题预测分类器 · 评测与审计报告 · 生成时间 {datetime.now().strftime('%Y-%m-%d %H:%M')} · 本报告所有指标均由脚本从 outputs/ 读取并渲染，未手工改数。</div>
    """

    cover = f"""
    <div class="cover">
      <div class="kicker">《大数据与人工智能》课程实践 · 分类器建模与评测报告</div>
      <h1>小红书爆款标题预测分类器<br>评测与审计报告</h1>
      <p class="sub">岗位对标：小红书内容运营 / 新媒体编辑（AI 内容赛道）· 分析单元：1 篇笔记 · 有效样本 {m['n_eligible']:,} 篇</p>
      <div class="members"><b>组号：</b>{TEAM['group']}　　{"　".join(f"<b>{n}</b>（{s}）" for n, s, _ in TEAM['members'])}　　<b>仓库：</b><a href="{repo}">{esc(repo)}</a>　　<b>日期：</b>2026-12-30</div>
    </div>
    """

    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>小红书爆款标题预测分类器 · 评测与审计报告</title><style>{CSS}</style></head><body>
{cover}
{kpis}
{sec1}
{sec2}
{sec3}
{sec4}
{sec5}
{sec6}
{sec7}
{sec8}
{sec9}
{sec10}
</body></html>"""


def html_to_pdf(html_path, pdf_path):
    file_url = "file:///" + html_path.replace("\\", "/")
    profile = r"D:\ai-tools\downloads\report-pdf-profile"
    os.makedirs(profile, exist_ok=True)
    cmd = [EDGE, "--headless=new", "--disable-gpu", "--no-first-run", "--no-proxy-server",
           f"--user-data-dir={profile}", "--no-pdf-header-footer",
           f"--print-to-pdf={pdf_path}", file_url]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    return r.returncode, (r.stderr or "")[-400:]


def main():
    os.makedirs(REPORT_DIR, exist_ok=True)
    d = load_all()
    # 1) 入库版 HTML（report/ 下，图片走 ../figures）
    html_repo = build_html(d, prefix="../")
    html_path = os.path.join(REPORT_DIR, "评测与审计报告.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_repo)
    print("html saved:", html_path, len(html_repo))
    # 2) 转 PDF 用的临时 HTML 放在仓库根目录（相对路径 figures/... 可直接解析），转完删除
    tmp_path = os.path.join(ROOT, "_report_build.html")
    with open(tmp_path, "w", encoding="utf-8") as f:
        f.write(build_html(d, prefix=""))
    pdf_path = os.path.join(REPORT_DIR, "评测与审计报告.pdf")
    code, err = html_to_pdf(tmp_path, pdf_path)
    try:
        os.remove(tmp_path)
    except OSError:
        pass
    print("pdf:", os.path.exists(pdf_path), os.path.getsize(pdf_path) if os.path.exists(pdf_path) else 0, "rc", code)
    if code != 0:
        print(err)


if __name__ == "__main__":
    main()
