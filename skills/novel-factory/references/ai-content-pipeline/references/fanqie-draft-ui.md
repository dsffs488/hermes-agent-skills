# 番茄草稿箱 UI 结构（2026-07 实测）

## 章节管理页面

URL: `https://fanqienovel.com/main/writer/chapter-manage/{BOOK_ID}&{书名URL编码}?type=1`

- Tab: "章节管理" | "草稿箱"
- 草稿箱 URL 参数: `?type=2`
- ⚠️ 草稿箱 tab 通过 Playwright click 可能超时（Arco Design 组件），直接导航 `?type=2` 更可靠

## 草稿箱列表

- 显示: "共N篇草稿"
- 表格列: 名称 | 字数 | 修改时间 | 操作
- 每页约15条，有分页
- **倒序排列**（最新在前）
- 操作列: 编辑链接（modifydraft）+ 删除按钮

## 草稿编辑页

URL: `/main/writer/{BOOK_ID}/publish/{chapter_id}/?enter_from=modifydraft`

- 标题输入框: `textbox "请输入标题"`
- 正文: contenteditable 区域
- 底部按钮: "存草稿" | "下一步"
- 点击"下一步" → 出现"提交"按钮 → 点击"提交" = 发布

## 发布确认流程

1. 打开草稿编辑页
2. 点击 "下一步" 按钮
3. 等待 2s
4. 点击 "提交" 按钮
5. 等待 3s（发布完成）

## 注意事项

- 番茄没有"定时发布"选项，只有立即发布
- 草稿箱中的章节可以反复编辑，不影响发布
- 发布后章节进入审核流程，状态变为"审核中"→"已发布"
- 草稿 preview URL 格式: `/main/writer/preview/{BOOK_ID}&{chapter_id}`
