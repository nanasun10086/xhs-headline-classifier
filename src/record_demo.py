# -*- coding: utf-8 -*-
"""录制 45–60 秒实机演示短片：用 Edge(CDP) 真实操作本地演示页，抓帧后编码为 MP4。

前置：本地演示服务已启动（python demo/app.py，默认 127.0.0.1:8780）。
用法：
  python src/record_demo.py            # 录制成片 report/实机演示_爆款标题预测_50s.mp4
  python src/record_demo.py --probe    # 只探测布局，输出截图到 %TEMP%/rec_probe
"""
import base64
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

import websocket  # websocket-client

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
PAGE_URL = "http://127.0.0.1:8780/"
PORT = 9333
VIEW_W, VIEW_H = 1280, 720

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT_MP4 = os.path.join(REPO, "report", "实机演示_爆款标题预测_50s.mp4")

TITLE1 = "我用AI做了30天小红书封面，这5个提示词真的能抄"
TITLE3 = "5个提示词拯救你免于AI味PPT的审美霸凌"

OVERLAY_JS = r"""
(function(){
  if (window.__recReady) return true;
  var css = document.createElement('style');
  css.textContent = '#__cur{position:fixed;left:0;top:0;width:22px;height:22px;z-index:99999;pointer-events:none;'
    + 'transition:transform .14s cubic-bezier(.2,.8,.2,1);will-change:transform;filter:drop-shadow(0 1px 2px rgba(0,0,0,.35));}'
    + '#__cap{position:fixed;left:50%;bottom:16px;transform:translateX(-50%);background:rgba(17,24,39,.9);color:#fff;'
    + 'font-size:16px;font-weight:600;padding:9px 20px;border-radius:22px;z-index:99998;pointer-events:none;'
    + 'box-shadow:0 6px 18px rgba(0,0,0,.25);max-width:92%;text-align:center;letter-spacing:.3px;'
    + 'font-family:"Microsoft YaHei","PingFang SC",sans-serif;line-height:1.45;}'
    + '#__badge{position:fixed;right:14px;top:12px;background:#c23434;color:#fff;font-size:12.5px;font-weight:700;'
    + 'padding:5px 11px;border-radius:14px;z-index:99997;pointer-events:none;letter-spacing:.5px;'
    + 'font-family:"Microsoft YaHei",sans-serif;box-shadow:0 2px 8px rgba(0,0,0,.18);}';
  document.head.appendChild(css);

  var c = document.createElement('div'); c.id = '__cur';
  c.innerHTML = '<svg width="22" height="22" viewBox="0 0 22 22"><path d="M3 2 L3 17.2 L7.4 13.2 L10.4 19.6 L12.9 18.4 L9.9 12.1 L16.2 12.1 Z" fill="#fff" stroke="#111" stroke-width="1.5" stroke-linejoin="round"/></svg>';
  document.body.appendChild(c);

  var b = document.createElement('div'); b.id = '__badge'; b.textContent = '实机演示 · 第十二组';
  document.body.appendChild(b);

  var d = document.createElement('div'); d.id = '__cap'; d.style.display = 'none';
  document.body.appendChild(d);

  window.__curMove = function(x, y, down){
    c.style.transform = 'translate(' + x + 'px,' + y + 'px) scale(' + (down ? 0.86 : 1) + ')';
  };
  window.__cap = function(t){
    if (!t) { d.style.display = 'none'; return; }
    d.innerHTML = t; d.style.display = 'block';
  };
  var raf = null;
  window.__scrollTo = function(y, dur){
    if (raf) cancelAnimationFrame(raf);
    var sy = window.scrollY, dy = y - sy, t0 = performance.now();
    dur = dur || 650;
    if (Math.abs(dy) < 2) { window.scrollTo(0, y); return; }
    function step(now){
      var p = Math.min(1, (now - t0) / dur);
      p = p < .5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
      window.scrollTo(0, sy + dy * p);
      if (p < 1) raf = requestAnimationFrame(step);
    }
    raf = requestAnimationFrame(step);
  };
  window.__endCard = function(show){
    var e = document.getElementById('__end');
    if (show) {
      if (!e) {
        e = document.createElement('div'); e.id = '__end';
        e.style.cssText = 'position:fixed;inset:0;background:#f6f7fb;z-index:99990;display:flex;'
          + 'flex-direction:column;align-items:center;justify-content:center;gap:16px;text-align:center;padding:40px;'
          + 'font-family:"Microsoft YaHei","PingFang SC",sans-serif;';
        e.innerHTML = '<div style="font-size:15px;color:#5b6474;letter-spacing:1.5px">第十二组 · 小红书爆款标题预测分类器</div>'
          + '<div style="font-size:36px;font-weight:800;color:#171b26">仅限小范围试用 · 辅助初筛</div>'
          + '<div style="font-size:20px;color:#2f5bd3;font-weight:700">只排序、不淘汰任何选题；判「高」必须编辑看封面与选题后拍板</div>'
          + '<div style="font-size:17px;color:#5b6474">在线体验：nanasun10086.github.io/xhs-headline-classifier</div>'
          + '<div style="font-size:14.5px;color:#7b8698">孙娜 · P251012361 ｜ 实机演示 50 秒 ｜ 录入数据均为真实模型实时推理</div>';
        document.body.appendChild(e);
      }
      e.style.display = 'flex';
      if (c) c.style.display = 'none';
    } else if (e) { e.style.display = 'none'; if (c) c.style.display = 'block'; }
  };
  window.__recReady = true;
  return true;
})();
"""


class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=30, suppress_origin=True)
        self.i = 0
        self.lock = threading.Lock()

    def call(self, method, **params):
        with self.lock:
            self.i += 1
            mid = self.i
            self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
            while True:
                msg = json.loads(self.ws.recv())
                if msg.get("id") == mid:
                    if "error" in msg:
                        raise RuntimeError("%s: %s" % (method, msg["error"]))
                    return msg.get("result", {})


def launch():
    prof = os.path.join(tempfile.gettempdir(), "edge_rec_profile")
    if os.path.isdir(prof):
        shutil.rmtree(prof, ignore_errors=True)
    args = [EDGE, "--headless=new", "--remote-debugging-port=%d" % PORT, "--remote-allow-origins=*",
            "--user-data-dir=" + prof, "--window-size=%d,%d" % (VIEW_W, VIEW_H), "--hide-scrollbars",
            "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-gpu",
            "--force-device-scale-factor=1", "--disable-features=Translate,msEdgeTranslate", "about:blank"]
    p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(80):
        try:
            ts = json.load(urllib.request.urlopen("http://127.0.0.1:%d/json" % PORT, timeout=1))
            pages = [t for t in ts if t.get("type") == "page"]
            if pages:
                return p, pages[0]["webSocketDebuggerUrl"]
        except Exception:
            pass
        time.sleep(0.25)
    raise RuntimeError("Edge CDP not ready")


class Recorder:
    def __init__(self, ws_url):
        self.cdp = CDP(ws_url)
        self.t0 = None
        self.frames = []
        self.stop = threading.Event()
        self.capcdp = None
        self.cx, self.cy = 980, 430

    def setup(self):
        c = self.cdp
        c.call("Page.enable")
        c.call("Runtime.enable")
        c.call("Emulation.setDeviceMetricsOverride", width=VIEW_W, height=VIEW_H, deviceScaleFactor=1, mobile=False)
        c.call("Page.navigate", url=PAGE_URL)
        # 等页面与 /api/meta 加载完
        for _ in range(60):
            time.sleep(0.2)
            try:
                ok = self.js("document.readyState==='complete' && !!document.getElementById('kw') && document.getElementById('kw').options.length>10")
                if ok:
                    break
            except Exception:
                pass
        time.sleep(0.8)
        self.js(OVERLAY_JS)
        self.move_to(self.cx, self.cy, dur=0.01)

    # ---------- 基础操作 ----------
    def js(self, expr):
        r = self.cdp.call("Runtime.evaluate", expression=expr, returnByValue=True)
        return r.get("result", {}).get("value")

    def rect(self, sel):
        v = self.js("(function(){var e=document.querySelector(%s);if(!e)return null;var r=e.getBoundingClientRect();"
                    "return JSON.stringify({x:r.x,y:r.y,w:r.width,h:r.height,top:r.top,bottom:r.bottom});})()" % json.dumps(sel))
        return json.loads(v) if v else None

    def cursor(self, x, y, down=False):
        try:
            self.js("window.__curMove(%f,%f,%s)" % (x, y, "true" if down else "false"))
        except Exception:
            pass

    def move_to(self, x, y, dur=0.35, steps=6):
        x0, y0 = self.cx, self.cy
        for i in range(1, steps + 1):
            p = i / steps
            p = p * p * (3 - 2 * p)
            nx, ny = x0 + (x - x0) * p, y0 + (y - y0) * p
            self.cdp.call("Input.dispatchMouseEvent", type="mouseMoved", x=round(nx), y=round(ny))
            self.cursor(round(nx), round(ny))
            time.sleep(dur / steps)
        self.cx, self.cy = x, y

    def click_at(self, x, y, settle=0.06):
        self.cdp.call("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
        self.cursor(x, y, True)
        time.sleep(0.06)
        self.cdp.call("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="left", buttons=1, clickCount=1)
        time.sleep(settle)
        self.cdp.call("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button="left", buttons=0, clickCount=1)
        self.cursor(x, y, False)
        time.sleep(0.08)

    def click_sel(self, sel, settle=0.06):
        r = self.rect(sel)
        assert r, "not found " + sel
        x, y = r["x"] + r["w"] / 2, r["y"] + r["h"] / 2
        self.move_to(x, y, dur=0.32)
        self.click_at(x, y, settle)

    def type_text(self, text, delay=0.055):
        for ch in text:
            self.cdp.call("Input.insertText", text=ch)
            time.sleep(delay + random.uniform(0, 0.035))

    def key_ctrl_a(self):
        for typ in ("rawKeyDown", "keyUp"):
            self.cdp.call("Input.dispatchKeyEvent", type=typ, modifiers=2, key="a", code="KeyA",
                          windowsVirtualKeyCode=65, nativeVirtualKeyCode=65)
        time.sleep(0.08)

    def set_select(self, sel, value):
        self.js("(function(){var e=document.querySelector(%s);e.value=%s;e.dispatchEvent(new Event('change',{bubbles:true}));})()"
                % (json.dumps(sel), json.dumps(str(value))))

    def scroll_to(self, y, dur=0.65):
        self.js("window.__scrollTo(%f,%d)" % (max(0, y), int(dur * 1000)))
        time.sleep(dur + 0.08)

    def scroll_to_el(self, sel, offset=-78, dur=0.65):
        v = self.js("(function(){var e=document.querySelector(%s);if(!e)return -1;return e.getBoundingClientRect().top+window.scrollY;})()" % json.dumps(sel))
        self.scroll_to(v + offset, dur)

    def cap(self, t):
        if self.t0:
            print("%5.1f  cap: %s" % (time.monotonic() - self.t0, t[:26]))
        self.js("window.__cap(%s)" % json.dumps(t) + ";0")

    def wait_until(self, t):
        d = self.t0 + t - time.monotonic()
        if d > 0:
            time.sleep(d)

    # ---------- 抓帧 ----------
    def start_capture(self, ws_url):
        self.capcdp = CDP(ws_url)
        self.stop.clear()

        def loop():
            while not self.stop.is_set():
                ts = time.monotonic()
                try:
                    r = self.capcdp.call("Page.captureScreenshot", format="jpeg", quality=82)
                    self.frames.append((ts, r["data"]))
                except Exception as e:
                    print("capture err:", e)
                time.sleep(0.012)

        self.th = threading.Thread(target=loop, daemon=True)
        self.th.start()

    def stop_capture(self):
        self.stop.set()
        self.th.join(timeout=3)

    # ---------- 剧本 ----------
    def hold(self, sec):
        time.sleep(sec)

    def run(self, total=50.0):
        self.start_capture(self.ws_url)
        time.sleep(0.6)
        self.t0 = time.monotonic()

        # ① 开场：页面顶部
        self.cap("① 打开演示页，输入一条从未见过的新选题（真实模型实时推理）"); self.hold(0.6)
        self.scroll_to(60, 0.45); self.hold(0.15)
        r = self.rect("#title")
        self.move_to(r["x"] + 150, r["y"] + 60, dur=0.45); self.hold(0.1)
        self.click_at(r["x"] + 150, r["y"] + 60); self.hold(0.18)
        self.cap("输入陌生新标题：25 字图文选题"); self.hold(0.15)
        self.type_text(TITLE1, delay=0.055); self.hold(0.45)

        # ② 补齐上下文信息
        self.cap("② 补齐发布前可得的上下文：题材 · 形式 · 时段 · 账号历史"); self.hold(0.3)
        r = self.rect("#kw")
        self.move_to(r["x"] + r["w"] / 2, r["y"] + r["h"] / 2, dur=0.4)
        self.click_at(r["x"] + r["w"] / 2, r["y"] + r["h"] / 2); self.hold(0.15)
        self.set_select("#kw", "AI绘画"); self.hold(0.3)
        for sel in ("#is_video", "#has_prior"):
            rr = self.rect(sel)
            self.move_to(rr["x"] + rr["w"] / 2, rr["y"] + rr["h"] / 2, dur=0.24)
            self.hold(0.16)

        # ③ 点击预测
        self.cap("③ 点击「预测档位」——不到 0.1 秒出结果"); self.hold(0.25)
        rr = self.rect("#go")
        self.move_to(rr["x"] + rr["w"] / 2, rr["y"] + rr["h"] / 2, dur=0.3)
        self.click_at(rr["x"] + rr["w"] / 2, rr["y"] + rr["h"] / 2)
        self.hold(0.4); self.scroll_to_el("#outCard", -70, 0.55); self.hold(0.5)

        # 两模型不一致
        self.cap("输出：左「上下文+文本」判「高」，右「仅上下文」判「中」→ 不一致"); self.hold(0.3)
        rr = self.rect("#res")
        self.move_to(rr["x"] + rr["w"] * 0.78, rr["y"] + rr["h"] * 0.55, dur=0.6); self.hold(0.75)
        self.cap("按评测结论：两模型不一致时以「仅上下文」为准（0.436 vs 0.356）"); self.hold(0.2)
        rr = self.rect("#flag")
        self.move_to(rr["x"] + 260, rr["y"] + 22, dur=0.5); self.hold(0.75)

        # 判断依据
        self.cap("下方是判断依据：模型看到了什么、怎么算出档位、规则从哪来"); self.hold(0.3)
        self.scroll_to_el("#basis", -84, 0.55); self.hold(0.5)
        rr = self.rect("#basis")
        self.move_to(rr["x"] + 260, rr["y"] + 34, dur=0.55); self.hold(0.65)
        self.cap("⑤ 人工复核提示：判「中」只作排序线索，不得据此淘汰"); self.hold(0.2)
        self.scroll_to_el("#flag", -118, 0.5); self.hold(1.25)

        # ④ 示例 C：短标题
        self.cap("④ 换一条陌生短标题（≤12 字）——「即梦，求租会员一天」"); self.hold(0.2)
        self.scroll_to(0, 0.5); self.hold(0.5)
        r = self.rect("#kw")
        self.move_to(r["x"] + r["w"] / 2, r["y"] + r["h"] / 2, dur=0.3)
        self.set_select("#kw", "即梦"); self.hold(0.3)
        ex = self.js("(function(){var b=document.querySelectorAll('.ex')[2].getBoundingClientRect();return JSON.stringify({x:b.x,y:b.y,w:b.width,h:b.height});})()")
        ex = json.loads(ex)
        self.move_to(ex["x"] + ex["w"] / 2, ex["y"] + ex["h"] / 2, dur=0.45)
        self.click_at(ex["x"] + ex["w"] / 2, ex["y"] + ex["h"] / 2)
        self.hold(0.4); self.scroll_to_el("#outCard", -70, 0.55); self.hold(0.55)
        self.cap("短标题：两模型都不给「高」——这是系统性低估，不是它不爆"); self.hold(0.3)
        rr = self.rect("#res")
        self.move_to(rr["x"] + rr["w"] * 0.5, rr["y"] + rr["h"] * 0.5, dur=0.55); self.hold(0.65)
        self.scroll_to_el("#flag", -110, 0.5); self.hold(0.3)
        self.cap("红色风险提示自动弹出：短标题高潜漏报率 0.750 → 人工先判、模型只作参考"); self.hold(1.6)

        # ⑤ 视频标题：过判
        self.cap("⑤ 再试一条 21 字视频选题"); self.hold(0.2)
        self.scroll_to(0, 0.5); self.hold(0.55)
        rr = self.rect("#title")
        self.move_to(rr["x"] + 170, rr["y"] + 50, dur=0.3)
        self.click_at(rr["x"] + 170, rr["y"] + 50); self.hold(0.12)
        self.key_ctrl_a(); self.hold(0.1)
        self.type_text(TITLE3, delay=0.055); self.hold(0.35)
        rr = self.rect("#kw")
        self.move_to(rr["x"] + rr["w"] / 2, rr["y"] + rr["h"] / 2, dur=0.25)
        self.set_select("#kw", "AI做PPT"); self.hold(0.22)
        rr = self.rect("#is_video")
        self.move_to(rr["x"] + rr["w"] / 2, rr["y"] + rr["h"] / 2, dur=0.25)
        self.set_select("#is_video", "1"); self.hold(0.25)
        self.cap("点「预测档位」"); self.hold(0.2)
        rr = self.rect("#go")
        self.move_to(rr["x"] + rr["w"] / 2, rr["y"] + rr["h"] / 2, dur=0.3)
        self.click_at(rr["x"] + rr["w"] / 2, rr["y"] + rr["h"] / 2)
        self.hold(0.4); self.scroll_to_el("#outCard", -70, 0.55); self.hold(0.55)
        self.cap("这次两模型都判「高」——但先别高兴，往下看风险提示"); self.hold(0.3)
        rr = self.rect("#res")
        self.move_to(rr["x"] + rr["w"] * 0.3, rr["y"] + rr["h"] * 0.52, dur=0.5); self.hold(0.5)
        self.scroll_to_el("#flag", -118, 0.5); self.hold(0.3)
        self.cap("视频判「高」易过判：测试误报率 0.561 → 判「高」必须编辑看封面与选题后拍板"); self.hold(1.85)

        # ⑥ 口径页
        self.cap("⑥ 页脚写死口径与边界：不是「爆款概率」，是同题材三档相对位置"); self.hold(0.25)
        self.scroll_to_el("#cmp", -120, 0.6); self.hold(0.55)
        rr = self.rect("#cmp")
        self.move_to(rr["x"] + 320, rr["y"] + 56, dur=0.55); self.hold(0.55)
        self.scroll_to(self.js("document.body.scrollHeight") - VIEW_H - 20, 0.7); self.hold(1.7)

        # 结束卡
        self.cap("")
        self.js("window.__scrollTo(0, 200); window.__endCard(true); 0")
        self.hold(5.4)
        self.stop_capture()

    @property
    def ws_url(self):
        return self._ws_url

    @ws_url.setter
    def ws_url(self, v):
        self._ws_url = v


def encode(frames, t0, dur, out_path, fps=12):
    import imageio_ffmpeg
    import numpy as np
    import cv2

    exe = imageio_ffmpeg.get_ffmpeg_exe()
    frames = sorted(frames, key=lambda x: x[0])
    ts = [f[0] - t0 for f in frames]
    n = int(round(dur * fps))
    cmd = [exe, "-y", "-hide_banner", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (VIEW_W, VIEW_H), "-r", str(fps),
           "-i", "-", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "21",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    j = 0
    last = None
    for k in range(n):
        t = k / fps
        while j + 1 < len(ts) and ts[j + 1] <= t:
            j += 1
        if ts[j] > t + 0.6 and last is not None:
            img = last
        else:
            img = cv2.imdecode(np.frombuffer(base64.b64decode(frames[j][1]), np.uint8), cv2.IMREAD_COLOR)
            if img is None:
                img = last
            elif img.shape[1] != VIEW_W or img.shape[0] != VIEW_H:
                img = cv2.resize(img, (VIEW_W, VIEW_H))
            last = img
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    proc.wait()
    return n / fps


def probe(ws_url):
    out = os.path.join(tempfile.gettempdir(), "rec_probe")
    os.makedirs(out, exist_ok=True)
    rec = Recorder(ws_url)
    rec.ws_url = ws_url
    rec.setup()
    c = rec.cdp

    def shot(name):
        r = c.call("Page.captureScreenshot", format="png")
        with open(os.path.join(out, name), "wb") as f:
            f.write(base64.b64decode(r["data"]))
        print("shot", name)

    shot("01_top.png")
    # 填内容并预测
    rec.js("document.getElementById('title').value=%s; document.getElementById('kw').value='AI绘画';0" % json.dumps(TITLE1))
    rec.click_sel("#go")
    time.sleep(0.8)
    print("scrollY", rec.js("window.scrollY"), "docH", rec.js("document.body.scrollHeight"))
    for sel in ["#outCard", "#res", "#basis", "#flag", "#cmp"]:
        print(sel, rec.rect(sel))
    shot("02_result_top.png")
    rec.scroll_to_el("#basis", -84, 0.1); time.sleep(0.2); shot("03_basis.png")
    rec.scroll_to_el("#flag", -120, 0.1); time.sleep(0.2); shot("04_flag.png")
    rec.scroll_to_el("#cmp", -120, 0.1); time.sleep(0.2); shot("05_cmp.png")
    print("probe dir:", out)


def main():
    proc, ws_url = launch()
    try:
        if "--probe" in sys.argv:
            probe(ws_url)
            return
        rec = Recorder(ws_url)
        rec.ws_url = ws_url
        rec.setup()
        rec.run(total=50.0)
        t0 = rec.t0
        dur = max(f[0] for f in rec.frames) - t0
        print("frames", len(rec.frames), "span", round(dur, 2))
        os.makedirs(os.path.dirname(OUT_MP4), exist_ok=True)
        actual = encode(rec.frames, t0, dur, OUT_MP4)
        print("encoded", actual, "s ->", OUT_MP4, os.path.getsize(OUT_MP4), "bytes")
    finally:
        try:
            proc.terminate()
        except Exception:
            pass
        time.sleep(0.5)
        try:
            proc.kill()
        except Exception:
            pass


if __name__ == "__main__":
    main()
