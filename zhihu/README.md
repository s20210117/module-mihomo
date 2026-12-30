# 知乎去广告 1.0.24

处理推荐、热榜、回答信息流、正文广告卡、评论广告及搜索建议中的明确广告标记。模块包含两个 HTTPDNS 精确域名规则与四条已观察的 IP 规则，URL 重写和响应脚本继续处理对应接口。

1.0.24 补充 `sugar.zhihu.com/ad-track/adx_log` 广告追踪路径，本批记录有 5 次请求；同时按 `p66-ad.adkwai.com/bs2/adUnionVideo/` 拦截快手广告素材，有 1 次实际素材请求，该主机也在知乎 `/commercial_api/real_time_launch_v2` 的广告响应中被引用。

本次响应 JS 未修改。离线回放 38 条既有处理入口的响应，其中 7 条被过滤，无执行异常；普通配置、健康检查和通用日志保持原有处理方式。证据和验证范围见 [2026-12-26 核对记录](../docs/http-audit-2026-12-26.md)。

1.0.23 新增 `sugar.zhihu.com` 的广告曝光、广告追踪路径和 `zhstatic.zhihu.com/brand-ad/image/` 品牌广告素材过滤。本次记录分别包含 74 次和 1 次请求，`sugar.zhihu.com/check_health` 保留。

响应脚本补充 `/simple-next-render` 的 `data` 列表和 `/next-content-render` 的 `segments` 广告卡过滤。离线回放共处理 80 条匹配响应，其中既有接口的 14 条响应移除了广告或广告字段；新增接口的 3 条样本均保留原文，未将普通文章、正文段落或打赏卡判为广告。详见 [HTTP 记录核对](../docs/http-audit-2026-12-25.md)，实际效果仍需手机复测。

普通文章、视频、评论、会员状态及未知卡片保留；未知结构、失败响应和非 JSON 原样放行。配置需开启域名嗅探并允许识别纯 IP 连接，相关 IP 是已观察值，可能随服务变化。

改写 JSON 时，超出 JavaScript 安全整数范围的数值保留原始数字文本，避免正常内容的 ID 丢失精度。

字段依据为 [blackmatrix7 哲也同学](https://github.com/blackmatrix7/ios_rule_script/blob/master/script/zheye/zheye.snippet)及[原始响应脚本](https://gist.github.com/blackmatrix7/f5f780d0f56b319b6ad9848fd080bb18)。模块为只保留去广告范围的独立实现。

## 导入与使用

- [正式模块](https://raw.githubusercontent.com/s20210117/module-mihomo/main/zhihu/zhihu-adblock.sgmodule)
- [抓广告诊断](https://raw.githubusercontent.com/s20210117/module-mihomo/main/zhihu/zhihu-capture.sgmodule)

在 Clash-Client 的模块列表导入正式模块，开启 HTTPS 解密并信任对应证书，再完全退出 知乎 后重新打开。模块自动下载本目录的 JS；参数 `debug:false` 关闭处理日志。日志搜索 `[知乎去广告]`。

## 抓广告诊断

关闭正式模块，启用诊断模块。在仓库根目录运行：

```sh
python3 -B -u zhihu/capture_server.py
```

接收端口为 `18767`。本地下载自动填写 `collector`；GitHub 导入时，在参数中填写自己的完整接收地址，默认 `off` 不上传记录。记录保存在 `zhihu/captures/`，新目录在接收器启动时创建。

重开 App 并触发残留广告。诊断只上传脱敏字段结构、广告标记或响应元数据，响应原样放行。完成后关闭诊断，再启用正式模块；诊断期间广告可能正常出现。
