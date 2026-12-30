#!/usr/bin/env python3
"""Check existing HTTP export coverage before requesting more client diagnostics."""

import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo


def timestamp(value):
    if not isinstance(value, str):
        return None
    # Older system Python accepts only certain fractional second lengths.
    value = re.sub(r"\.(\d{1,9})(?=Z$|[+-]\d{2}:\d{2}$)",
                   lambda m: "." + m[1].ljust(6, "0")[:6], value)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo is not None else None
    except ValueError:
        return None


def inspect(source, snapshot_bytes=None):
    source = source.resolve()
    source_bytes = source.stat().st_size
    limit = source_bytes if snapshot_bytes is None else snapshot_bytes
    if type(limit) is not int or not 0 <= limit <= source_bytes:
        raise ValueError("Snapshot boundary outside source file")
    records = invalid = invalid_times = 0
    first = last = None
    ports, matches = Counter(), []
    with source.open("rb") as stream:
        remaining = limit
        while remaining:
            line = stream.readline(remaining)
            if not line:
                break
            remaining -= len(line)
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                if not isinstance(record, dict):
                    raise ValueError("not an object")
            except (ValueError, UnicodeError):
                invalid += 1
                continue
            records += 1
            time = timestamp(record.get("time"))
            if time is None:
                invalid_times += 1
            else:
                first = time if first is None else min(first, time)
                last = time if last is None else max(last, time)
            port = str(record.get("target") or "").rpartition(":")[2]
            ports[port if port.isdigit() and 0 < int(port) < 65536 else "unknown"] += 1
            host = str(record.get("host") or "").split(":", 1)[0].lower()
            try:
                path = urlsplit(str(record.get("uri") or "")).path
            except ValueError:
                path = ""
            if host == "cdn.wup.huya.com" or path.rstrip("/") in {
                    "/launch/queryHttpDns", "/mobileui/getMSplash", "/getMSplash"}:
                matches.append({"seq": record.get("seq"), "time": time.isoformat() if time else None,
                                "host": host, "path": path, "method": record.get("method"),
                                "request_body_present": bool(record.get("request_body_b64")),
                                "response_body_present": bool(record.get("response_body_b64"))})
    zone = ZoneInfo("Asia/Shanghai")
    return {"input": str(source), "source_bytes": source_bytes, "snapshot_bytes": limit, "records": records,
            "invalid_lines": invalid, "invalid_times": invalid_times, "time_zone": str(zone),
            "min_time": first.astimezone(zone).isoformat() if first else None,
            "max_time": last.astimezone(zone).isoformat() if last else None,
            "target_port_counts": dict(ports), "httpdns_or_splash_url_records": matches}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path, nargs="+")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--decoded-snapshot", action="store_true",
                        help="Use each session's decoded/summary.json byte boundary")
    args = parser.parse_args()
    output = args.output.resolve()
    if output in {p.resolve() for p in args.inputs}:
        raise ValueError("Output must not overwrite a source export")
    sessions = []
    for path in args.inputs:
        boundary = None
        if args.decoded_snapshot:
            summary = json.loads((path.parent / "decoded/summary.json").read_text())
            if Path(summary["input"]).resolve() != path.resolve():
                raise ValueError("Decoder summary belongs to another source")
            boundary = summary["snapshot_bytes"]
        sessions.append(inspect(path, boundary))
    result = {"sessions": sessions, "total_records": sum(x["records"] for x in sessions),
              "note": "HTTP metadata coverage only; a missing URL does not identify every unknown binary body."}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "total_records": result["total_records"],
                      "sessions": len(sessions)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
