(function () {
    "use strict";

    var url = typeof $request === "object" ? String($request.url || "") : "";
    var getInfo = /^https?:\/\/tmead\.y\.qq\.com\/maproxy\/getInfo\/?(?:\?|$)/;
    var posconfig = /^https?:\/\/ad\.tencentmusic\.com\/posconfig\/?(?:\?|$)/;

    function log(message) {
        try {
            if (typeof $argument === "string" && /(?:^|&)debug=true(?:&|$)/i.test($argument)) {
                console.log("[QQ 音乐去广告] " + message);
            }
        } catch (error) {}
    }

    function disableRequestAd(body) {
        var token = /"(?:\\.|[^"\\])*"|true|false|null|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|[{}\[\]:,]/g;
        var stack = [];
        var ranges = [];
        var match;
        while ((match = token.exec(body)) !== null) {
            var value = match[0];
            var top = stack[stack.length - 1];
            if (value === "{") {
                stack.push({
                    object: true,
                    expectKey: true,
                    key: "",
                    pos: stack.length === 1 && top.object && top.key === "pos"
                });
            } else if (value === "[") {
                stack.push({ object: false });
            } else if (value === "}" || value === "]") {
                stack.pop();
            } else if (value === "," && top && top.object) {
                top.expectKey = true;
            } else if (value.charAt(0) === '"' && top && top.object && top.expectKey) {
                top.key = JSON.parse(value);
                top.expectKey = false;
            } else if (value === "true" && stack.length === 2 && top.pos && top.key === "requestAd") {
                ranges.push([match.index, token.lastIndex]);
            }
        }
        for (var i = ranges.length - 1; i >= 0; i--) {
            body = body.slice(0, ranges[i][0]) + "false" + body.slice(ranges[i][1]);
        }
        return body;
    }

    if (getInfo.test(url)) {
        // 使用记录中无广告响应的成功码与空列表结构，不回传用户信息。
        log("getInfo：已返回无广告配置");
        $done({
            response: {
                status: 200,
                headers: {
                    "Content-Type": "application/json; charset=utf-8",
                    "Cache-Control": "no-store"
                },
                body: '{"ret":0,"msg":"","rpt_msg_pos_ad_info":[],"rpt_msg_neg_feedback":[],"ad_cache_list":[]}'
            }
        });
        return;
    }

    if (!posconfig.test(url) || typeof $response !== "object" || typeof $response.body !== "string") {
        $done({});
        return;
    }

    try {
        var body = $response.body;
        var data = JSON.parse(body);
        if (!data || data.retCode !== 0 || !data.pos || data.pos.requestAd !== true) {
            $done({});
            return;
        }

        // 仅替换布尔字面量，保留其余 JSON 文本中的整数精度与格式。
        var updated = disableRequestAd(body);
        if (updated === body) {
            $done({});
            return;
        }

        var result = { body: updated };
        if ($response.headers && typeof $response.headers === "object") {
            var headers = {};
            Object.keys($response.headers).forEach(function (key) {
                if (!/^(?:content-length|content-encoding|transfer-encoding)$/i.test(key)) {
                    headers[key] = $response.headers[key];
                }
            });
            result.headers = headers;
        }
        log("posconfig：已关闭 requestAd");
        $done(result);
    } catch (error) {
        $done({});
    }
})();
