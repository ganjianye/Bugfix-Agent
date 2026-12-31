# 复现路径记录 · SAMPLE-002183-convert

> 渠道：微信版 webapp（当真机）  
> 目标：停止申购基金持仓详情上「转换」被一并禁用  
> 原则：最小代价打通登录 → 直达详情 → 交易状态接口 → 同环境对照（**不看持仓金额**）

## 最短路径

1. 打开  
   本地配置 `env.147.webappBase`
2. 工单若给的是**客户编号**，先按 `accountRef` 解密本地配置，再到该环境 AMDB 核对手机号。

```sql
SELECT custno, mobileno, acconame
  FROM xndsu.accoinfo
 WHERE custno = '<本地配置中的客户编号>';
```

3. 登录：使用 `accountRef=sample-webapp-147` 解析出的手机号和口令（勾选协议）
4. 直达持仓详情（不必绕菜单）：

```text
#/fund-hold-detail?fundCode=002183
```

完整 URL：  
本地配置 `env.147.webappBase` + `fund-hold-detail?fundCode=002183`

5. 点底部交易限制旁的 **?**（如有），打开「交易状态说明」
6. Network：`POST /147/mapi/get_fund_trade_state`  
   公共参数含：`app_version` / `market=GffundsHtml5` / `app_channel=NETNO_HTML5` / `device_info` / `session_id` / `sign`；业务参数：`fund_code`、`ds_sub_account_id`

## 失败组 · get_fund_trade_state（002183）

### 首次采集（复现态）

| 字段 | 值 |
|------|-----|
| RETCODE | 0000 |
| canBuy | 0 |
| canFix | 0 |
| canRedeem | 0 |
| canTransfer | **0** |
| buyTip | 此基金当前暂停申购，详情请查看基金公告…95105828 |
| sellTip | （空） |

页面：暂不支持申购和定投；暂不支持赎回和转换。

### 验收日复测（2026-12-16）

| 字段 | 值 |
|------|-----|
| canBuy / canFix | 0 / 0 |
| canRedeem / canTransfer | 1 / 1 |
| 页面 | 仅「暂不支持申购和定投」 |

环境状态可能已变；首次 `canTransfer=0` 仍作为失败样本证据。

## 对照 control · 270004（转换可用）

> control = 同环境下一只 `canTransfer=1` 的基金；**不要求本账号有持仓**。  
> 入口用基金详情即可：`#/fund-detail/270004`

| 字段 | 值 |
|------|-----|
| RETCODE | 0000 |
| canBuy | 1 |
| canFix | 1 |
| canRedeem | 1 |
| canTransfer | **1** |
| buyTip / sellTip | 空 |
| 基金名 | 广发货币A |

同页底部可「申购 / 定投」。

## 失败 vs 对照

| | 002183（首次失败） | 270004（control） |
|--|-------------------|-------------------|
| canTransfer | 0 | 1 |
| canBuy | 0（暂停申购） | 1 |
| 判定焦点 | 停申购是否误关转换 | 正向基线 |

## 备注

| 项 | 说明 |
|----|------|
| 金额 | **与本缺陷无关**；详情页资产数字不作验收条件 |
| 客户编号 | 不能登录，须转手机号 |
| 货基总资产菜单 | webapp 可能「暂不兼容」，改直达 hash |
| 手写调接口 | 缺 `sign` 等会 `RETCODE=0002`；应用内 XHR 或走页面触发 |

## 页面映射（给 Agent）

| pageId | 入口 |
|--------|------|
| `webapp.login` | `#/login/login-or-register` |
| `webapp.fundHoldDetail` | `#/fund-hold-detail?fundCode={fundCode}` |
| `webapp.fundDetail` | `#/fund-detail/{fundCode}`（control 推荐） |
