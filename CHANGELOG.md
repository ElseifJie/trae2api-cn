# 更新日志

本项目的版本说明同时保存在 `docs/release-vX.Y.Z.md`，每个 `v*.*.*` 标签也会触发
GitHub Release。以下摘要按时间倒序排列；详细行为、验证范围和升级提示以对应的发布
说明为准。

## [未发布] - 2026-12-22

- 移除模型请求并发限制：`TRAE_MODEL_REQUEST_PARALLEL_LIMIT` 相关 env 与账号 `model_parallel_limit` / `solo_agent_parallel_limit` 不再生效，账号/服务端不再因并发槽位拒绝或排队；`/api/accounts` 的 `capacity` 返回 `limit: null`、`unlimited: true`。
- 测试客户端修正 TTFT 首个可见 token 的定义（不再把 reasoning 增量当首 token），并新增 `tpot_visible_ms` / `visible_output_tokens` 可见输出 TPOT 字段；旧 `tpot_ms` 保留作对比。

## [v1.1.0] - 2026-12-21

企业版 TRAE CN 3.4.33 客户端对齐版本。基于上游 `main` 的
`12482523e15c906fdca6ca4fcd9c77e050f103b5`（v1.0.11 之后的修复提交）。

### 新增与修复

- 新增 `TRAE_CLIENT_CATALOG_FUNCTION=chat_v3` 原生模型目录模式：只读取当前客户端的
  `chat_v3` 分组，模型 ID 和顺序与 3.4.33 客户端菜单一致。测试账号为 28 个模型。
- 更新登录参数与客户端版本头到 TRAE CN 3.4.33（`buildId=1269683551234`，
  `tronBuildVersion=2.3.116726`），修复企业账号网页授权。
- 新增 `TRAE_LITERAL_MAX_MODEL_IDS`，保留 `qwen4-max` / `qwen3.8-max` 等真实模型 ID；
  修复 `kimi-k3.1-pro` 的函数绑定和 `Doubao_1_6` 的 provider 名比较。
- 企业额度改为读取企业控制台 `get_personal_quota` 的席位额度，不再把个人积分页的
  500 赠送积分当作企业余额；账号显示名与套餐信息从企业控制台同步。
- 消费记录拆分输入、缓存命中、输出与席位额度消耗；没有官方结算数据时显示「官方未回传」，
  不再用 0 冒充已确认消耗。新增 `GET /api/credits` 刷新入口。
- 移除前端的签到、自动签到、一键签到与相关按钮，导航改为「账号与额度」；旧签到后端
  只为兼容保留，`TRAE_AUTO_CHECKIN=0`。
- 企业客户端模式隐藏旧 Remote / TraeCode / TraeWork 设置，模型测试固定为
  「TRAE 客户端 · chat_v3」通道；旧端点代码仍保留供兼容使用。
- 仓库整理：Compose 默认只绑定 `127.0.0.1` 且不再依赖外部网络；新增 GitHub CI、
  环境变量初始化脚本、贡献/安全文档以及完整部署指南。

详见 [docs/release-v1.1.0.md](docs/release-v1.1.0.md) 和
[docs/ENTERPRISE-TRAE-CN-3.4.md](docs/ENTERPRISE-TRAE-CN-3.4.md)。

## 历史版本

| 版本 | 日期 | 摘要 |
| --- | --- | --- |
| [v1.0.11](docs/release-v1.0.11.md) | 2026-11-05 | 调用方工具请求路由、思考强度传递、缓存用量统计与思考链路输出开关 |
| [v1.0.10](docs/release-v1.0.10.md) | 2026-10-24 | 账号容量、身份绑定、模型能力描述和并发流修复 |
| [v1.0.9](docs/release-v1.0.9.md) | 2026-10-23 | 长历史/图片请求阻塞、空响应与限流重复请求修复 |
| [v1.0.8](docs/release-v1.0.8.md) | 2026-10-21 | 并发流首事件、轮询槽位与工具 JSON 边界修复 |
| [v1.0.7](docs/release-v1.0.7.md) | 2026-10-21 | 原生工具流 JSON、并行调用身份隔离与并发配置统一 |
| [v1.0.6](docs/release-v1.0.6.md) | 2026-10-17 | Remote 超大上下文请求修复 |
| [v1.0.5](docs/release-v1.0.5.md) | 2026-10-13 | 兼容性修复与发布流程 |
| [v1.0.4](docs/release-v1.0.4.md) | 2026-10-10 | 模型目录合并、原生工具调用增量与重复输出修复 |
| [v1.0.3](docs/release-v1.0.3.md) | 2026-10-06 | Solo 端点请求链路修复 |
| [v1.0.2](docs/release-v1.0.2.md) | 2026-10-05 | 账号「模型请求」开关与并发限制 |
| v1.0.0 / v1.0.1 | 2026-10-01 | 初始版本（见仓库历史与 Release） |

[v1.1.0]: docs/release-v1.1.0.md
