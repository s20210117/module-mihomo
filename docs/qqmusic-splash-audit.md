# QQ 音乐开屏复核

“App Store 限时活动 组队上分”开屏的具体下发响应仍未确认。已有解码错误已修正，但开屏实验配置、接口命中和 HTTP 正文解析成功都不能单独证明广告来源或手机去广告效果。本轮没有更改正式模块及 JS，版本保持 `1.0.0`。

## 输入与可复现方法

| 会话 | 固定字节数 | HTTP 记录数 | 无编码头且通过完整流与结构验证的 Brotli 响应 |
| --- | ---: | ---: | ---: |
| `session-20261226-094056` | 114,256,122 | 4,654 | 95 |
| `session-20261226-114910` | 15,942,053 | 812 | 261 |

使用 [批量解码工具](../tools/decode_http_jsonl.py) 处理已导出的 HTTP 正文，等待结束后执行 [QQ 音乐证据复核工具](../tools/inspect_qqmusic_splash.py)：

```sh
python3 -B tools/inspect_qqmusic_splash.py \
  cve-2026-114015/mac/capture/session-20261226-114910/decoded/index.jsonl
```

依赖及运行环境见 [tools/README.md](../tools/README.md)。两个 session 的结果分别保存于各自 `decoded/qqmusic-splash-review/`，索引不输出 Cookie、请求头或 URL 查询值。原始抓包、解码正文及派生结果维持 Git 忽略。

## 已确认的解码遗漏

请求与响应分别读取自己的编码头，不能将请求的 `M-Encoding: m1` 套到响应。无帧头 Tars/JCE 不要求前四字节等于包长；QQ 音乐批量 RPC 可在顶层 tag 4 的 map 中携带服务名及响应 struct，业务字节位于 struct 的 tag 3。

已知 RPC 上下文中的嵌套 Tars 结构可以直接以 map、list 或 struct 起始，末尾还可能带 tag 0、type 11 的 `EndStruct`。完整读取这种结束标记后应结束结构，不能将其误当成重复业务字段。两个 session 中抽取的 11 份配置、启动和广告相关 RPC 业务结构均可完整展开；字段含义仍需业务定义。

缺少 `Content-Encoding: br` 的流必须经过完整 Brotli 结束状态及内层结构验证。已观察到的字节前缀只是候选，不是通用魔数；未识别字节保留为未知，不能因不可打印就判定为加密。

## 排除与未确认内容

| 记录（QQ 音乐 session） | 核对结果 | 对开屏定位的含义 |
| --- | --- | --- |
| seq 447，`QMABTCgi252` | 包含 9 组开屏相关实验与跳转配置 | 证明配置存在，尚未证明素材来源或总开关语义 |
| seq 231、393、490、569、751、780，`QMYFAlertServiceCgi` | `ad.enabled=false`，无素材内容 | 这些已关闭样本不支持新增过滤 |
| seq 63，`QMLaunchJumpPageQueryCgi8` | `enable=0`，无跳转内容 | 该样本没有开启启动跳转 |
| seq 449、450、462，`QMBannerConfigCgi` | `BannerInfo.IsShow=false`，无广告素材 | 不能将它们认定为当前开屏 |
| seq 248、713，`QMPROmgAdCgi` | 广告列表为空 | 不能仅凭接口名增加过滤 |
| seq 753，`music.advert.SdkAdvert.ProcessRequest417` | 24 字节业务 Tars 结构可展开，未发现目标文案或素材引用 | 解码成功尚未定位对应广告 |

`thirdchannelenable.miscellany.splashEnableScheme` 的实际值是带 `playSonglist` 与 `ADTAG` 条件的正则表达式，不是广告服务提供商列表。`SplashAD003` 中 `splash_ad_pre_load_ratio=100`、`splash_ad_init_opt=-1` 等取值没有已确认的禁用契约；不通过将所有数字改成 0 或删除策略来尝试修复。会员相关实验也不作权限或身份改写。

两个 session 共有 38 份广告拉取 Protobuf 响应，字段 7 中观察到单段 Base64 或由字面量 `|` 分隔的两段文本。按标准 Base64/Base64url 严格解码后得到 71 份字节内容；均未识别为当前支持的标准格式。已保留完整字节及哈希，不推断分段含义、不把相邻的 32 字节字段直接称为签名，也不尝试密钥、掩码或加密算法。该广告接口目前已整条拒绝，因此继续解读旧响应不等于补上了残留开屏通路。

先前图片核对中的 58 张完整去重素材没有与目标画面对应；一组腾讯广告 WebP 只有总长度 125,926 字节中的前 102,401 字节，缺失 23,525 字节，不能重建或据此宣称已排除该素材。没有把图片缺失、源记录无截断标记或广告已显示直接归因于本地缓存。

## 本轮交付与剩余证据

标准解码、两批记录复核、证据提取脚本和流程文档更新已完成；没有创建测试文件，anti-AD 及其他应用规则未改动。需要将目标开屏显示与同次启动的实际请求、规则命中或完整素材建立对应，才能选择下一条精确规则并验证手机效果。现有记录不足以完成这项归因；本轮不宣称开屏已解决。
