## 发布操作（RRL）——细则唯一真源在 oversea-publish

发章 SOP 只在 `oversea-publish` 技能里维护一份（URL 拼写陷阱与建章入口、TinyMCE/FormData 两条提交路、IPC 5s、NO_NAV 语义、批量连发、OAuth 登录、上线判定、汇报口径），发章前读那一份，**不要在本技能里另存发布细节**。常驻三条：

1. 正文框是 TinyMCE：`page.fill()` 必超时、直赋 `.value` 静默失败（URL 不动、无草稿、无报错），必须 `tinymce.get('contentEditor').setContent(html)` + `ed.save()` + `triggerSave()` 再点 Publish Chapter。
2. `NO_NAV` / 点完 URL 不动 ≠ 失败，**严禁据此重发**；先跑后台章节列表审计定性。
3. 上线只认副作用（后台 `chapters/list/<fid>` 行 / `/fiction/syndication/<fid>` RSS）；章节页 `/fiction/chapter/<id>` 只用 id 才 200，自拼 slug 必 404。

- **浏览器通道故障恢复**：browser_exec 报 `CDP 9222 unreachable` = Edge 调试实例掉了，用 terminal(background=true) 重拉 `msedge.exe --remote-debugging-port=9222 --user-data-dir="C:\Users\<user>\AppData\Local\hermes-edge-debug" about:blank`（RRL 登录态在此 profile；前台命令禁用 `&` 后台化，必须 background=true），再起新 browser_exec 会话验证登录态。
  - 拉起细节（MSYS bash 实测）：exe 真路径 `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`——**目录名是 `Microsoft\Edge`，中间没有空格**，写成 `Microsoft Edge` 直接 WinError 2。`cmd //c start "" <exe> ...` 会开一个 cmd 窗口而**不启动浏览器**（无报错），改 Python `subprocess.Popen([exe, '--remote-debugging-port=NNNN', '--user-data-dir=<profile>', '--no-first-run', 'about:blank'])` 稳。**每个端口必须配自己的 user-data-dir**，与已在跑的实例共用会静默并进去、新端口根本不监听。起完 sleep 8–10 秒再 `curl -s http://127.0.0.1:NNNN/json/version` 确认，别立刻判失败。
- **改标题/改元数据后的回读判据**：公开章节页（`royalroad.com/fiction/<id>/<slug>/chapter/<cid>`）走 CDN，改完马上读会拿到**缓存旧标题**，看起来像“没保存上”；正式回读用作者后台章节编辑页（`/author-dashboard/chapters/<id>/` 的 edit 视图）或页面内嵌 JSON。批量改标题时用 `--limit + --gap` 分批跑并逐章回读，解析走内嵌 JSON（标题含全角冒号时 HTML 文本会变形）。
- curl 直连与 web_extract 抓取器对 RRL 均被 Cloudflare 挡（403 / 504 / SSL EOF），不代表代理断了——判代理通断用 Google 静态资源等低防爬目标，平台页面（含公开 stats 页读数）一律走 Edge CDP 浏览器通道。
