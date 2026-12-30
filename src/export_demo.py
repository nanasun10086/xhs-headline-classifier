# -*- coding: utf-8 -*-
"""导出演示用模型包：与报告同口径（时间切分 + 训练期标签 + 同一 C），供 demo/app.py 使用。

运行：python src/export_demo.py
输出：demo/demo_bundle.joblib（含 ctx_text 与 ctx_only 两个模型 + 训练期元信息）
"""
import json
import os
import subprocess
import sys
import warnings

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

warnings.filterwarnings("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from common import CTX_NUM_COLS, DATA_DIR, OUT_DIR, build_labels, make_model  # noqa: E402

DEMO_DIR = os.path.join(ROOT, "demo")


def main():
    os.makedirs(DEMO_DIR, exist_ok=True)
    tab = pd.read_csv(os.path.join(DATA_DIR, "analysis_table.csv"))
    df = tab[tab["in_window"] == 1].copy()
    df["hour_sin"] = np.sin(2 * np.pi * df["pub_hour"] / 24)
    df["hour_cos"] = np.cos(2 * np.pi * df["pub_hour"] / 24)
    df["author_prior_med"] = df["author_prior_med"].fillna(0.5)
    df, lmeta = build_labels(df)
    df["y"] = df["tier_idx"].astype(int)
    train = df[df["split"] == "train"].reset_index(drop=True)
    test = df[df["split"] == "test"].reset_index(drop=True)
    feat = ["title", "kw"] + CTX_NUM_COLS

    tm = pd.read_csv(os.path.join(OUT_DIR, "test_metrics.csv")).set_index("model")
    models, report = {}, {}
    for key in ["ctx_text", "ctx_only"]:
        C = float(tm.loc[key, "best_C"])
        pipe = make_model(key, C=C)
        pipe.fit(train[feat], train["y"].values)
        proba = pipe.predict_proba(test[feat])
        f1 = f1_score(test["y"].values, proba.argmax(1), average="macro", labels=[0, 1, 2], zero_division=0)
        # 与 outputs/test_metrics.csv 对齐校验（防止导出与报告口径漂移）
        assert abs(f1 - float(tm.loc[key, "test_macro_f1"])) < 5e-4, (key, f1, tm.loc[key, "test_macro_f1"])
        models[key] = pipe
        report[key] = {
            "C": C,
            "test_macro_f1": float(tm.loc[key, "test_macro_f1"]),
            "ci_low": float(tm.loc[key, "ci_low"]),
            "ci_high": float(tm.loc[key, "ci_high"]),
            "test_acc": float(tm.loc[key, "test_acc"]),
            "high_precision": float(tm.loc[key, "high_precision"]),
            "high_recall": float(tm.loc[key, "high_recall"]),
        }
        print(key, "C=", C, "test macro-F1=", round(f1, 4), "OK")

    kws = sorted(train["kw"].astype(str).unique().tolist())
    bundle = {
        "models": models,
        "kws": kws,
        "report": report,
        "meta": {
            "train_n": int(len(train)),
            "test_n": int(len(test)),
            "train_start": str(train["pub_local"].min()),
            "train_end": str(train["pub_local"].max()),
            "test_start": str(test["pub_local"].min()),
            "test_end": str(test["pub_local"].max()),
            "cut": lmeta.get("cut_pub_date"),
            "tier_cut_low": lmeta.get("tier_cut_low"),
            "tier_cut_high": lmeta.get("tier_cut_high"),
            "prior_med_default": 0.5,
        },
    }
    out = os.path.join(DEMO_DIR, "demo_bundle.joblib")
    joblib.dump(bundle, out, compress=3)
    print("saved", out, round(os.path.getsize(out) / 1024, 1), "KB")

    # 生成一页静态的指标摘要，README/页面直接引用，避免手抄
    with open(os.path.join(DEMO_DIR, "demo_metrics.json"), "w", encoding="utf-8") as f:
        json.dump({"report": report, "meta": bundle["meta"], "n_kw": len(kws)}, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
