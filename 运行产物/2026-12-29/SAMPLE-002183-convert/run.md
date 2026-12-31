# BugFix 运行状态

> 假数据示例：扁平目录仅供阅读；正式运行在 <ticket>/<runId>/run.md。


| 项 | 值 |
|----|-----|
| ticket | `SAMPLE-002183-convert` |
| runId | `20261216T080000Z-demo0001` |
| status | **COMPLETED** |
| currentStep | 7 |
| completedSteps | [1, 2, 3, 4, 5, 6, 7] |
| reproduction | PARTIAL |
| attempt（进行中） | `无` |
| draft | `无` |
| missingEvidence | deployGitSha, frontendDisableExpr |
| nextAction | 流程已结束，待开发核对。不要再次执行 |
| earlyReport | 无 |
| updatedAt | 2026-12-17T08:20:00+00:00 |

## 有效产物（以本表为准；同一步多个 attempts 目录时认这里）

| 步骤 | attempt | path |
|------|---------|------|
| 2 | `demo02attempt0001` | `02-手工采集记录.md` |
| 3 | `demo03attempt0001` | `03-复现路径与Network.md` |
| 4 | `demo04attempt0001` | `04-查日志-结果.md` |
| 5 | `demo05attempt0001` | `05-部署版本-结果.md` |
| 6 | `demo06attempt0001` | `06-代码定位-结果.md` |
| 7 | `demo07attempt0001` | `07-定位报告.md` |

## 最近历史

| at | action | status | step | attempt | missing |
|----|--------|--------|------|---------|---------|
| 2026-12-17T06:00:00+00:00 | begin | RUNNING | 4 | `demo04attempt0001` | - |
| 2026-12-17T06:30:00+00:00 | accepted_artifact | RUNNING | 4 | `demo04attempt0001` | - |
| 2026-12-17T06:30:01+00:00 | done | READY | 5 | `` | - |
| 2026-12-17T07:00:00+00:00 | begin | RUNNING | 5 | `demo05attempt0001` | - |
| 2026-12-17T07:20:00+00:00 | accepted_artifact | RUNNING | 5 | `demo05attempt0001` | - |
| 2026-12-17T07:20:01+00:00 | done | READY | 6 | `` | - |
| 2026-12-17T07:40:00+00:00 | begin | RUNNING | 6 | `demo06attempt0001` | - |
| 2026-12-17T08:00:00+00:00 | accepted_artifact | RUNNING | 6 | `demo06attempt0001` | - |
| 2026-12-17T08:00:01+00:00 | done | READY | 7 | `` | - |
| 2026-12-17T08:10:00+00:00 | begin | RUNNING | 7 | `demo07attempt0001` | - |
| 2026-12-17T08:19:00+00:00 | accepted_artifact | RUNNING | 7 | `demo07attempt0001` | - |
| 2026-12-17T08:20:00+00:00 | done | COMPLETED | 7 | `` | deployGitSha,frontendDisableExpr |

> 机器状态在下方代码块；请勿手改代码块，应通过 `tools/run_state.py` 更新。

```json:bugfix-state
{
  "schemaVersion": 1,
  "ticket": "SAMPLE-002183-convert",
  "runId": "20261216T080000Z-demo0001",
  "inputSha256": "7173b49131d9437331aaa4c28254daff91b4c8e14b52af7c3b40cca486bd5632",
  "createdAt": "2026-12-16T08:00:00+00:00",
  "updatedAt": "2026-12-17T08:20:00+00:00",
  "currentStep": 7,
  "completedSteps": [
    1,
    2,
    3,
    4,
    5,
    6,
    7
  ],
  "status": "COMPLETED",
  "attempt": null,
  "attemptCount": {
    "2": 1,
    "3": 1,
    "4": 1,
    "5": 1,
    "6": 1,
    "7": 1
  },
  "reproduction": "PARTIAL",
  "missingEvidence": [
    "deployGitSha",
    "frontendDisableExpr"
  ],
  "draft": null,
  "artifacts": {
    "2": {
      "path": "02-手工采集记录.md",
      "sha256": "59d0ddb6bd11fb765203a961a6fa7d76900a8cacfbe385a00270a9b6b5f0f379",
      "attempt": "demo02attempt0001"
    },
    "3": {
      "path": "03-复现路径与Network.md",
      "sha256": "2a266b8f2eecf67f50dd20d90f60504a3a9360b3cc791553cf97284d4a636821",
      "attempt": "demo03attempt0001"
    },
    "4": {
      "path": "04-查日志-结果.md",
      "sha256": "ff9227fc9390b0b73a2dac70e5f5a08517d18f2f7a7e20487bebf1f0eed1d1be",
      "attempt": "demo04attempt0001"
    },
    "5": {
      "path": "05-部署版本-结果.md",
      "sha256": "d8051d0ee02f72888096e4cb484eef23408f6fac15eef390a0791027251030bc",
      "attempt": "demo05attempt0001"
    },
    "6": {
      "path": "06-代码定位-结果.md",
      "sha256": "7866e900e94777f62239e71e362e73cf4f040516ad0d91150376fa965c7a675b",
      "attempt": "demo06attempt0001"
    },
    "7": {
      "path": "07-定位报告.md",
      "sha256": "78df4b35e6793453d1232e4c898dca6038dce4bc40608b114047b143de5fa3da",
      "attempt": "demo07attempt0001"
    }
  },
  "earlyReport": null,
  "nextAction": "流程已结束，待开发核对。不要再次执行",
  "history": [
    {
      "at": "2026-12-16T08:00:00+00:00",
      "action": "validated_ticket",
      "status": "READY",
      "step": 2,
      "attempt": null,
      "missingEvidence": []
    },
    {
      "at": "2026-12-16T08:05:00+00:00",
      "action": "begin",
      "status": "RUNNING",
      "step": 2,
      "attempt": "demo02attempt0001",
      "missingEvidence": []
    },
    {
      "at": "2026-12-16T08:10:00+00:00",
      "action": "accepted_artifact",
      "status": "RUNNING",
      "step": 2,
      "attempt": "demo02attempt0001",
      "missingEvidence": []
    },
    {
      "at": "2026-12-16T08:10:01+00:00",
      "action": "done",
      "status": "READY",
      "step": 3,
      "attempt": null,
      "missingEvidence": []
    },
    {
      "at": "2026-12-16T09:00:00+00:00",
      "action": "begin",
      "status": "RUNNING",
      "step": 3,
      "attempt": "demo03attempt0001",
      "missingEvidence": []
    },
    {
      "at": "2026-12-16T10:00:00+00:00",
      "action": "accepted_artifact",
      "status": "RUNNING",
      "step": 3,
      "attempt": "demo03attempt0001",
      "missingEvidence": []
    },
    {
      "at": "2026-12-16T10:00:01+00:00",
      "action": "done",
      "status": "READY",
      "step": 4,
      "attempt": null,
      "missingEvidence": []
    },
    {
      "at": "2026-12-17T06:00:00+00:00",
      "action": "begin",
      "status": "RUNNING",
      "step": 4,
      "attempt": "demo04attempt0001",
      "missingEvidence": []
    },
    {
      "at": "2026-12-17T06:30:00+00:00",
      "action": "accepted_artifact",
      "status": "RUNNING",
      "step": 4,
      "attempt": "demo04attempt0001",
      "missingEvidence": []
    },
    {
      "at": "2026-12-17T06:30:01+00:00",
      "action": "done",
      "status": "READY",
      "step": 5,
      "attempt": null,
      "missingEvidence": []
    },
    {
      "at": "2026-12-17T07:00:00+00:00",
      "action": "begin",
      "status": "RUNNING",
      "step": 5,
      "attempt": "demo05attempt0001",
      "missingEvidence": []
    },
    {
      "at": "2026-12-17T07:20:00+00:00",
      "action": "accepted_artifact",
      "status": "RUNNING",
      "step": 5,
      "attempt": "demo05attempt0001",
      "missingEvidence": []
    },
    {
      "at": "2026-12-17T07:20:01+00:00",
      "action": "done",
      "status": "READY",
      "step": 6,
      "attempt": null,
      "missingEvidence": []
    },
    {
      "at": "2026-12-17T07:40:00+00:00",
      "action": "begin",
      "status": "RUNNING",
      "step": 6,
      "attempt": "demo06attempt0001",
      "missingEvidence": []
    },
    {
      "at": "2026-12-17T08:00:00+00:00",
      "action": "accepted_artifact",
      "status": "RUNNING",
      "step": 6,
      "attempt": "demo06attempt0001",
      "missingEvidence": []
    },
    {
      "at": "2026-12-17T08:00:01+00:00",
      "action": "done",
      "status": "READY",
      "step": 7,
      "attempt": null,
      "missingEvidence": []
    },
    {
      "at": "2026-12-17T08:10:00+00:00",
      "action": "begin",
      "status": "RUNNING",
      "step": 7,
      "attempt": "demo07attempt0001",
      "missingEvidence": []
    },
    {
      "at": "2026-12-17T08:19:00+00:00",
      "action": "accepted_artifact",
      "status": "RUNNING",
      "step": 7,
      "attempt": "demo07attempt0001",
      "missingEvidence": []
    },
    {
      "at": "2026-12-17T08:20:00+00:00",
      "action": "done",
      "status": "COMPLETED",
      "step": 7,
      "attempt": null,
      "missingEvidence": [
        "deployGitSha",
        "frontendDisableExpr"
      ]
    }
  ],
  "_demoNote": "假数据：归档在 运行产物/2026-12-29/SAMPLE-002183-convert/ 下供阅读。run_state.py 正式路径为 运行产物/<YYYY-MM-DD>/<ticket>/<runId>/run.md，对本文件执行 status 会失败。"
}
```
