---
name: resource-guard
description: "内存吃紧、机器卡死、进程堆积的取证与清理：查占用、清残留、压缩会话库、防复发。机器变慢或卡死时用。"
whenToUse: "内存吃紧、卡死、进程堆积要查占用清残留时。"
version: 1.0.0
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [resource-guard, memory]
last_updated: 2026-11-14
category: 系统运维
---

> ⛔ 旧路径 `D:\Hermes` 已删；本文命令按现址 `$AGENT_HOME\Hermes` 核对后再跑。


# resource-guard

> **什么时候用**：机器卡死 / 内存吃紧 / 进程堆积 / 会话库过大
> **用前查**：`tasklist` 看占用、`du -sh` 看目录
> **做完验**：内存降下来且 gateway/desktop 仍在跑


本机内存治理。**先测量，再动手，最后防复发**——不要凭感觉 taskkill。

## 主题索引（**细则已下沉 references/，先定位再读那一份**）

> 本技能原 29651 B 单文件，已按主题拆分。**不要整包读**：先看下表定位，再只读对应文件。

- **一、本机实测基线（2026-10-19，物理内存 15.7GB）** → `references/明细-01-一-本机实测基线-2026-10-19-物理内存-15.7GB.md`｜| 项 | 实测 | 说明 |

- **二、三层防线（按性价比排序）** → `references/明细-02-二-三层防线-按性价比排序.md`｜### 第 1 层：配置层（Hermes 现行，有效）

- **三之二、按 profile 精确关闭 Edge 调试实例（9222）** → `references/明细-03-三之二-按-profile-精确关闭-Edge-调试实例-9222.md`｜用户日常浏览窗口与自动化调试实例是**两棵独立的树**，只清后者、保留前者
- **三之三、会话库 `state.db` 瘦身与批量清理（现行；含删会话固定顺序、`optimize-storage` 有活写入者拒绝、**schema 版本错位时改用 `hermes sessions delete <id> --yes`**）** → `references/明细-04-三之三-会话库-state.db-瘦身-Hermes-时代存档-2026.md`｜> **本节是 Hermes 现行的 sqlite 会话库（`state.db`，2026-11-27 
- **三、mem_guard.py 用法** → `references/明细-05-三-mem_guard.py-用法.md`｜```bash

- **四、安全红线（脚本已内置，改脚本不许动这几条）** → `references/明细-06-四-安全红线-脚本已内置-改脚本不许动这几条.md`｜- 不杀：当前进程 + 全部祖先 + **祖先的全部子孙**（= 当前会话在用的 MCP）

- **四之二、"僵尸进程"体检的正确结论口径** → `references/明细-07-四之二-僵尸进程-体检的正确结论口径.md`｜老板说"处理僵尸进程"时，先跑 dry-run 拿数字再回答，不要顺着问题承认有僵尸：2026-10-2
- **四之三、真正的实时爆点：别的会话在跑的失控 python（2026-10-22 实测）** → `references/明细-08-四之三-真正的实时爆点-别的会话在跑的失控-python-2026-10.md`｜内存从 6.5GB 可用掉到 **1.78GB / 88%** 只用了几分钟，`mem_guard` 却
- **五、坑** → `references/明细-09-五-坑.md`｜- **PowerShell 里 `$pid` 是只读保留变量**：`foreach($pid in @
- **六、外部参照（2026-10-19 调研，可复用思路）** → `references/明细-10-六-外部参照-2026-10-19-调研-可复用思路.md`｜业界同类问题的成熟做法（Claude Code 生态），**核心原则与本文一致：父进程活着就绝不动**：
- **六之二、跑 GPU/大模型前的内存门（2026-10-21 实测血案）** → `references/明细-11-六之二-跑-GPU-大模型前的内存门-2026-10-21-实测血案.md`｜本机 ComfyUI（RTX 4060 8GB，模型 6–7GB）在**可用内存 <4GB 时连 che
- **七、复发判定** → `references/明细-12-七-复发判定.md`｜跑 dry-run 若 `可用 < 2GB` 或 `占用 > 85%` → 立即 `--apply`，并
- **八、磁盘空间治理（C 盘满：主因是 Hermes home 35GB）** → `references/明细-13-八-磁盘空间治理-C-盘满-主因是-Hermes-home-35GB.md`｜**先量，别用 `du -sm */` 扫全盘**——Program Files 递归必超时（>7 分钟
- **九、Hermes 自身响应慢的取证（打开慢 / 切模型卡）** → `references/明细-14-九-Hermes-自身响应慢的取证-打开慢-切模型卡.md`｜机器不卡、但「点开界面慢」「切模型卡得飞起」时，先分清是**库胖**还是**每次现算**——两条路治法完
