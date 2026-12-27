## 三、mem_guard.py 用法

```bash
python3 $SKILLS\resource-guard\scripts\mem_guard.py          # dry-run（默认）
python3 $SKILLS\resource-guard\scripts\mem_guard.py --apply  # 实际回收
python3 $SKILLS\resource-guard\scripts\mem_guard.py --json   # 机器可读
```

回收五类，**全部为「确定已死」**：

| 类 | 对象 | 判据 |
|---|---|---|
| A | `hermes_kernel_*` | 空闲 ≥ `--kernel-min`（默认 30 分钟） |
| B | 孤儿进程 | 父 PID 已不存在，属 python/node/cmd/conhost/bash，存活 ≥10min；**长驻服务（命令行含 `gateway run`）除外——见 §四** |
| C | 卡死 headless CLI | `hermes_cli.main ... --cli` 运行 ≥ `--cli-hours`（默认 3h） |
| D | 孤儿 MCP 套 | MCP 根进程的父链已断（活着的 agent 的 MCP 一律不动） |
| E | 孤儿 Edge | 默认**只报不杀**；`--kill-edge` 才动（会断 CDP） |

参数：`--kernel-min 30` `--cli-hours 3` `--kill-edge`
