(function () {
    "use strict";

    var SCAN_LIMIT = 65536;
    var MARKERS = ["mobileui/getMSplash", "getMSplash", "mobileui", "queryHttpDns"];
    // Fixed schema vocabulary only; arbitrary object keys can themselves contain identifiers.
    var FIELD_KEYS = ["service", "servant", "function", "method", "sServantName", "sFuncName",
        "host", "hosts", "domain", "domains", "dns", "queries", "request", "requests",
        "data", "params", "list", "cmd", "command", "uri", "path", "url", "version", "type"];

    function header(name) {
        var headers = $request.headers || {}, keys = Object.keys(headers);
        for (var i = 0; i < keys.length; i++) {
            if (keys[i].toLowerCase() === name) return String(headers[keys[i]]);
        }
        return "";
    }

    function inspectBody(entry) {
        var result = { phase: "request", method: entry.method, scheme: entry.scheme,
            host: entry.host, path: entry.path, scan_limit: SCAN_LIMIT,
            scan_state: "missing-body", body_completeness: "unknown", known_markers: [], field_keys: [] };
        var contentType = header("content-type").split(";", 1)[0].trim().toLowerCase();
        result.content_type = ["application/json", "application/x-www-form-urlencoded",
            "application/octet-stream", "application/x-protobuf", "text/plain"].indexOf(contentType) >= 0
            ? contentType : (contentType ? "other" : "missing");
        var encoding = header("content-encoding").trim().toLowerCase();
        result.content_encoding = !encoding ? "absent" :
            (["identity", "gzip", "deflate", "br", "zstd"].indexOf(encoding) >= 0 ? encoding : "other");
        var length = header("content-length").trim();
        if (/^\d{1,15}$/.test(length)) result.content_length = Number(length);

        var body = $request.body, bytes = null, text = "", ascii = "", units = 0;
        if (body === undefined || body === null) return result;
        if (typeof body === "string") {
            result.body_kind = "string";
            result.body_chars = body.length;
            units = body.length;
            text = body.slice(0, SCAN_LIMIT);
            ascii = body.slice(0, SCAN_LIMIT + 1);
            result.scanned_chars = text.length;
        } else {
            if (body instanceof ArrayBuffer) {
                bytes = new Uint8Array(body);
                result.body_kind = "arraybuffer";
            } else if (ArrayBuffer.isView(body)) {
                bytes = new Uint8Array(body.buffer, body.byteOffset, body.byteLength);
                result.body_kind = body instanceof Uint8Array ? "uint8array" : "typed-array";
            } else {
                result.scan_state = "unsupported-body";
                return result;
            }
            units = bytes.length;
            result.body_bytes = units;
            result.scanned_bytes = Math.min(units, SCAN_LIMIT);
            if (result.content_length !== undefined && (!encoding || encoding === "identity")) {
                result.length_mismatch = units !== result.content_length;
            }
            var chars = [];
            for (var i = 0; i < Math.min(units, SCAN_LIMIT + 1); i++) chars.push(String.fromCharCode(bytes[i]));
            ascii = chars.join("");
            // Strict UTF-8 for structured text; raw bytes remain available for literal marker scanning.
            try {
                var escaped = [];
                for (var j = 0; j < Math.min(units, SCAN_LIMIT); j++) {
                    escaped.push("%" + (bytes[j] + 256).toString(16).slice(1));
                }
                text = decodeURIComponent(escaped.join(""));
            } catch (error) { text = ""; }
        }
        result.scan_limited = units > SCAN_LIMIT;
        if (!units) { result.scan_state = "empty-body"; return result; }
        var compressed = bytes && ((bytes[0] === 31 && bytes[1] === 139) ||
            (bytes[0] === 40 && bytes[1] === 181 && bytes[2] === 47 && bytes[3] === 253) ||
            (bytes.length >= 2 && (bytes[0] & 15) === 8 && (bytes[0] >> 4) <= 7 &&
                ((bytes[0] << 8) + bytes[1]) % 31 === 0));
        if ((encoding && encoding !== "identity") || compressed) {
            result.scan_state = "encoded-body";
            result.format = "not-decoded";
            return result;
        }
        result.scan_state = "scanned";

        function findMarkers(value, limit) {
            MARKERS.forEach(function (marker) {
                var start = 0, at;
                while ((at = value.indexOf(marker, start)) >= 0) {
                    var end = at + marker.length;
                    if (end <= limit && (at === 0 || !/[A-Za-z0-9_]/.test(value.charAt(at - 1))) &&
                            (end === value.length || !/[A-Za-z0-9_]/.test(value.charAt(end)))) {
                        if (result.known_markers.indexOf(marker) < 0) result.known_markers.push(marker);
                        break;
                    }
                    start = end;
                }
            });
        }
        function field(key) {
            if (FIELD_KEYS.indexOf(key) >= 0 && result.field_keys.indexOf(key) < 0) result.field_keys.push(key);
        }
        findMarkers(ascii, SCAN_LIMIT);
        result.format = text && !/[\x00-\x08\x0b\x0c\x0e-\x1f]/.test(text) ? "text" : "binary-unclassified";
        // A prefix is not a whole JSON/form document. Preserve only literal hits when scan-limited.
        if (result.scan_limited) return result;
        if (/^\s*[\[{]/.test(text) || contentType === "application/json") {
            try {
                var root = JSON.parse(text), visited = 0;
                function walk(value, depth) {
                    if (++visited > 256 || depth > 6) { result.structure_limited = true; return; }
                    if (typeof value === "string") findMarkers(value, value.length);
                    if (!value || typeof value !== "object") return;
                    var keys = Object.keys(value);
                    for (var k = 0; k < keys.length; k++) {
                        if (visited >= 256) { result.structure_limited = true; break; }
                        field(keys[k]);
                        findMarkers(keys[k], keys[k].length);
                        walk(value[keys[k]], depth + 1);
                    }
                }
                walk(root, 0);
                result.format = "json";
            } catch (error) { result.format = "json-invalid"; }
        } else if (contentType === "application/x-www-form-urlencoded" || /^[A-Za-z_][A-Za-z0-9_.-]*=/.test(text)) {
            if (!text) { result.format = "form-invalid"; return result; }
            var parts = text.split("&");
            result.format = "form";
            if (parts.length > 128) result.structure_limited = true;
            try {
                parts.slice(0, 128).forEach(function (part) {
                    var at = part.indexOf("="), key = at < 0 ? part : part.slice(0, at);
                    field(decodeURIComponent(key.replace(/\+/g, " ")));
                    if (at >= 0) {
                        var value = decodeURIComponent(part.slice(at + 1).replace(/\+/g, " "));
                        findMarkers(value, value.length);
                    }
                });
            } catch (error) { result.format = "form-invalid"; }
        }
        return result;
    }

    try {
        if (typeof $argument === "string" && /(?:^|&)debug=false(?:&|$)/i.test($argument)) return;
        if (typeof $request !== "object" || !$request) return;
        var url = String($request.url || "");
        var match = /^(http):\/\/(cdn\.wup\.huya\.com|livewebbs2\.msstatic\.com|qn-livewebbs2pcdn\.msstatic\.com)(?::(80))?(\/[^?#]*)/i.exec(url);
        if (!match) return;
        var scheme = match[1].toLowerCase();
        var host = match[2].toLowerCase();

        var path = match[4]
            .replace(/[a-f0-9]{16,}/gi, ":asset")
            .replace(/\d{8,}/g, ":id")
            .slice(0, 256);
        var method = String($request.method || "GET").toUpperCase();
        if (!/^(?:GET|POST|HEAD|OPTIONS|PUT|PATCH|DELETE)$/.test(method)) method = "OTHER";

        var response = typeof $response === "object" && $response;
        var entry = { phase: response ? "response" : "request", method: method,
            scheme: scheme, host: host, path: path };
        var query = url.indexOf("?");
        if (query >= 0) {
            var keys = [];
            url.slice(query + 1).split("#")[0].split("&").slice(0, 32).forEach(function (part) {
                var key = part.split("=", 1)[0];
                if (/^[A-Za-z_][A-Za-z0-9_]{0,47}$/.test(key) && keys.indexOf(key) < 0) keys.push(key);
            });
            if (keys.length) entry.query_keys = keys;
        }
        // Only this previously observed RPC name is emitted, never arbitrary query values.
        if (/(?:^|[^A-Za-z0-9_])getMSplash(?:[^A-Za-z0-9_]|$)/.test(url)) entry.known_method_hint = "getMSplash";
        if (response) {
            var status = String(response.status || "").match(/(?:^|\s)([1-5]\d\d)(?:\s|$)/);
            if (status) entry.status = Number(status[1]);
        }
        console.log("[虎牙回前台诊断] " + JSON.stringify(entry));
        if (typeof $argument === "string" && /(?:^|&)phase=httpdns(?:&|$)/.test($argument) &&
                !response && method === "POST" && host === "cdn.wup.huya.com" &&
                /^\/launch\/queryHttpDns\/?$/.test(match[4])) {
            console.log("[虎牙HTTPDNS诊断] " + JSON.stringify(inspectBody(entry)));
        }
    } catch (error) {
        // Diagnostics must not alter normal responses when logging is unavailable.
    } finally {
        $done({});
    }
})();
