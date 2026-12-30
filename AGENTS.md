# 抓包数据分析

## 自动读取，不要求用户复制粘贴

- 用户要求“分析最新抓包”“查看某个接口”“查找 Cookie 或 Token”“解码请求体”等任务时，直接读取本地抓包数据，不要要求用户从 GUI 复制粘贴请求。
- Mac 抓包目录为 `cve-2026-114015/mac/capture/`。默认将名称排序后最后一个 `session-*` 目录视为最新会话，但应先确认目录和文件确实存在。
- 完整历史记录以会话目录中的 `requests.jsonl` 为准。它包含请求和响应元数据、请求头、响应头，以及 Base64 保存的 `request_body_b64`、`response_body_b64`。
- 读取和分析时保持抓包文件不变，不覆盖、截断或删除 `requests.jsonl`、`capture.pcap`、`tls-keylog.txt` 和证书链文件。

查找最新完整记录：

```sh
latest_session="$(find cve-2026-114015/mac/capture -maxdepth 1 -type d -name 'session-*' | sort | tail -n 1)"
requests_file="$latest_session/requests.jsonl"
```

## 实时 JSON API

- GUI 已提供本地 JSON API。实时读取前，从 `cve-2026-114015/mac/cve-2026-114015.log` 最后一条 `GUI_URL=` 自动取得当前端口和 Token，不使用旧会话的固定端口或 Token。
- API 通过请求头 `X-GUI-Token` 鉴权。
- `GET /api/state` 返回运行状态、计数器及当前 `requests.jsonl`、PCAP、TLS key log 的绝对路径。
- `GET /api/events?since=<event_id>` 返回 `request`、`chain`、`log` 等增量事件，以及 `last_event_id`。
- 内存事件队列最多保留约 2000 个混合事件，不能代替完整的 `requests.jsonl`。历史分析优先读取文件，实时监控才使用 `/api/events`。

自动发现并调用接口：

```sh
gui_url="$(sed -n 's/^GUI_URL=//p' cve-2026-114015/mac/cve-2026-114015.log | tail -n 1)"
gui_base="$(printf '%s' "$gui_url" | sed 's#/?token=.*##')"
gui_token="$(printf '%s' "$gui_url" | sed 's#.*[?]token=##')"

curl -sS -H "X-GUI-Token: $gui_token" "$gui_base/api/state"
curl -sS -H "X-GUI-Token: $gui_token" "$gui_base/api/events?since=0"
```

## 正文解码顺序

1. 根据 `host`、`uri`、`method`、`seq` 或时间筛选目标记录。
2. 对 `request_body_b64` 或 `response_body_b64` 做一次 Base64 还原；这一步只是还原 JSONL 保存的原始字节。
3. 检查 `Content-Encoding`，依次尝试 GZIP、deflate、Brotli 或其他明确声明的压缩格式。
4. 检查 `Content-Type`、魔数、Hex 和可打印字符串，再判断 JSON、表单、图片、Protobuf、WUP/Tars、Thrift、MessagePack、CBOR、FlatBuffers、BSON 或自定义 TLV。
5. 不因 `application/octet-stream` 或显示乱码就直接称为加密；应区分 TLS、压缩、序列化和业务层自定义加密。
6. 分析本地抓包时保留实际 Cookie、Token、账号 ID 和设备标识，除非用户明确要求隐藏或脱敏。

详细流程和真实样本见 `cve-2026-114015/HTTPS抓包解密与App二进制数据分析流程.md`。
