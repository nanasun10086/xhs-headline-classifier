# -*- coding: utf-8 -*-
"""对 outputs/error_cases_20.csv 的 20 条误报/漏报做人工归类（错因由小组成员逐条阅读标题与上下文后标注）。

运行：python src/annotate_errors.py
输出：outputs/error_cases_labeled.csv、outputs/error_case_summary.csv
"""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import OUT_DIR  # noqa: E402

CATS = {
    "A": "模板词失灵（标题像爆款，但同题材里并不突出）",
    "B": "检索关键词错配（内容跑题，被关键词带进样本）",
    "C": "文本信号太少（短标题/抽象词/故事化，靠画面或事件）",
    "D": "专业平实或工具堆叠，缺少可感知收益/情绪钩子",
    "E": "时效新词超出词表（新模型/新工具名训练期没见过）",
    "F": "图文形式被系统性低估（见分组审计）",
}

# case_id -> (类别, 错因说明)
ANNOT = {
    "E01": ("E", "Hermes Agent 是训练期没出现的新工具名，模型只能靠「如何制作…自己的」教程句式给分，实际只是中档"),
    "E02": ("A", "「小白+保姆级教程」模板词堆满被高估；同题材同类教程供给过剩，相对表现只到中档"),
    "E03": ("D", "「四层架构/普通人进阶自动化」偏专业抽象，读者感知不到具体收益，点赞仅 5"),
    "E04": ("B", "「无敏模拟器/情绪价值」与 AI 智能体无关，是关键词检索带入的跑题样本"),
    "E05": ("A", "「5个提示词+PPT」是高分模板，但同题材同款标题太多，相对倍率 1.08 仅中档"),
    "E06": ("E", "Seed Audio1.5 是新发布的音频模型，词表里没有；感叹号与评测句式把概率抬高"),
    "E07": ("D", "「用DSH智能体，调用即梦大模型」只是工具名堆叠，没说清对读者有什么用"),
    "E08": ("D", "「先搭逻辑再拆页」是平实经验分享，没有钩子；长标题+PPT 题材把分数托高了"),
    "E09": ("A", "「26岁/三个月/劝大家别太天真」踩中数字+人群+劝退模板，但内容没接住，倍率 0.29"),
    "E10": ("D", "「大模型读心电图」是窄众专业话题，问号句在训练集中偏负向，被长标题抵消后仍高估"),
    "E11": ("F", "标题有痛点+行动号召，是合格爆款句式；但图文形式在模型里被系统性压低（图文高类召回仅 21%）"),
    "E12": ("D", "「让ai生成我的字迹」靠话题新鲜度爆（倍率 5.0），标题本身朴素，没有模板词"),
    "E13": ("D", "「我建议所有人都拿300块钱创一次业」靠反常识口语句式爆（1.5 万赞），模型没学过这种句式"),
    "E14": ("E", "「GPT-6.3 Astra」「额度3倍」是新模型时效资讯，词表未覆盖，且图文被低估"),
    "E15": ("F", "「17条神级指令」含数字+指令，本应是高分信号，但图文形式+措辞不在高互动词表里，被判低"),
    "E16": ("C", "「28届AI产品简历」只有 8 个字，短标题信息太少被压到低档；实际倍率 3.21"),
    "E17": ("C", "「收藏级Ins女主壁纸」短、垂类、图文，模型看不到「壁纸/女主」在垂类里的号召力"),
    "E18": ("C", "「她穿的是我的码」是故事悬念式短标题，靠画面与剧情爆（3635 赞），文本几乎没有可学信号"),
    "E19": ("C", "「床世界」两个字的抽象标题（5 万赞），爆点全在画面/创意，标题模型无能为力"),
    "E20": ("F", "「大模型负责人怎么练成的」是人物成长+问句，问号负向+图文低估，被判中档"),
}


def main():
    cases = pd.read_csv(os.path.join(OUT_DIR, "error_cases_20.csv"))
    cases["错因类别"] = cases["case_id"].map(lambda c: ANNOT[c][0])
    cases["错因类别说明"] = cases["错因类别"].map(CATS)
    cases["错因说明"] = cases["case_id"].map(lambda c: ANNOT[c][1])
    cases.to_csv(os.path.join(OUT_DIR, "error_cases_labeled.csv"), index=False, encoding="utf-8-sig")
    summ = (cases.groupby(["错因类别", "错因类别说明"]).size().reset_index(name="条数")
            .sort_values("条数", ascending=False))
    summ.to_csv(os.path.join(OUT_DIR, "error_case_summary.csv"), index=False, encoding="utf-8-sig")
    print(summ.to_string(index=False))


if __name__ == "__main__":
    main()
