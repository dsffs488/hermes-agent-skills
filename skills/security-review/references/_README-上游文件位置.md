# security-review 上游文件位置

> 2026-11-06 从 cloudflare/security-audit-skill（Apache-2.0）补齐。
> 上游把这些主题文件放在技能根目录，本库**保持同样布局**——SKILL.md 按裸文件名引用，
> 挪进 references/ 会断链。

| 文件 | 用途 |
|---|---|
| `RECONNAISSANCE.md` `HUNTING.md` `VALIDATION-AND-REPORTING.md` | 六阶段流程 |
| `ATTACK-CLASSES.md` | 攻击面总表 |
| `WEB-PROTOCOL-AND-AUTH.md` `CLIENT-SIDE.md` `CLOUD-AND-DEPLOYMENT.md` `DATA-ISOLATION-AND-LIFECYCLE.md` `DESKTOP-MOBILE-AND-LOCAL-IPC.md` `MEMORY-SAFETY-AND-BINARY.md` `PROTOCOLS-RPC-AND-MESSAGING.md` `RESOURCE-EXHAUSTION-AND-AVAILABILITY.md` `SUPPLY-CHAIN-AND-RELEASE.md` `AI-AND-LLM.md` | 分领域攻击面细则 |
| `report-schema.json` | 报告格式 schema |
| `validate-findings.cjs` `validate-coverage-ledger.cjs` | 校验器，用本机 Node 跑（.test.cjs 未随包提供） |
