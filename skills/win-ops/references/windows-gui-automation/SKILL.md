---
name: windows-gui-automation
description: "Use when 自动化 Windows GUI 软件。pyautogui 视觉定位，uiautomation 局限。"
whenToUse: "要用 pyautogui 视觉定位自动化 Windows 桌面 GUI 软件时用。"
domain: windows
---

> ⛔ 历史参考：`D:\Hermes` 已于 11-14 删除，勿照跑。

# Windows GUI 软件自动化（AI 驱动）

> 2026-08-30 剪映自动化实战沉淀。场景：AI 需要操作用户桌面软件（剪映导入/导出、点按钮），但软件无 API、无命令行接口。

## 适用场景
- 剪映（视频导入/配乐/导出/发布前的界面操作）
- 达芬奇（GUI 操作，脚本 API 另见 douyin-video-production 技能）
- Photoshop、QQ/微信等无自动接口的桌面程序

## 三通道（按优先级）

### 1. 官方/社区自动化库（最好）
- 剪映：pyJianYingDraft（D:\Hermes/plugins\参考项目\davinci\jianyindraft）——程序生成剪映草稿（draft_content.json + draft_meta_info.json），剪映打开即识别；自带 JianyingController（uiautomation 驱动，但**仅支持剪映6及以下**）
- 达芬奇：官方 Scripting API（详见 douyin-video-production 技能第5节）

### 2. pyautogui 视觉定位点击（通用兜底，实测可用）
核心思路：截屏 → **vision_analyze（千问云 qwen3.8-flash 原生多模态）** 实时定位元素坐标 → pyautogui 点击。
  ⚠️ 原方案用本地 `ollama qwen2.5vl:7b`，**该模型与 Ollama 于 2026-10-29 已移除**，勿再执行 `ollama run`；同理下文所有「关掉 ollama 省内存」条目已不适用。
工具脚本：`$WORK_DIR\工具\脚本\宣传\jy_auto.py`（2026-09-03 已从工作脚本库迁移）
- `locate("找到XX按钮，给出中心坐标x,y")` → 自动截屏+视觉定位+点击
- 关键：提示模型截图原始尺寸（px），模型按原尺寸给坐标；模型看到缩略图→换算回原图（x*W/sx）
- pyautogui 截屏是物理分辨率（如 2560x1440），PowerShell 截屏是 DPI 缩放后（如 1707x960）——坐标基准要一致

### 3. uiautomation 控件树（部分有效）
- 传统 Win32/WPF 应用：可用（找窗口、枚举子控件、Click）
- **新版剪映 QML 控件树虚拟化**：uiautomation 只能看到顶层窗口（HomePage_QMLTYPE_XXX），读不到子控件——这就是 JianyingController 仅支持剪映6的原因。QML 应用按钮坐标点击是唯一通用解法

## Electron / Chromium 壳应用（Hermes 桌面端、VS Code 类）

这类窗口的 UIA 树是**真实可穿透的**（Chromium accessibility tree），和上面的 Flutter/Qt 自绘正好相反。四条规矩：

- **能读名字就按键名/自动化 id 找，绝不先点坐标。** `Name` 是界面文案（中文通常可读），先 dump 再点：`FindAll(Descendants, TrueCondition)` → 取 `ControlType.Button` + `Name` + `BoundingRectangle` 中心。写死的坐标在窗口移动、布局切换、面板开关后必错——实测按旧坐标点，落进了窗口关闭按钮，弹出「仍有会话在跑，确定退出？」的确认框，**差一步打断正在运行的任务**。
- **dump 必须落 UTF-8 文件再读。** PowerShell 控制台是 GBK，中文 `Name` 直接打到 stdout 会变成乱码（`���ز����`），既无法核对是哪个按钮也认不出「隐藏右侧栏」vs「关闭」。写法：`[System.IO.File]::WriteAllText($p, ($rows | ConvertTo-Json -Compress), [System.Text.Encoding]::UTF8)`，再用 `python -c "json.load(open(p, encoding='utf-8-sig'))"` 逐行打印。
- **优先 `InvokePattern.Invoke()`，鼠标只做兜底**：`$el.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()` 不吃前台、不受遮挡影响、不会点空；`SendKeys` 和 `mouse_event` 需要窗口真有焦点，焦点被抢就静默点到别处。
- **overlay / 弹层经常不在 UIA 树里**：portal 或 canvas 渲染的浮层（布局面板、选择器、右键菜单的子视图）`FindAll` 返回 0 个匹配是常态，不是匹配条件写错。判据：窗口其它区域的元素都能正常 dump、只有这块为空 → 转截图 + `vision_analyze`，或把「你点这一下」交给用户，别再枚举。

**同一目标连点两次不对就停手**（本页「试错纪律」同理）：连点会撞出确认弹窗，把无害误点升级成有损操作。停下来先重新 dump 一次名字，确认上次点到的到底是什么。

## WinForms / Win32 经典控件（本机自建面板类）：UIA 常常枚举不到按钮

实测 PowerShell + `System.Windows.Forms` 起的自建面板（如「风扇模式」`ghostdeck-panel.ps1`）：

- `AutomationElement.RootElement.FindFirst(ProcessId 条件)` 能拿到窗口，但 `FindAll(Descendants, ControlType.Button)` **返回 0 个**（UIA 的 WinForms 桥没挂上）。别以为窗口是空的，转 Win32：
  ```powershell
  EnumChildWindows($formHwnd, cb, 0)   # 每个子控件 GetClassNameW + GetWindowTextW，class 含 BUTTON 就是按钮
  SendMessage($btnHwnd, 0x00F5, 0, 0)  # BM_CLICK，等价于点一下；不需要前台/焦点
  ```
  `formHwnd` = `(Get-Process -Id $pid).MainWindowHandle`。按钮按 `GetWindowTextW` 的中文文案匹配，别按索引（控件顺序会变）。
- **验证状态要读控件文本，不要只看进程在不在**：面板的「当前模式: XX」就是同级的一个 STATIC 子控件，点完等 5–8 秒重扫一遍文本 + 读业务侧真值（`--status` 的 profile / state 文件），两边一致才算生效。
- **弹窗错误文本可以程序化读出来，不用截图**：`wscript`/`powershell` 卡住不动时，枚举该 pid 的顶层窗口（`Get-Process -Id $p | Select MainWindowHandle`，非 0 就是有窗口）→ `EnumChildWindows` 把所有 `Static` 文本打出来，弹窗正文就是报错原文（`.ps1` 自己 `MessageBox::Show` 的内容同理）。**进程卡着不退出 + 有主窗口标题 = 在等用户点「确定」**，不是死循环。
- **复现用户点的是哪条链路**：快捷方式 `.lnk` 用 `WScript.Shell.CreateShortcut()` 读 `TargetPath`/`Arguments`（本机很多是 `wscript.exe <脚本>.vbs`），然后按同一条命令起一遍，每 2 秒采样 `Win32_Process.CommandLine` + `MainWindowTitle` 看它卡在哪一跳（wscript → pythonw → powershell 逐级）。

## 自绘 GUI（Flutter/Electron canvas、无控件树）的可靠点击法

这类窗口（机场客户端、新版 Flutter 工具）是**整块 canvas**：没有任何子控件，`computer_use` 的 ax 模式只能看到窗口壳，只能用截图定位。但截图定位之后，**点不点得动是另一个坑**：

1. **`computer_use` 的 click 对自绘窗口可能是空点**：点了不下十次、窗口毫无变化，也不报错——底层是把鼠标消息 post 给窗口，自绘框架常直接丢弃。判据：拿一个**可观测后果**验一次（比如点最小化看窗口是否消失），验不通就换路子，别连点硬碰。
2. **事件用 ctypes `SendInput` + `MOUSEEVENTF_ABSOLUTE`**（`dx=x*65535/屏宽`，`dy` 同理）。这是硬件级事件，框架绕不过去。`mouse_event` 与 `PostMessage(WM_LBUTTONDOWN/UP)` 对 Flutter 都**无效**——它只认真实指针输入。
3. **先拿前台，再点；拿到没拿到要断言。** `SetForegroundWindow` 的返回值不可信，必须查 `GetForegroundWindow()==hwnd`，**不成立就不许点**——否则事件落在当前前台窗口上（实测把点击打进了 Hermes 自己的窗口，白跑一轮）。
   ⚠ **用户正在这台机器上用别的程序时，一律不要代他点**：把目标窗口还原并置前（`ShowWindow(9)` + `BringWindowToTop`，**不点击**），让他自己点那一下。合成点击落在前台窗口上，会真的打进他正在编辑的文档（光标被挪、误输入），这已经不是白跑而是**动了用户的活数据**。「置前」和「点击」必须拆成两步，中间交给人。
   **自查信号：截图里出现的是别的程序 → 你的点击也落在那个程序上。** `ImageGrab.grab(bbox=GetWindowRect())` 抓的是屏幕像素不是窗口内容，目标窗口被遮挡时截到的是上层程序；看到这种图立刻停手，别再把图当「窗口无变化」的证据继续点。
   拿前台唯一稳定可行的办法是 **ALT 键解锁**：`keybd_event(VK_MENU,0,0,0)` → `SetForegroundWindow(hwnd)` → `keybd_event(VK_MENU,0,KEYEVENTF_KEYUP,0)`。`SetWindowPos(TOPMOST)` 与 `AttachThreadInput` 两条路实测都拿不到前台，别在那上面耗。
   Flutter 页面内容在 `FLUTTERVIEW` 子窗口里收输入，但前台正确时对主窗口发 `SendInput` 即可命中，不必单独发给子窗口。
4. **抓窗口内容用 `PrintWindow(hwnd, mdc, 2)`**（`2`=PW_RENDERFULLCONTENT），能拿到被遮挡窗口，比屏幕截图可靠（`SetForegroundWindow` 失败导致截到终端/Hermes 的坑一并绕开）。
   ⚠ 但 Flutter 内容按 **1:1 逻辑像素画在位图左上角**，右侧与下方是空白填充 → **图内坐标就是窗口内坐标，不要再乘 DPI 比例**。窗口被 `SetWindowPos` 改过大小后位图尺寸会变、内容仍按旧尺寸画在左上角，所以先用亮像素包围盒确认真实内容范围再定位。
5. **必须 `shcore.SetProcessDpiAwareness(2)` 再读几何**：非 DPI-aware 进程在 150% 缩放下 `GetSystemMetrics(0)` 返回 1707×960 而实际 2560×1440，`GetWindowRect` 同理——不先设坐标准错 1.5 倍，而且错得很难察觉（截图像是对的）。
6. **坐标换算别用 som 的 bounds**：那是 driver 自己的虚拟坐标系，和屏幕像素不是一套。正确基准 = `GetWindowRect(hwnd)` 拿真实矩形（可能远小于截图，实测截图 1006×862 而窗口只有 680×580），再按比例把截图坐标映射到屏幕：`screen_x = left + shot_x*(w/w_shot)`。
7. **列表/网格用像素行带量，别肉眼估**：按 `sum(px[x,y])>60` 统计行/列上的非背景像素，取连续行段就得卡片行/列边界（比看截图数格点稳）。找圆形主开关同理：取四角像素作背景色，在底部 30% 区域按色差找唯一显著色块算圆心。
8. **点完必须有新鲜证据**：重截图，或读业务侧可观测值（如代理客户端切节点后 `curl -x <proxy> https://api.ipify.org` 出口 IP 变了才算切成功，或 `:7892` 开始 LISTENING）。「命令没报错」不算点击生效。
9. **`ctypes.Rect` 不存在**，矩形类型用 `ctypes.wintypes.RECT()`；`EnumWindows` 回调里写错会静默抛异常，表现为“窗口枚举到 0 个”而不是报错。

### Qt 自绘应用（微信 PC 4.x 及各类 Qt 客户端）

Qt 自绘和 Flutter 是同一类问题：**UIA 只能看到窗口壳**。实测微信 4.x（进程 `Weixin.exe`，窗口 `Name='微信'`、`ClassName='Qt51514QWindowIcon'`）递归到深度 3，`GetChildren()` 只返回两个 `PaneControl`（`Weixin`、`MMUIRenderSubWindowHW`），会话列表、输入框、按钮一个都不暴露。别在上面继续加深度试探，直接转键盘／坐标路径。

- **别用类名判微信窗口**：类名是 `Qt51514QWindowIcon`，写死 `WeChat`/`Weixin` 会枚举不到并报「未找到主窗口」。判 `w.Name == '微信'` 或 `'QWindowIcon' in w.ClassName`。
- **`uiautomation` 的 `BoundingRectangle` 左右上下是属性、宽高是方法**：`r.right`／`r.bottom` 直接用，`r.width()`／`r.height()` 才加括号。混写报 `TypeError: 'int' object is not callable`，看着像窗口没找到，实际是取值方式错了。
- **窗口比屏幕高是常态**（微信 1299×1450 在 2560×1440 屏上）：`ImageGrab.grab(bbox=win_rect)` 只拿得到屏幕内那部分，底部输入框截不到。要截底部就把 bbox 与屏幕矩形求交后单独截，别指望一张图看全。
- **一次摸清，不要小步试探**：先 dump 窗口几何 + 深 3 控件树，再截顶部／底部两张各跑一次 OCR，然后动手。拆成 step1／step2／step3 每步都要重新激活＋截图，最费时间，而且每多一步就多一次把操作打进错误会话的机会。
- **发消息类操作必须过会话门禁**：键盘路径（`Ctrl+F` 搜索 → 粘贴 → `Enter`）在自绘窗口里很脆——实测 `Ctrl+F` 能开搜索面板，但粘贴文本后再按其它键，搜索面板会直接关掉并**回落原会话**。发送前必须 OCR 确认「当前会话标题 == 目标会话」，并且确认输入框为空（占位提示可见即空，如「长按鼠标语音输入」）；两条不满足就停手报给用户，不要按 Enter。
- **Qt 自绘的发送链路尚未在本地跑通**（用户中途改口不发了），下次要用得重新验，别把上面这套当已验证流程照抄。

> 第 2–9 条已固化成脚本：`../../scripts/win_fg_click.py`（`--title` 找窗、`--info` 报几何/前台、`--shot` PrintWindow 抓图、`--click X,Y` 过前台门禁后点击、`--port N` 验监听）。别再现场手挫这套 ctypes。

## 微信 / QQ 客户端（Qt 自绘）

- **取窗口**：`computer_use list_apps` 对 `Weixin.exe` 返回 `windows: []`（Qt 自绘，UIA 枚举不到，别在这上面耗）。用 `powershell -Command "Get-Process Weixin | Select MainWindowHandle"` 拿 hwnd，其余几何/截图/点击走上文那套；被收进托盘用 `ShowWindow(hwnd, 9)` 唤回。
- **`Ctrl+F` 在微信 4.x 打开的是「搜一搜」**（右侧网页搜索面板），不是会话搜索——粘会话名回车会跳到功能介绍页。切会话只有点列表项一条路。
- **`Esc` 在主窗无面板时＝把窗口收进托盘**，不是「关掉某个面板」的无害操作；发 Esc 前先确认当前有没有面板开着。
- **`mouse_event` 对 Qt 微信有效**，不必上 `SendInput`（与上文 Flutter 结论相反：Flutter 只认硬件级事件，Qt 吃普通鼠标事件）。
- **截图坐标转屏幕坐标必须乘 DPI 比例**：DPI-unaware 的 `CopyFromScreen` 抓出 1707×960（逻辑），本机 150% 缩放下真实 2560×1440；点之前 `SetCursorPos(int(x*1.5), int(y*1.5))`。等价且更省事：全程用 `../../scripts/win_fg_click.py`（它已做 SetProcessDpiAwareness + 坐标换算），**别再现场手搓 ctypes**。
- **点列表项后必须重截图读右侧会话标题**：一次 DPI 失配就切进别人的聊天（实测点进一条私人转账记录），而消息发出不可撤回。标题不是目标就 `ShowWindow` 重来，绝不在错的会话里继续下一步。

## 实战要点（剪映案例）
- **启动广告弹窗**：剪映每次启动弹"剪映X即梦联合会员"（开启推送通知/暂不）→ **按 Esc 关闭**，否则主页永不加载
- 找窗口：`GetRootControl().GetChildren()` 遍历 Name=="剪映专业版"（不是进程名 JianyingPro）；ClassName 含 HomePage=主页 / MainWindow=编辑页
- **剪映命令行传参无效**：`JianyingPro.exe file.mp4` 被忽略——必须 GUI 点导入，或 pyautogui 定位导入按钮
- 截图验证循环：不要靠“先置顶再截屏”绕遮挡（`SetForegroundWindow` 经常失败，结果截到终端/Hermes）；直接用 `PrintWindow(hwnd, mdc, 2)` 抓目标窗口，无需置顶。
- 交互式 CLI 软件（如 ACE-Step cli.py）后台跑必须 pty=true，否则 tcsetattr 秒退（见 music-workflow 技能）

## 内存坑
- ollama 7B + 目标软件 + 浏览器同开会吃满 16GB → 视觉识别超时/OpenBLAS 分配失败。操作目标软件时关掉不用的（ollama 用完即关）
- 达芬奇渲染 + ollama + 剪映同开 → "Timeout when waiting for frame" 掉帧（达芬奇渲染前关 ollama）

## 参考
- 完整剪映制作流程：douyin-video-production 技能（用户维护，只读参考）
- 踩坑实录：剪映草稿 QML 虚拟化、广告弹窗 Esc、坐标换算基准