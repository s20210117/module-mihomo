#!/usr/bin/env python3
"""Extract a limited splash/lifecycle timeline from exported Huya telemetry."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from decode_http_jsonl import TarsReader, WireError


CONTROL_KEYS = {
    "start_mode", "result", "ad_scene", "type", "splash_type", "error_code", "err_code", "code",
    "is_cache", "from_cache", "cache_type", "is_preload", "stage", "ad_source", "source",
    "provider", "sdk_type", "ad_type", "network", "status", "success", "load_type", "preload",
    "is_from_cache", "adn_type", "sdk_name", "show_type", "request_type",
    "use_video_cache", "errorcode", "select_type", "is_ams", "is_treaty", "ad_source_old",
    "reason",
}
KNOWN_SKIP_REASONS = {"hasLaunchingHandler", "enterForgroundCheckTime", "enterForegroundCheckTime"}
EVENT = re.compile(r"splash|foreground|background", re.I)
SAFE_WORD = re.compile(r"[A-Za-z0-9_.:/ -]{1,120}")


def correlation(value):
    if not isinstance(value, (str, int)):
        return None
    return hashlib.sha256(str(value).encode()).hexdigest()[:16]


def splash_selection(prop):
    """Retain observed provider/config fields without equating them with SDK slots."""
    info = prop.get("splash_info")
    if isinstance(info, str):
        try:
            info = json.loads(info)
        except ValueError:
            return None
    if not isinstance(info, dict):
        return None
    is_list = isinstance(info.get("splash_info_list"), list)
    rows = info["splash_info_list"] if is_list else [info]
    ads = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        ad = {key: row[key] for key in ("ad_id", "is_ams", "is_admin", "is_treaty", "splash_type", "shake", "slide")
              if key in row and type(row[key]) in (int, bool)}
        for key in ("ad_source", "ad_source_old"):
            if row.get(key) in ("ams", "huya"):
                ad[key] = row[key]
        if row.get("adinfo_id"):
            ad["adinfo_key"] = correlation(row["adinfo_id"])
        if ad:
            ads.append(ad)
    if not ads:
        return None
    result = {"shape": "candidate-list" if is_list else "descriptor", "ads": ads}
    for key in ("cur_id", "next_id"):
        if type(info.get(key)) is int:
            result[key] = info[key]
    if prop.get("ad_source") in ("ams", "huya"):
        result["outer_source"] = prop["ad_source"]
    return result


def controls(value, trail="$", depth=0):
    result = []
    if depth > 12:
        return result
    if isinstance(value, dict):
        for key, child in value.items():
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,80}", key):
                continue
            location = trail + "." + key
            if key == "reason" and (not isinstance(child, str) or child not in KNOWN_SKIP_REASONS):
                continue
            if key in CONTROL_KEYS and (isinstance(child, (bool, int, float)) or child is None or
                                       isinstance(child, str) and SAFE_WORD.fullmatch(child)):
                result.append({"field": location, "value": child})
            result.extend(controls(child, location, depth + 1))
    elif isinstance(value, list):
        for index, child in enumerate(value[:100]):
            result.extend(controls(child, trail + "[" + str(index) + "]", depth + 1))
    elif isinstance(value, str) and value.startswith(("{", "[")) and len(value) <= 65536:
        try:
            result.extend(controls(json.loads(value), trail + "(JSON)", depth + 1))
        except ValueError:
            pass
    return result


def log_maps(data):
    reader = TarsReader(data)
    fields = []
    while reader.offset < len(data):
        field = reader.field()
        if fields and field["tag"] <= fields[-1]["tag"]:
            raise WireError("Unexpected root tag order")
        fields.append(field)
    if [(f["tag"], f["type"]) for f in fields] != [(0, 10), (1, 9)]:
        raise WireError("Not the observed Huya telemetry struct/list envelope")
    for index, entry in enumerate(fields[1]["items"]):
        if entry["type"] != 10:
            raise WireError("Telemetry entry is not a struct")
        maps = [f for f in entry.get("fields", []) if f["tag"] == 0 and f["type"] == 8]
        if len(maps) != 1:
            raise WireError("Missing telemetry map")
        pairs = maps[0].get("items", [])
        item = {}
        for offset in range(0, len(pairs), 2):
            key, value = pairs[offset:offset + 2]
            if key["type"] not in (6, 7) or value["type"] not in (6, 7) or key["text"] in item:
                raise WireError("Not a unique string/string telemetry map")
            item[key["text"]] = value["text"]
        yield index, item


def metric_events(value):
    """Read only the observed statwup event-name/time/attribute-list structure."""
    pending = [(value, 0)]
    inspected = 0
    while pending:
        item, depth = pending.pop()
        inspected += 1
        if depth > 64 or inspected > 150000:
            raise ValueError("Metric structure exceeds inspection limit")
        if isinstance(item, list):
            pending.extend((child, depth + 1) for child in item)
            continue
        if not isinstance(item, dict):
            continue
        fields = item.get("fields", [])
        by_tag = {f.get("tag"): f for f in fields if isinstance(f, dict)}
        name = by_tag.get(0, {}).get("text")
        timestamp = by_tag.get(1, {}).get("value")
        attributes = {}
        if (name in ("huya.splash_ad_interface_funnel_ios", "api.tx_response_time") and
                type(timestamp) is int and by_tag.get(2, {}).get("type") == 9):
            for pair in by_tag[2].get("items", []):
                parts = {f.get("tag"): f for f in pair.get("fields", [])}
                key = parts.get(0, {}).get("text")
                field = parts.get(1, {})
                if key:
                    attributes[key] = field.get("text", field.get("value"))
            if name == "api.tx_response_time":
                rpc_path = attributes.get("path")
                if not isinstance(rpc_path, str) or rpc_path.lstrip("/") != "mobileui/getMSplash":
                    attributes = {}
            if attributes:
                keys = ("schema", "authority", "path", "dataType", "success", "retCode") if name == "api.tx_response_time" else (
                    "source", "splashshowstage", "splashshowresult", "splashadtype", "isams", "isadmin",
                    "splashadshake", "splashadslide")
                selected = {}
                for key in keys:
                    child = attributes.get(key)
                    if key in attributes and (isinstance(child, (bool, int, float)) or
                                              isinstance(child, str) and len(child) <= 160):
                        selected[key] = child
                if name == "api.tx_response_time":
                    # Only a validated authority and the fixed observed RPC path are retained.
                    if not re.fullmatch(r"[A-Za-z0-9.\[\]:_-]{0,160}", str(selected.get("authority", ""))):
                        selected.pop("authority", None)
                details = attributes.get("details")
                if isinstance(details, str):
                    try:
                        selected_details = json.loads(details)
                        if isinstance(selected_details, dict):
                            selected["details_controls"] = controls(selected_details)
                    except ValueError:
                        pass
                yield {"event": name, "event_time_raw": str(timestamp), "controls": selected}
        for key, child in item.items():
            if key not in ("base64", "json_text", "embedded_json") and isinstance(child, (dict, list)):
                pending.append((child, depth + 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    index = args.index.resolve()
    root = index.parent
    output = args.output.resolve() if args.output else root / "huya-startup-review"
    if output == root or output == index or index in output.parents:
        raise ValueError("Use a separate output directory")
    output.mkdir(parents=True, exist_ok=True)
    events, seen = [], {}
    errors, uploads, all_logs = [], 0, 0
    funnel_events, api_events, metric_errors = [], [], []
    selection_events = []
    for line in index.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        if record.get("host") == "statwup.huya.com":
            details = record.get("request", {})
            relative = details.get("body_path")
            if relative and details.get("format") in ("tars-wup", "tars-jce"):
                file = (root / relative).resolve()
                if root not in file.parents:
                    raise ValueError("Body path outside decoded/")
                try:
                    for metric in metric_events(json.loads(file.read_text(encoding="utf-8"))):
                        metric["source"] = {"seq": record.get("seq"), "upload_time": record.get("time"),
                                            "truncated": details.get("truncated")}
                        destination = api_events if metric["event"] == "api.tx_response_time" else funnel_events
                        destination.append(metric)
                except (ValueError, KeyError) as error:
                    metric_errors.append({"seq": record.get("seq"), "error": type(error).__name__})
            continue
        if record.get("host") != "ylog.huya.com" or urlsplit(record.get("uri", "")).path != "/m.gif":
            continue
        details = record.get("request", {})
        relative = details.get("exact_body_path") or details.get("body_path")
        if not relative:
            continue
        file = (root / relative).resolve()
        if root not in file.parents:
            raise ValueError("Body path outside decoded/")
        uploads += 1
        try:
            # Fully validate the envelope before using any individual entry.
            entries = list(log_maps(file.read_bytes()))
        except (WireError, KeyError, ValueError) as error:
            errors.append({"seq": record.get("seq"), "error": type(error).__name__})
            continue
        for position, item in entries:
            all_logs += 1
            name = item.get("eid", "")
            if item.get("pro") != "huya_ios" or not EVENT.search(name) or not SAFE_WORD.fullmatch(name):
                continue
            try:
                prop = json.loads(item.get("prop", "{}"))
            except ValueError:
                prop = {}
            prop = prop if isinstance(prop, dict) else {}
            event_time = item.get("etime")
            if event_time is not None and not re.fullmatch(r"\d{1,16}(?:\.\d{1,6})?", event_time):
                event_time = None
            mode = prop.get("start_mode")
            if type(mode) is not int and mode not in ("1", "2"):
                mode = None
            selection = splash_selection(prop)
            if selection:
                selection_events.append({"event": name, "event_time_raw": event_time,
                                         "group": correlation(prop.get("splash_traceid")), **selection,
                                         "source": {"seq": record.get("seq"), "entry": position,
                                                    "upload_time": record.get("time"),
                                                    "truncated": details.get("truncated")}})
            event = {"event": name, "event_time_raw": event_time,
                     "group": correlation(prop.get("splash_traceid")),
                     "start_mode": mode,
                     "controls": controls(prop), "property_keys": sorted(prop),
                     "sources": [{"seq": record.get("seq"), "entry": position,
                                  "upload_time": record.get("time"), "truncated": details.get("truncated")} ]}
            key = json.dumps({k: v for k, v in event.items() if k != "sources"}, sort_keys=True, ensure_ascii=False)
            if key in seen:
                events[seen[key]]["sources"].extend(event["sources"])
            else:
                seen[key] = len(events)
                events.append(event)
    events.sort(key=lambda e: (float(e["event_time_raw"] or 0), e["event"]))
    groups = Counter(e["group"] for e in events if e["group"])
    selected_sources = Counter(ad.get("ad_source", "unknown") for item in selection_events
                               if item["event"] == "state/select_splash" and item["shape"] == "descriptor"
                               for ad in item["ads"])
    pageview_sources = Counter(item["outer_source"] for item in selection_events
                               if item["event"] == "PageView/SplashScreen" and "outer_source" in item)
    funnel_events.sort(key=lambda e: int(e["event_time_raw"]))
    api_events.sort(key=lambda e: int(e["event_time_raw"]))
    summary = {"uploads": uploads, "parsed_logs": all_logs, "unique_events": len(events),
               "event_counts": dict(Counter(e["event"] for e in events)),
               "start_mode_counts": dict(Counter(str(e["start_mode"]) for e in events)),
               "splash_groups": len(groups), "errors": errors,
               "funnel_events": len(funnel_events), "api_events": len(api_events),
               "metric_errors": metric_errors, "output": str(output)}
    summary["selection_records"] = len(selection_events)
    summary["selected_source_records"] = dict(selected_sources)
    summary["pageview_source_records"] = dict(pageview_sources)
    result = {"input": str(index), "summary": summary, "events": events,
              "funnel_events": funnel_events, "api_events": api_events, "selection_events": selection_events,
              "notes": ["Only exported HTTP bodies are parsed. No network, PCAP, keys or cryptographic processing.",
                        "Upload time and individual event time differ; batches may include old events.",
                        "Numeric start_mode and result semantics require confirmation; values are not renamed cold/warm or success/failure.",
                        "Telemetry describes app activity, not proof that a particular network request passed the current rules.",
                        "hysignal/WUP labels are not a captured HTTP URL; no network endpoint is reconstructed from them.",
                        "Correlation IDs are hashed; account/device/session identifiers, URLs and raw properties are not exported."]}
    result["notes"].extend(["Provider selection records include historical uploads and repeats; counts are not display counts.",
                            "A candidate list is not treated as a list of displayed ads.",
                            "Internal ad_id/adinfo identifiers are not assumed to be SDK placement IDs."])
    (output / "index.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
