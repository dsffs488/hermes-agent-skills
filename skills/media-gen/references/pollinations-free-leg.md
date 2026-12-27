✅**免费云端生图腿（2026-10-21 实测打通，未付费后端全灭时的兜底）**：`pollinations.ai`，**无需 key**、经代理调用。
- 调用：`curl -x http://127.0.0.1:7892 "https://image.pollinations.ai/prompt/<URL编码英文提示词>" -o C:/.../x.png --max-time 180`（`-o` 用原生英文路径）。
- **硬限制（实测）**：① 匿名只在架 `sana` 一个模型（`/models` 逐字返回 `["sana"]`）；② **每 IP 每 45 秒限 1 张**，超限返 `HTTP 402 {"code":"FREE_LIMIT"}` ⇒ 批量必须 `sleep 52` 间隔；③ **`width`/`height` 参数不被采纳**，模型自选画幅（实测 607×971 / 635×928 / 768×768），**不要为尺寸反复重试**；④ `model=` 指定其它模型同样撞 402（额度非模型付费墙，别误判）。
- 用法：只当**底图**——拿到构图后在**目标分辨率上**用 PIL 压字（文字清晰度与缩略图可读性由压字层保证，见 §缩略图判据 200px 大写 ≥9px / 对比 ≥4.5:1）。提示词必带 `no text, no letters, no watermark, no faces`。
- 可换 `seed=N` 取不同构图（同 prompt 不同 seed 仍受 45s 限速）。
