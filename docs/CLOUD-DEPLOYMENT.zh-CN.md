# Trae2api-cn 云服务器部署指南（新手版）

> 本文对应 **Trae2api-cn v1.1.0**（已包含 TRAE CN 3.4.33 企业版适配）。
> 目标：在一台全新的 Ubuntu 24.04 Linux 云服务器上部署一个 Trae2api-cn
> 实例，提供一个 OpenAI 兼容的 HTTPS 接口，供其它 Agent 使用 TRAE CN 账号的额度。
>
> 第一次部署请按本文一步步执行；常用命令速查和故障排查可同时参考 [README](../README.md)。

## 开始前必须知道的三件事

1. **不要直接把 8000 端口开放到公网。**  
   这个项目的 `/api/accounts`（以及同前缀的接口）、`/web/login`、`/v1/status`、`/v1/models` 等路径即使设置了 `RELAY_API_KEYS`，也会跳过应用的 API Key 校验。管理页面必须只通过 SSH 隧道或 VPN 访问；公网反向代理只放行明确列出的模型接口。
2. **准备一个域名和 HTTPS 证书。**  
   本指南用 Caddy 自动申请证书，不推荐明文 HTTP 直接调用。中国大陆服务器用公网域名通常需要完成 ICP 备案，具体按云服务商要求办理。
3. **这是非官方模型通道，不是 TRAE 官方 API。**  
   Trae2api-cn 使用账号登录态调用 TRAE 云端通道。它可能受套餐、模型、上游限流和服务条款限制，不适合未经授权转售或作为有 SLA 的生产系统。请只使用你有权使用的账号，并先遵守适用协议。项目 README 也标注了“仅供学习使用，请勿用于商业用途”。

本指南先完成**单账号**部署；同一实例添加多个账号的方法见第 10 节。

---

## 1. 准备信息与网络

下面用三个占位符表示你要替换的内容：

| 占位符 | 例子 | 含义 |
|---|---|---|
| `ubuntu` | `ubuntu` 或你云服务商默认的登录用户 | SSH 登录用户名 |
| `服务器公网 IP` | `203.0.113.10` | 云服务器的公网 IPv4 |
| `api.example.com` | `trae-api.yourdomain.com` | 已解析到服务器公网 IP 的域名 |

本文的命令按 macOS / Linux 的 Bash 或 zsh 终端书写。Windows 用户建议在 WSL 中执行；如果使用 PowerShell，要注意 `export`、`curl`、`<` 重定向等写法不同。本机若只有 `python` 命令而没有 `python3`，把命令里的 `python3` 替换为 `python` 即可。

建议的服务器配置：

- Ubuntu 24.04 LTS，x86_64 或 arm64；
- 2 核 CPU、2 GB 内存、20 GB 磁盘起步。Docker 构建依赖时内存占用会稍高；
- 服务器能访问 GitHub、Docker 镜像仓库和 TRAE CN 的上游服务；
- 你有 SSH 登录权限，并能使用 `sudo`。

### 在云厂商控制台配置安全组

只允许以下入站流量：

| 端口 | 来源 | 用途 |
|---|---|---|
| TCP 22 | 你的管理 IP（最好限制来源） | SSH 登录和管理隧道 |
| TCP 80 | `0.0.0.0/0` | Caddy 申请证书及跳转 HTTPS |
| TCP 443 | 调用 Agent 的出口 IP，或 `0.0.0.0/0` | HTTPS 模型接口 |
| TCP 8000 | **不放行** | relay 只监听本机回环地址 |

如果你要限制 443 的来源 IP，可以先确认其它 Agent 的固定出口 IP。正式开放前先不要放行全部端口。

如果你使用 Ubuntu 的 UFW，可以额外执行（**必须先允许 SSH，再启用 UFW**）：

```bash
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
sudo ufw status
```

不要只依赖 UFW 来限制 Docker 端口；Docker 的端口发布可能绕过 UFW。本文已经通过“只绑定 127.0.0.1”和云安全组双重限制 8000。

### 配置域名解析

在域名控制台添加一条 A 记录：

```text
api.example.com → 服务器公网 IP
```

如果使用 Cloudflare 等 CDN，建议首次验证证书时先使用“仅 DNS / DNS only”，确认部署成功后再决定是否代理。开启代理可能影响自动证书申请和 SSE 流式响应。

---

## 2. 登录服务器并安装基础软件

在你自己电脑的终端中执行：

```bash
ssh ubuntu@服务器公网 IP
```

登录后更新软件包并安装基础工具：

```bash
sudo apt update
sudo apt install -y ca-certificates curl git openssl
```

检查系统时间（Token 有有效期，时间错误会导致认证失败）：

```bash
timedatectl status
```

---

## 3. 安装 Docker 和 Compose 插件

下面的命令适用于 **Ubuntu 24.04**，使用的是 Docker 官方仓库：

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu noble stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null

sudo apt-get update
sudo apt-get install -y \
  docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
```

检查安装：

```bash
sudo docker version
sudo docker compose version
```

如果能看到 Client、Server 和 Compose 版本号，就可以继续。

> 本指南后面全部使用 `sudo docker compose ...`。这可以避免把普通用户加入
> `docker` 用户组带来的权限扩大，也能保证 Compose 能读取下文权限为 `600`
> 的 `.env` 文件。

---

## 4. 下载 v1.1.0 项目源码

本项目的仓库地址是 <https://github.com/ElseifJie/trae2api-cn>。如果你使用自己的 fork，替换下面的地址：

```bash
sudo mkdir -p /opt/trae2api
sudo chown "$USER":"$USER" /opt/trae2api
cd /opt/trae2api
git clone https://github.com/ElseifJie/trae2api-cn.git app
cd app
git log -1 --oneline
mkdir -p data
```

也可以从 GitHub Release 下载 `trae-cn-relay-1.1.0.zip` 或 `.tar.gz` 源码包，解压后放到
`/opt/trae2api/app`。确认 `git log -1 --oneline` 是 v1.1.0 对应的提交；如果仓库已创建
`v1.1.0` 标签，也可以执行 `git checkout v1.1.0`。

> 建议固定到 release tag 或 commit 以便复现。项目更新后是否升级、修复了什么，应先看
> release notes 并做好备份，不要未经测试直接 `git pull` 覆盖线上版本。

---

## 5. 创建 `.env` 配置

项目需要的变量很多，但单账号云部署只需要下面这些。直接复制整段命令即可，其中 API Key 会自动生成随机值：

```bash
cd /opt/trae2api/app
cat > .env <<EOF
# --- 账号授权 ---
TRAE_AUTH_SOURCE=web-login
TRAE_EDITION=cn
# 企业账号使用企业控制台授权页；个人账号改为 https://www.trae.cn/authorization
TRAE_AUTH_URL=https://console.enterprise.trae.cn/authorization
TRAE_PUBLIC_BASE_URL=http://127.0.0.1:18000
TRAE_TRUST_PROXY_HEADERS=0
WEB_LOGIN_LISTENER_PORT=8765

# --- 服务监听 ---
# 容器内必须监听 0.0.0.0；宿主机只把它映射到 127.0.0.1
HOST=0.0.0.0
PORT=8000

# --- API 鉴权 ---
# 每执行一次本段命令都会生成新 Key，之后在其它 Agent 中使用此 Key
RELAY_API_KEYS=$(openssl rand -hex 32)

# --- 上游行为（企业账号）---
# 企业账号走企业控制台网关，使用普通 IDE 路线，不开启实验性“企业版入口”
TRAE_CODE_BASE_URL=https://console.enterprise.trae.cn
UPSTREAM_MODE=ide
TRAE_AUTO_ROUTE=0
TRAE_ENTERPRISE_ENABLED=0

# --- 对齐当前 TRAE 3.4.33 客户端模型目录与版本 ---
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

# 模型请求并发不再限制；旧的 TRAE_MODEL_REQUEST_PARALLEL_LIMIT 已移除
TRAE_WEB_SLOT_TIMEOUT=60

# --- 企业版不需要签到；旧签到任务保持关闭 ---
TRAE_AUTO_CHECKIN=0
EOF
chmod 600 .env
```

重点说明：

- `TRAE_AUTH_SOURCE=web-login`：云服务器没有登录过的 TRAE 桌面客户端，应使用浏览器授权；不要用本机 `storage.json` 的 `auto` 模式。
- `TRAE_AUTH_URL=https://console.enterprise.trae.cn/authorization`：这是企业账号的登录入口，会显示“企业版登录”以及企业邮箱、企业 SSO、豆包飞书等登录方式。项目默认的 `www.trae.cn/authorization` 是个人账号入口，企业账号在那里会被要求使用个人账号。若你用的是**个人订阅**，请把这行改成 `https://www.trae.cn/authorization`；若企业有专属控制台域名，则使用该域名的 `/authorization` 路径。
- `TRAE_PUBLIC_BASE_URL=http://127.0.0.1:18000`：这不是公网 API 地址，而是**你本机通过 SSH 访问授权页面时使用的地址**。第 7 节会让本机的 18000 端口转发到服务器的 8000 端口。若你本机的 18000 已被占用，可换成别的本机端口，但 `.env` 里的值、浏览器地址和 SSH 命令要同步改。
- 模型请求并发已不再限制：旧的 `TRAE_MODEL_REQUEST_PARALLEL_LIMIT` 已从 .env 删除并被代码忽略（账号的 `model_parallel_limit` 字段也不再生效）。上游仍可能按账号限流，遇到 429/4011 应等待后重试。
- `TRAE_CODE_BASE_URL=https://console.enterprise.trae.cn`：这是企业账号实际能调用模型的网关。个人账号不需要这个值，按个人账号的默认网关走。
- `UPSTREAM_MODE=ide` + `TRAE_AUTO_ROUTE=0`：强制所有请求走 IDE 路线。TRAE 企业账号的纯文本和工具请求都可以通过这个路线工作；不要再让“自动路由”把纯文本请求送到个人账号的 Remote 网关。
- `TRAE_ENTERPRISE_ENABLED=0`：保持“企业版入口”关闭。这个开关走的是实验性的 Raw/企业 app-config 路线，实测会返回 `2001 failed to get app config: record not found`，**不是本指南使用的工作路线**。
- `TRAE_CLIENT_CATALOG_FUNCTION=chat_v3`：启用本版的“TRAE 客户端模型目录”模式。模型列表只取当前客户端 `chat_v3` 分组的真实目录，不再把旧的 Remote / TraeCode / TraeWork 目录合并成一份列表。
- `TRAE_IDE_VERSION=3.4.33`、`TRAE_IDE_VERSION_CODE=1269683551234` 等版本值：必须与当前安装的 TRAE 3.4.33（本机 `product.json` 的 appVersion / buildId）一致。上游会按客户端版本决定返回哪些模型；用旧值只会拿到旧模型或残缺目录。
- `TRAE_LITERAL_MAX_MODEL_IDS=qwen4-max,qwen3.8-max`：`qwen4-max` 和 `qwen3.8-max` 是真实模型 ID，不是“基础模型 + 1M Max 后缀”。不设置时，代码会把它们错误地拆成 `qwen4` / `qwen3.8`。
- `TRAE_STRICT_MODEL_MATCH=0`：当前客户端的 `Doubao_1_6` 在服务端可能返回内部 provider 名 `trae_tob_seed-code-lite-dev-0602-fixed`，与公开 ID 不同。这个开关让该模型可以正常工作；它放宽的是项目侧的模型名一致性检查。如果安全要求不允许，可设回 `1` 并从对外列表中移除该模型。
- `TRAE_AUTO_CHECKIN=0`：新版控制台已经没有签到/自动签到入口；保持 0，不要启用旧签到后端，也不要改成绕过风控或自动轮换设备的配置。

查看生成的 Key（终端会显示密钥，注意不要在公开场合截图）：

```bash
sudo grep '^RELAY_API_KEYS=' /opt/trae2api/app/.env
```

值就是 `=` 后面的 64 位十六进制字符串。后面调用 API 时使用它。

### 5.1 本版已经整合的 TRAE CN 3.4.33 客户端适配

v1.1.0 已经把登录参数、3.4.33 客户端版本头、`chat_v3` 统一模型目录、
`-max` 字面模型 ID、企业席位额度、逐请求 token 明细与前端签到移除等改动直接合入源码，
**不需要再手工应用补丁，也不需要 `git apply`**。

这些适配来自对 TRAE CN 3.4.33 客户端协议与模型目录的测试，不是官方承诺的接口。
客户端升级后可能需要同步调整版本号和模型目录，详见
[企业版 TRAE CN 3.4.33 指南](ENTERPRISE-TRAE-CN-3.4.md) 的升级章节。

---

## 6. 启动容器

仓库里的 `docker-compose.yml` 与 `docker-compose.enterprise.yml` 都已经配置为：

1. 只发布到 `127.0.0.1:${RELAY_PORT:-8000}`，默认端口 8000；
2. 不依赖额外的外部 Docker 网络；
3. 使用 `./data` 保存账号与消费记录，并启用日志滚动。

```bash
cd /opt/trae2api/app
sudo docker compose -f docker-compose.enterprise.yml up -d --build
```

第一次构建要下载基础 Python 镜像和依赖，可能需要几分钟。
（`docker-compose.enterprise.yml` 与默认的 `docker-compose.yml` 等价，可按习惯二选一。）

容器里的程序以 UID `999` 运行，必须让它能读写 `.env` 和 `data/`，否则登录或保存账号会失败：

```bash
sudo chown -R 999:999 .env data
sudo chmod 600 .env
sudo chmod 700 data
```

然后检查容器状态：

```bash
sudo docker compose -f docker-compose.enterprise.yml ps
sudo docker compose -f docker-compose.enterprise.yml logs --tail=100
```

应看到容器 `Up ... (healthy)`，日志中有：

```text
Uvicorn running on http://0.0.0.0:8000
```

在服务器上检查服务：

```bash
curl -fsS http://127.0.0.1:8000/healthz
curl -fsS http://127.0.0.1:8000/v1/status | python3 -m json.tool
```

此时 `has_token` 和 `token_ok` 都应该是 `false`，因为还没授权账号。

再确认 8000 端口没有监听在公网网卡：

```bash
sudo ss -lntp | grep ':8000'
```

输出里应有 `127.0.0.1:8000`，**不应该出现 `0.0.0.0:8000` 或 `*:8000`**。

---

## 7. 通过 SSH 隧道授权账号

这一步在**你自己的电脑**上操作，不是在云服务器上。

### 7.1 建立隧道

打开一个新的本机终端，保持它不关闭：

```bash
ssh -N -L 18000:127.0.0.1:8000 ubuntu@服务器公网 IP
```

这条命令把本机 `127.0.0.1:18000` 转发到云服务器的 `127.0.0.1:8000`。它不会开放任何公网端口。

### 7.2 打开授权页面

在本机浏览器打开：

```text
http://127.0.0.1:18000/web/login
```

进入“账号与额度”，点击“使用 Trae 网页授权登录”。

如果提示没有本机授权助手：

1. 从页面下载 `web_login.py` 或对应的启动脚本；
2. 在**本机**运行它（需要本机有 Python 3）；
3. 助手会监听本机的 `127.0.0.1:8765`，接收 TRAE 的 OAuth 回调；
4. 回到授权页面重新点击“使用 Trae 网页授权登录”；
5. 在浏览器中登录你要使用的 TRAE CN 账号并完成授权。

授权助手负责接收本机回调并转发给云服务器；不需要在云服务器上安装 TRAE 桌面客户端，也不需要让本机 TRAE 桌面客户端一直运行。

### 7.3 确认授权结果

保持 SSH 隧道，在本机另一个终端执行：

```bash
curl -s http://127.0.0.1:18000/v1/status | python3 -m json.tool
```

确认其中出现：

```json
"has_token": true,
"token_ok": true
```

授权完成后，本机授权助手可以关闭。SSH 隧道可以关闭后用管理页面时再重开；它不影响云服务器上的 relay 继续运行。

> 如果只想用管理页面，建议始终用 SSH 隧道，不要为了“方便”把 `/web/login` 或 `/api/*` 放到公网反向代理里。

### 7.4 企业账号的登录与限制

本文的 `.env` 已将 `TRAE_AUTH_URL` 指向 `https://console.enterprise.trae.cn/authorization`。企业成员应从这里进入“企业版登录”，使用企业邮箱、企业 SSO 或企业绑定的豆包飞书账号，而不是个人账号页。

如果此前已经下载并运行了旧的 `web_login.py`：

1. 关闭旧的本机助手；
2. 刷新授权页面，重新下载并运行新助手（旧助手文件里保存的是旧授权地址）；
3. 再点击“使用 Trae 网页授权登录”。

如果登录后出现“TraeWork 已升级为全新的 TRAE”，请确认运行的是 v1.1.0 或更高版本并已重建容器；然后关闭旧本机助手，刷新页面重新下载助手后再试。

企业账号授权成功后，**不要打开“企业版入口”**。本指南使用的是“企业控制台网关 + 普通 IDE 路线”：`TRAE_CODE_BASE_URL` 设为 `https://console.enterprise.trae.cn`，`UPSTREAM_MODE=ide`，`TRAE_AUTO_ROUTE=0`，`TRAE_ENTERPRISE_ENABLED=0`。如果此前已经打开过“企业版入口”，请在同一页面关闭并保存。

**为什么不要用企业版入口：**项目 README 把企业 Raw 请求链路标为实验性，作者没有可联调的真实企业账号，未做端到端验证。该路线实测会返回 `2001 failed to get app config: record not found`。本指南使用的企业网关普通 IDE 路线，是在真实企业账号上测试通过的替代做法；它不属于项目 README 所承诺的企业 Raw 功能，项目升级后需重新验证。没有实测过的企业多账号池不在本指南承诺范围内。

---

## 8. 安装 Caddy 并开启 HTTPS 模型接口

### 8.1 先把域名解析准备好

确认 `api.example.com` 的 A 记录已经指向服务器公网 IP。如果你使用中国大陆服务器，先按云厂商要求完成备案。

### 8.2 安装 Caddy

在服务器上执行：

```bash
sudo apt update
sudo apt install -y caddy
caddy version
```

### 8.3 写 Caddyfile

备份原配置，然后编辑：

```bash
sudo cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.before-trae2api
sudo nano /etc/caddy/Caddyfile
```

把内容改成下面的形式，并把 `api.example.com` 换成你的域名：

```caddyfile
api.example.com {
    @allowed path /v1/chat/completions /v1/responses /v1/messages /v1/messages/count_tokens

    handle @allowed {
        reverse_proxy 127.0.0.1:8000
    }

    handle {
        respond "Not Found" 404
    }
}
```

保存退出（`nano`：`Ctrl+O`、回车保存，`Ctrl+X` 退出）。

**不要**把下面这些加入白名单：

- `/api/*`：包含账号、设置、额度等管理接口；
- `/web/login`、`/authorize`：授权与管理页面；
- `/v1/status`：会暴露服务状态等信息；
- `/v1/models`：项目自身对该路径免 API Key。如果确实需要，只在固定出口 IP 或 VPN 内提供，或者再套一层真正会鉴权的网关；
- `/`、`/docs`、`/openapi.json` 等其它路径。

### 8.4 校验并加载配置

```bash
sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
sudo systemctl enable caddy
sudo systemctl restart caddy
sudo systemctl status caddy --no-pager
```

如果证书申请失败，查看日志：

```bash
sudo journalctl -u caddy -n 100 --no-pager
```

确保安全组和本机防火墙允许 TCP 80、443 入站；Caddy 需要它们申请证书和提供 HTTPS。

### 8.5 从外网验证隔离是否正确

在另一台机器上执行（把域名换成你的）：

```bash
# 期望 404：管理接口在 Caddy 就被挡住，不应到达 relay
curl -s -o /dev/null -w '%{http_code}\n' https://api.example.com/api/accounts
curl -s -o /dev/null -w '%{http_code}\n' https://api.example.com/web/login

# 期望 401：模型接口被 Caddy 放行，但应用检查 API Key 后拒绝
curl -s -o /dev/null -w '%{http_code}\n' https://api.example.com/v1/chat/completions

# 期望 404：按本文配置不公开模型列表
curl -s -o /dev/null -w '%{http_code}\n' https://api.example.com/v1/models
```

如果 `/api/accounts` 或 `/web/login` 返回的不是 `404`，**立即停止公网放行**，重新检查 Caddyfile。

---

## 9. 验证模型接口并接入 Agent

### 9.1 获取当前账号可用的模型 ID

模型列表只通过 SSH 隧道或服务器本机查询，不对外开放：

```bash
curl -s http://127.0.0.1:18000/v1/models | python3 -m json.tool
```

（如果你已经关闭了隧道，就在服务器上执行 `curl -s http://127.0.0.1:8000/v1/models | python3 -m json.tool`。）

启用原生客户端模式后，`/v1/models` 返回的是**当前账号在 TRAE 3.4.33 客户端 `chat_v3` 分组里实际看到的模型**：测试账号实测为 28 个，顺序与客户端模型菜单一致，不再混入 Remote / TraeCode / TraeWork 的旧目录，也不再有大小写别名或合成的 `-max` 变体。

只看模型 ID：

```bash
curl -s http://127.0.0.1:8000/v1/models | python3 -c '
import json, sys
for item in json.load(sys.stdin).get("data", []):
    print(item.get("id"))
'
```

每个条目中的 `name` 是客户端显示名，`limit` / `capabilities` 是该模型的能力信息。**这里没有 `endpoint` / `endpoints` 字段**：在原生客户端模式下，后台和客户端只呈现同一个模型目录。当前账号的 28 个模型均已通过 `chat_v3` 的调用冒烟测试（包括 `DeepSeek-V4.1-Flash-1214`、`Doubao_1_6`、`qwen4-max` 等）。

### 9.2 用 curl 调一次 Chat Completions

在本机终端中，把 Key 和模型 ID 换成自己的（以下以已实测的 `glm-5.3` 为例）：

```bash
export RELAY_API_KEY='把上一步查到的 64 位密钥粘贴到这里'

curl -sS https://api.example.com/v1/chat/completions \
  -H "Authorization: Bearer $RELAY_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "glm-5.3",
    "messages": [{"role": "user", "content": "只回复 OK"}],
    "stream": false
  }'
```

如果有正常响应，就说明：

1. 云服务器已以该账号的名义调用 TRAE 云端；
2. 返回内容使用的是该账号的权益；
3. 额度会记入该账号对应的积分或企业共享额度。

### 9.3 检查企业额度与消费记录

企业版不再看个人积分页的 500 赠送积分。刷新额度并查看企业席位：

```bash
curl -s http://127.0.0.1:8000/api/credits \
  -H "Authorization: Bearer $RELAY_API_KEY" | python3 -m json.tool
```

接口返回的 `accounts[].account_credits` 中包含（具体额度与套餐以你的账号为准）：

- `billing_mode`、`unit`（企业席位额度以币种计费时为 `currency` / `CNY`）与 `total_limit`；
- `plan_name`（你的企业套餐名称）；
- `usage_available: false`、`used: null`、`remaining: null`（当前企业控制台没有为
  普通 API 调用回传用量明细，**null 不是 0**）；
- `seats` 只取当前绑定席位，不会把租户中其他管理员的用量算进来。

再查看消费记录：

```bash
curl -s http://127.0.0.1:8000/api/usage/records \
  -H "Authorization: Bearer $RELAY_API_KEY" | python3 -m json.tool | head -80
```

每条请求分别有 `input_tokens`、`cached_tokens`、`output_tokens`，以及
`credits_consumed` / `credits_source` / `credits_unit`。企业控制台当前对普通
API 调用不返回 `get_user_model_usage` 明细，`/api/ide/v1/tenant/session_costs`
也返回 `no_usage`，所以消费记录里未结算的请求显示「官方未回传」；这不会妨碍
输入、缓存命中、输出 token 的显示，也不代表请求免费。不要为了得到数字而把
`TRAE_STRICT_MODEL_MATCH` 改成其他值或伪造 0。

### 9.4 其它 Agent 的通用配置

```text
Base URL：https://api.example.com/v1
API Key： RELAY_API_KEYS 的值
Model：   YOUR_MODEL_ID
```

不同 Agent 的特殊情况：

- **OpenAI Chat Completions SDK**：Base URL 以 `/v1` 结尾，SDK 会自动请求 `/chat/completions`。
- **OpenAI Responses API / Codex**：使用同一个 Base URL，客户端协议选 `responses` / `wire_api = "responses"`。
- **Anthropic 客户端（如 Claude Code）**：`ANTHROPIC_BASE_URL` 通常设为 `https://api.example.com`，不要把 `/v1` 写进这个变量；API Key 放在 `ANTHROPIC_API_KEY` 或客户端的 Anthropic 凭证配置里。支持的 Anthropic 入口是 `/v1/messages` 和 `/v1/messages/count_tokens`。
- **带工具的 Agent**：调用方必须把 `tools` 发给接口，并在收到 `tool_calls` 后自己执行工具，再把 `role: "tool"` 的结果回传。relay 只做协议转发，不执行工具，也不接触调用方的文件系统。

因为本文的 Caddy 配置不开放 `/v1/models`，部分客户端可能会提示“无法列出模型”。这不影响使用固定模型 ID。若客户端必须调用 `/v1/models`，应让它通过 VPN 或固定出口 IP 访问，或者另建带鉴权的 API 网关，不要直接公开该路径。

---

## 10. 同一实例添加多个账号（可选）

单账号稳定后再考虑。所有账号都在同一个容器和同一个 `data/accounts.json` 中，由同一个调度器管理，不需要再启动第二个容器。

### 10.1 添加账号

1. 保持 SSH 隧道，打开 `http://127.0.0.1:18000/web/login`；
2. 进入“账号与额度”；
3. 在浏览器中退出当前 trae.cn 账号，或者改用无痕窗口 / 另一个浏览器配置文件登录第二个 TRAE 账号；
4. 点击网页授权并完成授权；
5. 新账号会出现在列表里。重复此步骤可以继续添加。

同一个 TRAE 账号重复授权只会更新原记录，不会增加新的账号记录。**本机授权助手通常可以一直开着，不必为每个账号重启 relay。**

### 10.2 确认模型请求开关

在“账号与额度”的账号列表中，确认每个账号的“模型请求”开关为开启状态，修改后点击“保存模型开关”。

### 10.3 启用多账号轮询

进入“轮询与设置” → “多账号轮询”：

1. 打开“启用轮询”；
2. 选择模式；
3. 点击“保存轮询设置”。

通常选择“顺序轮询”。如果各账号共享企业统一额度池，“额度优先”没有实际意义；项目说明中的“额度优先”是优先选择余额最高的账号（现在不再有本地并发槽位上限）。页面应显示 `当前账号数: N，轮询: 开`。

### 10.4 多账号的边界

- 本地不再限制每个账号的模型请求并发，但额度是否共享取决于套餐合同；
- 一个请求只落在一个账号上，不能把同一请求拆到多个账号；
- 同一段续接会话固定在原账号；出现模型输出后不会为了换账号而静默重放；
- 多账号不会让单个请求更快，主要提升可同时处理的请求数并隔离账号级故障；
- 并发已不受本地限制，但不要用多个 relay 副本把同一批账号当作“无限扩容”；上游仍可能按账号限流。

---

## 11. 日常运维

下面的命令都在服务器上执行：

```bash
cd /opt/trae2api/app
```

### 查看状态和日志

```bash
sudo docker compose -f docker-compose.enterprise.yml ps
sudo docker compose -f docker-compose.enterprise.yml logs -f --tail=100
```

按 `Ctrl+C` 只是停止显示日志，不会停止容器。

### 重启、停止

```bash
sudo docker compose -f docker-compose.enterprise.yml restart
sudo docker compose -f docker-compose.enterprise.yml down
```

`down` 不会删除 `./data` 和 `.env`。不要随意加 `-v`。

### 修改 `.env` 后生效

```bash
sudo nano .env
sudo docker compose -f docker-compose.enterprise.yml up -d --force-recreate
```

改配置后使用 `--force-recreate`，确保容器拿到最新环境变量。修改 `RELAY_API_KEYS` 后，所有 Agent 都要更新 Key。

### 备份

请备份 `.env`、`data/` 和 `docker-compose.enterprise.yml`。这些文件含账号凭据，备份文件必须当作密钥保管：

```bash
cd /opt/trae2api/app
sudo tar -czf "/root/trae2api-backup-$(date +%F-%H%M).tar.gz" \
  .env data docker-compose.enterprise.yml
sudo chmod 600 /root/trae2api-backup-*.tar.gz
```

把备份复制到其它安全位置后，建议加密保存。不要把备份发到聊天群或提交到 Git。

### 升级项目

先备份，再切换版本并重新构建：

```bash
cd /opt/trae2api/app
git fetch origin
# 把 NEW_COMMIT 替换成你要使用的提交号或发布标签
git checkout NEW_COMMIT
sudo docker compose -f docker-compose.enterprise.yml up -d --build
sudo docker compose -f docker-compose.enterprise.yml logs --tail=100
```

升级后先在管理页面确认 `token_ok` 为 `true`，再测试一次模型接口。不要使用自动跟随 `latest` 的 Watchtower。

### 授权失效时重新登录

准备 SSH 隧道，重新打开 `/web/login`，用相同的 TRAE 账号再授权一次即可。登录失效也可能由账号撤销授权、修改密码或风控导致；不要在日志里公开 token/refresh token。

---

## 12. 故障排查

| 现象 | 检查 | 处理 |
|---|---|---|
| `permission denied` 连接 Docker | 是否用普通用户直接执行了 Docker | 本指南统一用 `sudo docker compose ...` |
| 日志报 `could not save account store: Permission denied` | `data/` 的属主 | `sudo chown -R 999:999 data && sudo chmod 700 data` 后重启 |
| 日志报 `could not save .env snapshot` | `.env` 的属主/权限 | `sudo chown 999:999 .env && sudo chmod 600 .env` 后重启 |
| `token_ok: false`、`has_token: false` | 是否完成第 7 节授权 | 保持隧道并重新完成网页授权 |
| 授权助手显示未检测到 | 本机隧道、`.env` 的 `TRAE_PUBLIC_BASE_URL`、本机 8765 端口 | 确认隧道仍开着；地址必须是 `http://127.0.0.1:18000`；关闭占用 8765 的本地程序 |
| 公网接口 401 | Key 是否正确 | 重新读取 `.env` 的 `RELAY_API_KEYS`，请求头为 `Authorization: Bearer ...` |
| 公网 `/v1/models` 404 | 这是设计而非故障 | 通过 SSH 隧道查看模型；公网不应放行 `/v1/models` |
| 后台仍是 38 个模型 / 仍有 Remote、TraeCode、TraeWork 三列 | 是否设置 `TRAE_CLIENT_CATALOG_FUNCTION=chat_v3` 和 3.4.33 版本号，是否用 v1.1.0 源码/镜像重建 | 修改 `.env` 后执行 `up -d --build --force-recreate`，并强制刷新浏览器 |
| 积分仍显示 500 / 没有企业席位额度 | 是否使用 v1.1.0 源码/镜像，是否登录企业控制台 host | 查看 `/api/credits` 的 `billing_mode/unit/total_limit/plan_name`；重建并等待后台额度刷新 |
| 消费记录里「席位额度消耗」显示「官方未回传」 | 企业控制台没有为普通 API 调用返回 `chat_usage_details` / 单次结算金额 | 这是当前上游限制，不是 relay 故障；输入、缓存命中、输出仍正常显示。不要伪造 0 |
| 所有公网路径都 404 或 HTTPS 失败 | DNS、80/443、Caddy | 检查 A 记录、安全组、`journalctl -u caddy`；Cloudflare 先改用“仅 DNS” |
| 部署后日志出现 `429` / `4011` | 上游并发/限流 | 本地并发限制已移除；这属于上游限流，等待后重试，不要无限重放 |
| 请求返回 2001 / `failed to get app config: record not found` | 是否误开了“企业版入口” | 关闭“企业版入口”；使用本文的企业网关 + `UPSTREAM_MODE=ide` 路线 |
| 返回 `model is not available in the requested native scope` | 模型 ID 是否在客户端目录中，`TRAE_CLIENT_CATALOG_FUNCTION=chat_v3` 是否生效 | 直接使用 `/v1/models` 返回的模型 ID；检查版本号和 `TRAE_LITERAL_MAX_MODEL_IDS` 后重建容器 |
| `qwen4-max` / `qwen3.8-max` 报模型不存在 | 是否漏掉字面 `-max` 配置 | 设置 `TRAE_LITERAL_MAX_MODEL_IDS=qwen4-max,qwen3.8-max` 并重建 |
| `kimi-k3.1-pro` 返回 4001 | 是否被旧逻辑转到了 `solo_agent` / 旧绑定 | 确认使用 v1.1.0 的统一 `chat_v3` 路线；不要退回旧端点模式 |
| 请求返回 502 / 4028 | 模型与端点组合失败 | 换成 `/v1/models` 中其他模型；确认没有开启 Raw 企业模式 |
| 修改 `.env` 没生效 | 容器未重建 | 用 `up -d --force-recreate` |
| 构建或拉镜像超时 | 服务器访问镜像源不稳定 | 检查服务器出网/镜像配置；构建依赖需要访问 Docker Hub 与 PyPI |
| 登录后仍没有模型 | 模型权益、账号/套餐或上游端点 | 在管理页面确认账号有效，重新查看 `/v1/models`；不同账号的模型集合可能不同 |

---

## 13. 安全清单

上线前逐条核对：

- [ ] 云安全组没有开放 8000；8000 只监听 `127.0.0.1`。
- [ ] Caddy 只放行第 8 节的四个路径；外部访问 `/api/accounts`、`/web/login`、`/v1/status`、`/v1/models` 都得到 404。
- [ ] 使用 HTTPS，不用明文 HTTP 发送 API Key 或提示词。
- [ ] `.env` 权限为 600；`data/` 权限为 700；备份文件加密并限制访问。
- [ ] 没有把 API Key、TRAE Token、账号文件、请求日志放进公开仓库。
- [ ] 如可能，443 仅允许 Agent 的固定出口 IP 或内部 VPN。
- [ ] 只运行一个 relay 容器；没有 `--scale` 或重复的容器。
- [ ] 没有启用旧签到/自动签到后端、设备 ID 轮换、批量注册或绕过限流的功能。
- [ ] 只添加你有权使用的账号；没有把他人个人订阅或未获许可的企业账号放进池中。
- [ ] 了解提示词、工具参数、代码片段会发送到 TRAE 云端，已做必要的 DLP 和脱敏。
- [ ] 知道这是非官方通道，上游可能限流、改变接口或停止服务；重要业务需准备官方 API 作为替代。

如果 API Key 泄露：

1. 立即修改 `.env` 的 `RELAY_API_KEYS` 为一个新随机值；
2. `sudo docker compose -f docker-compose.enterprise.yml up -d --force-recreate`；
3. 更新所有合法 Agent 的 Key；
4. 检查消费记录和账号登录状态。

---

## 14. 不使用时的清理

先备份需要保留的配置和用量数据，然后：

```bash
cd /opt/trae2api/app
sudo docker compose -f docker-compose.enterprise.yml down
```

这会停止并删除容器和网络，但不会删除项目目录里的 `.env` 和 `data/`。确认不再需要后，再删除整个 `/opt/trae2api` 目录，并在 TRAE 账号安全设置中撤销不再需要的授权。

---

## 附：Compose 的默认安全边界

仓库根目录的 `docker-compose.yml` 与 `docker-compose.enterprise.yml` 都只发布
`127.0.0.1:${RELAY_PORT:-8000}:${PORT:-8000}`，不依赖外部 Docker 网络。
如需接入同一台机器上的 new-api，可以把 new-api 容器加入 relay 所在网络，或通过
宿主机回环地址访问。

这仍是默认的本机/SSH 隧道部署方式；只有在前方配置了 HTTPS 与路径白名单反向代理
（如本文第 8 节）时，才适合把模型接口提供给其它机器。不要把容器内的 `HOST`
改成公网监听后直接暴露 8000。

## 附：本文的验证范围

- 已在 macOS + OrbStack Docker 中实际构建并启动同一提交，`/healthz` 正常，容器为 `healthy`，监听地址为 `127.0.0.1:8000`；
- Caddyfile 已经用 Caddy 2 校验，并实际验证：四个模型路径无 Key 时返回 401，`/api/accounts`、`/web/login`、`/v1/status`、`/v1/models` 返回 404；
- 已使用真实企业账号验证：企业控制台授权成功，`has_token` / `token_ok` 为 `true`；`TRAE_CODE_BASE_URL=https://console.enterprise.trae.cn`、`UPSTREAM_MODE=ide`、关闭自动路由和“企业版入口”后，`glm-5.3` 的普通 Chat Completions、流式输出和工具探针均成功；开启“企业版入口”的 Raw 路线则复现 `2001 failed to get app config: record not found`；
- 已对照本机 TRAE CN 3.4.33 的客户端模型缓存核对：`/v1/models` 返回的 28 个 ID、顺序与客户端 `chat_v3` 菜单完全一致，无旧端点字段、大小写重复或合成变体；无头浏览器渲染的后台模型列表为单列 28 项；28 个模型逐一通过 `chat_v3` 文本调用冒烟测试；
- 企业额度：`/api/credits` 与 `/api/overview` 返回企业席位额度与套餐名称；旧个人 500 赠送积分不再显示为可用额度。单次消耗在控制台未回传时显示「官方未回传」而不是 0；
- 控制台无任何签到、自动签到或签到按钮；`/api/credits`、消费记录四列（输入 / 缓存命中 / 输出 / 席位额度消耗）以及企业用户显示名在无头浏览器中验证通过；
- 全量离线回归测试：1392 passed、6 skipped、984 subtests passed（跳过项为 Windows 启动器相关测试）；
- 未在真实 Linux 云服务器上执行 apt 安装步骤；但已在本机用真实企业账号完成授权，并验证上述模型调用。Linux 安装命令使用 Ubuntu 24.04 与 Docker 官方仓库的标准步骤；如果云厂商系统不是 Ubuntu 24.04，请按对应系统调整软件源。
