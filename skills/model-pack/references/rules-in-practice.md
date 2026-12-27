# rules in practice

> 本文件由 `SKILL.md` §0 下沉（原 §0 铁律 8b–8g 细则：源码细节与实测长例）。判据条目仍在 `SKILL.md` §0；本页是「要看证据/写法/排障细节」时才读的全文。

8b. **provider 段里的档位开关写在 `extra_body`，顶层 "看起来对" 的键会被静默丢弃**（2026-12-10 实测）。`providers.<档>.reasoning_effort: none` 不在 `hermes_cli/config_providers.py::_KNOWN_PROVIDER_KEYS` 白名单里，Hermes 只打一行 `providers.<档>: unknown config keys ignored: reasoning_effort` 然后**照常启动**——记忆里写着「L0 靠 reasoning_effort:none 才出文本」，实际那个开关从未生效，而且看起来一直“正常”（只是贵）。正确写法：
   ```yaml
   providers:
     L0 轻量:
       api_mode: openai
       extra_body:            # 白名单内的键，会变成请求体字段
         reasoning_effort: none
   ```
   **不重启也能验**（独立 CLI 进程读盘，不动运行中的 gateway）：
   ```bash
   python -c "import sys;sys.path.insert(0,r'$AGENT_HOME\Hermes\src\hermes-agent-main');\
   from hermes_cli.runtime_provider import resolve_runtime_provider;\
   print(resolve_runtime_provider(requested='L0 轻量').get('request_overrides'))"
   # 期望：{'extra_body': {'reasoning_effort': 'none'}}；没出现就是没生效
   ```
   判据：任何写在 `providers.<档>` 下的非白名单键都要当“被忽略”处理；白名单包含 `base_url/api_key/key_env/api_mode/models/discover_models/extra_body/extra_headers/capabilities/request_timeout_seconds` 等。

8c. **`model.provider` 写 `custom:<小写连字符>` 是正常的，不是悬空**（源码核实，别被“看起来不匹配”的审查意见带偏）。`hermes_cli/providers.py::custom_provider_slug()` 就是 `provider_key.lower().replace(" ", "-")` 再加 `custom:` 前缀，所以 `providers` 键叫 `L1 日常主力` 时，`model.provider: custom:l1-日常主力` **精确命中**（实测 `resolve_runtime_provider` 返回 `source=pool:custom:l1-日常主力`——带 `pool:` 前缀也是命中，不是错误）。判据：怀疑 provider 引用错时跑一次 `resolve_runtime_provider`，看 `source` 字段——比看 YAML 猜可靠。

8d. **境外聚合站的部分模型按「请求来源地区」封锁——报 region/refused 先查代理出口国家，别判成「账号没权限」。**（2026-12-14 在 MOAT 实测，属境外平台经验：MOAT 现非主平台；现行主平台 TokenPlus 为国内站，直连不走代理）
   症状：返回 `This model isn't available in your region` 或 `The provider refused this request`，且明确标注未扣费。这看起来像 key 没权限，实际是出口 IP 的国家不对。
   判据与做法：`curl -s --max-time 20 -x http://127.0.0.1:7890 https://ipinfo.io/json` 看 `country` 字段。
   **同一把 key、同一套配置，只换代理节点，可用模型集合会变**：实测 Claude 全系（Opus/Sonnet/Haiku 5.5）在**香港节点全部拒绝**，切到**台湾节点后全部 2–3 秒正常返回**。所以「某模型不可用」的结论，必须在至少两个出口地区复测后才能下。
   反面配套：**平台侧临时故障也回同样的 region 话术**（Muse 全系当天全球宕机，HK/TW 都 403，但这是故障不是封锁）。两个地区都失败时先问「这个模型今天是不是在故障」，别直接当永久不可用写进结论。
   **自建探活脚本踩过的坑**：用 `--noproxy '*'` 或 `ProxyHandler({})` 直连去测境外站，会得到连接错误/403 从而误判模型挂掉——境外平台必须走代理再测（`ask.py` 已按平台分流：国内直连、境外走 7890）。

8e. **同型号的「加速版」不是「更强版」——别按名字长短判断能力。**
   平台会同时挂 `X`、`X Fast`、`X Ultrafast`、`X HighSpeed`、`X UltraSpeed` 等变体，价格可贵 2.7–20 倍，**但智能分与 base 版相同、甚至没有独立评分**（它们优化吞吐不是质量）。判据：**变体行在评分表里没有独立分数时，按 base 版能力估、按 base 版价格比价**——否则会把「贵 20 倍的同一个模型」当成升级。
   反向坑：同型号确实存在真升降级的变体（`Qwen 3.8 Max` 无分 vs `Qwen 3.8 Max 0902` 有分；`Muse Ember 1.1` 有免费档与付费档两条）。所以判据是「**看该行有没有独立评分**」，不是「看名字像不像」。

8f. **配任务模型。要按「专长匹配」而不是「总分排序」——某项特别强且价合适，那个任务就给它。**
   两条硬要求（老板 2026-12-14 定）：
   ① **每一档必须有实测可辨的提升**。「贵几倍但分数只高几分」的档不设（实测踩过两次：mimo-v2.6-pro 贵 4 倍只高 2 分；gemini-4-neon 贵 1.5 倍反而低 16 分）。
   ② **贵模型别干便宜活**。一个模型总分最高不等于该拿它写东西——把高级模型拿去写普通稿子既是烧钱又是浪费（老板原话：「gpt6.3 写作文非常强，但是你要让他写东西去就浪费了」）。
   做法：先按榜分找出每个模型「在哪一维排前」（写作 / 多模态 / 难判读 / 定生死），再给那一维的任务配它，其余任务降到够用且便宜的那档。专长表维护在 `references/selection-and-pricing.md` §3.6。

8g. **多平台分数不能直接比分值——榜内归一后再横比，缺分不补 0，且必须披露用了几榜。**
   各家分制完全不同（2026-12-20 实测天花板：AA 62.0、LiveBench 85.7、LMArena Text 1549 / Chat 1382、llm-stats 压缩在 48–60），直接平均会得出相反结论。
   唯一口径在 `references/selection-and-pricing.md` §3.6：`norm = 原始分 / 榜内天花板 × 100`；`qual = .5 LMArena + .3 AA + .2 LB`（缺源重归一）；**≥2 榜才参与排名**，单榜记「弱」、零榜记「未知」只按价排；各源极差 > 20 标 `disputed`，两值并列不硬合成。
