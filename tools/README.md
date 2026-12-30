# HTTP 记录分析工具

分析脚本与依赖清单保存在本目录。只读取已导出的 HTTP JSONL、解码正文及仓库内正式模块，不读取 PCAP 或 TLS 密钥日志。生成的 `decoded/` 已加入 Git 忽略规则。

## 批量解码

依赖安装在单独的 Python 环境中：

```sh
python3 -m venv /tmp/module-mihomo-http-decoder-venv
/tmp/module-mihomo-http-decoder-venv/bin/python -m pip install -r tools/requirements-decode.txt
```

在仓库根目录运行：

```sh
/tmp/module-mihomo-http-decoder-venv/bin/python -B tools/decode_http_jsonl.py \
  cve-2026-114015/mac/capture/session-20261226-094056/requests.jsonl --progress
```

默认输出到输入文件所属 session 的 `decoded/`，可通过 `--output` 指定其他目录。运行时固定输入文件的字节边界，正在追加的记录留给下次处理。

- `index.jsonl`：每条输入对应一行，保留 `seq`、`time`、`target`、`method`、`uri`、HTTP 状态，分别列出请求与响应的类型、解码步骤、摘要、路径、失败原因及截断标记。
- `bodies/<seq>-request.*`、`bodies/<seq>-response.*`：格式化 JSON、文本、Protobuf/Tars 结构或识别后的二进制文件；multipart 分段另存子目录。
- `exact_body_path`：各解码步骤之后的精确字节；`wire_body_path`：仅做最外层 Base64 解码后的字节。格式化 JSON 和文本不会覆盖这些原始字节。
- `report.md`、`summary.json`：格式与状态统计，以及需要核对的记录。

请求和响应分别读取各自的 `Content-Encoding` 和 `M-Encoding`，请求的 `M-Encoding: m1` 不会继承到响应。按编码栈逆序处理 gzip、zlib/raw deflate、Brotli 和 zstd。无编码头时先保留原始字节，再按文件头识别压缩格式；至多展开一层额外的整段 Base64。没有根据文件扩展名识别格式。

部分 QQ 音乐响应没有 `Content-Encoding: br`，实际是完整 Brotli 流。工具对已观察到的候选前缀进行受限尝试，只有压缩流完整结束且结果通过 JSON、Tars 或 Plist 结构验证时才接受。`0x1b`、`0x0b` 及低四位为 `0xb` 不是 Brotli 魔数；当前候选范围也不覆盖所有 Brotli 流。

JSON 格式化保留数字字面量、重复键及顺序。文本先检查 BOM、声明编码和 UTF-8，必要时检测其他编码。Plist 支持 XML 与二进制形式。Protobuf 在没有描述时输出 wire 字段、偏移、字符串与可能的嵌套消息；Tars/JCE 同时识别带包长的 WUP 和满足严格结构检查的无帧头消息，并兼容末尾 `tag 0 / type 11` 的 `EndStruct`。数字 tag 与业务字段之间的对应关系仍需协议描述确认。

有描述文件时，可使用以下参数；消息类型由调用者明确指定：

```sh
python3 -B tools/decode_http_jsonl.py session/requests.jsonl \
  --descriptor-set protocol.protoset --message-type package.Message
```

也支持重复传入 `--proto FILE`，此时需要已安装 `protoc`。`--max-body-bytes` 指定单次解压上限，默认 64 MiB；超限、不完整、解压失败或格式未知都会保留可用字节并说明原因。

`truncated: true` 表示源记录明确截断；缺少布尔标记时输出 `null`，不推断采集完整性。无法识别的二进制不会仅因不可打印就标记为加密。

统计中的 `decoded` 表示已识别并完成相应格式处理；`partial` 表示解压、结构或完整性存在问题但已保留内容；`unrecognized` 表示可用字节已保存但格式未确认；`failed` 表示最外层 Base64 等必要步骤失败；`no-body` 表示没有可用正文。报告同时列出零次失败，不省略该项。

## 模块匹配与脚本回放

需要 Node.js，使用内置模块，不安装 npm 依赖：

```sh
node tools/audit_http_modules.cjs \
  cve-2026-114015/mac/capture/session-20261226-094056/decoded/index.jsonl
```

默认核对虎牙、知乎、爱奇艺、Reddit、YouTube 和 QQ 音乐；可重复使用 `--app huya` 等参数限定范围。输出默认是同目录的 `module-audit.json`，可用 `--output` 指定路径。

工具独立匹配每个模块的域名、URL 拒绝规则及请求/响应脚本，并在隔离的 VM 中回放本仓库脚本。记录每条的匹配、改写、回调与错误类型，不执行诊断上传或发起网络请求，也不记录正文、查询参数或脚本日志内容。

该工具不能复现客户端引擎的执行顺序或实际路由。共享广告 SDK 的请求也不能全部归属到某一应用；不同类型的匹配数可能重叠，应使用 `uniqueMatches` 查看单模块的不重复匹配数。离线匹配和回放通过不代表手机广告已消失。

## 更新前后的拒绝覆盖

```sh
node tools/compare_http_module_rules.cjs huya \
  cve-2026-114015/mac/capture/session-20261226-094056/decoded/index.jsonl \
  --baseline HEAD
```

将指定 Git 版本中的模块与当前文件分别应用到同一份记录，输出 `beforeRejected`、`afterRejected`、`lostRejects`、`addedRejects`，逐条列出覆盖变化的序号、主机及不含查询值的路径。默认保存同目录的 `huya-reject-comparison.json`，可用 `--output` 指定路径。

仅比较 `DOMAIN`/`DOMAIN-SUFFIX` 的 `REJECT` 和 URL 拒绝动作，其他规则列入 `unsupportedRules`。脚本匹配、HTML 注入及 SDK 关闭调用不计作拒绝，避免总匹配数增加掩盖原有拦截丢失。该检查只证明所提供记录上的覆盖变化。

使用 `--candidate FILE` 可核对另一份模块；传入 ZIP 时只在内存中读取 `APP/APP-adblock.sgmodule`，不解压或替换工作区。报告同时给出模块文本哈希，以及域名规则、URL 拒绝规则、HTTP 处理主机、MITM 主机的逐项增删，区分规则改动与手机实际加载状态。例如核对本地虎牙备份：

```sh
node tools/compare_http_module_rules.cjs huya \
  cve-2026-114015/mac/capture/session-20261226-094056/decoded/index.jsonl \
  --baseline 299489a --candidate huya.zip \
  --output cve-2026-114015/mac/capture/session-20261226-094056/decoded/huya-archive-vs-confirmed-baseline.json
```

## 内容候选定位

```sh
python3 -B tools/find_http_candidates.py \
  cve-2026-114015/mac/capture/session-20261226-094056/decoded/index.jsonl \
  --host-suffix huya.com --host-suffix msstatic.com
```

默认搜索截图中出现的“守护幸运抽”“充值狂欢”“脱坑卖号”“朴朴超市”“一笑”，并扫描明确广告字段；可重复传入 `--phrase` 和 `--host-suffix`。输出到同目录的 `ad-candidates.json`，列出序号、正文路径和字段位置。候选需结合页面与协议人工核对，工具不会据此自动新增拦截规则。

可通过 `--direction response` 限定响应，通过 `--field-pattern 'splash|launch.*ad|warm.*boot'` 补充字段名正则。字段正则也保留 false/0 的字段位置，兼容普通嵌套 JSON 字符串；只输出路径，不将字段名或源码关键词自动解释为可用开关。

## 图片与运行日志核对

`inspect_capture_images.py INPUT.jsonl` 使用本目录依赖中的 Pillow，为已导出的图片生成预览、联系表和来源索引，默认输出到该 session 的 `decoded/image-review/`。支持重复 `--host-suffix` 和 `--min-size`。只有来自同一 URL、同一 ETag 且范围完整、重叠一致的 Content-Range 分段才合并；不会补齐缺失图像。

`summarize_clash_log.py INPUT.log --output FILE.json` 汇总模块命中与内核路由，可重复使用 `--keyword` 限定应用。输出包括事件时间线和各路由首次/末次记录，也识别 `[虎牙回前台诊断]` 并提取为结构化的 `path_diagnostics`，兼容转义 JSON。输出中删除 URL 查询值，不保存原始正文或请求头。日志只能证明规则执行与路由，不能单独定位原生页面容器。

也支持 `clash-cli --json logs` 保存的 JSONL，先提取 `data.payload` 再统计路由，并记录 `cli_entries`。内核流没有附带绝对时间戳时，时间保存为 null，保留原始行号，不将 `[TCP]` 或消息内容误填为时间。`rule match` 是当前配置的命中预测；流日志中的实际 REJECT 则是观察到的动作，两者应分别保留。

虎牙回前台诊断 `1.0.3` 还输出 `[虎牙HTTPDNS诊断]`；工具白名单提取到 `httpdns_diagnostics`，并在 `httpdns_summary` 中统计扫描状态、固定标记和含 `getMSplash` 的记录数。正文长度、扫描长度和字段名用于判断识别条件，不保存正文值；`encoded-body`、缺正文、扫描受限或未找到标记均不能据此断言没有广告关联。普通 `mobileui`、`queryHttpDns` 标记不计为开屏标记。详见 [诊断使用说明](../huya/README.md#回前台路径诊断)。

客户端在脚本前输出的 `body skipped …; script huya-startup-httpdns-request not run` 单独进入 `httpdns_skips`；`httpdns_summary.engine_skipped_records`、`engine_skip_reasons`、`engine_skip_encodings` 汇总跳过数量与固定原因。它们不计入正文脚本实际输出的 `records`。11:17 的现场日志为 `records=0`、gzip 跳过 8 次，不能理解为扫描后未发现开屏标记。

## QQ 音乐开屏证据复核

```sh
python3 -B tools/inspect_qqmusic_splash.py \
  cve-2026-114015/mac/capture/session-20261226-114910/decoded/index.jsonl
```

使用上面的依赖环境运行；输入是解码完成后的索引，应等待批量解码进程结束再执行。默认输出 `decoded/qqmusic-splash-review/`，支持 `--output`。

- `index.json`：开屏 ABT 配置、已知广告展示开关、目标 RPC 的结构、关键词所在字段及广告 Protobuf 字段 7 的标准 Base64/Base64url 解码结果。
- `bodies/`：字段 7 解码后的字节，以及配置、启动和广告 RPC 的 Tars 数字字段结构。字段中的 `|` 只按实际字节分段，不推断各段或相邻字段的业务、签名或加密含义。
- `summary.json`：处理数量和格式分布。

脚本不读取请求凭据、PCAP 或密钥，不发起网络请求；控制台只输出计数和结果目录。生成正文仍应保留在已忽略的 `decoded/`。未识别内容不直接判为密文，也不据 ABT 名称或取值自动生成拦截规则。

## 虎牙开屏阶段日志

已有 HTTP 导出应先离线核对和解码，无须先修改 VPN 客户端。`inspect_huya_capture_coverage.py` 统计每份 JSONL 的固定字节边界、真实请求时间范围、目标端口以及 HTTPDNS/开屏 URL 条目；没有找到 URL 不代表已经解释了所有未知二进制。

```sh
python3 -B tools/inspect_huya_capture_coverage.py \
  cve-2026-114015/mac/capture/session-*/requests.jsonl \
  --decoded-snapshot --output huya/captures/decoded/export-coverage-review.json
```

`--decoded-snapshot` 使用各 session 的 `decoded/summary.json` 字节边界，只核对已经完成解码的部分；省略时使用原文件当前字节数。工具兼容不同长度的小数秒时间戳，不将上传时间当作埋点事件时间。

```sh
python3 -B tools/inspect_huya_startup.py \
  cve-2026-114015/mac/capture/session-20261226-094056/decoded/index.jsonl
```

从已导出并解压的 `ylog.huya.com/m.gif` 请求读取无帧头 Tars 元信息 struct + 日志 list，完整核对结构后提取开屏阶段事件。输出到 `decoded/huya-startup-review/`，支持 `--output`；不修改通用解码索引，不创建测试文件，不发起网络请求。

`index.json` 保存事件时间原值、上传时间、原序号/条目位置、有限控制字段与哈希关联标识；`summary.json` 汇总数量。账号、设备、会话标识及完整 `prop` 不输出。`start_mode` 与结果码保留实际值，不自动命名为冷/热启动或成功/失败。批量上报可包含历史事件，不能将上传时间当作广告展示时间；上报记录也不能证明广告接口通过了当前规则。

同一工具还从已解码的 `statwup` Tars 属性结构中提取 `huya.splash_ad_interface_funnel_ios` 阶段事件，以及明确指向 `mobileui/getMSplash` 的 `api.tx_response_time`，分别输出为 `funnel_events`、`api_events`。只保留固定控制字段与已观察到的 `hasLaunchingHandler`、`enterForgroundCheckTime` 等原因枚举，不输出设备或监控标识。`schema=hysignal`、`dataType=wup` 是应用埋点标签，不能据此重建未提供的 HTTP 地址或业务响应。

`selection_events` 展开日志中的 `splash_info`，保留 `ad_id` 和来源/控制标记，并区分 `candidate-list` 与单条 `descriptor`。外层 `ad_source` 单独保存，避免把候选列表中每一项都视为展示。广告关联标识仅保留哈希，不将平台标识当作 SDK 广告位 ID。统计 `selected_source_records` 与 `pageview_source_records` 包含历史及重复上报，不是不同广告数。

## 虎牙同会话的腾讯广告下发关联

可一次处理多个会话，无须逐条说明广告：

```sh
python3 -B tools/batch_huya_ad_review.py \
  cve-2026-114015/mac/capture/session-*/decoded/index.jsonl \
  --output huya/captures/decoded/batch-ad-inventory.json
```

先等待各会话解码完成。批量工具对每份索引生成 `huya-module-audit.json`、`huya-ad-batch-review.json` 和 `huya-startup-review/`，总报告按请求里的应用包名统计响应数，汇总非空/空条目、未命中当前模块的已观察引用和开屏来源记录。只运行仓库内离线分析，不发起网络请求或启动抓取程序。

单个会话也可运行：

```sh
python3 -B tools/inspect_huya_ad_delivery.py \
  cve-2026-114015/mac/capture/session-20261228-104027/decoded/index.jsonl \
  --after-seq 1549 \
  --audit cve-2026-114015/mac/capture/session-20261228-104027/decoded/huya-module-audit.json
```

先完成批量解码与 `audit_http_modules.cjs --app huya` 回放。`--after-seq` 限定需要复核的响应，省略则检查全部；`--audit` 可选，省略时不显示离线规则命中。

输出默认为 `decoded/huya-ad-delivery-review.json`。从 `/exapp` 实际 JSON 响应统计 `data.*.list` 与 `is_empty`，分别列出非空、空及未标记条目。只对明确素材字段、普通嵌套 JSON 和曝光 URL 做关联；素材按主机、路径及已有查询参数比较，曝光按 `viewid`、`i`、`oid`、`cid` 等参数比较，不输出其值。请求时间早于下发请求的匹配不归到该响应。

报告附带索引哈希和记录数；`request_context` 从已经解码的表单 `ext.req` 中只读取 `c_pkgname`、`warm_boot`、`prld`、`oneshot`、`placement_type`。数字标记保持原值，不自行命名；账号、设备、签名及 nonce 等字段不参与处理。

`items[].references` 扫描整个广告对象中的显式 URL，按字段上下文分成素材、上报、跳转和未分类引用；`observed_references_not_matched_by_module` 只记录已观察且能对应到来源的请求。未分类引用、商家素材和跳转页面都是复核候选，不自动转换成拒绝规则；响应条目数也不等于不同广告数或展示次数。

共享 SDK 记录不自动归属于某个应用；参数关联及时间顺序也不能代替唯一因果关系。`rule_match` 是离线回放结论，不能证明抓包期间确实启用了对应规则。未知内容不重建、不猜测其加密或业务含义，也不根据商家商品素材自动封锁整个商家域名。
