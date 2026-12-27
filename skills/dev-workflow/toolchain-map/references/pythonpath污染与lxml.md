# pythonpath污染与lxml（自 SKILL.md 下沉，2026-12-19）

### `py` 也可能报 lxml 坏：先看 PYTHONPATH 被注入了什么

从 Hermes 自己发起的 shell（cron 任务、`terminal` 工具）里跑 `py`，解释器虽是 3.13，但 `PYTHONPATH` 被注入了 Hermes 的安装环境 site-packages（形如 `$HERMES_DATA\installs\<hash>\environments\<hash>\venv\Lib\site-packages`）。那个目录里的 **lxml 是坏的**（`from lxml import etree` → `ImportError: cannot import name 'etree'`），于是 `import docx` 类库集体失效，看起来像「py 没装 docx」。

- **判据**：`echo "$PYTHONPATH"` 非空、且 `py -c "import lxml"` 报 `cannot import name 'etree'` → 环境变量被污染，不是安装坏了。
- **修法**：命令前清空它——`PYTHONPATH= py -c "import docx; print('ok')"`（bash 写法，仅对这一条命令生效）。别去重装/降级 lxml，也别改 venv。
- **连带影响**：任何「cron 里跑得好、手动跑报 ImportError」的差异，优先查这一条；修好后把 `PYTHONPATH= py` 写进该脚本的文档头，下一个接手的人不用再查。

### `PYTHONPATH` 指向已删目录 → 运行中的进程拿着失效路径，只能重启

比 lxml 坏更隐蔽的一种：**`PYTHONPATH` 指向的 environment 目录已经被删了**。
症状不是报错，而是**工具静默失效**——实测 `web_search` 返回：

```
Could not find a suitable TLS CA certificate bundle, invalid path:
...\environments\bb7705cc...\venv\Lib\site-packages\certifi\cacert.pem
```

**关键判据：路径指向已删目录，不是证书本身坏了。** 看到 `invalid path` + 一个
`installs/<hash>/environments/<hash>` 形式的路径，先查那个目录还在不在，
不要去重装 certifi。

**为什么改了也不生效**：Python 进程的 `sys.path` 和 `certifi.where()` 都是**启动时
确定并缓存在内存里**的。以下三种“修法”实测全部无效：

| 尝试 | 结果 |
|---|---|
| 设 `SSL_CERT_FILE` / `REQUESTS_CA_BUNDLE` | 无效——错误来自进程内 certifi 缓存，不读新环境变量 |
| 改 `HERMES_DESKTOP_PYTHON` 指向别的环境 | 无效，且那个环境可能没装 httpx（实测 `ba8b22eb` 没装） |
| 运行时改 `sys.path` | 无效，同类库已 import 过 |

**唯一解：重启 gateway，让它重新按 `facts.json` 加载环境。**

```powershell
cd $AGENT_HOME
hermes gateway restart --yes   # 无 --yes 会因“有 live session”被拒，这是保护，别硬杀
```

**重启前先验证目标环境是完整的**（别重启完才发现新环境也缺包）：

```bash
# 从 facts.json 读当前该用哪个环境
python -c "import json;d=json.load(open(r'Hermes/data/installs/<hash>/facts.json',encoding='utf-8'));print(d['packages']['venv']['environment'])"
# 再验那个环境的 venv 里关键包在不在
ls <environment>/venv/Lib/site-packages | grep -E 'httpx|certifi|openai'
```

再直接用它测一次网络（比等重启快）：

```bash
<environment>/venv/Scripts/python.exe -c "import httpx;print(httpx.get('https://api.tokenplus.cn/',timeout=20).status_code)"
```

**排查顺序（下次直接按这个走）**：
1. `python -c "import os;print(os.environ.get('PYTHONPATH'))"` —— 看指向哪
2. 那个目录 `os.path.isdir()` 存在吗
3. 不存在 → 读 `facts.json` 拿应然环境，验证它完整，然后重启

**顺带：`hermes gateway restart` 报 “Refusing to restart: 1 live session(s)” 是正常的**——
当前对话本身就是一个 session。要么等它结束，要么交给用户执行 `--yes`。

**推论：删 `installs/*/environments/` 下的任何目录前，先查有没有进程的 `PYTHONPATH`
指进去**（`ExecutablePath` 查不到这种——它看的是 exe 路径，不是环境变量）。
这种引用只有 `StartInfo.EnvironmentVariables` 或读进程环境才看得见。

### 根治：`sitecustomize.py`，别靠每条命令前缀 `PYTHONPATH=`

命令前缀 `PYTHONPATH= py …` 只对当次生效，等于要求每个未来会话都记得加，**必然漏**。
真正的一次性修法：在**系统 Python 3.13 的 site-packages** 放一个 `sitecustomize.py`，
解释器启动时由 `site` 模块自动 import，把污染路径从 `sys.path` 里剥掉。

```
C:\Users\<user>\AppData\Local\Programs\Python\Python313\Lib\site-packages\sitecustomize.py
```

要点：
- 只删「同时含 `Hermes`、`installs`、`venv` 三段的路径」，别整段清空 `PYTHONPATH`——Hermes 自己要靠它跑本体。
- 整个 `_strip()` 包在 `try/except Exception: pass` 里，任何意外都不许阻断解释器启动。
- **改 Hermes 本体是错的方向**：桌面端/gateway 在 spawn 后端时注入 PYTHONPATH，改源码会被 `hermes update` 覆盖。脚本侧自愈才是稳的。
- 该文件在家目录，是红线「家外不建文件」的唯一刻意例外——属 Python 环境修复，可回滚（删掉即恢复），做之前跟老板报一句。

**验证方式（别只看 import 成功）**：

```bash
py 工作区/scripts/索引/依赖体检.py   # 应为「可导入 N / 缺失 0」
```

### 探测器的两个静默坑

1. **`subprocess.run([sys.executable, ...])` 会继承父进程的解释器**——父进程是被 shebang 带到 3.14.9 的，子进程也就测 3.14.9 的包，得出的「缺失」全假。探测器要显式指定解释器路径，或先确认 `sys.executable` 是不是你以为的那个。
2. **模块名不要走 JSON 缓存**。曾把扫描结果落成 JSON 再读回，读回的模块名被脏数据污染，导致一次性误报 37 个模块全缺失。**探测器每次现扫**，代价是几秒，换掉一整类假报。
