# 模块与配置覆写脚本示例

## 模块

导入 [demo.sgmodule](https://raw.githubusercontent.com/s20210117/module-mihomo/main/demo/demo.sgmodule)，客户端会自动下载 `module.js`。开启模块后访问 `http://module-demo.invalid/hello`，脚本直接返回“模块和脚本运行成功”的 JSON。此地址使用 HTTP，不需要 HTTPS 解密证书。

## 策略组覆写示例

在客户端的覆写脚本入口导入 [demo.js](https://raw.githubusercontent.com/s20210117/module-mihomo/main/demo/demo.js)。脚本通过 `main(config)` 在策略组末尾增加“覆写 Demo”，成员为 `DIRECT`；保留原有节点、DNS 和分流规则，重复执行不会添加同名组。

## anti-AD 域名拦截

[anti-ad.js](anti-ad.js) 是配置覆写脚本，适用于支持 `main(config)` 的客户端，并要求内核支持 Mihomo MRS 规则集。anti-AD 官方的 MRS 文件要求 Mihomo 1.18.7 及以上版本。

脚本使用 [anti-AD 官方规则](https://github.com/privacy-protection-tools/anti-AD)，从 `https://anti-ad.net/mihomo.mrs` 获取域名列表，添加名为 `anti-ad` 的远程规则集，并将 `RULE-SET,anti-ad,REJECT` 插入配置原有规则之前。它保留原有节点、DNS 和其他分流规则，重复执行不会添加相同的拦截规则；原配置若已有同名 `anti-ad` 规则集，其定义会被脚本覆盖。

### 使用步骤

以 FlClash 为例：

1. 打开“进阶配置 → 脚本 → ＋ → 从零开始”，将编辑器中的示例代码完整替换为 [anti-ad.js](anti-ad.js) 的内容，保存并命名为 `anti-AD`。
2. 返回“配置”列表，打开当前订阅或本地配置的菜单，选择“扩展 → 扩展脚本”，选中 `anti-AD`。
3. 点击“立即应用”，或停止后重新启动代理服务，并将运行模式设为“规则”。安卓端通常还需要开启 VPN，让其他应用的流量经过客户端。

也可在脚本页面通过 URL 导入：[GitHub Raw](https://raw.githubusercontent.com/s20210117/module-mihomo/main/demo/anti-ad.js)。远程链接需在文件推送到仓库后使用。每份配置选择一个扩展脚本；若已绑定其他脚本，应将本脚本的逻辑合并到已有的 `main(config)` 中。

此方式已由脚本定义完整的远程规则集，无需再到“自定义 → 规则集”手动导入。手动导入的资源可供自定义配置引用，与本脚本的远程规则集独立。

### 规则更新

当前脚本的 `interval: 0` 表示不启动定时更新；没有可用本地缓存时仍会下载规则，有效缓存会被复用。需要更新时，通过客户端的运行中规则集管理入口手动刷新，或将 `interval` 改为 `86400`，启用每 24 小时更新。

更新订阅或重新应用脚本，不等于刷新已有的 MRS 缓存。脚本本身和 MRS 规则文件也需要分别更新。

### 适用范围

脚本通过域名拦截广告，无需 MITM、CA 证书或响应改写接口。广告与正常内容共用域名时，域名规则通常无法单独去除其中的广告；效果取决于 anti-AD 的规则覆盖范围。尚未进行安卓真机验证。

## 本地使用

在仓库根目录运行 `python3 -B serve.py`，通过启动输出中的 `/demo/demo.sgmodule`、`/demo/demo.js` 或 `/demo/anti-ad.js` 地址导入。

## 格式依据

- [Clash-Client ModuleLineSyntax.swift](https://github.com/ProjectClash/Clash-Client/blob/main/apple/ClashClient/Sources/ConfigStore/ModuleLineSyntax.swift)
- [ModuleScriptContract.swift](https://github.com/ProjectClash/Clash-Client/blob/main/apple/ClashClient/Sources/ConfigStore/ModuleScript/ModuleScriptContract.swift)
- [Mihomo 规则集配置](https://wiki.metacubex.one/config/rule-providers/)
- [Mihomo 规则文件获取与更新逻辑](https://github.com/MetaCubeX/mihomo/blob/Meta/component/resource/fetcher.go)
- [anti-AD 官方文件列表](https://github.com/privacy-protection-tools/anti-AD#文件列表)
