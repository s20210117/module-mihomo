# 虎牙营销小窗核对

## 继续使用已有开屏记录反查来源

用户指出以前的记录已经有开屏广告。文件的最后更新时间只限制证据的时间范围，不应被当成停止分析旧样本、要求用户重新证明广告存在的理由。继续使用已保存的成功展示及选中记录反查，无需先提供品牌、逐条截图或等待新抓包。

批量工具已进一步解析 `splash_info`，区分 `splash_info_list` 候选列表和单条 descriptor，并保留外层明确的 `ad_source`。四个会话的原始记录中，单条 `state/select_splash` 包含 44 条 `ams` 标记、1 条 `huya` 标记；`PageView/SplashScreen` 外层包含 23 条 `ams`、1 条 `huya`。这些含历史及重复上报，不等于不同广告数或展示次数。

明确的历史样本是 `session-20261226-094056` 的 seq 419、entry 280，事件时间北京时间 2026-12-25 18:24:05.476：`PageView/SplashScreen` 外层 `ad_source=huya`，候选中有 `ad_id=17517、is_ams=0、is_treaty=1`。同一候选列表同时包含 `ams` 项，不能把候选全部当作实际展示，也不能只按 `us.l.qq.com` 一种接口解释所有来源。

当前未观察到同一关联组内明确的 `ams → huya` 选中切换，因此不将“联盟失败后切到自有广告”当作已经证实的回退机制。平台 `ad_id/adinfo_id` 与 SDK 响应中的广告位字段也不按名称相近就直接对应。已有展示证据继续有效，原始信令响应的关联仍待完成，尚未产生可确认的开屏修复。

结构化证据保存在各会话 `decoded/huya-startup-review/index.json` 的 `selection_events`；批量总报告也记录了来源统计。

## 统一批处理，不要求按广告描述

用户明确反馈广告很多，无法逐个说明。后续取消逐条截图、品牌或文案说明要求，按完整会话的请求、响应、素材引用与曝光参数统一关联。新增 [batch_huya_ad_review.py](../tools/batch_huya_ad_review.py)，对多个已解码索引运行模块匹配与广告引用分析，单次生成总清单，不需要人工逐条提供广告描述。

本轮批量读取 4 个会话、9,877 条记录，识别出 22 份腾讯广告响应。其中 `c_pkgname=com.yy.kiwi` 的虎牙响应为 21 份，包含 29 个明确非空条目、18 个空条目；另有 1 份 `com.tencent.QQMusic` 响应，包含 2 个非空、2 个空条目。这些是响应条目数量，包含重复下发和历史记录，不等于展示次数或不同广告数。

引用分析覆盖整个广告对象中的 URL，将素材、上报、跳转及未分类引用分别列出，并用请求参数与时间顺序对应到实际请求。8 条未命中当前虎牙模块的已观察引用均为商品素材，涉及 `product-files.pupumall.com` 和 `pcm-30170.picsz.qpic.cn`；不能将这种商家资源直接当作遗漏的广告下发入口，也不自动整域封锁。

总清单位于 `huya/captures/decoded/batch-ad-inventory.json`，各会话明细为 `decoded/huya-ad-batch-review.json`。已有数据仍止于 11:43:17，但其中已确认的开屏记录继续用于定位；若后续有新的整轮 HTTP 导出，再增量补充，而不是逐条要求广告截图。批处理完成不代表回前台开屏已修复。

## HTTPDNS 路径对照：用户复测仍有广告，停止使用

用户反馈启用该验证后仍有广告。本项没有取得解决开屏的结果，已要求关闭验证模块，README 与模块说明也已标记停止使用。没有该轮新增的完整模块日志，不能把这次反馈扩展为 HTTPDNS 在所有情况下都无关联；也不能据此继续封锁整个 WUP 服务。

当前本地 HTTP JSONL 最后记录仍为 11:43:17.557957，最近的导出客户端日志仍止于 11:17，均不包含这轮路径验证的完整请求/响应和重写执行记录。实时内核窗口另已证明域名 REJECT 实际执行，但尚不能确定用户当前看到的广告与哪份响应/素材对应。后续以同一轮完整 HTTP 导出做批量关联，不再要求用户逐个提供品牌或截图。

用户确认 Wi-Fi“配置代理”为关闭；按要求清理虎牙缓存、退出重开并回前台后，仍反馈有广告。不能再把暂停抓包代理或重复清理普通缓存当作待执行步骤；App 内“清理缓存”究竟包含哪些 SDK 存储也未经确认，不能据此推断所有缓存都已消除。

离线数据另已读至前 64,339,352 字节、2,653 条记录，最新请求为北京时间 11:43:17.557957。六份 `/exapp` 请求的表单 `ext.req` 均明确给出 `c_pkgname=com.yy.kiwi`、`warm_boot=true`；seq 1556/1786/1841 的 `prld=0`，seq 1675/1827/2052 的 `prld=1`。这些是实际请求参数，原值随广告关联报告保存，不根据数字自行定义其行为。新增部分没有增加这六份之外的 SDK 广告响应，阶段提取累计 46 条、调用埋点 4 条。

重新核对 [fmz200 当前虎牙规则](https://github.com/fmz200/wool_scripts/blob/main/Surge/module/split/partH/HuyaLive.sgmodule)，其中有 `/launch/queryHttpDns` 拒绝。该路径在本项目的 HTTP 80 现场日志中已确认，且当前仍被原样放行；网页 SDK 的 `QueryHttpDnsReq/QueryHttpDnsRsp` 也表明它用于域名解析，不能据参考规则就称其为广告专用。

当时新增独立 [HTTPDNS 路径验证模块](../huya/huya-httpdns-probe.sgmodule) `1.0.0`，只拒绝 `http://cdn.wup.huya.com` 标准 80 端口上该完整路径，兼容可选尾斜杠和查询参数。它不读取正文，避开了客户端 gzip 正文钩子不可执行的诊断限制，没有调整证书验证；后续结果已在本节开头更新。

该验证未采用为默认规则，也不继续扩展拒绝范围。控制器 CLI 不支持远程移除模块，需要用户在客户端关闭或删除这份验证。

## 控制器现场复现：域名拒绝确实执行，仍有广告

用户更新控制器地址后，按截图中与原记录一致的证书指纹连接成功。iOS 内核为 `1.19.35`，运行模式 `rule`、TUN 启用。策略组“上网模式”选择 DIRECT 不等同于内核的 direct 模式，不能仅根据组名推断广告规则全部失效。

实时 `rule match` 检查显示 `us.l.qq.com`、`pgdt.gtimg.cn`、`adsmind.gdtimg.com` 命中各自的 DOMAIN REJECT；`rpt.gdt.qq.com`、`p.l.qq.com` 则进入 MODULE-ENGINE。前者是当前规则命中预测，后者也不等同于已观察到 URL Rewrite 拒绝。

随后记录 120 秒内核日志，用户在该窗口按要求操作虎牙“切后台 → 回前台”，明确反馈广告出现。记录共 214 条 CLI 消息，其中实际观察到：

| 目标 | 内核动作 | 次数 |
| --- | --- | ---: |
| `us.l.qq.com:443` | REJECT | 3 |
| `cdn.wup.huya.com:443` | 上网模式[DIRECT] | 7 |
| `cdn.wup.huya.com:80` | MODULE-ENGINE | 11 |
| `rpt.gdt.qq.com:443`、`p.l.qq.com:443` | MODULE-ENGINE | 各 1 |

HTTP 80 还各有 11 条从 127.0.0.1 发起的上游 DIRECT 记录，是模块引擎的后续连接，不能与 TUN 入站的 11 条简单相加为 22 次业务请求。CLI 内核流没有绝对时间戳，报告保留原始行号，时间为 null，不补造事件时刻。流中也包含其他应用流量，未知 IP 连接不能直接归因于虎牙广告。

这轮已补齐“已知广告域名拒绝是否实际执行”的证据，不能再将问题简单归为该规则未加载。它仍不足以证明残留来自本地缓存，或证明共用 WUP 主机上的某个具体响应就是广告。下一步需排除抓包代理对实际路径的影响，再核对同一复现场景的广告来源；不因通用 WUP 连接 DIRECT 就整域拒绝。

原始内核流、汇总和规则命中结果保存于 `huya/captures/decoded/huya-runtime-live.jsonl`、`huya-runtime-live-summary.json`、`huya-runtime-rule-review.json`。[汇总工具](../tools/summarize_clash_log.py) 已支持 `clash-cli --json logs` 的封装和转义箭头；旧版三份日志的路由计数也已在内存中核对。

## 更新抓包：离线确认广告下发与曝光链路

用户补充抓包后，直接读取已保存的 HTTP 请求与响应，无须先修改 VPN 客户端。以下固定快照来自 `session-20261228-104027/requests.jsonl` 的前 54,869,822 字节，共 2,121 条记录，最新请求时间为北京时间 11:36:50.498。文件仍可能追加，后续字节不计入本节；正文解码无 Base64 失败，5 份正文有明确截断标记，另有未知结构，不能宣称全部正文已理解。

### 实际广告列表已经找到

这轮新增段里的六份 `us.l.qq.com/exapp` 响应均按 `Base64 → gzip → JSON` 解出。`data.*.list` 的条目数和 `is_empty` 必须分别统计，不能将空条目算作有效广告：

| seq | 请求时间（北京时间） | 列表条目 | 明确非空 | 明确空条目 |
| --- | --- | ---: | ---: | ---: |
| 1556 | 11:28:12.019 | 1 | 1 | 0 |
| 1675 | 11:28:24.174 | 3 | 2 | 1 |
| 1786 | 11:31:08.340 | 2 | 1 | 1 |
| 1827 | 11:31:20.462 | 5 | 4 | 1 |
| 1841 | 11:33:37.947 | 2 | 2 | 0 |
| 2052 | 11:33:50.018 | 5 | 4 | 1 |

seq 1556 的 `apurl` 参数与 seq 1566 的 `p.l.qq.com/p` 请求对应；其 `original_exposure_url` 中的 `viewid` 与 seq 1568、1569 的 `rpt.gdt.qq.com/creative_view` 对应。seq 1841 的广告列表也分别对应到 seq 1848 的 `/p` 和 seq 1850、1852 的 `/creative_view`。这些关联比较的是已有 URL 参数的实际值，报告只保存字段名和匹配序号，不输出参数值。较晚响应引用同一广告时，不将较早曝光归到较晚响应。

seq 1786、1827、2052 的广告图片 URL 分别对应到 seq 1789、1828/1830、2056 的 `pgdt.gtimg.cn` 素材请求。广告 `materials` 还引用了 seq 1823、1832 实际请求的 `product-files.pupumall.com` 商品图片。这个商家主机不是广告专用服务，不能据两张商品图整域封锁；图片关联也不代表已经找到原生开屏容器的删除方式。

### 拉取与展示结果需要分开

新增 `statwup` 正文按 `Base64 → gzip → WUP/Tars` 展开后，得到以下当次阶段：

| 事件时间（北京时间） | 源 seq | 原始结果 |
| --- | --- | --- |
| 11:28:12.374 | 1678 | `展示闪屏结果`，`splashshowresult=success` |
| 11:28:56.670 | 1778 | `未发起请求闪屏`，`reason=enterForgroundCheckTime` |
| 11:31:09.288 | 1825 | `展示闪屏结果`，`splashshowresult=displayViewCreateFail` |
| 11:33:38.321 | 2064 | `展示闪屏结果`，`splashshowresult=success` |

11:31 的广告列表已经返回，随后记录视图创建失败；不能把该次没有正常展示当成规则拦截成功。同批仍有 `hysignal / mobileui/getMSplash / wup` 性能埋点，原始 RPC 响应尚未对应。新解析的 `wsapi.huya.com` WUP 请求为 `huyaudbwebui/actionReport`，不是凭域名即可认定的开屏下发。

### 当前规则覆盖与交付结果

将相同 2,121 条记录离线应用到当前模块：六份 `/exapp` 均命中已有域名拒绝和 `reject-dict`；上述 `pgdt.gtimg.cn` 素材命中已有域名拒绝，两个曝光接口也命中原有路径拒绝。抓包中的 HTTP 200 能证明取得了广告正文，不能证明当时的请求经过了同一套生效规则。本批没有发现需要重复追加这些域名或接口的依据；也没有将商家商品图片整域封锁。回前台残留尚不能宣称修复。

分析代码保存在 [覆盖范围核对](../tools/inspect_huya_capture_coverage.py)、[广告下发关联](../tools/inspect_huya_ad_delivery.py)，沿用 [开屏阶段提取](../tools/inspect_huya_startup.py) 和 [模块回放](../tools/audit_http_modules.cjs)。结果分别位于 session 的 `decoded/huya-ad-delivery-review.json`、`decoded/huya-startup-review/index.json`、`decoded/huya-module-audit.json`；跨会话范围报告位于 `huya/captures/decoded/export-coverage-review.json`。范围工具可使用 `--decoded-snapshot` 与已完成解码的字节边界对齐，避免把正在追加的文件误当作整批已分析。

## 11:17 现场日志：gzip 请求在脚本前被跳过

新日志 `clash-logs-2026-12-28-1117.log` 共 18,511 行、1,417,641 字节，带绝对时间戳的记录覆盖北京时间 11:14:37.920–11:17:23.343。新增 HTTPDNS 钩子已匹配请求，但正文没有交给脚本：

| 证据 | 结果 |
| --- | --- |
| line 635、636、643、650、654、660、669、673 | 共 8 次 `body skipped … its encoding cannot be read here (gzip); script huya-startup-httpdns-request not run` |
| `[虎牙HTTPDNS诊断]` | 0 条，无法据此判断正文中是否存在 `getMSplash` |
| HTTPDNS 路径响应日志 | 8 条 `POST /launch/queryHttpDns`，状态均为 200；状态不代表正文已经读取或广告已拦截 |
| 其余路径日志 | 根路径 GET 两组请求/响应，功能图标 GET 一组请求/响应；总计 14 条路径日志 |
| 11:17:13–11:17:14 的 `p.l.qq.com/p`、`rpt.gdt.qq.com/creative_view` | 仍有原有规则拒绝命中，不能据此定位实际下发正文 |

核对客户端公开的 [ModuleExchange.swift](https://github.com/ProjectClash/Clash-Client/blob/main/apple/ClashClient/Extension/Module/ModuleExchange.swift#L957)：`prepareRequest` 在需要读取正文时，遇到 `Content-Encoding` 就记录 `.notDecodable`，随后原样流式转发。`requires-body` 脚本在该分支不会执行。`binary-body-mode=true` 只改变已传入正文的 JS 表示，不能改变这项前置检查；给 JS 增加 gzip 解压也无法处理尚未交给它的字节。客户端另有响应正文解压流程，不能将响应侧能力等同于请求侧能力。

上一轮内存回放验证了脚本接收正文后的行为，漏核对了客户端压缩请求的前置条件。因此 1.0.3 的现场正文识别未完成，当前日志不能证明 HTTPDNS 携带开屏方法，也不能据此生成拒绝规则。已有 HTTP 正文应优先离线解码；只有继续采用客户端正文诊断时，才需要补齐客户端的压缩请求支持。该诊断限制不妨碍分析已保存的抓包。

汇总工具现将这类记录单独写入 `httpdns_skips`，在 `httpdns_summary` 中区分 `records=0` 与 `engine_skipped_records=8`，并记录 gzip 原因；完整汇总保存于 `huya/captures/decoded/clash-log-20261228-1117-summary.json`。本次没有新增可确认的开屏修复。

## HTTPDNS 正文诊断 1.0.3

针对已观察到的 `POST /launch/queryHttpDns`，新增限定在 `cdn.wup.huya.com:80` 的请求正文钩子。普通路径请求钩子排除同一路径，避免同一请求重复匹配；该正文钩子也输出原有路径记录。其他方法只记路径，不读取正文内容。

客户端公开的 [ModuleScriptGlobals.swift](https://github.com/ProjectClash/Clash-Client/blob/main/apple/ClashClient/Sources/ConfigStore/ModuleScript/ModuleScriptGlobals.swift) 明确在请求阶段将 `requires-body=true` 的正文放到 `$request.body`；启用 `binary-body-mode=true` 时为 `Uint8Array`。本次按此接口读取，兼容 ArrayBuffer、带偏移的视图和字符串。

钩子最多接收 256 KiB，字节输入最多扫描前 64 KiB。日志 `[虎牙HTTPDNS诊断]` 只保留固定方法标记、白名单字段名、格式与长度；JSON 转义和表单百分号编码只在完整扫描范围内解析。压缩候选、正文缺失、格式不支持、扫描受限分别标记；未知二进制不判为加密。脚本无法确认正文完整性，Content-Length 差异也仅作为差异记录。

固定标记为 `mobileui/getMSplash`、`getMSplash`、`mobileui`、`queryHttpDns`。后两者不是广告专用标记；前两者命中也不能单独证明整条 HTTPDNS 请求仅用于广告。当前尚无该接口的现场正文样本，本次完成的是候选识别工具，是否包含开屏服务仍需复现后的记录确认。

[summarize_clash_log.py](../tools/summarize_clash_log.py) 新增 `httpdns_diagnostics` 和 `httpdns_summary`，兼容引号转义日志，白名单提取字段并统计扫描状态、标记及含开屏标记的记录数。原有路径汇总继续保留。

## 新 HTTP 导出确认：未触发与展示成功是两种状态

本轮核对用户提供的 `clash-logs-2026-12-28-1038.log`、补充运行文本，以及新发现的两份 HTTP JSONL。仅处理已经导出的正文，没有运行抓取程序、读取 PCAP/密钥日志或修改用户改动中的 `run.command`。

| 输入会话 | 固定读取字节数 | 完整 JSON 记录 | 明确截断的正文 |
| --- | ---: | ---: | ---: |
| `session-20261228-104027` | 34,980,658 | 1,223 | 3 |
| `session-20261226-131917` | 82,182,937 | 1,758 | 2 |

两份输入共 2,981 条记录，最外层 Base64 失败数均为 0；仍有未知结构和不完整正文，不能据此宣称全部协议均已理解。最新会话仍在追加，本节数量和结论以各 `decoded/summary.json` 的固定边界为准。

### 当次事件时间线

最新会话的 `statwup` Tars 日志可按已观察到的“事件名 / 事件时间 / 属性 list”结构展开。重点是独立事件时间，不是上报时间：

| 北京时间 | 源 seq | 原始阶段或控制字段 | 能确认什么 |
| --- | ---: | --- | --- |
| 10:41:05.731 | 176 | `未发起请求闪屏`，`details.reason=hasLaunchingHandler` | 该次没有进入开屏拉取，不能据无广告画面证明正式规则拦截成功 |
| 10:41:53.681 | 297 | `未发起请求闪屏`，`details.reason=enterForgroundCheckTime` | App 自己的前台检查条件影响是否发起；没有据字段名推断具体间隔秒数 |
| 10:44:40.019 | 1220 | `开始发起闪屏请求` | 后续确实进入了拉取流程 |
| 10:44:40.123 | 1220 | `api.tx_response_time`：`schema=hysignal`、`authority=""`、`path=mobileui/getMSplash`、`dataType=wup` | 这是信令/WUP 调用的性能埋点，不是已捕获的 HTTP URL 或响应正文 |
| 10:44:40.124–.125 | 1220 | `闪屏接口返回结果`，`isams="1"`、`isadmin="0"`、`splashadtype="6"` | 可确认所记录的来源标记和广告类型原值，未将数值 6 直接命名为某种广告 |
| 10:44:40.509 | 1220 | `展示闪屏结果`，`splashshowresult=success` | 有明确的当次成功展示记录，不再只依据旧截图或 SDK 曝光上报推测 |

另一个会话在 12 月 26 日 13:37:54 也记录了同样的 `hysignal` / `wup` 调用标签及展示 `success`。之前假设 `getMSplash` 会以普通 HTTPS 路径出现在 `cdn.wup.huya.com` 的方向需要修正：不能把性能埋点的 `path` 字段拼成 `https://cdn.wup.huya.com/mobileui/getMSplash`，也不能靠这个拼接 URL 宣称完成拦截。

这份证据支持的结论是：开屏是否出现受到 App 是否实际发起调用的影响；无广告的一次启动不一定是规则拦截成功。实际出现广告的一次走到了 WUP 调用与展示阶段，但在本次固定快照里尚未找到能与该调用对应的原始业务响应。当前不能用这些埋点替代响应，也不能按猜测删除字段或封锁承载其他业务的信令服务。

### 撤回 HTTPS 路径诊断

10:38 客户端日志的 line 364–383 记录 App 拒绝 `cdn.wup.huya.com` 的模块证书，错误为 `-9831: 未知证书颁发机构`；共 9 次 `clientRejected`。客户端提示 `pinning suspected`，并记录该主机后续 `relayed untouched`。这能解释为什么没有 HTTPS 路径，不足以单凭错误码确定证书固定的具体机制。

路径诊断已更新为 `1.0.2`，移除该主机的 MITM 和 HTTPS 脚本匹配，只保留 HTTP 80 原样记录。没有调整证书验证，也没有改动正式 1.0.15 或 anti-AD。已有 1.0.1 应关闭或更新，避免继续引入这一额外握手失败。

[inspect_huya_startup.py](../tools/inspect_huya_startup.py) 现同时输出 `funnel_events` 和 `api_events`，仅提取有限字段并对已观察到的两种跳过原因保留原值。最新会话提取 12 条阶段事件、1 条调用埋点；ylog 的 332 条去重开屏事件包含历史批量上报，不能把全部当作当次展示。结果位于各 session 的 `decoded/huya-startup-review/index.json`；10:38 客户端汇总位于 `huya/captures/decoded/clash-log-20261228-1038-summary.json`。这次完成了调用通道和阶段定位，尚未完成手机去广告修复。

## 路径诊断现场：2026-12-28 10:26–10:29

用户更新诊断后提供 `clash-logs-2026-12-28-1029.log`，17,705 行、1,265,045 字节，带绝对时间戳的记录覆盖北京时间 10:26:02.016–10:29:43.430。现场为 7 个模块、26 条脚本声明，较上一份日志恰好多出一个诊断模块与两条脚本；诊断正常执行，没有发现脚本异常或规则编译失败。

46 条路径诊断日志对应 23 次请求与 23 次响应，全部响应状态为 200：

| 主机 | 方法及路径 | 请求次数 | 可以确认的内容 |
| --- | --- | ---: | --- |
| `cdn.wup.huya.com` | `POST /launch/queryHttpDns` | 19 | 明文路径为域名解析入口，不能直接当成开屏接口拒绝 |
| `cdn.wup.huya.com` | `GET /` | 3 | 只确认根路径访问，没有读取正文或查询值，无法据此判断广告用途 |
| `livewebbs2.msstatic.com` | `GET /function_component/icon_:id_9347.png` | 1 | 属于功能组件图片路径，尚无开屏关联证据 |

同段日志仍有 `cdn.wup.huya.com:443` 的 17 次 DIRECT 连接，旧版诊断只接管 HTTP 80，不能从 HTTP 样本中没出现 `getMSplash` 推断 HTTPS 也没有该调用。两次重新加载后的正式规则仍有广告上报拒绝命中；回前台附近的曝光上报不提供实际广告下发的 HTTP 路径。

诊断升级为 `1.0.1`，仅为 `cdn.wup.huya.com` 增加正常受信证书条件下的 HTTPS 路径观察；两个素材主机仍只观察 HTTP 80。增加协议标记、查询参数名与固定已知方法提示，继续不记录参数值、请求头或正文，并保持 `$done({})` 原样放行。没有新增 HTTPDNS 拒绝、整个 WUP 拒绝或素材整域拒绝；正式去广告仍为 1.0.15。

汇总工具已支持将脚本输出还原为结构化 `path_diagnostics`，兼容日志对 JSON 引号的转义。可复现结果保存于 `huya/captures/decoded/clash-log-20261228-1029-summary.json`。升级后的脚本已离线检查 HTTP/HTTPS 范围、敏感值不输出、状态记录及异常原样放行，手机效果和剩余 HTTPS 路径仍需现场记录确认。

## 新现场日志：2026-12-28 10:13–10:16

输入为用户提供的 `clash-logs-2026-12-28-1016.log`，17,725 行、1,264,307 字节。带绝对时间戳的记录覆盖北京时间 10:13:08.769–10:16:45.568；其中 16,922 行 `go-phase` 是内核阶段/内存记录，没有 HTTP 路径，不能作为额外的请求正文。

| 现场证据 | 结论及边界 |
| --- | --- |
| line 749，10:13:33.615 | 6 个模块加载完成，65 条 URL 重写规则、24 条脚本声明，未报告规则编译失败 |
| line 780，10:15:31.955；line 782，10:16:35.417 | 空闲 60 秒释放规则后，回前台相关流量到来时重新加载；随后仍有拒绝命中，不能把空闲释放本身当作模块停用 |
| line 752，10:13:33.630 | `business.msstatic.com/dsp/public/sdkconfig.xml` 被虎牙规则拒绝，证明该条生效，不代表所有开屏通路都被覆盖 |
| line 187 等；line 675，10:16:35.591 | 腾讯广告 `us.l.qq.com` 共 6 次路由为 `REJECT`，回前台流量窗口也有命中 |
| line 761 等 | `rpt.gdt.qq.com/creative_view` 共 5 次被拒绝；SDK 继续尝试上报不等于广告拉取已被允许或 UI 已被移除 |
| line 791、794，10:16:35.701 / 10:16:39.157 | 同一个脱敏曝光标识先出现 `action=0`，后续上报 `time=3206`、`finish_type=14`；仅记录原值，不推断结束码的含义或与某张素材强行对应 |
| `cdn.wup.huya.com` | 21 次 HTTP 80、16 次 HTTPS 443 均走 DIRECT，只有连接主机与端口，没有方法、完整路径或业务方法名 |
| `livewebbs2.msstatic.com` | 3 次 HTTP 80、6 次 HTTPS 443 走 DIRECT；旧 HTTP 导出中此主机还承载头像、粉丝徽章和普通功能图标，不能整域视作开屏广告 |
| `qn-livewebbs2pcdn.msstatic.com` | 2 次 HTTPS 443 走 DIRECT，当前日志没有足够路径信息确认用途 |

本次没有发现“回前台后正式拒绝规则整体不再运行”的证据；广告接口、模板和上报命中也不能替代对实际下发路径的定位。当前仍缺连接与 HTTP 业务之间的对应，不能直接封锁整个 `cdn.wup.huya.com` 或共用素材主机，也没有依据将现象确定为缓存。

当时为补齐明文 HTTP 路径，新增独立 [回前台路径诊断模块](../huya/huya-startup-capture.sgmodule) `1.0.0` 与 [脚本](../huya/huya-startup-capture.js)。该版只追加三个已观察到主机的 `:80` HTTP 引擎入口，没有 `Rule`、没有 MITM，不读取正文或请求头；请求与响应均 `$done({})` 原样放行。端口限定语法已核对客户端公开的 [ModuleHostList.swift](https://github.com/ProjectClash/Clash-Client/blob/main/apple/ClashClient/Sources/ConfigStore/ModuleHostList.swift)。该版没有覆盖 HTTPS 443，后续按新现场日志升级为 1.0.1，当前范围见文首。脚本离线验证不能证明手机实际完成导入或记录。

可复现的日志汇总保存于 `huya/captures/decoded/clash-log-20261228-1016-summary.json`，由 [summarize_clash_log.py](../tools/summarize_clash_log.py) 生成。输出包含模块事件时间线、路由计数及首次/末次记录，不导出 URL 查询值。正式去广告仍为 1.0.15，anti-AD 未改；此次新增的是定位工具，尚不是开屏修复。

## 最新复测：后台回到前台时仍有开屏

用户进一步确认：`1.0.18` 仍有广告，回退 `1.0.15` 后也一样；完全启动时没有开屏，切后台再回虎牙时出现。本轮应定位回前台开屏，不能继续将一次冷启动成功当作开屏全面解决，也不能只用 1.0.17 的推广小窗回退解释这一现象。用户当前已回退至 1.0.15，以下早先“手机版本未确认”状态已被这次补充取代。

对旧 HTTP 导出记录重新按实际字节解析，`ylog.huya.com/m.gif` 的 6 份请求是 gzip 解压后的无帧头 Tars：tag 0 为元信息 struct，tag 1 为日志 list，日志条目是 string/string map。保守通用识别器之前将它们保留为未知正文；专用解析器完整消费全部字节，解析了 1,579 条日志，提取出 109 条去重的开屏相关事件、14 组关联链路，没有解析错误。

| 证据 | 实际含义 |
| --- | --- |
| `prepare_request_splash`、`request_splash_start`、`select_splash`、`display_splash`、`display_splash_result` | 可以区分准备、拉取、选择与展示阶段；仅拦截上报不等于阻止展示 |
| `start_mode` 同时存在 1 和 2 | App 存在不同启动分支；尚未用协议定义确认数字与冷/热启动的对应，保留原值 |
| seq 419，entry 280，`PageView/SplashScreen` | 事件时间为北京时间 2026-12-25 18:24:05.476，`ad_source=huya`、`start_mode="2"`、`is_ams=0`、`is_treaty=1` |
| 同份上传 entry 278、282、285、286 | 相邻记录包含 `download/splashscreen`、`show/splash`、`display_splash` 与展示结果；不能仅根据通用结果码的数字解释成功/失败 |
| entry 286 | `use_video_cache="0"`；该条没有声明使用视频缓存，不能将残留简单归因为旧视频缓存，也不能据此排除其他缓存 |
| statwup 的若干请求 | 出现 `mobileui/getMSplash` 调用名称，但尚无可对应的实际 HTTP 请求 URL，不据此拼接主机或封锁整个 WUP |

这组历史开屏事件的时间早于 1.0.16/1.0.17 的改动，与“旧版也有未覆盖的开屏通路”一致；它不等于用户本次回前台的现场记录，也不能凭历史日志确认本次广告的具体素材。上传发生于 12 月 26 日，事件时间却在 12 月 25 日，必须分别记录，不能将日志上传时间误当成展示时间。日志中的 `ams` 和 `huya` 来源分支也应分别核对，不能认为拦截第三方 SDK 就覆盖虎牙自身开屏。

可复现脚本为 [inspect_huya_startup.py](../tools/inspect_huya_startup.py)，结果保存于该 session 的 `decoded/huya-startup-review/index.json` 与 `summary.json`。输出只保留事件、有限控制字段及哈希关联标识，不导出账号、设备、会话标识或原始属性。没有增加整域统计拦截，没有改写未经确认的开屏配置，正式模块与 anti-AD 不变。

后续现场验证保持当前正式规则开启，记录一次冷启动及随后的“切后台 → 回前台”，在广告出现后导出同段客户端运行日志并记录出现时刻。需要确认广告出现前后的实际接口、命中动作与路由，才能决定精确拦截位置；不先以清缓存替代定位。

## 从用户实测成功点重新核对

用户所指的确认发生在 2026-12-25 14:01（北京时间），当时正式模块为 `1.0.15`。Git 提交 `299489a` 保存了这份版本；公开工具调用记录中，后续对虎牙模块的实质修改依次是 `1.0.16` 素材补充、`1.0.17` 小窗脚本，以及 `1.0.18` 恢复旧拒绝。没有将开屏成功确认等同于所有广告均已移除。

本次重新核对发现，工作区 `huya/huya-adblock.sgmodule` 已回到 `1.0.15`，文件文本与 `299489a` 完全相同；`huya-adblock.js` 不在当前目录，下载服务也实际提供 `1.0.15`，JS 地址返回 404。本地 `huya.zip` 保留了 `1.0.18` 及其 JS。检查之初手机加载版本尚未确认；用户后来明确补充了 1.0.18 复测失败、回退 1.0.15 仍有回前台开屏的过程，见文首。本次未提取 ZIP 或替换任何正式模块。

| 检查对象 | 与实测成功基线的差异 | 结论 |
| --- | --- | --- |
| 当前工作区 1.0.15 | 模块文本相同，拒绝数 281 → 281 | 当前文件没有丢失基线规则；不能据此确定手机加载状态 |
| 1.0.16 | 新增两条素材 URL 拒绝与两个处理主机 | 未删除旧规则，拒绝数 281 → 288 |
| 1.0.17 | 九个旧推广页面带小窗参数时改交 SDK 关闭脚本 | 这是已确认的错误放宽，10 次旧拒绝被改为脚本处理 |
| ZIP 中 1.0.18 | 恢复旧九个页面的直接拒绝，脚本仅处理两个新增活动 | 旧规则逐条保留，基线 281 次拒绝全部保留，另新增 7 次素材拒绝 |

对 ZIP 中 1.0.18 逐条核对，13 条域名规则、全部旧 URL 拒绝及旧 HTTP/MITM 主机均未丢失；其中 7 条开屏相关接口和素材规则的正则与返回动作均与基线相同，包括 `business.msstatic.com/advertiser`、`sdkconfig.xml`、`cdnfile1.msstatic.com/cdnfile/appad/`、腾讯广告 `exapp`、`ads_svp_video`、穿山甲 `/api/ad/union/`、`/obj/ad-pattern/`。两条脚本声明只匹配 `zt.huya.com/a4cdfd3b` 与 `/fb746d21` 的活动页，不直接匹配这些开屏接口。

复现工具为 [compare_http_module_rules.cjs](../tools/compare_http_module_rules.cjs)，使用明确基线 `299489a` 和 `--candidate huya.zip`，只在内存中读取归档条目。结果为 `lostRejects=0`、`addedRejects=7`，保存于原 session 的 `decoded/huya-archive-vs-confirmed-baseline.json`；当前工作区对比结果为 `decoded/huya-current-vs-confirmed-baseline.json`。两个报告均包含规则及主机增删与源文件哈希，没有请求凭据。

可以确认 1.0.17 的推广小窗处理改错了，不能把它直接认定为启动开屏再次出现的原因。如果手机仍在运行 1.0.17，这处错误会影响旧推广小窗；如果运行的是归档所示的 1.0.18，这处放宽已经撤回。新素材拒绝是否触发广告备用通路、是否加载了另一份模块或其他运行时变化，现有记录均未验证，不能排除或作为确定原因。以下为 1.0.17/1.0.18 的历史实施记录，不表示当前工作区仍存在这些脚本。

## 1.0.18 历史修复：恢复被放宽的旧规则

用户反馈更新后启动开屏广告再次出现。对比 `1.0.15` 与 `1.0.17`，原有广告域名、开屏接口和素材拒绝规则均未删除，确实存在的放宽是九个已确认推广页面：带 `window_activity_id` 时从直接拒绝改为脚本注入关闭调用。手机 SDK 未能关闭时，原页面仍会显示；离线注入成功无法排除这种情况。

重新检查同一份 4,654 条记录，`zt.huya.com/894c9427/mobile/index.html` 的 8 次请求（seq 1782、1791、1938、1949、2167、2169、2506、2510）和 `/ea37ef23/mobile/index.html` 的 2 次请求（seq 2267、2269）不再被 1.0.17 拒绝。直接拒绝匹配数从 1.0.15 的 281 变为 278：新增 7 次素材拒绝，同时损失上述 10 次旧拒绝。此前记录的 298 是包含脚本匹配的总数，不能代替实际拒绝数。

1.0.18 恢复旧九个路径的无条件 URL 拒绝，并将请求/响应脚本范围缩小到 `a4cdfd3b`、`fb746d21` 两个新增活动。SDK 关闭支持情况不再影响旧规则。穿山甲素材补充保持不变，直接拒绝匹配恢复为 288；1.0.15 已拒绝的请求没有损失。

当时使用仓库内 [拒绝覆盖对比工具](../tools/compare_http_module_rules.cjs) 对比 `HEAD` 中的 1.0.15 与修复后的 1.0.18：`lostRejects=0`、`addedRejects=7`，没有未支持的规则。结果保存于 session 的 `decoded/huya-reject-comparison.json`。1.0.18 脚本对两个新增活动的 10 次请求进行回放，8 条 HTML 响应完成注入、2 条无可回放正文、无执行错误，记录为 `decoded/huya-1.0.18-audit.json`。另以内存检查确认旧九个页面不再进入脚本、原有 URL 规则逐条保留及新活动边界正确，没有创建测试文件。

这确认并修复了规则退化，尚不能将这两个活动页认定为本次启动开屏广告来源。现有日志没有覆盖用户本次复现，仍需实际复测和相应日志确认。以下 1.0.17 的实施与回放数据作为历史记录保留，1.0.18 的脚本范围以本历史修复节为准；当前工作区状态见文首。

依据用户提供的截图、运行日志、分析流程文档，以及 `session-20261226-094056/requests.jsonl` 中已经导出的 HTTP 正文。使用仓库 `tools/` 中的解码与模块回放工具处理标准编码和已知协议，不使用 PCAP、TLS 密钥日志或应用层加密、签名逆向。

## 可以确认的内容

| 证据 | 记录 |
| --- | --- |
| “守护幸运抽”竖屏活动 | `seq=1708` 等，`zt.huya.com/a4cdfd3b/mobile/index.html`，HTML 标题为“守护幸运抽” |
| 同活动横屏页面 | `seq=2273`，`zt.huya.com/fb746d21/mobile/index.html`，HTML 标题相同 |
| 小窗上下文 | 两组 URL 带有 `window_activity_id`，并包含滚动、透明度等小窗参数 |
| 页面引用的 SDK | `seq=1827`，`fedlib.msstatic.com/fedbasic/huya-kiwi/huya-kiwi.bundle.1.16.32.umd.js` |
| SDK 原有关闭接口 | 导出 `HYPanel.dismissPopup()`、`HYWebView.closeWebView()`，入参均可省略 |

这些页面原先被保留为互动活动。用户现在明确展示了不希望保留的同名直播间小窗，因此增加仅针对该小窗上下文的处理。

1.0.17 曾将已有九个推广路径在带小窗标记时改为处理 HTML，没有标记时保留旧 URL 拒绝；该放宽已在 1.0.18 撤回。新增的两个抽奖活动普通页面不作封锁。

## 修改与验证边界

虎牙更新为 `1.0.17`，新增 `huya-adblock.js` 请求/响应脚本。只处理带小窗标记的已知活动 GET 请求：移除条件缓存头并使用 `Accept-Encoding: identity`，在完整 HTML 中注入客户端原有的弹层关闭调用。正文和原页面 SDK 保留，不额外下载 SDK，不将 Cookie、账号或查询参数值写入日志与 HTML，也不调用退出应用、播放器、支付或礼物接口。

先使用 `HYPanel.dismissPopup()`，调用失败再尝试 `HYWebView.closeWebView()`。SDK 未就绪时等待原页面的加载事件；保留原页面，因此接口不支持时不会因本次处理而把页面清空。未知、非成功、非 HTML、不完整或已注入页面原样放行。离线回放不能验证手机 UI。

同一份 4,654 条记录用于核对新增的小窗请求和现有 HTML 响应。请求头修改、HTML 注入、未知页面放行、SDK 尚未就绪及关闭接口失败后的回退在内存中检查，不创建测试文件。手机是否实际收起弹层仍待复测。

本批混合记录中，虎牙模块不重复匹配数从 288 增至 298。20 条营销小窗请求进入脚本处理范围，其中 10 条是新增的两个抽奖活动；12 条有 HTML 正文的响应完成注入，另外 8 条没有可回放正文，没有为其重建缺失页面。脚本回放无异常。实际 HTML 使用无空格的 `<!doctypehtml>`，已按该字节特征兼容识别。记录保存在该 session 的 `decoded/huya-popup-audit.json`，可用仓库内模块回放工具复现。

## 仍未解决的截图位置

- 虎牙推荐、娱乐列表里带“广告”标记的原生卡片及其空白占位。
- 代售营销大弹窗、充值活动和红包挂件的具体父级配置。
- 直播间“朴朴超市”广告小卡片的原生容器。
- 爱奇艺顶部“一笑”频道的实际自动插入标记；保留既有按标记过滤的条件，没有按名称硬删。

流程文档中的 `statwup`、`udblog` 示例主要为统计与登录上报，不能据其字段推导首页布局。现有已解析正文尚未定位上述原生容器的结构，本次没有用空响应或整域封锁替代这些未知布局。
