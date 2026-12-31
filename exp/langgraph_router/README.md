# LangGraph 三模式兼容入口

原实验分支已并入双引擎项目。要比较原生 Python 与 LangGraph，请从[项目总览](../../README.md)进入[四组实验](../../对比实验/README.md)。

旧脚本仍支持以下离线命令。`--all` 只运行 B、C、D 三组。`--online` 未接入模型，会明确报错。

```powershell
python -X utf8 exp/langgraph_router/runner.py --all
python -X utf8 exp/langgraph_router/runner.py --case evidence-insufficient --mode auto --trace
python -X utf8 -m unittest discover -s exp/langgraph_router/tests -v
```

| 历史实现 | 现位置 |
|---|---|
| `graphs.py` | [LangGraph 图与路由](../../engines/langgraph_router.py) · [共享节点和状态](../../core/nodes.py) |
| `authority.py`、`contract.py`、`executor.py` | [公共业务层](../../core/) |
| `fixtures.py`、`model.py` | [案例](../../core/fixtures.py) · [离线模型](../../core/model.py) |
| `runner.py` 的执行入口和断言 | [引擎选择](../../engines/__init__.py) · [共享断言](../../evaluation/checks.py) |

[原分支决策记录](决策记录.md) 保存合并前的设计背景。当前结果以[四组正式报告](../../对比实验/首轮/report.md)为准。
