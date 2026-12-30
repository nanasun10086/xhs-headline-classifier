# -*- coding: utf-8 -*-
"""20 条盲测工具（本地网页，上机即用）。

流程（每条样本两阶段，服务端记录时间戳）：
  阶段 1：只看标题 + 题材/形式/日期，纯人工盲判 低/中/高（JS 计时）；
  阶段 2：展示模型建议（预测档位 + 三档概率），人工可维持或改判（JS 计时）。

运行：
    python src/blind_test.py          # http://127.0.0.1:8771/
    python src/blind_test.py --open
    python src/blind_test.py --log D:/tmp/test.jsonl   # 测试用，不污染正式日志

凭证：
    每次点击落盘到 blind/blind_log.jsonl（服务端时间 server_ts + 客户端计时 client_ms）
    页面「下载凭证 CSV」→ GET /blind_evidence.csv（含标题、两次判断、耗时、时间戳、模型建议）
    完成后请对页面汇总区截图，与 CSV 一并作为原始凭证留存。
"""
import argparse
import csv
import io
import json
import os
import sys
import threading
import time
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BLIND_DIR, DATA_DIR, LABELS  # noqa: E402

PORT = 8771
SAMPLES_PATH = os.path.join(DATA_DIR, "blind_samples.json")
KEY_PATH = os.path.join(BLIND_DIR, "blind_key.json")
DEFAULT_LOG = os.path.join(BLIND_DIR, "blind_log.jsonl")
LOG_PATH = DEFAULT_LOG
_LOCK = threading.Lock()


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _read_log():
    rows = []
    if os.path.exists(LOG_PATH):
        with open(LOG_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    return rows


def _state():
    rows = _read_log()
    st = {}
    for r in rows:
        st.setdefault(r["blind_id"], {})[f"stage{r['stage']}"] = r
    return st


def _evidence_csv():
    samples = {s["blind_id"]: s for s in _load_json(SAMPLES_PATH)}
    key = _load_json(KEY_PATH)
    st = _state()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["blind_id", "title", "kw", "is_video", "stage1_choice", "stage1_elapsed_s", "stage1_ts",
                "model_pred", "model_p_high", "stage2_choice", "stage2_elapsed_s", "stage2_ts"])
    for bid in sorted(samples):
        s = samples[bid]
        k = key.get(bid, {})
        a, b = st.get(bid, {}).get("stage1", {}), st.get(bid, {}).get("stage2", {})
        w.writerow([bid, s["title"], s["kw"], s["is_video"],
                    a.get("choice", ""), round(a.get("client_ms", 0) / 1000, 2), a.get("server_ts", ""),
                    k.get("pred_tier", ""), k.get("p_高", ""),
                    b.get("choice", ""), round(b.get("client_ms", 0) / 1000, 2), b.get("server_ts", "")])
    return "\ufeff" + buf.getvalue()


PAGE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>20 条盲测 · 爆款标题预测</title>
<style>
  :root{
    --bg:#f4f6fa; --card:#fff; --ink:#1a1f2c; --ink2:#55607a; --ink3:#8b92a6; --line:#e4e8f1;
    --red:#e0384f; --red-soft:#fff1f3; --blue:#3457d5; --blue-soft:#eef2ff;
    --green:#1f8a5b; --green-soft:#eaf7f0; --amber:#b46a00; --amber-soft:#fff6e6;
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--ink);
    font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei","Noto Sans CJK SC",sans-serif;
    font-size:15px;line-height:1.65;min-height:100vh}
  .wrap{max-width:820px;margin:0 auto;padding:26px 20px 60px}
  .top{display:flex;align-items:center;gap:10px;font-size:13px;color:var(--ink3)}
  .top .dot{width:8px;height:8px;border-radius:50%;background:var(--red)}
  .progress{display:flex;align-items:center;gap:12px;margin:18px 0 14px}
  .bar{flex:1;height:6px;background:#e7eaf2;border-radius:99px;overflow:hidden}
  .bar i{display:block;height:100%;width:0;background:linear-gradient(90deg,#f06078,#d92d4c);transition:width .25s}
  .pnum{font-size:13px;color:var(--ink2);font-variant-numeric:tabular-nums;white-space:nowrap}
  .card{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:24px 26px;
    box-shadow:0 1px 2px rgba(20,25,45,.04),0 10px 28px rgba(20,25,45,.05)}
  .ctx{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px}
  .tag{font-size:12px;color:var(--ink2);background:#f2f4f9;border:1px solid var(--line);border-radius:99px;padding:2px 10px}
  .title{font-size:26px;font-weight:800;line-height:1.45;letter-spacing:-.01em;word-break:break-word;margin:4px 0 6px}
  .ask{color:var(--ink2);font-size:14px;margin:0 0 16px}
  .hintbox{display:none;margin:18px 0 4px;border:1px solid #dbe2f6;background:var(--blue-soft);border-radius:14px;padding:14px 16px}
  .hintbox .h{font-size:12.5px;color:var(--blue);letter-spacing:.04em;font-weight:700;margin-bottom:6px}
  .hintrow{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap}
  .hintrow .big{font-size:22px;font-weight:800;color:var(--blue)}
  .hintrow .sub{color:var(--ink2);font-size:13.5px}
  .probs{display:flex;gap:6px;margin-top:10px}
  .pbar{flex:1;height:8px;border-radius:99px;background:#e8ebf4;position:relative;overflow:hidden}
  .pbar i{position:absolute;left:0;top:0;bottom:0;border-radius:99px}
  .plabels{display:flex;gap:6px;margin-top:4px;font-size:12px;color:var(--ink3)}
  .plabels span{flex:1}
  .btns{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-top:18px}
  .opt{appearance:none;cursor:pointer;border:1.5px solid var(--line);background:#fff;border-radius:14px;
    padding:16px 8px;font:inherit;font-weight:700;font-size:17px;color:var(--ink);transition:all .12s}
  .opt small{display:block;font-weight:400;font-size:12px;color:var(--ink3);margin-top:2px}
  .opt:hover{border-color:#f3a6b2;background:var(--red-soft)}
  .opt.sel{border-color:var(--red);background:var(--red-soft);color:var(--red)}
  .opt:disabled{opacity:.45;cursor:default}
  .stage-tag{display:inline-block;font-size:12px;font-weight:700;border-radius:8px;padding:2px 9px;margin-right:8px}
  .s1{background:var(--red-soft);color:var(--red)}
  .s2{background:var(--blue-soft);color:var(--blue)}
  .note{color:var(--ink3);font-size:12.5px;margin-top:14px}
  .timer{margin-left:auto;font-size:12.5px;color:var(--ink3);font-variant-numeric:tabular-nums}
  .rowhead{display:flex;align-items:center;gap:8px;margin-bottom:8px}
  .done-card{padding:30px 28px}
  .done-card h2{margin:0 0 6px;font-size:24px}
  .sumgrid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin:18px 0}
  .sum{border:1px solid var(--line);border-radius:14px;padding:12px 14px;background:#fbfcfe}
  .sum .n{font-size:24px;font-weight:800;font-variant-numeric:tabular-nums}
  .sum .t{font-size:12px;color:var(--ink3)}
  .btnrow{display:flex;gap:10px;flex-wrap:wrap;margin-top:16px}
  .btn{display:inline-block;text-decoration:none;border-radius:12px;padding:10px 18px;font-weight:700;font-size:14px;
    color:#fff;background:linear-gradient(180deg,#f04a64,#de3050);border:0;cursor:pointer}
  .btn.ghost{background:#fff;color:var(--ink);border:1.5px solid var(--line)}
  .msg{color:var(--ink3);font-size:13px;margin-top:12px;min-height:20px}
  @media (max-width:600px){.title{font-size:21px}.btns{grid-template-columns:1fr}}
</style>
</head>
<body>
<div class="wrap">
  <div class="top"><span class="dot"></span><b style="color:#1a1f2c">爆款标题预测 · 20 条盲测</b><span>· 本地记录，数据不出本机</span></div>
  <div class="progress"><div class="pnum" id="pnum">加载中…</div><div class="bar"><i id="barfill"></i></div><span class="timer" id="timer"></span></div>
  <div id="app"></div>
  <div class="note" id="footnote">阶段 1 只看标题独立判断；阶段 2 看完模型建议后再给最终判断。两次都不查资料、不搜索。</div>
</div>

<script>
var SAMPLES = null, KEY = null, STATE = {};
var stage = 1, cur = null, t0 = 0, tick = null;
var PHASE1 = {}, PHASE2 = {};  // 本地暂存，仅用于阶段判断

function $(id){ return document.getElementById(id); }
function esc(s){ return String(s).replace(/[&<>"']/g, function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];}); }
function fmt(ms){ var s = Math.max(0, ms/1000); return s.toFixed(1) + ' s'; }

function startTimer(){
  t0 = performance.now();
  clearInterval(tick);
  tick = setInterval(function(){ $('timer').textContent = '本条用时 ' + fmt(performance.now()-t0); }, 100);
}
function stopTimer(){ clearInterval(tick); return Math.round(performance.now()-t0); }

function load(){
  Promise.all([
    fetch('/api/samples').then(function(r){return r.json();}),
    fetch('/api/state').then(function(r){return r.json();})
  ]).then(function(res){
    SAMPLES = res[0].samples; KEY = res[0]; STATE = res[1].state || {};
    // 给题目固定顺序（B01..B20）
    next();
  });
}

function doneCount(){
  var n = 0;
  SAMPLES.forEach(function(s){ if (STATE[s.blind_id] && STATE[s.blind_id].stage2) n++; });
  return n;
}

function progress(){
  var n = doneCount();
  $('pnum').textContent = '第 ' + Math.min(n+1, 20) + ' / 20 条';
  $('barfill').style.width = (n/20*100) + '%';
}

function next(){
  progress();
  var todo = SAMPLES.find(function(s){ return !(STATE[s.blind_id] && STATE[s.blind_id].stage2); });
  if (!todo) return finish();
  cur = todo;
  if (!(STATE[cur.blind_id] && STATE[cur.blind_id].stage1)) { stage = 1; renderStage1(); }
  else { stage = 2; renderStage2(STATE[cur.blind_id].stage1.choice); }
}

function ctxTags(s){
  return '<div class="ctx"><span class="tag">题材 · ' + esc(s.kw) + '</span><span class="tag">' +
    (s.is_video === 1 ? '视频' : '图文') + '</span><span class="tag">发布于 ' + esc(s.pub_date) + '</span></div>';
}

function optButtons(handler){
  var labels = [['低', '同题材里垫底或靠后'], ['中', '中不溜'], ['高', '同题材里排前 1/3']];
  return labels.map(function(x){
    return '<button class="opt" data-v="' + x[0] + '">' + x[0] + '<small>' + x[1] + '</small></button>';
  }).join('');
}
function bindOpts(handler){
  document.querySelectorAll('.opt').forEach(function(b){
    b.addEventListener('click', function(){ handler(b.getAttribute('data-v')); });
  });
}

function renderStage1(){
  $('app').innerHTML =
    '<div class="card">' +
      '<div class="rowhead"><span class="stage-tag s1">阶段 1 · 纯人工盲判</span><span style="color:var(--ink3);font-size:12.5px">' + cur.blind_id + '</span></div>' +
      ctxTags(cur) +
      '<div class="title">' + esc(cur.title) + '</div>' +
      '<p class="ask">只看标题，猜这篇笔记在<b>同题材</b>里的互动表现能进哪一档？</p>' +
      '<div class="btns" id="opts">' + optButtons() + '</div>' +
    '</div>';
  bindOpts(function(v){ submitStage(1, v); });
  startTimer();
}

function renderStage2(firstChoice){
  fetch('/api/hint?blind_id=' + encodeURIComponent(cur.blind_id)).then(function(r){return r.json();}).then(function(h){
    var p = h.probs || { '低': 0, '中': 0, '高': 0 };
    $('app').innerHTML =
      '<div class="card">' +
        '<div class="rowhead"><span class="stage-tag s2">阶段 2 · 参考模型建议后重判</span><span style="color:var(--ink3);font-size:12.5px">' + cur.blind_id + '</span></div>' +
        ctxTags(cur) +
        '<div class="title">' + esc(cur.title) + '</div>' +
        '<div style="font-size:13px;color:var(--ink3)">你的第一判断：<b style="color:var(--ink)">' + firstChoice + '</b></div>' +
        '<div class="hintbox" style="display:block">' +
          '<div class="h">模型建议</div>' +
          '<div class="hintrow"><span class="big">预测：' + h.pred_tier + '档</span>' +
          '<span class="sub">三档概率：低 ' + Math.round(p['低']*100) + '% · 中 ' + Math.round(p['中']*100) + '% · 高 ' + Math.round(p['高']*100) + '%</span></div>' +
          '<div class="probs">' +
            '<div class="pbar"><i style="width:' + (p['低']*100) + '%;background:#c9d0de"></i></div>' +
            '<div class="pbar"><i style="width:' + (p['中']*100) + '%;background:#f2b33d"></i></div>' +
            '<div class="pbar"><i style="width:' + (p['高']*100) + '%;background:#ee4a63"></i></div>' +
          '</div>' +
          '<div class="plabels"><span>低</span><span>中</span><span>高</span></div>' +
        '</div>' +
        '<p class="ask" style="margin-top:14px">看完模型建议，你的最终判断是？（可以坚持原判，也可以改判）</p>' +
        '<div class="btns" id="opts">' + optButtons() + '</div>' +
      '</div>';
    document.querySelectorAll('.opt').forEach(function(b){
      if (b.getAttribute('data-v') === firstChoice) b.classList.add('sel');
    });
    bindOpts(function(v){ submitStage(2, v); });
    startTimer();
  });
}

function submitStage(stageNo, choice){
  var ms = stopTimer();
  document.querySelectorAll('.opt').forEach(function(b){ b.disabled = true; });
  fetch('/api/record', { method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({ blind_id: cur.blind_id, stage: stageNo, choice: choice, client_ms: ms })
  }).then(function(r){return r.json();}).then(function(res){
    if (!res.ok) throw new Error(res.error || '记录失败');
    STATE[cur.blind_id] = STATE[cur.blind_id] || {};
    STATE[cur.blind_id]['stage' + stageNo] = { choice: choice, client_ms: ms };
    if (stageNo === 1) { stage = 2; renderStage2(choice); }
    else { TIMES.push({ id: cur.blind_id, ms: ms, stage: stageNo }); next(); }
  }).catch(function(e){ alert('保存失败：' + e.message); location.reload(); });
}
var TIMES = [];

function finish(){
  $('timer').textContent = '';
  $('pnum').textContent = '第 20 / 20 条';
  $('barfill').style.width = '100%';
  fetch('/api/state').then(function(r){return r.json();}).then(function(res){
    var st = res.state || {};
    var t1 = 0, t2 = 0, n = 0;
    Object.keys(st).forEach(function(k){
      if (st[k].stage1) t1 += st[k].stage1.client_ms;
      if (st[k].stage2) { t2 += st[k].stage2.client_ms; n++; }
    });
    $('app').innerHTML =
      '<div class="card done-card">' +
        '<h2>20 条盲测已完成</h2>' +
        '<p style="color:var(--ink2);margin:0">两阶段记录已按时间戳保存到本机（blind/blind_log.jsonl）。请截图本页，并下载凭证 CSV 一起留存。</p>' +
        '<div class="sumgrid">' +
          '<div class="sum"><div class="n">' + (t1/1000/20).toFixed(1) + ' s</div><div class="t">阶段 1 平均每条</div></div>' +
          '<div class="sum"><div class="n">' + (t2/1000/20).toFixed(1) + ' s</div><div class="t">阶段 2 平均每条</div></div>' +
          '<div class="sum"><div class="n">' + ((t1+t2)/1000/60).toFixed(1) + ' 分</div><div class="t">总耗时</div></div>' +
        '</div>' +
        '<div class="btnrow">' +
          '<a class="btn" href="/blind_evidence.csv" download="20条盲测原始凭证.csv">下载凭证 CSV</a>' +
          '<a class="btn ghost" href="/api/timeline">查看原始时间线 JSON</a>' +
        '</div>' +
        '<p class="msg">下一步：在终端运行 python src/analyze_blind.py 生成盲测对照结果。</p>' +
      '</div>';
    $('footnote').style.display = 'none';
  });
}

load();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    server_version = "BlindTest/1.0"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionAbortedError):
            pass

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        try:
            if path in ("/", "/index.html"):
                self._send(200, PAGE, "text/html; charset=utf-8")
            elif path == "/api/samples":
                samples = _load_json(SAMPLES_PATH)
                # 不下发标签与模型建议
                safe = [{"blind_id": s["blind_id"], "title": s["title"], "kw": s["kw"],
                         "is_video": s["is_video"], "pub_date": s["pub_date"]} for s in samples]
                self._json({"ok": True, "samples": safe})
            elif path == "/api/state":
                self._json({"ok": True, "state": _state()})
            elif path == "/api/hint":
                q = self.path.split("?", 1)[1] if "?" in self.path else ""
                params = dict(p.split("=", 1) for p in q.split("&") if "=" in p)
                import urllib.parse
                bid = urllib.parse.unquote(params.get("blind_id", ""))
                st = _state()
                if "stage1" not in st.get(bid, {}):
                    self._json({"ok": False, "error": "请先完成阶段 1 盲判"}, 403)
                    return
                key = _load_json(KEY_PATH).get(bid)
                if not key:
                    self._json({"ok": False, "error": "no key"}, 404)
                    return
                self._json({"ok": True, "pred_tier": key["pred_tier"],
                            "probs": {"低": key["p_低"], "中": key["p_中"], "高": key["p_高"]},
                            "p_high": key["p_高"]})
            elif path == "/blind_evidence.csv":
                self._send(200, _evidence_csv(), "text/csv; charset=utf-8")
            elif path == "/api/timeline":
                self._json({"ok": True, "log": _read_log()})
            else:
                self._json({"ok": False, "error": "not found"}, 404)
        except Exception as e:  # noqa: BLE001
            self._json({"ok": False, "error": str(e)}, 500)

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path != "/api/record":
            self._json({"ok": False, "error": "not found"}, 404)
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(n).decode("utf-8"))
            bid, stage_no = str(payload.get("blind_id")), int(payload.get("stage"))
            choice = str(payload.get("choice"))
            if choice not in LABELS or stage_no not in (1, 2):
                self._json({"ok": False, "error": "bad payload"}, 400)
                return
            with _LOCK:
                st = _state()
                if stage_no == 2 and "stage1" not in st.get(bid, {}):
                    self._json({"ok": False, "error": "先完成阶段 1"}, 400)
                    return
                if f"stage{stage_no}" in st.get(bid, {}):
                    self._json({"ok": True, "dup": True})
                    return
                rec = {"blind_id": bid, "stage": stage_no, "choice": choice,
                       "client_ms": int(payload.get("client_ms") or 0),
                       "client_ts": payload.get("client_ts") or _now(),
                       "server_ts": _now(), "server_epoch": round(time.time(), 3)}
                os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
                with open(LOG_PATH, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                with open(os.path.join(BLIND_DIR, "blind_evidence.csv"), "w", encoding="utf-8-sig", newline="") as f:
                    f.write(_evidence_csv().lstrip("\ufeff"))
            self._json({"ok": True, "record": rec})
        except Exception as e:  # noqa: BLE001
            self._json({"ok": False, "error": str(e)}, 500)


class LocalServer(ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True


def main():
    global LOG_PATH
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--open", action="store_true")
    ap.add_argument("--log", default=DEFAULT_LOG)
    a = ap.parse_args()
    LOG_PATH = a.log
    for p in (SAMPLES_PATH, KEY_PATH):
        if not os.path.exists(p):
            print("缺少文件：", p, "（请先运行 python src/evaluate.py）")
            sys.exit(1)
    url = f"http://127.0.0.1:{a.port}/"
    try:
        httpd = LocalServer(("127.0.0.1", a.port), Handler)
    except OSError:
        print("服务已在运行：", url)
        if a.open:
            webbrowser.open(url)
        return
    print("=" * 52)
    print("  20 条盲测工具已启动")
    print("  浏览器打开:", url)
    print("  日志文件:", LOG_PATH)
    print("  完成后请截图，并下载凭证 CSV；再运行 python src/analyze_blind.py")
    print("=" * 52)
    if a.open:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
