# -*- coding: utf-8 -*-
"""生成报告与 PPT 用的图（figures/*.png）。需要先跑 evaluate.py。"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FIG_DIR, LABELS, OUT_DIR  # noqa: E402

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 160
plt.rcParams["savefig.bbox"] = "tight"

C_RED = "#e0384f"
C_BLUE = "#3457d5"
C_AMBER = "#e8900f"
C_GRAY = "#9aa3b5"
C_INK = "#1a1f2c"


def fig_ladder(m):
    cv = pd.DataFrame(m["cv"]).set_index("model")
    te = pd.DataFrame(m["test"]).set_index("model")
    order = ["majority", "len_only", "ctx_only", "text_only", "ctx_text"]
    names = ["多数类\n(最笨基线)", "仅标题长度\n(简单规则)", "仅上下文\n(题材+形式+时段+历史)",
             "仅文本\n(标题手工+TF-IDF)", "上下文+文本\n(最终方案)"]
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.2), sharey=True)
    y = np.arange(len(order))
    cv_m = cv.loc[order, "cv_f1_mean"].values
    cv_s = cv.loc[order, "cv_f1_std"].values
    te_m = te.loc[order, "test_macro_f1"].values
    te_lo = te_m - te.loc[order, "ci_low"].values
    te_hi = te.loc[order, "ci_high"].values - te_m
    cols = [C_GRAY, "#c8b28f", C_BLUE, C_AMBER, C_RED]
    axes[0].barh(y, cv_m, xerr=cv_s, color=cols, height=0.58, capsize=3)
    axes[0].set_title("训练集 5 折分组 CV 的 Macro-F1（均值 ± 标准差）", fontsize=11)
    axes[1].barh(y, te_m, xerr=[te_lo, te_hi], color=cols, height=0.58, capsize=3)
    axes[1].set_title("锁死测试集 Macro-F1（bootstrap 95% CI）", fontsize=11)
    for ax in axes:
        ax.set_xlim(0, 0.62)
        ax.axvline(1 / 3, color="#888", ls=":", lw=1)
        ax.grid(axis="x", color="#e6e8ef", lw=0.8)
        ax.set_axisbelow(True)
    for i, v in enumerate(cv_m):
        axes[0].text(v + cv_s[i] + 0.014, i, f"{v:.3f}", va="center", fontsize=9.5, color=C_INK)
    for i, v in enumerate(te_m):
        axes[1].text(v + te_hi[i] + 0.014, i, f"{v:.3f}", va="center", fontsize=9.5, color=C_INK)
    axes[0].set_yticks(y)
    axes[0].set_yticklabels(names, fontsize=9.5)
    axes[0].invert_yaxis()
    for ax in axes:
        ax.tick_params(axis="x", labelsize=9)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig_ladder.png"))
    plt.close(fig)


def fig_confusion(m):
    cm = np.array(m["final"]["confusion_matrix"])
    fig, ax = plt.subplots(figsize=(4.9, 4.2))
    row_sum = cm.sum(1, keepdims=True)
    norm = cm / row_sum
    im = ax.imshow(norm, cmap="Reds", vmin=0, vmax=0.65)
    for i in range(3):
        for j in range(3):
            ax.text(j, i, f"{cm[i, j]}\n({norm[i, j] * 100:.0f}%)", ha="center", va="center",
                    fontsize=11.5, color="white" if norm[i, j] > 0.42 else C_INK)
    ax.set_xticks(range(3)); ax.set_xticklabels([f"预测-{l}" for l in LABELS], fontsize=10.5)
    ax.set_yticks(range(3)); ax.set_yticklabels([f"真-{l}" for l in LABELS], fontsize=10.5)
    ax.set_title("最终模型混淆矩阵（测试集 n=209，格内为条数与行占比）", fontsize=10.5)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04).ax.tick_params(labelsize=8)
    fig.savefig(os.path.join(FIG_DIR, "fig_confusion.png"))
    plt.close(fig)


def fig_threshold():
    t = pd.read_csv(os.path.join(OUT_DIR, "threshold_table.csv"))
    oof = t[t["split"] == "train_oof"].sort_values("threshold")
    fig, ax = plt.subplots(figsize=(7.6, 3.9))
    ax.plot(oof["threshold"], oof["high_recall"], marker="o", color=C_RED, label="高类召回率（1 - 漏报率）")
    ax.plot(oof["threshold"], oof["fpr_high"], marker="o", color=C_BLUE, label="高类误报率 FPR")
    ax.plot(oof["threshold"], oof["macro_f1"], marker="o", color=C_AMBER, label="Macro-F1（三档）")
    best = oof.sort_values("macro_f1", ascending=False).iloc[0]
    ax.axvline(best["threshold"], color="#555", ls="--", lw=1)
    ax.text(best["threshold"] + 0.006, 0.93, f"OOF 最优阈值 {best['threshold']:.2f}\nMacro-F1={best['macro_f1']:.3f}",
            fontsize=8.5, color="#333")
    ax.set_xlabel("判定为「高」的概率阈值（p_高 ≥ t）", fontsize=10)
    ax.set_ylim(0, 1.02)
    ax.grid(color="#e6e8ef")
    ax.legend(fontsize=8.5, frameon=False, loc="center right")
    ax.set_title("阈值取舍：阈值越低，漏报越少但误报越多（训练集 OOF，n=836）", fontsize=10.5)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.savefig(os.path.join(FIG_DIR, "fig_threshold.png"))
    plt.close(fig)


def fig_audit():
    a = pd.read_csv(os.path.join(OUT_DIR, "subgroup_audit.csv"))
    t = a[a["split"] == "test"].copy()
    t["label"] = t["dim"] + "：" + t["group"]
    fig, ax = plt.subplots(figsize=(9.2, 4.6))
    y = np.arange(len(t))
    h = 0.36
    ax.barh(y - h / 2, t["miss_rate_high"].fillna(0), height=h, color=C_RED, label="漏报率（真实高 → 判非高）")
    ax.barh(y + h / 2, t["fpr_high"].fillna(0), height=h, color=C_BLUE, label="误报率（非高 → 判高）")
    for i, r in enumerate(t.itertuples()):
        ax.text((r.miss_rate_high or 0) + 0.012, i - h / 2, f"{(r.miss_rate_high if r.miss_rate_high is not None else 0) * 100:.0f}%",
                va="center", fontsize=8, color=C_INK)
        ax.text((r.fpr_high or 0) + 0.012, i + h / 2, f"{(r.fpr_high if r.fpr_high is not None else 0) * 100:.0f}%",
                va="center", fontsize=8, color=C_INK)
    ax.set_yticks(y)
    ax.set_yticklabels([f"{lab}  (n={n})" for lab, n in zip(t["label"], t["n"])], fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(0, 1.05)
    ax.set_xlabel("比率（测试集，n=209；小样本组请看条数）", fontsize=9.5)
    ax.grid(axis="x", color="#e6e8ef")
    ax.legend(fontsize=8.5, frameon=False, loc="lower right")
    ax.set_title("分组误差审计：不同子群体的漏报率与误报率（「高」为正类）", fontsize=10.5)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.savefig(os.path.join(FIG_DIR, "fig_audit.png"))
    plt.close(fig)


def fig_blind(res):
    if not res or not res.get("complete"):
        return
    hb, hm, mo = res["human_blind"], res["human_with_model"], res["model_only"]
    fig, axes = plt.subplots(1, 2, figsize=(9.4, 3.6), gridspec_kw={"width_ratios": [1.35, 1]})
    labels = ["纯人工盲判\n(阶段1)", "模型辅助重判\n(阶段2)", "纯模型建议\n(参照)"]
    x = np.arange(3)
    acc = [hb["accuracy"], hm["accuracy"], mo["accuracy"]]
    f1 = [hb["macro_f1"], hm["macro_f1"], mo["macro_f1"]]
    axes[0].bar(x - 0.18, acc, width=0.34, color=C_GRAY, label="Accuracy")
    axes[0].bar(x + 0.18, f1, width=0.34, color=C_RED, label="Macro-F1")
    for i in range(3):
        axes[0].text(x[i] - 0.18, acc[i] + 0.015, f"{acc[i]:.2f}", ha="center", fontsize=8.5)
        axes[0].text(x[i] + 0.18, f1[i] + 0.015, f"{f1[i]:.2f}", ha="center", fontsize=8.5)
    axes[0].set_xticks(x); axes[0].set_xticklabels(labels, fontsize=8.5)
    axes[0].set_ylim(0, 1.0); axes[0].set_title("盲测 20 条：准确率与 Macro-F1", fontsize=10)
    axes[0].legend(fontsize=8, frameon=False, loc="upper right")
    axes[0].grid(axis="y", color="#e6e8ef"); axes[0].set_axisbelow(True)

    t = res["time"]
    vals = [t["human1_mean_s"], t["human2_mean_s"]]
    axes[1].bar([0, 1], vals, color=[C_GRAY, C_BLUE], width=0.5)
    for i, v in enumerate(vals):
        axes[1].text(i, v + max(vals) * 0.03, f"{v:.1f} s", ha="center", fontsize=9.5)
    axes[1].set_xticks([0, 1]); axes[1].set_xticklabels(["阶段1 纯人工", "阶段2 看模型后"], fontsize=9)
    axes[1].set_title("平均每条判断耗时", fontsize=10)
    axes[1].grid(axis="y", color="#e6e8ef"); axes[1].set_axisbelow(True)
    for ax in axes:
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig_blind.png"))
    plt.close(fig)


def main():
    os.makedirs(FIG_DIR, exist_ok=True)
    m = json.load(open(os.path.join(OUT_DIR, "metrics.json"), encoding="utf-8"))
    fig_ladder(m); fig_confusion(m); fig_threshold(); fig_audit()
    blind_path = os.path.join(OUT_DIR, "blind_results.json")
    if os.path.exists(blind_path):
        fig_blind(json.load(open(blind_path, encoding="utf-8")))
    print("figures saved to", FIG_DIR)


if __name__ == "__main__":
    main()
