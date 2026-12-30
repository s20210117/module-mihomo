# QQ 音乐去广告

独立模块：[qqmusic-adblock.sgmodule](qqmusic-adblock.sgmodule)，版本 `1.0.0`。根据用户提供的 HTTP 记录处理广告配置、开屏模板、素材和广告上报；不修改或替换 [anti-AD 脚本](../demo/anti-ad.js)。

## 使用

在支持 Surge 风格模块、HTTPS 解密、URL 重写和 JavaScript 请求/响应接口的客户端中，导入本模块并启用。模块会自动下载 [qqmusic-adblock.js](qqmusic-adblock.js)，无需单独导入脚本；HTTPS 请求需要客户端能够正常解密。普通 Mihomo 和 FlClash 不能直接执行本模块。

本地服务已运行时，可通过 `/qqmusic/qqmusic-adblock.sgmodule` 导入。远程入口在文件推送到仓库后可用：[GitHub Raw](https://raw.githubusercontent.com/s20210117/module-mihomo/main/qqmusic/qqmusic-adblock.sgmodule)。

更新旧模块后，确认客户端已重新加载模块及其 JS。可开启模块参数 `debug`，日志将输出固定的处理结果，不记录账号、请求正文或完整 URL。

## 广告配置处理

- `tmead.y.qq.com/maproxy/getInfo`：在请求阶段返回 HTTP 200、`ret: 0` 及空的广告、负反馈和广告缓存列表，替代此前的 `reject-dict` 空字典回复。返回结构取自记录中已有的无广告成功响应，不读取或回传用户信息。
- `ad.tencentmusic.com/posconfig`：成功响应中存在 `pos.requestAd: true` 时，将广告请求开关改为 `false`。只替换布尔字面量，保留其他 JSON 文本及超大整数；结构不符或解析失败时原样放行。

`posconfig` 需要取得原始响应才能改写；如果域名已被 anti-AD 拒绝，网络层拦截继续生效。`getInfo` 的本地无广告回复不需要获取上游响应。

## 接口、模板与素材拒绝

| 范围 | 路径 |
| --- | --- |
| 腾讯音乐广告拉取 | `tmead.y.qq.com/maproxy/getPbCompressAd` |
| 广告 SDK 配置 | `ad.tencentmusic.com/config/uni`、`/sdk/config`、`/sdk/ad/strategies` |
| 腾讯音乐广告上报 | `tmead.y.qq.com/mareportsimp/ReportSimpleBatch`、`/mareportbatch/{reportBatchPb,reportPb,actionPb}`、`/mareport/report` |
| 腾讯广告 SDK | `us.l.qq.com/exapp`、`xs.gdt.qq.com/style_factory/{module_list,template_list}`、`tangram.e.qq.com/updateSetting` |
| 腾讯广告上报 | `sdkreport.e.qq.com/{link_event,monitor_report}`、`rpt.gdt.qq.com/{creative_view,monitor_report_process}`、`t.gdt.qq.com/conv/inner/api/conv`、`p.l.qq.com/p` |
| 腾讯广告图片素材 | `pgdt.gtimg.cn/141/<编号>/snscosdownload/SZ/reserved/` |
| 广告 SDK 模板 | `wallpaper-1258344696.file.myqcloud.com/hikari/template/<编号>_<时间>.json` |
| 开屏与广告交互素材 | `amsweb-cdn-gz-1258344696.file.myqcloud.com/ad_client/splash/`、`/video/splash/`、`/video/ad_profile_test/` |
| 腾讯音乐推广素材 | `adcdn6.tencentmusic.com/beta/test/` |

腾讯广告 SDK 的共享路径由本模块独立处理，无需依赖虎牙模块。Protobuf、模板和素材请求使用 `reject`；已知 JSON 上报接口使用 `reject-dict`。不使用 `reject-img` 透明图，也不整域封锁音乐业务或共用图片 CDN。

## 本轮核对结果

### 完整记录复核

随后完整处理两个会话共 5,466 条记录：混合会话 `session-20261226-094056` 有 4,654 条，QQ 音乐会话 `session-20261226-114910` 有 812 条。解码器已补上无帧头 Tars/JCE，以及缺少 `Content-Encoding` 但能完整解压并验证结构的 Brotli。两批分别识别出 95、261 份此类响应，不能继续把这些正文笼统称为不可读二进制。

QQ 音乐会话 seq 447 的 `QMABTCgi252.data.m_strategy` 确实包含开屏实验配置，但没有据此确认“App Store 组队上分”广告的下发来源或一个可直接关闭的总开关。`splashEnableScheme` 是带 `playSonglist`、`ADTAG` 条件的匹配表达式，不能当成广告提供商开关；`adPassId`、预加载与超时参数的业务含义也尚未确认，未据猜测改写。会员分支不作身份或权限改写。

同批 6 个 `QMYFAlertServiceCgi` 响应的 `ad.enabled` 已是 `false`；启动跳转 seq 63 的 `enable` 为 `0`，三个 `QMBannerConfigCgi` 的 `BannerInfo.IsShow` 已为 `false`，两份 `QMPROmgAdCgi` 的广告列表均为空。这些样本不能作为新增开屏拦截的依据。

两批共有 38 份 `getPbCompressAd` 响应；其字段 7 的 71 个 Base64/Base64url 成分已经标准解码并保存，内层仍未识别为已知格式，没有尝试自定义加密或签名处理。该接口目前已整条拒绝；离线读取其旧响应不能证明手机这次残留开屏来自它。

本次保留版本 `1.0.0` 及现有广告规则，没有为未确认字段增加业务域名解密或修改。新增证据提取脚本、运行方法及逐条结果见 [分析工具](../tools/README.md) 和 [开屏复核记录](../docs/qqmusic-splash-audit.md)。以下 604 条记录的数字是前一轮固定快照，保留用于说明当时规则变化。

### 前一轮规则回放

用户提供的 `clash-logs-2026-12-26-1146.log` 已记录本模块 15 次 URL 重写命中；用户同时反馈仍有开屏广告。因此旧版规则命中不能作为开屏已消失的证明。

新记录 `session-20261226-114910/requests.jsonl` 本轮固定读取 12,127,515 字节，共 604 条完整请求。旧规则匹配 57 次；更新后共处理 159 次，其中接口与素材拒绝 150 次、`getInfo` 本地回复 8 次、`posconfig` 响应改写 1 次，新增覆盖 102 次请求。

其中两条 `getInfo` 响应各包含 11 条推广，关联会员、活动落地页及 `adcdn6` 素材。其素材尺寸为 `1080×790`，没有开屏资源标记，尚不能据此认定它们就是残留开屏的来源。新记录还包含 24 份广告 SDK 模板、11 次开屏及广告交互素材请求，以及 11 次 `adcdn6` 推广素材请求；模板中可见 `SplashConfig`、`adData`、`rewardAd` 等结构。

请求脚本与配置改写已使用本批 HTTP 记录回放；路径边界、正常音乐接口放行、JSON 大整数文本保留和异常响应放行已核对。未创建测试文件。

## 效果边界

离线匹配与回放不等于手机端广告已消失。本轮更新仍需在手机上复测，不能保证移除全部开屏或原生页面占位。广告上报被拒绝也不等于广告画面已移除。

`u6.y.qq.com` 的响应现已识别出 JSON 和 Tars/JCE；部分请求仍声明未知的 `M-Encoding: m1`，这不影响独立分析对应响应。没有确认安全的开屏字段处理前，不封锁或改写整个业务入口。`api.tencentmusic.com/tme/trpc/proxy`、通用指标、崩溃上报、正常图片及音频请求不匹配本轮新增规则。

抓包中的成功响应不能单独证明当时的 anti-AD 状态。后续按实际页面效果与对应请求继续补充，不将残留开屏直接归因于本地缓存。
