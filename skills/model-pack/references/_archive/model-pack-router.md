# 模型包路由代理：把跨平台七档做成选择器里的单一条目

> ⚠️ **本文记录 v4.1 七档时代（t0–t6/en）的实现细节，现行口径是 SKILL.md §0.1 的 v5.0 四档（L0–L3 基底）。** 通用机制（跨平台转发、假 key、/v1/models）仍然有效，档位名与表格已作废。


> 解决的问题：模型分散在两个平台（tokenplus 国产便宜、七牛只有海外），而 Hermes 的模型选择器**只能按 provider 分组**（一个 provider = 一个 `base_url`）。
> 老板要的是「只看到一个模型包，选哪个都不用管平台」。原生做不到，就用一个本机 HTTP 代理把它包起来。

## 1. 架构

```
Hermes ── provider: pack ──► 127.0.0.1:8787/v1  (本地路由代理)
                                   │  按 model 名查路由表
                                   ├─► https://api.tokenplus.cn/v1   (t1/t2/t4)
                                   └─► https://api.qnaigc.com/v1     (t0/t3/t5/t6/en)
```

- 模型 ID **就是真实模型名**（如 `deepseek/deepseek-v4.1-flash-1017`），代理只查它属于哪个平台，原样透传。
- 选择器里于是只有一组「PACK」，老板看到的是能认出的模型名，看不到平台。
- **不要用 `t0`/`t1` 这类代号当模型 ID**：老板看不懂（原话「好歹取一个名字啊」）。真实名还有个额外好处——绕过代理时同一串 ID 加 `--provider custom` 直接能调，不用记两套名字。
- 选档后无需任何额外配置：平台绑定在代理的路由表里。

## 2. 代理实现要点（脚本已存在，改路由表即可）

脚本：`$WORKSPACE\scripts\其他\model_pack_router.py`（纯标准库，只绑 127.0.0.1）。（归档说明：该历史脚本已不在该位置，`$WORKSPACE/scripts/其他/model_pack_router.py` 当前不存在，此处仅作历史记录保留。）

必须做对的四件事：

1. **路由表 `ROUTES = {真实模型ID: 平台}`**，转发时**原样透传 model 名**，只换 base_url 和签名；`/v1/models` 返回这 8 个 ID + 中文描述（`name` 字段）。早期用 `TIERS = {档位: (平台, 真实ID)}` 的做法已废（要去掉代号）。
2. **key 从 `config.yaml` + `.env` 现读**，不硬编码；转发时把本地假 key 换成各平台真 key。
3. **流式透传**：`stream:true` 时必须边读边写（`resp.read(1024)` + `wfile.flush()`），否则 Hermes 那边会卡到超时。
4. **路径去重**：`BASE[platform]` 已含 `/v1`，入站 path 也是 `/v1/chat/completions`——直接相拼会变 `/v1/v1/chat/completions` → 上游 404。用 `upstream_url()` 去掉重复段。

## 3. 注册 provider（命令序列）

```bash
hermes config set providers.pack.base_url "http://127.0.0.1:8787/v1"
hermes config set providers.pack.api_key "<REDACTED_KEY>"   # 假 key，自动进 .env
hermes config set providers.pack.api_mode openai
hermes config set providers.pack.models '["t0","t1","t2","t3","t4","t5","t6","en"]'
hermes config set providers.pack.discover_models false   # 不去探测上游 /v1/models
```

验证（每个档位都要跑到，别只验一个）：

```bash
curl -s http://127.0.0.1:8787/v1/models -H "Authorization: Bearer <REDACTED_KEY>"
hermes -z "只回答两个字：打包" --provider pack -m t2
hermes -z "只回答两个字：档位" --provider pack -m t4
```

## 4. 五个坑（都踩过）

1. **别名会劫持 `-m`**：只要同名 `model_aliases` 还在，`-m <名>` 会先命中别名，被换成 `provider=custom` 的直连路由，`--provider pack` 被丢掉。**两套机制不能共存**：把同名别名删干净（`hermes config unset model_aliases.<名>`），pack 作唯一入口。
2. **`model.default` 必须是当前 provider 的合法 ID**。默认仍是 `custom/deepseek/…` 时，`--provider pack` 不指定模型 → 代理收到 `deepseek/…` → 400。切到 pack 时要同时指定档位模型。
3. **picker 只列 `provider × model`，从不列别名**。查证处：`hermes_cli/inventory.py::build_model_options_payload` 遍历 providers，没有 aliases 分支。所以“让选择器显示别名”只能靠本代理这招，改 `model_aliases` 没用。
4. **代理是前台进程，重启即失效**。常驻三选一：Windows 计划任务（登录时启，最稳）/ 启动文件夹 `.vbs` 静默脚本 / 会话开工自检拉起。**前两种要在 `$AGENT_HOME` 外建东西，必须先得老板同意**。
5. **本地假 key 不是安全边界**：只绑 `127.0.0.1` 就够；不要监听 `0.0.0.0`，否则同一网络的人能白蹭两个平台的额度。

## 5. 配套：`ask.py`（基底/主编机制）

代理只解决「怎么调得到」；解决「谁去调」的是 `scripts\其他\ask.py`。

- 老板选的模型是**基底**，只拆活/判断/验收；具体活由 `ask.py -t <类型>` 派给对应档（类型表见 SKILL.md §0.1.5）。
- ask.py 先探 `/v1/models`（3 秒超时）判代理活着没，挂了直接退 3 并打印启动命令，不会静默变成基底自己干。
- **能算的不要派模型**：算术/对账/提量走 Python，0 元。

## 6. 什么时候不要用这招

- 只有一个平台、或档位不需要跨平台 → 直接用 `model_aliases`，别多养一个进程。
- 需要零故障的场景：代理是单点。留好后路——完整 ID + 原 provider 随时能绕过它（`--provider custom -m deepseek/…`）。
