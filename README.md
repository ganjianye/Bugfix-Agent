# BugFix Agent · 缺陷定位与工作流对照实验

BugFix Agent 帮助测试和开发人员从一张缺陷工单追到页面请求、日志、部署版本和候选代码位置。当前阶段交付有证据的定位报告。证据不足时，记录缺项和下一步。不自动修改业务代码，不触发 Jenkins 部署。

| 想做什么 | 入口 | 得到什么 |
|---|---|---|
| 用浏览器观察 Agent 的工具选择、补采与结论 | [Vue 3 诊断工作台](项目介绍/LangGraph-Agent与诊断工作台.md) | 路径回放、证据详情、运行历史、报告导出与四组对比 |
| 在获准的测试环境排查一张工单 | [SKILL.md](SKILL.md) · [七步排查](步骤/README.md) | 可续跑的 `run.md`、证据索引、定位报告或阻塞说明 |
| 在本机体验一次决策 | [main.py](main.py) | 指定引擎和策略的合成案例摘要，附加 `--trace` 可看节点级轨迹 |
| 比较原生 Python 与 LangGraph | [实验过程与分析](对比实验/README.md) · [首轮报告](对比实验/首轮/report.md) · [原始结果](对比实验/首轮/results.json) | 同一批输入下的状态差异、工具行为、重规划、移交及本机耗时 |

**实验边界**　两套执行引擎目前用于离线回放。真实工单沿用 Skill 和状态工具。实验使用固定策略、模拟只读工具和合成证据，无需模型密钥或公司网络，不读取本地身份配置，不写入 `运行产物/`。

## 快速开始

从仓库根目录运行以下命令。首轮验证环境为 Windows、Python 3.12.7、LangGraph 1.0.10。`-X utf8` 让中文输出和重定向使用 UTF-8。

### 启动 Vue 3 + TypeScript 诊断工作台

从仓库根目录运行。已安装依赖并构建完成后，仅需执行最后一行。

```powershell
python -m pip install -r exp/langgraph_router/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
python -X utf8 workbench.py
```

打开 [本地工作台](http://127.0.0.1:8765)。默认展示代码嫌疑案例。选择「证据不足」和「LangGraph · Agent」，使用默认预算运行，可在等待人工时点击「补采日志并继续」。历史最多保存 50 条，服务重启后清空。详见[运行指南与 Agent 节点设计](项目介绍/LangGraph-Agent与诊断工作台.md)。

### 仅运行原生 Python

无需第三方依赖。这个例子会看到 `STALE_ATTEMPT`、一次重规划和一次有效采集。

```powershell
python -X utf8 main.py --engine native --mode workflow --case stale-attempt --trace
```

### 运行四组对照

已有匹配版本的环境可以直接运行最后一行。新环境可把虚拟环境建在仓库外。安装依赖需要可用的包源，安装完成后实验可全程离线运行。

```powershell
python -m venv ../.venv-bugfix
../.venv-bugfix/Scripts/python.exe -m pip install -r exp/langgraph_router/requirements.txt
../.venv-bugfix/Scripts/python.exe -X utf8 -m evaluation.benchmark --all
```

下文的 `python` 表示已选好依赖环境的解释器。`--all` 默认每个组合执行 10 轮，只打印报告。指定 `--output` 才会写文件，复跑请使用新目录，避免改写首轮记录。

```powershell
python -X utf8 -m evaluation.benchmark --all --repeat 10 --output 对比实验/复跑01
python -X utf8 main.py --engine langgraph --mode workflow --case duplicate-trigger
python -X utf8 main.py --engine langgraph --mode agent --case model-timeout --trace
python -X utf8 main.py --engine langgraph --mode auto --case evidence-insufficient --trace
```

单组省略 `--case` 会运行该组全部案例。`native` 只接受 `workflow`。不支持的组合会报错，避免悄悄切换到另一套引擎。案例异常、断言失败或 A/B 输出差异会使相应的批量评测以非零状态退出。

## 整体架构

两个入口共用业务进度规则。工单由文件保存进度，实验把每次执行隔离在内存里。只有评测器负责汇总实验结果。

```mermaid
flowchart TD
    T["测试工单 JSON"] --> S["SKILL.md 与七步排查"]
    S --> F["tools/run_state.py 文件状态命令"]
    F --> P["run.md · attempts · 定位报告"]
    F --> R["共享分流校验与 complete_step"]
    UI["Vue 3 工作台"] --> API["本地 HTTP API"]
    API --> E
    X["六个合成案例"] --> M["main.py 或 evaluation.benchmark"]
    M --> E["engines.run_case"]
    E --> A["A 原生 Python 循环"]
    E --> G["LangGraph StateGraph"]
    G --> B["B 固定步骤"]
    G --> C["C Agent 路由"]
    G --> D["D Auto 混合路由"]
    A --> N["共享节点与执行器"]
    B --> N
    C --> N
    D --> N
    N --> L["ReplayModel 与七个只读工具契约"]
    N --> H["core.authority 内存状态桥接"]
    H --> R
    N --> O["状态 · 工具观察 · 节点轨迹"]
    O --> V["统一验收与 A/B 逐字段比较"]
    V --> W["report.md 与 results.json"]
```

### 两套引擎，四种执行组合

| 组 | 引擎 / 模式 | 谁决定下一步 | 要验证的问题 |
|---|---|---|---|
| A | `native / workflow` | [原生循环](engines/native.py) 根据当前步骤、重规划和暂停标记调度 | 无框架时能否独立执行同一固定流程 |
| B | `langgraph / workflow` | [StateGraph 条件边](engines/langgraph_router.py) 连接相同的固定步骤 | 改变调度器后，状态和轨迹能否保持一致 |
| C | `langgraph / agent` | 回放策略从完整白名单选工具，图负责提交判断和处理失败 | 去掉固定步骤限制后，动作次数和路径如何变化 |
| D | `langgraph / auto` | 固定流程起步，遇到未判定或可恢复失败时移交一次 | 在明确路径保留固定流程，异常路径能否正确移交 |

- **状态规则**　[core/authority.py](core/authority.py) 调用 [tools/run_state.py](tools/run_state.py) 的 `complete_step`。判断经 `diagnosis_fields` 校验。每轮独立构造模型、尝试编号和状态，无进程级共享模型。
- **工具和证据**　[工具契约](core/contract.py) 限定工具名、参数、步骤权限、运行编号、尝试编号和证据引用。[执行器](core/executor.py) 记录调用与观察，重复动作和过期结果有独立拒绝码。
- **可复核性**　`requestedMode` 保存入口，`mode` 保存最终模式。`authorityTransitions` 记录进度转换，`trace` 记录节点动作，`stopReason` 解释为何暂停。`cost` 是模拟预算单位。
- **实验边界**　A 是为对照编写的 Python 调度器。原先由 Cursor 阅读步骤说明的完整排查过程未纳入计时。C、D 使用 [ReplayModel](core/model.py) 的预设策略，尚未接入在线 LLM。

## 当前验证结果

加入「产品查询接口空指针异常」后，六个场景覆盖请求采集、日志关联、部署复核及代码定位。24 个组合各执行 10 次，均符合预期。当前工作台的四组对比用于单案观察，重复评测使用命令行。

## 首轮发现（历史五案基线）

五个合成案例覆盖数据嫌疑、证据不足、旧尝试晚到、重复触发和模型超时。每个组合重复 10 次。全部 20 个组合均通过行为验收，其中每组 3 个案例完成、2 个按预期阻塞。

| 组 | 通过案例 | 回放决策次数 | 工具执行次数 | 重规划 | 移交 | 单次 P50 |
|---|---:|---:|---:|---:|---:|---:|
| A | 5/5 | 26 | 6 | 3 | 0 | 0.131 ms |
| B | 5/5 | 26 | 6 | 3 | 0 | 8.543 ms |
| C | 5/5 | 13 | 6 | 3 | 0 | 7.043 ms |
| D | 5/5 | 24 | 6 | 1 | 3 | 14.841 ms |

动作数取每组五个案例各一次，P50 取每组 50 次正式运行。A、B 在 50 次配对比较中除引擎名外输出完全一致。C 的回放决策较少，四组实际执行工具次数相同。D 发生三次移交，模型超时时直接停止。图构建计入耗时，尚未测量线上延迟、真实费用或根因准确率。详见[差异排查和选型依据](对比实验/README.md)。

## 排查真实工单

1. 从 [工单模板](输入/ticket-template.json) 创建 `输入/tickets/<ticket>.json`，确保编号与文件名一致。仅填测试身份别名。需要账号时按 [本地配置说明](config/README.md) 准备获准的测试环境。密钥和明文凭据不得入库。
2. 在支持该 Skill 的会话中发出 `按 BugFix Agent / SKILL.md，跑 输入/tickets/<ticket>.json`。新任务登记一次，保存返回的 `run`。可参考[状态命令及续跑示例](步骤/任务状态管理.md)。
3. 接收工单、补全环境并记录部署基线，采集页面失败组和对照组请求。数据嫌疑可直接进入报告，未判定先查日志再分流，代码嫌疑继续复核部署版本并定位方法。证据不足时记录阻塞原因和所需补充。
4. 新会话用 `按 BugFix Agent 继续 <日期>/<ticket>/<runId>，先看 status`。状态工具支持旧版 `<ticket>/<runId>`。新运行按运行编号的 UTC 日期归档，不要在续跑时重复初始化。

[历史样本](运行产物/2026-12-29/SAMPLE-002183-convert/README.md) 为人工记录，目录日期是归档日期。旧样本不能代替新运行的证据。

## 项目目录

```text
Bugfix-Agent/
├── README.md                      项目入口
├── SKILL.md                       测试工单的执行约定
├── workbench.py                 本地工作台 HTTP 服务和运行记录
├── frontend/                    Vue 3 + TypeScript + Vite
├── main.py                        离线单组 CLI
├── core/
│   ├── nodes.py                   RouterState、初始状态、共享节点
│   ├── authority.py               调用主线业务状态转换
│   ├── contract.py                七个工具与动作校验
│   ├── executor.py                工具执行、观察和拒绝记录
│   ├── fixtures.py                六个合成案例及预期
│   └── model.py                   ReplayModel 和在线占位
├── engines/
│   ├── __init__.py                四组映射和统一 run_case
│   ├── native.py                  A 组，原生 Python 循环
│   └── langgraph_router.py        B / C / D 组，图与条件边
├── evaluation/
│   ├── checks.py                  行为断言和摘要
│   └── benchmark.py               重复运行、差异检查与报告
├── exp/langgraph_router/          历史三组 CLI、依赖、兼容测试与决策记录
├── tools/                         run_state.py、secrets_config.py
├── tests/                         任务状态及双引擎回归
├── 对比实验/                      实验过程、报告与 JSON 原始结果
├── 步骤/                          七步操作规范和状态命令
├── 输入/                          工单模板与 tickets
├── 运行产物/                      日期 / 工单 / 运行编号
├── prompts/                       定位诊断提示词
├── config/                        配置说明与示例
├── 项目介绍/                      任务状态设计与 Memory 问答
├── 项目计划/                      版本路线与验收记录
└── 设计文档/                      方案背景
```

## 回归与延伸阅读

```powershell
python -X utf8 -m unittest discover -s tests -v
python -X utf8 -m unittest discover -s exp/langgraph_router/tests -v
python -X utf8 exp/langgraph_router/runner.py --all
```

前两条分别运行 38 项和 7 项测试。最后一条保留[历史三组入口](exp/langgraph_router/README.md)，仅运行 B/C/D。只需验证工单状态工具时，可运行 `python -m unittest discover -s tests -p test_run_state.py`。

[版本路线图](项目计划/README.md) · [V0.2 清单](项目计划/V0.2-智能缺陷定位闭环.md) · [状态管理设计](项目介绍/任务状态管理.md) · [状态与 Memory 九问](项目介绍/任务状态管理与Memory九问九答.md) · [报告提示词](prompts/定位诊断.md)
