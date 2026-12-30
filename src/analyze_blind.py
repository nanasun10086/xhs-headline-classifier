# -*- coding: utf-8 -*-
"""汇总 20 条盲测结果：纯人工（阶段1） vs 模型辅助（阶段2） vs 纯模型建议。

输入：blind/blind_log.jsonl（盲测工具落盘的时间戳日志）、blind/blind_key.json、data/blind_samples.json
输出：outputs/blind_results.json、outputs/blind_comparison.csv

运行：python src/analyze_blind.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BLIND_DIR, DATA_DIR, LABELS, OUT_DIR  # noqa: E402

LOG_PATH = os.path.join(BLIND_DIR, "blind_log.jsonl")
KEY_PATH = os.path.join(BLIND_DIR, "blind_key.json")
SAMPLES_PATH = os.path.join(DATA_DIR, "blind_samples.json")
LABEL2IDX = {l: i for i, l in enumerate(LABELS)}


def _metrics(y_true, y_pred):
    yt = [LABEL2IDX[x] for x in y_true]
    yp = [LABEL2IDX[x] for x in y_pred]
    out = {
        "n": len(yt),
        "accuracy": round(float(accuracy_score(yt, yp)), 4),
        "macro_f1": round(float(f1_score(yt, yp, average="macro", labels=[0, 1, 2], zero_division=0)), 4),
    }
    for i, lab in enumerate(LABELS):
        tp = sum(1 for a, b in zip(yt, yp) if a == i and b == i)
        fn = sum(1 for a, b in zip(yt, yp) if a == i and b != i)
        fp = sum(1 for a, b in zip(yt, yp) if a != i and b == i)
        out[f"recall_{lab}"] = round(tp / (tp + fn), 4) if (tp + fn) else None
        out[f"precision_{lab}"] = round(tp / (tp + fp), 4) if (tp + fp) else None
    return out


def load_joined():
    """把日志、真值、模型建议拼成逐条表；不完整返回 (df, None)。"""
    key = json.load(open(KEY_PATH, encoding="utf-8"))
    samples = {s["blind_id"]: s for s in json.load(open(SAMPLES_PATH, encoding="utf-8"))}
    rows = {}
    if os.path.exists(LOG_PATH):
        for line in open(LOG_PATH, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            rows.setdefault(r["blind_id"], {})[int(r["stage"])] = r
    recs = []
    for bid in sorted(samples):
        st = rows.get(bid, {})
        k = key.get(bid, {})
        s = samples[bid]
        if 1 not in st or 2 not in st:
            return None, {"complete": False, "done": sum(1 for b in rows if 2 in rows[b]), "total": len(samples)}
        recs.append({
            "blind_id": bid,
            "title": s["title"], "kw": s["kw"], "is_video": s["is_video"],
            "true_tier": k["true_tier"], "model_pred": k["pred_tier"], "model_p_high": k["p_高"],
            "human1": st[1]["choice"], "human1_s": round(st[1]["client_ms"] / 1000, 2),
            "human1_ts": st[1].get("server_ts", ""),
            "human2": st[2]["choice"], "human2_s": round(st[2]["client_ms"] / 1000, 2),
            "human2_ts": st[2].get("server_ts", ""),
        })
    df = pd.DataFrame(recs)
    df["human1_ok"] = (df["human1"] == df["true_tier"]).astype(int)
    df["human2_ok"] = (df["human2"] == df["true_tier"]).astype(int)
    df["model_ok"] = (df["model_pred"] == df["true_tier"]).astype(int)
    df["changed"] = (df["human2"] != df["human1"]).astype(int)
    df["followed_model"] = (df["human2"] == df["model_pred"]).astype(int)
    return df, {"complete": True}


def classify_outcome(r):
    if not r["changed"]:
        if r["human1_ok"]:
            return "坚持原判且正确" if r["model_pred"] != r["true_tier"] else "维持与模型一致且正确"
        return "坚持原判但错误"
    # 改判了
    if r["followed_model"]:
        return "人工纠偏：听模型后改对" if r["human2_ok"] else "盲信偏差：听模型后改错"
    return "改判（未跟随模型）后正确" if r["human2_ok"] else "改判（未跟随模型）后错误"


def analyze():
    df, info = load_joined()
    if df is None:
        return {"complete": False, **info}
    df["outcome"] = df.apply(classify_outcome, axis=1)

    res = {
        "complete": True,
        "n": int(len(df)),
        "human_blind": _metrics(df["true_tier"], df["human1"]),
        "human_with_model": _metrics(df["true_tier"], df["human2"]),
        "model_only": _metrics(df["true_tier"], df["model_pred"]),
        "time": {
            "human1_mean_s": round(float(df["human1_s"].mean()), 2),
            "human1_median_s": round(float(df["human1_s"].median()), 2),
            "human1_total_s": round(float(df["human1_s"].sum()), 1),
            "human2_mean_s": round(float(df["human2_s"].mean()), 2),
            "human2_median_s": round(float(df["human2_s"].median()), 2),
            "human2_total_s": round(float(df["human2_s"].sum()), 1),
            "per_item_saved_s": round(float((df["human1_s"] - df["human2_s"]).mean()), 2),
        },
        "changed_n": int(df["changed"].sum()),
        "outcomes": df["outcome"].value_counts().to_dict(),
        "cases": df.to_dict("records"),
        "evidence": {
            "log_file": "blind/blind_log.jsonl",
            "csv_file": "blind/blind_evidence.csv",
            "first_ts": str(df["human1_ts"].min()),
            "last_ts": str(df["human2_ts"].max()),
        },
    }
    return res


def main():
    res = analyze()
    if not res.get("complete"):
        print(f"盲测尚未完成：已完成 {res.get('done')}/{res.get('total')} 条。"
              f"请先运行 python src/blind_test.py --open 完成 20 条。")
        return
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "blind_results.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    df = pd.DataFrame(res["cases"])
    cols = ["blind_id", "title", "kw", "is_video", "true_tier", "model_pred", "model_p_high",
            "human1", "human1_s", "human2", "human2_s", "human1_ok", "human2_ok", "model_ok",
            "changed", "followed_model", "outcome"]
    df[cols].to_csv(os.path.join(OUT_DIR, "blind_comparison.csv"), index=False, encoding="utf-8-sig")
    print("纯人工盲判 :", {k: res["human_blind"][k] for k in ("accuracy", "macro_f1", "recall_高", "precision_高")})
    print("模型辅助重判:", {k: res["human_with_model"][k] for k in ("accuracy", "macro_f1", "recall_高", "precision_高")})
    print("纯模型建议  :", {k: res["model_only"][k] for k in ("accuracy", "macro_f1", "recall_高", "precision_高")})
    print("用时(秒/条):", res["time"])
    print("改判条数:", res["changed_n"], "| 结果分布:", res["outcomes"])


if __name__ == "__main__":
    main()
