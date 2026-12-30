# 小红书爆款标题预测分类器 · 编码与评测

> 《大数据与人工智能》课程实践 · **第十二组**：孙娜（P251012361，组长）· 热依沙（P251012357）· 张许婷（P251012374）
> 仓库：https://github.com/nanasun10086/xhs-headline-classifier
> 对标岗位：小红书内容运营 / 新媒体编辑（AI 内容赛道）

用「发布前就能拿到的信息」（标题、题材、内容形式、发布时段、账号此前作品）预测一篇小红书 AI 赛道笔记在**同题材里的相对互动档位**（低 / 中 / 高），服务于选题与标题初筛。

## 30 秒看懂（作品集入口）

**这是什么**：一个「发之前就能用」的弱信号排序器——只吃发布前可得的信息（标题、题材、图文/视频、发布时段、账号此前作品），判断一篇小红书 AI 赛道笔记**在同题材里的相对互动档位**（低 / 中 / 高），帮内容运营做选题与标题初筛。它**不是**爆款预测器：测试集 Macro-F1 只有 0.356–0.436，且我们如实发现了「加了标题文本反而更差」和「图文/短标题系统性漏报」两件事。

| 想先看什么 | 去哪看 |
|---|---|
| **动手试一下**（输入标题 → 两个模型并排给概率） | 双击桌面 `打开爆款标题演示.cmd`，或直接开 http://127.0.0.1:8780/ （已设为登录自启后台服务，见下方「交互演示」）；同一 Wi-Fi 下用 `http://<本机局域网IP>:8780/` 也能打开 |
| **发给别人、随时随地打开**（公网静态版，只演示上线建议的 ctx_only） | https://nanasun10086.github.io/xhs-headline-classifier/ （GitHub Pages，纯前端复算，不需要本机开机） |
| 3 分钟读完结论与边界 | 本页「一页结论」+「局限与红线」 |
| 完整评测与审计（13 页 PDF） | [`report/评测与审计报告.pdf`](report/评测与审计报告.pdf) ｜ [网页版](report/评测与审计报告.html) |
| 12-31 课堂汇报 | [`report/汇报_第十二组_小红书爆款标题预测.pdf`](report/汇报_第十二组_小红书爆款标题预测.pdf) ｜ `.pptx` |
| 数字可不可信（数据卡 / 模型卡 / 复现校验） | [`DATA_CARD.md`](DATA_CARD.md) ｜ [`MODEL_CARD.md`](MODEL_CARD.md) ｜ [`outputs/复现校验.txt`](outputs/复现校验.txt) |
| 人机对比怎么做的（20 条盲测 + 原始凭证） | [`blind/README.md`](blind/README.md)（`blind_log.jsonl` 40 条带服务端时间戳） |

### 交互演示（加分项一）

```bash
python src/export_demo.py       # 可由 data/analysis_table.csv 复现 demo/demo_bundle.joblib（28 KB）
python demo/app.py --open       # 最简方式：前台跑一次 http://127.0.0.1:8780/ （关终端即停）

# 想「关掉终端 / 重启电脑后仍然在」——注册成后台常驻服务（Windows 计划任务）
python demo/service.py install  # 注册登录自启任务 XHS-Demo-8780（当前用户，无需管理员，不存密码）
python demo/service.py start    # 立即启动（pythonw 无窗口；进程归任务计划程序，不挂在终端下）
python demo/service.py status   # 是否在跑 / PID / 计划任务状态 / 日志尾部
python demo/service.py open     # 确保在跑并打开浏览器
python demo/service.py stop     # 停止（下次登录仍会自启；彻底移除用 uninstall）
```

**常驻服务怎么工作**（`demo/service.py`，纯标准库）：登录后约 8 秒，计划任务 `XHS-Demo-8780` 以 `pythonw.exe demo/app.py --port 8780` 启动（无黑框），失败后每分钟重试最多 3 次；日志与 PID 写 `demo/logs/`（已 gitignore，不入库）。本机已注册该任务，桌面 `打开爆款标题演示.cmd` 可一键确保在跑并打开页面。换一台电脑只需重新跑一次 `install`。

**监听地址与访问范围**：`demo/app.py` 默认 `--host 0.0.0.0`，即本机（`http://127.0.0.1:8780/`）和**同一 Wi-Fi / 局域网**（`http://<本机局域网IP>:8780/`，本机当前为 `http://192.168.45.102:8780/`，可在服务日志 `demo/logs/server.log` 里看到启动时打印的局域网地址）都能打开；要只限本机，就加 `--host 127.0.0.1` 重跑。注意：局域网页面没有登录鉴权，只适合课堂/可信 Wi-Fi 临时演示。

**给外部任何人打开（GitHub Pages 静态版）**：`src/build_pages.py` 读取 `cloud/model_weights.json`（由 `src/export_cloud.py` 从模型包导出并逐行断言与 sklearn 一致）生成 `docs/index.html`——纯前端 JS 复算报告默认建议的「仅上下文」模型 `ctx_only`，**不含标题文本**，与本地 8780 的 ctx_only 列逐条一致（244 条样本比对最大概率差 0.00000、档位 0 不一致）。仓库已开启 Pages（main 分支 `/docs`），公网地址：https://nanasun10086.github.io/xhs-headline-classifier/ 。页面顶部同样固定声明「演示非新实验、非爆款概率；仅上下文模型按设计不读标题」。

**演示页怎么避免「拿演示数字冒充评测结果」**：页面加载的**不是**早期探索版模型，而是由 `src/export_demo.py` 按报告完全相同的流程（同一 1,045 条、同一时间切分 836/209、同一训练期标签、同一 C）重新拟合后导出的两个模型，脚本内**断言**它们在锁死测试集上的 Macro-F1 与 `outputs/test_metrics.csv` 一致（0.3563 / 0.4357）才允许落盘。页面顶部固定横幅写明「这是演示，不是新实验、不是爆款概率」，并**并排展示 ctx_text 与 ctx_only**：同一标题两者结论不一致时，红色提示框直接引用报告结论——「文本在时间外没有稳定增量，以仅上下文为准」。页面上所有数字（Macro-F1、CI、高类 P/R、漏报/误报率、盲测 0.250/0.450/0.500）都来自 `demo/demo_metrics.json` 与报告，不含手填数字。

## 一页结论（诚实版）

- 有效样本 **1,045 篇**（原始 2,855 篇 → 剔除未满 14 天 1,188 篇、超 120 天 622 篇），按发布时间 **80/20 时间切分**：训练 836 / **锁死测试集 209**。
- 三档阶梯（同一测试集，Macro-F1）：最笨基线（多数类）**0.198** → 仅标题长度 0.308 → 仅文本 0.319 → 上下文+文本 **0.356** [0.292, 0.422] → **仅上下文 0.436** [0.367, 0.496]。
- **在训练集 5 折分组 CV 上**，三档阶梯是成立的（0.166 → 0.336 → 0.396 → 0.435 → **0.449**）；但切到**时间外测试集后排序反转**：加了文本反而不如只用上下文。**文本特征没有带来可复现的增量**，上线默认建议「仅上下文」。
- 分组审计发现系统性偏差：**图文**与**短标题（≤12 字）**的高潜严重漏报（漏报率 0.788 / 1.000），**视频**与**长标题**过度判高（误报率 0.606 / 0.677）。
- 结论：这只是一个「文本+语境」的弱信号排序器，**只能当第二意见**，高潜拍板必须人工看封面与选题。

## 目录结构

```
xhs-headline-classifier/
├── DATA_CARD.md                 # 数据卡：来源、观察窗、标签边界、字段可得性、偏差
├── MODEL_CARD.md                # 模型卡：特征、阶梯、指标、阈值、分组误差、不适用场景
├── REFORMS_CHECKLIST.md         # REFORMS 精简自查清单（逐项打勾）
├── README.md
├── requirements.txt
├── src/
│   ├── common.py                # 标签公式、特征定义、模型工厂（唯一口径）
│   ├── prepare_data.py          # 原始表 → 脱敏分析表（需本机原始数据，不随仓库分发）
│   ├── evaluate.py              # 一键复算：标签 → 切分 → 三档阶梯 → 混淆矩阵 → 阈值表 → 分组审计 → 错例候选 → 盲测抽样
│   ├── annotate_errors.py       # 20 条错例的人工归类表
│   ├── blind_test.py            # 两阶段盲测本地网页工具（先盲判，再看模型建议）
│   ├── analyze_blind.py         # 盲测日志 → 对比指标 + 改判/纠偏/盲信案例
│   ├── export_demo.py           # 导出与报告同口径的两个模型 → demo/demo_bundle.joblib（断言指标一致）
│   ├── make_charts.py           # 图表
│   ├── make_report.py           # 《评测与审计报告》HTML → PDF
│   └── make_ppt.py              # 课堂汇报 PPT（14 页）
├── demo/                        # 交互演示（加分项一）：与报告同口径的模型导出 + 本地网页
│   ├── app.py                   # python demo/app.py --open → http://127.0.0.1:8780/
│   ├── service.py               # install/start/stop/status/open：注册计划任务 XHS-Demo-8780，关终端/重启后仍在
│   ├── index.html               # 浅色单页：标题/题材/形式/时段/账号历史 → 两模型并排三档概率
│   ├── demo_bundle.joblib       # ctx_text（C=0.05）+ ctx_only（C=0.1），28 KB
│   └── demo_metrics.json        # 页面引用的指标（由 export_demo.py 从 outputs/test_metrics.csv 对齐生成）
├── data/
│   ├── analysis_table.csv       # 脱敏分析表（2,855 行，公开标题 + 脱敏 ID + 互动 + in_window 标记）
│   ├── prep_summary.json        # 采集/窗口/日期校验计数
│   └── blind_samples.json       # 20 条盲测样本（不含标签）
├── blind/
│   ├── blind_key.json           # 20 条盲测的真值、模型预测与三档概率
│   ├── blind_log.jsonl          # 原始盲测记录（含服务端时间戳）——盲测完成后产生
│   └── blind_evidence.csv       # 盲测凭证导出
├── outputs/                     # 全部指标与结果表（CSV/JSON）
├── figures/                     # 报告与 PPT 用图
└── report/
    ├── 评测与审计报告.pdf        # 交付 PDF
    └── 评测与审计报告.html       # 同内容网页版
```

## 一键复现

```bash
pip install -r requirements.txt && python src/evaluate.py && python src/annotate_errors.py && python src/make_charts.py && python src/make_report.py
```

- 环境：Python 3.13（Windows 11 实测），scikit-learn 1.10.0、pandas 3.0.6、numpy 2.5.4、jieba 0.42.1、matplotlib 3.11.2。
- 入口读 `data/analysis_table.csv`（脱敏表），**不需要原始抓取数据**；随机种子固定 42 / 2026，结果确定性复算。
- 最后一步 `make_report.py` 用本机 Edge 无头模式把 HTML 转 PDF（路径 `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`；其他系统可改 `make_report.py` 的 `EDGE` 或直接打开 `report/评测与审计报告.html` 打印为 PDF）。

各步骤说明：

| 命令 | 作用 | 主要输出 |
|---|---|---|
| `python src/evaluate.py` | 标签、时间切分、5 个模型对照、混淆矩阵、阈值表、分组审计、错例候选、盲测抽样 | `outputs/*.csv`、`outputs/metrics.json`、`data/blind_samples.json`、`blind/blind_key.json` |
| `python src/annotate_errors.py` | 20 条误报/漏报人工归类（A–F 六类） | `outputs/error_cases_labeled.csv`、`error_case_summary.csv` |
| `python src/analyze_blind.py` | 读 `blind/blind_log.jsonl` 计算盲测对比与纠偏案例 | `outputs/blind_results.json`、`blind_comparison.csv` |
| `python src/make_charts.py` | 图 1–6 | `figures/*.png` |
| `python src/make_report.py` | 生成报告 HTML 与 PDF | `report/评测与审计报告.html` / `.pdf` |
| `python src/prepare_data.py` | （仅本机有原始表时）重新生成脱敏表 | `data/analysis_table.csv`、`data/prep_summary.json` |

## 20 条盲测怎么跑

> 已完成：2026-12-30 19:24–19:27 由组员本人完成 20 条 × 2 阶段，原始记录在 `blind/blind_log.jsonl`（40 行）与 `blind/blind_evidence.csv`，字段说明见 `blind/README.md`。重新运行会向日志追加记录，重跑前请先备份。

```bash
python src/blind_test.py --open        # 启动 http://127.0.0.1:8771/ 并打开浏览器
# 页面逐条：阶段 1 纯人工盲判（只显示标题/题材/形式/日期）→ 提交 → 阶段 2 显示模型预测与三档概率，可选维持或改判
# 20 条完成后：完成页截图存到 blind/（如 blind/blind_done.png），并点「下载凭证 CSV」
python src/analyze_blind.py && python src/make_charts.py && python src/make_report.py   # 自动回填报告第 7 节
```

- 状态机：阶段 1 未提交时 `GET /api/hint` 返回 403，保证「先盲判、后看建议」。
- 凭证：`blind/blind_log.jsonl` 每条记录含 `client_ms`（页面 `performance.now()` 计时）与 `server_ts`（服务端落盘时间），不可事后补造；`blind/blind_evidence.csv` 为同内容汇总。
- 抽样：分层 20 条（高 7 / 中 7 / 低 6，随机种子 2026），来自锁死测试集。

## 结果速查

| 指标（锁死测试集 n=209） | 数值 |
|---|---:|
| 最笨基线（多数类）Macro-F1 | 0.198 [0.174, 0.220] |
| 仅上下文 Macro-F1 | **0.436** [0.367, 0.496] |
| 最终方案（上下文+文本）Macro-F1 | 0.356 [0.292, 0.422] |
| 最终方案 Accuracy / 高类 P / 高类 R | 0.359 / 0.271 / 0.383 |
| 高类混淆（TP / FN / FP / TN） | 23 / 37 / 62 / 87 |
| 训练 OOF 最优判高阈值 t* | 0.35（OOF Macro-F1 0.457；测试 0.340，不优于 argmax） |
| 代价效用 utility（3TP−3FN−FP，测试 argmax） | −104（任何阈值均为负） |
| 盲测 20 条 Accuracy（纯人工 / 模型辅助 / 纯模型） | 0.250 / 0.450 / 0.500（改判 8 条：人工纠偏 2、盲信偏差 1） |

明细见 `outputs/`（`metrics.json`、`cv_summary.csv`、`test_metrics.csv`、`test_confusion_final.csv`、`test_classification_report.csv`、`threshold_table.csv`、`subgroup_audit.csv`、`error_cases_labeled.csv`、`blind_results.json`、`blind_comparison.csv`）。

## 成员分工

| 成员 | 学号 | 分工 | 对应 GitHub 留痕 |
|---|---|---|---|
| 孙娜（组长） | P251012361 | 数据与标签：采集清洗、发布时间解析、观察窗、相对打标；`DATA_CARD.md`；复现总控 | Issue/PR：数据卡与标签口径 |
| 热依沙 | P251012357 | 建模与评测：防泄漏切分、三档阶梯、混淆矩阵、阈值取舍；`MODEL_CARD.md` | Issue/PR：建模与评测脚本 |
| 张许婷 | P251012374 | 审计与盲测：分组误差审计、20 条错例归类、盲测工具与凭证、报告排版 | Issue/PR：审计、盲测与报告 |

（GitHub 链接与 PR 记录见报告第 9 节与仓库 Issues/PR 页面；答辩后修订 PR 在 12-31 汇报后创建并于 2027-01-01 18:00 前合入。）

## 数据与隐私

- 只入库脱敏表：`data/analysis_table.csv` 不含作者昵称、小红书号、原始 `note_id`、正文；ID 为 `sha1` 前 12 位。
- 原始抓取表（含作者名与原始 ID）、Cookie、任何 API Key **均不入库、不进压缩包**。
- 样本为 36 个 AI 关键词的搜索结果便利样本，不能代表小红书全站或其他垂类。
