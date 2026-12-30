# blind/ · 20 条两阶段盲测的原始凭证

| 文件 | 是什么 | 是否可手改 |
|---|---|---|
| `blind_key.json` | 20 条盲测样本的真值（`true_tier`）、模型预测（`pred_tier`）与三档概率（`p_高/中/低`）；工具和 `analyze_blind.py` 读它 | 否，由 `evaluate.py` 生成 |
| `blind_log.jsonl` | 原始操作日志：**每次点击一行**，共 40 行（20 条 × 阶段 1 / 阶段 2） | **否，这是原始凭证** |
| `blind_evidence.csv` | 页面「下载凭证 CSV」同源导出（每条一行，含两次选择、耗时、时间戳、模型建议） | 否，与 jsonl 一一对应 |
| `blind_done.png`（可选） | 完成页截图 | 可选 |

## `blind_log.jsonl` 字段

| 字段 | 含义 |
|---|---|
| `blind_id` | 样本编号 B01–B20 |
| `stage` | 1 = 纯人工盲判（未显示任何模型信息）；2 = 展示模型建议后的重判 |
| `choice` | 该阶段选择：低 / 中 / 高 |
| `client_ms` | 页面用 `performance.now()` 测得的本阶段思考耗时（毫秒） |
| `client_ts` | 页面本地时间（提交瞬间） |
| `server_ts` / `server_epoch` | 服务端收到并落盘的时间（Python `datetime.now()` / `time.time()`） |

## 怎么复核

```bash
python src/analyze_blind.py      # 读 blind_log.jsonl + blind_key.json → outputs/blind_results.json / blind_comparison.csv
python src/make_charts.py        # 生成 figures/fig_blind.png
python src/make_report.py        # 回填报告第 7 节
```

复核点：
1. 行数应为 40，且同一 `blind_id` 的 `stage=1` 必须先于 `stage=2`（工具在 `stage=1` 完成前对 `/api/hint` 返回 403）。
2. 每条 `stage=1` 的记录早于同条 `stage=2`；20 条整体时间跨度 2026-12-30 19:24:07 → 19:27:05。
3. `client_ms` 与相邻 `server_ts` 的间隔应大致吻合（浏览器后台节流时可能有几秒出入）。

## 完整性校验

`blind_log.jsonl` 的 sha256（提交时）：

```
364df821ffca4f8493a252efe683b5b5c36b72c42c6fa5429540d7527275b838
```

现场复核：`certutil -hashfile blindlind_log.jsonl SHA256`（Windows）或 `sha256sum blind/blind_log.jsonl`（macOS/Linux），与上方一致即未被改动。

## 结果摘要（2026-12-30）

- 纯人工盲判：Accuracy 0.250 / Macro-F1 0.236 / 高类 Recall 0.429，平均 9.8 s/条
- 模型辅助重判：Accuracy 0.450 / Macro-F1 0.448 / 高类 Recall 0.429，平均 2.0 s/条
- 纯模型建议（参照）：Accuracy 0.500 / Macro-F1 0.499 / 高类 Recall 0.714
- 改判 8 条：人工纠偏 2（B02、B17）、盲信偏差 1（B07）、改判（未跟随模型）后正确 3（B04、B14、B18）、改判后错误 2（B09、B15）

## 局限

- `server_ts` 由本机盲测服务生成，不是第三方可信时间戳；如需更强存证，可用 `git log` 的本仓库提交时间与日志一并佐证。
- 20 条、单一判断人、阶段 2 存在学习效应；分层抽样（高 7/中 7/低 6）与 209 条测试集分布不同，0.500 不能替代测试集 Macro-F1 0.356。
