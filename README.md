# 智能缺陷定位与自动修复 Agent

> **当前分支：`exp/langgraph-router`（LangGraph 分流对照实验分支）。**
> 下方「目录分类 / 怎么跑一张单」是**主线 main** 的用法，仅作背景保留；
> 本分支的架构、流程图与「主线工作流 vs 实验分支」的区分办法见文末
> **实验分支说明** 章节。实验代码在 `exp/langgraph_router/`。

阶段 1：**仅定位报告**（不自动改码、不自动 Jenkins）。

## 目录分类

| 目录/文件 | 用途 |
|-----------|------|
| [项目计划](项目计划/README.md) | V0.1 至 V3.0 版本路线图与 [V0.2 执行清单](项目计划/V0.2-智能缺陷定位闭环.md) |
| [项目介绍/任务状态管理.md](项目介绍/任务状态管理.md) | 设计背景、架构、跨会话恢复、重试与证据校验 |
| [任务状态管理与 Memory 九问九答](项目介绍/任务状态管理与Memory九问九答.md) | 状态机实现、JSON 选型、可靠性、长期记忆与任务并行设计 |
| `SKILL.md` | Cursor Agent 入口（点名 BugFix / 缺陷定位时用） |
| `步骤/` | **公用流程** 1→7，每次工单都按这个执行 |
| `输入/` | 工单模板 + 待跑工单 JSON |
| `运行产物/` | **单次**排查结果（`YYYY-MM-DD` 日期目录 → ticket → runId；旧版样本保留原处） |
| `prompts/` | 提示词 |
| `config/` | 敏感配置说明、示例和加密文件；明文与密钥不入库 |
| `设计文档/` | 方案说明、长文、流程图（背景材料，不是执行步骤） |

## 怎么跑一张单

1. 将模板填好后保存为 `输入/tickets/<ticket>.json`。编号须与文件名一致。工单中只放测试身份别名，勿写口令。本机先执行 `python tools/secrets_config.py decrypt`，再用 `config/local.secrets.json` 解析别名。
2. 对话触发，例如：

```text
按 BugFix Agent / SKILL.md，跑 输入/tickets/<ticket>.json
```

3. 新任务使用 Python 3.9+ 标准库工具创建 `运行产物/<YYYY-MM-DD>/<ticket>/<runId>/run.md`（日期取 runId 前缀的 UTC 日期）。保存返回的 `run` 编号（形如 `日期/工单编号/运行编号`）。
4. 换会话时说「按 BugFix Agent 继续 <日期>/<ticket>/<runId>，先看 status」。也兼容旧的 `<ticket>/<runId>` 定位。详见[任务状态管理](步骤/任务状态管理.md)。

## 公用 vs 单次

- **不要**把某次样本细节写进 `步骤/`  
- 样本/运行结果只放 `运行产物/`：新运行按 `运行产物/<YYYY-MM-DD>/<ticket>/<runId>/`，旧版 `运行产物/<ticket>/<runId>/` 原样保留、可继续读取

## 当前样本

`运行产物/2026-12-29/SAMPLE-002183-convert/` 为旧版人工记录，已按日期归档（并非 12-29 当天生成）。保留原件，不自动认定步骤已完成。新运行按状态管理说明重新登记。

---

## 实验分支说明（exp/langgraph-router）

**定位**：对应 `AI-Agent岗位匹配与项目补强计划.md` 的 B2「用同一组案例做一次框架与自研实现的对照」。
只增加 `exp/langgraph_router/`，**不修改** `SKILL.md`、`步骤/`、`tools/run_state.py`、`prompts/`；
主线 main 保持原样。当前状态：离线原型，合成数据，未接真实模型与内网，未进入主线。

### 1. 架构分层

```mermaid
flowchart TB
  subgraph ENTRY["入口层：三种执行入口"]
    W["workflow 固定图 1→7"]
    G["agent 自主路由 无步骤"]
    A["auto 自主选择 移交"]
  end
  subgraph DECIDE["决策与校验层"]
    M["ModelAdapter 离线回放 / 在线占位"]
    C["contract.py 工具白名单与动作校验"]
    X["executor.py 校验→执行→观察→轨迹"]
  end
  subgraph TOOLS["能力层：唯一能力面"]
    T["7 个只读工具：工单/复现/日志/契约/版本/代码定位"]
  end
  subgraph AUTH["权威状态：复用主线"]
    RS["tools/run_state.py complete_step / diagnosis_fields / require"]
  end
  subgraph CTX["执行上下文：LangGraph"]
    ST["RouterState 轨迹/观察/预算/尝试号/当前节点"]
  end
  W --> M
  G --> M
  A --> M
  M --> C --> X --> T
  X --> ST
  C --> RS
  X -->|结构化判断| RS
  RS -->|条件边只读转换结果| W
  RS -->|条件边只读转换结果| G
```

三条硬规则：**工具是唯一能力面**（节点只收窄允许集合，模型选工具与参数）；
**一套权威状态**（`complete_step` 决定推进、跳步、暂停、完成，图状态只存执行上下文）；
**判断只作校验输入**（模型无权写 `run.md`，无权把报告标记为人工已确认）。

### 2. 流程图：workflow / auto 的条件边

```mermaid
flowchart TD
  START([START]) --> S1["s1 校验工单"]
  S1 --> S2["s2 补全上下文"]
  S2 --> S3["s3 复现与 Network"]
  S3 --> TRI{"triage 条件边"}
  TRI -->|CODE_SUSPECTED| S4["s4 查日志"]
  TRI -->|UNCLEAR 且 workflow| S4
  TRI -->|UNCLEAR 且 auto| HAND["autonomous 移交 agent 路由"]
  TRI -->|DATA_SUSPECTED| REP["report 第 7 步"]
  S4 --> TRI2{"重新分流条件边"}
  TRI2 -->|代码嫌疑| S5["s5 复核版本"]
  S5 --> S6["s6 代码定位"]
  S6 --> REP
  TRI2 -->|仍不清 / 数据嫌疑| REP
  S1 -.->|拒绝/空观察/超时| RPL["replan 换 attempt"]
  S3 -.->|拒绝/空观察/超时| RPL
  S4 -.->|拒绝/空观察/超时| RPL
  RPL -->|预算内| BACK["回到失败节点"]
  RPL -->|预算或次数耗尽| PAUSE["pause 待复核"]
  BACK -.-> S1
  HAND --> REP
  REP --> END([END])
  PAUSE --> END
```

`auto` 只在 `UNCLEAR` 分流点或首次失败点发生移交；数据嫌疑等明确路径继续固定图，
所以「自主选择」不是无条件把一切交给模型。

### 3. 流程图：agent 自主路由循环

```mermaid
flowchart TD
  D["decide 模型选动作"] -->|tool| V{"contract 校验"}
  V -->|通过| EX["execute_tool 执行只读工具"]
  EX --> O["登记观察 + 写轨迹"]
  O --> D
  V -->|未知工具/越权/旧尝试/重复调用| R["replan 换 attempt"]
  D -->|timeout| P1["pause MODEL_TIMEOUT"]
  D -->|decision| SU["submit 结构化判断"]
  SU --> AU["authority.transition 交给主线状态机"]
  AU -->|第 7 步| REP2["report 交付"]
  AU -->|ASK_HUMAN| P2["pause NEEDS_HUMAN"]
  AU -->|其他| D
  R -->|预算内| D
  R -->|耗尽| P3["pause 待复核"]
  REP2 --> E2([END])
```

### 4. 怎么区分：之前的工作流 vs 这条分支

| 判断项 | 之前的工作流（main） | 这条分支（exp/langgraph-router） |
|---|---|---|
| 分支标识 | `git branch --show-current` → `main` | → `exp/langgraph-router` |
| 触发入口 | Cursor 对话「按 BugFix Agent / SKILL.md，跑 输入/tickets/xxx.json」 | 命令行 `exp/langgraph_router/runner.py --mode workflow\|agent\|auto` |
| 执行主体 | Cursor Agent 读 `步骤/N、….md` 与 `SKILL.md` 约定 | LangGraph `StateGraph` 的条件边 + `ReplayModel` 离线回放 |
| 流程约束 | 文档约定 1→7、第 3 步后分流 | 代码里的 `add_conditional_edges`；步骤只是工具权限边界 |
| 权威状态 | `运行产物/<日期>/<ticket>/<runId>/run.md`（`json:bugfix-state` 状态块），`tools/run_state.py` 落盘 | 复用同一 `complete_step` 做转换，但状态留在内存 `RouterState`，**不写 `运行产物/`** |
| 可用能力 | 步骤说明 + 本地知识库 + 日志/版本工具（人工/CLI 触发） | 7 个只读工具白名单，模型选工具、程序校验后回传观察 |
| 模型调用 | 主线尚未接真实 LLM API 调用代码 | 默认离线回放；`--online` 只是占位，未配置会明确报错 |
| 产物识别 | `run.md`、`attempts/`、`07-定位报告.md` | `--trace` JSON：`mode`、`handoffs`、`authorityTransitions`、`trace[].node`、`rejections[].code` |
| 用途 | 日常排障、真实工单、跨会话恢复、24 个离线回归 | 面试讲框架对照、验证分流/重规划/移交、B2 对照实验 |

**怎么选**：

- 要跑真实工单、要跨会话恢复、要交付定位报告 → 切回 `main`，按 SKILL.md 跑。
- 要演示「模型自主选工具并经程序校验」、要解释 LangGraph 条件边与失败恢复、要跑对照回归 → 留在实验分支。
- **不要在本分支跑真实工单**，也不要把实验产物当成主线验收证据；两者口径不同。
- 判断刚跑过哪条路径：`--case ... --mode auto --trace` 里 `handoffs=1` 表示发生过移交，
  `mode=agent` 且 `trace[].node=decide` 表示走的自主路由；`transitions` 全部来自 `complete_step`。
  主线则看 `运行产物/` 下有没有当天的 `run.md`。

### 5. 快速运行与验收

```bash
python -m venv .venv-exp
.venv-exp/Scripts/python.exe -m pip install -r exp/langgraph_router/requirements.txt
.venv-exp/Scripts/python.exe exp/langgraph_router/runner.py --all
.venv-exp/Scripts/python.exe exp/langgraph_router/runner.py --case evidence-insufficient --mode auto --trace
.venv-exp/Scripts/python.exe -m unittest discover -s exp/langgraph_router/tests -v
```

实测：5 组合成案例 × 3 入口 = 15 组执行，0 条行为断言失败；7 个 unittest 全过。
实现细节见 [`exp/langgraph_router/README.md`](exp/langgraph_router/README.md)，
对照结论与进入主线的门槛见 [`exp/langgraph_router/决策记录.md`](exp/langgraph_router/决策记录.md)。
