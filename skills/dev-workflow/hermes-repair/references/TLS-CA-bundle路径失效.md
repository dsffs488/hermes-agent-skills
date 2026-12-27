# TLS-CA-bundle路径失效（自 SKILL.md 下沉，2026-12-19）

## 联网工具报「Could not find a suitable TLS CA certificate bundle, invalid path」

**症状**：`web_search` / `web_extract` 全挂，报错里带一条**绝对路径** `...\installs\<hash>\environments\<hash>\venv\Lib\site-packages\certifi\cacert.pem`，而那条路径实际不存在。

**根因**：跑着的 gateway 进程启动时继承的 `SSL_CERT_FILE` 指向一个后来被删掉的环境 venv。删环境不会改已经在跑的进程环境，于是每次 TLS 初始化都去读一条死路径。

**修法（不重启网关——老板在会话里时重启会中断对话）**：按报错给的路径把文件补回去，内容从任一还活着的环境或系统解释器的 certifi 复制：

```bash
E=$HERMES_DATA/installs/<install>/environments
mkdir -p "$E/<死掉的env>/venv/Lib/site-packages/certifi"
cp "$E/<活着的env>/venv/Lib/site-packages/certifi/cacert.pem" "$E/<死掉的env>/venv/Lib/site-packages/certifi/cacert.pem"
```

**验收必须真调一次** `web_search`（返回 results 才算修好），不是「没报错」就算。
**顺带记住**：`installs/*/environments/` 里删掉的 env 只要还被某个常驻进程引用，就会以这种形式复活成故障——删环境前后都要查进程占用（`Get-CimInstance Win32_Process` 看 `ExecutablePath`）并校 resolving 后的真路径。
