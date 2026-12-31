# 四组离线实验结果

运行时间 2026-12-31T18:00:11+00:00 · Windows · Python 3.12.7 · LangGraph 1.0.10 · ReplayModel

每组 5 个合成场景，每个重复 10 次，共 200 次正式执行。每组预热一次，每次使用全新的回放模型和状态。

## 行为统计

按每个案例的首轮计数。通过要求所有轮次断言成立、结果稳定，且 A/B 除引擎名外逐字段一致。符合预期地暂停也算通过。工具执行包含返回空观察的请求，拒绝单列。

| 组 | 引擎 / 模式 | 通过 | 完成 | 阻塞 | 回放决策 | 工具执行 | 拒绝 | 重规划 | 移交 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | native / workflow | 5/5 | 3 | 2 | 26 | 6 | 2 | 3 | 0 |
| B | langgraph / workflow | 5/5 | 3 | 2 | 26 | 6 | 2 | 3 | 0 |
| C | langgraph / agent | 5/5 | 3 | 2 | 13 | 6 | 2 | 3 | 0 |
| D | langgraph / auto | 5/5 | 3 | 2 | 24 | 6 | 2 | 1 | 3 |

## 本机单次耗时（毫秒）

统计所有正式轮次，计时含状态初始化、图构建与执行，不含断言和写文件。P50 取中位数，P95 取升序第 ⌈0.95 × 样本数⌉ 项。

| 组 | 平均 | P50 | P95 |
|---|---:|---:|---:|
| A | 0.123 | 0.131 | 0.161 |
| B | 9.038 | 8.543 | 9.862 |
| C | 6.880 | 7.043 | 7.548 |
| D | 14.538 | 14.841 | 16.370 |

## 逐案核对

| 案例 | 组 | 入口 → 结束 | 业务终态 | 停止原因或分流 | 拒绝码 | 重规划 / 移交 | 验收 |
|---|---|---|---|---|---|---|---|
| data-suspect | A | workflow → workflow | COMPLETED | DATA_SUSPECTED | — | 0 / 0 | PASS |
| data-suspect | B | workflow → workflow | COMPLETED | DATA_SUSPECTED | — | 0 / 0 | PASS |
| data-suspect | C | agent → agent | COMPLETED | DATA_SUSPECTED | — | 0 / 0 | PASS |
| data-suspect | D | auto → auto | COMPLETED | DATA_SUSPECTED | — | 0 / 0 | PASS |
| evidence-insufficient | A | workflow → workflow | BLOCKED | NEEDS_HUMAN | — | 1 / 0 | PASS |
| evidence-insufficient | B | workflow → workflow | BLOCKED | NEEDS_HUMAN | — | 1 / 0 | PASS |
| evidence-insufficient | C | agent → agent | BLOCKED | NEEDS_HUMAN | — | 1 / 0 | PASS |
| evidence-insufficient | D | auto → agent | BLOCKED | NEEDS_HUMAN | — | 1 / 1 | PASS |
| stale-attempt | A | workflow → workflow | COMPLETED | DATA_SUSPECTED | STALE_ATTEMPT | 1 / 0 | PASS |
| stale-attempt | B | workflow → workflow | COMPLETED | DATA_SUSPECTED | STALE_ATTEMPT | 1 / 0 | PASS |
| stale-attempt | C | agent → agent | COMPLETED | DATA_SUSPECTED | STALE_ATTEMPT | 1 / 0 | PASS |
| stale-attempt | D | auto → agent | COMPLETED | DATA_SUSPECTED | STALE_ATTEMPT | 0 / 1 | PASS |
| duplicate-trigger | A | workflow → workflow | COMPLETED | DATA_SUSPECTED | DUPLICATE_CALL | 1 / 0 | PASS |
| duplicate-trigger | B | workflow → workflow | COMPLETED | DATA_SUSPECTED | DUPLICATE_CALL | 1 / 0 | PASS |
| duplicate-trigger | C | agent → agent | COMPLETED | DATA_SUSPECTED | DUPLICATE_CALL | 1 / 0 | PASS |
| duplicate-trigger | D | auto → agent | COMPLETED | DATA_SUSPECTED | DUPLICATE_CALL | 0 / 1 | PASS |
| model-timeout | A | workflow → workflow | BLOCKED | MODEL_TIMEOUT | — | 0 / 0 | PASS |
| model-timeout | B | workflow → workflow | BLOCKED | MODEL_TIMEOUT | — | 0 / 0 | PASS |
| model-timeout | C | agent → agent | BLOCKED | MODEL_TIMEOUT | — | 0 / 0 | PASS |
| model-timeout | D | auto → auto | BLOCKED | MODEL_TIMEOUT | — | 0 / 0 | PASS |

## 复核依据

[原始结果与轨迹](results.json) 保留每格首轮状态、全部耗时和所有失败原因。未测真实模型准确率、Token、API 费用、网络耗时或跨进程恢复。

实验源文件摘要 SHA-256 `811c2c3c2d83aa88a0133c910c9b52a47c0c660ec3f28794f601f2b121e4c33a`
