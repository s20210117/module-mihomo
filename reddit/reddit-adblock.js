// Reddit GraphQL 广告结构参考：
// https://gist.github.com/srcreigh/2bc8687aace702698d4b8b0b51637bc5
(function () {
    "use strict";

    var debug = !(typeof $argument === "string" && /(?:^|&)debug=false(?:&|$)/i.test($argument));
    var removed = 0, comments = 0, feeds = 0, result = {}, reason = "";

    function object(value) {
        return value !== null && typeof value === "object" && !Array.isArray(value);
    }

    // 客户端独立执行各脚本；三个 JSON 过滤器内置相同的 ES5 数字保护逻辑。
    function losslessJSON(text) {
        var prefix = "__mihomo_json_number_", originals = Object.create(null), count = 0;
        // 字符串也可能用 Unicode 转义拼出标记，选前先解码这些 ASCII 字符。
        var decoded = text.replace(/\\u([0-9a-f]{4})/gi, function (_, hex) {
            return String.fromCharCode(parseInt(hex, 16));
        });
        while (decoded.indexOf(prefix) !== -1) prefix += "_";
        // 只保护值位置的数字，跳过字符串和非法数字键，仍由 JSON.parse 校验语法。
        var protectedText = text.replace(/"(?:\\[\s\S]|[^"\\])*(?:"|\\?$)|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?(?=[ \t\r\n]*(?:[,}\]]|$))/g, function (token) {
            if (token.charAt(0) === '"' || Math.abs(Number(token)) <= 9007199254740991) return token;
            var marker = prefix + count++;
            originals[marker] = token;
            return '"' + marker + '"';
        });
        var markers = new RegExp('"' + prefix + '[0-9]+"', "g");
        return {
            value: JSON.parse(protectedText),
            number: function (value) {
                return typeof value === "string" && Object.prototype.hasOwnProperty.call(originals, value) ? originals[value] : value;
            },
            stringify: function (value) {
                return JSON.stringify(value).replace(markers, function (token) {
                    return originals[token.slice(1, -1)];
                });
            }
        };
    }

    function advert(edge) {
        if (!object(edge) || !object(edge.node)) return false;
        var node = edge.node;
        if (node.__typename === "AdPost") return true;
        return Array.isArray(node.cells) && node.cells.some(function (cell) {
            return object(cell) && cell.__typename === "AdMetadataCell";
        });
    }

    function clean(envelope) {
        if (!object(envelope) || !object(envelope.data)) return;
        var data = envelope.data;
        ["homeV3", "subredditV3", "popularV3", "newsV3", "home"].forEach(function (key) {
            var feed = data[key];
            if (!object(feed) || !object(feed.elements) || !Array.isArray(feed.elements.edges)) return;
            feeds++;
            var before = feed.elements.edges;
            var after = before.filter(function (edge) { return !advert(edge); });
            if (after.length !== before.length) {
                removed += before.length - after.length;
                feed.elements.edges = after;
            }
        });
        var post = data.postInfoById;
        var ads = object(post) && post.pdpCommentsAds;
        if (object(ads) && Array.isArray(ads.adPosts) && ads.adPosts.length) {
            comments += ads.adPosts.length;
            ads.adPosts = [];
        }
    }

    try {
        var request = typeof $request === "object" && $request ? $request : {};
        var response = typeof $response === "object" && $response ? $response : {};
        var status = Number(response.statusCode || response.status || 0);
        if (!/^https:\/\/gql(?:-fed)?\.reddit\.com(?::443)?\/(?:\?[^#]*)?$/i.test(request.url || "")) {
            reason = "接口不在处理范围";
        } else if (status && (status < 200 || status >= 300)) {
            reason = "HTTP " + status + "，保留原响应";
        } else if (typeof response.body !== "string" || !response.body) {
            reason = "没有响应正文";
        } else {
            var json = losslessJSON(response.body);
            var body = json.value;
            if (Array.isArray(body)) body.forEach(clean);
            else clean(body);
            if (removed || comments) result = { body: json.stringify(body) };
            else reason = feeds ? "未发现明确广告" : "未命中已知广告结构";
        }
    } catch (error) {
        result = {};
        reason = "解析异常，保留原响应";
    }
    if (debug) {
        try {
            console.log("[Reddit去广告 1.0.1] 信息流 " + removed + " 条，评论区 " + comments + " 条" +
                (reason ? " | " + reason : ""));
        } catch (error) {}
    }
    $done(result);
})();
