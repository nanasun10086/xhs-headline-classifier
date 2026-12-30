# -*- coding: utf-8 -*-
"""云端演示的轻量推理引擎：不依赖 sklearn / pandas，只用标准库 + jieba。

模型参数来自 cloud/model_weights.json（由 src/export_cloud.py 从 demo/demo_bundle.joblib
导出，导出时逐行断言与 sklearn Pipeline 的 predict_proba 一致）。
"""
import json
import math
import os
import re

import jieba

jieba.setLogLevel(60)

HERE = os.path.dirname(os.path.abspath(__file__))
WEIGHTS = os.path.join(HERE, "model_weights.json")

TOKEN_RE = re.compile(r"(?u)\b\w\w+\b")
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
HAND_KEYS = [
    "n_chars", "n_digits", "starts_digit", "has_question", "n_exclam", "has_ellipsis",
    "has_colon", "has_bracket", "n_emoji", "has_you", "has_i", "has_imperative",
    "has_timeword", "has_pain", "has_gain", "has_contrast", "has_ai_entity",
    "has_persona", "has_list_num", "ascii_ratio", "n_jieba_tokens",
]
CTX_NUM_COLS = [
    "is_video", "hour_sin", "hour_cos", "is_weekend",
    "author_has_prior", "author_prior_n_log", "author_prior_med",
]


def handcrafted(title):
    """与 src/common.py 的 handcrafted 完全一致。"""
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


def tfidf_vector(title, model):
    """复刻 TfidfVectorizer(ngram_range=(1,2), sublinear_tf=True, norm='l2') 的输出。"""
    words = [w for w in jieba.lcut(str(title)) if w.strip()]
    joined = " ".join(words).lower()
    toks = TOKEN_RE.findall(joined)
    vocab, idf = model["vocab"], model["idf"]
    n = model["n_word"]
    counts = {}
    for i, t in enumerate(toks):
        j = vocab.get(t)
        if j is not None:
            counts[j] = counts.get(j, 0.0) + 1.0
        if i + 1 < len(toks):
            j2 = vocab.get(t + " " + toks[i + 1])
            if j2 is not None:
                counts[j2] = counts.get(j2, 0.0) + 1.0
    out = [0.0] * n
    for j, c in counts.items():
        out[j] = (1.0 + math.log(c)) * idf[j]
    norm = math.sqrt(sum(v * v for v in out))
    if norm > 0:
        out = [v / norm for v in out]
    return out


def softmax(z):
    m = max(z)
    e = [math.exp(v - m) for v in z]
    s = sum(e)
    return [v / s for v in e]


class Engine:
    def __init__(self, path=WEIGHTS):
        with open(path, encoding="utf-8") as f:
            self.w = json.load(f)
        self.kws = set(self.w["kws"])
        self.report = self.w["report"]
        self.meta = self.w["meta"]

    def predict_one(self, title, kw, is_video, hour, is_weekend, has_prior, prior_n):
        t = str(title).strip()
        truncated = len(t) > self.w["max_title"]
        t_model = t[:self.w["max_title"]]
        hour = int(hour) % 24
        is_video = 1.0 if int(is_video) else 0.0
        is_weekend = 1.0 if int(is_weekend) else 0.0
        has_prior = 1.0 if int(has_prior) else 0.0
        prior_n = max(1, min(int(prior_n or 1), 13)) if has_prior else 0
        kw = kw if kw in self.kws else "__UNSEEN__"
        ctx_raw = [
            is_video,
            math.sin(2 * math.pi * hour / 24),
            math.cos(2 * math.pi * hour / 24),
            is_weekend,
            has_prior,
            math.log1p(prior_n) if has_prior else 0.0,
            float(self.meta["prior_med_default"]),
        ]
        hand = None
        out = {}
        for key in ["ctx_text", "ctx_only"]:
            m = self.w["models"][key]
            x = [(raw - mu) / sd for raw, mu, sd in zip(ctx_raw, m["ctx_mean"], m["ctx_scale"])]
            oh = [0.0] * m["kw_n"]
            kw_j = m["kw_col"].get(kw, m["kw_unseen"])
            if kw_j >= 0:  # 未知题材 = 全 0（与 sklearn handle_unknown='ignore' 一致）
                oh[kw_j] = 1.0
            x += oh
            if "hand_mean" in m:
                if hand is None:
                    hand = handcrafted(t_model)
                x += [(hand[k] - mu) / sd for k, mu, sd in zip(HAND_KEYS, m["hand_mean"], m["hand_scale"])]
                x += tfidf_vector(t_model, m["tfidf"])
            z = [sum(c * v for c, v in zip(row, x)) + b for row, b in zip(m["coef"], m["intercept"])]
            p = softmax(z)
            out[key] = {
                "p": {self.w["labels"][i]: round(p[i], 4) for i in range(3)},
                "tier": self.w["labels"][max(range(3), key=lambda i: p[i])],
                "C": self.report[key]["C"],
                "test_macro_f1": self.report[key]["test_macro_f1"],
            }
        return {"ok": True, "preds": out, "truncated": truncated, "len": len(t), "kw_seen": kw in self.kws}
