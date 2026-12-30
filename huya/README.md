# 虎牙去广告 1.0.15

正式模块包含十一条精确域名规则、两条域名后缀规则，以及广告接口、开屏素材与九个已确认官方推广小窗的路径规则。正式模块没有外部 JS。

已知限制：用户复测 `1.0.18` 并回退本版后，冷启动没有开屏广告，但切后台再回前台仍会出现。此前单次开屏成功不能代表回前台场景也已覆盖。更新抓包已确认腾讯 `/exapp` 实际广告列表及对应曝光请求，这些入口均被本版既有规则覆盖；导出数据本身不能证明当时请求经过了同一套生效规则。回前台开屏尚未确认修复，详见 [回前台开屏核对](../docs/huya-popup-audit.md)。

最新 HTTP 导出进一步确认：两次“未发起请求闪屏”的原因分别是 `hasLaunchingHandler`、`enterForgroundCheckTime`，随后 10:44:40 明确记录展示 `success`。对应调用的埋点标记为 `schema=hysignal`、`dataType=wup`、`path=mobileui/getMSplash`；这不是已捕获的 HTTP URL 或原始 RPC 响应，不能据此直接补一条 HTTPS URL 拒绝规则。该调用与实际网络拦截之间的对应仍待确认。

更新后的固定快照共 2,121 条记录，止于 11:36:50；11:28、11:33 有展示成功，11:31 则为 `displayViewCreateFail`。同期六份腾讯广告响应共 18 个条目，其中 14 个明确非空、4 个空条目。分析已保存的正文不依赖 VPN 诊断；解码、曝光参数关联和规则覆盖结果均可通过仓库内工具复现。

后续控制器现场复现已确认：内核为规则模式、TUN 启用，日志中 `us.l.qq.com` 实际出现 3 次 REJECT，用户仍看到广告。该结果排除了这条域名拒绝规则未加载的简单解释；残留来源仍待区分，不能仅凭此确定为缓存，也不能据共用 WUP 连接直连就整域封锁。

1.0.15 补充以下广告上报路径；在本次 9 个会话、7,801 条混合 HTTP 记录中，新覆盖 27 次请求：

| 路径 | 请求数 |
| --- | ---: |
| `rpt.gdt.qq.com/monitor_report_process` | 2 |
| `v.gdt.qq.com/gdt_stats.fcg` | 10 |
| `vr.gdt.qq.com/gdt_stats.fcg` | 2 |
| `p.l.qq.com/p` | 6 |
| `log-api.pangolin-sdk-toutiao-b.com/service/2/app_log/` | 7 |

腾讯广告素材的路径规则同时覆盖 `.jpeg` 与 `.mp4`，作为已有域名规则的补充。新增上报规则限定具体路径，并同步配置对应主机。混合记录包含其他应用及共享广告 SDK，请求数不能全部归因于虎牙；离线匹配也不代表手机已实际拦截。完整核对见 [HTTP 记录核对](../docs/http-audit-2026-12-25.md)。

1.0.14 补充腾讯广告曝光和 SDK 上报的精确路径拦截，同时添加两个主机的 HTTP 处理与 HTTPS 解密配置：

| 路径 | 本次记录中的请求数 |
| --- | ---: |
| `rpt.gdt.qq.com/creative_view` | 6 |
| `sdkreport.e.qq.com/link_event` | 5 |
| `sdkreport.e.qq.com/monitor_report` | 2 |

这三条路径由两条 URL 重写规则处理，均返回 `reject-dict`；覆盖可选尾斜杠和查询参数。在 `session-20261224-171359` 的 1,612 条 HTTP 记录中，离线匹配数由 71 条增加到 84 条。此次新增的是广告上报拦截，实际效果仍需手机复测。

1.0.13 根据 `session-20261224-171359` 导出的 1,612 条 HTTP 记录，新增穿山甲备用域名 `api-access.pangolin-sdk-toutiao-b.com`，并将 `/api/ad/union/` 路径规则扩展到该主机。本次记录中该域名两次返回 `/api/ad/union/sdk/settings/` 配置；更新后，当前规则在这批记录中的离线匹配数由 69 条增加到 71 条，实际拦截效果仍需手机复测。

同批记录里的集卡、福袋和抽奖小程序属于直播互动页面，尚无证据将其整体归为广告，因此未作为默认广告域名封锁。

1.0.12 根据 2026-12-24 导出的 HTTP 请求与响应记录补充：

- 腾讯广告素材域名 `adsmind.gdtimg.com` 及其 `/ads_svp_video__*.mp4` 路径。本次记录中的 15 个不同视频素材路径，均能在 `us.l.qq.com/exapp` 的广告响应里找到对应引用，共出现 29 次素材请求。
- 穿山甲备用域名 `api-access.pangolin-sdk-toutiao1.com`，本次记录包含 9 次 `/api/ad/union/sdk/stats/batch/` 请求，其中 8 次有响应。两个已知穿山甲入口同时增加 `/api/ad/union/` 路径拦截，覆盖广告配置及上报。
- 对 `sf6-fe-tos.pglstatp-toutiao.com` 仅按 `/obj/ad-pattern/` 路径过滤，本次记录中该路径用于广告渲染配置。
- 以下四个活动小窗，按完整页面路径追加到既有规则：

  | 页面路径 | 响应中的页面标题 |
  | --- | --- |
  | `zt.huya.com/9129ec5e/mobile/index.html` | 心动圣诞夜-竖屏小窗 |
  | `zt.huya.com/c85ec85d/mobile/index.html` | 心动圣诞夜-横屏小窗 |
  | `zt.huya.com/894c9427/mobile/index.html` | 星云秀动荣耀榜新-竖屏小窗 |
  | `zt.huya.com/ea37ef23/mobile/index.html` | 星云秀动荣耀榜新-横屏小窗 |

新增规则已通过导出记录的离线匹配检查，实际隐藏效果仍需在手机上启用正式模块后复测。

1.0.11 对腾讯广告接口 `us.l.qq.com/exapp` 增加 URL 级拦截与对应的 HTTPS 解密主机，补充原有域名规则。2026-12-14 的手机诊断记录确认该接口返回了 `app_download_info`、`popup_poster_info` 等下载广告及弹窗展示字段；尚需在关闭诊断、启用正式模块后复测「主播优选」卡片。另按精确路径过滤了同次记录中的「26年度总决选」推广小窗 `zt.huya.com/92ce0189/mobile/index.html`。

不拦截承载正常播放的 WUP、HTTPDNS 或 P2P 主机，也不整域封锁 `huya.com` 或 `msstatic.com`。原有本地广告缓存可能在阻止新素材下载后继续展示，网络模块不能直接删除 App 沙盒缓存。

直播画面内由主播叠加的优惠券、口播和推广文字属于视频内容，无法通过这些接口规则单独移除。

规则参考 [fmz200 HuyaLive.sgmodule](https://github.com/fmz200/wool_scripts/blob/main/Surge/module/split/partH/HuyaLive.sgmodule)与 [blackmatrix7 AdvertisingLite](https://github.com/blackmatrix7/ios_rule_script/blob/master/rewrite/Surge/AdvertisingLite/AdvertisingLite.sgmodule)，并结合已有诊断记录收窄。

## 导入与使用

- [正式模块](https://raw.githubusercontent.com/s20210117/module-mihomo/main/huya/huya-adblock.sgmodule)
- [抓广告诊断](https://raw.githubusercontent.com/s20210117/module-mihomo/main/huya/huya-capture.sgmodule)

在 Clash-Client 的模块列表导入正式模块，开启 HTTPS 解密并信任对应证书，再完全退出 虎牙 后重新打开。

## 回前台路径诊断

### HTTPDNS 路径对照（未解决，停止使用）

现场已确认 `us.l.qq.com` 拒绝命中、Wi-Fi 配置代理关闭，用户清理虎牙缓存后仍有广告。随后对 `http://cdn.wup.huya.com:80/launch/queryHttpDns` 做独立路径拒绝验证，用户反馈仍有广告。请关闭并移除这份验证模块；文件仅保留作复盘。

该路径也出现在 [fmz200 HuyaLive.sgmodule](https://github.com/fmz200/wool_scripts/blob/main/Surge/module/split/partH/HuyaLive.sgmodule) 中，但抓包及网页 SDK 表明它具有域名解析用途，尚不能当作广告专用接口。本轮没有观察到解决开屏的效果，不再继续推荐导入。

后续按整轮 HTTP 导出统一关联广告下发、素材与上报，不要求逐条截图、记品牌或描述广告。现有数据已通过批量工具扫描 4 个会话、9,877 条记录，其中按请求包名识别出 21 份虎牙腾讯广告响应。现有导出止于 11:43:17，较晚复测仍需同一轮的请求/响应记录，不能用旧素材替代当次来源。

针对“冷启动没有开屏、切后台再回来有广告”，提供独立的 [路径诊断模块](huya-startup-capture.sgmodule) 与 [脚本](huya-startup-capture.js)。此模块应与正式去广告模块同时开启，使用方式与下面旧版“抓广告诊断”不同。

本地服务运行时，从 `/huya/huya-startup-capture.sgmodule` 导入，脚本会自动下载。`1.0.3` 的脚本地址附带 `v=1.0.3` 参数，便于更新时获取对应脚本。打开虎牙后切到后台，再回前台复现广告；随后导出客户端日志，查找 `[虎牙回前台诊断]` 和 `[虎牙HTTPDNS诊断]`。完成后关闭这个诊断模块。

当前诊断 `1.0.3` 记录 `cdn.wup.huya.com`、`livewebbs2.msstatic.com`、`qn-livewebbs2pcdn.msstatic.com` 的 HTTP 80 路径，并额外检查 `POST http://cdn.wup.huya.com/launch/queryHttpDns` 的正文。路径日志记录方法、协议、主机、脱敏路径、查询参数名及响应状态；HTTPDNS 日志只输出长度、格式候选、扫描状态、固定字段名和 `getMSplash`、`mobileui/getMSplash`、`mobileui`、`queryHttpDns` 四个已知标记。Cookie、账号、正文原文、任意字段值和原始请求头均不输出。

现场限制：11:17 日志确认 8 次 HTTPDNS 请求均因 gzip 编码被客户端在执行脚本前跳过，没有产生正文诊断。日志中的 `body skipped … (gzip); script huya-startup-httpdns-request not run` 表示没有取得正文。现有客户端请求处理流程不向该脚本提供压缩正文，JS 解压逻辑无法弥补这一层；相同条件下无需反复重测。详见 [现场核对](../docs/huya-popup-audit.md#1117-现场日志gzip-请求在脚本前被跳过)。

正文钩子的 `max-size` 为 256 KiB，超过客户端上限时可能跳过钩子；脚本最多扫描前 64 KiB，字符串兼容输入最多扫描 65,536 个字符。完整范围内尝试 JSON 和表单结构，识别 JSON 转义、表单百分号编码后的固定标记；未知二进制只扫描字面标记。声明压缩或具有已知压缩头特征的正文标记为 `encoded-body`，不在客户端解压；缺少正文、格式不支持或扫描达到上限会单独标记。`body_completeness=unknown` 表示脚本无法确认采集完整性，`length_mismatch` 只是与 Content-Length 的差异，不能直接当作截断证明。

`mobileui`、`queryHttpDns` 是通用线索；即使找到 `getMSplash`，也只证明正文包含该标记，仍需判断请求是否混合其他业务。未找到标记也不能排除关联。当前尚无该接口的现场正文样本，不能预先宣称已精确识别开屏。请求与响应均通过 `$done({})` 放行。

`1.0.1` 曾尝试观察 `cdn.wup.huya.com` 的 HTTPS。10:38 现场日志确认 App 拒绝诊断证书，客户端怀疑证书固定并改为原样转发，因此从 `1.0.2` 起撤回该尝试。已有旧版应关闭或更新。诊断本身不移除广告。

## 抓广告诊断

关闭正式模块，启用诊断模块。在仓库根目录运行：

```sh
python3 -B -u huya/capture_server.py
```

接收端口为 `18768`。本地下载自动填写 `collector`；GitHub 导入时，在参数中填写自己的完整接收地址，默认 `off` 不上传记录。记录保存在 `huya/captures/`，新目录在接收器启动时创建。

重开 App 并触发残留广告。诊断只上传脱敏字段结构、广告标记或响应元数据，响应原样放行。完成后关闭诊断，再启用正式模块；诊断期间广告可能正常出现。

诊断 1.0.8 增加了 2026-12-14 USB 抓包发现的两个扩展页面入口 `y2261a742d6a43b3-i5yf56tp.ext.huya.com` 和 `f38fbccbe9d6e02b-7q5dta52.ext.huya.com`。它们仅加入诊断范围，尚未确认为广告。USB 抓包可按进程区分虎牙流量，但 HTTPS 正文仍然加密；定位具体推广内容需要解密后的接口记录。使用新版诊断时，应同步更新并重新启动接收器。
