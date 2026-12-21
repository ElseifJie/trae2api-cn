# 企业版 TRAE CN 3.4.33 部署指南

本指南对应 **Trae2api-cn v1.1.0**，面向企业版 TRAE CN（SaaS，`console.enterprise.trae.cn`）账号。目标是让 relay 的模型目录、额度与调用通道都与本机 TRAE CN 3.4.33 客户端一致。

> 仅用于学习与自有账号测试。使用前请自行确认是否符合 Trae 服务条款与所在组织的规定。

## 本版做了什么

- **统一模型目录**：`TRAE_CLIENT_CATALOG_FUNCTION=chat_v3` 时，`/v1/models` 只读取当前客户端 `chat_v3` 分组的模型（测试账号为 28 个），顺序与客户端一致；不再合并旧 Remote / TraeCode / TraeWork 目录，不生成 lowercase 别名或合成 `-max` 变体。
- **对齐真实企业额度**：额度来自企业控制台 `get_personal_quota` 的席位额度（具体数值与套餐名以你的账号为准），不再把个人积分页的 500 赠送积分当成企业余额。
- **逐请求明细**：每条消费记录分别显示输入、缓存命中、输出 tokens，以及单次席位额度消耗。单次消耗只在官方回传用量时显示；控制台未返回明细时显示「官方未回传」，不会用 0 冒充。
- **移除前端签到**：企业版不需要签到；控制台已没有签到、自动签到、一键签到及对应按钮，导航改为「账号与额度」。签到后端接口只为旧客户端兼容保留，默认关闭。
- **其他对齐**：账号显示名从企业控制台同步；模型测试预设使用当前客户端模型；当前模式隐藏旧上游端点、自动路由等设置。

## 1. 准备

- Docker 与 Docker Compose（Linux 上可执行 `sudo docker compose ...`）。
- 能访问 `console.enterprise.trae.cn`。
- 一个企业版 TRAE CN 账号。
- 如果部署在云服务器，建议先准备一个域名并完成 HTTPS；没有域名时只用 SSH 隧道访问管理页也可以。

从 GitHub 获取本版：

```bash
git clone https://github.com/ElseifJie/trae2api-cn.git trae2api-cn
cd trae2api-cn
git log -1 --oneline
```

也可以下载 GitHub Release 里的源码压缩包解压后进入目录。
如果复用的是已经运行的项目目录，可以继续使用原来的 `.env` 和 `data/`；下面的 `.env` 字段需要补齐。

## 2. 写 `.env`

以下是最小可运行配置。`RELAY_API_KEYS` 会在本机生成随机密钥，不要把它提交到 Git 或发给别人。

```bash
cat > .env <<EOF
# --- 企业控制台网页授权（本地/云服务器都按当前客户端）：企业版入口关闭 ---
TRAE_AUTH_SOURCE=web-login
TRAE_EDITION=cn
TRAE_AUTH_URL=https://console.enterprise.trae.cn/authorization
TRAE_PUBLIC_BASE_URL=http://127.0.0.1:8000
TRAE_TRUST_PROXY_HEADERS=0
WEB_LOGIN_LISTENER_PORT=8765

# --- 服务监听与 API Key ---
HOST=0.0.0.0
PORT=8000
RELAY_API_KEYS=$(openssl rand -hex 32)

# --- 企业网关 + 当前客户端 3.4.33 的统一 chat_v3 路线 ---
TRAE_CODE_BASE_URL=https://console.enterprise.trae.cn
UPSTREAM_MODE=ide
TRAE_AUTO_ROUTE=0
TRAE_ENTERPRISE_ENABLED=0

# --- 当前 TRAE CN 3.4.33 客户端版本（必须和本机 product.json 一致）---
TRAE_CLIENT_CATALOG_FUNCTION=chat_v3
TRAE_IDE_VERSION=3.4.33
TRAE_IDE_VERSION_CODE=1269683551234
TRAE_IDE_VERSION_CODE_NUM=1269683551234
TRAE_SOLO_GATEWAY_VERSION=3.4.33
TRAE_SOLO_GATEWAY_VERSION_CODE=1269683551234
TRAE_CODE_IDE_VERSION=3.4.33
TRAE_CODE_IDE_VERSION_CODE=1269683551234
TRAE_LITERAL_MAX_MODEL_IDS=qwen4-max,qwen3.8-max
TRAE_STRICT_MODEL_MATCH=0

# --- 模型请求并发不再限制（旧 TRAE_MODEL_REQUEST_PARALLEL_LIMIT 已移除） ---
TRAE_WEB_SLOT_TIMEOUT=60

# --- 企业版不需要签到；保持关闭 ---
TRAE_AUTO_CHECKIN=0
EOF
chmod 600 .env
```

要点：

- `TRAE_AUTH_URL` 必须是企业控制台授权入口。用个人入口登录企业账号会失败或提示使用个人账号。
- `TRAE_ENTERPRISE_ENABLED=0`：**不要打开「企业版入口」**。它是旧 Raw 路线，实测返回 `2001 failed to get app config: record not found`；本指南使用企业控制台网关 + 普通 IDE 的 `chat_v3` 路线。
- 版本号来自本机 3.4.33 客户端 `product.json`：`appVersion=3.4.33`、`buildId=1269683551234`。上游按这些头决定返回的模型目录，旧版本值只能拿到旧/不完整的模型。
- `TRAE_LITERAL_MAX_MODEL_IDS=qwen4-max,qwen3.8-max`：这两个是真实 ID，不是 1M Max 变体。
- `TRAE_STRICT_MODEL_MATCH=0`：当前 `Doubao_1_6` 的 provider 内部名与公开 ID 不同，需要关闭严格名称比较；其他模型的显式 usage 仍会正常记录。
- 企业版的 `TRAE_PUBLIC_BASE_URL` 在云服务器 + 本机授权助手场景下通常要改成 `http://127.0.0.1:18000`（配合 SSH 隧道），见第 4 节。
- 与当前客户端/企业无关的旧模式（Remote、Work、Solo、企业 Raw）不要启用，也不要在 `.env` 中设置 `UPSTREAM_MODE=remote`。

查看随机 Key（注意终端不要被别人看到）：

```bash
grep '^RELAY_API_KEYS=' .env | cut -d= -f2-
```

## 3. 启动服务

仓库提供了企业版专用 Compose 文件 `docker-compose.enterprise.yml`：只把端口发布到 `127.0.0.1`，并使用 `./data` 保存账号与消费记录。

```bash
mkdir -p data
sudo chown -R 999:999 .env data
sudo chmod 600 .env
sudo chmod 700 data
sudo docker compose -f docker-compose.enterprise.yml up -d --build
```

检查状态：

```bash
sudo docker compose -f docker-compose.enterprise.yml ps
curl -fsS http://127.0.0.1:8000/healthz
curl -fsS http://127.0.0.1:8000/v1/status | python3 -m json.tool
```

注意 `.env` 和 `data/` 必须能被容器里的 UID `999` 读写，否则会出现“无法保存账号/用量”的警告。macOS 上用 OrbStack / Docker Desktop 运行时，通常按宿主机用户运行即可；Linux 云服务器请按上面的 `chown` 做。

## 4. 授权企业账号

### 本机直接运行

浏览器打开 `http://127.0.0.1:8000/web/login`，进入「账号与额度」，点击「使用 Trae 网页授权登录」。页面会自动检测本机的 `127.0.0.1:8765` 授权助手；如果没有，下载 `web_login.py` 或 `start_auth.sh` / `start_auth.bat` 在本机运行后重试。登录时选择「企业版登录」，用企业邮箱 / SSO / 企业绑定的飞书方式完成。

### 云服务器（SSH 隧道）

1. 在服务器 `.env` 中设 `TRAE_PUBLIC_BASE_URL=http://127.0.0.1:18000`。
2. 在本机建立隧道：`ssh -L 18000:127.0.0.1:8000 用户@服务器`。
3. 本机浏览器打开 `http://127.0.0.1:18000/web/login`，点授权登录，下载页面生成的 `web_login.py`（或脚本）并在本机运行，它监听本机 `127.0.0.1:8765`。
4. 浏览器完成企业登录授权，凭据会通过助手自动写回服务器。
5. `/v1/status` 中确认 `has_token` / `token_ok` 为 `true`。

如果页面一直检测不到助手：确认本机 8765 没有被别的东西占用、本地助手使用最新下载的版本、SSH 隧道仍在、`TRAE_PUBLIC_BASE_URL` 与浏览器地址一致。

> 不要重新登录已有效的账号。企业 Token 失效时才需要重新走这里。登录已成功后，本机授权助手可以关闭。

## 5. 验证模型目录、额度与调用

### 模型列表

```bash
export RELAY_API_KEY='上面生成的随机 Key'
curl -s http://127.0.0.1:8000/v1/models \
  -H "Authorization: Bearer $RELAY_API_KEY" | python3 -c '
import json, sys
d = json.load(sys.stdin)
print("catalog:", d.get("catalog"), "function:", d.get("client_function"), "count:", len(d["data"]))
for m in d["data"]:
    print(m["id"], "|", m.get("name", ""))
'
```

测试账号实测：`catalog=trae-client`、`client_function=chat_v3`、**28 个模型**，顺序与客户端菜单一致。模型条目不再包含 `endpoint` / `endpoints` 分组字段。典型的真实 ID：

```text
Coze-2.2-turbo
Doubao_1_6                  (显示名 Doubao-Seed-Code)
Doubao-Seed-2.1-pro
DeepSeek-V4.1-Flash-1214
DeepSeek-V4-Pro-Official
kimi-k3.1-pro
glm-5.4
qwen4-max
qwen3.8-max
step-5
```

### 企业额度

```bash
curl -s http://127.0.0.1:8000/api/credits \
  -H "Authorization: Bearer $RELAY_API_KEY" | python3 -m json.tool
```

查看 `accounts[].account_credits`：当前账号应看到 `billing_mode=currency`、`unit=CNY`，以及 `total_limit`、`plan_name` 等字段（具体额度与套餐名以你的账号为准）。`used`/`remaining` 为 `null` 表示企业控制台还没有返回用量明细，不是 0；`usage_available=false` 也表达同一件事。`/api/overview` 中的 `accounts.enterprise_credits` 是同样的汇总。

> 项目不再使用个人积分页的 `ide_user_ent_usage` 数字作为企业余额，因此之前看到的 500 积分不会再被显示成企业可用额度。

### 调一次 Chat Completions

```bash
curl -sS http://127.0.0.1:8000/v1/chat/completions \
  -H "Authorization: Bearer $RELAY_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"glm-5.4","messages":[{"role":"user","content":"只回复 OK"}],"stream":false}'
```

在控制台「消费记录」可以看到每次请求的输入、缓存命中、输出、席位额度消耗、状态、模型和思考强度。当前企业控制台没有为普通 API 调用返回已结算的用量明细，因此“席位额度消耗”会显示「官方未回传」；输入、缓存命中、输出仍来自上游 `token_usage`。这不代表请求免费或没有消耗；具体账单以企业控制台为准。

模型目录与额度都按当前账号实时查询。若该账号有多个企业席位/管理员视图，额度只取绑定席位（`user_id`）的数据，不把其他席位用量算入。

### 消费记录接口与字段

```bash
curl -s http://127.0.0.1:8000/api/usage/records \
  -H "Authorization: Bearer $RELAY_API_KEY" | python3 -m json.tool
```

每条记录至少包含：

- `input_tokens` / `prompt_tokens`、`cached_tokens`、`output_tokens` / `completion_tokens`、`total_tokens`
- `tokens_source`：`upstream` 表示来自上游 `token_usage`
- `credits_consumed` / `credits_source` / `credits_unit`：只有拿到回传金额或官方已结算用量时才非空
- `requested_reasoning_effort`、`reasoning_effort_applied`、`context_mode`、`max_mode_*`、`tool_*` 等模式字段

控制台表格按「输入 / 缓存命中 / 输出 / 席位额度消耗」分列显示；`cached_tokens` 是输入 token 中命中的部分，缓存命中率在鼠标悬停提示中。

## 6. 与企业版无关的历史功能

- 签到：前端已彻底移除。后端 `/api/checkin/*`、`/api/auto-checkin*` 只为旧部署保留，默认关闭；企业版不要设置 `TRAE_AUTO_CHECKIN=1`。
- 旧 Remote / TraeCode / TraeWork 客户端：代码和旧接口仍保留用于兼容，但启用 `TRAE_CLIENT_CATALOG_FUNCTION` 时不会出现在 `/v1/models` 和控制台。不要在 `.env` 中把 `UPSTREAM_MODE` 改成 `remote`/`work`/`solo`，也不要把 `TRAE_ENTERPRISE_ENABLED` 设为 1。
- 个人账号仍然可以部署；不设置 `TRAE_CLIENT_CATALOG_FUNCTION` 时会走旧的个人账号目录路径。企业版建议始终设置该变量。

## 7. 升级到新的 TRAE 客户端时

1. 先看新客户端 `product.json` 的 `appVersion`、`buildId`，以及本机 `state.vscdb` 中 `AI.agent.model.model_list_map` 下的目录。
2. 更新 `.env` 中所有版本字段（`TRAE_IDE_VERSION*`、`TRAE_SOLO_GATEWAY_VERSION*`、`TRAE_CODE_IDE_VERSION*`）。
3. 如果模型目录、ID 大小写或新的 `-max` 字面 ID 变了，更新 `TRAE_LITERAL_MAX_MODEL_IDS` 并重新核对 `/v1/models`。
4. 重新构建：`sudo docker compose -f docker-compose.enterprise.yml up -d --build --force-recreate`。
5. 依次验证 `/healthz`、`/v1/status`、`/v1/models`、`/api/credits` 和一条最小 Chat Completions。

当前固定值来自 TRAE CN **3.4.33**（`buildId=1269683551234`、`tronBuildVersion=2.3.116726`）。如果升级后行为变化，先回滚旧镜像和旧 `.env`，不要继续用旧版本号猜测新目录。

## 8. 安全提醒

- `127.0.0.1:8000` 是默认监听；不要在公网直接开放 `/web/login`、`/api/*` 等管理路径。它们不像 `/v1/chat/completions` 那样都受 `RELAY_API_KEYS` 保护。
- 如果必须公网访问模型 API，请放在带 HTTPS 和鉴权的反向代理后面，并只放行 `/v1/chat/completions`、`/v1/responses`、`/v1/messages`、`/v1/messages/count_tokens`（以及按需放行 `/v1/models`）。
- `.env`、`data/accounts.json`、`data/usage_records.json` 含有访问凭据或账号数据；不要提交到 Git、贴到聊天或截图外传。
- 只运行一个使用同一账号的 relay 容器，避免重复计费和并发异常。
- 模型或上游接口为第三方非官方接口，升级后可能变化；请保留可回滚的旧镜像与数据备份。
