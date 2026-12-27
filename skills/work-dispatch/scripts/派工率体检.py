# -*- coding: utf-8 -*-
"""派工率体检：把「必须派」从口号变成可验指标（v2，2026-12-17 加固）

判据（老板 2026-12-14 定；2026-12-17 加固见 工作区/_数据/诊断-为什么老是自己干-20261217.md §6.3）：
- 制度要求「批量活必须派、单件机械活也派」，但没有任何机制能验证
- 唯一可观测的痕迹 = 看板卡的 assignee 分布 + 会话里的工具调用构成
- 本脚本只看「客观可得」的：看板卡数量 / assignee 分布 / default 占比
  + 外部派工通道（codebuddy / delegate_task / 子代理）记录数
  + 事后补卡判

口径（可复算，全部写死在这里）：

1) 窗口 = **自然日**（当日 00:00 至次日 00:00，本机时区），不是滚动 24 小时。
   `--day YYYY-MM-DD` 可指定任意一天（开工体检用它看昨天）。函数 `day_bounds()`。

2) 派工记录数 = max(运行台账当日条数, state.db 当日 codebuddy 调用数)
                + max(state.db 当日 delegate_task 调用数, state.db async_delegations 当日条数)
   - 运行台账 = D:\\agent\\协作\\运行台账.jsonl，每行 JSON，按 `time` 的日期取当日
   - state.db messages：assistant 行 tool_calls 里 function 名含 codebuddy / == delegate_task
     的调用数（deferred `tool_call` 会把 calls[].name 也解包算进去）
   - async_delegations：按 dispatched_at 落在当日窗口的行数（子代理通道真源）
   - 取 max 是为了去重：同一次 codebuddy 调用既会在台账落一条、也会在 state.db 的
     terminal 命令里留一条；同一次 delegate 既可能在 messages 也可能在 async_delegations
   - **参考行（不入合计）**：state.db 当日 terminal 命令里真正起 codebuddy.ps1 / `codebuddy -p`
     的次数。它是「能看见 codebuddy 通道」的第二个证据；不入合计是因为与运行台账双计
   - 判据：派工量 = max(看板卡数, 派工记录数) ≥ FLOOR（= max(MIN_CARDS_PER_DAY, MIN_DISPATCH_RECORDS)，现为 2）才算当天派了活
   - 保留原三项：卡数（并入上面的取较大者口径）/ default+x 占比 ≤ 40% / 近 7 天 assignee 合法

3) 补卡判（2026-12-17 加）：当日每张卡，`created_at` 若晚于「**该卡所在创建会话**当日第一条
   业务文件写入」超过 LATE_CARD_MINUTES 分钟，记事后补卡。
   - 业务文件写入 = state.db messages 里 role='tool'、tool_name 为 write_file / patch 且
     实际落地的写入（effect_disposition 不是 blocked/none、结果里没有 error/refused），
     目标路径落在业务根（技能 / 记忆 / 工作区，realpath 后排除 _tmp/_数据/_备份/_归档）
   - **锚点按「会话 × 卡序」算**，不是全天取一条：对每张卡，锚点 = 该创建会话
     「上一张卡 created_at + LATE_CARD_MINUTES 分钟」之后、本卡 created_at 之前的第一条
     业务文件写入。原因（实测 2026-12-17）：全天只取第一条业务写入会误伤正常派活——
     当天 19:18:42 建的卡（写在 19:19:43 改文件之前 1 分钟）、20:01 建的卡等都会被记
     「比活晚 41 分钟」，而它们都是先建卡后干活。卡在「上一张卡建完后 5 分钟内」的顺手
     写入算那张卡的活，不拿来当下一张卡的锚点
   - 卡 → 创建会话：state.db 里 tool_name='kanban_create' 的结果行 content 带 task_id，
     该结果行的 session_id 就是建卡会话；找不到的卡跳过补卡判（只数不判，如实打印）
   - skill_manage 不算「业务文件写入」：它只改技能库 SKILL.md/引用（体系文件），由
     `派工机检.py` V5 管；本闸的「活」只认业务文件
   - 宁漏不误伤：无锚点（该会话当日在窗口里没写过业务文件）的卡一律不判

退出码：0 = 合格；1 = 该派没派 / 事后补卡，需要在会话里解释；2 = 参数错误
"""
import glob
import json
import os
import re
import sqlite3
import sys
import time
from datetime import date, datetime, time as dtime, timedelta

# 真身路径（可被环境变量覆盖，反向自测用临时副本）。
# 历史 bug（2026-12-14 阿衡修）：原写法 __file__/../../../Hermes/data/kanban.db
# 算出来是 ...\Hermes\data\Hermes\data\kanban.db（多套一层），脚本一直走 [SKIP] 退 0
# ——闸坏了却宣布合格，是最坏的一种「写了但没执行」。路径写绝对 + 找不到就退 1。
KANBAN = os.environ.get("PAIGONG_KANBAN") or r"$HERMES_DATA\kanban.db"
# 2026-12-21 修：原来只读 default 板库，novel/ops 等子板的卡全部看不见，导致
# 「明明派了活却报当日派工量 0」（当日 novel 板建 2 张卡、跑起来 2 个工位，指标仍是 0）。
# 真源 = 默认库 + Hermes\data\kanban\boards\<slug>\kanban.db 全量合并。
KANBAN_BOARDS = os.environ.get("PAIGONG_KANBAN_BOARDS") or r"$HERMES_DATA\kanban\boards"
STATE = os.environ.get("PAIGONG_STATE") or r"$HERMES_DATA\state.db"
LEDGER = os.environ.get("PAIGONG_LEDGER") or r"$AGENT_HOME/collab\运行台账.jsonl"
# 工位白名单兜底：判据是「assignee 必须是真实 profile」
PROFILES_DIR = os.environ.get("PAIGONG_PROFILES") or r"$HERMES_DATA\profiles"

# 阈值（可按周调）
MIN_CARDS_PER_DAY = 2       # 当天至少要有 2 次派工（看板卡数 / 派工记录数取较大者）
MIN_DISPATCH_RECORDS = 2    # 「派工记录数」下限（≥2 条外派才合格）
FLOOR = max(MIN_CARDS_PER_DAY, MIN_DISPATCH_RECORDS)  # 派工量下限：两个阈值取严的那个（现都=2）
MAX_DEFAULT_RATIO = 0.40    # 自己直派的比例不能超 40%
LATE_CARD_MINUTES = 5       # 事后补卡阈值：卡比当日首条业务文件写入晚超过 N 分钟 = 事后补卡

# 业务文件根（与 派工机检.py V5 同口径）+ 排除段
BIZ_ROOTS = (r"$SKILLS", r"$HERMES_DATA/memories", r"$WORKSPACE")
BIZ_EXCL = ("_tmp", "_数据", "_备份", "_归档")
# 真正「起 codebuddy」的 terminal 命令：powershell ... codebuddy.ps1 或 codebuddy -p / -PromptFile
POWERSHELL_CODEBUDDY_RE = re.compile(r"(?i)\b(?:powershell|pwsh)\b[^|;\n]*codebuddy\.ps1")
CLI_CODEBUDDY_RE = re.compile(r"(?i)\bcodebuddy(?:\.ps1)?\s+(?:-p|--prompt|-promptfile)\b")


def q(db, sql, args=()):
    con = sqlite3.connect("file:%s?mode=ro" % db.replace("\\", "/"), uri=True)
    try:
        return con.execute(sql, args).fetchall()
    finally:
        con.close()


def _state_con(db):
    con = sqlite3.connect("file:%s?mode=ro" % db.replace("\\", "/"), uri=True, timeout=5)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA busy_timeout=3000")
    except sqlite3.Error:
        pass
    return con


def real_profiles():
    """真实工位名（profile 目录 + default）。避免卡派给不存在的名字被静默丢弃。"""
    names = {"default"} if os.path.isdir(PROFILES_DIR) else set()
    if os.path.isdir(PROFILES_DIR):
        for d in os.listdir(PROFILES_DIR):
            if os.path.isfile(os.path.join(PROFILES_DIR, d, "config.yaml")):
                names.add(d)
    return names


def kanban_dbs():
    """所有看板库：默认库 + boards/<slug>/kanban.db。"""
    out = [KANBAN]
    if os.path.isdir(KANBAN_BOARDS):
        out += sorted(glob.glob(os.path.join(KANBAN_BOARDS, "*", "kanban.db")))
    return [p for p in dict.fromkeys(out) if os.path.isfile(p)]


def day_bounds(day_str=None):
    """自然日窗口：返回 (date, t0, t1)，t0 = 当日 00:00:00，t1 = 次日 00:00:00（本机时区）。"""
    d = date.fromisoformat(day_str) if day_str else date.today()
    t0 = datetime.combine(d, dtime.min).timestamp()
    t1 = datetime.combine(d + timedelta(days=1), dtime.min).timestamp()
    return d, t0, t1


# ---------------- 业务文件写入判据（补卡判用） ----------------
_BIZ_REAL = tuple(
    (os.path.realpath(r).lower() + os.sep) for r in BIZ_ROOTS if os.path.exists(r)
)


def _biz(path):
    """写入目标是否算「业务文件」：realpath 落在业务根下，且路径段不含 _tmp/_数据/_备份/_归档。"""
    if not isinstance(path, str) or not path.strip():
        return False
    p = os.path.realpath(path.strip().strip('"'))
    low = p.lower() + os.sep
    if not any(low.startswith(root) for root in _BIZ_REAL):
        return False
    parts = [x.lower() for x in p.split(os.sep)]
    return not any(x in BIZ_EXCL or x.startswith("_tmp") for x in parts)


def _tool_failed(content):
    low = (content or "").lower()
    if re.search(r'"error"\s*:', low) or "refused" in low:
        return True
    if re.search(r'"success"\s*:\s*false', low):
        return True
    return False


def _written_paths(tool, content, args):
    """从工具结果（优先）/ 调用参数（兜底）里解析被写的目标路径。"""
    out = []
    c = content or ""
    try:
        j = json.loads(c)
    except Exception:
        j = None
    if isinstance(j, dict):
        for k in ("resolved_path", "path"):
            if isinstance(j.get(k), str):
                out.append(j[k])
        fm = j.get("files_modified")
        if isinstance(fm, list):
            out += [x for x in fm if isinstance(x, str)]
        if isinstance(j.get("diff"), str):
            c = j["diff"]
    if tool == "patch":
        out += [p for p in re.findall(r"^\+\+\+ b/(.+?)\s*$", c, re.M) if "dev/null" not in p.lower()]
    if isinstance(args, dict):
        for k in ("path", "file_path"):
            if isinstance(args.get(k), str) and os.path.isabs(args[k]):
                out.append(args[k])
    return [p for p in dict.fromkeys(out) if isinstance(p, str) and p.strip()]


def business_writes(t0, t1):
    """当日 state.db 里实际落地的业务文件写入：返回 ([(ts, path, session_id)], 错误串)。"""
    if not os.path.isfile(STATE):
        return [], "state.db 不存在: %s" % STATE
    try:
        con = _state_con(STATE)
        calls = {}
        for r in con.execute(
                "select id, tool_calls from messages where timestamp >= ? and timestamp < ? "
                "and tool_calls is not null", (t0, t1)):
            try:
                items = json.loads(r["tool_calls"]) or []
            except Exception:
                items = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                fn = item.get("function") or {}
                cid = item.get("id") or item.get("call_id") or item.get("tool_call_id")
                if not cid:
                    continue
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except Exception:
                    args = {}
                calls[cid] = (fn.get("name"), args if isinstance(args, dict) else {})
        rows = con.execute(
            "select id, session_id, tool_call_id, timestamp, tool_name, effect_disposition, content "
            "from messages where role='tool' and tool_name in ('write_file','patch') "
            "and timestamp >= ? and timestamp < ? order by timestamp", (t0, t1)).fetchall()
        con.close()
    except sqlite3.Error as e:
        return [], "读 state.db 失败: %s" % e
    out = []
    for r in rows:
        tool = r["tool_name"]
        content = r["content"] or ""
        disp = r["effect_disposition"]
        if disp in ("blocked", "none"):
            continue
        if disp in (None, "unknown") and _tool_failed(content):
            continue
        _name, args = calls.get(r["tool_call_id"], (None, {}))
        for p in _written_paths(tool, content, args):
            if _biz(p):
                out.append((r["timestamp"], p, r["session_id"]))
    return out, ""


def card_creators(card_ids, t0, t1):
    """卡 → 建卡会话（用 kanban_create 结果行的 task_id + session_id）。返回 {cid: session_id}。"""
    out = {}
    if not os.path.isfile(STATE) or not card_ids:
        return out
    try:
        con = _state_con(STATE)
        rows = con.execute(
            "select session_id, content from messages where tool_name='kanban_create' "
            "and timestamp >= ? and timestamp < ?", (t0, t1)).fetchall()
        con.close()
    except sqlite3.Error:
        return out
    for r in rows:
        tid = None
        try:
            j = json.loads(r["content"] or "{}")
            if isinstance(j, dict):
                tid = j.get("task_id")
        except Exception:
            pass
        if tid in card_ids:
            out.setdefault(tid, r["session_id"])
    return out


def late_card_check(cards, t0, t1):
    """事后补卡判：锚点 = 同会话「上一张卡 + LATE 分钟」之后、本卡之前的第一条业务文件写入。
    返回 (fails[(card_id, created_at, anchor_ts, late_minutes)], 已判卡数, 已找到建卡会话数)。"""
    writes, _err = business_writes(t0, t1)
    creators = card_creators({c for c, _ in cards}, t0, t1)
    by_sess = {}
    for ts, _p, sid in writes:
        by_sess.setdefault(sid, []).append(ts)
    for sid in by_sess:
        by_sess[sid].sort()
    prev = {}
    fails, judged = [], 0
    for cid, cts in sorted(cards, key=lambda x: x[1]):
        sid = creators.get(cid)
        if not sid:
            continue
        judged += 1
        p = prev.get(sid, t0)
        lower = p + LATE_CARD_MINUTES * 60
        anchor = next((w for w in by_sess.get(sid, []) if lower < w <= cts), None)
        prev[sid] = cts
        if anchor is not None and cts - anchor > LATE_CARD_MINUTES * 60:
            fails.append((cid, cts, anchor, int(round((cts - anchor) / 60.0))))
    return fails, judged, len(creators)


# ---------------- 外部派工通道计数 ----------------
def ledger_count(d0):
    """运行台账.jsonl 当日条数。文件缺失/坏行只跳过不报错。"""
    n = 0
    if not os.path.isfile(LEDGER):
        return 0
    try:
        with open(LEDGER, encoding="utf-8-sig", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    j = json.loads(line.lstrip("\ufeff"))
                except Exception:
                    continue
                t = str(j.get("time") or "")
                if t[:10] == d0.isoformat():
                    n += 1
    except OSError:
        return 0
    return n


def _classify_tool_call(name, args, stats):
    low = (name or "").lower()
    if "codebuddy" in low:
        stats["codebuddy_tool"] += 1
    elif low == "delegate_task" or low.endswith(".delegate_task") or low.endswith(":delegate_task"):
        stats["delegate_tool"] += 1
    elif low == "tool_call" and isinstance(args, dict):
        for c in (args.get("calls") or []):
            if isinstance(c, dict):
                _classify_tool_call(c.get("name"), c.get("arguments") if isinstance(c.get("arguments"), dict) else {}, stats)
    elif low == "terminal" and isinstance(args, dict):
        cmd = str(args.get("command") or "")
        if cmd and (POWERSHELL_CODEBUDDY_RE.search(cmd) or CLI_CODEBUDDY_RE.search(cmd)):
            stats["codebuddy_terminal"] += 1


def state_dispatch(t0, t1):
    """state.db 当日派工通道计数。返回 dict（缺失/坏库时计数为 0 并在 err 里记原因）。"""
    stats = {"codebuddy_tool": 0, "delegate_tool": 0, "codebuddy_terminal": 0,
             "delegate_async": 0, "err": ""}
    if not os.path.isfile(STATE):
        stats["err"] = "state.db 不存在: %s" % STATE
        return stats
    try:
        con = _state_con(STATE)
        for r in con.execute(
                "select tool_calls from messages where timestamp >= ? and timestamp < ? "
                "and tool_calls is not null", (t0, t1)):
            try:
                items = json.loads(r["tool_calls"]) or []
            except Exception:
                items = []
            for item in items:
                if isinstance(item, dict):
                    fn = item.get("function") or {}
                    try:
                        args = json.loads(fn.get("arguments") or "{}")
                    except Exception:
                        args = {}
                    _classify_tool_call(fn.get("name"), args if isinstance(args, dict) else {}, stats)
        try:
            for r in con.execute("select dispatched_at from async_delegations"):
                try:
                    ts = float(r["dispatched_at"])
                except (TypeError, ValueError):
                    continue
                if t0 <= ts < t1:
                    stats["delegate_async"] += 1
        except sqlite3.Error:
            pass
        con.close()
    except sqlite3.Error as e:
        stats["err"] = "读 state.db 失败: %s" % e
    return stats


def _fmt(ts):
    return datetime.fromtimestamp(ts).strftime("%H:%M:%S")


def main():
    argv = sys.argv[1:]
    day_str = None
    if "--day" in argv:
        i = argv.index("--day")
        day_str = argv[i + 1] if i + 1 < len(argv) else None
        if not day_str:
            print("用法: 派工率体检.py [--day YYYY-MM-DD]")
            return 2
    try:
        d0, day_start, day_end = day_bounds(day_str)
    except ValueError:
        print("用法: 派工率体检.py [--day YYYY-MM-DD]（日期格式不对: %r）" % day_str)
        return 2
    fails = []

    if not os.path.exists(KANBAN):
        print("[FAIL] 找不到看板库 %s —— 闸失效，不能当合格汇报" % KANBAN)
        return 1

    # 排除探针/自测卡（标题含「自测/探针/probe」的不算真实派工）
    rows = []
    for _db in kanban_dbs():
        rows += q(_db, "select id, title, assignee, created_at from tasks "
                       "where created_at >= ? and created_at < ? "
                       "and title not like '%自测%' and title not like '%探针%' "
                       "and assignee not like 'probe%' "
                       "and coalesce(status,'') not in ('archived','cancelled') "
                       "order by created_at", (day_start, day_end))
    rows.sort(key=lambda r: r[3])
    # 体系维护卡（2026-12-22 补）：标题含体系/整理/检查器/判据/制度/SOUL/记忆/技能库 且
    # assignee=default 的，是总经理本职（改 SOUL·红线·检查器·记忆·技能库），不是「绕过工位层的
    # 业务活」。剔出派工率分母，单独一行交代，避免「干本职就被判违规」逼着造假派工。
    _OPS_RE = re.compile(r"体系|三样|整理|检查器|判据|制度|SOUL|记忆|技能库|准入|门禁")
    ops_cards = [r for r in rows
                 if (r[2] or "default") in ("default", "x")
                 and _OPS_RE.search(r[1] or "")]
    rows = [r for r in rows if r not in ops_cards]
    total = len(rows)
    dist = {}
    for r in rows:
        a = r[2]
        dist[a] = dist.get(a, 0) + 1

    if ops_cards:
        print("体系维护卡（总经理本职，不计派工率）：%d 张 —— %s"
              % (len(ops_cards), ", ".join(r[1][:18] for r in ops_cards)))
    print("当日（%s 自然日 00:00 起）看板卡：%d 张（业务）" % (d0.isoformat(), total))
    for a, n in sorted(dist.items(), key=lambda x: (-x[1], str(x[0]))):
        print("   %-12s %d" % (a, n))

    # ---- 外部派工通道（codebuddy / delegate_task / 子代理）----
    led_n = ledger_count(d0)
    st = state_dispatch(day_start, day_end)
    codebuddy_channel = max(led_n, st["codebuddy_tool"])
    delegate_channel = max(st["delegate_tool"], st["delegate_async"])
    dispatch_records = codebuddy_channel + delegate_channel
    dispatch_amount = max(total, dispatch_records)

    print("派工记录：当日 %d 条（运行台账 %d / state.db codebuddy %d / delegate_task %d / "
          "async_delegations %d）"
          % (dispatch_records, led_n, st["codebuddy_tool"], st["delegate_tool"], st["delegate_async"]))
    if st["err"]:
        print("   ! %s（state.db 侧按 0 计）" % st["err"])
    print("   （参考，不入合计：state.db 当日终端命令里起 codebuddy %d 次——同一次调用"
          "已在运行台账落一条，避免双计）" % st["codebuddy_terminal"])

    if dispatch_amount < FLOOR:
        fails.append("当日派工量 %d（看板卡 %d / 派工记录 %d，取较大者；下限 %d）——这轮活全是自己干的"
                     % (dispatch_amount, total, dispatch_records, FLOOR))

    default_n = dist.get("default", 0) + dist.get("x", 0)
    if total and default_n / total > MAX_DEFAULT_RATIO:
        fails.append("default/x 直派占 %d/%d（上限 %.0f%%）——绕过了工位层" % (
            default_n, total, MAX_DEFAULT_RATIO * 100))

    # ---- 补卡判 ----
    cards = [(r[0], r[3]) for r in rows]
    late_fails, judged, found_sess = late_card_check(cards, day_start, day_end)
    print("补卡判：当日卡 %d 张（找到创建会话 %d 张，已判 %d 张），事后补卡 %d 张"
          % (total, found_sess, judged, len(late_fails)))
    print("   锚点 = 同会话「上一张卡 + %d 分钟」之后、本卡之前的第一条业务文件写入"
          "（write_file/patch 落 技能/记忆/工作区，排除 _tmp/_数据/_备份/_归档；阈值 %d 分钟）"
          % (LATE_CARD_MINUTES, LATE_CARD_MINUTES))
    for cid, cts, ats, mins in late_fails:
        fails.append("事后补卡：卡 %s 比活晚 %d 分钟（卡 %s，活 %s；阈值 %d 分钟）"
                     % (cid, mins, _fmt(cts), _fmt(ats), LATE_CARD_MINUTES))

    # 工位使用面：一周内有多少个工位真接过活
    week = time.time() - 7 * 86400
    wk = []
    for _db in kanban_dbs():
        wk += q(_db, "select distinct assignee from tasks where created_at > ?", (week,))
    workers = {a for (a,) in wk} - {"default", "x"}
    print("近 7 天用过的工位数：%d" % len(workers))

    # 派给不存在的工位 = dispatcher 静默丢弃，卡会永远停在 ready（实测 2026-12-12
    # t_b58738fc assignee=x 从未被拉起）。这是「派工不执行」最隐蔽的一种成因，
    # 因为它不报错，看板上看着像「在排队」。
    known = real_profiles()
    rows7 = []
    for _db in kanban_dbs():
        rows7 += q(_db, "select id, assignee, status from tasks where created_at > ?", (week,))
    # 已完成/已归档的卡不追：2026-12-18 裁 5 个工位后，裁撤工位的历史卡 assignee 不在现役名单，
    # 但它们早已跑完（不是会被静默丢弃的「死卡」）——只查还没结束的卡。
    bad = [(i, a, s) for (i, a, s) in rows7
           if (a or "") not in known and s not in ("archived", "done")]
    if bad:
        for i, a, s in bad:
            print("   ! 卡 %s 的 assignee=%r 不是真实 profile（status=%s）—— 会被静默丢弃" % (i, a, s))
        fails.append("%d 张卡的 assignee 不是真实工位（dispatcher 静默跳过）：%s"
                     % (len(bad), ", ".join(sorted({str(a) for _, a, _ in bad}))))

    if fails:
        print()
        for f in fails:
            print("[FAIL] " + f)
        print()
        print("判据：制度要求批量活/机械活必须派。要么改行为，要么改制度——不能两样都不动。")
        return 1

    print()
    print("[OK] 派工率合格")
    return 0


if __name__ == "__main__":
    sys.exit(main())
