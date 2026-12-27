## 八、delegation provider 余额耗尽中断（长任务常见，本会话 2026-09-08 实测）

- 症状：delegate_task 派出的子agent 全线 HTTP 402 "balance is insufficient"，部分已落盘章数 < 任务书要求。**delegation 通道不是主会话通道**，主会话 provider 正常不代表子agent 通道有钱——delegation 独立走 config 的 delegation.provider（默认硅基）。
- **先清点已落盘、别整批重写**：子agent在余额耗尽前已写的章可能部分达标，逐章验收后只补缺章+返工不合格章，已合格章保留（教训：这些"透支残稿"往往质量崩坏——字数不足+漏禁词+章末无钩，验收脚本会报出来，需覆盖重写；推行规则：凡余额耗尽前后写出的章必跑验收，不默认能用）。
- **切换通道（主 default 也是这么切）**：模型 ID 用 `deepseek/deepseek-v4.1-flash-1017`（`hermes config set` 在现行 Hermes 仍可用，并未随 Hermes 删除），并执行 `hermes config set delegation.provider "custom:tokenplus"`——delegation.* 独立于 model.*，是子代理通道；漏改=后续子代理仍打旧 provider 继续 402。切完验证：`hermes chat -q "回复OK"` 通（主通道）再重派。
- **重派时任务书画明"覆盖已落盘残稿，直接覆盖第N章.docx"**——子agent 不知道发生过切换，默认从头看/不会覆盖。指定目标区间+"覆盖已有文件"，避免新旧混存。
- **多批并行抢同一目录的风险**：硅基残稿重写时，若新旧批次章号区间不重叠则安全；重叠区间会互相覆盖中间态——验收统一在全部批次完成后跑一次，别逐个盯中间态。
- 用户拍板：官方 DeepSeek/硅基余额不足时**不充值，切 TokenPlus 继续**；切换后批次恢复正常速度。
