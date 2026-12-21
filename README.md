<p align="center"><img src="docs/logo.svg" width="96" height="96" alt="Trae2api-cn"></p>

# Trae2api-cn

**把 TRAE CN（含企业版）的模型会话封装为 OpenAI / Anthropic / Responses 兼容 API 的本地模型反代。**

基于 [autumnsentiment/Trae2api-cn](https://github.com/autumnsentiment/Trae2api-cn) 维护。
当前版本 **v1.1.0** 已针对 **企业版 TRAE CN 3.4.33** 客户端完成登录参数、统一
`chat_v3` 模型目录与企业席位额度的适配，同时保留多账号、流式工具调用、
Responses API、Anthropic Messages API 和网页控制台等原有能力。

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11%2B-blue)

> **免责声明**：本项目是个人学习与研究用的非官方项目，与 TRAE / 字节跳动没有关联，
> 也不代表其官方立场或服务质量。请只使用你有权使用的账号，遵守 TRAE 的服务条款与
> 所在组织的规定；请勿用于商业转售或未经授权的用途。使用本项目产生的任何后果由使用者自行承担。

## 目录

- [参考项目与致谢](#references)
- [本版优化](#optimizations)
- [核心功能](#features)
- [快速开始（Docker）](#quickstart)
- [本地安装（不用 Docker）](#local-install)
- [账号授权（网页登录）](#auth)
- [云服务器部署（Ubuntu + HTTPS）](#cloud)
- [配置说明](#configuration)
- [客户端接入](#clients)
- [网页控制台](#console)
- [日常运维与升级](#operations)
- [故障排查](#troubleshooting)
- [开发、测试与发布](#development)
- [目录结构](#layout)
- [安全须知与许可](#security)

<a id="references"></a>
## 参考项目与致谢

本项目建立在这些公开项目的工作之上。协议细节和实现思路参考了以下项目，版权归各自作者所有：

| 项目 | 参考内容 |
| --- | --- |
| [autumnsentiment/Trae2api-cn](https://github.com/autumnsentiment/Trae2api-cn) | 上游项目与 MIT 许可来源；本仓库的协议实现、网页控制台、账号管理和测试基础来自它。 |
| [decolua/9router](https://github.com/decolua/9router) | `remote` 通道的两步会话协议（`POST /chat_sessions` → `GET /chat_sessions/{id}/events`）与事件增量、usage 解析思路。 |
| [cheaper-inference/OmniRoute](https://github.com/cheaper-inference/OmniRoute) | 网页 Remote / Work 会话的请求头、路径和转发流程参考。 |
| ZedeX/trae-local-api（原仓库链接当前不可用） | 文本工具调用兼容格式（如 `arg_key` / `arg_value`）。 |
| [magpie-community/plugins](https://github.com/magpie-community/plugins) | Trae 原生工具调用分片、参数聚合和模型能力 descriptor 规则参考。见 [docs/ide-native-tools.md](docs/ide-native-tools.md)。 |
| [QuantumNous/new-api](https://github.com/QuantumNous/new-api) | 作为上游聚合网关接入时的互操作参考。 |
| [deepseek-ai/deepseek-harness](https://github.com/deepseek-ai/deepseek-harness) | 自定义 OpenAI provider 的客户端兼容性验证之一。 |

同时兼容 OpenAI SDK、Codex（Responses API）、Claude Code（Anthropic Messages API）与
new-api 等客户端/网关。TRAE、TRAE CN 是字节跳动旗下产品；本项目与官方无关，
也不包含上述第三方项目的官方支持或背书。

<a id="optimizations"></a>
## 本版优化

v1.1.0 基于上游 `main` 的 `1248252`（v1.0.11 之后的提交），重点适配 **企业版 TRAE CN 3.4.33**
客户端（测试时 `buildId=1269683551234`、`tronBuildVersion=2.3.116726`）。完整说明见
[docs/release-v1.1.0.md](docs/release-v1.1.0.md)。

| 方面 | v1.0.x 上游 | v1.1.0 |
| --- | --- | --- |
| 模型目录 | 合并 Remote / TraeCode / TraeWork 旧目录，生成大小写别名和合成 `-max` 变体 | `TRAE_CLIENT_CATALOG_FUNCTION=chat_v3` 时只读取当前客户端 `chat_v3` 分组，**模型 ID 与顺序和客户端菜单一致**（测试账号 28 个），不加别名、不混入旧端点目录 |
| 登录参数 | 旧 TraeWork 参数（`auth_from=solo`、旧版本号） | `auth_from=trae`、`loginScope=tob`，客户端版本头更新到 3.4.33 |
| 企业额度 | 把个人积分页的 500 赠送积分当作可用余额 | 读取企业控制台 `get_personal_quota` 的**席位额度**、套餐与更新时间（具体额度以你的账号为准）；`GET /api/credits` 可刷新 |
| 消费明细 | 单次消耗可能用个人积分差值显示为 0 | 拆分**输入 / 缓存命中 / 输出 / 席位额度消耗**四列；没有官方结算数据时显示「官方未回传」，不以 0 冒充 |
| 签到 | 前端有签到、自动签到、一键签到 | 移除全部前端签到入口，导航改为「账号与额度」；旧签到后端仅作兼容保留，默认 `TRAE_AUTO_CHECKIN=0` |
| 其他 | 旧端点、自动路由与企业入口全部显示 | 当前客户端模式隐藏旧上游端点、自动路由与企业版入口；模型测试固定「TRAE 客户端 · chat_v3」通道；企业账号显示名同步 |

其他细节：

- 新增 `TRAE_LITERAL_MAX_MODEL_IDS`，修复 `qwen4-max`、`qwen3.8-max` 被误拆成 `<base>-max`
  1M 变体的问题；修复 `kimi-k3.1-pro` 的函数绑定。
- 新增 `TRAE_STRICT_MODEL_MATCH=0`：当前客户端 `Doubao_1_6` 的内部 provider 名与公开 ID 不同。
- 修复企业账号 `GetUserInfo` 请求 host 与返回结构（`Data.UserInfo`）；账号显示名可以同步。
- 仓库整理：Compose 默认只绑定 `127.0.0.1` 并去掉对外部 `new-api` 网络的依赖；新增
  GitHub Actions 测试、环境初始化脚本、贡献/安全文档和云服务器部署指南。

> **为什么要关闭「企业版入口」**：该选项走的是实验性的企业 Raw 路线，实测返回
> `2001 failed to get app config: record not found`。v1.1.0 使用「企业控制台网关 + 普通
> IDE 的 `chat_v3`」路线：`TRAE_ENTERPRISE_ENABLED=0`、`UPSTREAM_MODE=ide`、
> `TRAE_AUTO_ROUTE=0`。请保持这三项。

<a id="features"></a>
## 核心功能

- OpenAI 兼容接口：`GET /v1/models`、`POST /v1/chat/completions`、`POST /v1/responses`、
  `POST /v1/chat`、`POST /v1`。
- Anthropic Messages 接口：`POST /v1/messages`、`POST /v1/messages/count_tokens`
  （Claude Code 直连），支持 `system`、`tool_use` / `tool_result`、`thinking` 与
  `content_block` 流式事件，鉴权可用 `x-api-key`。
- 流式与非流式输出、SSE 空窗心跳；保留上游排队状态和终止帧顺序，不隐式重放被截断的模型请求。
- 完整工具调用：`tools` / `tool_choice`（auto / none / required / 指定函数）/
  `parallel_tool_calls`，流式 `delta.tool_calls`、原生 IDE 工具协议与文本桥接兼容。
- Codex Responses API：文本流、`function_call`、`custom_tool_call`、namespace 工具、
  `*_call_output` 续轮和 `previous_response_id` 会话缓存。
- 思考内容与正文分离（`reasoning_content` / reasoning 事件）；思考强度
  `reasoning_effort` / `thinking.budget_tokens` 映射到 Trae 原生 `light` / `high` /
  `extra_high` 并按模型描述自动钳制。
- 图片输入（`image_url` / Anthropic `image`），模型不支持视觉时按 descriptor 自动切换。
- 多账号：网页 OAuth 登录、手动凭证、账号模型请求开关、顺序轮询 / 额度优先轮询、
  自动刷新 Cloud-IDE-JWT；模型请求并发不再限制（2026-12-22 起移除 env 与账号槽位上限）。
- 企业席位额度、请求级用量记录（输入 / 缓存命中 / 输出 / 席位额度消耗、状态、模型、
  思考强度、上下文模式与工具调用）和每日用量汇总。
- 网页控制台（`/web/login`）：账号与额度、消费记录、轮询与设置、模型连通性测试。
- Docker 一键部署；预构建镜像（GitHub Actions 发布）；旧 Remote / Work / Solo 端点与
  1M Max 代码仍保留作兼容用途。

<a id="quickstart"></a>
## 快速开始（Docker，推荐）

以下命令都在项目根目录执行。`.env.example` 的示例默认是**企业版 TRAE CN 3.4.33** 的
「企业控制台网页授权 + IDE `chat_v3`」路线。个人账号请看[配置说明](#configuration)里的
「个人账号」小节。

### 1. 准备

- Docker Engine / Docker Desktop（含 Compose v2）；
- 一个有权使用 TRAE CN 模型的企业账号（或个人账号，见上文说明）；
- 可以运行 `python3` 的终端（初始化 `.env` 用，不用于运行服务也可以）；
- 第一次授权时，运行授权助手的电脑需要 Python 3 和浏览器；
- 默认端口：`8000`（API / 控制台，默认只监听本机 `127.0.0.1`）、`8765`（本机授权助手）。

### 2. 获取源码

```bash
git clone https://github.com/ElseifJie/trae2api-cn.git trae2api-cn
cd trae2api-cn
```

也可以从 GitHub Release 下载 `trae-cn-relay-1.1.0.zip`（或 `.tar.gz`）解压后进入目录。

### 3. 生成 `.env` 和随机 API Key

```bash
python3 scripts/bootstrap_env.py
# 等价的手动步骤：cp .env.example .env，然后把
# RELAY_API_KEYS=your-master-key 改成自己的随机值
```

脚本会把 `.env.example` 复制为 `.env` 并生成 64 位随机 `RELAY_API_KEYS`（文件权限 600）。
如果 `.env` 已存在则不会覆盖；如果检测到占位 Key 会只替换这一行。

确认/查看生成的 Key（**不要把 Key 发到聊天群、截图或提交到 Git**）：

```bash
grep '^RELAY_API_KEYS=' .env | cut -d= -f2-
```

`.env` 的默认企业版关键配置见[配置说明](#configuration)；一般只需再按需修改
`TRAE_PUBLIC_BASE_URL`（本机浏览器访问留空即可）等少数项。

### 4. （仅 Linux 主机）准备数据目录权限

容器里的程序以 UID `999` 运行，需要能读写绑定挂载的 `.env` 和 `data/`：

```bash
mkdir -p data
sudo chown -R 999:999 .env data
sudo chmod 600 .env
sudo chmod 700 data
```

macOS / Windows 的 Docker Desktop 通常不需要这一步。若日志出现
`could not save account store: Permission denied` 或 `could not save .env snapshot`，见
[故障排查](#troubleshooting)。

### 5. 启动并检查健康状态

```bash
docker compose up -d --build
docker compose ps
curl -fsS http://127.0.0.1:8000/healthz
# {"status":"ok"}
```

`docker-compose.enterprise.yml` 与根目录 `docker-compose.yml` 等价（只绑定回环地址、
使用 `./data` 并启用日志滚动），企业版也可以使用：

```bash
docker compose -f docker-compose.enterprise.yml up -d --build
```

也可以使用 GitHub Actions 已构建好的 GHCR 镜像（`docker-compose.image.yml` 的镜像地址支持
`TRAE2API_IMAGE` 环境变量覆盖）：

```bash
TRAE2API_IMAGE=ghcr.io/elseifjie/trae2api-cn:1.1.0 \
  docker compose -f docker-compose.image.yml up -d
```

请确认用的是包含 v1.1.0 企业版适配的镜像标签，不要混用上游旧版的 `latest`。
下文以默认 `docker-compose.yml` 为例；使用其他 Compose 文件时给命令加上 `-f 文件名`。

首次构建需要下载 Python 基础镜像与依赖，可能耗时数分钟。查看日志：

```bash
docker compose logs --tail=100
```

### 6. 完成一次网页授权

浏览器打开 <http://127.0.0.1:8000/web/login>，进入「账号与额度」，点击
「使用 Trae 网页授权登录」，按[账号授权](#auth)的步骤完成本机授权助手。

完成后确认：

```bash
curl -fsS http://127.0.0.1:8000/v1/status | python3 -m json.tool
# 其中应有 "has_token": true, "token_ok": true
```

### 7. 验证模型列表与一次对话

```bash
export RELAY_API_KEY="$(grep '^RELAY_API_KEYS=' .env | cut -d= -f2-)"

# 模型列表（原生客户端模式下应与 TRAE 客户端的 chat_v3 菜单一致）
curl -s http://127.0.0.1:8000/v1/models | python3 -m json.tool | head -40

# 把 <MODEL_ID> 换成上一步返回的任一 id
curl -sS http://127.0.0.1:8000/v1/chat/completions \
  -H "Authorization: Bearer $RELAY_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"<MODEL_ID>","messages":[{"role":"user","content":"只回复 OK"}],"stream":false}'
```

返回 `choices[0].message.content` 就说明服务可用。停止服务（数据保留）：

```bash
docker compose down
```

接下来可以在[客户端接入](#clients)中配置 SDK、Codex、Claude Code 或 new-api。

<a id="local-install"></a>
## 本地安装（不用 Docker）

需要 **Python 3.11 或更高版本**。以下在项目根目录执行。

```bash
python3 -m venv .venv
source .venv/bin/activate              # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

python scripts/bootstrap_env.py          # 生成 .env 和随机 RELAY_API_KEYS
uvicorn src.main:app --host 127.0.0.1 --port 8000
```

终端保持开启，然后按下一节的[账号授权](#auth)完成登录，再按
[快速开始的第 7 步](#quickstart)验证 `/v1/models` 与 `/v1/chat/completions`。
不直接暴露公网时保持 `--host 127.0.0.1`；如果要在云服务器上直接用 Python 运行，
同样需要前置 HTTPS 反向代理并只放行模型路径。

开发与测试依赖（含 pytest）：

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

可选的 Windows TraeWork native helper 依赖是 `requirements-native.txt`；Linux Docker 镜像
只安装核心依赖。普通部署不需要安装它。

<a id="auth"></a>
## 账号授权（网页登录）

认证来源由 `TRAE_AUTH_SOURCE` 选择：

| 值 | 说明 |
| --- | --- |
| `web-login` | **推荐**。浏览器授权登录；首次启动不需要 Token，登录后自动写入 `.env` |
| `auto` | 自动解密本机 Trae CN / SOLO CN 的 `storage.json`（仅本机已登录客户端时可用） |
| `env` | 使用 `.env` 中 `TRAE_TOKEN` / `TRAE_REFRESH_TOKEN` / `TRAE_USER_ID` |
| `manual` | 使用网页/App 抓包得到的 `TRAE_MANUAL_TOKEN`（Cloud-IDE-JWT） |
| `cli` | 使用本地 Trae CLI 子进程，不需要 JWT |

### 为什么需要本机授权助手

TRAE 的授权回调地址固定为 `http://127.0.0.1:<端口>/authorize`，浏览器页面不能监听本机
TCP 端口，所以需要在本机运行一个轻量监听器接收回调，再把凭据转发给 relay。
**这是 TRAE 授权流程的限制，不是 relay 暴露了公网端口。**

### 步骤

1. 启动 relay（Docker 或 Python，见上文）；
2. 浏览器打开 `http://127.0.0.1:8000/web/login`，进入「账号与额度」；
3. 点击「使用 Trae 网页授权登录」。页面会自动检测本机 `127.0.0.1:8765` 的授权助手；
4. 若提示未检测到助手，从页面下载 `web_login.py`、`start_auth.sh` 或 `start_auth.bat`
   （下载内容由当前部署实时生成，已写入正确的中转站地址与端口，**无需手动修改**）：
   - macOS / Linux：`sh start_auth.sh`（或 `python3 web_login.py`）；
   - Windows：双击 `start_auth.bat`；
   - 保持助手窗口开启，回到页面重新点击授权；
5. 在浏览器完成 TRAE 登录。企业账号请选择「企业版登录」，使用企业邮箱 / SSO / 企业绑定的飞书；
6. 凭据会自动写回 relay，页面刷新后显示已登录。确认：

   ```bash
   curl -s http://127.0.0.1:8000/v1/status | python3 -m json.tool
   # has_token: true, token_ok: true
   ```

授权成功后，本机授权助手可以关闭；不需要在服务器上安装 TRAE 桌面客户端。
令牌失效或更换账号时才需要重新授权，不要无故重复登录。

> **云服务器 / 远程部署**：请把 `.env` 的 `TRAE_PUBLIC_BASE_URL` 设为你浏览器实际访问的
> 隧道地址（例如 `http://127.0.0.1:18000`），用 `ssh -N -L 18000:127.0.0.1:8000 用户@服务器`
> 建立隧道后，在本机浏览器打开 `http://127.0.0.1:18000/web/login`。页面下载的助手里
> 会带上这个地址。地址、端口或映射变化后请重新下载助手。

授权助手的检查端点是 `http://127.0.0.1:8765/healthz`；relay 侧的下载与信息接口是
`GET /web/login/download?as=py|bat|sh` 和 `GET /web/login/helper-info`。
生成内容只包含部署地址、端口和公开的 `client_id`，不包含账号凭据。

<a id="cloud"></a>
## 云服务器部署（Ubuntu + HTTPS）

> 面向新手的完整版（含安全组、Docker 安装、多账号、备份、升级与完整故障排查表）见
> [docs/CLOUD-DEPLOYMENT.zh-CN.md](docs/CLOUD-DEPLOYMENT.zh-CN.md)。下面是要点速查。

**核心原则：** 8000 端口只绑定 `127.0.0.1`；管理页只通过 SSH 隧道访问；公网只让
HTTPS 反向代理放行模型路径。`/api/*` 的多数管理接口、`/web/login`、`/v1/status`、
`/v1/models` 在应用内**不走 `RELAY_API_KEYS` 校验**，绝不能直接公开。

1. **准备**：一台 Ubuntu 24.04（2 核 2 GB 起步）、一个解析到服务器公网 IP 的域名。
   云安全组只放行 TCP 22、80、443，**不要放行 8000**。
2. **安装 Docker**（Docker 官方仓库）：

   ```bash
   sudo apt-get update
   sudo apt-get install -y ca-certificates curl
   sudo install -m 0755 -d /etc/apt/keyrings
   sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
   sudo chmod a+r /etc/apt/keyrings/docker.asc
   echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu noble stable" \
     | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
   sudo apt-get update
   sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
   ```

3. **获取源码并配置**：

   ```bash
   sudo mkdir -p /opt/trae2api && sudo chown "$USER":"$USER" /opt/trae2api
   cd /opt/trae2api && git clone https://github.com/ElseifJie/trae2api-cn.git app && cd app
   python3 scripts/bootstrap_env.py
   # 编辑 .env：将 TRAE_PUBLIC_BASE_URL 改为 SSH 隧道地址
   # TRAE_PUBLIC_BASE_URL=http://127.0.0.1:18000
   ```

   其余使用 `.env.example` 的企业版默认值（`TRAE_AUTH_URL`、`TRAE_CODE_BASE_URL`、
   `UPSTREAM_MODE=ide`、`TRAE_CLIENT_CATALOG_FUNCTION=chat_v3` 等）。

4. **启动**：

   ```bash
   cd /opt/trae2api/app
   sudo docker compose -f docker-compose.enterprise.yml up -d --build
   sudo chown -R 999:999 .env data && sudo chmod 600 .env && sudo chmod 700 data
   sudo docker compose -f docker-compose.enterprise.yml ps
   curl -fsS http://127.0.0.1:8000/healthz
   sudo ss -lntp | grep ':8000'      # 只应出现 127.0.0.1:8000
   ```

5. **通过 SSH 隧道授权**（在你自己的电脑上执行）：

   ```bash
   ssh -N -L 18000:127.0.0.1:8000 ubuntu@服务器公网IP
   ```

   浏览器打开 <http://127.0.0.1:18000/web/login>，按[账号授权](#auth)完成登录，并在本机
   运行下载的授权助手。确认 `http://127.0.0.1:18000/v1/status` 的 `has_token` 与
   `token_ok` 为 `true`。

6. **安装 Caddy，开启 HTTPS 并做路径白名单**：

   ```bash
   sudo apt install -y caddy
   sudo cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.before-trae2api
   sudo tee /etc/caddy/Caddyfile >/dev/null <<'EOF'
   api.example.com {
       @allowed path /v1/chat/completions /v1/responses /v1/messages /v1/messages/count_tokens
       handle @allowed {
           reverse_proxy 127.0.0.1:8000
       }
       handle {
           respond "Not Found" 404
       }
   }
   EOF
   sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
   sudo systemctl enable --now caddy && sudo systemctl reload caddy
   ```

   把 `api.example.com` 换成你的域名。之后从外网验证：`/api/accounts`、`/web/login`
   应返回 404；不带 Key 的 `/v1/chat/completions` 应返回 401。**不要**把 `/api/*`、
   `/web/login`、`/v1/status` 加入白名单；`/v1/models` 默认不公开，需要时走 SSH 隧道。
   若客户端必须列出模型，应给它 VPN / 固定出口 IP，或另建真正会鉴权的网关。

7. **从外部调用**：

   ```bash
   curl -sS https://api.example.com/v1/chat/completions \
     -H "Authorization: Bearer $RELAY_API_KEY" \
     -H "Content-Type: application/json" \
     -d '{"model":"<MODEL_ID>","messages":[{"role":"user","content":"只回复 OK"}]}'
   ```

8. **更新/备份**：升级前备份 `.env` 与 `data/`（它们含凭据，备份也要当密钥保存）；
   之后 `git fetch`、切到新版本并 `sudo docker compose -f docker-compose.enterprise.yml up -d --build`。
   更完整的步骤和升级注意事项见[云服务器部署指南](docs/CLOUD-DEPLOYMENT.zh-CN.md)。

<a id="configuration"></a>
## 配置说明

完整变量及逐项注释见 [.env.example](.env.example)；以下是影响「能不能跑起来」的关键项。

| 变量 | 示例 / 默认 | 说明 |
| --- | --- | --- |
| `RELAY_API_KEYS` | 必须修改 | API Key，多个用逗号分隔。**为空时 API Key 校验会关闭**；请用 `scripts/bootstrap_env.py` 生成随机 Key |
| `TRAE_AUTH_SOURCE` | `web-login` | 推荐网页授权；其他来源见[账号授权](#auth) |
| `TRAE_AUTH_URL` | `https://console.enterprise.trae.cn/authorization` | 企业账号授权入口；个人账号改为 `https://www.trae.cn/authorization` |
| `TRAE_PUBLIC_BASE_URL` | 空 | 生成授权助手时写入的 relay 地址。本机访问可留空自动判断；SSH 隧道场景设为 `http://127.0.0.1:18000` |
| `TRAE_CODE_BASE_URL` | `https://console.enterprise.trae.cn` | 企业网关地址（只填主机名）。个人账号注释掉，使用默认网关 |
| `UPSTREAM_MODE` | `ide` | 企业版走 `ide`（`chat_v3`）。旧模式保留：`remote` / `work` / `solo` / `web` / `cli`；`raw` 是已失效的实验性企业入口，不要用 |
| `TRAE_AUTO_ROUTE` | `0` | 旧版自动路由；企业版保持 0 |
| `TRAE_ENTERPRISE_ENABLED` | `0` | 历史「企业版入口」开关，**保持 0**（见上文） |
| `TRAE_CLIENT_CATALOG_FUNCTION` | `chat_v3` | 原生客户端模型目录模式；只读指定 function 的模型，控制台显示单列模型 |
| `TRAE_IDE_VERSION` / `TRAE_IDE_VERSION_CODE` | `3.4.33` / `1269683551234` | 必须与当前 TRAE CN 客户端 `product.json` 的 `appVersion` / `buildId` 一致，否则上游只能返回旧目录 |
| `TRAE_CODE_IDE_VERSION`、`TRAE_SOLO_GATEWAY_VERSION` 等 | `3.4.33` / `1269683551234` | 分别为 IDE 原生目录和旧 Solo 链路使用的版本；本版一起对齐 |
| `TRAE_LITERAL_MAX_MODEL_IDS` | `qwen4-max,qwen3.8-max` | 真实以 `-max` 结尾的模型 ID，不能拆成 `<base>-max` 1M 变体 |
| `TRAE_STRICT_MODEL_MATCH` | `0` | 放宽 `Doubao_1_6` 的内部 provider 名比较；若安全策略不允许可设回 `1` 并从对外列表移除该模型 |
| `TRAE_AUTO_CHECKIN` | `0` | 企业版不需要签到，保持关闭 |
| `TRAE_MODEL_REQUEST_PARALLEL_LIMIT` | 已移除 | 旧的进程级模型请求并发上限，已从 env 删除并被代码忽略；现在不再限制模型并发 |
| `TRAE_WEB_SLOT_TIMEOUT` | `60` | 旧兼容参数；并发槽位限制已移除，现在没有槽位可等待 |
| `TRAE_VERBOSE_REASONING` | `0` | 是否默认输出完整思考文本；也可在控制台切换 |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | 容器内监听地址/端口；宿主机只通过 Compose 的 `127.0.0.1:${RELAY_PORT:-8000}:${PORT:-8000}` 发布 |
| `RELAY_PORT` | `8000` | 宿主机发布端口（Docker Compose 使用） |
| `WEB_LOGIN_LISTENER_PORT` | `8765` | 本机授权助手的回调监听端口（不在 relay 容器中监听） |
| `TRAE_WEB_BASE_URL` | `https://trae-api-cn.mchost.guru/api/remote/v1` | 旧 Remote 通道地址，企业版默认路线不使用 |
| `TRAE_RAW_BASE_URL` / `TRAE_RAW_APP_ID` | 见 `.env.example` | 实验性企业 Raw 通道配置，当前企业版路线不使用 |

2026-12-22 起模型请求不再受本地并发限制；变更细节、验证和 kimi-k3.1-pro 的单账号推荐并发见
[`docs/UNLIMITED-CONCURRENCY.md`](docs/UNLIMITED-CONCURRENCY.md)。

### 个人账号

`.env.example` 默认给的是企业版配置。使用**个人版 TRAE CN** 时，按上游项目的原说明调整：

```dotenv
TRAE_AUTH_URL=https://www.trae.cn/authorization
# TRAE_CODE_BASE_URL=        # 注释掉：使用默认 trae-api-cn.mchost.guru 网关
# TRAE_CLIENT_CATALOG_FUNCTION=  # 注释掉：恢复旧的多端点模型目录
UPSTREAM_MODE=remote
```

（`TRAE_AUTH_SOURCE=web-login` 对个人账号同样可用；旧版 `auto` 模式仅适用于本机已安装
并登录 TRAE CN 客户端的情况。）v1.1.0 的企业适配基于企业账号测试；个人版旧通道是否适用于
你所在地区/客户端版本，需要自行验证。企业版 3.4.33 的官方文档和配置见
[docs/ENTERPRISE-TRAE-CN-3.4.md](docs/ENTERPRISE-TRAE-CN-3.4.md)。

### 旧端点和 1M Max

`remote`、`work`、`solo`、`web`、`cli` 等旧通道代码仍保留；启用 `chat_v3` 客户端目录
模式后控制台不显示旧端点设置。`remote` 的 `1M Max`（`TRAE_REMOTE_MAX_MODE`）、
`TRAE_REMOTE_ONLY_MODELS`、`TRAE_TASK_MODEL_ROUTING` 等同样属旧通道行为，详见
`.env.example` 注释。当前企业版统一走 `chat_v3`，不需要开启这些选项。

<a id="clients"></a>
## 客户端接入

拿到 `RELAY_API_KEY` 后：

```text
Base URL : http://127.0.0.1:8000/v1      （云上对外为 https://你的域名/v1）
API Key  : .env 中 RELAY_API_KEYS 的值
Model    : GET /v1/models 返回的任一模型 ID
```

### 接口一览

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/v1/models` | 当前账号的模型目录（项目内该路径不走 API Key 校验，勿公开） |
| POST | `/v1/chat/completions` | OpenAI Chat Completions（流式 / 非流式、工具） |
| POST | `/v1/chat`、`/v1` | 兼容的旧 Chat 入口 |
| POST | `/v1/responses` | Codex Responses API（`previous_response_id`、工具续轮） |
| POST | `/v1/messages` | Anthropic Messages API（Claude Code） |
| POST | `/v1/messages/count_tokens` | 本地估算输入 token，不发上游请求 |
| GET | `/healthz` | 健康检查，返回 `{"status":"ok"}` |
| GET | `/v1/status` | 服务状态（`has_token` / `token_ok` 等） |
| GET | `/web/login` | 网页控制台 |

鉴权：`Authorization: Bearer <RELAY_API_KEY>`，或 Anthropic 客户端的
`x-api-key: <RELAY_API_KEY>`。

### OpenAI SDK

```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:8000/v1", api_key="<RELAY_API_KEY>")
response = client.chat.completions.create(
    model="<MODEL_ID>",
    messages=[{"role": "user", "content": "只回复 OK"}],
    stream=False,
)
print(response.choices[0].message.content)
```

把 `stream=False` 改成 `stream=True` 即可获得标准 SSE 流；SDK 的 base URL 以 `/v1` 结尾。

### Codex（Responses API）

```toml
model_provider = "trae-relay"
model = "<MODEL_ID>"

[model_providers.trae-relay]
base_url = "http://127.0.0.1:8000/v1"
wire_api = "responses"
requires_openai_auth = true
```

使用 `/v1/responses`，不要把 `wire_api` 改成 Responses 后仍返回 Chat Completions。若前面
还有 new-api，请确认其对 `/v1/responses` 做原样转发。

### Claude Code（Anthropic Messages API）

```bash
export ANTHROPIC_BASE_URL=http://127.0.0.1:8000
export ANTHROPIC_API_KEY="<RELAY_API_KEY>"
export ANTHROPIC_MODEL="<MODEL_ID>"
```

`ANTHROPIC_BASE_URL` 通常不带 `/v1`；relay 支持 `system`、`tool_use` / `tool_result`、
`thinking` 与流式 `content_block` 事件。

### 工具调用

工具调用使用标准多轮协议：首次请求带 `tools`（OpenAI function 格式）与
`tool_choice`；模型返回 `message.tool_calls`（非流式）或 `delta.tool_calls` 增量（流式），
`finish_reason` 为 `tool_calls`。调用端执行工具后，把 assistant 的 `tool_calls` 消息与
`role: "tool"`、`tool_call_id`（建议带 `name`）的回合结果一起发回。

relay **只转发**工具协议，不执行工具，也不接触调用方文件系统。`client_context` 只用于
告诉模型调用方的工作区/终端环境，不能替代客户端工具实现。模型输出属于不可信内容，
请自行做工具名 allowlist、参数校验与权限/超时限制。IDE / Solo 使用原生工具协议
（`tools` 字段），Remote / Work 使用文本桥接。原生工具分片的详细规则见
[docs/ide-native-tools.md](docs/ide-native-tools.md)。

### 思考强度、1M Max、图片

- 请求可带 `reasoning_effort`（`minimal/low` → `light`，`medium/high` → `high`，
  `xhigh/max/ultra` → `extra_high`）、`reasoning: {"effort": ...}`、
  `thinking.budget_tokens` 等，统一映射到 Trae 原生档位，并按模型描述自动钳制。
- `thinking: {"type":"enabled"}` 或 `include_reasoning: true` 时，思考进入
  `reasoning_content` / Responses reasoning 事件，不混进正文。
- 1M Max 只对旧 Remote 端点且当前账号 descriptor 明确声明 `max_mode` 的模型生效，
  当前企业版 `chat_v3` 路线不使用它；不要按模型名称推断能力。
- 图片输入使用 `image_url`（OpenAI）或 `image`（Anthropic），支持 data URL 与远程 URL；
  模型不支持视觉时，按当前账号的 descriptor 自动切换到可用的多模态模型。

<a id="console"></a>
## 网页控制台

启动后访问 `http://127.0.0.1:8000/web/login`：

- **概览**：总 tokens / 输入 / 输出 / 缓存 / 今日用量、有效账号数、按日堆叠柱状图（7/14/30 天）、
  服务状态、企业席位额度与每日汇总。
- **账号与额度**：网页授权、本机助手下载、手动凭证、账号列表、企业席位额度、模型请求开关。
- **消费记录**：按请求显示输入 / 缓存命中 / 输出 / 席位额度消耗、状态、模型、思考强度、
  上下文模式与工具调用信息。
- **轮询与设置**：多账号轮询（顺序 / 额度优先）、Relay 端口、1M Max（旧端点模式）等；
  当前客户端模式隐藏旧端点与自动路由设置。
- **模型测试**：批量测试模型连通性（可选文本/工具探针、思考强度等），当前模式固定为
  「TRAE 客户端 · chat_v3」通道。

企业席位额度来自企业控制台 `get_personal_quota`（具体额度以你的账号为准），不再显示个人积分
500 赠送积分。消费记录中的 `credits_consumed` 在没有官方结算数据时为 `null`
（界面显示「官方未回传」），`input_tokens` / `cached_tokens` / `output_tokens` 来自上游
`token_usage`。记录接口：`GET /api/usage/records`、`GET /api/credits`。

<a id="operations"></a>
## 日常运维与升级

```bash
# 查看状态、日志（Docker）
docker compose ps
docker compose logs -f --tail=100

# 改完 .env 后让配置生效
docker compose up -d --force-recreate

# 停止 / 重启（数据保留）
docker compose down
docker compose restart

# 查看健康状态
curl -fsS http://127.0.0.1:8000/healthz
curl -s http://127.0.0.1:8000/v1/status | python3 -m json.tool
```

**升级**：先备份 `.env`、`data/` 与当前可用的镜像/源码版本，再更新代码并重新构建：

```bash
git fetch origin
git checkout <新的 release tag 或 commit>
docker compose up -d --build
# 确认日志、/v1/status 的 token_ok 和一条最小 chat 请求后再清理旧备份
```

**备份**：至少备份 `.env` 和 `data/`（账号、消费记录、每日用量）；它们包含凭据，备份文件
权限设为 600，不要上传到公开位置。已有辅助脚本：

```bash
sudo bash scripts/backup_runtime.sh
```

它会把当前容器镜像、容器内源码、宿主配置和数据写到 `backups/<时间戳>-runtime/` 并生成
SHA-256 校验清单。Docker 的 `down` 不会删除绑定挂载的 `./data`；不要随意加 `-v`。
只运行一个使用同一账号的 relay 实例，不要用多个副本「扩容」同一账号。

<a id="troubleshooting"></a>
## 故障排查

| 现象 | 检查 / 处理 |
| --- | --- |
| `docker compose up` 报 `.env` 不存在 | 在项目根目录执行 `python3 scripts/bootstrap_env.py` 或 `cp .env.example .env` |
| 8000 端口被占用 | 改 `.env` 的 `RELAY_PORT`（或 `PORT`）后 `docker compose up -d --force-recreate`；仅 `restart` 不会改变端口映射 |
| 请求返回 401 `Invalid API key` | 使用 `.env` 中 `RELAY_API_KEYS` 的值，请求头为 `Authorization: Bearer ...`（Anthropic 可用 `x-api-key`）；改过 Key 后需重建容器 |
| 日志 `could not save account store: Permission denied` | Linux 上 `sudo chown -R 999:999 data && sudo chmod 700 data` 后重启 |
| 日志 `could not save .env snapshot` | `sudo chown 999:999 .env && sudo chmod 600 .env` 后重启；账号数据实际在 `data/` |
| `has_token: false` / `token_ok: false` | 尚未完成授权或令牌失效：按[账号授权](#auth)完成网页授权 |
| 页面提示「未检测到本机授权助手」 | 确认本机 8765 端口空闲、助手已运行、`TRAE_PUBLIC_BASE_URL` 与浏览器地址一致；SSH 隧道保持开启；重新从当前页面下载助手 |
| 登录后提示「TraeWork 已升级为全新的 TRAE」 | 确认运行 v1.1.0 或更高版本并已重建容器；关闭旧助手，重新下载并授权 |
| 后台仍是 38 个模型 / 旧的 Remote、TraeCode、TraeWork 三列 | 确认 `.env` 有 `TRAE_CLIENT_CATALOG_FUNCTION=chat_v3` 和 3.4.33 版本号，修改后 `up -d --build --force-recreate`，浏览器强制刷新 |
| 额度仍显示 500 积分 / 没有企业席位额度 | 确认用 v1.1.0 且登录企业控制台 host；查看 `/api/credits` 的 `billing_mode` / `unit` / `total_limit` / `plan_name`，等待额度刷新 |
| 「席位额度消耗」显示「官方未回传」 | 企业控制台对普通 API 调用没有返回结算明细，这是当前上游限制；token 明细仍正常。不要伪造 0 |
| `2001 failed to get app config: record not found` | 误开了历史「企业版入口」；设 `TRAE_ENTERPRISE_ENABLED=0`，使用企业控制台网关 + `UPSTREAM_MODE=ide` |
| `qwen4-max` / `qwen3.8-max` 报模型不存在 | 确认 `TRAE_LITERAL_MAX_MODEL_IDS=qwen4-max,qwen3.8-max`，重建容器 |
| `kimi-k3.1-pro` 返回 4001 / 模型 scope 错误 | 确认使用 v1.1.0 的统一 `chat_v3` 路线，勿退回旧 `solo_agent` 绑定 |
| 修改 `.env` 没生效 | 用 `docker compose up -d --force-recreate`，而不是仅 `restart` |
| 502 / 上游 4028 / 429 / 4011 | 换一个 `/v1/models` 中的模型；检查账号权益；本地并发限制已移除（旧 `TRAE_MODEL_REQUEST_PARALLEL_LIMIT` 被忽略），上游仍可能限流，等待后重试 |
| 助手显示已检测但授权后无变化 | 确认浏览器地址与 `TRAE_PUBLIC_BASE_URL` 同源；查看 `/v1/status` 与 `docker compose logs --tail=100`；不要直接重复登录已有效的账号 |
| 构建很慢或拉镜像失败 | 服务器需能访问 Docker Hub / PyPI；检查出网、DNS 与镜像源；本地可先 `docker compose build` 缓存 |

更多云上故障（证书、Caddy、DNS、安全组、SSH 隧道）见
[docs/CLOUD-DEPLOYMENT.zh-CN.md](docs/CLOUD-DEPLOYMENT.zh-CN.md) 的故障排查表。

<a id="development"></a>
## 开发、测试与发布

```bash
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements-dev.txt

python -m pytest -q                  # 全量离线回归
python -m pytest tests/test_sse.py -q
```

测试默认离线、可重复，并通过 `tests/conftest.py` 隔离 `.env` 与 `data/`，不会使用真实账号。
当前全量结果：**1392 passed, 6 skipped, 984 subtests passed**（Windows 启动器相关测试在
macOS / Linux 上跳过）。环境变量初始化脚本的测试见 `tests/test_bootstrap_env.py`。

GitHub Actions 工作流：

- `.github/workflows/tests.yml`：向 `main` push 及 PR 时在 Python 3.11 / 3.13 上运行全部测试；
- `.github/workflows/release.yml`：推送 `v*.*.*` 标签（或在 Actions 里手动运行）后，
  先跑测试，再生成源码包 `trae-cn-relay-<version>.zip` / `.tar.gz` / `.sha256` 与
  `trae-auth-helper-<version>.zip`，创建 GitHub Release，并构建 `linux/amd64`、`linux/arm64`
  的 GHCR 镜像，标签为版本号与 `latest`。镜像名按当前仓库动态推导（fork 会推到自己的命名空间）。

发布一个版本的大致步骤：

```bash
# 更新版本号、CHANGELOG 与 docs/release-vX.Y.Z.md 后
git add -A && git commit -m "release: v1.1.0"
git tag -a v1.1.0 -m "Trae2api-cn v1.1.0"
git push origin main --tags
```

本地打包（只包含 Git 已跟踪文件，自动排除 `.env`、`data/` 等本地状态）：

```bash
python scripts/package_source.py --version v1.1.0 --ref HEAD --output dist
python scripts/build_auth_helper_assets.py --version v1.1.0 --output dist
```

贡献流程、代码约定和提交前清单见 [CONTRIBUTING.md](CONTRIBUTING.md)。

<a id="layout"></a>
## 目录结构

```text
.
├── src/                       relay 服务与协议转换
│   ├── main.py                路由、端点调度、网页控制台、企业额度与消费记录
│   ├── trae_client.py         IDE 端点、账号槽位、模型列表
│   ├── trae_remote_client.py  Remote / Work 会话协议
│   ├── raw_client.py          旧 Raw v2 协议（实验性企业入口）
│   ├── responses_api.py       Responses API 转换与会话缓存
│   ├── anthropic_api.py       Anthropic Messages API 转换
│   ├── sse.py                 SSE 转换、thinking 分离与工具调用解析
│   ├── reasoning_effort.py    思考强度映射
│   └── auth.py / trae_decrypt.py  授权、账号存储与凭据解密
├── web_login.py               网页授权助手与授权页面
├── tests/                     离线协议、流式、路由与回归测试
├── docs/                      发布说明、企业版指南、云部署指南、协议参考
├── scripts/                   bootstrap_env.py、源码打包、授权助手构建、运行态备份
├── tools/, native/            可选 Windows TraeWork native helper
├── .github/workflows/         GitHub Actions 测试与发布流程
├── Dockerfile / docker-compose*.yml
├── .env.example               配置模板（含逐项注释）
├── README.md / CHANGELOG.md / CONTRIBUTING.md / SECURITY.md
└── LICENSE
```

`src/` 是正式可部署源码边界。`tests/` 不进 Docker 构建上下文；`.env`、`data/`、`backups/`
与本地探针不进入 Git 或发布包。

<a id="security"></a>
## 安全须知与许可

- **不要把 8000 端口或控制台直接暴露公网。** 管理接口、授权页、状态和模型列表等路径在
  应用内不走 `RELAY_API_KEYS` 校验；公网只能经 HTTPS 反向代理放行明确列出的模型路径。
  详见 [SECURITY.md](SECURITY.md)。
- `.env`、`data/accounts.json`、`data/usage_records.json`、`data/usage_stats.json` 及其备份
  包含账号凭据或数据，已在 `.gitignore` / `.dockerignore` 中排除；不要提交或分享。
- `RELAY_API_KEYS` 为空时 API Key 校验会关闭。请始终设置随机 Key，并在 HTTPS 或本机回环
  上传输它。
- 工具调用和模型输出是不可信内容。调用端应限制工具名、参数 schema、路径/命令权限与超时；
  提示词、工具 schema、`client_context` 与工具结果都会发送给 TRAE 上游，敏感内容请先脱敏。
- 不要频繁重放、自动重试已输出内容的请求或隐式续写；那可能造成重复消费。收到
  `finish_reason=length` 或上游提前断流时，由调用端决定是否开启下一轮。
- 安全漏洞请按 [SECURITY.md](SECURITY.md) 私下报告，不要公开贴出 Token 或复现细节。

**许可**：MIT License，见 [LICENSE](LICENSE)；Copyright (c) 2026 autumnsentiment。
参考项目归其各自作者所有。本项目仅用于学习与研究，不对账号风险、上游稳定性或第三方
使用后果作任何保证。
