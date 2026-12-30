# -*- coding: utf-8 -*-
"""导出云端演示用的纯权重（cloud/model_weights.json），并断言与 sklearn 管线逐行一致。

运行：python src/export_cloud.py
来源：demo/demo_bundle.joblib（与报告同口径的两个模型）
"""
import json
import os
import sys

import joblib
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "cloud"))

from common import CTX_NUM_COLS, HAND_KEYS, LABELS, feature_names_of, make_model  # noqa: E402

CLOUD_DIR = os.path.join(ROOT, "cloud")


def dump_model(pipe, kws):
    pre = pipe.named_steps["pre"]
    clf = pipe.named_steps["clf"]
    names = feature_names_of(pipe)
    d = len(names)
    assert clf.coef_.shape == (3, d), (clf.coef_.shape, d)
    assert list(clf.classes_) == [0, 1, 2]

    ctx_scaler = pre.named_transformers_["ctx_num"]
    kw_n = sum(1 for n in names if n.startswith("kw::"))
    ohe = pre.named_transformers_["ctx_cat"]
    probe = pd.DataFrame({"kw": list(kws) + ["__UNSEEN__"]})
    M = ohe.transform(probe).toarray()
    assert M.shape[1] == kw_n, (M.shape, kw_n)
    kw_col = {str(k): int(np.argmax(row)) for k, row in zip(probe["kw"].tolist(), M)}
    # handle_unknown='ignore'：未知题材输出全 0，不对应任何列（-1 表示不置位）
    unseen = int(np.argmax(M[-1])) if M[-1].sum() > 0 else -1
    kw_col.pop("__UNSEEN__")

    m = {
        "coef": [[float(v) for v in row] for row in clf.coef_],
        "intercept": [float(v) for v in clf.intercept_],
        "ctx_mean": [float(v) for v in ctx_scaler.mean_],
        "ctx_scale": [float(v) for v in ctx_scaler.scale_],
        "kw_col": kw_col,
        "kw_unseen": unseen,
        "kw_n": kw_n,
    }
    names_expect = list(CTX_NUM_COLS) + ["kw"] * kw_n
    assert len(names) >= len(names_expect)
    # 校验块顺序：ctx_num | kw | hand | word
    for i, n in enumerate(names):
        if i < len(CTX_NUM_COLS):
            assert n == CTX_NUM_COLS[i], (i, n)
        elif i < len(CTX_NUM_COLS) + kw_n:
            assert n.startswith("kw::"), (i, n)
        elif n.startswith("hand::"):
            j = i - len(CTX_NUM_COLS) - kw_n
            assert n == "hand::" + HAND_KEYS[j], (i, n)
        else:
            break
    if "hand" in pre.named_transformers_:
        hs = pre.named_transformers_["hand"].named_steps["scale"]
        assert [float(v) for v in hs.mean_] == [float(v) for v in hs.mean_]
        m["hand_mean"] = [float(v) for v in hs.mean_]
        m["hand_scale"] = [float(v) for v in hs.scale_]
        vec = pre.named_transformers_["tfidf"].named_steps["vec"]
        vocab = {str(k): int(v) for k, v in vec.vocabulary_.items()}
        n_word = len(vocab)
        assert n_word == len(vec.idf_) and n_word == sum(1 for n in names if n.startswith("word::"))
        idf = [0.0] * n_word
        for term, idx in vocab.items():
            idf[idx] = float(vec.idf_[idx])
        m["tfidf"] = {"vocab": vocab, "idf": idf, "n_word": n_word}
    return m


def main():
    os.makedirs(CLOUD_DIR, exist_ok=True)
    b = joblib.load(os.path.join(ROOT, "demo", "demo_bundle.joblib"))
    kws = b["kws"]
    weights = {"labels": list(LABELS), "kws": kws, "report": b["report"], "meta": b["meta"],
               "max_title": 32, "models": {}}
    for key in ["ctx_text", "ctx_only"]:
        weights["models"][key] = dump_model(b["models"][key], kws)

    from engine import Engine  # noqa: E402
    tmp = os.path.join(CLOUD_DIR, "model_weights.json")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(weights, f, ensure_ascii=False, separators=(",", ":"))
    eng = Engine(tmp)

    # 逐行校验：直接用两个 sklearn 管线 vs 纯 Python 引擎，覆盖全部 1,045 条合格样本
    tab = pd.read_csv(os.path.join(ROOT, "data", "analysis_table.csv"))
    df = tab[tab["in_window"] == 1].copy()
    df["hour_sin"] = np.sin(2 * np.pi * df["pub_hour"] / 24)
    df["hour_cos"] = np.cos(2 * np.pi * df["pub_hour"] / 24)
    df["author_prior_med"] = df["author_prior_med"].fillna(0.5)
    max_diff = 0.0
    bad = 0
    for _, r in df.iterrows():
        title = str(r["title"])[:32]
        kw = str(r["kw"])
        is_video, hour = int(r["is_video"]), int(r["pub_hour"])
        has_prior = int(r["author_has_prior"])
        pn = r["author_prior_n"]
        prior_n = int(pn) if (has_prior and pd.notna(pn) and int(pn) > 0) else (1 if has_prior else 0)
        # 与 demo/app.py 的输入约定一致：prior_n 截到 1..13，prior_med 固定用默认 0.5
        pn_eff = max(1, min(prior_n, 13)) if has_prior else 0
        is_weekend = 1 if pd.Timestamp(r["pub_local"]).weekday() >= 5 else 0
        row = {
            "title": title, "kw": kw if kw in kws else "__UNSEEN__",
            "is_video": float(is_video),
            "hour_sin": float(np.sin(2 * np.pi * hour / 24)),
            "hour_cos": float(np.cos(2 * np.pi * hour / 24)),
            "is_weekend": float(is_weekend),
            "author_has_prior": float(has_prior),
            "author_prior_n_log": float(np.log1p(pn_eff)) if has_prior else 0.0,
            "author_prior_med": float(b["meta"]["prior_med_default"]),
        }
        X = pd.DataFrame([row])[["title", "kw"] + CTX_NUM_COLS]
        got = eng.predict_one(r["title"], kw, is_video, hour, is_weekend, has_prior, prior_n)
        for key in ["ctx_text", "ctx_only"]:
            p = b["models"][key].predict_proba(X)[0]
            q = [got["preds"][key]["p"][L] for L in LABELS]
            max_diff = max(max_diff, max(abs(float(a) - float(c)) for a, c in zip(p, q)))
            if LABELS[int(np.argmax(p))] != got["preds"][key]["tier"]:
                bad += 1
    print("rows", len(df), "max prob diff", round(max_diff, 6), "tier mismatches", bad)
    assert max_diff < 2e-4, max_diff
    assert bad == 0, bad
    print("saved", tmp, round(os.path.getsize(tmp) / 1024, 1), "KB")


if __name__ == "__main__":
    main()
