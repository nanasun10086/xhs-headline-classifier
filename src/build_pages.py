# -*- coding: utf-8 -*-
"""生成 GitHub Pages 静态演示页 docs/index.html。

页面只演示报告默认建议的「仅上下文」模型 ctx_only（不吃标题）：
权重直接取自 cloud/model_weights.json（由 src/export_cloud.py 从 demo_bundle.joblib 导出，
并逐行断言与 sklearn Pipeline 一致），在浏览器里用纯 JS 复算 softmax 概率与档位。
写完可用 tests 里的 node 校验脚本比对 Python Engine 的输出。
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
W = json.load(open(os.path.join(ROOT, "cloud", "model_weights.json"), encoding="utf-8"))
M = W["models"]["ctx_only"]
REP = W["report"]["ctx_only"]

DATA = {
    "labels": W["labels"],
    "kws": W["kws"],
    "meta": W["meta"],
    "report": REP,
    "coef": M["coef"],
    "intercept": M["intercept"],
    "ctx_mean": M["ctx_mean"],
    "ctx_scale": M["ctx_scale"],
    "kw_col": M["kw_col"],
    "kw_n": M["kw_n"],
    "kw_unseen": M["kw_unseen"],
}

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>小红书爆款标题预测 · 在线演示（仅上下文模型）</title>
<style>
  :root{
    --bg:#f6f7f9; --card:#ffffff; --ink:#1c1f23; --sub:#5b6470; --line:#e4e7ec;
    --brand:#e23d4b; --brand-soft:#fdeef0; --low:#7a869a; --mid:#c98a2b; --high:#e23d4b;
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--ink);
    font-family:"PingFang SC","Microsoft YaHei","Noto Sans SC","Segoe UI",system-ui,sans-serif;
    line-height:1.65;-webkit-font-smoothing:antialiased}
  .wrap{max-width:900px;margin:0 auto;padding:28px 18px 48px}
  header h1{font-size:24px;margin:0 0 6px;letter-spacing:.2px}
  .badges{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0 0}
  .badge{font-size:12px;padding:3px 10px;border-radius:999px;background:#eef1f5;color:#41505f}
  .badge.hot{background:var(--brand-soft);color:#b32433}
  .notice{margin:18px 0 0;padding:12px 14px;border:1px solid #f0d4d7;background:#fff7f8;
    border-radius:10px;font-size:13px;color:#7a2b33}
  .notice b{color:#b32433}
  .card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 18px 16px;margin-top:16px;
    box-shadow:0 1px 2px rgba(16,24,40,.04)}
  .card h2{font-size:15px;margin:0 0 12px;color:#111827}
  .grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px 14px}
  @media (max-width:640px){.grid{grid-template-columns:1fr}}
  label{display:block;font-size:13px;color:var(--sub);margin-bottom:4px}
  select,input[type=number]{width:100%;padding:9px 10px;border:1px solid #cfd5dd;border-radius:8px;background:#fff;
    font-size:14px;color:var(--ink);font-family:inherit}
  select:focus,input:focus{outline:2px solid #f3b5bc;border-color:#e23d4b}
  .row{grid-column:1/-1;display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:2px}
  button{border:0;border-radius:9px;padding:10px 22px;font-size:14px;font-weight:600;cursor:pointer;
    background:var(--brand);color:#fff;font-family:inherit}
  button:hover{background:#c92f3c}
  button.ghost{background:#eef1f5;color:#334155}
  .hint{font-size:12px;color:var(--sub)}
  .result{display:grid;grid-template-columns:200px 1fr;gap:18px;align-items:center}
  @media (max-width:640px){.result{grid-template-columns:1fr}}
  .tier{margin:0;padding:14px 12px;border-radius:12px;text-align:center;background:#f4f5f7}
  .tier .cap{font-size:12px;color:var(--sub)}
  .tier .val{font-size:34px;font-weight:700;line-height:1.25;margin-top:2px}
  .tier.low .val{color:var(--low)} .tier.mid .val{color:var(--mid)} .tier.high .val{color:var(--high)}
  .bars .brow{display:grid;grid-template-columns:40px 1fr 62px;gap:8px;align-items:center;margin:8px 0;font-size:13px}
  .brow .track{height:10px;background:#eef1f5;border-radius:999px;overflow:hidden}
  .brow .fill{height:100%;border-radius:999px;transition:width .25s ease}
  .brow.low .fill{background:var(--low)} .brow.mid .fill{background:var(--mid)} .brow.high .fill{background:var(--high)}
  .brow .pct{text-align:right;font-variant-numeric:tabular-nums;color:#334155}
  .note{font-size:12.5px;color:var(--sub);margin:10px 0 0}
  .note b{color:#334155}
  details{margin-top:12px;font-size:13px;color:#374151}
  details summary{cursor:pointer;color:#334155}
  details ul{margin:8px 0 0;padding-left:20px}
  footer{margin-top:22px;font-size:12.5px;color:var(--sub);line-height:1.9}
  footer a{color:#2563eb;text-decoration:none}
  code{background:#f1f3f6;padding:1px 6px;border-radius:5px;font-size:12px}
  .err{color:#b32433;font-size:13px;margin-top:8px;display:none}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>小红书爆款标题预测 · 在线演示</h1>
    <div class="badges">
      <span class="badge hot">仅上下文模型 ctx_only（报告上线默认建议）</span>
      <span class="badge">锁死测试集 n=209 · Macro-F1 0.4357</span>
      <span class="badge">与报告同口径 · 静态页纯前端复算</span>
    </div>
    <div class="notice">
      <b>口径先说明：</b>本页是课程评测的交互演示，<b>不是新实验，输出的也不是「爆款概率」</b>——三档是同一题材内的相对互动档位（低 / 中 / 高，按训练期同题材相对倍率的 1/3、2/3 分位切分）。<br>
      本页只演示「仅上下文」模型：报告在时间外测试集上发现<strong>标题文本没有稳定增量</strong>（上下文+文本 0.356 &lt; 仅上下文 0.436），因此上线默认建议只看 5 个发布前可得的上下文字段。<strong>标题不会影响本页预测</strong>——你可以输入标题，但这正是报告结论。双模型并排对比（吃标题 vs 不吃标题）请在本机运行仓库 <code>demo/</code>。
    </div>
  </header>

  <section class="card">
    <h2>输入（全部是发布前就能拿到的信息）</h2>
    <div class="grid">
      <div>
        <label for="title">标题（本页不参与预测，仅作展示）</label>
        <input id="title" type="text" placeholder="例如：AI绘画新手必看！3个提示词模板直接出大片" style="width:100%;padding:9px 10px;border:1px solid #cfd5dd;border-radius:8px;font-size:14px;font-family:inherit">
      </div>
      <div>
        <label for="kw">题材（36 个采集关键词之一）</label>
        <select id="kw"></select>
      </div>
      <div>
        <label for="is_video">内容形式</label>
        <select id="is_video"><option value="0">图文</option><option value="1">视频</option></select>
      </div>
      <div>
        <label for="hour">发布时段（0–23 点）</label>
        <select id="hour"></select>
      </div>
      <div>
        <label for="is_weekend">是否周末发布</label>
        <select id="is_weekend"><option value="0">工作日</option><option value="1">周末</option></select>
      </div>
      <div>
        <label for="has_prior">该账号此前是否有作品</label>
        <select id="has_prior"><option value="0">没有历史作品（新号）</option><option value="1">有历史作品</option></select>
      </div>
      <div id="pnWrap" style="display:none">
        <label for="prior_n">此前作品篇数（1–13）</label>
        <input id="prior_n" type="number" min="1" max="13" value="3">
      </div>
      <div class="row">
        <button id="go" type="button">预测档位</button>
        <button id="reset" type="button" class="ghost">重置为示例</button>
        <span class="hint">结果与本地 8780 演示的 ctx_only 列一致（同一组权重）</span>
      </div>
    </div>
    <div class="err" id="err"></div>
  </section>

  <section class="card">
    <h2>模型输出</h2>
    <div class="result">
      <div class="tier low" id="tierBox">
        <div class="cap">预测档位</div>
        <div class="val" id="tierVal">—</div>
      </div>
      <div class="bars">
        <div class="brow low"><span>低</span><div class="track"><div class="fill" id="fillLow" style="width:0"></div></div><span class="pct" id="pctLow">—</span></div>
        <div class="brow mid"><span>中</span><div class="track"><div class="fill" id="fillMid" style="width:0"></div></div><span class="pct" id="pctMid">—</span></div>
        <div class="brow high"><span>高</span><div class="track"><div class="fill" id="fillHigh" style="width:0"></div></div><span class="pct" id="pctHigh">—</span></div>
        <p class="note" id="ctxNote"></p>
      </div>
    </div>
    <p class="note">
      <b>怎么读：</b>概率是模型在「低 / 中 / 高」三档上的归一化打分（softmax），不是爆款发生概率；三档按训练期相对倍率阈值切分（低 &lt; 0.7433，高 &gt; 1.2036）。
      测试集上该模型 Macro-F1 <b>0.4357</b>（95% CI 0.367–0.496），高类 Precision <b>0.328</b> / Recall <b>0.367</b>，误报偏高——只能当第二意见，发布前仍需人工把关。
      未知题材（不在 36 个关键词内）按全 0 处理，预测主要由形式、时段、账号历史决定。
    </p>
    <details>
      <summary>这个模型是什么 / 不是什么</summary>
      <ul>
        <li><b>是</b>：逻辑回归（class_weight=balanced，C=0.1，5 折按作者分组 StratifiedGroupKFold 选参）只使用 5 个发布前可得的上下文：内容形式、发布时段（sin/cos）、是否周末、账号是否有历史作品、历史作品篇数（log1p）。</li>
        <li><b>不是</b>：不是大模型，不读标题、不看封面、不看账号粉丝数；不预测点赞绝对值。</li>
        <li><b>已知偏差</b>（报告 §5 分组审计）：图文与 ≤12 字短标题的高潜会被系统性漏报（漏报率 0.788 / 1.000），视频与 &gt;20 字长标题被过度判高（误报率 0.606 / 0.677）。</li>
        <li><b>评测口径</b>：原始 2,855 篇 → 观察窗 14–120 天有效 1,045 篇 → 按时间 80/20 切分（训练 836 / 锁死测试 209，切点 2026-12-03 13:19），测试集只跑一次。</li>
      </ul>
    </details>
  </section>

  <footer>
    第十二组（孙娜 · 热依沙 · 张许婷）·《大数据与人工智能》课程实践 ·
    <a href="https://github.com/nanasun10086/xhs-headline-classifier" target="_blank" rel="noopener">GitHub 仓库</a> ·
    复现：<code>pip install -r requirements.txt</code> 后 <code>python src/evaluate.py</code>；本地双模型演示：<code>python demo/app.py --open</code>
    <br>本静态页仅复现 ctx_only 的推断（权重来自 <code>cloud/model_weights.json</code>，已逐行校验与 sklearn 一致）；页面不含任何个人数据，预测在本机浏览器完成、不上传。
  </footer>
</div>

<script>
const DATA = __DATA__;
const LABELS = DATA.labels; // ["低","中","高"]
const META = DATA.meta;

function softmax(z){
  const m = Math.max.apply(null, z);
  const e = z.map(v => Math.exp(v - m));
  const s = e.reduce((a,b)=>a+b, 0);
  return e.map(v => v / s);
}

function predict(inp){
  const hour = ((Math.trunc(inp.hour) % 24) + 24) % 24;
  const hasPrior = inp.has_prior ? 1 : 0;
  const priorN = hasPrior ? Math.max(1, Math.min(Math.trunc(inp.prior_n || 1), 13)) : 0;
  const raw = [
    inp.is_video ? 1 : 0,
    Math.sin(2 * Math.PI * hour / 24),
    Math.cos(2 * Math.PI * hour / 24),
    inp.is_weekend ? 1 : 0,
    hasPrior,
    hasPrior ? Math.log1p(priorN) : 0,
    META.prior_med_default
  ];
  let x = raw.map((v, i) => (v - DATA.ctx_mean[i]) / DATA.ctx_scale[i]);
  const oh = new Array(DATA.kw_n).fill(0);
  const j = (inp.kw in DATA.kw_col) ? DATA.kw_col[inp.kw] : DATA.kw_unseen;
  if (j >= 0) oh[j] = 1;
  x = x.concat(oh);
  const z = DATA.coef.map((row, c) => row.reduce((s, w, i) => s + w * x[i], 0) + DATA.intercept[c]);
  const p = softmax(z);
  const p4 = p.map(v => Math.round(v * 10000) / 10000);
  let best = 0;
  for (let i = 1; i < 3; i++) if (p[i] > p[best]) best = i;
  return {p: p4, tier: LABELS[best]};
}

// 初始化控件
const kwSel = document.getElementById("kw");
DATA.kws.forEach(k => { const o = document.createElement("option"); o.value = k; o.textContent = k; kwSel.appendChild(o); });
kwSel.value = "AI绘画";
const hourSel = document.getElementById("hour");
for (let h = 0; h < 24; h++) { const o = document.createElement("option"); o.value = h; o.textContent = String(h).padStart(2,"0") + ":00"; hourSel.appendChild(o); }
hourSel.value = 20;
const hasPriorSel = document.getElementById("has_prior");
const pnWrap = document.getElementById("pnWrap");
function syncPrior(){ pnWrap.style.display = hasPriorSel.value === "1" ? "" : "none"; }
hasPriorSel.addEventListener("change", syncPrior);
syncPrior();

function readForm(){
  return {
    title: document.getElementById("title").value,
    kw: kwSel.value,
    is_video: +document.getElementById("is_video").value,
    hour: +hourSel.value,
    is_weekend: +document.getElementById("is_weekend").value,
    has_prior: +hasPriorSel.value,
    prior_n: +document.getElementById("prior_n").value || 1
  };
}

function render(){
  const inp = readForm();
  const r = predict(inp);
  const tierIdx = LABELS.indexOf(r.tier);
  const tierBox = document.getElementById("tierBox");
  tierBox.className = "tier " + ["low","mid","high"][tierIdx];
  document.getElementById("tierVal").textContent = r.tier;
  const fills = ["fillLow","fillMid","fillHigh"], pcts = ["pctLow","pctMid","pctHigh"];
  r.p.forEach((v, i) => {
    document.getElementById(fills[i]).style.width = Math.round(v * 100) + "%";
    document.getElementById(pcts[i]).textContent = (v * 100).toFixed(1) + "%";
  });
  const known = inp.kw in DATA.kw_col;
  const parts = [];
  parts.push((inp.is_video ? "视频" : "图文") + "、" + String(inp.hour).padStart(2,"0") + "点、" + (inp.is_weekend ? "周末" : "工作日"));
  parts.push(inp.has_prior ? ("有历史作品 " + Math.max(1, Math.min(inp.prior_n || 1, 13)) + " 篇") : "无历史作品");
  parts.push(known ? ("题材「" + inp.kw + "」" ) : ("题材「" + inp.kw + "」未在 36 个采集题材内，按未知题材处理"));
  document.getElementById("ctxNote").textContent = "本次输入：" + parts.join("；") + "。";
  history.replaceState(null, "", "?kw=" + encodeURIComponent(inp.kw) + "&v=" + inp.is_video + "&h=" + inp.hour + "&w=" + inp.is_weekend + "&p=" + inp.has_prior + "&n=" + (inp.prior_n || 1));
}

document.getElementById("go").addEventListener("click", render);
document.getElementById("reset").addEventListener("click", () => {
  document.getElementById("title").value = "";
  kwSel.value = "AI绘画";
  document.getElementById("is_video").value = "0";
  hourSel.value = 20;
  document.getElementById("is_weekend").value = "1";
  hasPriorSel.value = "1";
  document.getElementById("prior_n").value = 3;
  syncPrior();
  render();
});
["kw","is_video","hour","is_weekend","has_prior","prior_n"].forEach(id => {
  document.getElementById(id).addEventListener("change", render);
});
document.getElementById("title").addEventListener("keydown", e => { if (e.key === "Enter") render(); });

// URL 参数回填（便于分享某个输入）
(function initFromQuery(){
  const q = new URLSearchParams(location.search);
  if (q.get("kw") && DATA.kws.includes(q.get("kw"))) kwSel.value = q.get("kw");
  if (q.has("v")) document.getElementById("is_video").value = String(+q.get("v"));
  if (q.has("h")) hourSel.value = Math.max(0, Math.min(23, +q.get("h")));
  if (q.has("w")) document.getElementById("is_weekend").value = String(+q.get("w"));
  if (q.has("p")) hasPriorSel.value = String(+q.get("p") || 0);
  if (q.has("n")) document.getElementById("prior_n").value = Math.max(1, Math.min(13, +q.get("n") || 1));
  syncPrior();
  render();
})();
</script>
</body>
</html>
"""


def main():
    out_dir = os.path.join(ROOT, "docs")
    os.makedirs(out_dir, exist_ok=True)
    html = HTML.replace("__DATA__", json.dumps(DATA, ensure_ascii=False))
    path = os.path.join(out_dir, "index.html")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    # 同步一份权重 JSON 供外部脚本/校验使用（与页面内嵌一致）
    with open(os.path.join(out_dir, "ctx_only_weights.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(DATA, f, ensure_ascii=False, indent=1)
    print("wrote", path, len(html), "bytes")


if __name__ == "__main__":
    main()
