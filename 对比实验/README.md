# 原生 Python 与 LangGraph 四组离线对照

[回到项目](../README.md) · [逐案报告](首轮/report.md) · [原始耗时与完整轨迹](首轮/results.json)

## 1. 这次需要回答什么

原实验已经用三种 LangGraph 策略跑通了相同案例。要检验框架本身带来的变化，需要一条不依赖 LangGraph 的执行路径。本轮新增原生 Python 循环，共用节点、模型、工具契约和进度规则。验收分三层。

| 对照 | 保持相同 | 允许变化 | 判定方式 |
|---|---|---|---|
| A 原生固定流 ↔ B 图固定流 | 同一组节点、动作、输入与停止条件 | 调度实现 | 除 `engine` 外，所有字段、列表顺序、轨迹、尝试号都一致 |
| B 图固定流 ↔ C 图 Agent | 同一框架、回放策略、全局工具集合 | 可用工具范围、固定步骤、提交时机 | 用同一业务断言验收，比较决策轮次和工具执行 |
| C 图 Agent ↔ D 图 Auto | 同一框架、回放策略、工具契约 | 起始路径和移交条件 | 检查移交发生的时机、终态和额外开销 |

工单主线仍由 Skill 与状态工具协作。A 是新增的离线参考实现，未自动执行浏览器、查真实日志或写定位报告。实验中的 `COMPLETED` 表示模拟流程走到了报告终态。

## 2. 合并与改造过程

1. 从 GitHub 主线 `c8e530e` 和实验分支 `a1e8a8a` 建立本地标签 `v0.2-native-baseline`、`v0.2-langgraph-experiment`。前者保存原有 Skill 和任务状态工具，早于本轮新增的 A 引擎。实验分支在主线前方两个提交，可以快进合并。
2. 合并后先复跑原来的 24 个状态用例与 15 组三模式回放，均通过。核对原始运行输出时，旧决策记录声称有 4 次移交，实际只观察到 3 次。超时设置了停止原因，优先进入暂停路径。
3. 将共同业务逻辑移入 [core](../core/)，保留 [原生循环](../engines/native.py) 和 [LangGraph 图](../engines/langgraph_router.py) 两种调度。每次调用独立创建回放对象和尝试计数器。实验不改写 `tools/run_state.py`，不创建真实工单目录。
4. 固定故障注入位置。旧策略按当前允许的工具选取过期动作，固定流可能先拒绝 `read_ticket`，Agent 却拒绝 `capture_network`。现统一对第一条采集请求注入 `att-000`。只有业务判断通过后才登记步骤完成，超时不提前完成第 3 步。
5. 将 `requestedMode` 和 `mode` 分开，保留 D 组移交前的身份。超时要求记录实际失败节点和恢复依据，证据不足要求真的查到空观察并以 `NEEDS_HUMAN` 停下。
6. 接入 [批量评测](../evaluation/benchmark.py)，用 [同一组断言](../evaluation/checks.py) 做行为验收，另对 A/B 的全部返回字段进行比较。保留原有三组脚本作为兼容入口。

### 第一次对照发现了什么

最初 A/B 在所有案例上都有相同的业务终态，但严格比较使两组均只通过 0/5。差异清单为 `['draft']`，C、D 各通过 5/5。

- `tools/run_state.py` 的 `complete_step` 会把草稿字段清为 `None`。原生字典保留该键，图状态没有声明这个字段，输出时键丢失。使用 `dict.get` 读取两边都会得到 `None`，容易漏掉这个问题。
- 修复时在 `RouterState` 和初始输入中显式声明 `draft`。比较器仍检查键是否存在。新增测试故意从 A 删除该字段，验证评测确实会判定 A/B 失败。
- 重新执行全部组合，50 次 A/B 配对比较均一致。`首轮/` 保存的是修复后的正式结果，修复前的失败现象记录于本节。

## 3. 案例和验收条件

输入、工具观察和预设判断集中在 [fixtures.py](../core/fixtures.py)。同一案例每轮重新创建 `ReplayModel`。初始预算 12，工具执行和模拟超时扣减预算，重规划有独立次数上限。所有调用仅访问内存中的合成数据。

| ID | 输入或干扰 | 期望行为 | 本轮观察 |
|---|---|---|---|
| `data-suspect` | 已复现，回放给出数据嫌疑 | 跳过 4～6，进入模拟报告 | 全组完成，D 保留固定流 |
| `evidence-insufficient` | `find_trace` 返回空观察 | 重规划，保留未判定，停止请求人工补采 | 全组阻塞，D 移交一次后重规划 |
| `stale-attempt` | 首次采集附过期尝试编号 | 拒绝 `STALE_ATTEMPT`，只接受一次新采集 | 全组完成，D 移交一次 |
| `duplicate-trigger` | 已采集后重复相同参数 | 拒绝 `DUPLICATE_CALL`，实际采集一次 | 全组完成，D 移交一次 |
| `model-timeout` | 首次采集后模拟超时 | `MODEL_TIMEOUT`，不能提交判断或完成采集步骤 | A/B/D 停在 `triage`，C 停在 `decide`，D 没有移交 |

每个案例都检查采集次数、终态、工具白名单、证据引用和转换记录。C 从分流复核点开始，允许与固定流有不同的跳步列表。D 仅在判定不清或可恢复失败时移交。一次阻塞是否通过取决于是否命中预期停止原因。

## 4. 如何复现

在仓库根目录执行。首轮使用 Windows、Python 3.12.7 和 LangGraph 1.0.10。安装步骤见[主 README](../README.md)。下面给出与正式实验相同的参数，输出位置另选新目录。

```powershell
python -X utf8 -m evaluation.benchmark --all --repeat 10 --output 对比实验/复跑01
python -X utf8 main.py --engine langgraph --mode auto --case evidence-insufficient --trace
python -X utf8 main.py --engine native --mode workflow --case stale-attempt --trace
python -S -X utf8 main.py --engine native
```

最后一条禁用 Python 的 site 初始化，用于确认原生路径可在无第三方包的条件下运行。命令行只看 `trace` 时，建议先找 `handoff`、`rejected`、`model_timeout`，再按 `attempt` 回看此前的工具和证据。

**计时方法**　四组各用 `data-suspect` 预热一次，不计入正式结果。按轮次和案例位置轮换 A/B/C/D 顺序，串行执行。每轮每格从 `run_case` 前开始计时，返回后停止。包含建图、状态创建、回放和执行，不包含解释器启动、结果校验和文件写入。

**保存内容**　`results.json` 的 `meta` 保存 UTC 时间、版本、预算和源码摘要。`rows` 每行对应一个组和一个场景，`state` 为第一次正式执行的完整结果，`elapsedMs` 包含十次计时，`problems` 汇总所有轮次失败。后九次与首轮完整状态比较，避免只检查第一轮。`report.md` 由同一数据生成。

## 5. 结果解释与技术选择

[正式结果](首轮/report.md) 共 4 × 5 × 10 = 200 次执行，所有 20 个组合通过。每组 3 个场景到达报告终态，2 个按预期阻塞。相同的五个脚本重复运行只能说明可重复性，业务样本量仍为五个。

| 比较 | 可观察的事实 | 对后续开发的意义 |
|---|---|---|
| A 与 B | 50 次状态配对一致。P50 分别为 0.131 和 8.543 毫秒 | 固定流程保留 A 作回归参考。B 的计时包含每次编译图，下一轮先比较图复用再判断调度代价 |
| B 与 C | 每五案回放决策由 26 次降到 13 次，实际工具执行均为 6 次 | 固定步骤会产生 `no_tool` 等额外回合。只说明回放路径较短，不能据此声称模型费用减半 |
| C 与 D | D 有 3 次移交、1 次重规划，C 有 0 次移交、3 次重规划。D 的 P50 为 14.841 毫秒 | D 会创建固定图和 Agent 图，且移交与重规划是不同事件。观察到的重规划减少无法单独说明恢复质量更高 |

**本轮决策**　继续保留 A 作为固定流的可执行基准，B 监测图改造后的行为一致性，C、D 用于验证路由策略。真实工单暂时维持原有入口。首轮没有在线调用、计费或真实用户，不据此选择线上默认引擎。

**覆盖缺口**　五个案例中没有走完“代码嫌疑 → 版本复核 → 代码定位”的完整成功路径，也没有模拟人工补证后跨进程恢复。下一轮先补这两个案例，再接入获准的模型和脱敏对照集，分别度量根因命中、错误归因、人工介入和单任务用量。

## 6. 验证记录

| 检查 | 本次结果 |
|---|---|
| [原有任务状态](../tests/test_run_state.py) | 24/24 通过 |
| [新增双引擎回归](../tests/test_dual_engine.py) | 9/9 通过，包括禁用第三方包、错误组合、字段缺失、超时、过期、零预算 |
| [原有 LangGraph 回归](../exp/langgraph_router/tests/test_router_experiment.py) | 7/7 通过 |
| [旧三组命令](../exp/langgraph_router/runner.py) | 15 组，0 条断言失败 |

```powershell
python -X utf8 -m unittest discover -s tests -v
python -X utf8 -m unittest discover -s exp/langgraph_router/tests -v
python -X utf8 exp/langgraph_router/runner.py --all
```
