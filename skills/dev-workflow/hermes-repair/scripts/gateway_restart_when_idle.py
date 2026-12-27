r"""守候式网关自重启：等看板 running==0 且无活跃会话时调 `hermes gateway restart`。

为什么不用 `ping -n 61` 延迟一次：`hermes gateway restart` 在有活跃会话时会拒绝
（exit 1，Refusing to restart the gateway: 1 live session(s) would be interrupted），
回复回合还没结束时那次调用就白跑了。本脚本每 60 秒重试，直到 rc=0 或到截止时间。

用法（detached，别在会话里同步跑）：
    powershell.exe -NoProfile -Command "Start-Process -WindowStyle Hidden -FilePath 'py' -ArgumentList '$SKILLS\dev-workflow/hermes-repair\scripts\gateway_restart_when_idle.py'"

可选参数：--hours 8（截止时间，默认 8 小时）--interval 60
日志：$AGENT_HOME\Hermes\restart.log
"""
import argparse
import datetime
import sqlite3
import subprocess
import time

LOG = r"$AGENT_HOME\Hermes\restart.log"
KANBAN = r"$HERMES_DATA\kanban.db"
HERMES = r"$AGENT_HOME\Hermes\src\hermes-agent-main\.hermes\bin\hermes.exe"


def log(msg):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"[{datetime.datetime.now():%Y-%m-%d %H:%M:%S}] watcher: {msg}\n")


def running_tasks():
    c = sqlite3.connect(f"file:{KANBAN}?mode=ro", uri=True, timeout=10)
    try:
        return c.execute("select count(*) from tasks where status='running'").fetchone()[0]
    finally:
        c.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=8.0)
    ap.add_argument("--interval", type=int, default=60)
    a = ap.parse_args()
    deadline = time.time() + a.hours * 3600
    log(f"start (wait kanban running==0 then hermes gateway restart; deadline {a.hours}h)")
    while time.time() < deadline:
        try:
            n = running_tasks()
        except Exception as e:  # noqa: BLE001
            log(f"kanban read err {e!r}")
            time.sleep(a.interval)
            continue
        if n == 0:
            try:
                r = subprocess.run([HERMES, "gateway", "restart"], capture_output=True, text=True, timeout=240)
                out = ((r.stdout or "") + (r.stderr or "")).strip().replace("\n", " | ")[:300]
                log(f"restart rc={r.returncode} out={out!r}")
                if r.returncode == 0:
                    log("gateway restarted OK, exit")
                    return
            except Exception as e:  # noqa: BLE001
                log(f"restart call err {e!r}")
        time.sleep(a.interval)
    log("deadline reached without restart")


if __name__ == "__main__":
    main()
