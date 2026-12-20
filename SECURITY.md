# 安全策略

## 支持的版本

| 版本 | 是否接收安全修复 |
| --- | --- |
| `v1.1.x`（当前 `main`） | 是 |
| `v1.0.x` 及更早版本 | 否；请先升级并复核本版本的部署边界 |

## 报告安全问题

**请不要在公开 issue、讨论区或 PR 中披露漏洞细节、API Key、TRAE Token 或账号数据。**

优先使用 GitHub 仓库的 **Security → Report a vulnerability**（私密漏洞报告）联系维护者。
如果该入口不可用，请通过维护者的 GitHub 主页所列私下联系方式联系，并先只发送
“存在安全问题、影响版本、需要私下沟通”的最小信息。

报告中请尽量提供：

- 受影响的版本 / 提交号与运行方式；
- 复现步骤、影响范围和必要的、已脱敏的日志；
- 你建议的修复方向（如有）。

请对日志、截图和配置做脱敏：不要包含 `RELAY_API_KEYS`、`TRAE_TOKEN`、
`TRAE_REFRESH_TOKEN`、Cookie、完整账号 ID 或他人的对话内容。

本项目是志愿者维护的非官方项目，不提供响应时限或漏洞赏金承诺；我们会在确认后
私下沟通并协调披露。

## 安全模型与部署边界

- **这是非官方逆向协议项目**，不代表 TRAE / 字节跳动，也没有官方 SLA。请只使用你有权使用的账号，并自行确认符合服务条款。
- **管理接口不是公开 API。** 项目在 API Key 中间件白名单中放行了大量 `/api/*`
  管理路径（如 `/api/accounts`、`/api/settings`、`/api/credits`、`/api/usage/records`）、
  `/web/login`、`/v1/status`、`/v1/models` 等，能够绕过 `RELAY_API_KEYS` 校验，或
  以其他方式暴露账号与配置信息。必须只在本机回环、SSH 隧道或受信内网访问管理页面。
- **不要把 8000 端口直接暴露到公网。** 仓库提供的 Compose 默认只发布到 `127.0.0.1`。
  如必须跨机提供模型接口，请放在终止 TLS 且**按路径白名单**转发的反向代理后，只放行
  `/v1/chat/completions`、`/v1/responses`、`/v1/messages`、
  `/v1/messages/count_tokens`（`/v1/models` 是否放行由你按需决定）。
  完整示例见 [云服务器部署指南](docs/CLOUD-DEPLOYMENT.zh-CN.md)。
- **`RELAY_API_KEYS` 为空时 API Key 校验会整体关闭。** 请务必设置至少一个足够随机的
  Key（仓库提供 `python3 scripts/bootstrap_env.py` 用于生成），并只在 HTTPS 或本机
  回环上传送它。
- **账号状态属于敏感数据。** `.env`、`data/accounts.json`、`data/usage_records.json`、
  `data/usage_stats.json` 以及它们的备份可能包含 JWT、刷新令牌、Cookie 和账号信息。
  它们已被 `.gitignore` / `.dockerignore` 排除；不要提交、发到聊天群或粘贴到 issue。
- **模型输出和工具调用是不可信输入。** relay 只做协议转换，不执行调用方工具。
  调用端应校验工具名 allowlist、JSON Schema、路径和命令权限，并限制超时与输出大小。
  发送给 TRAE 的提示词、工具 schema、`client_context` 和工具结果都会离开你的机器。
- **依赖与镜像。** 仅安装 `requirements.txt` / `requirements-dev.txt` 中列出的依赖；
  发布镜像前建议核对 Actions 构建日志与镜像 digest，不要长期使用可变的 `latest` 标签。

## 不在范围内

- TRAE 上游服务、账号封禁、套餐/额度或协议变更带来的问题；
- 因主动公网暴露管理接口、使用弱 Key、将 `.env` 或 `data/` 提交到仓库造成的泄露；
- 已停止支持的旧版本，以及删除了既有测试或安全校验的非官方修改版。
