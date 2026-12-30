# -*- coding: utf-8 -*-
"""交互演示：用与报告同口径的模型做「标题档位排序」直观演示。

运行：
    python demo/app.py --open        # http://127.0.0.1:8780/

说明（也是页面上写的口径）：
  - 模型来自 demo/demo_bundle.joblib，由 src/export_demo.py 导出；
    导出脚本会断言两个模型在锁死测试集上的 Macro-F1 与 outputs/test_metrics.csv 一致。
  - 页面并排给出 ctx_text（吃标题）与 ctx_only（不吃标题）两个模型的概率，用来复现
    「文本在时间外没有稳定增量」的诚实结论；评测默认建议是「仅上下文」。
"""
import argparse
import json
import math
import os
import socket
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import joblib
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

from common import CTX_NUM_COLS, LABELS  # noqa: E402

BUNDLE = joblib.load(os.path.join(HERE, "demo_bundle.joblib"))
MODELS = BUNDLE["models"]
META = BUNDLE["meta"]
REPORT = BUNDLE["report"]
KWS = BUNDLE["kws"]
MAX_TITLE = 32  # 训练集标题最长 32 字，超长截断，避免线性外推


def predict_one(title, kw, is_video, hour, is_weekend, has_prior, prior_n):
    t = str(title).strip()
    truncated = len(t) > MAX_TITLE
    t_model = t[:MAX_TITLE]
    hour = int(hour) % 24
    is_video = 1 if int(is_video) else 0
    is_weekend = 1 if int(is_weekend) else 0
    has_prior = 1 if int(has_prior) else 0
    prior_n = max(1, min(int(prior_n or 1), 13)) if has_prior else 0
    row = {
        "title": t_model,
        "kw": kw if kw in KWS else "__UNSEEN__",
        "is_video": float(is_video),
        "hour_sin": math.sin(2 * math.pi * hour / 24),
        "hour_cos": math.cos(2 * math.pi * hour / 24),
        "is_weekend": float(is_weekend),
        "author_has_prior": float(has_prior),
        "author_prior_n_log": math.log1p(prior_n) if has_prior else 0.0,
        "author_prior_med": float(META["prior_med_default"]),
    }
    X = pd.DataFrame([row])[["title", "kw"] + CTX_NUM_COLS]
    out = {}
    for key in ["ctx_text", "ctx_only"]:
        p = MODELS[key].predict_proba(X)[0]
        out[key] = {
            "p": {LABELS[i]: round(float(p[i]), 4) for i in range(3)},
            "tier": LABELS[int(p.argmax())],
            "C": REPORT[key]["C"],
            "test_macro_f1": REPORT[key]["test_macro_f1"],
        }
    return {"ok": True, "preds": out, "truncated": truncated, "len": len(t), "kw_seen": kw in KWS}


PAGE_PATH = os.path.join(HERE, "index.html")


class Handler(BaseHTTPRequestHandler):
    server_version = "xhs-demo/1.0"

    def log_message(self, fmt, *args):
        pass

    def _send(self, body: bytes, ctype: str, code: int = 200):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200):
        self._send(json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", code)

    def do_GET(self):
        try:
            path = self.path.split("?")[0]
            if path in ("/", "/index.html"):
                with open(PAGE_PATH, "rb") as f:
                    self._send(f.read(), "text/html; charset=utf-8")
            elif path == "/api/meta":
                self._json({"kws": KWS, "report": REPORT, "meta": META})
            else:
                self._json({"ok": False, "error": "not found"}, 404)
        except Exception:
            self._json({"ok": False, "error": "server error"}, 500)

    def do_POST(self):
        try:
            if self.path.split("?")[0] != "/api/predict":
                self._json({"ok": False, "error": "not found"}, 404)
                return
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > 65536:
                self._json({"ok": False, "error": "bad request"}, 400)
                return
            payload = json.loads(self.rfile.read(n).decode("utf-8"))
            title = str(payload.get("title", "")).strip()
            if not title:
                self._json({"ok": False, "error": "标题不能为空"}, 400)
                return
            if len(title) > 120:
                title = title[:120]
            res = predict_one(title, payload.get("kw", ""), payload.get("is_video", 0), payload.get("hour", 20),
                              payload.get("is_weekend", 0), payload.get("has_prior", 0), payload.get("prior_n", 1))
            self._json(res)
        except Exception:
            self._json({"ok": False, "error": "server error"}, 500)


class LocalServer(ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True


LOGDIR = os.path.join(HERE, "logs")
PIDFILE = os.path.join(LOGDIR, "server.pid")


def _ensure_streams():
    """用 pythonw 后台运行时没有控制台，sys.stdout/stderr 为 None：改写到 demo/logs/server.log。"""
    if sys.stdout is not None and sys.stderr is not None:
        return
    os.makedirs(LOGDIR, exist_ok=True)
    logf = open(os.path.join(LOGDIR, "server.log"), "a", encoding="utf-8", buffering=1)
    if sys.stdout is None:
        sys.stdout = logf
    if sys.stderr is None:
        sys.stderr = logf


def _lan_ip():
    """取本机局域网 IP（仅用于打印提示，不发包）。"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
        finally:
            s.close()
    except OSError:
        return ""


def main():
    _ensure_streams()
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8780)
    ap.add_argument("--host", default="0.0.0.0",
                    help="监听地址；默认 0.0.0.0 允许同一局域网访问，本机请用 127.0.0.1 打开")
    ap.add_argument("--open", action="store_true")
    args = ap.parse_args()
    url = f"http://127.0.0.1:{args.port}/"
    lan = _lan_ip()
    try:
        srv = LocalServer((args.host, args.port), Handler)
    except OSError:
        print(f"端口 {args.port} 已被占用：演示可能已在运行 -> {url}", flush=True)
        if args.open:
            webbrowser.open(url)
        return
    os.makedirs(LOGDIR, exist_ok=True)
    with open(PIDFILE, "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))
    lan_note = f" 局域网 http://{lan}:{args.port}/" if (lan and args.host in ("0.0.0.0", "")) else ""
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] demo running at {url}{lan_note} pid={os.getpid()}", flush=True)
    if args.open:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        try:
            if open(PIDFILE, encoding="utf-8").read().strip() == str(os.getpid()):
                os.remove(PIDFILE)
        except OSError:
            pass


if __name__ == "__main__":
    main()
