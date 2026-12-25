# 虎牙去广告 1.0.15

正式模块包含十一条精确域名规则、两条域名后缀规则，以及广告接口、开屏素材与九个已确认官方推广小窗的路径规则。正式模块没有外部 JS。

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

## 抓广告诊断

关闭正式模块，启用诊断模块。在仓库根目录运行：

```sh
python3 -B -u huya/capture_server.py
```

接收端口为 `18768`。本地下载自动填写 `collector`；GitHub 导入时，在参数中填写自己的完整接收地址，默认 `off` 不上传记录。记录保存在 `huya/captures/`，新目录在接收器启动时创建。

重开 App 并触发残留广告。诊断只上传脱敏字段结构、广告标记或响应元数据，响应原样放行。完成后关闭诊断，再启用正式模块；诊断期间广告可能正常出现。

诊断 1.0.8 增加了 2026-12-14 USB 抓包发现的两个扩展页面入口 `y2261a742d6a43b3-i5yf56tp.ext.huya.com` 和 `f38fbccbe9d6e02b-7q5dta52.ext.huya.com`。它们仅加入诊断范围，尚未确认为广告。USB 抓包可按进程区分虎牙流量，但 HTTPS 正文仍然加密；定位具体推广内容需要解密后的接口记录。使用新版诊断时，应同步更新并重新启动接收器。
