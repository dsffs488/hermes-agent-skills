# yaml-fallback-解释器差异（自 SKILL.md 下沉，2026-12-19）

### 挂进任务闸的脚本不能裸 `import yaml`：三个解释器不是同一个

同一个脚本「命令行跑正常、任务闸里报运行失败/无输出」，**先怀疑不是同一双手跑的**。
本机至少有三个 Python，包不一样：

| 调用方式 | 解释器 | 有 PyYAML |
|---|---|---|
| 命令行 `py` | `C:\Users\...\Python313\python.exe` | ✅ |
| 命令行 `python` | `installs/.../venv/Scripts/python.exe` | ✅ |
| **任务闸内部** `subprocess.run([sys.executable, ...])` | `Hermes/data/tools/python-3.14.9.../python.exe` | ❌ **没有** |

**所以「单独跑正常、挂进闸里就挂」几乎总是这个原因**：任务闸用它自己的
`sys.executable` 拉起子检查器，而那个解释器是**裸 Python 3.14.9**，只有 stdlib。

**根因已修（2026-12-24）**：`任务闸.py` 自己首行有 `#!/usr/bin/env python3`，`py 任务闸.py` 因此被 launcher 带到 3.14.9，再由 `sys.executable` 把 3.14.9 传给所有子检查器 → 协同门禁里 `import yaml` 抛 ImportError 被 `except ImportError: pass` 吞掉 → 章程字典空 → C7/P0 假报「章程不存在于项目章程目录」。**删掉任务闸.py 的 shebang 后它跑 3.13.13（有 PyYAML），子检查器全部继承 3.13，假报消失**。判据：`py 工作区/scripts/索引/任务闸.py` 退出码 0 且协同门禁 P0=0。**推论：任何被 `py xxx.py` 调起且内部用 `sys.executable` 起子进程的脚本，首行 shebang 都会把整棵进程树带进 3.14.9——排查时先 `head -1` 看有没有 shebang。**

直属取证：

```bash
cd /d/agent && py -c "print('py 这条路:', __import__('sys').executable)"
# 然后在任务闸里临时加一行（排查完就删）：
#   print('DEBUG_OUT exe=%r' % sys.executable)
```

**两个验不了的假象**（都实测踩过）：
- 直接 `python 全链路体检.py` 退出码 0、输出 437 字节 → 看着完全正常，但闸里是空
- 换 cwd、拷全路径、加 timeout 都没用 —— 根本不是路径问题

**修法二选一（优先第一种）**：

```python
# 1) try/except 降级 + 自写最小解析器（推荐：零依赖，什么解释器都能跑）
try:
    import yaml
except Exception:
    yaml = None

def load_yaml(p):
    text = open(p, encoding="utf-8").read()
    return yaml.safe_load(text) if yaml else _mini_parse(text)
```

2) 只改脚本自己的启动方式——**不可靠**，因为闸写的是 `sys.executable`，改不了。

**写 `_mini_parse` 时必须同时支持 YAML 的两种列表写法**（`config.yaml` 里两种都有）：

```yaml
models:                    # 列表式：`- xxx` 缩进与 models: 同级（4空格）
- deepseek/deepseek-v4.1-flash
model: deepseek/deepseek-v4.1-flash

models:                    # 字典式：key 缩进更深
  qwen3.8-flash: {}
```

只处理一种会让另一个档位解出 0 个模型，而脚本往往不报错、直接算出一致性结论。
**第三种写法最容易被漏：列表项没有结尾冒号**（`- recursive/flint-v1.1:free`）。按 `^…:\s*$` 收条目的正则会把整项跳过——因为值里带 `:` 且行尾没有冒号——于是该档 `models` 永远为空，默认 model 被判「不在自己的列表里」。收列表项用 `s.startswith('-')` 直接取值，别要求行尾冒号。
**改完必拿真实 `config.yaml` 跑一次，把每个档位的模型数打出来对**（还要用**两个解释器**各跑一遍：有 PyYAML 的和没有的，两边结论必须一致，不一致就是兜底解析器写错）。

**降级分支必须打一行 WARN，不许 `except: pass`**：兜底路径一旦写错（写死缩进/引号），表现是一堆「配置里明明有、脚本说没有」的 FAIL——看上去像真问题，实际是解析器退化后又错了。打出 `[WARN] PyYAML 不可用，改用正则解析` 才能在输出里一眼看出「这次走的是降级路径」。兜底正则也别写死缩进（本库 `models:` 的列表项是 4 空格，不是 6），用 `^\s*- `。

**降级解析时「没解析到」≠「配置里没写」**：兜底只覆盖部分段（比如只认 `providers:`），其余段在 `cfg` 里根本不存在。拿空 dict 当「值为空」判红会稳定造假红——实测 3.14.9 缺 PyYAML 时同一脚本报「`agent.reasoning_overrides` 漏了 4 个模型」，而配置里全在。处理：给 fallback 结果打个 `_parsed_fallback` 标记，未解析的段一律 `[SKIP]`，绝不进 `fails`；校验方法是同一个脚本用两种解释器各跑一次，结论不同就是解析器的事。
