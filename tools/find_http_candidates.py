#!/usr/bin/env python3
"""Find review candidates in decoded HTTP data; never automatically creates rules."""

import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlsplit


AD_KEYS = {"ad", "ads", "ad_list", "ad_info", "adSlots", "advertisement", "advertisements",
           "is_ad", "isAd", "ad_commercial_json", "rpt_msg_pos_ad_info", "block_class"}
DEFAULT_PHRASES = ["守护幸运抽", "充值狂欢", "脱坑卖号", "朴朴超市", "一笑"]


def field_paths(value, output, prefix="$", depth=0, pattern=None):
    if depth > 32 or len(output) >= 100:
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]{0,100}", key):
                continue
            name = prefix + "." + key
            if ((key in AD_KEYS and item not in (None, False, 0, "", [], {})) or
                    pattern is not None and pattern.search(key)):
                output.add(name)
            field_paths(item, output, name, depth + 1, pattern)
    elif isinstance(value, list):
        for item in value[:1000]:
            field_paths(item, output, prefix + "[]", depth + 1, pattern)
    elif isinstance(value, str) and value.lstrip().startswith(("{", "[")) and len(value) <= 65536:
        try:
            nested = json.loads(value)
        except ValueError:
            return
        field_paths(nested, output, prefix + "(JSON)", depth + 1, pattern)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--phrase", action="append", default=[])
    parser.add_argument("--host-suffix", action="append", default=[])
    parser.add_argument("--direction", choices=("request", "response"))
    parser.add_argument("--field-pattern", help="Additional field-name regex, including false/zero values")
    args = parser.parse_args()
    index = args.index.resolve()
    root = index.parent
    output = args.output or root / "ad-candidates.json"
    phrases = args.phrase or DEFAULT_PHRASES
    try:
        pattern = re.compile(args.field_pattern, re.I) if args.field_pattern else None
    except re.error as error:
        parser.error(str(error))
    candidates = []
    inspected = 0
    with index.open() as stream:
        for line in stream:
            record = json.loads(line)
            if record.get("decode_status") == "invalid-record":
                continue
            host = str(record.get("host") or "").split(":", 1)[0].lower()
            if args.host_suffix and not any(host == h or host.endswith("." + h) for h in args.host_suffix):
                continue
            for side in ("request", "response"):
                if args.direction and side != args.direction:
                    continue
                details = record.get(side) or {}
                relative = details.get("body_path")
                if not relative:
                    continue
                file = (root / relative).resolve()
                if root not in file.parents:
                    raise ValueError("正文路径超出 decoded/：" + relative)
                data = file.read_bytes()
                inspected += 1
                # Binary is scanned only for already-present UTF-8 text, not decrypted.
                text = data.decode("utf-8", errors="replace")
                matched = [phrase for phrase in phrases if phrase in text]
                fields = set()
                if file.suffix == ".json":
                    try:
                        field_paths(json.loads(text), fields, pattern=pattern)
                    except (ValueError, RecursionError):
                        pass
                if not matched and not fields:
                    continue
                path = urlsplit(str(record.get("uri") or "")).path
                path = re.sub(r"/[0-9a-fA-F]{16,}", "/:asset", path)
                path = re.sub(r"/\d{8,}(?=/|$)", "/:id", path)
                candidates.append({"seq": record.get("seq"), "time": record.get("time"), "direction": side, "host": host, "path": path,
                                   "format": details.get("format"), "body_path": relative,
                                   "phrases": matched, "field_paths": sorted(fields),
                                   "truncated": details.get("truncated")})
    result = {"input": str(index), "inspected_bodies": inspected, "candidate_count": len(candidates),
              "note": "关键词和字段只产生复核候选；网页 SDK 源码、采样配置也可能命中，不代表已确认广告或其原生容器。",
              "candidates": candidates}
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "inspected_bodies": inspected, "candidate_count": len(candidates)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
