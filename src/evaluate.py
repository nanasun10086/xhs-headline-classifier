# -*- coding: utf-8 -*-
"""一键复现：读取脱敏分析表 -> 打标签 -> 时间切分 -> 三档阶梯对照 -> 分组审计 -> 盲测样本。

用法（仓库根目录）：
    python src/evaluate.py

输出（outputs/）：
    metrics.json                 核心指标汇总（报告与卡片引用）
    cv_summary.csv               训练集 5 折分组交叉验证（均值±标准差）
    test_metrics.csv             锁死测试集上各模型的 Accuracy / Macro-F1 / 高类 P-R
    test_confusion_final.csv     最终模型混淆矩阵（条数）
    test_classification_report.csv
    threshold_table.csv          OOF 上「高召回」阈值取舍表 + 测试集应用结果
    subgroup_audit.csv           分组误差审计（测试集 + 训练 OOF）
    error_cases_20.csv           20 条典型误报/漏报候选（含概率，供人工归类）
    test_predictions.csv         测试集逐条预测（脱敏）
    feature_importance.csv       最终模型特征系数
    label_stats.csv              各关键词题材的参照中位数与样本量
"""
import json
import os
import sys
import warnings

import numpy as np
import pandas as pd
from sklearn.metrics import (accuracy_score, classification_report, confusion_matrix,
                             f1_score, precision_recall_fscore_support)
from sklearn.model_selection import StratifiedGroupKFold, cross_validate, cross_val_predict

warnings.filterwarnings("ignore")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (BLIND_DIR, CTX_NUM_COLS, DATA_DIR, FIG_DIR, LABELS, OUT_DIR,  # noqa: E402
                    build_labels, feature_names_of, make_model)

MODELS = [
    ("majority", "最笨基线：多数类"),
    ("len_only", "简单规则参考：仅标题长度"),
    ("ctx_only", "仅上下文（题材/形式/时段/账号历史）"),
    ("text_only", "仅文本（标题手工特征 + TF-IDF）"),
    ("ctx_text", "上下文 + 文本（最终方案）"),
]
FINAL = "ctx_text"
RNG_SEED = 42
C_GRID = [0.05, 0.1, 0.3, 0.5, 1.0]   # 只在训练集 CV 上选 C；测试集不参与任何选择


def bootstrap_ci(y_true, y_pred, n_boot=1000, seed=RNG_SEED):
    rng = np.random.default_rng(seed)
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    n = len(y_true)
    f1s, accs = [], []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        f1s.append(f1_score(y_true[idx], y_pred[idx], average="macro", labels=[0, 1, 2], zero_division=0))
        accs.append(accuracy_score(y_true[idx], y_pred[idx]))
    return {
        "macro_f1_ci95": [round(float(np.percentile(f1s, 2.5)), 4), round(float(np.percentile(f1s, 97.5)), 4)],
        "accuracy_ci95": [round(float(np.percentile(accs, 2.5)), 4), round(float(np.percentile(accs, 97.5)), 4)],
    }


def binary_high_stats(y_true_idx, pred_idx, proba):
    """以「高」为正类：召回/精确/漏报率/误报率 + 成本效用（漏报 3、误报 1）。"""
    yh = np.asarray(y_true_idx) == 2
    ph = np.asarray(pred_idx) == 2
    tp = int((yh & ph).sum())
    fn = int((yh & ~ph).sum())
    fp = int((~yh & ph).sum())
    tn = int((~yh & ~ph).sum())
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    utility = 3 * tp - 3 * fn - 1 * fp
    return {
        "tp": tp, "fn": fn, "fp": fp, "tn": tn,
        "recall_high": round(recall, 4), "precision_high": round(precision, 4),
        "miss_rate_high": round(1 - recall, 4), "fpr_high": round(fpr, 4),
        "utility": int(utility),
    }


def per_class_report(y_true_idx, pred_idx):
    p, r, f, s = precision_recall_fscore_support(
        y_true_idx, pred_idx, labels=[0, 1, 2], zero_division=0)
    out = {}
    for i, lab in enumerate(LABELS):
        out[lab] = {"precision": round(float(p[i]), 4), "recall": round(float(r[i]), 4),
                    "f1": round(float(f[i]), 4), "support": int(s[i])}
    return out


def sub_metrics(y_true, pred):
    y_true = np.asarray(y_true); pred = np.asarray(pred)
    yh = y_true == 2; ph = pred == 2
    tp = int((yh & ph).sum()); fn = int((yh & ~ph).sum())
    fp = int((~yh & ph).sum()); tn = int((~yh & ~ph).sum())
    return {
        "n": int(len(y_true)),
        "true_high": int(yh.sum()),
        "recall_high": round(tp / (tp + fn), 4) if (tp + fn) else None,
        "miss_rate_high": round(1 - tp / (tp + fn), 4) if (tp + fn) else None,
        "fpr_high": round(fp / (fp + tn), 4) if (fp + tn) else None,
        "accuracy": round(float(accuracy_score(y_true, pred)), 4),
        "macro_f1": round(float(f1_score(y_true, pred, average="macro", labels=[0, 1, 2], zero_division=0)), 4),
    }


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(FIG_DIR, exist_ok=True)
    os.makedirs(BLIND_DIR, exist_ok=True)

    tab = pd.read_csv(os.path.join(DATA_DIR, "analysis_table.csv"))
    df = tab[tab["in_window"] == 1].copy()
    print("in-window rows:", len(df))

    # 发布时间特征（本地时区）
    df["hour_sin"] = np.sin(2 * np.pi * df["pub_hour"] / 24)
    df["hour_cos"] = np.cos(2 * np.pi * df["pub_hour"] / 24)
    df["author_prior_med"] = df["author_prior_med"].fillna(0.5)

    df, lmeta = build_labels(df)
    df["y"] = df["tier_idx"].astype(int)
    print("label meta:", json.dumps(lmeta, ensure_ascii=False))
    print(df.groupby(["split", "tier"]).size().unstack().to_string())

    train = df[df["split"] == "train"].reset_index(drop=True)
    test = df[df["split"] == "test"].reset_index(drop=True)
    feature_cols = ["title", "kw"] + CTX_NUM_COLS
    Xtr, ytr, gtr = train[feature_cols], train["y"].values, train["author_hash"].values
    Xte, yte = test[feature_cols], test["y"].values

    cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=RNG_SEED)
    cv_rows, test_rows, test_models = [], [], {}
    oof_proba, oof_pred = {}, {}
    grid_rows = []

    for key, desc in MODELS:
        # 1) 超参选择：只在训练集 5 折分组 CV 上比较 C（测试集全程锁定）
        if key == "majority":
            best_C, best_res = None, None
            pipe = make_model(key)
            best_res = cross_validate(pipe, Xtr, ytr, cv=cv, groups=gtr,
                                      scoring={"acc": "accuracy", "f1": "f1_macro"}, n_jobs=-1)
            grid_rows.append({"model": key, "C": None,
                              "cv_f1_mean": round(float(best_res["test_f1"].mean()), 4),
                              "cv_f1_std": round(float(best_res["test_f1"].std()), 4)})
        else:
            best_C, best_res, best_f1 = None, None, -1.0
            for C in C_GRID:
                res = cross_validate(make_model(key, C=C), Xtr, ytr, cv=cv, groups=gtr,
                                     scoring={"acc": "accuracy", "f1": "f1_macro"}, n_jobs=-1)
                m = float(res["test_f1"].mean())
                grid_rows.append({"model": key, "C": C, "cv_f1_mean": round(m, 4),
                                  "cv_f1_std": round(float(res["test_f1"].std()), 4)})
                if m > best_f1:
                    best_C, best_res, best_f1 = C, res, m
            pipe = make_model(key, C=best_C)
        cv_rows.append({
            "model": key, "desc": desc, "best_C": best_C,
            "cv_acc_mean": round(float(best_res["test_acc"].mean()), 4),
            "cv_acc_std": round(float(best_res["test_acc"].std()), 4),
            "cv_f1_mean": round(float(best_res["test_f1"].mean()), 4),
            "cv_f1_std": round(float(best_res["test_f1"].std()), 4),
        })
        # 2) OOF 概率（用于阈值取舍与 OOF 分组审计）
        try:
            op = cross_val_predict(make_model(key, C=best_C) if best_C else make_model(key),
                                   Xtr, ytr, cv=cv, groups=gtr, method="predict_proba", n_jobs=-1)
        except Exception:
            op = None
        if op is not None:
            oof_proba[key] = op
            oof_pred[key] = op.argmax(1)

        # 3) 全量训练集拟合 -> 锁死测试集
        pipe.fit(Xtr, ytr)
        if key == "majority":
            pred = pipe.predict(Xte)
            proba = np.zeros((len(Xte), 3))
            proba[:, int(pd.Series(ytr).mode()[0])] = 1.0
        else:
            proba = pipe.predict_proba(Xte)
            pred = proba.argmax(1)
        test_models[key] = (pipe, proba, pred)
        acc = float(accuracy_score(yte, pred))
        f1 = float(f1_score(yte, pred, average="macro", labels=[0, 1, 2], zero_division=0))
        ci_m = bootstrap_ci(yte, pred)
        pc = per_class_report(yte, pred)
        bh = binary_high_stats(yte, pred, proba)
        test_rows.append({
            "model": key, "desc": desc, "best_C": best_C,
            "test_acc": round(acc, 4), "test_macro_f1": round(f1, 4),
            "ci_low": ci_m["macro_f1_ci95"][0], "ci_high": ci_m["macro_f1_ci95"][1],
            "high_precision": bh["precision_high"], "high_recall": bh["recall_high"],
            "high_f1": round(2 * bh["precision_high"] * bh["recall_high"] /
                             max(bh["precision_high"] + bh["recall_high"], 1e-9), 4),
            "miss_rate_high": bh["miss_rate_high"], "fpr_high": bh["fpr_high"],
            **{f"p_{k}": v["precision"] for k, v in pc.items()},
            **{f"r_{k}": v["recall"] for k, v in pc.items()},
        })
        print(f"[{key}] C={best_C} CV acc={cv_rows[-1]['cv_acc_mean']:.3f}±{cv_rows[-1]['cv_acc_std']:.3f} "
              f"F1={cv_rows[-1]['cv_f1_mean']:.3f}±{cv_rows[-1]['cv_f1_std']:.3f} | "
              f"TEST acc={acc:.3f} macroF1={f1:.3f}")

    cv_df = pd.DataFrame(cv_rows)
    test_df = pd.DataFrame(test_rows)
    cv_df.to_csv(os.path.join(OUT_DIR, "cv_summary.csv"), index=False, encoding="utf-8-sig")
    test_df.to_csv(os.path.join(OUT_DIR, "test_metrics.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(grid_rows).to_csv(os.path.join(OUT_DIR, "cv_grid.csv"), index=False, encoding="utf-8-sig")

    # ---------- 最终模型的详细结果 ----------
    pipe_f, proba_f, pred_f = test_models[FINAL]
    labels_idx = [0, 1, 2]
    cm = confusion_matrix(yte, pred_f, labels=labels_idx)
    cm_df = pd.DataFrame(cm, index=[f"真-{l}" for l in LABELS], columns=[f"预测-{l}" for l in LABELS])
    cm_df["合计"] = cm_df.sum(axis=1)
    cm_df.to_csv(os.path.join(OUT_DIR, "test_confusion_final.csv"), encoding="utf-8-sig")

    cr = classification_report(yte, pred_f, labels=labels_idx, target_names=LABELS,
                               output_dict=True, zero_division=0)
    cr_df = pd.DataFrame(cr).T
    cr_df.to_csv(os.path.join(OUT_DIR, "test_classification_report.csv"), encoding="utf-8-sig")

    ci = bootstrap_ci(yte, pred_f)
    bh_final = binary_high_stats(yte, pred_f, proba_f)

    # ---------- 阈值取舍：在训练 OOF 上选，在测试集上验 ----------
    oof_f = oof_proba[FINAL]
    p_high_oof = oof_f[:, 2]
    thr_rows = []
    for t in [0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60]:
        pred_t = np.where(p_high_oof >= t, 2, np.argmax(oof_f[:, :2], axis=1))
        bh = binary_high_stats(ytr, pred_t, oof_f)
        thr_rows.append({"threshold": t, "split": "train_oof",
                         "macro_f1": round(float(f1_score(ytr, pred_t, average="macro", labels=labels_idx, zero_division=0)), 4),
                         "accuracy": round(float(accuracy_score(ytr, pred_t)), 4),
                         "high_recall": bh["recall_high"], "high_precision": bh["precision_high"],
                         "fpr_high": bh["fpr_high"], "miss_rate_high": bh["miss_rate_high"],
                         "utility": bh["utility"]})
    thr_df = pd.DataFrame(thr_rows)
    # 阈值的默认工作点：OOF 上 Macro-F1 最高的阈值（utility 列按 漏报:误报=3:1 的代价假设给出，供讨论取舍）
    best = thr_df.sort_values(["macro_f1", "threshold"], ascending=[False, False]).iloc[0]
    t_star = float(best["threshold"])
    # 默认 argmax 作为对照
    bh_oof_default = binary_high_stats(ytr, oof_f.argmax(1), oof_f)
    thr_df = pd.concat([thr_df, pd.DataFrame([{
        "threshold": 0.0, "split": "train_oof_argmax", "macro_f1": round(float(f1_score(ytr, oof_f.argmax(1), average="macro", labels=labels_idx, zero_division=0)), 4),
        "accuracy": round(float(accuracy_score(ytr, oof_f.argmax(1))), 4),
        "high_recall": bh_oof_default["recall_high"], "high_precision": bh_oof_default["precision_high"],
        "fpr_high": bh_oof_default["fpr_high"], "miss_rate_high": bh_oof_default["miss_rate_high"],
        "utility": bh_oof_default["utility"]}])], ignore_index=True)

    # 测试集：argmax vs 阈值 t*
    pred_t_star = np.where(proba_f[:, 2] >= t_star, 2, np.argmax(proba_f[:, :2], axis=1))
    bh_star = binary_high_stats(yte, pred_t_star, proba_f)
    bh_argmax = binary_high_stats(yte, pred_f, proba_f)
    thr_df = pd.concat([thr_df, pd.DataFrame([
        {"threshold": 0.0, "split": "test_argmax",
         "macro_f1": round(float(f1_score(yte, pred_f, average="macro", labels=labels_idx, zero_division=0)), 4),
         "accuracy": round(float(accuracy_score(yte, pred_f)), 4),
         "high_recall": bh_argmax["recall_high"], "high_precision": bh_argmax["precision_high"],
         "fpr_high": bh_argmax["fpr_high"], "miss_rate_high": bh_argmax["miss_rate_high"],
         "utility": bh_argmax["utility"]},
        {"threshold": t_star, "split": "test_tuned",
         "macro_f1": round(float(f1_score(yte, pred_t_star, average="macro", labels=labels_idx, zero_division=0)), 4),
         "accuracy": round(float(accuracy_score(yte, pred_t_star)), 4),
         "high_recall": bh_star["recall_high"], "high_precision": bh_star["precision_high"],
         "fpr_high": bh_star["fpr_high"], "miss_rate_high": bh_star["miss_rate_high"],
         "utility": bh_star["utility"]},
    ])], ignore_index=True)
    thr_df.to_csv(os.path.join(OUT_DIR, "threshold_table.csv"), index=False, encoding="utf-8-sig")
    print("threshold t* on OOF:", t_star, "| test high recall/precision:",
          bh_star["recall_high"], bh_star["precision_high"])

    # ---------- 逐条预测 ----------
    test_pred_df = test[["note_hash", "title", "kw", "is_video", "pub_local", "age_days",
                         "like", "collect", "comment", "comp", "ref_comp", "multiplier",
                         "author_has_prior", "tier"]].copy()
    test_pred_df["p_低"] = proba_f[:, 0].round(4)
    test_pred_df["p_中"] = proba_f[:, 1].round(4)
    test_pred_df["p_高"] = proba_f[:, 2].round(4)
    test_pred_df["pred"] = [LABELS[i] for i in pred_f]
    test_pred_df["pred_tuned"] = [LABELS[i] for i in pred_t_star]
    test_pred_df["correct"] = (pred_f == yte).astype(int)
    test_pred_df.to_csv(os.path.join(OUT_DIR, "test_predictions.csv"), index=False, encoding="utf-8-sig")

    # ---------- 分组误差审计 ----------
    kw_train_count = Xtr["kw"].value_counts()
    med_kw = float(kw_train_count.median())
    test["kw_pop"] = np.where(test["kw"].map(kw_train_count).fillna(0) >= med_kw, "头部题材", "长尾题材")
    train["kw_pop"] = np.where(train["kw"].map(kw_train_count).fillna(0) >= med_kw, "头部题材", "长尾题材")
    test["len_bin"] = pd.cut(test["title"].str.len(), [0, 12, 20, 99], labels=["短(≤12字)", "中(13-20字)", "长(>20字)"])
    train["len_bin"] = pd.cut(train["title"].str.len(), [0, 12, 20, 99], labels=["短(≤12字)", "中(13-20字)", "长(>20字)"])
    test["video_lab"] = np.where(test["is_video"] == 1, "视频", "图文")
    train["video_lab"] = np.where(train["is_video"] == 1, "视频", "图文")
    test["prior_lab"] = np.where(test["author_has_prior"] == 1, "有此前作品", "无历史(新账号)")
    train["prior_lab"] = np.where(train["author_has_prior"] == 1, "有此前作品", "无历史(新账号)")

    audit_rows = []
    for dim, col in [("内容形式", "video_lab"), ("题材热度", "kw_pop"),
                     ("账号历史", "prior_lab"), ("标题长度", "len_bin")]:
        for g, idx in test.groupby(col, observed=True).groups.items():
            m = sub_metrics(yte[idx], pred_f[idx])
            audit_rows.append({"dim": dim, "group": str(g), "split": "test", **m})
        # 训练 OOF 对照（更大样本，用于判断是否小样本噪声）
        if FINAL in oof_pred:
            for g, idx in train.groupby(col, observed=True).groups.items():
                m = sub_metrics(ytr[idx], oof_pred[FINAL][idx])
                audit_rows.append({"dim": dim, "group": str(g), "split": "train_oof", **m})
    audit_df = pd.DataFrame(audit_rows)
    audit_df.to_csv(os.path.join(OUT_DIR, "subgroup_audit.csv"), index=False, encoding="utf-8-sig")
    print(audit_df[audit_df["split"] == "test"].to_string(index=False))

    # ---------- 20 条错例候选 ----------
    e = test_pred_df.copy()
    e["y"] = yte
    e["pred_idx"] = pred_f
    fp = e[(e["pred_idx"] == 2) & (e["y"] != 2)].sort_values("p_高", ascending=False).head(10)
    fn = e[(e["y"] == 2) & (e["pred_idx"] != 2)].sort_values("p_高", ascending=False).head(10)
    pick_fp = fp.copy(); pick_fp["error_type"] = "误报（判高，实际非高）"
    pick_fn = fn.copy(); pick_fn["error_type"] = "漏报（实际高，判非高）"
    cases = pd.concat([pick_fp, pick_fn], ignore_index=True)
    cases.insert(0, "case_id", [f"E{i+1:02d}" for i in range(len(cases))])
    cases_out = cases[["case_id", "error_type", "title", "kw", "is_video", "tier", "pred",
                       "p_低", "p_中", "p_高", "like", "collect", "comment", "multiplier", "note_hash"]]
    cases_out.to_csv(os.path.join(OUT_DIR, "error_cases_20.csv"), index=False, encoding="utf-8-sig")
    print("error candidates:", len(cases_out), "| FP avail:", len(fp), "FN avail:", len(fn))

    # ---------- 特征系数 ----------
    try:
        names = feature_names_of(pipe_f)
        coef = pipe_f.named_steps["clf"].coef_
        imp = pd.DataFrame({"feature": names, "coef_低": coef[0], "coef_中": coef[1],
                            "coef_高": coef[2], "高减低": coef[2] - coef[0]})
        imp["abs_高减低"] = imp["高减低"].abs()
        imp.sort_values("高减低", ascending=False).to_csv(
            os.path.join(OUT_DIR, "feature_importance.csv"), index=False, encoding="utf-8-sig")
    except Exception as ex:  # 特征名对不上时不阻塞
        print("feature importance skipped:", ex)

    # ---------- 题材参照表 ----------
    lab_stats = df.groupby("kw").agg(
        n=("note_hash", "size"), n_train=("split", lambda s: int((s == "train").sum())),
        median_comp_train=("ref_comp", "median"), median_multiplier=("multiplier", "median"),
    ).reset_index().sort_values("n", ascending=False)
    lab_stats.to_csv(os.path.join(OUT_DIR, "label_stats.csv"), index=False, encoding="utf-8-sig")

    # ---------- 盲测样本（20 条，分层抽自测试集） ----------
    rng = np.random.default_rng(2026)
    picks = []
    for lab, k in [("高", 7), ("中", 7), ("低", 6)]:
        pool = test_pred_df[test_pred_df["tier"] == lab]
        idx = rng.choice(pool.index.values, size=k, replace=False)
        picks.append(test_pred_df.loc[idx])
    blind = pd.concat(picks, ignore_index=True).sample(frac=1.0, random_state=2026).reset_index(drop=True)
    blind_ids = [f"B{i+1:02d}" for i in range(len(blind))]
    samples, key = [], {}
    for bid, (_, r) in zip(blind_ids, blind.iterrows()):
        samples.append({"blind_id": bid, "title": r["title"], "kw": r["kw"],
                        "is_video": int(r["is_video"]), "pub_date": r["pub_local"][:10]})
        key[bid] = {"true_tier": r["tier"], "pred_tier": r["pred"],
                    "p_高": float(r["p_高"]), "p_中": float(r["p_中"]), "p_低": float(r["p_低"])}
    with open(os.path.join(DATA_DIR, "blind_samples.json"), "w", encoding="utf-8") as f:
        json.dump(samples, f, ensure_ascii=False, indent=2)
    with open(os.path.join(BLIND_DIR, "blind_key.json"), "w", encoding="utf-8") as f:
        json.dump(key, f, ensure_ascii=False, indent=2)

    # ---------- metrics.json ----------
    final_test = test_df[test_df["model"] == FINAL].iloc[0].to_dict()
    metrics = {
        "n_raw": int(len(tab)),
        "n_eligible": int(len(df)),
        "label": {
            **lmeta,
            "rule": "comp=0.45*q_like+0.35*q_collect+0.20*q_comment（合格样本内百分位秩）；"
                    "multiplier=(comp+0.01)/(同题材训练期参照中位数+0.01)；"
                    "档位阈值=训练期 multiplier 的 1/3、2/3 分位",
            "split_counts": df.groupby(["split", "tier"]).size().unstack().fillna(0).astype(int).to_dict(),
            "tier_by_split": {s: df[df["split"] == s]["tier"].value_counts().to_dict() for s in ["train", "test"]},
            "multiplier_desc": df["multiplier"].describe().round(3).to_dict(),
        },
        "cv": cv_df.to_dict("records"),
        "test": test_df.to_dict("records"),
        "final": {
            "model": FINAL,
            "test_n": int(len(test)),
            "test_report": cr,
            "confusion_matrix": cm.tolist(),
            "binary_high": bh_final,
            "bootstrap_ci": ci,
            "threshold_tuned": t_star,
            "test_tuned": {"threshold": t_star, **bh_star,
                           "accuracy": round(float(accuracy_score(yte, pred_t_star)), 4),
                           "macro_f1": round(float(f1_score(yte, pred_t_star, average="macro", labels=labels_idx, zero_division=0)), 4)},
        },
    }
    with open(os.path.join(OUT_DIR, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2, default=float)
    print("saved metrics.json")


if __name__ == "__main__":
    main()
