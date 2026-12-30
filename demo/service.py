# -*- coding: utf-8 -*-
"""把 8780 演示做成「关掉终端 / 重启电脑后仍在」的后台常驻服务（Windows 计划任务）。

用法（在仓库根目录）：
    python demo/service.py install     # 注册登录自启任务 XHS-Demo-8780（登录后约 8 秒自动启动，无窗口）
    python demo/service.py start       # 立即通过计划任务启动（进程归任务计划程序，不挂在当前终端下）
    python demo/service.py stop        # 停止 8780 服务
    python demo/service.py restart
    python demo/service.py status      # 是否在跑、PID、任务是否已注册、日志尾部
    python demo/service.py open        # 确保在跑并打开浏览器 http://127.0.0.1:8780/
    python demo/service.py uninstall   # 停止并删除计划任务

说明：
  - 计划任务以当前用户「仅交互式登录令牌（LeastPrivilege）」运行，不需要管理员权限、不存密码。
  - 解释器用 pythonw.exe（无黑框）；日志写到 demo/logs/server.log，PID 写 demo/logs/server.pid。
  - 默认监听 0.0.0.0:8780（本机 http://127.0.0.1:8780/ 与同一 Wi-Fi 下 http://<本机局域网IP>:8780/ 均可访问；
    要只限本机，把计划任务参数改为 `demo/app.py --port 8780 --host 127.0.0.1`）。
"""
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
APP = os.path.join(HERE, "app.py")
LOGDIR = os.path.join(HERE, "logs")
LOGFILE = os.path.join(LOGDIR, "server.log")
PIDFILE = os.path.join(LOGDIR, "server.pid")

TASK = "XHS-Demo-8780"
PORT = 8780
URL = f"http://127.0.0.1:{PORT}/"


def _pythonw():
    py = sys.executable
    cand = os.path.join(os.path.dirname(py), "pythonw.exe")
    return cand if os.path.exists(cand) else py


def _user_id():
    user = os.environ.get("USERNAME") or os.environ.get("USER") or ""
    dom = os.environ.get("USERDOMAIN") or ""
    return f"{dom}\\{user}" if dom else user


def is_up(timeout=0.6):
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=timeout):
            return True
    except OSError:
        return False


def wait_up(seconds=10):
    t0 = time.time()
    while time.time() - t0 < seconds:
        if is_up():
            return True
        time.sleep(0.3)
    return is_up()


def _pid_from_file():
    try:
        pid = int(open(PIDFILE, encoding="utf-8").read().strip())
        return pid if pid > 0 else None
    except (OSError, ValueError):
        return None


def _pid_from_netstat():
    try:
        out = subprocess.run(["netstat", "-ano", "-p", "tcp"], capture_output=True, text=True,
                             encoding="mbcs", errors="ignore", timeout=10).stdout
    except Exception:
        return None
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[1].endswith(f":{PORT}") and parts[3].upper() == "LISTENING":
            try:
                return int(parts[4])
            except ValueError:
                pass
    return None


def current_pid():
    """优先用 PID 文件（确认进程还活着），否则退回 netstat。"""
    pid = _pid_from_file()
    if pid:
        try:
            os.kill(pid, 0)
            return pid
        except OSError:
            pass
    return _pid_from_netstat()


def run(cmd, timeout=40):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="mbcs", errors="ignore", timeout=timeout)


def task_exists():
    return run(["schtasks", "/Query", "/TN", TASK]).returncode == 0


def task_state():
    """schtasks CSV："任务名","下次运行时间","状态"。"""
    r = run(["schtasks", "/Query", "/TN", TASK, "/FO", "CSV", "/NH"])
    if r.returncode != 0:
        return None
    lines = [x for x in r.stdout.splitlines() if x.strip()]
    if not lines:
        return "已注册"
    parts = [x.strip().strip('"') for x in lines[0].split('","')]
    return parts[-1] if len(parts) >= 3 else "已注册"


TASK_XML = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>小红书爆款标题预测 · 交互演示（127.0.0.1:8780）：登录后自动在后台启动，关闭终端或重启后仍在。</Description>
    <URI>\\{task}</URI>
  </RegistrationInfo>
  <Triggers>
    <LogonTrigger>
      <Enabled>true</Enabled>
      <UserId>{uid}</UserId>
      <Delay>PT8S</Delay>
    </LogonTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>{uid}</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <IdleSettings>
      <StopOnIdleEnd>false</StopOnIdleEnd>
      <RestartOnIdle>false</RestartOnIdle>
    </IdleSettings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <RunOnlyIfIdle>false</RunOnlyIfIdle>
    <WakeToRun>false</WakeToRun>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>7</Priority>
    <RestartOnFailure>
      <Interval>PT1M</Interval>
      <Count>3</Count>
    </RestartOnFailure>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{pythonw}</Command>
      <Arguments>"{app}" --port {port}</Arguments>
      <WorkingDirectory>{cwd}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def install():
    os.makedirs(LOGDIR, exist_ok=True)
    xml = TASK_XML.format(task=TASK, uid=_user_id(), pythonw=_pythonw(), app=APP, port=PORT, cwd=HERE)
    fd, path = tempfile.mkstemp(suffix=".xml", prefix="xhs_demo_task_")
    try:
        with os.fdopen(fd, "w", encoding="utf-16", newline="\r\n") as f:
            f.write(xml)
        r = run(["schtasks", "/Create", "/TN", TASK, "/XML", path, "/F"])
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    if r.returncode != 0:
        print("注册计划任务失败：", (r.stderr or r.stdout).strip())
        print("可退而使用桌面上的「打开爆款标题演示.cmd」（每次点一下会后台拉起，登录后不自启）")
        return False
    print(f"已注册计划任务 {TASK}（登录后约 8 秒自动启动，无窗口；解释器 {_pythonw()}）")
    return True


def uninstall():
    stop()
    if task_exists():
        r = run(["schtasks", "/Delete", "/TN", TASK, "/F"])
        print("已删除计划任务" if r.returncode == 0 else "删除失败：" + (r.stderr or "").strip())
    else:
        print("计划任务未注册，无需删除")
    return True


def _logtail(n=6):
    if not os.path.exists(LOGFILE):
        return []
    lines = open(LOGFILE, encoding="utf-8", errors="replace").read().splitlines()
    return [x for x in lines if x.strip()][-n:]


def start():
    if is_up():
        print(f"已在运行：{URL}（PID {current_pid()}）")
        return True
    if task_exists():
        r = run(["schtasks", "/Run", "/TN", TASK])
        if r.returncode == 0 and wait_up(25):
            print(f"已通过计划任务启动：{URL}（PID {current_pid()}）")
            return True
        print("计划任务启动超时，回退为直接后台启动：" + (r.stderr or "").strip())
    os.makedirs(LOGDIR, exist_ok=True)
    flags = 0
    for name in ("DETACHED_PROCESS", "CREATE_NEW_PROCESS_GROUP", "CREATE_NO_WINDOW"):
        flags |= getattr(subprocess, name, 0)
    with open(LOGFILE, "ab") as logf:
        subprocess.Popen([_pythonw(), APP, "--port", str(PORT)], cwd=HERE, stdin=subprocess.DEVNULL,
                         stdout=logf, stderr=logf, creationflags=flags, close_fds=True)
    if wait_up(10):
        print(f"已后台启动：{URL}（PID {current_pid()}）")
        if not task_exists():
            print("提示：未注册登录自启，重启后需重新点启动；要重启自启请运行 python demo/service.py install")
        return True
    print("启动失败，请查看日志：" + LOGFILE)
    for line in _logtail():
        print("  " + line)
    return False


def stop():
    pids = set()
    p = current_pid()
    if p:
        pids.add(p)
    if task_exists():
        run(["schtasks", "/End", "/TN", TASK])  # 结束计划任务实例（若还在跑）
        p2 = _pid_from_netstat()
        if p2:
            pids.add(p2)
    if not pids and not is_up():
        print("未在运行")
        return True
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)  # Windows 上等价 TerminateProcess
        except OSError:
            pass
    for _ in range(20):
        if not is_up():
            break
        time.sleep(0.25)
    try:
        if os.path.exists(PIDFILE) and not is_up():
            os.remove(PIDFILE)
    except OSError:
        pass
    if is_up():
        print("端口仍被占用，请手动检查：netstat -ano | findstr :8780")
        return False
    print(f"已停止（原 PID {', '.join(str(x) for x in sorted(pids)) or '未知'}）")
    return True


def status():
    up = is_up()
    pid = current_pid() if up else None
    st = task_state()
    print(f"服务：{'运行中' if up else '未运行'}" + (f"（PID {pid}，{URL}）" if up else ""))
    print(f"计划任务 {TASK}：{('已注册 · 状态 ' + st) if st else '未注册（运行 python demo/service.py install 注册登录自启）'}")
    tail = _logtail()
    if tail:
        print("日志末尾（demo/logs/server.log）：")
        for line in tail:
            print("  " + line)
    return 0 if up else 1


def open_page():
    if not is_up():
        if not start():
            return False
    webbrowser.open(URL)
    print(f"已打开 {URL}")
    return True


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    cmd = sys.argv[1].lower()
    table = {"install": install, "uninstall": uninstall, "start": start, "stop": stop,
             "restart": lambda: (stop(), start())[1], "status": status, "open": open_page}
    if cmd not in table:
        print("未知命令：" + cmd + "\n")
        print(__doc__)
        return 2
    res = table[cmd]()
    return 0 if res in (True, 0, None) else 1


if __name__ == "__main__":
    sys.exit(main())
