# HTTP 记录核对（2026-12-26）

分析用户提供的 `session-20261226-094056/requests.jsonl`，读取时固定文件边界为 114,256,122 字节，共 4,654 条完整 HTTP 记录。根据 HTTP 内容编码处理 Base64 正文、gzip、deflate、br 等格式；仅保存接口与字段结构统计，不公开原始正文、账号、Cookie 或查询参数值。

本轮按现有记录完善已确认的广告与上报路径，不继续追查爱奇艺横幅配置。五个既有模块核对完成后，针对用户反馈的 QQ 音乐残留开屏另补独立接口模块，见下文；anti-AD 覆写脚本不变。

## 请求覆盖变化

将每个模块分别应用到同一份混合记录，对比修改前后的域名及拒绝路径匹配数。共享广告 SDK 可能被多个模块覆盖，因此各行总数不能相加，也不能据此将某模块匹配的全部请求归因于对应 App。

| 模块 | 修改前 | 修改后 | 新覆盖请求数 |
| --- | ---: | ---: | ---: |
| 虎牙 1.0.15 → 1.0.16 | 281 | 288 | 7 |
| 知乎 1.0.23 → 1.0.24 | 67 | 73 | 6 |
| 爱奇艺 1.0.18 → 1.0.20 | 110 | 112 | 2 |
| Reddit 1.0.3 → 1.0.4 | 23 | 29 | 6 |
| YouTube 1.0.1 | 0 | 0 | 0 |

新增的四组路径对应不同请求，共新覆盖 21 次请求。原有已匹配请求均仍能匹配，没有扩大整域拒绝规则。

## 虎牙

新增穿山甲广告素材的路径过滤，7 次请求的 User-Agent 均指向虎牙：

| 主机及路径 | 请求数 |
| --- | ---: |
| `p3-be-pack-sign.pglstatp-toutiao.com/ad.union.api/` | 4 |
| `p3-be-pack-sign.pglstatp-toutiao.com/ad-app-package/` | 1 |
| `p26-be-pack-sign.pglstatp-toutiao.com/tos-cn-i-sd07hgqsbj/` 下已确认的单个素材 | 2 |

`p26` 仅匹配这次确认的素材 ID 及其渲染变体。没有按整个存储目录、整个图片 CDN 或客户端全部请求进行拦截。

记录中的 `metric.huya.com`、`ylog.huya.com`、`statwup.huya.com` 包含通用指标或日志，缺少广告专用证据；“守护幸运抽”等直播互动页面也不作为广告整页封锁。用户此前反馈开屏广告已消失，无法据此确定某一条规则是唯一原因，也不能当作本次新增路径的手机验证。

## 知乎

新增 `sugar.zhihu.com/ad-track/adx_log`，覆盖 5 次广告追踪请求，响应为图片类型；原有 `ad-track/zplus_log` 等追踪路径继续保留。健康检查 `/check_health` 的 4 次请求不匹配拒绝规则。

新增 `p66-ad.adkwai.com/bs2/adUnionVideo/` 素材路径，覆盖 1 次请求。该主机被知乎 `/commercial_api/real_time_launch_v2` 广告响应明确引用，属于已确认的广告素材关联。

既有响应脚本回放 38 条成功响应，7 条被修改：推荐 4 条、`/next-render` 2 条、搜索建议 1 条。修改后的 JSON 中没有残留本轮扫描器识别的明确广告标记。该扫描只识别既定字段，不证明覆盖全部广告结构。

`/v3/config` 中的 `config.sentry_conf.team_sample.ad` 是采样配置，不能仅凭字段名将其判为广告内容，未增加过滤。通用日志与未知响应结构也维持原有处理方式。

## 爱奇艺

新增 `opadlink.com/ad/impress/<活动标识>`，覆盖 2 次广告曝光请求。其 User-Agent 指向爱奇艺，查询字段包含 `ad_account_id`、`ad_cid`、`ad_gid`、`ad_aid`、`ad_ts` 等广告标识；未记录字段值。

只新增该曝光路径与对应处理主机，响应脚本和导航过滤逻辑未修改。

## Reddit

新增以下广告归因 SDK 的精确请求路径，User-Agent 均指向 Reddit，每类路径各观察到 1 次：

- `muf.app-ads-services.com/muf/psm/config`
- `muf.app-ads-services.com/muf/psm/groupids`
- `odf.app-ads-services.com/odf/config`
- `odm.app-ads-services.com/odm/config`
- `odm.app-ads-services.com/odm/psm`
- `odm.app-ads-services.com/odm/validate`

模块仅拒绝这些广告归因 SDK 的配置与测量请求，不解析其内部协议。正常 GraphQL、认证与设备证明请求不匹配新增拒绝路径。

既有响应脚本回放 84 条 GraphQL 成功响应，8 条被过滤，无执行异常。`w3-reporting.reddit.com/reports` 的 29 次请求中包含 334 条计数器、直方图指标，未见广告专用标记，因此不封锁整个指标入口。

## QQ 音乐开屏接口补充

用户确认 anti-AD 已开启，仍出现第三方广告以及会员、专辑、活动宣传。另提供 [QQ 音乐去广告 1.0.0](../qqmusic/README.md)，独立于 anti-AD，不改动原有覆写脚本。

新增接口规则在本批记录中匹配 82 次腾讯音乐广告请求：`getPbCompressAd` 20 次、`getInfo` 7 次、广告 SDK 配置与策略 7 次、`ReportSimpleBatch` 37 次、`reportBatchPb` 7 次、`actionPb` 4 次；均观察到 HTTP 200。另匹配共享腾讯广告入口 `us.l.qq.com/exapp` 12 次，不能将这 12 次全部归为 QQ 音乐。

这些统计是首批记录的离线 URL 匹配，不能从中推断当时的 anti-AD 状态或客户端运行模式，也不能认定命中条数等于开屏移除次数。

随后用户提供 `clash-logs-2026-12-26-1146.log`：本模块已经有 15 次 URL 重写命中，但仍有开屏。重新提供的 `session-20261226-114910/requests.jsonl` 固定读取 12,127,515 字节，共 604 条完整 HTTP 记录，补充如下：

- `getInfo` 从空字典拒绝改为请求阶段返回无广告成功结果。8 次请求中，两条原始响应各含 11 条会员、活动等推广；素材尺寸 `1080×790`，未据此归因为开屏。
- `/posconfig` 响应中已确认存在 `pos.requestAd: true`，改为 `false`，其余 JSON 原文保留。新增拒绝 `/sdk/config` 和 `/mareportbatch/reportPb`。
- 补充 24 次 Hikari 广告 SDK 模板、11 次开屏及广告交互素材、11 次 `adcdn6` 推广素材及 11 次腾讯广告图片请求。
- 补充腾讯广告 SDK 配置与上报，使 QQ 音乐模块无需依赖虎牙模块处理这些共享路径。

新版在这 604 条记录中匹配接口与素材拒绝 150 次、请求脚本 8 次、响应脚本 1 次，共 159 次；旧规则为 57 次，新增覆盖 102 次。实际响应回放确认 `posconfig` 开关关闭，无广告回复不携带推广列表；同时核对正常音乐与音频路径放行、大整数文本保留及异常响应放行。没有创建测试文件。模块版本按用户要求保持 `1.0.0`，anti-AD 脚本不变。

上述为离线验证，本轮更新后的手机效果仍需复测；未封锁 `u6.y.qq.com` 业务入口、`api.tencentmusic.com/tme/trpc/proxy`、正常封面或音频主机。完整范围见 [QQ 音乐说明](../qqmusic/README.md)。

## YouTube 与其他流量

本批未观察到 YouTube 请求，没有增加该模块的规则或效果结论。

共享广告 CDN 的 `pgdt.ugdtimg.com` 只观察到一条素材请求，尚未明确归属或关联到已确认的响应，本轮未据此扩大某个 App 的规则。

## 校验范围

全部模块正则可编译；新增目标、可选尾斜杠与查询参数边界、相似路径的放行行为、对应处理主机配置均已核对。知乎与 Reddit 使用真实响应回放，返回过程无执行异常。本轮没有修改响应 JS，也没有创建测试文件。

上述为离线匹配与回放结果。新增路径的实际手机拦截和页面效果仍需复测。anti-AD 已收录部分共享广告 SDK 或素材域名，使用该规则集时可能先在域名层拦截；应用模块保留独立的路径匹配能力。
