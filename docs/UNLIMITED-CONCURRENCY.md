# 并发限制移除（2026-12-22）

从这一天起，模型请求**不再有本地并发槽位/并发上限**：

- 删除 `.env` 的 `TRAE_MODEL_REQUEST_PARALLEL_LIMIT`（以及旧别名 `TRAE_WEB_PARALLEL_LIMIT`）。
- 账号记录里的 `model_parallel_limit`、`solo_agent_parallel_limit`、
  `provider_specific.soloAgentParallelLimit` 即使仍存在也被忽略。
- `auth.account_parallel_limit()` 返回 `None`（无限）；`reserve_model_account()`、
  `try_reserve_account_slot()`、`next_polling_account()` 不再按容量过滤/拒绝请求；
  `trae_client` 不再读取环境变量里的并发上限。
- `GET /api/accounts` 的 `capacity` 变为
  `{"limit": null, "unlimited": true, "inflight": N, "available": null}`；
  `model_parallel_limit` / `solo_agent_parallel_limit` 返回 `null`。
  `inflight` 仍保留为在途诊断计数，不做准入判断。

**上游仍可能按账号限流。** 如果上游返回 429 / 4011 / 3004 等错误，这不再来自本地并发门，
应等待后重试或换模型，不要无限重放。

## 验证

- 全量单元测试：1390 passed、6 skipped、990 subtests passed。
- 并发 150（DeepSeek-V4.1-Flash-1214 与 kimi-k3.1-pro 各 150 条，同时放行）：
  300/300 成功、0 个 429、0 超时；服务端 `capacity.inflight` 采样峰值 150，
  所有采样 `limit` 均为 `null`。

## kimi-k3.1-pro 单账号的推荐并发（2026-12-22 实测）

以 28 条并发 1 样本为基线（平均 TTFT 3702 ms，平均总时延 5073 ms），按
“平均 TTFT 和平均总时延均不超过基线 +20%，且无失败/429/超时”的判据：

| 并发 | 平均 TTFT 变化 | 平均总时延变化 | 结论 |
| ---: | ---: | ---: | --- |
| 16 | +6.9% | +6.2% | 保守可用 |
| 20 | +9.5% | +10.3% | **推荐单账号并发** |
| 22 | +10.3% | +10.3% | 通过 |
| 23 | +14.7% | +15.3% | 通过（边界） |
| 24 | +27.9% | +26.0% | 不通过 |
| 64 | +155.6% | +114.0% | 吞吐最高（4.44 req/s），延迟已明显恶化 |
| 100 | +310.8% | +231.6% | 不通过（吞吐 3.05 req/s，低于 64） |

因此：**Kimi 单账号建议设 20 并发**（16 更保守）；23 是已测最大通过点，24 起不通过。
若只追求最大吞吐，64 并发的 4.44 req/s 最高，但延迟代价很大；以上流量都未触发本地限制。

## TTFT / TPOT 口径

- TTFT：从客户端发出请求（发送前）到收到第一条非空可见正文 `delta` 的时间，包含连接与排队时间；
  推理增量的 `reasoning_content` 不再当作首 token。非流式请求没有逐 token 观测，`ttft_ms` 记总时延，
  `ttft_basis=non_stream_total_latency`。
- TPOT：标准公式 `(结束时间 - TTFT) / (首 token 之后的输出 token 数)`。
  旧测试客户端的 `tpot_ms = (elapsed_ms - ttft_ms) / (completion_tokens - 1)` 中，
  `completion_tokens` **包含**未流入可见正文的 `reasoning_tokens`，会低估可见 token TPOT。
  新测试记录同时写入 `visible_output_tokens = completion_tokens - reasoning_tokens` 和
  `tpot_visible_ms = (elapsed_ms - ttft_ms) / (visible_output_tokens - 1)`；
  旧 `tpot_ms` 保留仅作历史对比。

DeepSeek-V4.1-Flash-1214 的例子：并发 1 时旧口径 2.19 ms 对应可见 token 口径 **2.84 ms**；
并发 64 时为 3.02 ms，并发 100 时为 5.28 ms。原先“DeepSeek TPOT 不到 3 ms”的说法来自旧口径，
在低并发修正后仍小于 3 ms，但 64 及以上已超过。
