# 参与贡献

感谢你愿意改进 Trae2api-cn。这是一个非官方的学习研究项目，提交前请先阅读
[README](README.md) 和 [SECURITY.md](SECURITY.md) 中的安全说明。

## 可以贡献什么

- 修复 OpenAI Chat Completions、Responses、Anthropic Messages 协议的兼容问题；
- 修复登录、账号轮询、并发槽位、流式工具调用和用量统计问题；
- 改进文档、安装部署体验，或为已有问题补充离线回归测试；
- 适配新的 TRAE CN 客户端版本（请附上客户端版本、`buildId` 和脱敏后的复现步骤）。

请先搜索已有 issue，避免重复。一次 PR 只做一件事，便于审查和回滚。

## 开发环境

需要 Python 3.11 或更高版本。

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

单独运行某个测试文件：

```bash
python -m pytest tests/test_main_smoke.py -q
```

默认测试必须是离线、可重复的：不要访问真实 TRAE 服务，也不要依赖开发者本机的
`.env`。`tests/conftest.py` 会在临时目录中隔离账号状态和消费记录。

## 提交前的检查清单

- [ ] `python -m pytest -q` 通过（Windows 启动器相关用例在非 Windows 上会按设计跳过）。
- [ ] 没有提交 `.env`、`data/`、Token、账号 ID、真实日志或截图中的凭据。
- [ ] 新增的环境变量已写入 `.env.example`，必要项在 README 或对应文档中有说明。
- [ ] 新增接口、协议字段或行为变化已补充测试和文档。
- [ ] 依赖变化已同步到 `requirements.txt` 或 `requirements-dev.txt`。
- [ ] 文档、示例中的地址和密钥仍是占位符。

## 代码与文档约定

- 运行时只依赖 `requirements.txt`；测试依赖放在 `requirements-dev.txt`。
- 不要删除或弱化已有回归测试来让新代码通过；行为变化应更新测试并说明原因。
- 错误响应保持现有的 OpenAI 兼容格式（`error.type` / `error.message`）。
- 项目默认不记录完整提示词、凭据或 Authorization 头；排查问题时请继续遵守这一点。
- 提交信息建议使用 `fix:`、`feat:`、`docs:`、`chore:` 等前缀，说明改了什么和为什么。
- 版本发布说明放在 `docs/release-vX.Y.Z.md`，并在 `CHANGELOG.md` 中补充摘要。

## 报告问题

请使用仓库的 issue 模板，并提供：

1. 版本 / 提交号（`git rev-parse --short HEAD` 或镜像 tag）；
2. 运行方式（Docker 或源码、操作系统、Python / Docker 版本）；
3. 最小复现步骤、期望结果与实际结果；
4. 脱敏后的日志或错误信息（**不要粘贴 Token、API Key、账号信息或完整私有对话**）。

安全问题请不要公开提交 issue，按 [SECURITY.md](SECURITY.md) 的方式私下报告。
