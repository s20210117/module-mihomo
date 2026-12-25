# YouTube 去广告 1.0.1

处理原生 App 的 Protobuf 二进制响应：

- `/player`：移除 `adPlacements`（字段 7）和 `adSlots`（字段 68）。
- `/browse`、`/next`、`/search`：删除明确布局 `inline_injection_entrypoint_layout.eml` 的广告卡片。
- `/reel/reel_watch_sequence`：删除明确标记 `isAd=true` 的 Shorts 条目。
- `/get_watch`：处理其中的 Player 与 Next 消息。

未知字段、64 位 ID、正常 Shorts、字幕、播放地址和分页保持原始数据。损坏消息、失败响应、非二进制和无法确认的结构原样放行。

正式模块与诊断共用 `youtube-adblock.js`，诊断用 `phase=capture` 切换为只读模式。`/player/ad_break` 只记录结构；不改写 `initplayback`、UMP/onesie、后台播放或会员状态，不调用第三方转发服务。

字段结构参考 [Maasea/sgmodule 原始脚本](https://github.com/Maasea/sgmodule/blob/master/Script/Youtube/youtube.response.js)（Apache-2.0），过滤器独立实现。近期变化见上游 [#110](https://github.com/Maasea/sgmodule/issues/110) 与 [#111](https://github.com/Maasea/sgmodule/issues/111)。

2026-11-27 的手机诊断收到 45 条成功解密响应，但用户当时没有加载到广告，明确广告标记为 0，且没有抓到播放器接口。这验证了解密与诊断链路，尚不能证明实际视频去广告效果，也不保证覆盖全部广告。

2026-12-25 新增 HTTP 记录包含 27 条 YouTube API 响应，其中 16 条命中正式模块的响应处理接口，包含 4 条 `/player`。离线回放未发现现有过滤器可识别的广告字段，响应均保留原文；模块和 JS 维持 1.0.1。普通 QoE 播放统计和 `log_event` 缺少广告专用证据，未新增拦截。`reel_item_watch` 的结构也未确认，未套用播放器字段规则。详见 [HTTP 记录核对](../docs/http-audit-2026-12-25.md)；这些结果不能证明手机播放或去广告已成功。

## 导入与使用

- [正式模块](https://raw.githubusercontent.com/s20210117/module-mihomo/main/youtube/youtube-adblock.sgmodule)
- [抓广告诊断](https://raw.githubusercontent.com/s20210117/module-mihomo/main/youtube/youtube-capture.sgmodule)

在 Clash-Client 的模块列表导入正式模块，开启 HTTPS 解密并信任对应证书，再完全退出 YouTube 后重新打开。模块自动下载本目录的 JS；参数 `debug:false` 关闭处理日志。日志搜索 `[YouTube去广告]`。

## 抓广告诊断

关闭正式模块，启用诊断模块。在仓库根目录运行：

```sh
python3 -B -u youtube/capture_server.py
```

接收端口为 `18770`。本地下载自动填写 `collector`；GitHub 导入时，在参数中填写自己的完整接收地址，默认 `off` 不上传记录。记录保存在 `youtube/captures/`，新目录在接收器启动时创建。

重开 App 并触发残留广告。诊断只上传脱敏字段结构、广告标记或响应元数据，响应原样放行。完成后关闭诊断，再启用正式模块；诊断期间广告可能正常出现。
