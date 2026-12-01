# Reddit 去广告 1.0.1

处理 `gql.reddit.com/` 和 `gql-fed.reddit.com/` 的 GraphQL 响应：移除首页、热门、社区和新闻信息流中的 `AdPost`、包含 `AdMetadataCell` 的条目，以及评论区 `pdpCommentsAds.adPosts`。

保留正常帖子、评论、分页游标、GraphQL 错误、NSFW 设置、未知卡片和会员状态。无广告、非 JSON 与失败响应原样放行。

改写 JSON 时，超出 JavaScript 安全整数范围的数值保留原始数字文本，避免正常内容的 ID 丢失精度。

字段依据为 [srcreigh 原始脚本](https://gist.github.com/srcreigh/2bc8687aace702698d4b8b0b51637bc5)和[作者的 iOS 实测说明](https://www.reddit.com/r/selfhosted/comments/1nxyugk/how_to_block_ads_in_reddit_ios_app_via_selfhosted/)。既有手机日志确认脚本执行 365 次，29 次响应被修改，累计移除信息流广告 38 条、评论广告 66 条；结果仅代表当时环境。

## 导入与使用

- [正式模块](https://raw.githubusercontent.com/s20210117/module-mihomo/main/reddit/reddit-adblock.sgmodule)
- [抓广告诊断](https://raw.githubusercontent.com/s20210117/module-mihomo/main/reddit/reddit-capture.sgmodule)

在 Clash-Client 的模块列表导入正式模块，开启 HTTPS 解密并信任对应证书，再完全退出 Reddit 后重新打开。模块自动下载本目录的 JS；参数 `debug:false` 关闭处理日志。日志搜索 `[Reddit去广告]`。

## 抓广告诊断

关闭正式模块，启用诊断模块。在仓库根目录运行：

```sh
python3 -B -u reddit/capture_server.py
```

接收端口为 `18769`。本地下载自动填写 `collector`；GitHub 导入时，在参数中填写自己的完整接收地址，默认 `off` 不上传记录。记录保存在 `reddit/captures/`，新目录在接收器启动时创建。

重开 App 并触发残留广告。诊断只上传脱敏字段结构、广告标记或响应元数据，响应原样放行。完成后关闭诊断，再启用正式模块；诊断期间广告可能正常出现。
