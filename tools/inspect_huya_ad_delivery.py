#!/usr/bin/env python3
"""Link exported Tencent ad responses with observed asset/report requests."""

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from inspect_huya_capture_coverage import timestamp


def url(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return None
        return parsed.hostname.lower(), parsed.path, parse_qs(parsed.query)
    except ValueError:
        return None


def urls(value, depth=0):
    if depth > 12:
        return
    if isinstance(value, str):
        parsed = url(value)
        if parsed:
            yield parsed
        elif value.lstrip().startswith(("{", "[")) and len(value) <= 65536:
            try:
                nested = json.loads(value)
            except ValueError:
                return
            yield from urls(nested, depth + 1)
    elif isinstance(value, dict):
        for child in value.values():
            yield from urls(child, depth + 1)
    elif isinstance(value, list):
        for child in value:
            yield from urls(child, depth + 1)


def request_context(root, record):
    details = record.get("request") or {}
    if details.get("format") != "form-urlencoded" or not details.get("body_path"):
        return {}
    path = (root / details["body_path"]).resolve()
    if root not in path.parents:
        raise ValueError("Request body path outside decoded/")
    try:
        pairs = json.loads(path.read_text())
        ext = next(item["value"] for item in pairs if item.get("name") == "ext")
        req = json.loads(ext).get("req")
        if isinstance(req, str):
            req = json.loads(req)
        if not isinstance(req, dict):
            return {}
    except (ValueError, TypeError, KeyError, AttributeError, StopIteration):
        return {}
    result = {key: req[key] for key in ("warm_boot", "prld", "oneshot", "placement_type")
              if key in req and type(req[key]) in (bool, int)}
    package = req.get("c_pkgname")
    if isinstance(package, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_.]{2,99}", package):
        result["c_pkgname"] = package
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("--after-seq", type=int, default=0)
    parser.add_argument("--audit", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    index = args.index.resolve()
    root = index.parent
    index_text = index.read_text()
    records = [json.loads(line) for line in index_text.splitlines() if line.strip()]
    audit = {}
    if args.audit:
        audit = {x["seq"]: {k: x[k] for k in ("domainReject", "rewriteActions") if k in x}
                 for x in json.loads(args.audit.read_text()).get("matches", []) if x.get("app") == "huya"}
    requests = defaultdict(list)
    for record in records:
        uri = str(record.get("uri") or "")
        address = uri if uri.startswith(("http://", "https://")) else "https://" + str(record.get("host") or "") + uri
        parsed = url(address)
        if parsed:
            requests[parsed[:2]].append((record, parsed[2]))

    def observed(parsed, delivery_time, tracking=False):
        host, path, query = parsed
        keys = [key for key in ("viewid", "i", "oid", "cid") if key in query] if tracking else list(query)
        if tracking and not any(key in keys for key in ("viewid", "i", "oid")):
            return []
        return [{"seq": record.get("seq"), "time": record.get("time"),
                 "status": record.get("status"), "rule_match": audit.get(record.get("seq")),
                 "matched_query_keys": keys} for record, parameters in requests[(host, path)]
                if delivery_time is not None and timestamp(record.get("time")) is not None
                and timestamp(record["time"]) >= delivery_time
                and all(query[key] == parameters.get(key) for key in keys)]

    deliveries, errors = [], []
    for record in records:
        if type(record.get("seq")) is not int or record["seq"] <= args.after_seq:
            continue
        if record.get("host") != "us.l.qq.com" or urlsplit(record.get("uri") or "").path != "/exapp":
            continue
        details = record.get("response") or {}
        if details.get("format") != "json" or not details.get("body_path"):
            continue
        body = (root / details["body_path"]).resolve()
        if root not in body.parents:
            raise ValueError("Body path outside decoded/")
        try:
            response = json.loads(body.read_text())
            groups = response.get("data", {})
            if not isinstance(groups, dict):
                raise ValueError("Unknown ad response layout")
            ads = []
            for group in groups.values():
                if isinstance(group, dict) and isinstance(group.get("list"), list):
                    ads.extend(item for item in group["list"] if isinstance(item, dict))
        except (ValueError, AttributeError) as error:
            errors.append({"seq": record["seq"], "error": type(error).__name__})
            continue
        items = []
        delivery_time = timestamp(record.get("time"))
        for position, ad in enumerate(ads):
            empty = ad.get("is_empty")
            state = "empty" if empty is True or type(empty) is int and empty == 1 else (
                "nonempty" if empty is False or type(empty) is int and empty == 0 else "unmarked")
            assets = []
            seen = set()
            for field in ("img", "materials", "live_video_info", "creative_feature_data_json",
                          "display_info", "popup_poster_info"):
                for parsed in urls(ad.get(field)):
                    host, path, query = parsed
                    key = host, path, json.dumps(query, sort_keys=True)
                    if key in seen:
                        continue
                    seen.add(key)
                    assets.append({"field": field, "host": host,
                                   "path": re.sub(r"[0-9a-fA-F]{16,}", ":asset", path),
                                   "requests": observed(parsed, delivery_time)})
            reports = []
            for field in ("apurl", "original_exposure_url"):
                parsed = url(ad.get(field))
                if parsed:
                    reports.append({"field": field, "host": parsed[0], "path": parsed[1],
                                    "requests": observed(parsed, delivery_time, tracking=True)})
            references = []
            for field, value in ad.items():
                kind = ("tracking" if field in {"apurl", "original_exposure_url", "effect_url",
                                                "stay_report_url", "landing_page_report_url"} else
                        "material" if field in {"img", "ad_icon", "materials", "live_video_info",
                                                "creative_feature_data_json", "display_info", "popup_poster_info"} else
                        "navigation" if field in {"rl", "reltarget", "dest_info", "mqq_landing_page",
                                                  "app_landing_page", "jump_android_market_info"} else "unclassified")
                for parsed in urls(value):
                    references.append({"field": field, "kind": kind, "host": parsed[0],
                                       "path": re.sub(r"[0-9a-fA-F]{16,}", ":asset", parsed[1]),
                                       "requests": observed(parsed, delivery_time, tracking=kind == "tracking")})
            items.append({"index": position, "state": state, "assets": assets, "reports": reports,
                          "references": references})
        deliveries.append({"seq": record["seq"], "time": record.get("time"),
                           "body_path": details["body_path"], "truncated": details.get("truncated"),
                           "request_context": request_context(root, record),
                           "list_size": len(items), "nonempty_items": sum(x["state"] == "nonempty" for x in items),
                           "empty_items": sum(x["state"] == "empty" for x in items),
                           "unmarked_items": sum(x["state"] == "unmarked" for x in items),
                           "rule_match": audit.get(record["seq"]), "items": items})
    gaps = {}
    for delivery in deliveries:
        for item in delivery["items"]:
            for reference in item["references"]:
                for request in reference["requests"]:
                    if request["rule_match"] is not None:
                        continue
                    gap = gaps.setdefault(request["seq"], {"seq": request["seq"], "time": request["time"],
                        "host": reference["host"], "path": reference["path"], "source_references": []})
                    edge = {"response_seq": delivery["seq"], "ad_index": item["index"],
                            "ad_state": item["state"], "kind": reference["kind"], "field": reference["field"]}
                    if edge not in gap["source_references"]:
                        gap["source_references"].append(edge)
    result = {"input": str(index), "index_sha256": hashlib.sha256(index_text.encode()).hexdigest(),
              "indexed_records": len(records), "after_seq": args.after_seq, "deliveries": deliveries, "errors": errors,
              "summary": {"responses": len(deliveries),
                          "nonempty_items": sum(x["nonempty_items"] for x in deliveries),
                          "empty_items": sum(x["empty_items"] for x in deliveries),
                          "module_gap_requests": len(gaps) if args.audit else None},
              "observed_references_not_matched_by_module": list(gaps.values()) if args.audit else [],
              "notes": ["Shared SDK responses are not automatically attributed to a particular app.",
                        "Matches compare supplied URL query parameters; temporal proximity alone does not establish causality.",
                        "Matches must occur at or after the source request time; matches are not claimed as unique causal attribution.",
                        "Asset URLs use known structured material fields and plain nested JSON; unknown envelopes are not reconstructed.",
                        "Rule matches are offline audit results, not proof of filtering during capture.",
                        "Request context retains observed bundle/flags without assigning meanings to numeric flags.",
                        "URL query values and advertising/account/device identifiers are not exported."]}
    output = args.output.resolve() if args.output else root / "huya-ad-delivery-review.json"
    if output == index or root not in output.parents or root / "bodies" in output.parents:
        raise ValueError("Use a report path inside decoded/ and outside bodies/")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "responses": len(deliveries), "errors": len(errors)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
