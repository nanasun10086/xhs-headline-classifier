# REFORMS 精简自查清单（本组自建版，逐项对应evidence）

> 参照 REFORMS 报告规范（Data / Code / Model / Evaluation）的精简条目，结合本次作业要求整理；每条给出「是否做到 + 证据文件/位置」。

| # | 自查项 | 状态 | 证据 / 说明 |
|---|---|:---:|---|
| 1 | 分析单元与样本量明确 | ✅ | 1 篇笔记；有效 1,045 篇（≥900，3 人组）；`DATA_CARD.md` §2、`data/prep_summary.json` |
| 2 | 数据来源、采集时间、抽样方式写清 | ✅ | 36 个 AI 关键词搜索结果、2026-12-28 单时点快照、便利样本；`DATA_CARD.md` §1 |
| 3 | 样本纳排标准明确（观察窗） | ✅ | 只保留 14–120 天；剔除 1,188 / 622 篇；`prep_summary.json` |
| 4 | 时间字段来源与误差已披露 | ✅ | note_id 前 8 位十六进制解码；与 120 篇详情核对 48/56=85.7%；`DATA_CARD.md` §3 |
| 5 | 标签定义可复算、阈值只用训练期 | ✅ | `comp` 公式 + 同题材参照（留一法）+ 训练期 1/3、2/3 分位；`src/common.py: build_labels` |
| 6 | 为何不用「同账号历史中位数」有事实依据 | ✅ | 2,574 作者中仅 167 位（6.5%）≥2 篇；观察窗内有此前作品仅 136/1,045（13.0%）；`DATA_CARD.md` §4 |
| 7 | X 仅用预测时刻可得信息 | ✅ | 字段表「入模」列：like/collect/comment/comp/倍率/档位/ID/age_days 全为 ✘；`MODEL_CARD.md` §1 |
| 8 | 防泄漏切分（时间切分 + 分组 CV） | ✅ | 按发布时间 80/20；训练集内 `StratifiedGroupKFold(groups=author_hash, seed=42)`；`evaluate.py` |
| 9 | 测试集锁死、只评估一次 | ✅ | C 网格只在训练 CV 选；阈值只在 OOF 选；测试集仅最终预测一次；`evaluate.py` |
| 10 | 有最笨基线 + 阶梯对照 | ✅ | majority 0.198 → len_only 0.308 → text_only 0.319 → ctx_text 0.356 → ctx_only 0.436；`test_metrics.csv` |
| 11 | 混淆矩阵含条数 | ✅ | 3×3 含合计（209）；`test_confusion_final.csv`、报告 §3.3 |
| 12 | Precision/Recall/Macro-F1 附分子分母或 5 折均值±SD | ✅ | 高类 TP/FN/FP/TN = 23/37/62/87；CV 表含 ±SD；`cv_summary.csv`、`test_metrics.csv` |
| 13 | 不确定性（置信区间） | ✅ | bootstrap 1000 次 95% CI 写入 `test_metrics.csv`、`metrics.json` |
| 14 | 阈值取舍结合岗位误判代价 | ✅ | 漏报:误报=3:1 的 utility 表（t=0.20–0.60），测试集建议只当第二意见；`threshold_table.csv`、报告 §4 |
| 15 | ≥1 个维度分组误差审计（误报率/漏报率） | ✅ | 内容形式/标题长度/题材热度/账号历史 4 维；测试集 + 训练 OOF 同向验证；`subgroup_audit.csv`、报告 §5 |
| 16 | ≥20 条误报/漏报归类 | ✅ | 10 误报 + 10 漏报，A–F 六类人工归类；`error_cases_labeled.csv`、`error_case_summary.csv` |
| 17 | 混杂因素与人工把关底线清单 | ✅ | 8 条混杂因素 + 5 条人工底线；报告 §8、`MODEL_CARD.md` §8–9 |
| 18 | 20 条纯人工 vs 模型辅助盲测 | ✅ | 完成于 2026-12-30 19:24–19:27；纯人工 Acc 0.250 / 辅助 0.450 / 纯模型 0.500；`outputs/blind_results.json`、`blind_comparison.csv` |
| 19 | 盲测保留带时间戳的原始凭证 | ✅ | `blind/blind_log.jsonl`（40 条，`client_ms` + `server_ts`）、`blind/blind_evidence.csv`；报告 §7.2 逐条列出 |
| 20 | 至少 1 例盲信偏差或人工纠偏分析 | ✅ | 人工纠偏 2 例（B02、B17）、盲信偏差 1 例（B07）；报告 §7「改判与偏差」 |
| 21 | 如实报告负结果（不夸大） | ✅ | 文本特征时间外无增量、ctx_only 反超 ctx_text、utility 为负，均写入摘要与报告 |
| 22 | 一键复现命令 | ✅ | `README.md`「一键复现」；`python src/evaluate.py` 起全链 |
| 23 | 版本与环境固定 | ✅ | `requirements.txt`（pandas 3.0.6 / sklearn 1.10.0 等）、随机种子 42 / 2026 |
| 24 | 脱敏与隐私 | ✅ | 公开表脱敏；原始表/Cookie/密钥不入库；`.gitignore` 排除；`DATA_CARD.md` §6 |
| 25 | 所有数字可溯源到 CSV/JSON | ✅ | `outputs/*`；报告由 `src/make_report.py` 从文件读取渲染，未手改数字 |
| 26 | GitHub 协作留痕（每人 ≥1 提交/PR、互审） | ✅ | 仓库 `nanasun10086/xhs-headline-classifier`；Issue #1–#3/#7/#8、PR #4–#6（组长账号按分工）、PR #9（张许婷 guoshanyongchun）/ #10（热依沙 RRrrrrryyyy）；互审：热依沙→PR #4、张许婷→PR #6、孙娜→PR #5/#6/#9/#10 |
| 27 | 12-31 汇报后修订 PR 合入终版 | ⏳ | 12-31 汇报后创建修订 PR，2027-01-01 18:00 前合入；报告 §9 回填 |
| 28 | 交付物命名与格式 | ✅ | `outputs/第十二组_小红书爆款标题预测_分类器建模与评测.zip`；报告 PDF（13 页）；汇报 PPT/PDF（14 页）；`outputs/学习通文本框_第十二组.md` |
| 29 | 加分项一：可交互演示 + 作品集入口 | ✅ | `demo/app.py`（8780）+ `demo/service.py`（计划任务 XHS-Demo-8780，登录自启、关终端/重启后仍在）+ `src/export_demo.py`（断言指标与 test_metrics.csv 一致）；README「30 秒看懂」作品集入口；报告 §9.3 说明口径 |
| 30 | 加分项二/三（封面多模态、扩样） | — | 未做：无封面素材、无第二份数据；报告 §9.3 如实注明，无任何替代数字 |

> 图例：✅ 已完成；⏳ 依赖盲测/答辩后补填。所有 ⏳ 项完成后本清单与报告同步更新。
