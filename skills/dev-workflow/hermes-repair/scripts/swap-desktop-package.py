"""桌面端整包换位：等 Electron app 全退出后，把新构建的 win-unpacked 换到已装位置。

为什么不能用「只复制 dist 进 app.asar.unpacked」的热更新：
  electron-builder 给 asar 每条 entry 写了 SHA256 integrity.blocks，并把 integrity
  写进了 exe（日志 `updating asar integrity executable resource`）。改解包文件不改包头
  → 开了 enableEmbeddedAsarIntegrityValidation 的版本会拒载整个 app（一开就白屏/报错）。
  所以只能整包（Hermes.exe + app.asar + app.asar.unpacked）一起换，而 exe 运行时锁定 →
  必须在 app 关闭的窗口里做。

用法（先构建到 staging，再挂本脚本守夜）：
  cd <repo>/apps/desktop
  node scripts/build.mjs
  node scripts/run-electron-builder.mjs --dir --publish never \
       -c.directories.output=$AGENT_HOME/_tmp/release-staging
  py <本脚本> --installed <release>/win-unpacked \
              --staged $AGENT_HOME/_tmp/release-staging/win-unpacked \
              --backup-root $AGENT_HOME/_备份 --log $WORKSPACE/_tmp/换客户端包-结果.txt \
              --exe Hermes.exe

判据：换位后 `resources/app.asar` 存在、`resources/app.asar.unpacked/dist/assets/storage-*.js`
块名与 staging 一致（块名随内容哈希变，块名不同即内容不同）。

安全：
  - 连续 3 次查不到进程才动手（避免刚退出一瞬间就开回去）；
  - 同盘 os.replace 是秒级 rename，不是复制（staging 与目标必须在同一分区，否则退回复制路径）；
  - 失败时日志里给出「把哪个目录改名回哪里」的手工恢复指令；
  - 备份不删（旧包留在 backup-root，出问题可 rename 回去）。
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


def app_running(exe_name: str) -> bool:
    """不靠 wmic（Win11 里常被移除、返回空 → 会误判成'没在跑'）。tasklist 稳定。"""
    try:
        r = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {exe_name}", "/NH"],
                           capture_output=True, text=True, encoding="gbk",
                           errors="replace", timeout=30)
        return exe_name.lower() in (r.stdout or "").lower()
    except Exception:
        return True  # 查不到就当还在跑：不确定时绝不动手


class Log:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)

    def __call__(self, msg: str) -> None:
        line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
        print(line)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")



def swap(installed: Path, staged: Path, backup_root: Path, log) -> int:
    bak = backup_root / f"客户端包-旧包-{datetime.now():%Y%m%d-%H%M%S}"
    try:
        backup_root.mkdir(parents=True, exist_ok=True)
        os.replace(installed, bak)                       # 同盘 rename
    except OSError as e:
        if getattr(e, "winerror", None) == 17:           # 跨卷：退回复制
            log(f"同盘 rename 不可用（{e}），改为复制…")
            shutil.copytree(installed, bak)
        else:
            log(f"失败：挪旧包出错 {type(e).__name__}: {e}；旧包未动，可重跑")
            return 1
    try:
        os.replace(staged, installed)
    except OSError as e:
        if getattr(e, "winerror", None) == 17:
            shutil.copytree(staged, installed)
        else:
            log(f"失败：新包上位出错 {type(e).__name__}: {e}"
                f"（手工恢复：把 {bak} 改名回 {installed}）")
            return 1
    asar = installed / "resources" / "app.asar"
    chunks = sorted((installed / "resources" / "app.asar.unpacked" / "dist" / "assets").glob("storage-*.js"))
    log(f"完成：旧包={bak}；app.asar存在={asar.exists()}；"
        f"mtime={datetime.fromtimestamp(asar.stat().st_mtime) if asar.exists() else 'NA'}；"
        f"chunk={[p.name for p in chunks]}")
    return 0 if asar.exists() else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--installed", required=True, help=r"已装包目录，如 <repo>\apps\desktop\release\win-unpacked")
    ap.add_argument("--staged", required=True, help="新构建的 win-unpacked 目录")
    ap.add_argument("--backup-root", default=r"$AGENT_HOME\_备份")
    ap.add_argument("--log", default=r"$WORKSPACE\_tmp\换客户端包-结果.txt")
    ap.add_argument("--exe", default="Hermes.exe")
    ap.add_argument("--patience", type=int, default=3, help="连续多少次查不到进程才动手")
    ap.add_argument("--interval", type=int, default=2, help="轮询间隔（秒）")
    ap.add_argument("--timeout-min", type=int, default=0, help="0=一直等；>0 到时放弃")
    a = ap.parse_args()

    installed, staged = Path(a.installed), Path(a.staged)
    log = Log(Path(a.log))
    for p, what in ((staged, "新包"), (installed, "已装包目录")):
        if not p.exists():
            log(f"失败：{what} 不存在 {p}")
            return 1
    if not (staged / "resources" / "app.asar").exists():
        log(f"失败：新包缺 resources/app.asar —— 只 build 没跑 electron-builder？{staged}")
        return 1
    log(f"守夜开始：等 {a.exe} 退出（连续 {a.patience} 次无进程才换位）")
    start, idle = time.time(), 0
    while idle < a.patience:
        idle = 0 if app_running(a.exe) else idle + 1
        if idle >= a.patience:
            break
        if a.timeout_min and (time.time() - start) > a.timeout_min * 60:
            log(f"超时放弃：{a.timeout_min} 分钟内 app 未退出，包未换")
            return 1
        time.sleep(a.interval)
    if app_running(a.exe):
        log("中止：动手前又检测到进程")
        return 1
    return swap(installed, staged, Path(a.backup_root), log)


if __name__ == "__main__":
    sys.exit(main())
