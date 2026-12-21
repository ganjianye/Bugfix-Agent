# 本地敏感配置

测试手机号、客户编号、默认口令和内网地址只放在本目录的本地文件中。

| 文件 | 是否入库 | 用途 |
|------|----------|------|
| `secrets.example.json` | 是 | 字段说明，不含真实值 |
| `local.secrets.json.enc` | 是 | AES-256-CBC 加密后的真实配置 |
| `local.secrets.json` | 否 | 解密后的明文，仅本机使用 |
| `.secrets.key` | 否 | 解密密钥，仅本机保存 |

本机使用前先解密：

```powershell
python tools/secrets_config.py decrypt
```

改完明文后再加密：

```powershell
python tools/secrets_config.py encrypt
```

工单只写 `accountRef`，例如 `sample-webapp-147`。运行时用解密后的配置解析手机号、客户编号和口令。禁止把明文配置、密钥或解析后的真实身份写入运行产物。
