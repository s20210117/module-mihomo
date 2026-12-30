# 爱奇艺去广告 1.0.21

清理首页与分类页面广告卡、短视频流广告、暂停广告控制项、登录配置广告字段及广告 Service Worker 配置。按精确路径拒绝 Cupid 广告接口，保留正常封面、栏目、评论、账号和会员字段。

1.0.21 补充瀑布流的空广告卡片清理：若一张卡片的 `blocks` 原本非空，本次移除其中明确的 `block_class` 广告对象后变为空，且没有保留的 `items` 或子卡片，则把外层卡片也从 `cards[]` 移除。原本为空的卡片、仍有普通内容的混合卡片，以及分页和布局配置保留。日志会单独记录“空广告卡片”数量。

同时补齐既有 HTTP 直连及 `/3f1/` 网关入口的 `waterfall/3.0/feed`、`waterfall-plt/3.0/feed` 响应挂钩，使相同的清理逻辑可以在这些入口执行。

这项改写删除的是接口响应中的容器；`reject-img` 仍仅用于图片或追踪像素。五个应用的处理能力与边界见 [广告卡片移除说明](../docs/ad-card-removal.md)。

1.0.20 补充 `opadlink.com/ad/impress/<活动标识>` 广告曝光上报。本次 4,654 条混合 HTTP 记录中有 2 次请求，User-Agent 指向爱奇艺，查询字段包含 `ad_account_id`、`ad_cid`、`ad_gid`、`ad_aid`、`ad_ts` 等广告标识；仅拦截曝光路径，不封锁整个域名。响应 JS 与导航逻辑未修改。详见 [2026-12-26 核对记录](../docs/http-audit-2026-12-26.md)。

1.0.18 补充顶部菜单 `/views_menus/3.0/home_top_menu`、`/views/3.0/home_top_menu` 及 `/3f4/iface2.iqiyi.com/` 网关入口。按你的选择，保留其他频道，仅过滤 `cards[].items[]` 中同时满足以下条件的运营插入条目：

- `other.is_operation` 为开启状态。
- `other.inserted_pos` 是有效的正整数插入位置。

不匹配“大王”等具体名称，因此同样带标记的新活动频道可一并处理。同 ID 的热导航副本也会移除；其他频道的顺序、默认状态、未知条目和频道分组数据保留。缺少标记、位置为零、负数或未知格式时保留原条目，避免仅凭名称或 `is_default` 误删频道。

接口与字段结构依据 2026-11-24 已保存的顶部菜单诊断记录；该记录只有结构，没有当前“大王”条目的完整字段值，因此是否能命中当前版本仍需手机复测。更新模块和 JS 后完全退出再重开 App；已缓存的频道未必立即消失，日志中的“顶部运营插入频道”表示本次响应实际移除了条目。

1.0.17 补充穿山甲 `/api/ad/union/` 广告配置与上报，以及 `log-api.pangolin-sdk-toutiao-b.com/service/2/app_log/`。对 `msg.qy.net/act`，仅拦截查询参数包含 `ecscene`、`ecchannel` 或 `tradescene` 的商城场景上报，本次记录中有 14 次。

既有规则已覆盖 Cupid `/track2` 与 `/dsp_track3`。`msg.qy.net/scp2.gif` 和 `ec.iqiyi.com/api/log`、`/api/log/resource` 缺少广告专用证据，保留通用事件与性能记录。1.0.17 仅调整规则，未修改响应 JS；该批样本也未包含可回放的既有 JSON 处理接口。规则匹配结果与证据范围见 [HTTP 记录核对](../docs/http-audit-2026-12-25.md)，仍需手机复测。

首页及首页瀑布流中，按既有抓包标识 `waterfall_short_sideslip` 移除「精彩短视频」这类横滑推荐的整张卡片，连同标题和外框一起过滤。该推荐栏属于页面精简范围；其他结构的短视频推荐尚未覆盖，当前版本仍需手机复测。

接口同时存在域名、HTTP 与 `/3f1/` 网关入口，模块只处理已经限定的主机与路径。非 JSON、失败响应和未知结构保留原文；不保证覆盖所有视频广告。

改写 JSON 时，超出 JavaScript 安全整数范围的数值保留原始数字文本，避免正常内容的 ID 丢失精度。

接口和字段参考 [QingRex/LoonKissSurge 爱奇艺模块](https://github.com/QingRex/LoonKissSurge/blob/main/Surge/Beta/爱奇艺去广告.beta.sgmodule)（原作者可莉）及 [fmz200 的公开模块](https://github.com/fmz200/wool_scripts/blob/main/Surge/module/split/partA/iQIYI.sgmodule)，脚本为独立精简实现。

## 导入与使用

- [正式模块](https://raw.githubusercontent.com/s20210117/module-mihomo/main/iqiyi/iqiyi-adblock.sgmodule)
- [抓广告诊断](https://raw.githubusercontent.com/s20210117/module-mihomo/main/iqiyi/iqiyi-capture.sgmodule)

在 Clash-Client 的模块列表导入正式模块，开启 HTTPS 解密并信任对应证书，再完全退出 爱奇艺 后重新打开。模块自动下载本目录的 JS；参数 `debug:false` 关闭处理日志。日志搜索 `[爱奇艺去广告]`。

## 抓广告诊断

关闭正式模块，启用诊断模块。在仓库根目录运行：

```sh
python3 -B -u iqiyi/capture_server.py
```

接收端口为 `18766`。本地下载自动填写 `collector`；GitHub 导入时，在参数中填写自己的完整接收地址，默认 `off` 不上传记录。记录保存在 `iqiyi/captures/`，新目录在接收器启动时创建。

重开 App 并触发残留广告。诊断只上传脱敏字段结构、广告标记或响应元数据，响应原样放行。完成后关闭诊断，再启用正式模块；诊断期间广告可能正常出现。
