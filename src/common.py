# -*- coding: utf-8 -*-
"""公共定义：路径、标签构造、特征与模型。

本文件被 prepare_data.py / evaluate.py / blind_test.py / make_report.py 共享。
"""
import os
import re

import jieba
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
OUT_DIR = os.path.join(ROOT, "outputs")
FIG_DIR = os.path.join(ROOT, "figures")
BLIND_DIR = os.path.join(ROOT, "blind")
REPORT_DIR = os.path.join(ROOT, "report")

# 原始抓取表只存在本机项目目录，不进仓库（含作者名 / 原始 note_id）
RAW_DATASET = os.path.join(os.path.dirname(ROOT), "outputs", "dataset.csv")

# 采集完成时间（本地时间，2026-12-28 00:05 前后完成合并）
COLLECT_TS = pd.Timestamp("2026-12-28 00:30:00")
WINDOW_MIN_DAYS = 14   # 观察窗下限：剔除未满 14 天的新内容
WINDOW_MAX_DAYS = 120  # 观察窗上限：控制互动累积时长差异
TEST_FRAC = 0.20       # 按发布时间切分：最近 20% 为锁死测试集

LABELS = ["低", "中", "高"]
LABEL2IDX = {l: i for i, l in enumerate(LABELS)}

HAND_KEYS = [
    "n_chars", "n_digits", "starts_digit", "has_question", "n_exclam", "has_ellipsis",
    "has_colon", "has_bracket", "n_emoji", "has_you", "has_i", "has_imperative",
    "has_timeword", "has_pain", "has_gain", "has_contrast", "has_ai_entity",
    "has_persona", "has_list_num", "ascii_ratio", "n_jieba_tokens",
]
FEATURE_DOC = {
    "n_chars": "标题字数", "n_digits": "数字个数", "starts_digit": "数字开头",
    "has_question": "含问号", "n_exclam": "感叹号个数", "has_ellipsis": "含省略号",
    "has_colon": "含冒号/破折号", "has_bracket": "含括号/书名号/方括号", "n_emoji": "emoji 个数",
    "has_you": "含第二人称（你/你们）", "has_i": "含第一人称（我/我的）",
    "has_imperative": "含行动号召词（必看/千万别/赶紧/码住…）", "has_timeword": "含时效词（最新/2026/刚刚/终于…）",
    "has_pain": "含痛点词（踩坑/避雷/后悔/翻车…）", "has_gain": "含收益词（保姆级/干货/免费/一键/教程/模板…）",
    "has_contrast": "含反差/转折词（竟然/居然/没想到/对比…）", "has_ai_entity": "含 AI 实体名（AI/GPT/DeepSeek/可灵…）",
    "has_persona": "含人群标签（小白/新手/打工人/宝妈…）", "has_list_num": "含列表数字（3个/5步/01…）",
    "ascii_ratio": "英文/数字字符占比", "n_jieba_tokens": "jieba 分词数",
}
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]")
PAT = {
    "has_question": r"[?？]",
    "has_ellipsis": r"(\.\.\.|…|。{3,})",
    "has_colon": r"[:：—\-–|｜]",
    "has_bracket": r"[【】\[\]（）()《》<>「」]",
    "has_you": r"你|您",
    "has_i": r"我|俺|本人|自己",
    "has_imperative": r"必看|一定要|千万别|别再|不要再|赶紧|快去|建议|停止|请|码住|收藏|抄作业|必入|必囤|闭眼入|冲",
    "has_timeword": r"最新|202[4-9]|今年|今天|今晚|本周|刚刚|终于|最后|限时|现在",
    "has_pain": r"踩坑|踩雷|避雷|避坑|后悔|血亏|翻车|救命|哭了|崩了|翻车|翻大车|劝退|警告|别再|烂",
    "has_gain": r"保姆级|保姆|干货|免费|一键|轻松|搞定|秒变|秒杀|教程|攻略|模板|清单|全套|手把手|零基础|整理|合集|总结|指南|方法|技巧|秘籍|神器|宝藏|必备|高效|提效|效率",
    "has_contrast": r"竟然|居然|没想到|谁懂|vs|VS|对比|反而|其实|原来|不像|而是|却|但",
    "has_ai_entity": r"(?i)\b(ai|gpt|chatgpt|deepseek|claude|gemini|kimi|sora|midjourney|comfyui|cursor|nano\s?banana|llm|aigc|agent)\b|人工智能|大模型|智能体|豆包|通义|千问|文心|智谱|可灵|即梦|剪映",
    "has_persona": r"小白|新手|学生|打工人|宝妈|普通人|零基础|职场|女生|男生|大学生|上班族|家长|老师|运营|博主|素人|个人",
    "has_list_num": r"(\d+|[一二三四五六七八九十两]+)[个步种条招点件套大]|0?[1-9][、.．]",
}
jieba.setLogLevel(60)

CTX_NUM_COLS = [
    "is_video", "hour_sin", "hour_cos", "is_weekend",
    "author_has_prior", "author_prior_n_log", "author_prior_med",
]
CTX_CAT_COLS = ["kw"]


def handcrafted(title: str) -> dict:
    t = str(title)
    toks = [w for w in jieba.lcut(t) if w.strip()]
    d = {
        "n_chars": len(t), "n_digits": sum(ch.isdigit() for ch in t),
        "starts_digit": int(bool(re.match(r"^\s*\d", t))),
        "n_exclam": t.count("!") + t.count("！"),
        "n_emoji": len(EMOJI_RE.findall(t)),
        "ascii_ratio": sum(ch.isascii() and ch.isalnum() for ch in t) / max(len(t), 1),
        "n_jieba_tokens": len(toks),
    }
    for k, pat in PAT.items():
        d[k] = int(bool(re.search(pat, t)))
    return d


def hand_frame(titles) -> pd.DataFrame:
    return pd.DataFrame([handcrafted(t) for t in titles])[HAND_KEYS]


def _hand_matrix(df):
    if isinstance(df, pd.DataFrame):
        return hand_frame(df["title"].tolist())
    return hand_frame(df)


def jieba_join(s):
    return " ".join(w for w in jieba.lcut(str(s)) if w.strip())


def _jieba_series(df):
    return pd.Series(df["title"]).astype(str).map(jieba_join)


def _len_only(df):
    if isinstance(df, pd.DataFrame):
        return hand_frame(df["title"].tolist())[["n_chars"]].values
    return np.asarray(df)


# ---------------- 标签构造 ----------------

def build_labels(df: pd.DataFrame) -> tuple:
    """输入在观察窗内的笔记，返回带 comp / split / multiplier / tier 的表 + 元信息。

    规则（防止测试集信息回流）：
      1. comp：在合格样本内把点赞/收藏/评论分别转成百分位秩，按 0.45/0.35/0.20 加权；
      2. split：按发布时间排序，最近 20% 为锁死测试集；
      3. 参照：训练期每个关键词（题材）的 comp 中位数（训练行用留一法，排除自己）；
      4. multiplier = (comp + eps) / (参照 + eps)，eps = 0.01 防止除以 0；
      5. 档位阈值只用训练期 multiplier 的 1/3、2/3 分位确定，再套用到测试集。
    """
    df = df.sort_values(["pub_local", "note_hash"]).reset_index(drop=True).copy()
    for c, w in [("like", 0.45), ("collect", 0.35), ("comment", 0.20)]:
        df["q_" + c] = df[c].rank(pct=True, method="average")
    df["comp"] = (0.45 * df["q_like"] + 0.35 * df["q_collect"] + 0.20 * df["q_comment"]).round(4)

    n_test = int(round(len(df) * TEST_FRAC))
    df["split"] = "train"
    df.loc[df.index[-n_test:], "split"] = "test"
    cut_ts = str(df.loc[df["split"] == "test", "pub_local"].iloc[0])

    eps = 0.01
    train_mask = df["split"] == "train"
    global_med = float(df.loc[train_mask, "comp"].median())
    refs = {}
    ref_used = pd.Series(index=df.index, dtype=float)
    mult = pd.Series(index=df.index, dtype=float)
    for kw, grp in df.groupby("kw", sort=False):
        tr = grp[grp["split"] == "train"]
        te = grp[grp["split"] == "test"]
        tr_vals = tr["comp"].values.astype(float)
        ref_kw = float(np.median(tr_vals)) if len(tr_vals) else global_med
        refs[kw] = ref_kw
        # 训练行：留一法（排除自己）后的题材中位数；测试行：用训练期题材中位数
        for idx in tr.index:
            pos = tr.index.get_loc(idx)
            others = np.delete(tr_vals, pos)
            ref = float(np.median(others)) if len(others) else global_med
            ref_used.loc[idx] = ref
            mult.loc[idx] = (df.at[idx, "comp"] + eps) / (ref + eps)
        for idx in te.index:
            ref_used.loc[idx] = ref_kw
            mult.loc[idx] = (df.at[idx, "comp"] + eps) / (ref_kw + eps)
    df["ref_comp"] = ref_used.astype(float).round(4)
    df["multiplier"] = mult.astype(float).round(4)

    t1 = float(df.loc[train_mask, "multiplier"].quantile(1 / 3))
    t2 = float(df.loc[train_mask, "multiplier"].quantile(2 / 3))
    df["tier"] = np.where(df["multiplier"] > t2, "高", np.where(df["multiplier"] < t1, "低", "中"))
    df["tier_idx"] = df["tier"].map(LABEL2IDX)
    meta = {
        "eps": eps, "cut_pub_date": cut_ts, "train_n": int(train_mask.sum()),
        "test_n": int((~train_mask).sum()), "tier_cut_low": round(t1, 4),
        "tier_cut_high": round(t2, 4), "global_ref_median": round(global_med, 4),
        "n_kw": int(df["kw"].nunique()),
    }
    return df, meta


# ---------------- 模型 ----------------

def _ctx_num_pipe():
    return StandardScaler()


def _ctx_cat_pipe():
    return OneHotEncoder(handle_unknown="ignore", min_frequency=5, sparse_output=True)


def _hand_pipe():
    return Pipeline([
        ("extract", FunctionTransformer(_hand_matrix, validate=False)),
        ("scale", StandardScaler()),
    ])


def _tfidf_pipe():
    return Pipeline([
        ("tok", FunctionTransformer(_jieba_series, validate=False)),
        ("vec", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=1500, sublinear_tf=True)),
    ])


def make_model(kind: str, C: float = 0.5) -> Pipeline:
    """kind: majority | len_only | ctx_only | text_only | ctx_text"""
    if kind == "majority":
        return Pipeline([
            ("sel", ColumnTransformer([("title", "passthrough", ["title"])])),
            ("clf", DummyClassifier(strategy="most_frequent")),
        ])
    clf = LogisticRegression(C=C, max_iter=3000, class_weight="balanced", solver="lbfgs")
    if kind == "len_only":
        pre = ColumnTransformer([("len", FunctionTransformer(_len_only, validate=False), ["title"])])
    elif kind == "ctx_only":
        pre = ColumnTransformer([
            ("ctx_num", _ctx_num_pipe(), CTX_NUM_COLS),
            ("ctx_cat", _ctx_cat_pipe(), CTX_CAT_COLS),
        ])
    elif kind == "text_only":
        pre = ColumnTransformer([
            ("hand", _hand_pipe(), ["title"]),
            ("tfidf", _tfidf_pipe(), ["title"]),
        ])
    elif kind == "ctx_text":
        pre = ColumnTransformer([
            ("ctx_num", _ctx_num_pipe(), CTX_NUM_COLS),
            ("ctx_cat", _ctx_cat_pipe(), CTX_CAT_COLS),
            ("hand", _hand_pipe(), ["title"]),
            ("tfidf", _tfidf_pipe(), ["title"]),
        ])
    else:
        raise ValueError(kind)
    return Pipeline([("pre", pre), ("clf", clf)])


def feature_names_of(pipe: Pipeline) -> list:
    pre = pipe.named_steps["pre"]
    names = []
    for name, trans, cols in pre.transformers_:
        if name == "ctx_num":
            names += list(CTX_NUM_COLS)
        elif name == "ctx_cat":
            names += ["kw::" + str(v) for v in trans.get_feature_names_out()]
        elif name == "hand":
            names += ["hand::" + f for f in HAND_KEYS]
        elif name == "tfidf":
            names += ["word::" + w for w in trans.named_steps["vec"].get_feature_names_out()]
    return names
