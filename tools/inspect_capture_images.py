#!/usr/bin/env python3
"""Create local previews of images already present in exported HTTP records."""

import argparse
import base64
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from PIL import Image, ImageDraw, ImageOps
from decode_http_jsonl import normalized_headers, decompress, file_magic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--host-suffix", action="append", default=[])
    parser.add_argument("--min-size", type=int, default=100)
    args = parser.parse_args()
    source = args.input.resolve()
    output = args.output or source.parent / "decoded" / "image-review"
    output.mkdir(parents=True, exist_ok=True)
    preview_dir = output / "previews"
    preview_dir.mkdir(exist_ok=True)
    whole = []
    ranges = {}
    skipped = []
    size = source.stat().st_size
    with source.open("rb") as stream:
        remaining = size
        while remaining:
            line = stream.readline(remaining)
            remaining -= len(line)
            if not line:
                break
            try:
                record = json.loads(line)
            except ValueError:
                continue
            host = str(record.get("host") or "").split(":")[0]
            if args.host_suffix and not any(host == h or host.endswith("." + h) for h in args.host_suffix):
                continue
            headers = normalized_headers(record.get("response_headers"))
            content_type = headers.get("content-type", "").lower()
            if not (content_type.startswith("image/") or "octet-stream" in content_type):
                continue
            origin = {"seq": record.get("seq"), "host": host,
                      "path": urlsplit(str(record.get("uri") or "")).path,
                      "content_type": content_type,
                      "truncated": record.get("response_body_truncated")}
            try:
                data = base64.b64decode(record.get("response_body_b64") or "", validate=True)
                if not data:
                    continue
                for encoding in reversed(headers.get("content-encoding", "").split(",")):
                    encoding = encoding.strip().lower()
                    if encoding and encoding != "identity":
                        data, _, complete = decompress(data, encoding, 20 * 1024 * 1024)
                        if not complete:
                            raise ValueError("incomplete compressed image")
                if not content_type.startswith("image/") and file_magic(data) not in ("png", "jpeg", "gif", "webp", "avif", "heic", "ico"):
                    continue
                if record.get("response_body_truncated") is True:
                    raise ValueError("source explicitly marked truncated")
                match = re.fullmatch(r"bytes\s+(\d+)-(\d+)/(\d+)", headers.get("content-range", ""), re.I)
                if match:
                    start, end, total = map(int, match.groups())
                    if len(data) != end - start + 1 or total > 20 * 1024 * 1024 or end >= total:
                        raise ValueError("invalid or incomplete Content-Range")
                    key = (str(record.get("uri")), headers.get("etag"), total)
                    group = ranges.setdefault(key, {"total": total, "parts": [], "origins": []})
                    group["parts"].append((start, end, data))
                    group["origins"].append(origin)
                else:
                    whole.append((data, [origin], False))
            except Exception as error:
                skipped.append({**origin, "reason": type(error).__name__ + ": " + str(error)[:100]})
    for group in ranges.values():
        merged = bytearray()
        try:
            for start, end, data in sorted(group["parts"], key=lambda x: x[0]):
                if start > len(merged):
                    raise ValueError("range gap")
                overlap = min(len(data), max(0, len(merged) - start))
                if bytes(merged[start:start + overlap]) != data[:overlap]:
                    raise ValueError("conflicting overlapping ranges")
                merged.extend(data[overlap:])
            if len(merged) != group["total"]:
                raise ValueError("ranges do not cover the complete image")
            whole.append((bytes(merged), group["origins"], True))
        except ValueError as error:
            skipped.append({"seqs": [x["seq"] for x in group["origins"]], "reason": str(error)})
    images = []
    hashes = {}
    for data, origins, assembled in whole:
        digest = hashlib.sha256(data).hexdigest()
        if digest in hashes:
            images[hashes[digest]]["origins"].extend(origins)
            continue
        try:
            image = Image.open(io.BytesIO(data))
            image.load()
            if min(image.size) < args.min_size:
                continue
            number = len(images) + 1
            relative = "previews/%04d.png" % number
            preview = ImageOps.contain(image.convert("RGBA"), (900, 1400))
            preview.save(output / relative)
            hashes[digest] = len(images)
            images.append({"number": number, "width": image.width, "height": image.height,
                           "format": image.format, "sha256": digest, "preview": relative,
                           "assembled_ranges": assembled, "origins": origins})
        except Exception as error:
            skipped.append({"origins": origins, "reason": type(error).__name__ + ": " + str(error)[:100]})
    sheets = []
    for start in range(0, len(images), 40):
        page = images[start:start + 40]
        sheet = Image.new("RGB", (1000, ((len(page) + 4) // 5) * 240), "white")
        draw = ImageDraw.Draw(sheet)
        for position, item in enumerate(page):
            thumb = Image.open(output / item["preview"]).convert("RGBA")
            thumb.thumbnail((190, 210))
            x, y = (position % 5) * 200, (position // 5) * 240
            sheet.paste(thumb, (x + (200 - thumb.width) // 2, y), thumb.getchannel("A"))
            draw.text((x + 4, y + 214), "#%d seq=%s %dx%d" % (item["number"], item["origins"][0]["seq"], item["width"], item["height"]), fill="black")
        name = "sheet-%02d.jpg" % (len(sheets) + 1)
        sheet.save(output / name, quality=90)
        sheets.append(name)
    manifest = {"input": str(source), "snapshot_bytes": size, "images": images,
                "sheets": sheets, "skipped": skipped,
                "notes": "Only supplied HTTP image bytes are used. Missing ranges are not filled in."}
    (output / "index.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "images": len(images), "sheets": len(sheets),
                      "skipped": len(skipped),
                      "formats": dict(Counter(x["format"] for x in images))}, ensure_ascii=False))


if __name__ == "__main__":
    main()
