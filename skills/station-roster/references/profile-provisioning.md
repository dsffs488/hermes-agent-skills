# 新工位 profile 配置配方（实测可复现）

> 要新建一个能进群聊、能上派工看板的经理工位时用。单次全流程约 10 分钟。

## 1. 创建

```
hermes profile create <name> --clone-from <模板profile> \
  --description "<域 + 干什么 + 用什么模型>" --no-alias
```

- `description` 会被 kanban decomposer 用于**按角色**路由，必须写清域，不能空。
- `--clone-from` 复制 config / .env / SOUL / skills；**memories 会建独立目录，不是 junction**。
- 报 `WinError 5` + staging 目录被占用：`rm -rf profiles/.<name>.staging-*` 后重试一次。

## 2. 配置（四个必改项）

1. 模型：`hermes -p <name> config set model.default "<model-id>"`，再 set `model.provider`。
2. `providers.*.api_key` 一律 `${ENV}` 变量，**不留明文**（clone 会带上源的明文 key）。
3. **`.env` 补 key 变量（最易漏，必查）**：
   profile 的 `.env` 是独立的，config 里写 `${HERMES_PROVIDER_MANAGER_TOKENPLUS_API_KEY}`，
   但该 profile 的 `.env` 没有这个变量 → 展开成空串 → **401「API key invalid」**，
   报错看着像 key 失效，实际是变量未定义。

   检查：`grep -c MANAGER_TOKENPLUS <profile>/.env`，为 0 就追加（值从主 `.env` 抄，
   同时补 `SUBAGENT_TOKENPLUS`）。
4. **`platforms.a2a.extra.port`（否则端口永远起不来）**：
   ```yaml
   platforms:
     a2a:
       enabled: true
       extra:
         port: <按主 config a2a_agents 分配>
   ```
   不写这段，gateway 重启后该 profile 不监听端口，`curl /health` 返回 **000**；
   日志里不会有报错，看着像「重启没生效」。改完还要在**主** `config.yaml` 的
   `a2a_agents` 补一条（url + capabilities）才能 `a2a_call`。

## 3. 记忆（必须独立）

- 判定：`os.path.isjunction(profiles/<name>/memories)`（**`islink` 对 junction 返回 False，不能用**）。
- 是 junction → `os.rmdir()` 只删链接、目标不动，再 `makedirs` 建真目录。
- 写 `MEMORY.md`（业务工位 ≤2,000 字符 / 能力工位 ≤1,000）+ `USER.md`（≤800，精简版老板画像）。
- 记忆只放「会改变动作」的口径，不放业务细节；细节留指针指向技能 `references/`。

## 4. SOUL（≤600 字符）

身份 / 域 / 铁律 / 不接什么 / 输出格式。不写业务细节（那归记忆），不复制主 SOUL。

## 5. 上线

```
hermes gateway restart          # 被 live session 拦住时加 --yes（会断当前会话）
hermes -p <name> -z "只回复：就绪"   # 验证能出文本
```

新 profile 不重启 gateway 就不服务，新端口 curl 返回 000。

## 6. 验收清单

| 项 | 命令 | 期望 |
|---|---|---|
| 模型 | `hermes -p <n> config get model` | 目标模型 + provider |
| 活 | `hermes -p <n> -z "只回复：就绪"` | 出文本 |
| 记忆独立 | `os.path.isjunction(memories)` | False，且各 profile md5 不同 |
| 端口 | `curl /health` | 200 |
| assignee 有效 | `hermes profile list` | 名字在列 |

## 7. 坑（都踩过）

- **assignee 写不存在的名字 = 死卡**：kanban 只按 profile 名派工，写中文名或没建的 profile，卡永远停在 ready，不报错。卡上 assignee 写英文 profile 名，中文名只写进标题给人看。
- **heredoc 写 Windows 路径会炸**：python heredoc 里 `\a` = BEL(0x07)，`$AGENT_HOME` 变成 `D:` + 控制字符 + `gent`，文件看起来正常但**路径查不到**。写路径用 `write_file` 直写或 raw string；写完自查 `b'\x07' in open(p,'rb').read()`。
- **clone 会带上源的明文 key**：建完必须扫一遍 `grep -n api_key profiles/<n>/config.yaml`，明文就换 `${ENV}`。
- **多 profile 同时改 config**：逐个 `hermes -p <n> config set` 串行跑，并行会抢同一把锁。
- **profile 名只能是 ASCII**：`hermes profile rename suanzi 算子` 直接被拒（`_PROFILE_ID_RE` 要求小写字母/数字/`-`/`_`，≤64）。中文只能做**显示名**：桌面端 `labels.ts` 的 `displayName()` 优先级是 `meta.title` → `ui_meta['hermes-bots'].title` → `bot.display_name` → slug。改显示名只改这一层，**不要动 profile id**——动了 a2a_agents、kanban assignee、群成员、记忆路径全要跟着改。
