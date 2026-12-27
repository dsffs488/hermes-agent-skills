# 历史事故细节：为什么会天天断（原 SKILL.md 整节下沉，2026-12-08，一字未改）

### 历史事故细节：为什么会天天断（保留供排查）

**症状**：代理节点一挂，模型全部连不上（`URLError` / `Connection refused`），老板会报「不开代理模型服务器就连不上」。

**根因（三层，按查找顺序）**：

1. **`$HERMES_DATA\.env` 里硬编码了 `HTTP_PROXY` / `HTTPS_PROXY`**——这是真凶。Hermes 每次启动都读它，**覆盖用户环境变量的任何修改**。只改系统代理或 `setx` 删环境变量都会被打回来，症状是「明明改过了还是连不上」。
2. 这台机的系统代理（`HKCU:\...\Internet Settings`，`ProxyServer=127.0.0.1:7890`）
3. 用户级环境变量 `HTTP_PROXY` / `HTTPS_PROXY`

Python 的 `urllib.request.urlopen` 与 openai SDK 的 httpx 都会读环境变量，所以模型请求被强制走代理，代理节点死就全断。

**为什么改了环境变量、也重启了应用，还是旧值（这条最坑）**：

- Windows 上 `setx` / `SetEnvironmentVariable(...,'User')` 只改注册表，**已在跑的进程不会重读**；连 `explorer.exe` 都缓存着登录时的环境，你从它拉起的任何新程序仍是旧值。
- Hermes 的 `.env` 加载**不覆盖** `os.environ` 里已存在的同名变量（dotenv 默认 `override=False`）。父进程带着旧 `NO_PROXY` 进来，`.env` 里写的新值就输不进去。
- 判据：`[Environment]::GetEnvironmentVariable('NO_PROXY','User')` 是新值、`env | grep NO_PROXY` 还是旧值 → 就是这条。

**一条命令定案是不是 explorer 缓存**：
```
powershell -NoProfile -Command "Get-Process explorer | Select Id,StartTime"
```
拿它的 `StartTime` 和改动环境变量的时间比：**explorer 比改动早 → 它手里是旧环境**，它拉起的每个进程（Hermes、开始菜单里的一切）都继承旧值。此时光重启应用没用，必须重启 explorer 再重启应用。

**重启 explorer 的正确姿势**（不影响已运行程序，只桌面/任务栏重绘）：
```
powershell -NoProfile -Command "Stop-Process -Name explorer -Force; Start-Sleep 4; if (-not (Get-Process explorer -ErrorAction SilentlyContinue)) { Start-Process explorer.exe }"
```
注意：explorer 换掉后，**只对「之后新启动的进程」生效**；已运行的 Hermes 还是旧值，要再重启一次应用。

**结论**：环境变量层天生不可靠，**所有关键路径必须在代码层兜底**（`_ALWAYS_DIRECT` 硬编码白名单），环境变量那层只当锦上添花，不当保证。要让它真生效只能重启 explorer 或注销一次。

**判据**：预览当前进程的环境（`env | grep -i proxy`）与 `.env` 内容对比——两者都在、用户变量删了也没变，就锁定 `.env`。

**修法（三层都要改，缺一层就反弹）**：

1. **`.env` 保留代理配置，`NO_PROXY` 覆盖全部直连域名**（清单以 `.env` 为唯一真值，勿写死条数）。**不要用「注释掉代理」的老办法**：CLI 脚本要访问 hopwriter 等国外 API，全删代理它们就全 000。正解是「保留代理 + NO_PROXY 写全」，让模型和国内站直连、只有翻墙目标走代理——这就是分层，不是全关。
   改前先备份 `.env.bak-<时间戳>`。**改完必须重启 Hermes 才生效**（`.env` 只在启动时加载），这一点要提前告诉老板，否则他会以为改了没用。
2. 删用户级 `HTTP_PROXY` / `HTTPS_PROXY`（`[Environment]::SetEnvironmentVariable(name, $null, 'User')`），保留 `NO_PROXY`。
3. 所有调模型的脚本用直连 opener，不要用裸 `urlopen`：
   ```python
   _opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
   with _opener.open(req, timeout=timeout) as r:
       ...
   ```
   已改：`scripts/其他/ask.py`、`grab_conatus_free.py`、`qiniu_maas.py`；`model_pack_router.py`（否决归档）、`模型AB.py`（并入 model-pack 技能）不再适用。

**浏览器是唯一需要代理的**：启动时单独给 `--proxy-server="http://127.0.0.1:7890"`，不要依赖系统代理/环境变量——这样代理挂了只影响浏览器，不影响写稿。

**改前先量一遍三方真值**：
```
curl -s -m 8 --noproxy '*' -o /dev/null -w "%{http_code}\n" https://api.tokenplus.cn/v1/models   # 401=可达
curl -s -m 8 --noproxy '*' -o /dev/null -w "%{http_code}\n" https://api.qnaigc.com/v1/models    # 200=可达
curl -s -m 8 -x http://127.0.0.1:7890 -o /dev/null -w "%{http_code}\n" https://www.hopwriter.com/ # 200=代理活
```

**验证修复**：故意把代理指向坏端口，模型仍应能调通：
```
HTTP_PROXY=http://127.0.0.1:9999 HTTPS_PROXY=http://127.0.0.1:9999 py scripts/其他/ask.py -t extract --file xxx.txt
```
返回正常 = 直连生效。

**`Server disconnected without sending a response` 的判读**：这是 HTTP 已建立后链路被中间层掐断（代理抖 或 上游对长请求超时），**不是 API 挂了**——同一刻 `curl` 探 `/models` 仍是 401 就证明服务可达。此时能做的两件：①去掉代理（治链路）②把单次请求缩短（开新会话/少塞大文件，治长请求）。**长会话 + 走代理 是两个风险乘在一起，会被反复掐在「做到一半」**。

**429 判读：先看限的是不是账号**。七牛报 `UID rate limit reached for TPD (oversea) for UID` 是 **按 UID 限当日 token**，同一账号下换模型（haiku → gpt-6.2-sol → opus）一样被挡——**别一个一个试模型浪费半小时**。对策只有两个：等次日配额刷新，或换到配额独立的平台（tokenplus）。单日额度被大作业吃光时，提前把"今晚还能跑多少章"算清楚，别把重点稿压在限流边上。

**429 的第二种：`rate_limit_rpm_exceeded` 是每分钟请求数，不是日额度**（2026-12-06 实测）。判据：错误体里写 `RPM` 而不是 `TPD`。成因是**并发开了多个 `ask.py --batch` 后台进程**——4 个进程各自 `--stagger 2`，瞬时请求叠在一起照样超。实测 4 并发 20 章成功 10 章、失败 10 章，金额照扣。对策：**一次只跑一个 batch 进程，`--stagger` 给 9-10 秒**；已经跑开的就等它退完再单进程重跑失败那几条（按文件 mtime 区分哪些章没更新）。

