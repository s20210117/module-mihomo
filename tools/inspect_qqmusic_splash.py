#!/usr/bin/env python3
"""Inspect exported QQ Music HTTP bodies without network access or cryptography."""

import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from decode_http_jsonl import (TarsReader, WireError, classify, compression_magic,
                               decompress, validated_brotli)


PHRASES = ("App Store", "AppStore", "组队上分", "限时活动", "t_splash_info", "开屏")
STRATEGIES = {
    "SplashAD003", "SplashAdjili", "SplashMaterialSeperate", "Splashadsfree",
    "VIPsplashAD", "lowSplash", "splashAdIntervalOpt", "splashPickBeforeTimeout",
    "thirdchannelenable",
}
RPC_PAYLOAD = re.compile(r"(?:appconf|startup|advert|PopupWindow|commonConf)", re.I)
QQ_HOSTS = {"u6.y.qq.com", "tmead.y.qq.com", "ad.tencentmusic.com", "y.qq.com", "y.gtimg.cn"}
LIMIT = 16 * 1024 * 1024


def body_file(folder, details):
    relative = details.get("body_path")
    if not relative:
        return None
    candidate = (folder / relative).resolve()
    if folder not in candidate.parents:
        raise ValueError("Body path is outside decoded/")
    return candidate


def phrase_hits(value):
    hits = []

    def walk(item, trail, depth):
        if depth > 32 or len(hits) >= 100:
            return
        if isinstance(item, dict):
            for key, child in item.items():
                walk(child, trail + [str(key)], depth + 1)
        elif isinstance(item, list):
            for index, child in enumerate(item):
                walk(child, trail + [index], depth + 1)
        elif isinstance(item, str):
            for phrase in PHRASES:
                if phrase.lower() in item.lower():
                    hits.append({"phrase": phrase, "path": trail})

    walk(value, [], 0)
    return hits


def standard_layers(data):
    """Inspect only documented encodings, retaining opaque payloads as unknown."""
    steps = []
    for _ in range(3):
        encoding = compression_magic(data)
        if encoding:
            result, label, complete = decompress(data, encoding, LIMIT)
            if not complete:
                raise ValueError("Incomplete compression stream")
            data = result
            steps.append(label)
            continue
        result = validated_brotli(data, {}, LIMIT)
        if result is not None:
            data = result
            steps.append("Brotli (complete stream and validated structure)")
            continue
        break
    return data, steps


def base64_part(data):
    if len(data) < 16 or not re.fullmatch(rb"[A-Za-z0-9+/_-]+={0,2}", data) or len(data) % 4 == 1:
        return None
    if b"+" in data or b"/" in data:
        if b"-" in data or b"_" in data:
            return None
        alphabet = None
    else:
        alphabet = b"-_" if b"-" in data or b"_" in data else None
    if b"=" in data and len(data) % 4:
        return None
    normalized = data + b"=" * (-len(data) % 4)
    decoded = base64.b64decode(normalized, altchars=alphabet, validate=True)
    # Reject noncanonical encodings rather than silently masking unused bits.
    encoded = base64.b64encode(decoded, altchars=alphabet).rstrip(b"=")
    if encoded != data.rstrip(b"="):
        return None
    return decoded


def protobuf_ad_parts(fields, output, seq):
    entries = []
    for field in fields:
        if field.get("field") != 7 or field.get("wire_type") != 2 or not field.get("base64"):
            continue
        value = base64.b64decode(field["base64"], validate=True)
        # A literal | separates the two textual components in observed responses.
        # No meaning is assigned to either component or to neighboring fields.
        for position, part in enumerate(value.split(b"|")):
            item = {"field": 7, "part": position, "encoded_bytes": len(part)}
            decoded = base64_part(part)
            if decoded is None:
                item.update(format="unknown", reason="Not canonical Base64/Base64url")
                entries.append(item)
                continue
            decoded, steps = standard_layers(decoded)
            result = classify(decoded, {})
            destination = output / "bodies" / (str(seq) + "-ad-field7-" + str(position) + ".bin")
            destination.write_bytes(decoded)
            item.update(decoded_bytes=len(decoded), sha256=hashlib.sha256(decoded).hexdigest(),
                        steps=["Base64" if b"-" not in part and b"_" not in part else "Base64url"] + steps,
                        format=result["format"], body_path=str(destination.relative_to(output)))
            if result["format"] == "unknown":
                item["reason"] = "No confirmed standard inner format; no encryption or field semantics inferred"
            entries.append(item)
    return entries


def tars_payload(data):
    reader = TarsReader(data)
    fields = []
    ended = False
    while reader.offset < len(data):
        field = reader.field()
        if field["type"] == 11:
            if field["tag"] != 0 or reader.offset != len(data):
                raise WireError("Unexpected EndStruct")
            ended = True
            break
        if fields and field["tag"] <= fields[-1]["tag"]:
            raise WireError("Unordered or duplicate struct field")
        fields.append(field)
    if not fields:
        raise WireError("Empty payload")
    return {"fields": fields, "terminal_end_struct": ended}


def tars_batch(value, output, seq):
    results = []
    for field in value.get("fields", []):
        if field.get("tag") != 4 or field.get("type") != 8:
            continue
        items = field.get("items", [])
        for index in range(0, len(items) - 1, 2):
            name = items[index].get("text", "")
            entry = items[index + 1]
            if not RPC_PAYLOAD.search(name) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,180}", name):
                continue
            payload = next((f for f in entry.get("fields", [])
                            if f.get("tag") == 3 and f.get("type") == 13 and f.get("base64")), None)
            if payload is None:
                continue
            data = base64.b64decode(payload["base64"], validate=True)
            record = {"rpc": name, "payload_bytes": len(data)}
            try:
                parsed = tars_payload(data)
                target = output / "bodies" / (str(seq) + "-rpc-" + str(index // 2) + ".json")
                target.write_text(json.dumps(parsed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                record.update(format="tars-struct", terminal_end_struct=parsed["terminal_end_struct"],
                              fields=[{"tag": f["tag"], "type": f["type"]} for f in parsed["fields"]],
                              body_path=str(target.relative_to(output)), phrase_hits=phrase_hits(parsed))
            except WireError:
                record.update(format="unknown", reason="No complete ordered Tars struct")
            results.append(record)
    return results


def inspect(index, output):
    folder = index.parent.resolve()
    (output / "bodies").mkdir(parents=True, exist_ok=True)
    counts = Counter()
    rpc_names = Counter()
    records = []
    input_records = 0
    for line in index.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        input_records += 1
        host = record.get("host", "")
        if host not in QQ_HOSTS:
            continue
        details = record.get("response", {})
        kind = details.get("format", "empty")
        uri = urlsplit(record.get("uri", "/")).path
        counts[(host, uri, kind)] += 1
        file = body_file(folder, details)
        if file is None or kind not in ("json", "protobuf", "tars-jce", "tars-wup"):
            continue
        value = json.loads(file.read_text(encoding="utf-8"))
        entry = {"seq": record["seq"], "host": host, "path": uri, "format": kind,
                 "truncated": details.get("truncated"), "steps": details.get("steps", [])}
        prefix = re.sub(r"[^A-Za-z0-9_-]", "_", str(record["seq"]))[:100] or "record"
        # seq is user data; constrain filenames and keep repeated seq values separate.
        prefix += "-record" + str(input_records)
        if kind == "json" and host == "u6.y.qq.com" and isinstance(value, dict):
            strategies, alerts, controls = [], [], []
            for name, item in value.items():
                if re.fullmatch(r"[A-Za-z0-9_.-]{1,180}", name):
                    rpc_names[name] += 1
                if not isinstance(item, dict):
                    continue
                business = item.get("data", {})
                if not isinstance(business, dict):
                    continue
                if re.fullmatch(r"QMABTCgi\d*", name) and isinstance(business.get("m_strategy"), dict):
                    for key, strategy in business["m_strategy"].items():
                        if key in STRATEGIES and isinstance(strategy, dict):
                            strategies.append({"rpc": name, "name": key, "miscellany": strategy.get("miscellany")})
                if re.fullmatch(r"QMYFAlertServiceCgi\d*", name) and isinstance(business.get("ad"), dict):
                    ad = business["ad"]
                    alerts.append({"rpc": name, "enabled": ad.get("enabled"), "ad_type": ad.get("adType"),
                                   "materials_nonempty": bool(ad.get("materialsData"))})
                if re.fullmatch(r"QMLaunchJumpPageQueryCgi\d*", name):
                    controls.append({"rpc": name, "enable": business.get("enable")})
                if re.fullmatch(r"QMBannerConfigCgi\d*", name) and isinstance(business.get("BannerInfo"), dict):
                    controls.append({"rpc": name, "is_show": business["BannerInfo"].get("IsShow"),
                                     "multi_banner_count": len(business.get("MultiBannerInfo") or [])})
                if re.fullmatch(r"GreenDiamondADCgi\d*", name):
                    controls.append({"rpc": name, "ad_count": len(business.get("ad_list") or [])})
                if re.fullmatch(r"QMPROmgAdCgi\d*", name) and isinstance(business.get("data"), dict):
                    controls.append({"rpc": name, "ad_count": len(business["data"].get("ad_list") or [])})
            if strategies:
                entry["splash_strategies"] = strategies
            if alerts:
                entry["alerts"] = alerts
            if controls:
                entry["ad_controls"] = controls
        if kind in ("tars-jce", "tars-wup") and host == "u6.y.qq.com":
            entry["rpc_payloads"] = tars_batch(value, output, prefix)
        if kind == "protobuf" and host == "tmead.y.qq.com" and uri == "/maproxy/getPbCompressAd":
            fields = value if isinstance(value, list) else value.get("fields", [])
            entry["ad_parts"] = protobuf_ad_parts(fields, output, prefix)
        hits = phrase_hits(value)
        if hits:
            entry["phrase_hits"] = hits
        if any(entry.get(k) for k in ("splash_strategies", "alerts", "ad_controls", "rpc_payloads", "ad_parts", "phrase_hits")):
            records.append(entry)
    report = {"input": str(index), "input_records": input_records,
              "endpoint_formats": [{"host": h, "path": p, "format": f, "count": n}
                                   for (h, p, f), n in counts.most_common()],
              "rpc_names": dict(sorted(rpc_names.items())), "records": records,
              "notes": ["Uses only already exported HTTP response bodies; no PCAP, TLS keys, network or cryptographic work.",
                        "Transport decoding and explicit fields do not prove which response caused a screenshot.",
                        "ABT strategy names and experiment values are not confirmed ad enable/disable contracts.",
                        "RPC payloads are inspected only for app configuration, startup, advert and popup services.",
                        "Unknown bytes are preserved without guessing encryption, signatures or business meaning."]}
    (output / "index.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    parts = [part for r in records for part in r.get("ad_parts", [])]
    summary = {"input_records": input_records, "evidence_records": len(records),
               "splash_strategy_records": sum(bool(r.get("splash_strategies")) for r in records),
               "alert_records": sum(bool(r.get("alerts")) for r in records),
               "ad_parts": len(parts), "ad_part_formats": dict(Counter(p["format"] for p in parts)),
               "rpc_payloads": sum(len(r.get("rpc_payloads", [])) for r in records), "output": str(output)}
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    source = args.index.resolve()
    output = args.output.resolve() if args.output else source.parent / "qqmusic-splash-review"
    if source == output or source in output.parents or output == source.parent:
        raise ValueError("Use a separate output directory")
    inspect(source, output)


if __name__ == "__main__":
    main()
