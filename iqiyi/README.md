# 爱奇艺去广告 1.0.15

清理首页与分类页面广告卡、短视频流广告、暂停广告控制项、登录配置广告字段及广告 Service Worker 配置。按精确路径拒绝 Cupid 广告接口，保留正常封面、栏目、评论、账号和会员字段。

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
