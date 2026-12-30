# module-mihomo

Clash-Client 去广告模块、抓广告诊断和相关脚本，按应用分目录保存。

适用于支持 Surge 风格模块、JavaScript 与 HTTPS 解密的 Clash-Client；普通 Mihomo 内核不能直接执行 `.sgmodule` 和这些响应脚本。

另提供 [anti-AD 配置覆写脚本](demo/anti-ad.js)，用于通过 Mihomo 域名规则拦截广告，无需 HTTPS 解密。使用方法见 [Demo 说明](demo/README.md#anti-ad-域名拦截)。

## HTTP 记录核对

可使用仓库内的 [HTTP 分析工具](tools/README.md) 批量解码导出的 JSONL，并核对模块匹配与脚本回放。工具源代码和依赖清单保存在 `tools/`，生成结果保存在各 session 的 `decoded/`。

首轮已根据导出的 9 个会话、7,801 条 HTTP 记录核对五个应用，补充广告和广告上报路径，详细匹配数和回放结果见 [2026-12-25 核对记录](docs/http-audit-2026-12-25.md)。

随后根据 `session-20261226-094056` 的 4,654 条 HTTP 记录继续核对，新增覆盖 21 次广告素材、追踪和归因 SDK 请求，详见 [2026-12-26 核对记录](docs/http-audit-2026-12-26.md)。

| 应用 | 版本 | 本次处理 |
| --- | --- | --- |
| [虎牙](huya/README.md) | 1.0.15 | 当前为回退后的规则基线；冷启动未见开屏，后台回前台仍有广告，尚待定位 |
| [知乎](zhihu/README.md) | 1.0.24 | 补充广告追踪路径和快手广告素材 |
| [爱奇艺](iqiyi/README.md) | 1.0.21 | 补充广告曝光上报，清理删除广告后产生的空卡片 |
| [Reddit](reddit/README.md) | 1.0.4 | 补充广告归因 SDK 配置与测量路径 |
| [YouTube](youtube/README.md) | 1.0.1 | 本批未观察到相关请求，保持现有实现 |
| [QQ 音乐](qqmusic/README.md) | 1.0.0 | 补充广告配置、腾讯 SDK 开屏模板、素材及上报；返回无广告列表 |

以上为离线匹配和响应回放结果，实际拦截与播放仍需在手机端验证。

需要连同广告卡片和占位处理时，查看 [广告卡片移除说明](docs/ad-card-removal.md)。图片、像素和上报拦截本身不等于移除页面容器。

## 在线访问

以下远程入口在文件推送到本仓库后可用。GitHub Pages 需在仓库设置中启用。

### 去广告模块

| 文件（GitHub） | raw.githack | GitHub Pages | GitHub Raw |
| --- | --- | --- | --- |
| [知乎去广告](https://github.com/s20210117/module-mihomo/blob/main/zhihu/zhihu-adblock.sgmodule) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/zhihu/zhihu-adblock.sgmodule) | [访问](https://s20210117.github.io/module-mihomo/zhihu/zhihu-adblock.sgmodule) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/zhihu/zhihu-adblock.sgmodule) |
| [爱奇艺去广告](https://github.com/s20210117/module-mihomo/blob/main/iqiyi/iqiyi-adblock.sgmodule) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/iqiyi/iqiyi-adblock.sgmodule) | [访问](https://s20210117.github.io/module-mihomo/iqiyi/iqiyi-adblock.sgmodule) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/iqiyi/iqiyi-adblock.sgmodule) |
| [虎牙去广告](https://github.com/s20210117/module-mihomo/blob/main/huya/huya-adblock.sgmodule) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/huya/huya-adblock.sgmodule) | [访问](https://s20210117.github.io/module-mihomo/huya/huya-adblock.sgmodule) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/huya/huya-adblock.sgmodule) |
| [Reddit去广告](https://github.com/s20210117/module-mihomo/blob/main/reddit/reddit-adblock.sgmodule) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/reddit/reddit-adblock.sgmodule) | [访问](https://s20210117.github.io/module-mihomo/reddit/reddit-adblock.sgmodule) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/reddit/reddit-adblock.sgmodule) |
| [YouTube去广告](https://github.com/s20210117/module-mihomo/blob/main/youtube/youtube-adblock.sgmodule) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/youtube/youtube-adblock.sgmodule) | [访问](https://s20210117.github.io/module-mihomo/youtube/youtube-adblock.sgmodule) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/youtube/youtube-adblock.sgmodule) |
| [QQ 音乐去广告](https://github.com/s20210117/module-mihomo/blob/main/qqmusic/qqmusic-adblock.sgmodule) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/qqmusic/qqmusic-adblock.sgmodule) | [访问](https://s20210117.github.io/module-mihomo/qqmusic/qqmusic-adblock.sgmodule) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/qqmusic/qqmusic-adblock.sgmodule) |

### 抓广告诊断

| 文件（GitHub） | raw.githack | GitHub Pages | GitHub Raw |
| --- | --- | --- | --- |
| [知乎抓广告诊断](https://github.com/s20210117/module-mihomo/blob/main/zhihu/zhihu-capture.sgmodule) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/zhihu/zhihu-capture.sgmodule) | [访问](https://s20210117.github.io/module-mihomo/zhihu/zhihu-capture.sgmodule) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/zhihu/zhihu-capture.sgmodule) |
| [爱奇艺抓广告诊断](https://github.com/s20210117/module-mihomo/blob/main/iqiyi/iqiyi-capture.sgmodule) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/iqiyi/iqiyi-capture.sgmodule) | [访问](https://s20210117.github.io/module-mihomo/iqiyi/iqiyi-capture.sgmodule) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/iqiyi/iqiyi-capture.sgmodule) |
| [虎牙抓广告诊断](https://github.com/s20210117/module-mihomo/blob/main/huya/huya-capture.sgmodule) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/huya/huya-capture.sgmodule) | [访问](https://s20210117.github.io/module-mihomo/huya/huya-capture.sgmodule) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/huya/huya-capture.sgmodule) |
| [Reddit抓广告诊断](https://github.com/s20210117/module-mihomo/blob/main/reddit/reddit-capture.sgmodule) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/reddit/reddit-capture.sgmodule) | [访问](https://s20210117.github.io/module-mihomo/reddit/reddit-capture.sgmodule) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/reddit/reddit-capture.sgmodule) |
| [YouTube抓广告诊断](https://github.com/s20210117/module-mihomo/blob/main/youtube/youtube-capture.sgmodule) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/youtube/youtube-capture.sgmodule) | [访问](https://s20210117.github.io/module-mihomo/youtube/youtube-capture.sgmodule) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/youtube/youtube-capture.sgmodule) |

### JavaScript 脚本

| 文件（GitHub） | raw.githack | GitHub Pages | GitHub Raw |
| --- | --- | --- | --- |
| [huya/huya-capture.js](https://github.com/s20210117/module-mihomo/blob/main/huya/huya-capture.js) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/huya/huya-capture.js) | [访问](https://s20210117.github.io/module-mihomo/huya/huya-capture.js) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/huya/huya-capture.js) |
| [huya/huya-adblock.js](https://github.com/s20210117/module-mihomo/blob/main/huya/huya-adblock.js) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/huya/huya-adblock.js) | [访问](https://s20210117.github.io/module-mihomo/huya/huya-adblock.js) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/huya/huya-adblock.js) |
| [iqiyi/iqiyi-adblock.js](https://github.com/s20210117/module-mihomo/blob/main/iqiyi/iqiyi-adblock.js) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/iqiyi/iqiyi-adblock.js) | [访问](https://s20210117.github.io/module-mihomo/iqiyi/iqiyi-adblock.js) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/iqiyi/iqiyi-adblock.js) |
| [iqiyi/iqiyi-capture.js](https://github.com/s20210117/module-mihomo/blob/main/iqiyi/iqiyi-capture.js) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/iqiyi/iqiyi-capture.js) | [访问](https://s20210117.github.io/module-mihomo/iqiyi/iqiyi-capture.js) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/iqiyi/iqiyi-capture.js) |
| [qqmusic/qqmusic-adblock.js](https://github.com/s20210117/module-mihomo/blob/main/qqmusic/qqmusic-adblock.js) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/qqmusic/qqmusic-adblock.js) | [访问](https://s20210117.github.io/module-mihomo/qqmusic/qqmusic-adblock.js) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/qqmusic/qqmusic-adblock.js) |
| [reddit/reddit-adblock.js](https://github.com/s20210117/module-mihomo/blob/main/reddit/reddit-adblock.js) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/reddit/reddit-adblock.js) | [访问](https://s20210117.github.io/module-mihomo/reddit/reddit-adblock.js) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/reddit/reddit-adblock.js) |
| [reddit/reddit-capture.js](https://github.com/s20210117/module-mihomo/blob/main/reddit/reddit-capture.js) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/reddit/reddit-capture.js) | [访问](https://s20210117.github.io/module-mihomo/reddit/reddit-capture.js) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/reddit/reddit-capture.js) |
| [youtube/youtube-adblock.js](https://github.com/s20210117/module-mihomo/blob/main/youtube/youtube-adblock.js) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/youtube/youtube-adblock.js) | [访问](https://s20210117.github.io/module-mihomo/youtube/youtube-adblock.js) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/youtube/youtube-adblock.js) |
| [zhihu/zhihu-adblock.js](https://github.com/s20210117/module-mihomo/blob/main/zhihu/zhihu-adblock.js) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/zhihu/zhihu-adblock.js) | [访问](https://s20210117.github.io/module-mihomo/zhihu/zhihu-adblock.js) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/zhihu/zhihu-adblock.js) |
| [zhihu/zhihu-capture.js](https://github.com/s20210117/module-mihomo/blob/main/zhihu/zhihu-capture.js) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/zhihu/zhihu-capture.js) | [访问](https://s20210117.github.io/module-mihomo/zhihu/zhihu-capture.js) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/zhihu/zhihu-capture.js) |

### Demo

| 文件（GitHub） | raw.githack | GitHub Pages | GitHub Raw |
| --- | --- | --- | --- |
| [Demo 模块](https://github.com/s20210117/module-mihomo/blob/main/demo/demo.sgmodule) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/demo/demo.sgmodule) | [访问](https://s20210117.github.io/module-mihomo/demo/demo.sgmodule) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/demo/demo.sgmodule) |
| [模块脚本](https://github.com/s20210117/module-mihomo/blob/main/demo/module.js) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/demo/module.js) | [访问](https://s20210117.github.io/module-mihomo/demo/module.js) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/demo/module.js) |
| [覆写脚本](https://github.com/s20210117/module-mihomo/blob/main/demo/demo.js) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/demo/demo.js) | [访问](https://s20210117.github.io/module-mihomo/demo/demo.js) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/demo/demo.js) |
| [anti-AD 配置覆写脚本](https://github.com/s20210117/module-mihomo/blob/main/demo/anti-ad.js) | [访问](https://raw.githack.com/s20210117/module-mihomo/main/demo/anti-ad.js) | [访问](https://s20210117.github.io/module-mihomo/demo/anti-ad.js) | [访问](https://raw.githubusercontent.com/s20210117/module-mihomo/main/demo/anti-ad.js) |

## 使用

### 应用去广告模块

在客户端模块列表添加对应去广告模块。正式模块会自动下载本仓库对应 JS，无需单独导入脚本。HTTPS 接口处理需要开启解密并信任客户端的 CA 证书。模块不引用广告 YAML 或 MRS，日常不需要运行诊断接收器。

知乎与虎牙模块包含各自的域名规则，虎牙当前正式文件为不含外部 JS 的 `1.0.15`。爱奇艺、Reddit 和 YouTube 通过接口匹配与响应脚本处理。QQ 音乐通过广告接口拒绝、无广告回复及配置改写处理，补充开屏模板和素材。新增处理的手机端效果仍需复测，各模块的范围、来源和已知限制见应用目录的 README。

### anti-AD 域名拦截

[demo/anti-ad.js](demo/anti-ad.js) 适用于支持 `main(config)` 配置覆写及 Mihomo MRS 规则集的客户端，例如 FlClash。脚本添加远程规则集 `anti-ad`，并将 `RULE-SET,anti-ad,REJECT` 放到配置原有规则之前，无需安装 MITM 证书或导入去广告模块。

在客户端保存脚本后，将它绑定到正在使用的配置，应用配置并选择“规则”模式。脚本会自行定义和下载规则集，无需再到“自定义 → 规则集”重复导入。具体菜单步骤见 [Demo 说明](demo/README.md#anti-ad-域名拦截)。

当前脚本使用 `interval: 0`，不定时更新规则文件；首次没有可用缓存时仍会下载。需要定时更新时，可将其改为 `86400`，即每 24 小时更新一次。域名拦截的效果取决于规则覆盖范围，不能按同一域名下的 URL 路径或响应内容删除广告。

### v2rayNG 使用 anti-AD

v2rayNG 可以通过 GeoSite DAT 资源文件和域名路由拦截广告。以下文件由 [DustinWin/ruleset_geodata](https://github.com/DustinWin/ruleset_geodata) 第三方打包，其中 `ads` 分组的数据源为 [anti-AD](https://github.com/privacy-protection-tools/anti-AD)。单独将资源命名为 `anti-ad.dat`，避免替换内置 `geosite.dat` 后影响其他路由规则。

1. 打开左上角“☰ → 资源文件 → ＋ → 添加 URL”。
2. “备注”完整填写 **`anti-ad.dat`（包含 `.dat` 后缀）**，“URL”填写以下地址，然后点击右上角“✓”保存。这里的备注就是保存的文件名，客户端不会自动补上 `.dat`。

   ```text
   https://github.com/DustinWin/ruleset_geodata/releases/download/mihomo-geodata/geosite.dat
   ```

3. 返回“资源文件”，点击右上角的云朵下载按钮。保存 URL 后还需执行下载，等 `anti-ad.dat` 显示文件大小和更新时间，再继续添加路由。
4. 返回主页，打开“☰ → 路由设置 → ＋”，填写：

   | 字段 | 内容 |
   | --- | --- |
   | 备注 | `anti-AD 去广告` |
   | domain | `ext:anti-ad.dat:ads` |
   | outboundTag | `block` |

5. 其余匹配条件保持默认，点击“✓”保存。确认该规则已启用，并将它拖到普通直连、代理规则之前；规则按从上到下的顺序匹配。
6. 停止并重新启动代理，使资源文件和路由规则生效。

后续更新时，回到“资源文件”再次点击下载按钮，完成后重新启动代理。该方式使用 DAT 域名列表，无需 MITM 或 CA 证书，也无需导入本仓库的 JavaScript 脚本。广告与正常内容共用域名时，域名规则通常无法单独去除其中的广告。

菜单与字段已按 [v2rayNG 资源文件实现](https://github.com/2dust/v2rayNG/blob/master/V2rayNG/app/src/main/java/com/v2ray/ang/ui/mobile/UserAssetActivity.kt)及[路由编辑实现](https://github.com/2dust/v2rayNG/blob/master/V2rayNG/app/src/main/java/com/v2ray/ang/ui/mobile/RoutingEditActivity.kt)核对；外部 DAT 引用格式见 [Xray 路由文档](https://xtls.github.io/config/routing.html)。尚未进行 v2rayNG 真机验证。

## 安卓端兼容性

应用去广告模块在安卓客户端运行时，需支持 Surge 风格 `.sgmodule`、HTTPS 解密、URL 重写及本仓库使用的 JavaScript 请求/响应接口。YouTube 模块还需要二进制正文读写支持；抓广告诊断需要脚本能够向 `collector` 发送 HTTP 请求。是否具备这些能力，应以具体客户端及版本为准。anti-AD 配置覆写脚本使用域名规则，其要求见上文。

在安卓系统中安装用户 CA 后，目标 App 是否信任该证书，取决于其网络安全配置与证书校验实现。部分 App 不信任用户 CA，证书固定也可能阻止解密；浏览器能够解密，不代表对应 App 同样可用。将 CA 加入系统证书库通常需要额外权限，也不能自动解决证书固定。相关情况见[安卓端 MITM 与证书信任讨论](https://github.com/2dust/v2rayNG/issues/4336)。

本仓库尚未完成安卓端适配与真机验证。同一应用的安卓端与苹果端可能使用不同接口和数据结构，需分别确认 HTTPS 解密、脚本执行与广告过滤效果。

## 本地下载

在仓库根目录运行，需 Python 3.9+，仅使用标准库：

```sh
python3 -B serve.py
```

服务默认端口 `18765`，启动时显示当前电脑的下载地址。手机与电脑需网络可互通；例如从 `/zhihu/zhihu-adblock.sgmodule` 导入。本地下载时，模块中的 JS 地址和诊断 `collector` 自动使用当前连接 IP，源文件保持 GitHub 地址。

如果默认端口已有服务占用，可指定其他端口：

```sh
python3 -B serve.py --port 18775
```

## 抓广告诊断

关闭同应用的正式去广告模块，再启用诊断模块，并运行对应接收器：

```sh
python3 -B -u zhihu/capture_server.py
```

| 应用 | 接收器 | 默认端口 |
| --- | --- | --- |
| 知乎 | `zhihu/capture_server.py` | 18767 |
| 爱奇艺 | `iqiyi/capture_server.py` | 18766 |
| 虎牙 | `huya/capture_server.py` | 18768 |
| Reddit | `reddit/capture_server.py` | 18769 |
| YouTube | `youtube/capture_server.py` | 18770 |

本地导入诊断模块会自动填写接收地址；远程导入时，在 `collector` 参数填写自己的完整 HTTP/HTTPS 接收地址，默认 `off` 不上传记录。接收器的 `/status` 可查看状态。新记录保存在各应用的 `captures/`，目录在接收器启动时创建。

诊断采集脱敏结构或响应元数据，响应原样放行。完成后关闭诊断，再启用正式模块。GitHub 与 CDN 只提供文件下载，不能接收诊断上传。

## 目录

- `zhihu/`、`iqiyi/`、`huya/`、`reddit/`、`youtube/`：模块、JS、诊断接收器与说明。
- `qqmusic/`：QQ 音乐去广告模块与说明。
- `demo/`：简单模块、策略组覆写和 anti-AD 域名拦截脚本示例。
- `serve.py`：独立的本地下载服务。

## HTTPS 解密与证书固定

安装并信任 CA 证书后，App 仍可能通过证书或公钥固定拒绝代理解密。若开启模块后请求失败，且脚本没有执行记录，应先关闭对应模块恢复访问，再结合客户端日志判断。添加 MITM 主机名本身不能绕过证书固定。

模块只处理广告，不包含会员解锁或付费内容解锁。接口与 App 版本变化可能影响匹配和效果。
