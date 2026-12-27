# -*- coding: utf-8 -*-
"""群聊体检：发一句 ping 进群，然后数这一句触发的成员回合里「回话了」和「失败了」各几个。

为什么需要（2026-12-14 阿衡实测 + 已修）：
- 群消息能发出去（`群聊ws.py say` 返回 seq），但成员回合可能在**提交前**就被拒：
  default 报 `not_found`、其余工位报 `runtime_draining`，最后以 `silent_round` 静默收场，
  老板看到的现象就是「群里没人理」。
- **真根因（2026-12-14 定位，台账 B18）**：群成员隐藏会话是确定性 id，一旦被删→留下删除围栏
  `state_meta gateway.retired_session.v1.<sid>`，建群会话 `bindings.reserve` 就永久 `not_found`；
  四个 profile 经 owner_request 把未知原因映射成 `runtime_draining`。**重启网关修不了这个**，
  要删对应围栏（先备份 state.db）。群聊会话被删过之后才复发。
- 现行口径见技能 `team-protocol` §四：协同走看板；群聊可双向，但只用于一句话确认。

退出码：0 = 至少有一个成员回合真的 settled（能对话）；1 = 全部失败（只能当通知板）。
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
import time

DB = r"$HERMES_DATA\state.db"
SAY = r"$WORKSPACE\scripts\索引\群聊ws.py"


def room_id(name: str):
    con = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)
    try:
        row = con.execute("select room_id from hosted_rooms where name=?", (name,)).fetchone()
        return row[0] if row else None
    finally:
        con.close()


def event_for(room: str, text: str):
    con = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)
    con.row_factory = sqlite3.Row
    try:
        row = con.execute(
            "select seq, payload_json from hosted_room_events where room_id=? and kind='message.user' "
            "and payload_json like ? order by seq desc limit 1", (room, "%" + text[:40] + "%")).fetchone()
        return row
    finally:
        con.close()


def turns(room: str, after_seq: int):
    con = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)
    con.row_factory = sqlite3.Row
    try:
        return con.execute(
            "select seq, kind, payload_json from hosted_room_events where room_id=? and seq>? "
            "and kind in ('turn.failed','turn.settled','room.activity') order by seq", (room, after_seq)).fetchall()
    finally:
        con.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("room", nargs="?", default="工程线")
    ap.add_argument("--wait", type=float, default=25, help="等成员回合落库的秒数")
    args = ap.parse_args()

    rid = room_id(args.room)
    if not rid:
        print("[FAIL] 没有叫 %r 的群（先 `python 群聊ws.py create <名> <成员...>`）" % args.room)
        return 1
    text = "群聊探活 ping %d（运维自动发，无需回复）" % int(time.time())
    r = subprocess.run([sys.executable, SAY, "say", args.room, text],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print("[FAIL] 发消息失败：%s" % (r.stdout or r.stderr)[-300:])
        return 1
    ev = event_for(rid, text)
    if not ev:
        print("[FAIL] 消息发出去了，但群里查不到这条事件（%s）" % (r.stdout or r.stderr)[-200:])
        return 1
    seq = ev["seq"]
    print("已发：seq=%s  %s" % (seq, text))
    print("等 %.0fs 收成员回合…" % args.wait)
    time.sleep(args.wait)

    ok, bad = [], []
    for row in turns(rid, seq):
        try:
            p = json.loads(row["payload_json"] or "{}")
        except Exception:
            continue
        if row["kind"] == "turn.settled":
            ok.append(p.get("member_id", "?"))
        elif row["kind"] == "turn.failed":
            bad.append("%s(%s)" % (p.get("member_id", "?"), p.get("error", "?")))
    print("回话的成员：%s" % (", ".join(ok) if ok else "无"))
    print("失败的成员：%s" % (", ".join(bad) if bad else "无"))

    if ok:
        print("\n[OK] 群聊可双向对话（%d 通 / %d 败）" % (len(ok), len(bad)))
        return 0
    print("\n[FAIL] 这句触发的成员回合全部失败 —— 群聊目前只能当通知板，"
          "要工位回答走 a2a探活.py 或看板卡。\n"
          "       先查这里：成员隐藏会话是否被删过（删除围栏 state_meta gateway.retired_session.v1.*），"
          "重启网关无效，见台账 B18。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
