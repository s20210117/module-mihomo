// YouTube Protobuf ad filtering. Schema references: Maasea/sgmodule (Apache-2.0).
// Decode only known message edges; retain unknown fields and 64-bit values verbatim.
(function () {
    "use strict";

    var argument = typeof $argument === "string" ? $argument : "";
    var capture = /(?:^|&)phase=capture(?:&|$)/.test(argument);
    var debug = !/(?:^|&)debug=false(?:&|$)/i.test(argument);
    var finished = false, timer = null, collector = "";
    var MAX_BYTES = 8388608, MAX_FIELDS = 80000, budget = 0;
    var ads = { playerPlacements: 0, playerSlots: 0, feedCards: 0, shortsCards: 0 };
    var structure = { topFields: [], messages: [], layouts: [], ads: ads, truncated: false };
    var messageShapes = Object.create(null);
    var schema = {
        Browse: { 9: "Content", 10: "Content" },
        Content: { 58173949: "SingleColumn", 153515154: "Element", 49399797: "SectionList" },
        SingleColumn: { 1: "BrowseTab" },
        BrowseTab: { 58174010: "Tab" },
        Tab: { 4: "Content" },
        Element: { 172660663: "VideoRenderer" },
        VideoRenderer: { 2: "RenderInfo" },
        RenderInfo: { 183314536: "Layout" },
        SectionList: { 1: "Section" },
        Section: { 50195462: "ItemSection", 51845067: "Shelf" },
        ItemSection: { 1: "RichItem" },
        RichItem: { 153515154: "Element" },
        Shelf: { 5: "RichSection" },
        RichSection: { 51431404: "ReelShelf" },
        ReelShelf: { 1: "RichItem" },
        Next: { 7: "NextContent", 8: "Content" },
        NextContent: { 51779735: "NextResult" },
        NextResult: { 1: "Content" },
        Search: { 4: "Content", 7: "Command" },
        Command: { 50195462: "ItemSection", 49399797: "SectionList" },
        Shorts: { 2: "ShortEntry" },
        ShortEntry: { 1: "ShortCommand" },
        ShortCommand: { 139608561: "ReelEndpoint" },
        ReelEndpoint: { 16: "AdClientParams" },
        Watch: { 1: "WatchContent" },
        WatchContent: { 2: "Player", 3: "Next" }
    };

    function log(message) {
        if (debug) {
            try { console.log("[YouTube" + (capture ? "抓广告" : "去广告") + "] " + message); } catch (error) {}
        }
    }

    function done(value) {
        if (!finished) {
            finished = true;
            if (timer !== null) clearTimeout(timer);
            $done(value || {});
        }
    }

    function bytesOf(value) {
        if (value instanceof Uint8Array) return value;
        if (value instanceof ArrayBuffer) return new Uint8Array(value);
        if (ArrayBuffer.isView(value)) return new Uint8Array(value.buffer, value.byteOffset, value.byteLength);
        return null;
    }

    function read32(bytes, cursor) {
        var value = 0, scale = 1;
        for (var i = 0; i < 5; i++) {
            if (cursor.pos >= bytes.length) throw new Error("truncated varint");
            var octet = bytes[cursor.pos++];
            value += (octet & 127) * scale;
            if (value > 4294967295) throw new Error("uint32 overflow");
            if (!(octet & 128)) return value;
            scale *= 128;
        }
        throw new Error("invalid uint32");
    }

    function parse(bytes) {
        var fields = [], cursor = { pos: 0 };
        while (cursor.pos < bytes.length) {
            if (++budget > MAX_FIELDS) throw new Error("field limit");
            var start = cursor.pos, tag = read32(bytes, cursor);
            var number = Math.floor(tag / 8), wire = tag % 8;
            if (!number) throw new Error("zero field");
            var tagEnd = cursor.pos, payload = cursor.pos;
            if (wire === 0) {
                for (var i = 0; ; i++) {
                    if (i === 10 || cursor.pos >= bytes.length) throw new Error("invalid scalar");
                    var octet = bytes[cursor.pos++];
                    if (i === 9 && octet > 1) throw new Error("uint64 overflow");
                    if (!(octet & 128)) break;
                }
            } else if (wire === 1) cursor.pos += 8;
            else if (wire === 5) cursor.pos += 4;
            else if (wire === 2) {
                var length = read32(bytes, cursor);
                payload = cursor.pos;
                cursor.pos += length;
            } else throw new Error("unsupported wire type");
            if (cursor.pos > bytes.length) throw new Error("truncated field");
            fields.push({ number: number, wire: wire, start: start, tagEnd: tagEnd,
                payload: payload, end: cursor.pos });
        }
        return fields;
    }

    function encode32(value) {
        var out = [];
        do {
            var low = value % 128;
            value = Math.floor(value / 128);
            out.push(low + (value ? 128 : 0));
        } while (value);
        return new Uint8Array(out);
    }

    function join(parts) {
        var size = 0, offset = 0;
        parts.forEach(function (part) { size += part.length; });
        var result = new Uint8Array(size);
        parts.forEach(function (part) { result.set(part, offset); offset += part.length; });
        return result;
    }

    function fieldSummary(fields) {
        var counts = Object.create(null), result = [];
        fields.forEach(function (field) {
            var key = field.number + "/" + field.wire;
            if (counts[key]) counts[key].count++;
            else if (result.length < 128) {
                var item = { number: field.number, wire: field.wire, count: 1 };
                counts[key] = item;
                result.push(item);
            } else structure.truncated = true;
        });
        return result;
    }

    function layoutName(bytes) {
        if (!bytes.length) return "";
        var value = "";
        // Only the name before '|' identifies the layout. Its attached data can be large.
        for (var i = 0; i < Math.min(bytes.length, 165); i++) {
            if (bytes[i] === 124) break;
            value += String.fromCharCode(bytes[i]);
        }
        return /^[A-Za-z0-9_.-]{1,160}\.eml$/.test(value) ? value : "";
    }

    function walk(type, bytes, depth, path) {
        if (depth > 32) throw new Error("depth limit");
        var fields = parse(bytes), parts = [], changed = false, ad = false, seen = Object.create(null);
        if (depth === 0) structure.topFields = fieldSummary(fields);
        if (capture) {
            var summary = fieldSummary(fields);
            var shapeKey = path + ":" + type + ":" + JSON.stringify(summary);
            if (!messageShapes[shapeKey]) {
                if (structure.messages.length < 128) {
                    structure.messages.push({ path: path, type: type, fields: summary });
                    messageShapes[shapeKey] = true;
                } else structure.truncated = true;
            }
        }
        // Player field numbers are specific to this message, never to ad_break/UMP.
        var player = type === "Player" && fields.some(function (f) { return f.number === 2 && f.wire === 2; });
        fields.forEach(function (field) {
            var raw = bytes.subarray(field.start, field.end);
            if (player && field.wire === 2 && (field.number === 7 || field.number === 68)) {
                if (field.number === 7) ads.playerPlacements++;
                else ads.playerSlots++;
                changed = true;
                return;
            }
            if (type === "Layout" && field.number === 1 && field.wire === 2) {
                var layout = layoutName(bytes.subarray(field.payload, field.end));
                // Protobuf singular fields use their last occurrence.
                ad = layout === "inline_injection_entrypoint_layout.eml";
                if (capture && layout && structure.layouts.indexOf(layout) < 0) {
                    if (structure.layouts.length < 128) structure.layouts.push(layout);
                    else structure.truncated = true;
                }
            }
            if (type === "AdClientParams" && field.number === 1 && field.wire === 0) {
                ad = false;
                for (var b = field.payload; b < field.end; b++) if (bytes[b] & 127) ad = true;
            }
            var childType = schema[type] && schema[type][field.number];
            if (childType && field.wire === 2) {
                if (/^(?:RichItem|Element|VideoRenderer|RenderInfo|ShortEntry|ShortCommand|ReelEndpoint)$/.test(type)) {
                    if (seen[field.number]) throw new Error("ambiguous renderer");
                    seen[field.number] = true;
                }
                var child = walk(childType, bytes.subarray(field.payload, field.end), depth + 1, path + "." + field.number);
                if ((childType === "RichItem" || childType === "ShortEntry") && child.ad) {
                    if (childType === "RichItem") ads.feedCards++;
                    else ads.shortsCards++;
                    changed = true;
                    return;
                }
                if (/^(?:RichItem|Element|VideoRenderer|RenderInfo|ShortEntry|ShortCommand|ReelEndpoint)$/.test(type)) {
                    ad = ad || child.ad;
                }
                if (child.changed) {
                    raw = join([bytes.subarray(field.start, field.tagEnd), encode32(child.bytes.length), child.bytes]);
                    changed = true;
                }
            }
            parts.push(raw);
        });
        return { bytes: changed && !capture ? join(parts) : bytes, changed: changed && !capture, ad: ad };
    }

    function upload(record) {
        var configured = /(?:^|&)collector=([^&]*)/.exec(argument);
        if (configured) {
            try { collector = decodeURIComponent(configured[1]); } catch (error) {}
        }
        if (!/^https?:\/\/[^/?#\s]+\/[^#\s]*$/i.test(collector)) return done();
        timer = setTimeout(function () { log("接收器超时"); done(); }, 1400);
        $httpClient.post({ url: collector, headers: {
            "Content-Type": "application/json", "X-YOUTUBE-Capture": "v1"
        }, body: JSON.stringify(record), timeout: 1 }, function (error, answer) {
            log(error ? "发送失败" : "接收器 HTTP " + (answer && (answer.status || answer.statusCode)));
            done();
        });
    }

    try {
        var request = typeof $request === "object" && $request ? $request : {};
        var response = typeof $response === "object" && $response ? $response : {};
        var target = /^https:\/\/(youtubei(?:-att)?\.googleapis\.com)(?::443)?\/youtubei\/v1\/(browse|next|player(?:\/ad_break)?|search|reel\/reel_watch_sequence|get_watch)(?:\?[^#]*)?$/i.exec(request.url || "");
        if (!target) return done();
        var endpoint = target[2].toLowerCase();
        var status = Number(response.statusCode || response.status || 0);
        var bytes = bytesOf(response.body), format = "empty", result = null;
        if (typeof response.body === "string" && response.body) format = "text";
        if (bytes && bytes.length) {
            format = "protobuf";
            if (bytes.length > MAX_BYTES) format = "oversized";
            else if (status >= 200 && status < 300) {
                var roots = { browse: "Browse", next: "Next", player: "Player", search: "Search",
                    "reel/reel_watch_sequence": "Shorts", get_watch: "Watch", "player/ad_break": "AdBreak" };
                try { result = walk(roots[endpoint], bytes, 0, "$"); }
                catch (error) {
                    format = "unparsed";
                    result = null;
                    structure = { topFields: [], messages: [], layouts: [], ads: {
                        playerPlacements: 0, playerSlots: 0, feedCards: 0, shortsCards: 0
                    }, truncated: true };
                }
            } else format = "http-error";
        }
        var counts = structure.ads;
        log(endpoint + " | HTTP " + status + " | " + format + " | 播放器=" +
            (counts.playerPlacements + counts.playerSlots) + " 信息流=" + counts.feedCards +
            " Shorts=" + counts.shortsCards + (capture ? " | 响应原样放行" : "") +
            (format === "unparsed" ? " | 解析失败，原样放行" : structure.truncated ? " | 结构记录已截断" : ""));
        if (!capture) {
            return done(result && result.changed ? { body: result.bytes } : {});
        }
        var method = String(request.method || "").toUpperCase();
        if (!/^(?:GET|POST|HEAD)$/.test(method)) method = "";
        return upload({ version: 1, capturedAt: Date.now(),
            request: { method: method, url: "https://" + target[1].toLowerCase() + "/youtubei/v1/" + endpoint },
            response: { status: status, format: format, bodyBytes: bytes ? bytes.length : 0 },
            structure: structure });
    } catch (error) {
        log("处理异常，响应保持原样");
        done();
    }
})();
