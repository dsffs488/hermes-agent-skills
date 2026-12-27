---
name: session-cookie-reuse
description: 触发：脚本以站点登录态操作（番茄后台等）。提取全量cookie（含HttpOnly）供headless复用。
whenToUse: "要提取站点全量登录态 Cookie 供无头脚本复用时用。"
version: 1.0.0
author: hermes-curator
license: MIT
metadata:
  hermes:
    tags: [web-automation, cookie, playwright, login, session]
    related_skills: [edge-browser-automation]
---

# 登录态 Cookie 提取与复用

## When to Use
- 本地脚本（playwright/python）要以你的登录态操作站点（批量上传/发布/抓后台 API），但没有 9222 调试端口可用
- 站点只认浏览器 cookie（含 HttpOnly 登录态），curl/裸请求无登录态
- 需要把浏览器里已登录的会话迁移给 headless 脚本层复用

场景：本地脚本要以你的登录态操作某站点（批量上传/发布/抓后台 API），但站点只认浏览器 cookie，且没开 9222 调试端口。

核心思路：从已登录的浏览器页面一次提取全量 cookie → 落盘 JSON → 脚本层 `add_cookies` 建 headless 会话，页面内 `fetch` 同域 API 自动带 cookie。

## 1. 提取 cookie（必须 playwright，document.cookie 不够）

浏览器 MCP（browser-edge）的 `browser_run_code_unsafe` 跑：

```
async (page) => { return JSON.stringify(await page.context().cookies()); }
```

- 返回完整 cookie 数组：name/value/domain/path/expires/httpOnly/secure/sameSite —— **含 HttpOnly**（登录核心：sid/session/ttwid 等都在 HttpOnly 里）
- `document.cookie` 只能拿非 HttpOnly 的，登录态基本拿不全，不要用这条路
- 返回体可能很大（全域名几十个 cookie）——在 MCP 侧过滤目标域后返回，或接受全量在主会话侧筛选

## 2. 落盘

- run_code 沙箱内 `require` / `import()` 均不可用（`ERR_VM_DYNAMIC_IMPORT_CALLBACK_MISSING`），**无法直接写文件**——在主会话侧用 write/execute_code 把返回的 JSON 存成 `<站点>_cookies.json`
- 只保留目标域（如 `.fanqienovel.com` / `fanqienovel.com`）的 cookie；跨域无关 cookie 不必要

## 3. 脚本侧复用（python + playwright）

```python
from playwright.sync_api import sync_playwright
import json
p = sync_playwright().start()
browser = p.chromium.launch(headless=True, channel="msedge")   # 用系统 Edge 内核，伪装更逼真
ctx = browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 Edg/126.0.0.0")
ctx.add_cookies(json.load(open("cookies.json", encoding="utf-8")))
page = ctx.new_page()
page.goto("https://站点/main/", wait_until="domcontentloaded")
# 页面内 fetch 同域 API 自动带 cookie：
r = page.evaluate("async (u)=>{const r=await fetch(u,{credentials:'include'});return await r.json();}", url)
```

- `channel="msedge"` 用系统 Edge 而非捆绑 chromium，反爬伪装更好
- headless 建议配桌面版 UA
- 若需要请求参数（如番茄 msToken），监听页面响应 `page.on("response")` 从真实请求 URL 抓

## 4. 验证

先调一个只读 API（如分卷列表/作品列表）确认 `code==0 / success`，再跑批量写操作。别上来就批量写——先验证登录态。

## 5. 有效期与维护

- 登录 cookie 过期时间在 `expires` 字段：sid 类 ~1 个月，长时 ticket 类（ttwid/d_ticket）~1 年
- 过期后重新从浏览器页面提取一次即可；cookie 文件放脚本目录，脚本初始化时检测到缺失/失效自动回退到开 9222 调试端口（保留双通道）

## 实战案例

- 番茄作家后台（fanqie_cookies.json + fanqie_api.py，小说 scripts 目录）：批量上架草稿箱 107 章 / 1.5 分钟 / 0 失败；分卷、章节列表、新建章节、覆盖草稿全走页面内 fetch
- 同法可扩展：起点作家后台、抖音、小红书等一切有登录态的 web 平台

## 坑清单

- document.cookie 无 HttpOnly → 用 page.context().cookies()
- run_code 沙箱无 require/import → 主会话落盘
- add_cookies 的 sameSite 字段用 'Lax'/'Strict'/'None'（playwright 原样返回原样传入即可）
- 不同域 cookie 混在一份 JSON 里 add_cookies 没问题，但只留目标域更干净
- 脚本端若用普通 chromium 内核被反爬拦，换 channel="msedge" + 桌面 UA 重试