# desktop-workbench浏览器（自 SKILL.md 下沉，2026-12-19）

## 把桌面 UI 搬进浏览器（hermes-workbench）

给手机/平板/局域网里其它设备用桌面界面时装社区插件 `hermes-workbench`（作者 sxuff，非 Nous 官方）。

```bash
hermes plugins install hermes-workbench --yes-deps
hermes plugins enable hermes-workbench
hermes workbench open      # 首次会 npm install + Vite 构建，几分钟
hermes workbench status    # Backend (port 9119): ready / Interface: Hermes desktop UI
hermes workbench stop      # 只停它自己启动的 dashboard
```

**实测要点**：
- 要 Node（实测 v26.12.1 可用），没装先装。
- 后端监听 `0.0.0.0:9119`，**局域网可直连**，所以要上手机必须设登录密码：`hermes dashboard password`（写凭据，归老板自己操作）。
- 不设密码时页面停在「Open Hermes from your terminal」提示——**这不是坏了**，是本机终端登录模式。
- **绝不把 9119 映射到公网**（路由器端口转发 / 内网穿透）：等于把文件、记忆、账号凭据全暴露。只用局域网，或自己上 VPN。
- 每次 Hermes 本体升级后首次 `open` 会重新构建，慢是正常的。

**坑**：查技能内引用要**指定具体子目录或文件**——对 `技能/` 根目录做整树内容搜索会命中 `技能/.hub/index-cache/` 里的云端索引缓存（十万+ 条技能目录，单文件千万字符级，删了会自动重下，但重下后一样大），一次就能把上下文炸掉。机制与修法见 `$SKILLS/dev-workflow/agent-toolchain/references/杂项-bundled技能与全目录搜索.md`。
