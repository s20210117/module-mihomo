# 虎牙去广告 1.0.10

正式模块包含八条精确域名规则、两条域名后缀规则，以及广告接口、开屏素材与四个已确认官方推广小窗的路径规则。正式模块没有外部 JS。

不拦截承载正常播放的 WUP、HTTPDNS 或 P2P 主机，也不整域封锁 `huya.com` 或 `msstatic.com`。原有本地广告缓存可能在阻止新素材下载后继续展示，网络模块不能直接删除 App 沙盒缓存。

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
