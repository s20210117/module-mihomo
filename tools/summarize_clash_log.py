#!/usr/bin/env python3
"""Summarize module hits and core routes without emitting URL query values."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re


def clean(value):
    value = re.sub(r"https?://[^\s\"<>]+", lambda m: m.group(0).split("?")[0] +
                   ("?<omitted>" if "?" in m.group(0) else ""), value)
    return re.sub(r"\b[0-9a-f]{24,}\b", "[id]", value, flags=re.I)


def diagnostic_payload(line, marker):
    if marker not in line:
        return None
    payload = line.split(marker, 1)[1].strip()
    try:
        value = json.loads(payload)
    except ValueError:
        try:
            value = json.loads(payload.replace('\\"', '"'))
        except ValueError:
            return None
    return value if isinstance(value, dict) else None


def startup_path(line):
    value = diagnostic_payload(line, "[虎牙回前台诊断]")
    if not isinstance(value, dict) or value.get("phase") not in ("request", "response"):
        return None
    if value.get("host") not in {"cdn.wup.huya.com", "livewebbs2.msstatic.com", "qn-livewebbs2pcdn.msstatic.com"}:
        return None
    path = value.get("path")
    if not isinstance(path, str) or not path.startswith("/") or "?" in path or "#" in path:
        return None
    result = {key: value[key] for key in ("phase", "method", "host", "path") if key in value}
    if value.get("scheme") in ("http", "https"):
        result["scheme"] = value["scheme"]
    if type(value.get("status")) is int and 100 <= value["status"] <= 599:
        result["status"] = value["status"]
    keys = value.get("query_keys")
    if isinstance(keys, list):
        result["query_keys"] = [key for key in keys[:32] if isinstance(key, str) and
                                re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,47}", key)]
    if value.get("known_method_hint") == "getMSplash":
        result["known_method_hint"] = "getMSplash"
    return result


HTTPDNS_MARKERS = ("mobileui/getMSplash", "getMSplash", "mobileui", "queryHttpDns")
HTTPDNS_KEYS = ("service", "servant", "function", "method", "sServantName", "sFuncName",
                "host", "hosts", "domain", "domains", "dns", "queries", "request", "requests",
                "data", "params", "list", "cmd", "command", "uri", "path", "url", "version", "type")


def startup_httpdns(line):
    value = diagnostic_payload(line, "[虎牙HTTPDNS诊断]")
    if not isinstance(value, dict) or any(value.get(key) != expected for key, expected in (
            ("phase", "request"), ("method", "POST"), ("scheme", "http"), ("host", "cdn.wup.huya.com"))):
        return None
    if value.get("path") not in ("/launch/queryHttpDns", "/launch/queryHttpDns/"):
        return None
    result = {key: value[key] for key in ("phase", "method", "scheme", "host", "path")}
    choices = {
        "content_type": {"application/json", "application/x-www-form-urlencoded",
                         "application/octet-stream", "application/x-protobuf", "text/plain", "other", "missing"},
        "content_encoding": {"absent", "identity", "gzip", "deflate", "br", "zstd", "other"},
        "body_kind": {"string", "arraybuffer", "uint8array", "typed-array"},
        "scan_state": {"missing-body", "unsupported-body", "empty-body", "encoded-body", "scanned"},
        "format": {"not-decoded", "text", "binary-unclassified", "json", "json-invalid", "form", "form-invalid"},
        "body_completeness": {"unknown"},
    }
    for key, allowed in choices.items():
        if isinstance(value.get(key), str) and value[key] in allowed:
            result[key] = value[key]
    for key in ("scan_limit", "content_length", "body_chars", "body_bytes", "scanned_chars", "scanned_bytes"):
        number = value.get(key)
        if type(number) is int and 0 <= number < 10**15:
            result[key] = number
    for key in ("length_mismatch", "scan_limited", "structure_limited"):
        if type(value.get(key)) is bool:
            result[key] = value[key]
    for key, allowed in (("known_markers", HTTPDNS_MARKERS), ("field_keys", HTTPDNS_KEYS)):
        items = value.get(key)
        result[key] = [item for item in allowed if isinstance(items, list) and item in items]
    return result


def startup_httpdns_skip(line):
    """Keep engine skips separate from scripts that actually examined a body."""
    match = re.search(
        r"\[modules\] body skipped http://cdn\.wup\.huya\.com(?::80)?"
        r"(?P<path>/launch/queryHttpDns/?)(?:\?[^\s]*)?: (?P<reason>.*?)"
        r"; script huya-startup-httpdns-request not run(?:$|\s)", line)
    if not match:
        return None
    result = {"phase": "request", "scheme": "http", "host": "cdn.wup.huya.com",
              "path": match["path"], "script": "huya-startup-httpdns-request",
              "body_accessed": False, "reason": "body-skipped"}
    encoding = re.fullmatch(r"its encoding cannot be read here \(([^)]*)\)", match["reason"])
    if encoding:
        result["reason"] = "content-encoding-not-readable"
        result["content_encodings"] = [item if item in {"gzip", "x-gzip", "deflate", "br", "zstd", "identity"}
                                       else "other" for item in
                                       (x.strip().lower() for x in encoding[1].split(",")[:8])]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--keyword", action="append", default=[])
    args = parser.parse_args()
    keywords = [x.lower() for x in args.keyword]
    events, routes = Counter(), Counter()
    first = {}
    route_bounds = {}
    timeline = []
    path_diagnostics = []
    httpdns_diagnostics = []
    httpdns_skips = []
    cli_entries = 0
    for number, line in enumerate(args.input.read_text(errors="replace").splitlines(), 1):
        from_cli = False
        if line.lstrip().startswith("{"):
            try:
                frame = json.loads(line)
            except ValueError:
                frame = None
            if (isinstance(frame, dict) and frame.get("cli") == 1 and frame.get("ok") is True
                    and isinstance(frame.get("data"), dict) and isinstance(frame["data"].get("payload"), str)):
                line = frame["data"]["payload"]
                from_cli = True
                cli_entries += 1
        event_time = None if from_cli else (line.split()[0] if line.split() else None)
        if "go-phase=" in line or keywords and not any(k in line.lower() for k in keywords):
            continue
        diagnostic = startup_path(line)
        if diagnostic:
            path_diagnostics.append({"line": number, "time": event_time, **diagnostic})
        httpdns = startup_httpdns(line)
        if "[虎牙HTTPDNS诊断]" in line:
            if httpdns is None:
                continue
            httpdns_diagnostics.append({"line": number, "time": event_time, **httpdns})
        skipped = startup_httpdns_skip(line)
        if skipped:
            httpdns_skips.append({"line": number, "time": event_time, **skipped})
        match = re.search(r'--> ([^\s]+).*?using (.*?)"?$', line)
        if match:
            key = (match[1], match[2])
            routes[key] += 1
            point = {"line": number, "time": event_time}
            bounds = route_bounds.setdefault(key, {"first": point})
            bounds["last"] = point
            continue
        if (httpdns or "[modules]" in line or "[script]" in line or "[虎牙回前台诊断]" in line or
                "script " in line and "downloaded from" in line):
            if httpdns:
                event = "[虎牙HTTPDNS诊断] " + json.dumps(httpdns, ensure_ascii=False)
            elif skipped:
                event = "[modules] HTTPDNS body skipped " + json.dumps(skipped, ensure_ascii=False)
            else:
                event = clean(re.sub(r"^.*?\[(modules|script)\]", r"[\1]", line))
            events[event] += 1
            first.setdefault(event, {"line": number, "time": None if from_cli else line[:24].strip()})
            timeline.append({"line": number, "time": event_time, "event": event})
    result = {"input": str(args.input.resolve()),
              "events": [{"count": n, **first[e], "event": e} for e, n in events.most_common()],
              "routes": [{"target": target, "route": route, "count": n,
                          **route_bounds[(target, route)]} for (target, route), n in routes.items()],
              "timeline": timeline, "path_diagnostics": path_diagnostics, "cli_entries": cli_entries,
              "httpdns_diagnostics": httpdns_diagnostics,
              "httpdns_skips": httpdns_skips,
              "httpdns_summary": {
                  "records": len(httpdns_diagnostics),
                  "scan_states": dict(Counter(x.get("scan_state", "unknown") for x in httpdns_diagnostics)),
                  "marker_hits": dict(Counter(marker for x in httpdns_diagnostics for marker in x["known_markers"])),
                  "splash_marker_records": sum(any(marker in x["known_markers"] for marker in
                                                    ("getMSplash", "mobileui/getMSplash")) for x in httpdns_diagnostics),
                  "engine_skipped_records": len(httpdns_skips),
                  "engine_skip_reasons": dict(Counter(x["reason"] for x in httpdns_skips)),
                  "engine_skip_encodings": dict(Counter(coding for x in httpdns_skips
                                                        for coding in x.get("content_encodings", []))),
              }}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "event_groups": len(events), "route_groups": len(routes)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
