# LangGraph 分流对照实验（B2 实验分支）

**分支**：`exp/langgraph-router`　**状态**：离线原型，未接入真实模型，未进入主线。
对应 `AI-Agent岗位匹配与项目补强计划.md` 的 B2「用同一组案例做一次框架与自研实现的对照」。

主线 `SKILL.md`、`步骤/`、`tools/run_state.py` 一律不修改。本分支只增加 `exp/langgraph_router/`，
用一组合成案例同时驱动三个执行入口，验证「约束外壳 + 模型自主路由」是否比纯固定步骤更好讲、更好验收。

## 三点升级怎么落到代码

| 升级点 | 落地位置 | 具体做法 |
|---|---|---|
| 分流从文档约定变成条件边 | `graphs.py` `add_conditional_edges` | `CODE_SUSPECTED / DATA_SUSPECTED / UNCLEAR`、数据跳步、重新分流、暂停、移交全部是显式图边，不再靠 SKILL.md 文字约定 |
| 步内工具选择交给模型 | `contract.py` + `executor.py` + `model.py` | 唯一能力面是 7 个只读工具的**白名单**；节点只收窄「允许哪些工具」，模型选工具名和参数，程序校验后执行并回传观察 |
| 失败重规划 | `replan_node` + `route_after_replan` | 拒绝、空观察、超时都会换新 `attempt`，旧尝试结果失效；重规划次数与调用预算有上限，耗尽转待复核 |

**自主选择入口**：`auto` 模式以固定图起步，在 `UNCLEAR` 分流点或首次失败点由条件边自主决定
「继续 workflow」还是「移交 agent 自主路由」，移交后 `mode=agent`，只暴露整套工具白名单，没有步骤节点。
三个入口分别是 `workflow`（当前形态的代码化）、`agent`（无步骤、只有工具）、`auto`（自主选择）。

## 一套权威状态

`tools/run_state.py` 仍是唯一业务进度写入方：`complete_step` 决定推进、跳步、暂停、完成，
`diagnosis_fields` 负责分流校验，`require` 负责参数与证据检查。本实验通过
`contract.rs` / `authority.py` 直接复用这些函数，**没有第二套进度规则**。
LangGraph 的 `RouterState` 只保存执行上下文（轨迹、观察、预算、尝试号、当前节点），
`pause` 是执行上下文的终止标记，不写 `currentStep` / `skippedSteps`。

模型返回的结构化判断只作为一致性校验输入：校验失败的判断会被拒绝，
模型无权把报告标记为人工已确认，也无权直接写 `run.md`。

## 运行

```bash
python -m venv .venv-exp
.venv-exp/Scripts/python.exe -m pip install -r exp/langgraph_router/requirements.txt

# 一组共用输入、三个执行入口、同样的行为断言
.venv-exp/Scripts/python.exe exp/langgraph_router/runner.py --all

# 看单次完整轨迹
.venv-exp/Scripts/python.exe exp/langgraph_router/runner.py --case evidence-insufficient --mode auto --trace

# 离线回归
.venv-exp/Scripts/python.exe -m unittest discover -s exp/langgraph_router/tests -v
```

本机已装好该依赖的环境：`D:/ideaProject/ai-agent-learning/.venv-langgraph-exp`（仓库外，不入库）。

**实测**：15 组执行（5 案例 × 3 入口）0 条断言失败；7 个 unittest 全过。

## 文件

| 文件 | 作用 |
|---|---|
| `contract.py` | 工具白名单、动作/判断校验，复用主线 `run_state.py` |
| `fixtures.py` | B2 的 5 组共用输入：数据跳报告、证据不足、旧尝试晚到、重复触发、模型超时 |
| `authority.py` | 权威状态桥接：`new_attempt` / `advance` / `transition` / `pause` / `trace` |
| `model.py` | 离线可复放策略模型 + 在线模型占位 |
| `executor.py` | 校验 → 执行只读工具 → 登记观察 → 写入轨迹 |
| `graphs.py` | 三张 LangGraph 图与全部条件边 |
| `runner.py` | 执行入口、共用行为断言、结果摘要与 CLI |
| `tests/test_router_experiment.py` | 离线回归 |
| `决策记录.md` | 一页对照结论 |

## 边界

- 全部为虚构合成数据，不接公司内网、不接真实日志/代码库、不写 `运行产物/`。
- 默认 `ReplayModel` 离线回放；`--online` 只是占位，未配置真实模型会明确报错。
- 不自动改码、不部署、不自动发布；工具全部只读，白名单外动作一律拒绝。
- 轨迹不保存模型隐藏推理，只保存工具、去敏参数、观察、拒绝码、成本与恢复依据。
