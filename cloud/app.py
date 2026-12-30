# -*- coding: utf-8 -*-
"""云端版演示服务：与 demo/app.py 同一套页面与口径，只把推理换成纯 Python（不依赖 sklearn/pandas）。

本地运行：python cloud/app.py               # 默认 127.0.0.1:8780
线上运行：由平台注入 PORT，监听 0.0.0.0:$PORT
"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from engine import Engine  # noqa: E402

ENG = Engine(os.path.join(HERE, "model_weights.json"))
PAGE_PATH = os.path.join(HERE, "index.html")


class Handler(BaseHTTPRequestHandler):
    server_version = "xhs-demo-cloud/1.0"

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
                self._json({"kws": ENG.w["kws"], "report": ENG.report, "meta": ENG.meta})
            elif path == "/healthz":
                self._json({"ok": True})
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
            res = ENG.predict_one(title, payload.get("kw", ""), payload.get("is_video", 0), payload.get("hour", 20),
                                  payload.get("is_weekend", 0), payload.get("has_prior", 0), payload.get("prior_n", 1))
            self._json(res)
        except Exception:
            self._json({"ok": False, "error": "server error"}, 500)


class Server(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    port = int(os.environ.get("PORT") or os.environ.get("XHS_PORT") or 8780)
    host = "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1"
    srv = Server((host, port), Handler)
    print(f"cloud demo listening on http://{host}:{port}/", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
