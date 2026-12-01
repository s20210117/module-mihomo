# 模块与覆写脚本示例

## 模块

导入 [demo.sgmodule](https://raw.githubusercontent.com/s20210117/module-mihomo/main/demo/demo.sgmodule)，客户端会自动下载 `module.js`。开启模块后访问 `http://module-demo.invalid/hello`，脚本直接返回“模块和脚本运行成功”的 JSON。此地址使用 HTTP，不需要 HTTPS 解密证书。

## 覆写脚本

在客户端的覆写脚本入口导入 [demo.js](https://raw.githubusercontent.com/s20210117/module-mihomo/main/demo/demo.js)。脚本通过 `main(config)` 在策略组末尾增加“覆写 Demo”，成员为 `DIRECT`；保留原有节点、DNS 和分流规则，重复执行不会添加同名组。

## 本地使用

在仓库根目录运行 `python3 -B serve.py`，通过启动输出中的 `/demo/demo.sgmodule` 或 `/demo/demo.js` 地址导入。

## 格式依据

- [Clash-Client ModuleLineSyntax.swift](https://github.com/ProjectClash/Clash-Client/blob/main/apple/ClashClient/Sources/ConfigStore/ModuleLineSyntax.swift)
- [ModuleScriptContract.swift](https://github.com/ProjectClash/Clash-Client/blob/main/apple/ClashClient/Sources/ConfigStore/ModuleScript/ModuleScriptContract.swift)
