# LangGraph Agent 与诊断工作台

[返回项目](../README.md) · [图与条件边](../engines/langgraph_router.py) · [本地 API](../workbench.py) · [Vue 组件](../frontend/src/)

## 如何启动

在仓库根目录执行。验证环境为 Windows、Python 3.12.7、LangGraph 1.0.10、Node.js 24.14.1 和 npm 11。首次安装需要可用的包源。建议在独立 Python 虚拟环境中安装。

```powershell
python -m pip install -r exp/langgraph_router/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
python -X utf8 workbench.py
```

访问 [本地工作台](http://127.0.0.1:8765)。已安装依赖并构建前端时，只需最后一行。结束服务按 Ctrl+C。编译产物和依赖目录不入库。

开发 Vue 时，保留默认端口的 Python 服务，在另一个终端执行 `npm --prefix frontend run dev`，打开 [开发预览](http://127.0.0.1:5173)。Vite 把 `/api` 转发到 8765。若只运行构建版，可用 `python workbench.py --port 8766` 更换访问端口。

## 推荐试用顺序

| 选择 | 操作 | 验收重点 |
|---|---|---|
| 产品查询接口空指针异常 / Agent | 预算 12，运行后依次点击工具节点、证据和事件轨迹 | 请求返回 500，日志定位到第 128 行，已核对部署版本，显示模拟 Java 源码 |
| 同一案例 / Agent | 将预算调为 2，再次运行 | 两次有效工具执行后暂停，没有代码结论。增加预算后重跑 |
| 证据不足 / Agent 或 Auto | 预算至少 3，运行后点击「补采日志并继续」 | 同一个运行编号保留前两次采集，追加 `read_logs`，已有请求不重复执行 |
| 旧尝试晚到、重复触发 | 查看工具参数与拒绝码，选择 Auto 对比移交 | 拒绝过期结果或重复请求。移交后入口仍为 Auto |
| 模型超时 | 检查 `stopReason` 和 `failedNode` | 观察超时位置、剩余预算和暂停原因 |
| 对比实验 | 选一个案例运行四组，点任意一行进入详情 | A/B/C/D 在相同预算下各执行一次，包含各自的记录 |
| 运行历史 | 按运行号、案例或模式检索 | 查看旧结果并导出 Markdown 或 JSON。服务重启后历史清空 |

首次打开且历史为空时，页面自动提交一次本地合成案例。切换选项后须点击「运行诊断」，旧结果保留至新请求成功。页面回放展示已经发生的执行事件，不会再次调用工具。

## Agent 如何推进

```mermaid
flowchart TD
    P["plan 记录本次目标"] --> D["decide 选择动作"]
    D -->|普通观察| D
    D -->|判断或版本与代码观察| V["verify 校验证据"]
    V -->|判断有效| S["submit 登记分流"]
    V -->|版本已核对| D
    V -->|代码已定位| R["report 生成结果"]
    S -->|继续调查| D
    S -->|数据分流| R
    D -->|空观察或拒绝| F["replan 更换尝试"]
    F -->|仍有预算| D
    F -->|耗尽| B["pause 保存停止原因"]
    D -->|超时| B
    V -->|缺证据| B
    S -->|需人工补采| B
    B -.->|获准的缺日志场景| P
```

- **计划与观察**　`plan` 记录目标，工具决策可读取已登记证据、有效观察、当前阶段和剩余预算。`ReplayModel` 在合成案例上按规则选取动作。工具名、参数、版本和证据引用仍由程序校验。
- **阶段推进**　旧逻辑在第 5、6 步重新回到第 3 步。现保留步骤编号，在日志、部署版本和代码位置均具备所需观察后调用共享状态机。仅凭任意证据 ID 不能作为部署版本。代码嫌疑的结论来自模拟定位工具的结果。
- **补采续跑**　等待人工的记录由服务端保管。客户端只提供运行编号，服务端校验场景、执行模式、状态与预算，追加一次模拟补采并继续图执行。续跑成功后拒绝重复提交。该实现依赖当前进程的内存快照，尚未接入持久化 checkpointer。
- **数据边界**　接口仅接受预设案例、模式与 1～24 的工具预算。未提供任意脚本、文件路径、真实日志或模型服务接入。工具预算和回放次数不代表 Token 用量。当前服务仅绑定本机，未做多用户身份隔离。

## 本地接口

| 方法和地址 | 输入 | 响应 |
|---|---|---|
| `GET /api/workspace` | 无 | 案例清单、组别与最近 50 条运行记录 |
| `POST /api/run` | `{"case":"code-suspect","group":"C","budget":12}` | 运行编号、状态、耗时、轨迹和观察结果 |
| `POST /api/resume` | `{"runId":"运行编号"}` | 同一记录补采后的完整结果 |

POST 使用 `application/json`。A 是原生固定流，B 是图固定流，C 是 Agent，D 是 Auto。浏览器与 API 同源，开发模式走 Vite 代理。

## 验证记录

```powershell
python -X utf8 -m unittest discover -s tests
python -X utf8 -m unittest discover -s exp/langgraph_router/tests
python -X utf8 -m evaluation.benchmark --all --repeat 10
```

本轮通过 38 项主测试、7 项兼容测试和 Vue 类型检查与构建。六个案例 × 四组 × 十轮共 240 次执行，24 个组合均符合预期。每组六个场景中四个完成，两个按预期暂停。历史首轮报告保留当时五个场景的原始数据。

浏览器检查覆盖 320～1440 像素宽度、节点详情、路径回放、补采、历史检索、Markdown 下载与同工单四组对比。以上结果用于验证离线产品流程，不能推断真实生产定位准确率。
