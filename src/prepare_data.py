# -*- coding: utf-8 -*-
"""从本机原始抓取表生成「脱敏分析表」data/analysis_table.csv。

注意：原始表（含作者昵称、note_id、正文）只留在本机项目目录，不入库。
本脚本做的脱敏：
  - note_id -> note_hash（sha1 前 12 位），author -> author_hash（sha1 前 12 位）
  - 去掉 desc / tags / 原始 note_id / 作者名
  - 只保留标题文本（公开内容）与互动计数、发布时间（精确到小时）
运行：python src/prepare_data.py
"""
import hashlib
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (COLLECT_TS, DATA_DIR, RAW_DATASET, WINDOW_MAX_DAYS, WINDOW_MIN_DAYS)  # noqa: E402


def _hash(prefix: str, s: str) -> str:
    return hashlib.sha1((prefix + "|" + str(s)).encode("utf-8")).hexdigest()[:12]


def main():
    raw = pd.read_csv(RAW_DATASET)
    print("raw rows:", len(raw))

    # 1) 从 note_id 前 8 位 hex 解析发布时间（UTC，ObjectId 风格），转本地时区
    pub_utc = pd.to_datetime(raw["note_id"].astype(str).str[:8].map(lambda s: int(s, 16)), unit="s")
    raw["pub_local"] = pub_utc.dt.tz_localize("UTC").dt.tz_convert("Asia/Shanghai").dt.tz_localize(None)
    raw = raw.sort_values(["pub_local", "note_id"]).reset_index(drop=True)
    raw["age_days"] = ((COLLECT_TS - raw["pub_local"]).dt.total_seconds() / 86400).round(2)
    raw["in_window"] = (raw["age_days"] >= WINDOW_MIN_DAYS) & (raw["age_days"] <= WINDOW_MAX_DAYS)

    # 2) 与补抓的 120 篇详情日期做一次校验（只用于数据卡记录，不参与建模）
    detail_path = os.path.join(os.path.dirname(RAW_DATASET), "..", "headline_classifier", "data", "xhs_detail_120.jsonl")
    date_check = None
    if os.path.exists(detail_path):
        rows = [json.loads(l) for l in open(detail_path, encoding="utf-8") if l.strip()]
        dm = {r["note_id"]: str(r.get("date", "")) for r in rows}
        sub = raw[raw["note_id"].isin(dm)].copy()
        if len(sub):
            ds = sub["note_id"].map(dm)
            # 只取「非编辑于 + 给出具体月日」的详情日期做核对；相对时间（昨天/2天前）和编辑时间不参与
            abs_mask = ds.str.contains(r"\d{1,2}-\d{1,2}", regex=True) & ~ds.str.startswith("编辑于")
            exam = sub[abs_mask]
            md = ds[abs_mask].str.extract(r"(\d{1,2})-(\d{1,2})")[[0, 1]]
            mm = pd.to_numeric(md[0], errors="coerce")
            dd = pd.to_numeric(md[1], errors="coerce")
            same = (exam["pub_local"].dt.month.values == mm.values) & (exam["pub_local"].dt.day.values == dd.values)
            date_check = {
                "detail_rows": int(len(sub)),
                "checkable_abs_nonedit": int(abs_mask.sum()),
                "same_month_day": int(same.sum()),
                "ratio": round(float(same.mean()), 3) if abs_mask.sum() else None,
                "note": "其余为相对时间（昨天/N天前）、编辑于或空值，不参与核对；不一致多为跨零点/时区或平台显示口径",
            }

    # 3) 作者历史（此前作品）特征：只用严格早于当前的同作者笔记
    full = raw.copy()
    for c, w in [("like", 0.45), ("collect", 0.35), ("comment", 0.20)]:
        full["q_" + c] = full[c].rank(pct=True, method="average")
    full["raw_comp"] = 0.45 * full["q_like"] + 0.35 * full["q_collect"] + 0.20 * full["q_comment"]
    prior_n, prior_med = [], []
    for _, grp in full.groupby("author_id" if "author_id" in full.columns else "author", sort=False):
        vals = grp["raw_comp"].values
        for i in range(len(grp)):
            prev = vals[:i]
            prior_n.append(len(prev))
            prior_med.append(float(prior_pd_median(prev)) if len(prev) else None)
    full["author_prior_n"] = prior_n
    full["author_prior_med"] = prior_med
    full["author_has_prior"] = (full["author_prior_n"] > 0).astype(int)
    full["author_prior_n_log"] = np_log1p(full["author_prior_n"])

    out = pd.DataFrame({
        "note_hash": full["note_id"].map(lambda s: _hash("note", s)),
        "author_hash": full["author"].map(lambda s: _hash("author", s)),
        "title": full["title"].astype(str),
        "kw": full["kw"].astype(str),
        "is_video": full["is_video"].astype(int),
        "pub_local": full["pub_local"].dt.strftime("%Y-%m-%d %H:%M"),
        "pub_date": full["pub_local"].dt.strftime("%Y-%m-%d"),
        "pub_hour": full["pub_local"].dt.hour.astype(int),
        "is_weekend": full["pub_local"].dt.dayofweek.isin([5, 6]).astype(int),
        "age_days": full["age_days"].round(1),
        "like": full["like"].astype(int),
        "collect": full["collect"].astype(int),
        "comment": full["comment"].astype(int),
        "in_window": full["in_window"].astype(int),
        "author_prior_n": full["author_prior_n"].astype(int),
        "author_prior_n_log": full["author_prior_n_log"].round(4),
        "author_prior_med": full["author_prior_med"].round(4),
        "author_has_prior": full["author_has_prior"].astype(int),
    })
    os.makedirs(DATA_DIR, exist_ok=True)
    out_path = os.path.join(DATA_DIR, "analysis_table.csv")
    out.to_csv(out_path, index=False, encoding="utf-8-sig")

    elig = full[full["in_window"]]
    vc = full["author"].value_counts()
    summary = {
        "raw_rows": int(len(full)),
        "window_days": [WINDOW_MIN_DAYS, WINDOW_MAX_DAYS],
        "collect_ts": str(COLLECT_TS),
        "eligible_rows": int(len(elig)),
        "eligible_ratio": round(len(elig) / len(full), 3),
        "eligible_date_range": [str(elig["pub_local"].min()), str(elig["pub_local"].max())],
        "eligible_authors": int(elig["author"].nunique()),
        "eligible_kw": int(elig["kw"].nunique()),
        "eligible_video_ratio": round(float(elig["is_video"].mean()), 3),
        "authors_total": int(vc.size),
        "authors_multi_ge2": int((vc >= 2).sum()),
        "multi_author_share": round(float((vc >= 2).sum() / vc.size), 3),
        "eligible_with_prior_author": int((elig["author_has_prior"] == 1).sum()),
        "date_check_vs_detail": date_check,
        "removed_young_lt_min": int((full["age_days"] < WINDOW_MIN_DAYS).sum()),
        "removed_old_gt_max": int((full["age_days"] > WINDOW_MAX_DAYS).sum()),
    }
    with open(os.path.join(DATA_DIR, "prep_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("saved", out_path, len(out))


def prior_pd_median(vals):
    """小工具：三分位场景下的历史中位数（无 numpy 依赖的纯实现）。"""
    s = sorted(vals)
    n = len(s)
    if n % 2 == 1:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2.0


def np_log1p(x):
    import numpy as np
    return np.log1p(x)


if __name__ == "__main__":
    main()
