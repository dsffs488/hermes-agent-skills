---
name: windows-offline-app-network-block
description: "让离线授权软件彻底不联网，且不影响启动。"
whenToUse: "要让离线授权软件彻底断网又不影响启动时用。"
---

# 让离线授权软件（Adobe PS 等）彻底不联网

## When to Use / 何时用
用户说"软件还能用，只是不能联网/不能登录，怕它自己联网把授权刷掉"——要给本机离线可用软件做网络封锁，且**不能影响软件本身启动**。

## 关键前提：先探防火墙是否真的在跑
**别上来就建防火墙规则。** 本机（2026-10-19 实测）Windows 防火墙三个 profile **全部 `Enabled=False`**（腾讯电脑管家接管，`HKLM\SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy\StandardProfile\EnableFirewall = 0`）→ 这时 `New-NetFirewallRule` 能成功创建、`Get-NetFirewallRule` 也能查到 27 条全部 Enabled/Block，但**实测外联照样通**（假阳性）。

探测一行：
```bash
powershell.exe -NoProfile -Command 'Get-NetFirewallProfile | Select-Object Name,Enabled,DefaultOutboundAction'
```
Enabled 全 False → **防火墙路线作废，直接走 hosts**。

## 主路线：hosts 拦授权域名
```python
p = r"C:\Windows\System32\drivers\etc\hosts"   # 先备份！
block = """# ==== Hermes: Adobe 授权/遥测域名封锁 (日期) ====
127.0.0.1 activate.adobe.com
127.0.0.1 ims-na1.adobelogin.com
127.0.0.1 cc-api-data.adobe.io
# ==== end Adobe ===="""
cur = open(p, encoding='utf-8', errors='ignore').read()
if "Hermes: Adobe" not in cur:
    open(p, 'a', encoding='utf-8').write("\n" + block)
```
必须用 `# ==== ... ====` 起止标记包住，撤销脚本才好整段删。**写完 `ipconfig /flushdns`**。

## Adobe 必拦域名（2026-10-19 实测 22 条有效）
activate.adobe.com / activate.wip.adobe.com / activate-sea.adobe.com / activate-sjc0.adobe.com / practivate.adobe.com / ereg.adobe.com / wip.adobe.com / adobeereg.com / lm.licenses.adobe.com / lmlicenses.wip4.adobe.com / na1r.services.adobe.com / na2r.services.adobe.com / na1e.services.adobe.com / hlrcv.stage.adobe.com / prod.adobegenuine.com / genuine.adobe.com / cc-api-data.adobe.io / ic.adobe.io / sstats.adobe.com / adobeid-na1.services.adobe.com / ims-na1.adobelogin.com / ccx.adobe.io

⚠ 别写 `127.0.0.1 0.0.0.0` 这种垃圾行（手滑会混进去，写后必查）。

## 验证（必须做，别只看规则存在）
用**软件自带的 node.exe** 发请求，比系统 node 更能代表软件真实行为：
```bash
cd "$TMPDIR"
cat > ntest.js <<'EOF'
const https=require('https');
const req=https.get({host:'activate.adobe.com',port:443,path:'/',timeout:6000},r=>{console.log('CONNECTED',r.statusCode);process.exit(0)});
req.on('error',e=>{console.log('BLOCKED',e.code);process.exit(0)});
EOF
"D:/ps/Adobe Photoshop 2026/node.exe" ntest.js
# 期望 BLOCKED ECONNREFUSED；www.adobe.com 应仍 CONNECTED（只封授权域名，不封官网）
```
再 `ping -n 1 activate.adobe.com` 确认解析到 127.0.0.1。

## 另一路线：关掉软件自带的云同步组件（改名 exe，不碰网络）

用户说「关掉这个云同步，我不用它的云服务，我机器内存够」时，要停的是**本地常驻组件**，不是封域名——hosts/防火墙都拦不住本地进程锁文件。实测 WPS：`wpscloudsvr.exe` 长期 Not Responding 反复锁住 xlsx，`os.replace` 一直 PermissionError，还有「改完文件又被回滚」的嫌疑。

做法（全部可回滚：去掉 `.disabled` 即恢复）：

1. 先停在跑的：`taskkill /F /IM wpscloudsvr.exe`（连带 `wpscloudlaunch.exe`）。
2. 把组件改名：每个安装版本目录下 `wpscloudsvr.exe`、`wpscloudlaunch.exe`、`wpscloudsvrimp.dll` → 加 `.disabled` 后缀（WPS 装在 `D:\WPS Office\<版本>\office6\`；多版本共存要**子目录全部遍历**，先 `ls -d` 拿到版本清单再循环，别只改当前那个）。
3. **验证两层**：① `tasklist | grep -i wpscloud` ＝ 0；② 用 COM 真开一次主程序并读回一格值（`KET.Application` 开表 → 读某格 → 关闭），确认组件禁用**没把主程序搞坏**。只验①不够。
4. 再跑一圈确认**自愈没发生**：开一次、关一次软件后再查一次进程；仍为 0 才算关死。
5. 回滚方法写进 `$AGENT_HOME\恢复\<软件>云服务禁用记录-<日期>.md`（改了哪 5 个文件、怎么恢复、升级会装回来）。

坑：
- **软件升级/修复安装会把 exe 装回来**，重启后若进程再现，重跑一次改名即可（写在记录里，别当 bug）。
- 先看云缓存目录有没有真业务数据再动手（`HKCU\Software\Kingsoft\Office\6.0\Common\CurrentWpsCloudCachePath` 指向的目录）：缓存里都是历史云盘文件、没业务件时，「文件被回滚」不能全赖云同步，别把它当唯一嫌疑写进结论。
- 同一套思路适用于其他带 `*cloudsvr`/`*sync.exe`/`*update.exe` 常驻子进程的桌面软件：**改名 > 删文件**（可回滚、升级前不需要重装）。

## 启动验证：窗口截图别用 CopyFromScreen
PS 启动后 `MainWindowTitle` 有值但可能不在前台 → `CopyFromScreen` 抓到的是别的窗口（假阴性：以为没启动）。用 **PrintWindow(hwnd, hdc, 2)** 直接抓该窗口位图，才能看到真实 UI。hwnd 从 python ctypes `EnumWindows` + `GetWindowThreadProcessId` 按 pid 过滤取。

## 撤销
落一个可双击的撤销脚本（整段删 hosts 段 + flushdns），路径 `$WORK_DIR\工具\脚本\windows\撤销Adobe域名封锁.ps1`。

## 坑
- `Disable-ScheduledTask` 对 `\SoftLanding\S-1-5-21-...\SoftLandingCreativeManagementTask` 报"拒绝访问"（任务 ACL 只给 Everyone Delete/Read，无 WRITE_DAC）→ 禁不掉，别死磕；hosts 已能拦住它联网。
- PowerShell 输出中文在 git-bash 里乱码（GBK/UTF-8 冲突），判断结果看英文关键字（ROOT/UNIQUE/RULES_CREATED/BLOCKED）而非中文。
- `Get-ChildItem -Path` 多路径 + `-Recurse` 在 `$ErrorActionPreference='Continue'` 下可能静默返回 0 个 → 改 `-LiteralPath` 单路径循环。
