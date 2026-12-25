# HTTP 记录核对（2026-12-25）

本次读取用户已导出的 9 个会话中的 `requests.jsonl`，以读取时的文件大小为边界，共核对 7,801 条完整 HTTP 记录。正文按 Base64、HTTP 内容编码依次还原，再按 JSON、文本或 Protobuf 分析。本记录只保留接口、字段名和汇总数字。

## 规则覆盖变化

下表将每个模块分别应用到同一份混合记录，对比本次修改前后的域名与拒绝路径匹配数。共享广告 SDK 可能被多个模块覆盖，因此各行不能相加，也不能将某行全部请求归因于该应用。响应脚本的处理次数另列。

| 模块 | 修改前 | 修改后 | 新覆盖请求数 |
| --- | ---: | ---: | ---: |
| 虎牙 1.0.14 → 1.0.15 | 219 | 246 | 27 |
| 知乎 1.0.22 → 1.0.23 | 31 | 106 | 75 |
| 爱奇艺 1.0.15 → 1.0.17 | 41 | 86 | 45 |
| Reddit 1.0.2 → 1.0.3 | 0 | 63 | 63 |
| YouTube 1.0.1 | 0 | 0 | 0 |

所有修改前已匹配的拒绝请求仍能匹配。表中 0 仅表示没有拒绝路径命中，不表示该模块没有响应过滤功能。

## 虎牙与共享广告 SDK

新增路径对应腾讯广告和穿山甲上报：

| 接口 | 请求数 |
| --- | ---: |
| `rpt.gdt.qq.com/monitor_report_process` | 2 |
| `v.gdt.qq.com/gdt_stats.fcg` | 10 |
| `vr.gdt.qq.com/gdt_stats.fcg` | 2 |
| `p.l.qq.com/p` | 6 |
| `log-api.pangolin-sdk-toutiao-b.com/service/2/app_log/` | 7 |

腾讯广告素材路径扩展到 `.jpeg`，这些素材已有域名规则覆盖，因此没有重复计入新增数。本次没有增加整域拒绝规则，已确认的直播互动页面继续保留。

## 知乎

新增广告追踪路径的 74 次请求分别为：

| `sugar.zhihu.com` 路径 | 请求数 |
| --- | ---: |
| `/plutus_adreaper` | 21 |
| `/plutus_adreaper/ad_adx_log` | 2 |
| `/glory_adreaper/glory_log` | 20 |
| `/ad-track/zplus_log` | 16 |
| `/ad-track/customization` | 13 |
| `/ad-track/dream_third` | 2 |

另外新增 `zhstatic.zhihu.com/brand-ad/image/` 素材过滤，记录中有 1 次请求。`sugar.zhihu.com/check_health` 的 2 次请求不匹配新增拒绝规则。

响应处理新增 `/simple-next-render` 的 `data` 列表和 `/next-content-render` 的 `segments` 广告卡过滤。共回放 80 条匹配响应，14 条被修改：回答信息流 8 条、推荐 3 条、`/next-render` 3 条。新增接口的 3 条真实样本没有明确广告，均保留原文；不能将这 14 条改写归功于新增接口。

同时用内存构造的混合内容核对新增路由：移除明确广告，保留普通文章、正文段落、打赏卡、未知卡片、分页信息及超大整数的原始数字文本。失败响应、错误方法、非 JSON 和损坏正文原样放行。

## 爱奇艺

新增 `msg.qy.net/act` 查询参数过滤，仅匹配 `ecscene`、`ecchannel` 或 `tradescene` 商城场景键，共 14 次。没有这些键的 `/act` 请求保留。

另外覆盖穿山甲 `/api/ad/union/` 广告配置、统计与设备评分路径，以及 SDK `/service/2/app_log/`。在混合记录中共新覆盖 31 次共享 SDK 请求，其中 7 次也被虎牙的新规则覆盖，不能据此认定这些请求都来自爱奇艺。

已有 Cupid 规则覆盖 `/track2` 的 24 次和 `/dsp_track3` 的 17 次请求。`msg.qy.net/scp2.gif` 的 65 次请求，以及 `ec.iqiyi.com/api/log`、`/api/log/resource` 的 5 次通用事件与性能记录，未新增拦截。

响应 JS 未修改。本批记录没有命中其 JSON 处理入口，无法据此验证页面改写或视频去广告效果。

## Reddit

新增 `alb.reddit.com/i.gif` 的 20 次广告像素请求和 `pi.reddit.com/v4/p` 的 43 次广告标识上报。广告像素同时出现在 GraphQL `AdEvent` 对象中，共有 247 次引用；上报表单包含 `request_apple_ios_aid`、`platform_device_id` 等字段，不记录字段值。

广告响应还引用 DoubleClick `/ddm/trackimp/`、`/ddm/trackclk/`，以及 Kochava `/track/impression`、`/v1/cpi/click`。据此补充精确回调路径，但本批记录没有这些第三方路径的实际出站请求，不能计入已观察到的拦截数。

现有响应 JS 回放 204 条 GraphQL 响应，16 条移除了广告；其中一条两段 `multipart/mixed` 冷启动响应成功合并并移除 2 条信息流广告。认证、设备证明、正常 GraphQL 和未识别的 `/v2p` 二进制请求未纳入新增拒绝路径。

## YouTube

本批记录含 27 条 YouTube API 响应：`browse` 8 条、`next` 2 条、`player` 4 条、`reel_watch_sequence` 2 条、`reel_item_watch` 6 条、`log_event` 4 条、`mdx/handoff` 1 条。

其中 16 条属于正式模块已覆盖接口，离线回放未发现过滤器可识别的广告，均保留原文。普通 QoE 播放统计的 3 次请求，以及通用 `log_event`，没有广告专用证据，未新增拦截。Protobuf 中出现广告模板名称不足以证明当前响应包含广告，未据此删除字段，也未将未确认的 `reel_item_watch` 结构当作播放器消息处理。

模块与 JS 均维持 1.0.1。记录中播放器接口返回 HTTP 200，也不能单独证明手机能播放或广告已被移除。

## 校验与使用范围

已核对模块正则语法、新增路径及其查询边界、对应处理主机，检查普通内容、认证和非目标路径不会被新增拒绝规则命中。知乎脚本语法检查及真实响应回放通过，Reddit 与 YouTube 回放没有执行异常。

上述结论限于这批导出的 HTTP 数据。HTTPS 连接建立、客户端脚本运行和手机实际播放不由离线回放验证；新增上报过滤也不等于界面中的全部广告都会消失。更新模块后仍需在手机上检查正常浏览和播放。
