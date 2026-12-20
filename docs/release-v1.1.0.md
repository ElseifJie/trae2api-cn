# Trae2api-cn v1.1.0 — 企业版 TRAE CN 3.4.33 客户端对齐

本版本基于上游 `main` 的 `12482523e15c906fdca6ca4fcd9c77e050f103b5`（位于 v1.0.11 之后），针对 **TRAE CN 3.4.33**（`buildId=1269683551234`、`tronBuildVersion=2.3.116726`）的企业版使用场景做了适配。这是面向企业版 TRAE CN 的优化分支；旧的个人站/Remote/Work 路由代码仍保留作为兼容用途。

## 主要更新

### 1. 统一模型目录

- 新增 `TRAE_CLIENT_CATALOG_FUNCTION=chat_v3` 原生客户端目录模式。启用后 `/v1/models` 只读取当前账号的 `chat_v3` 分组，不再合并旧 Remote / TraeCode / TraeWork 目录。
- 返回的模型 ID 与顺序与 TRAE 3.4.33 客户端模型菜单一致（测试账号实测 28 个）；不生成 lowercase 别名、不合成 `-max` 变体，也不再返回 `endpoint` / `endpoints` 分组字段。
- 模型版本头从旧值 3.3.67 / 20260401 更新到 3.4.33 / 1269683551234（覆盖 IDE、Solo、raw-v2 三组头）；这是上游返回完整目录的必要条件。
- 修复 `qwen4-max`、`qwen3.8-max` 被误拆为 `<base>-max` 1M 变体的问题：新增 `TRAE_LITERAL_MAX_MODEL_IDS`。
- `kimi-k3.1-pro` 不再转到旧的 `solo_agent` 绑定，统一走当前客户端的 `chat_v3`。
- 当前客户端 `Doubao_1_6` 的内部 provider 名称与公开 ID 不同，用 `TRAE_STRICT_MODEL_MATCH=0` 放宽模型名一致性检查（可通过环境变量改回严格模式）。
- 控制台模型列表改成单列「TRAE 客户端模型」；旧模型列与旧端点设置在该模式下隐藏。模型测试页只保留 `TRAE 客户端 · chat_v3` 通道，并更新默认测试模型。

### 2. 企业席位额度

- 新增企业控制台额度读取：`get_personal_quota` 的 `seat_pool_currency_quota` / `seat_pool_token_quota`、`get_user_model_usage` 的本席位用量、`get_personal_core_data` 的周期与按量数据、`GetUserInfo` 的套餐名。
- 测试账号显示为按币种计费的企业席位额度（`billing_mode=currency`、`unit=CNY`）；之前页面显示的 500 是个人积分页的赠送积分，不是企业席位余额。具体额度与套餐以账号实际返回为准。
- 账号名从企业控制台同步到控制台（例如从 token 前缀变成企业账号显示名），企业账号详情里不再把 500 当成可用额度。
- 新增 `GET /api/credits` 用于刷新额度；`/api/overview` 新增 `accounts.enterprise_credits` 汇总。旧 `/api/checkin/credits/*` 仍保留兼容。
- 控制台显示「企业席位额度」「已用额度」「套餐」「更新时间」；当企业用量接口返回空时，明确显示「企业控制台用量未回传」而不是 0。

### 3. 逐请求输入 / 缓存命中 / 输出 / 消耗

- 消费记录拆分为「输入」「缓存命中」「输出」「席位额度消耗」四列；`cached_tokens` 来自上游 `token_usage`，悬停可看命中率。
- 每条记录增加 `credits_unit`（企业为 `CNY`；个人兼容路径保持原样）。
- 单次消耗的取值优先级：上游显式 usage / 回合级 `credits_float` → 企业控制台用量快照差值 → 无法确认则显示「官方未回传」。旧版用个人积分差值算出的 0 不再显示为 0 消耗。
- 为避免误报，企业控制台没有返回已结算的逐请求用量时，记录中是 `credits_consumed: null`、`credits_source: "unavailable"`，前端显示「官方未回传」。
- 统计刷新逻辑在每次出现新请求时也会刷新企业额度（防抖 1.2 秒），但不会为了积分把 5 秒消费记录轮询变成上游高频轮询。

> **当前限制（实测）**：企业控制台 `get_user_model_usage` 对普通 API 调用返回 `chat_usage_details: null`，`get_user_token_usage_detail` 返回空列表，`/api/ide/v1/tenant/session_costs` 返回 `no_usage`，`/api/v1/commercial/get_session_usage` 也返回 0。上游没有给出已结算的单次或近期用量，所以单次席位消耗当前不会显示数字，只显示「官方未回传」；输入、缓存命中、输出不受影响。不能为了显示而伪造 0。

### 4. 移除企业版不需要的签到前端

- 删除前端签到、自动签到、一键签到、查询签到状态、单账号签到按钮以及相关 JS；不再自动调用 `/api/auto-checkin`。
- 导航「账号与签到」改为「账号与额度」；账号页去掉今日已签到、签到状态列和签到操作。
- 签到相关后端接口（`/api/checkin/*`、`/api/auto-checkin*`）保留用于旧部署兼容，但没有前端入口；`TRAE_AUTO_CHECKIN=0` 默认不触发。
- 「顺序轮询 / 积分优先」文案改为「顺序轮询 / 额度优先」，适配企业席位额度口径。

### 5. 其它企业版对齐

- 企业账号不再调用错误的 `api.trae.cn/cloudide/api/v3/trae/GetUserInfo`（企业账号会 404），改用企业控制台 host 并兼容 `Data.UserInfo` 返回结构；企业账号显示名能正常同步。
- 「模型通道」显示为 `TRAE 客户端 · chat_v3`，不再只显示旧 `ide` 标签。
- 模型测试默认模型更换为当前客户端模型（`glm-5.4`、`DeepSeek-V4.1-Flash-1214`、`kimi-k3.1-pro`、`Doubao_1_6`、`qwen4-max` 等）。
- 文档明确：不要开启历史「企业版入口 / Raw」路线；企业账号使用企业控制台网关 + 普通 IDE 的 `chat_v3`。

## 验证

- 全量离线回归：**1392 passed, 6 skipped, 984 subtests passed**（跳过项为 Windows 启动器相关）。
- 实际企业账号：
  - `/v1/models` 返回 28 个模型，ID 与顺序与 TRAE CN 3.4.33 客户端 `chat_v3` 目录逐项一致；
  - 28 个模型逐一通过文本返回冒烟测试；
  - 标准非流式 Chat Completions、流式 SSE、工具探针均通过；
  - `/api/credits` 返回企业席位额度、套餐名称，账号显示名同步为企业用户；
  - 消费记录接口返回 `input_tokens` / `cached_tokens` / `output_tokens`；未回传的消耗显示「官方未回传」，而不是 0；
  - 浏览器渲染验证：账号页无任何签到元素，额度显示企业席位额度，模型列表为单列 28 项，消费记录列已拆分。
- 未在真实 Linux 云服务器上执行完整安装；部署步骤见 [企业版 TRAE CN 3.4.33 部署指南](ENTERPRISE-TRAE-CN-3.4.md)。

## 部署

复制 `.env.example` 并补齐企业版配置，或直接按 [企业版 TRAE CN 3.4.33 部署指南](ENTERPRISE-TRAE-CN-3.4.md) 操作。核心点：

```dotenv
TRAE_CLIENT_CATALOG_FUNCTION=chat_v3
TRAE_IDE_VERSION=3.4.33
TRAE_IDE_VERSION_CODE=1269683551234
TRAE_ENTERPRISE_ENABLED=0
TRAE_AUTO_ROUTE=0
TRAE_AUTO_CHECKIN=0
```

```bash
sudo docker compose -f docker-compose.enterprise.yml up -d --build
```

## 升级提示

- 本版不是官方支持的逆向协议，TRAE 客户端升级后可能需要同步调整版本头和模型目录；升级前请保存旧镜像、`.env` 和 `data/`。
- 已有账号数据无需重新登录；但新版会校正企业账号额度来源，因此首次启动后 2 秒内后台会刷新一次额度，页面数据最多稍等一两秒。
- `.env` 中如有旧的 3.3.67 版本号，请按本版指南更新到 3.4.33。
