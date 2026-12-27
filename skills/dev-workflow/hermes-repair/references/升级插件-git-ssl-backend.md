# 升级插件-git-ssl-backend（自 SKILL.md 下沉，2026-12-19）

## 升级插件（`hermes plugins update`）

**先 `hermes plugins check-updates --json` 看全量**（表格版会被截断，`--json` 给每个插件的精确 `current`/`latest`/`min_hermes`，后面手工补装要用这些 sha）。升级前把要动的插件整个目录拷到 `_备份/插件-升级前-<日期>/`——插件升级是原地覆盖，没有自动回滚。

**坑①（正解）：一个 `GIT_SSL_BACKEND=openssl` 环境变量就够，改 `git config --global` 反而无效。**

`hermes plugins update` 走 `hermes_cli._subprocess_compat.noninteractive_git_env()`，它把 `GIT_CONFIG_GLOBAL`/`GIT_CONFIG_SYSTEM` 指向 `os.devnull`，所以用户 `git config --global` 里的 `http.proxy`/`http.sslBackend` **全部失效**；它还会主动 `pop` 掉 `GIT_CONFIG_COUNT`/`GIT_CONFIG_KEY_*`。但 `os.environ` 的**真实环境变量**会原样继承。

```bash
export GIT_SSL_BACKEND=openssl
export HTTP_PROXY=http://127.0.0.1:7890 HTTPS_PROXY=http://127.0.0.1:7890 ALL_PROXY=http://127.0.0.1:7890
export GIT_TERMINAL_PROMPT=0
hermes plugins update <name>
```

`GIT_SSL_BACKEND` 是 git 的**环境变量**（不是 config），能穿透隔离。Windows 默认 schannel 走代理常见 `schannel: failed to receive handshake, SSL/TLS connection failed`，换 OpenSSL 后端即通（实测整个 official-plugins 仓库 ~20s 拉完）。这条路子干净：catalog 记录由 hermes 自己写，不用手工补元数据。

**先证网络再动 hermes**：`curl -x http://127.0.0.1:7890 -sI -o /dev/null -w "%{http_code}" https://github.com` 返 200、`git -c http.proxy=... -c http.sslBackend=openssl ls-remote <url> HEAD` 能出 sha，就说明网络没问题，别再往网络方向查。

**坑②：大插件包仍可能 `invalid index-pack output`。** 带大依赖的（`google`、`hermes-mobile-app-connector`）包传输被切，报 `fatal: fetch-pack: invalid index-pack output`。别反复重试同一命令——用兜底方案手工取（见下），然后**改 `.install-metadata.json` 真值**。

**坑③：失败时退出码仍是 0。** 它把 `Error: Could not download...` 打到 stdout 然后正常退出。**必须 grep 输出里的 `✓ Plugin <name>` 判定成功，不能信 `$?`。

**验收：**`hermes plugins list` 看 `Version` 列变了；`check-updates --json` 里 `update_available` 变 false；网关自己热加载，不用重启；最后跑 `hermes chat --oneshot -q "回复两个字：正常"` 确认模型链路没被插件升级带坏。

**兜底：手工取包 + 改真值（不推荐，仅当 CLI 彻底不通）**

```bash
git -c http.proxy=http://127.0.0.1:7890 -c http.sslBackend=openssl \
    -c http.postBuffer=1048576000 clone --depth 1 --single-branch \
    https://github.com/NousResearch/hermes-official-plugins repo2
```

- **不要用 `--filter=blob:none`**：blobless clone 每读一个文件都回源拉 blob，`git archive` 会卡死超时（实测 300s 无输出）。`--depth 1 --single-branch` 才是一次下完的写法。
- 拷文件到 `Hermes/data/plugins/<name>/`（跳过 `__pycache__`），保留本地 `.env`。
- 改 `Hermes/data/plugins/.install-metadata.json` 里该插件的 `catalog.pin`、`catalog.sha`、`revision` **三处**都要改成新 40 位 sha。**只改 `.hermes-catalog.json` 无效**——源码注释写明它只是「CONVENIENCE COPY」，权威是 `.install-metadata.json` 的 `catalog` 块。
- `--ref HEAD` 会被拒（只认完整 40 位 sha）。shallow clone 里 `git cat-file -e <sha>` 报缺失是正常的（无历史），用 `plugin.yaml` 的 `version:` 确认新旧。
- **多 profile 下每个 profile 各存一份插件，版本可以不同**。`check-updates` 只报当前 profile；工位那份要 `grep -H "^version" data/plugins/<名>/plugin.yaml data/profiles/*/plugins/<名>/plugin.yaml` 逐个看。判新旧先看 `version:`，version 相同再比 `adapter.py` 的 sha256，sha 不同再用去掉 `\r` 后的 `difflib` 判是不是只有 CRLF 差异——判法与门道见 `references/网关消息通道-微信iLink与重启通知.md` §6.1。
