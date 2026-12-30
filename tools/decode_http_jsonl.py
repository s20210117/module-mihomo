#!/usr/bin/env python3
"""Decode exported HTTP JSONL bodies. Does not read PCAP files or TLS keys."""

import argparse
import base64
import binascii
import bz2
import codecs
from collections import Counter
from email import policy
from email.message import Message
from email.parser import BytesParser
import hashlib
import io
import json
import lzma
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import tempfile
from urllib.parse import unquote_to_bytes
import zlib


class JsonNumber(str):
    """Keep the exact lexical representation of a JSON number."""


class JsonObject(list):
    """Keep object order and duplicate keys while formatting JSON."""


def reject_constant(value):
    raise ValueError("non-JSON number: " + value)


def parse_json(text):
    return json.loads(text, parse_int=JsonNumber, parse_float=JsonNumber,
                      parse_constant=reject_constant, object_pairs_hook=JsonObject)


def pretty_json(value, level=0):
    pad = "  " * level
    child = "  " * (level + 1)
    if isinstance(value, JsonNumber):
        return str(value)
    if isinstance(value, JsonObject):
        if not value:
            return "{}"
        return "{\n" + ",\n".join(child + json.dumps(k, ensure_ascii=False) + ": " +
                                    pretty_json(v, level + 1) for k, v in value) + "\n" + pad + "}"
    if isinstance(value, list):
        if not value:
            return "[]"
        return "[\n" + ",\n".join(child + pretty_json(v, level + 1) for v in value) + "\n" + pad + "]"
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def json_summary(value):
    if isinstance(value, JsonObject):
        names = [k for k, _ in value]
        return "JSON 对象，%d 个字段；键：%s" % (len(names), ", ".join(names[:14]))
    if isinstance(value, list):
        return "JSON 数组，%d 项" % len(value)
    return "JSON 标量（%s）" % ("number" if isinstance(value, JsonNumber) else type(value).__name__)


def normalized_headers(headers):
    result = {}
    if isinstance(headers, dict):
        items = headers.items()
    elif isinstance(headers, list):
        items = []
        for entry in headers:
            if isinstance(entry, dict):
                name = entry.get("name", entry.get("key"))
                if name:
                    items.append((name, entry.get("value", "")))
            elif isinstance(entry, (list, tuple)) and len(entry) == 2:
                items.append(entry)
    else:
        items = []
    for name, value in items:
        result[str(name).lower()] = ", ".join(map(str, value)) if isinstance(value, list) else str(value)
    return result


def media_info(headers):
    raw = headers.get("content-type", "")
    message = Message()
    message["Content-Type"] = raw
    return raw.split(";", 1)[0].strip().lower(), message.get_content_charset(), message.get_param("boundary")


def printable(text):
    if not text:
        return 1.0
    return sum(c.isprintable() or c in "\r\n\t" for c in text) / len(text)


def decode_text(data, declared=None, force=False):
    encodings = []
    for marker, encoding in [(codecs.BOM_UTF32_LE, "utf-32"), (codecs.BOM_UTF32_BE, "utf-32"),
                             (codecs.BOM_UTF16_LE, "utf-16"), (codecs.BOM_UTF16_BE, "utf-16"),
                             (codecs.BOM_UTF8, "utf-8-sig")]:
        if data.startswith(marker):
            encodings.append(encoding)
            break
    if declared:
        encodings.append(declared)
    encodings.append("utf-8")
    for encoding in dict.fromkeys(encodings):
        try:
            text = data.decode(encoding, errors="strict")
            if force or printable(text) >= 0.92:
                return text, encoding
        except (UnicodeError, LookupError):
            pass
    if force or declared:
        try:
            from charset_normalizer import from_bytes
            best = from_bytes(data).best()
            if best is not None and best.chaos < 0.20 and printable(str(best)) >= 0.90:
                return str(best), best.encoding
        except ImportError:
            pass
        for encoding in ("gb18030", "big5", "cp1252"):
            try:
                text = data.decode(encoding, errors="strict")
                if printable(text) >= 0.95:
                    return text, encoding + " (fallback)"
            except UnicodeError:
                pass
    return None, None


def inflate_stream(data, wbits, limit):
    remaining = data
    chunks = []
    size = 0
    complete = True
    while remaining:
        decoder = zlib.decompressobj(wbits)
        value = decoder.decompress(remaining, limit - size + 1)
        size += len(value)
        if size > limit or decoder.unconsumed_tail:
            raise ValueError("解压结果超过 --max-body-bytes 限制")
        chunks.append(value)
        complete = complete and decoder.eof
        remaining = decoder.unused_data
        if not decoder.eof or not remaining:
            break
        if wbits != 31:
            raise ValueError("压缩流后存在额外字节")
    return b"".join(chunks), complete


def decompress(data, encoding, limit):
    if encoding in ("gzip", "x-gzip"):
        output, complete = inflate_stream(data, 31, limit)
        return output, "gzip", complete
    if encoding == "deflate":
        try:
            output, complete = inflate_stream(data, 15, limit)
            return output, "deflate(zlib)", complete
        except zlib.error:
            output, complete = inflate_stream(data, -15, limit)
            return output, "deflate(raw)", complete
    if encoding == "br":
        try:
            import brotli
        except ImportError:
            import brotlicffi as brotli
        decoder = brotli.Decompressor()
        chunks, size = [], 0
        for start in range(0, len(data), 16384):
            chunk = decoder.process(data[start:start + 16384])
            size += len(chunk)
            if size > limit:
                raise ValueError("解压结果超过 --max-body-bytes 限制")
            chunks.append(chunk)
        return b"".join(chunks), "Brotli", decoder.is_finished()
    if encoding == "zstd":
        import zstandard
        with zstandard.ZstdDecompressor().stream_reader(io.BytesIO(data)) as reader:
            output = reader.read(limit + 1)
    elif encoding == "bzip2":
        decoder = bz2.BZ2Decompressor()
        output = decoder.decompress(data, max_length=limit + 1)
        if len(output) <= limit:
            return output, "bzip2", decoder.eof
    elif encoding == "xz":
        decoder = lzma.LZMADecompressor(memlimit=256 * 1024 * 1024)
        output = decoder.decompress(data, max_length=limit + 1)
        if len(output) <= limit:
            return output, "xz", decoder.eof
    else:
        raise ValueError("不支持的 Content-Encoding: " + encoding)
    if len(output) > limit:
        raise ValueError("解压结果超过 --max-body-bytes 限制")
    return output, encoding, True


def compression_magic(data):
    if data.startswith(b"\x1f\x8b"):
        return "gzip"
    if data.startswith(b"\x28\xb5\x2f\xfd"):
        return "zstd"
    if data.startswith(b"BZh"):
        return "bzip2"
    if data.startswith(b"\xfd7zXZ\x00"):
        return "xz"
    if len(data) >= 2 and data[0] & 15 == 8 and data[0] >> 4 <= 7 and int.from_bytes(data[:2], "big") % 31 == 0:
        return "deflate"
    return None


def file_magic(data):
    signatures = [(b"\x89PNG\r\n\x1a\n", "png"), (b"\xff\xd8\xff", "jpeg"),
                  (b"GIF87a", "gif"), (b"GIF89a", "gif"), (b"%PDF-", "pdf"),
                  (b"PK\x03\x04", "zip"), (b"PK\x05\x06", "zip"), (b"\x7fELF", "elf"),
                  (b"SQLite format 3\x00", "sqlite"), (b"\x00asm", "wasm"),
                  (b"\x00\x00\x01\x00", "ico"), (b"fLaC", "flac"), (b"OggS", "ogg"),
                  (b"ID3", "mp3")]
    for signature, kind in signatures:
        if data.startswith(signature):
            return kind
    if data.startswith(b"RIFF") and len(data) >= 12:
        return {b"WEBP": "webp", b"WAVE": "wav", b"AVI ": "avi"}.get(data[8:12])
    if len(data) >= 12 and data[4:8] == b"ftyp":
        brand = data[8:12]
        return "avif" if brand in (b"avif", b"avis") else "heic" if brand in (b"heic", b"heix", b"mif1") else "mp4"
    if len(data) > 262 and data[257:262] == b"ustar":
        return "tar"
    return None


def embedded_json(data):
    steps = []
    value = data
    try:
        for _ in range(3):
            encoding = compression_magic(value)
            if not encoding:
                break
            value, label, complete = decompress(value, encoding, 16 * 1024 * 1024)
            if not complete:
                return None
            steps.append(label)
        text, encoding = decode_text(value)
        if text is None or not text.lstrip().startswith(("{", "[")):
            return None
        parsed = parse_json(text)
        return {"steps": steps + [encoding, "JSON"], "json_text": pretty_json(parsed)}
    except Exception:
        return None


def nested_base64(data):
    try:
        text = data.decode("ascii").strip()
    except UnicodeError:
        return None, None
    wrapped = False
    if text.startswith('"'):
        try:
            text = json.loads(text)
            if not isinstance(text, str):
                return None, None
            wrapped = True
        except ValueError:
            return None, None
    token = re.sub(r"\s+", "", text)
    if len(token) < 16 or len(token) % 4 or not re.fullmatch(r"[A-Za-z0-9+/]+={0,2}", token):
        return None, None
    try:
        output = base64.b64decode(token, validate=True)
    except (ValueError, binascii.Error):
        return None, None
    detected = bool(file_magic(output) or compression_magic(output) or output.lstrip().startswith((b"{", b"[")))
    if not detected and not ("=" in token or len(token) >= 64 and re.search(r"[+/0-9]", token)):
        return None, None
    return output, "JSON 字符串 → 嵌套 Base64" if wrapped else "嵌套 Base64"


class WireError(ValueError):
    pass


def varint(data, offset):
    number = 0
    for n in range(10):
        if offset >= len(data):
            raise WireError("Protobuf varint 不完整")
        byte = data[offset]
        offset += 1
        if n == 9 and byte > 1:
            raise WireError("Protobuf varint 超过 64 位")
        number |= (byte & 127) << (7 * n)
        if not byte & 128:
            return number, offset
    raise WireError("Protobuf varint 过长")


def protobuf_wire(data, depth=0):
    if not data or depth > 5:
        raise WireError("空数据或嵌套深度超限")
    fields, offset = protobuf_fields(data, 0, depth)
    if offset != len(data):
        raise WireError("Protobuf 没有消费完整正文")
    return fields


def protobuf_fields(data, offset, depth, end_group=None):
    if depth > 5:
        raise WireError("Protobuf 嵌套深度超限")
    fields = []
    while offset < len(data):
        if len(fields) >= 10000:
            raise WireError("Protobuf 分析字段数超限；原始正文仍保存")
        start = offset
        key, offset = varint(data, offset)
        tag, wire = key >> 3, key & 7
        if tag < 1 or tag > (1 << 29) - 1 or wire not in (0, 1, 2, 3, 4, 5):
            raise WireError("不是完整的 Protobuf wire format")
        if wire == 4:
            if tag != end_group:
                raise WireError("Protobuf group 结束 tag 不匹配")
            return fields, offset
        item = {"field": tag, "wire_type": wire, "offset": start}
        if wire == 0:
            item["varint"], offset = varint(data, offset)
        elif wire in (1, 5):
            size = 8 if wire == 1 else 4
            if offset + size > len(data):
                raise WireError("Protobuf fixed 字段不完整")
            item["fixed_hex"] = data[offset:offset + size].hex()
            offset += size
        elif wire == 3:
            item["group"], offset = protobuf_fields(data, offset, depth + 1, tag)
        else:
            size, offset = varint(data, offset)
            if offset + size > len(data):
                raise WireError("Protobuf length-delimited 字段不完整")
            value = data[offset:offset + size]
            offset += size
            item["length"] = size
            item["base64"] = base64.b64encode(value).decode("ascii")
            if depth < 5:
                embedded = embedded_json(value)
                if embedded:
                    item["embedded_json"] = embedded
            text, _ = decode_text(value)
            if text is not None:
                item["utf8"] = text
            if value and depth < 5:
                try:
                    child = protobuf_wire(value, depth + 1)
                    if len(child) > 1 or child[0]["wire_type"] == 2:
                        item["possible_message"] = child
                except WireError:
                    pass
        fields.append(item)
    if end_group is not None:
        raise WireError("Protobuf group 没有结束")
    return fields, offset


class TarsReader:
    def __init__(self, data):
        self.data, self.offset, self.count = data, 0, 0

    def take(self, size):
        if size < 0 or self.offset + size > len(self.data):
            raise WireError("Tars/JCE 字段不完整")
        value = self.data[self.offset:self.offset + size]
        self.offset += size
        return value

    def field(self, depth=0):
        self.count += 1
        if depth > 24 or self.count > 100000:
            raise WireError("Tars/JCE 分析层数或字段数超限")
        start = self.offset
        head = self.take(1)[0]
        tag, kind = head >> 4, head & 15
        if tag == 15:
            tag = self.take(1)[0]
        out = {"tag": tag, "type": kind, "offset": start}
        if kind in (0, 1, 2, 3):
            out["value"] = int.from_bytes(self.take(1 << kind), "big", signed=True)
        elif kind in (4, 5):
            # Keep exact bits, including NaNs; JSON has no NaN representation.
            out["ieee754_hex"] = self.take(4 if kind == 4 else 8).hex()
        elif kind in (6, 7):
            size = int.from_bytes(self.take(1 if kind == 6 else 4), "big")
            value = self.take(size)
            text, encoding = decode_text(value, force=True)
            out.update(length=size, base64=base64.b64encode(value).decode("ascii"))
            if text is not None:
                out.update(text=text, text_encoding=encoding)
            if depth < 6:
                embedded = embedded_json(value)
                if embedded:
                    out["embedded_json"] = embedded
        elif kind in (8, 9):
            length = self.field(depth + 1)
            size = length.get("value")
            if length["tag"] != 0 or not isinstance(size, int) or not 0 <= size <= 50000:
                raise WireError("Tars/JCE 集合长度无效或超限")
            out["items"] = [self.field(depth + 1) for _ in range(size * (2 if kind == 8 else 1))]
        elif kind == 10:
            fields = []
            while True:
                child = self.field(depth + 1)
                if child["type"] == 11:
                    break
                fields.append(child)
            out["fields"] = fields
        elif kind == 11:
            pass
        elif kind == 12:
            out["value"] = 0
        elif kind == 13:
            # The element subtype is only a header; it has no following byte value.
            if self.take(1)[0] != 0:
                raise WireError("Tars/JCE simple-list 不是 byte 元素")
            length = self.field(depth + 1)
            size = length.get("value")
            if length["tag"] != 0 or not isinstance(size, int) or size < 0:
                raise WireError("Tars/JCE byte-list 长度无效")
            value = self.take(size)
            out.update(length=size, base64=base64.b64encode(value).decode("ascii"))
            if depth < 6:
                embedded = embedded_json(value)
                if embedded:
                    out["embedded_json"] = embedded
            if value and depth < 6 and value[0] & 15 in (8, 9, 10):
                nested = TarsReader(value)
                try:
                    inner = nested.field(depth + 1)
                    if nested.offset == len(value):
                        out["possible_tars"] = inner
                except WireError:
                    pass
        else:
            raise WireError("未知 Tars/JCE 类型")
        return out


def tars_wup(data):
    if len(data) < 8 or int.from_bytes(data[:4], "big") != len(data):
        raise WireError("没有完整的 WUP 长度帧头")
    reader = TarsReader(data)
    reader.offset = 4
    fields = []
    while reader.offset < len(data):
        fields.append(reader.field())
    if not fields or fields[0]["tag"] != 1 or fields[0].get("value") not in (1, 2, 3):
        raise WireError("未匹配 WUP 版本字段")
    return {"frame_length": len(data), "fields": fields}


def tars_jce(data):
    # Tars values need not have a WUP packet-length prefix.
    if len(data) < 4 or data[0] not in (0x00, 0x01, 0x02, 0x03, 0x0c):
        raise WireError("不是可确认的无帧头 JCE 消息")
    reader = TarsReader(data)
    fields = []
    while reader.offset < len(data):
        item = reader.field()
        if item["type"] == 11 and item["tag"] == 0 and reader.offset == len(data):
            break
        if item["type"] == 11 or fields and item["tag"] <= fields[-1]["tag"]:
            raise WireError("JCE 顶层字段 tag 不是有序唯一字段")
        fields.append(item)
    first = fields[0]
    small_header = first["type"] in (0, 1, 2, 3, 12) and first.get("value") in (0, 1, 2, 3)
    if not small_header or len(fields) < 2 or max(x["tag"] for x in fields) > 64:
        raise WireError("JCE 顶层结构证据不足")
    return {"fields": fields, "framed": False}


def validated_brotli(data, headers, limit):
    # These observed window-bit prefixes are candidates, not Brotli magic numbers.
    # Accept it only when the whole stream ends and a known inner format validates.
    if not data or data[0] & 15 != 11:
        return None
    try:
        output, _, complete = decompress(data, "br", limit)
        if not complete or output == data:
            return None
        inner = classify(output, headers)
        if inner["format"] not in ("json", "tars-wup", "tars-jce", "plist"):
            return None
        return output
    except Exception:
        return None


def plist_json_value(value):
    if isinstance(value, bytes):
        return {"$bytes_base64": base64.b64encode(value).decode("ascii")}
    if isinstance(value, plistlib.UID):
        return {"$uid": value.data}
    if isinstance(value, dict):
        return {k: plist_json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plist_json_value(v) for v in value]
    if hasattr(value, "isoformat"):
        return {"$date": value.isoformat()}
    return value


def load_descriptor(args):
    files = [Path(x).resolve() for x in args.descriptor_set]
    if args.proto:
        if not shutil.which("protoc"):
            raise ValueError("--proto 需要已安装的 protoc；也可传入 --descriptor-set")
        sources = [Path(x).resolve() for x in args.proto]
        with tempfile.TemporaryDirectory(prefix="http-descriptors-") as directory:
            output = Path(directory) / "descriptor.pb"
            command = ["protoc", "--include_imports", "--descriptor_set_out=" + str(output)]
            command += ["--proto_path=" + str(x) for x in sorted({p.parent for p in sources})]
            command += [str(x) for x in sources]
            subprocess.run(command, check=True, capture_output=True)
            blobs = [p.read_bytes() for p in files] + [output.read_bytes()]
    else:
        blobs = [p.read_bytes() for p in files]
    if not blobs:
        return None
    from google.protobuf import descriptor_pb2, descriptor_pool, message_factory
    pool = descriptor_pool.DescriptorPool()
    pending = []
    for blob in blobs:
        group = descriptor_pb2.FileDescriptorSet()
        group.ParseFromString(blob)
        pending.extend(group.file)
    while pending:
        left = []
        for item in pending:
            try:
                pool.AddSerializedFile(item.SerializeToString())
            except Exception:
                left.append(item)
        if len(left) == len(pending):
            raise ValueError("descriptor 依赖缺失或存在冲突")
        pending = left
    if not args.message_type:
        raise ValueError("使用 descriptor 时请通过 --message-type 指定消息全名，避免猜测类型")
    return message_factory.GetMessageClass(pool.FindMessageTypeByName(args.message_type))


def form_values(data, charset):
    result = []
    for entry in data.split(b"&"):
        key, _, value = entry.partition(b"=")
        parts = []
        for component in (key, value):
            raw = unquote_to_bytes(component.replace(b"+", b" "))
            text, encoding = decode_text(raw, charset, force=True)
            if text is None:
                raise ValueError("URL 编码参数无法可靠解码为文本")
            parts.append(text)
        result.append({"name": parts[0], "value": parts[1]})
    return result


def classify(data, headers, descriptor=None, application_encoding=None):
    mime, charset, boundary = media_info(headers)
    if application_encoding:
        return {"format": "unknown", "extension": "bin", "summary": "应用层自定义封装，保留原始字节",
                "reason": "应用声明 M-Encoding=%s；未猜测封装、掩码、签名或加密算法" % application_encoding}
    if data.startswith(b"bplist00") or b"<plist" in data[:300] and data.lstrip().startswith(b"<?xml"):
        try:
            value = plistlib.loads(data)
            return {"format": "plist", "extension": "plist.json", "parsed": plist_json_value(value),
                    "summary": "Apple Plist，%s" % type(value).__name__}
        except Exception as error:
            return {"format": "unknown", "extension": "bin", "summary": "Plist 标记存在但解析失败",
                    "reason": type(error).__name__}
    kind = file_magic(data)
    if kind:
        return {"format": kind, "extension": kind, "summary": "文件头识别为 %s，%d 字节" % (kind, len(data))}
    text, encoding = decode_text(data, charset, force=mime.startswith("text/") or "json" in mime)
    json_error = None
    if text is not None and ("json" in mime or text.lstrip().startswith(("{", "["))):
        try:
            value = parse_json(text)
            return {"format": "json", "extension": "json", "formatted": pretty_json(value) + "\n",
                    "summary": json_summary(value), "text_encoding": encoding}
        except (ValueError, RecursionError) as error:
            json_error = "JSON 解析失败：" + type(error).__name__
    if mime == "application/x-www-form-urlencoded":
        values = form_values(data, charset)
        return {"format": "form-urlencoded", "extension": "form.json", "parsed": values,
                "summary": "URL 编码表单，%d 个参数（保留重复键）" % len(values)}
    if mime.startswith("multipart/"):
        if not boundary:
            return {"format": "unknown", "extension": "bin", "summary": "multipart 正文缺少 boundary",
                    "reason": "Content-Type 缺少 boundary，未猜测分隔符"}
        message = BytesParser(policy=policy.default).parsebytes(
            ("Content-Type: " + headers["content-type"] + "\r\nMIME-Version: 1.0\r\n\r\n").encode("latin-1", "replace") + data)
        if not message.is_multipart():
            return {"format": "unknown", "extension": "bin", "summary": "multipart 未形成完整分段",
                    "reason": "boundary 与实际字节不符，或正文被截断"}
        parts = []
        for part in message.walk():
            if part.is_multipart():
                continue
            payload = part.get_payload(decode=True)
            if payload is None:
                payload = str(part.get_payload()).encode("utf-8")
            parts.append({"name": part.get_param("name", header="content-disposition"),
                          "filename": part.get_filename(), "content_type": part.get_content_type(),
                          "body": payload})
        return {"format": "multipart", "extension": "multipart.json", "parts": parts,
                "summary": "multipart 正文，%d 个叶分段" % len(parts),
                "reason": "; ".join(type(x).__name__ for x in message.defects) or None}
    try:
        parsed = tars_wup(data)
        return {"format": "tars-wup", "extension": "tars.json", "parsed": parsed,
                "summary": "完整 WUP 帧，%d 个外层 Tars/JCE 字段；未知字段按数字 tag 保留" % len(parsed["fields"])}
    except WireError:
        pass
    try:
        parsed = tars_jce(data)
        return {"format": "tars-jce", "extension": "tars.json", "parsed": parsed,
                "summary": "无 WUP 帧头的 Tars/JCE，%d 个顶层字段；未猜测业务字段名" % len(parsed["fields"])}
    except WireError:
        pass
    proto_mime = bool(re.search(r"proto(?:buf)?", mime))
    try:
        fields = protobuf_wire(data)
        strong = proto_mime or len(fields) >= 2 and max(x["field"] for x in fields) < 65536
        if strong:
            result = {"format": "protobuf", "extension": "protobuf.json", "parsed": {"fields": fields},
                      "summary": "%d 个 Protobuf wire 字段；数字 tag 不代表已知业务含义" % len(fields)}
            if descriptor is not None:
                try:
                    from google.protobuf.json_format import MessageToDict
                    message = descriptor()
                    message.ParseFromString(data)
                    result["parsed"]["message"] = MessageToDict(message, preserving_proto_field_name=True)
                    result["summary"] += "；已按 descriptor 解析"
                except Exception as error:
                    result["reason"] = "descriptor 解码失败：%s；保留 wire format 分析" % type(error).__name__
            else:
                result["schema_note"] = "未提供 descriptor/.proto；已展开 wire format，未猜测业务字段名"
            return result
    except (WireError, ValueError, RecursionError):
        pass
    if text is not None:
        result = {"format": "text", "extension": "txt", "formatted": text, "text_encoding": encoding,
                  "summary": "文本，%d 字符；%s" % (len(text), re.sub(r"\s+", " ", text[:180]))}
        if json_error:
            result["reason"] = json_error
        elif proto_mime:
            result["reason"] = "Content-Type 指向 Protobuf，但 wire format 校验失败；按实际文本保存"
        return result
    samples = []
    for match in re.finditer(rb"[\x20-\x7e]{6,}", data):
        samples.append({"offset": match.start(), "text": match.group()[:160].decode("ascii"),
                        "sample_truncated": len(match.group()) > 160})
        if len(samples) >= 20:
            break
    return {"format": "unknown", "extension": "bin", "summary": "尚未识别的二进制，%d 字节" % len(data),
            "printable_string_samples": samples,
            "reason": (json_error + "；" if json_error else "") +
                      "未匹配文件头、可靠文本或完整的受支持 wire/TLV 结构；不能据此认定加密"}


def save_body(data, headers, prefix, descriptor, application_encoding=None):
    details = classify(data, headers, descriptor, application_encoding)
    raw = prefix.with_suffix(".raw")
    raw.write_bytes(data)
    main = prefix.with_suffix("." + details.pop("extension"))
    if "parts" in details:
        parts = details.pop("parts")
        directory = prefix.with_name(prefix.name + "-parts")
        directory.mkdir(exist_ok=True)
        listing = []
        for number, part in enumerate(parts, 1):
            value = part.pop("body")
            ext = file_magic(value) or "bin"
            part_path = directory / ("%03d.%s" % (number, ext))
            part_path.write_bytes(value)
            part.update(bytes=len(value), body_path=str(part_path.relative_to(prefix.parent.parent)))
            listing.append(part)
        main.write_text(json.dumps(listing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    elif "formatted" in details:
        main.write_text(details.pop("formatted"), encoding="utf-8")
    elif "parsed" in details:
        main.write_text(json.dumps(details.pop("parsed"), ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    else:
        # Keep one exact copy for binary bodies instead of duplicating all image assets.
        raw.replace(main)
        raw = main
    details.update(body_path=str(main.relative_to(prefix.parent.parent)),
                   exact_body_path=str(raw.relative_to(prefix.parent.parent)), decoded_bytes=len(data),
                   sha256=hashlib.sha256(data).hexdigest())
    return details


def decode_body(record, side, prefix, args, descriptor):
    headers = normalized_headers(record.get("headers" if side == "request" else "response_headers"))
    application_encoding = headers.get("m-encoding")
    encoded = record.get(side + "_body_b64")
    marker = record.get(side + "_body_truncated")
    truncated = marker if isinstance(marker, bool) else None
    details = {"content_type": headers.get("content-type", ""),
               "content_encoding": headers.get("content-encoding", ""),
               "truncated": truncated, "steps": [], "issues": []}
    if truncated is None:
        details["integrity_note"] = "源记录未提供布尔截断标记，采集完整性未知"
    if application_encoding:
        details["application_encoding"] = application_encoding
    if encoded is None or encoded == "":
        details.update(decode_status="no-body", format="empty", summary="没有可用正文字节", body_path=None,
                       reason="截断标记为 true，但没有正文字节" if truncated else None)
        return details
    try:
        if not isinstance(encoded, str):
            raise ValueError("body_b64 不是字符串")
        raw = base64.b64decode(re.sub(r"\s+", "", encoded), validate=True)
    except (ValueError, binascii.Error) as error:
        path = prefix.with_suffix(".invalid-base64.txt")
        path.write_text(str(encoded), encoding="utf-8")
        details.update(decode_status="failed", format="invalid-base64", reason=str(error),
                       body_path=str(path.relative_to(prefix.parent.parent)), summary="Base64 解码失败，原始字段已保存")
        return details
    details["steps"].append("Base64")
    data = raw
    declared = [x.strip().lower() for x in headers.get("content-encoding", "").split(",") if x.strip()]
    for encoding in reversed(declared):
        if encoding == "identity":
            continue
        try:
            data, label, complete = decompress(data, encoding, args.max_body_bytes)
            details["steps"].append(label + " [Content-Encoding]")
            if not complete:
                details["issues"].append("压缩流没有完整结束，已保存可恢复部分")
        except Exception as error:
            details["issues"].append("Content-Encoding %s 解压失败：%s: %s" % (encoding, type(error).__name__, str(error)[:150]))
            break
    nested_used = False
    for _ in range(0 if application_encoding else 4):
        encoding = compression_magic(data)
        if encoding:
            try:
                output, label, complete = decompress(data, encoding, args.max_body_bytes)
                if output == data:
                    break
                data = output
                details["steps"].append(label + " [magic]")
                if not complete:
                    details["issues"].append("按文件头识别的压缩流不完整")
                continue
            except Exception as error:
                details["issues"].append("压缩文件头存在但解压失败：%s: %s" % (type(error).__name__, str(error)[:150]))
        brotli_output = validated_brotli(data, headers, args.max_body_bytes)
        if brotli_output is not None:
            data = brotli_output
            details["steps"].append("Brotli [validated complete stream and inner format]")
            continue
        if not nested_used:
            output, label = nested_base64(data)
            if output is not None:
                nested_used = True
                data = output
                details["steps"].append(label)
                continue
        break
    try:
        parsed = save_body(data, headers, prefix, descriptor, application_encoding)
    except Exception as error:
        path = prefix.with_suffix(".bin")
        path.write_bytes(data)
        parsed = {"format": "unknown", "body_path": str(path.relative_to(prefix.parent.parent)),
                  "exact_body_path": str(path.relative_to(prefix.parent.parent)), "decoded_bytes": len(data),
                  "sha256": hashlib.sha256(data).hexdigest(), "summary": "正文保留，结构分析发生错误",
                  "reason": "%s: %s" % (type(error).__name__, str(error)[:150])}
    details.update(parsed)
    details["steps"].append(details["format"])
    if raw != data:
        path = prefix.with_suffix(".wire.bin")
        path.write_bytes(raw)
        details["wire_body_path"] = str(path.relative_to(prefix.parent.parent))
    else:
        details["wire_body_path"] = details["exact_body_path"]
    if truncated:
        details["issues"].append("源记录标记正文被截断；保存的不是完整原始正文")
    details["decode_status"] = "unrecognized" if details["format"] == "unknown" else "decoded"
    if details["issues"] or details.get("reason"):
        details["decode_status"] = "partial" if details["format"] != "unknown" else "unrecognized"
    return details


def markdown_cell(value):
    return str(value or "").replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def run(args):
    source = Path(args.input).resolve()
    output = Path(args.output).resolve() if args.output else source.parent / "decoded"
    if output == source or source in output.parents:
        raise ValueError("输出目录不能是输入文件")
    output.mkdir(parents=True, exist_ok=True)
    bodies = output / "bodies"
    bodies.mkdir(exist_ok=True)
    descriptor = load_descriptor(args)
    limit = source.stat().st_size
    formats = Counter()
    states = Counter({key: 0 for key in ("decoded", "partial", "unrecognized", "failed", "no-body")})
    issues, seen = [], Counter()
    records = malformed = truncated = truncation_unknown = 0
    index_tmp = output / "index.jsonl.tmp"
    with source.open("rb") as stream, index_tmp.open("w", encoding="utf-8") as index:
        remaining, line_number = limit, 0
        while remaining:
            line = stream.readline(remaining)
            if not line:
                break
            remaining -= len(line)
            line_number += 1
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                if not isinstance(record, dict):
                    raise ValueError("顶层记录不是 JSON 对象")
            except (ValueError, UnicodeError) as error:
                malformed += 1
                index.write(json.dumps({"line": line_number, "decode_status": "invalid-record", "reason": str(error)}, ensure_ascii=False) + "\n")
                continue
            records += 1
            seq = record.get("seq", line_number)
            prefix = re.sub(r"[^A-Za-z0-9_-]", "_", str(seq))[:100] or str(line_number)
            seen[prefix] += 1
            if seen[prefix] > 1:
                prefix += "-line" + str(line_number)
            entry = {"seq": seq, "time": record.get("time"), "target": record.get("target"),
                     "method": record.get("method"), "uri": record.get("uri"), "status": record.get("status"),
                     "host": record.get("host"), "line": line_number}
            for side in ("request", "response"):
                details = decode_body(record, side, bodies / (prefix + "-" + side), args, descriptor)
                entry[side] = details
                states[details["decode_status"]] += 1
                formats[(side, details["format"])] += 1
                truncated += int(details["truncated"] is True)
                truncation_unknown += int(details["truncated"] is None and details["decode_status"] != "no-body")
                if details["decode_status"] in ("partial", "failed", "unrecognized") or details.get("schema_note"):
                    reason = "; ".join(filter(None, [details.get("reason"), details.get("schema_note")] + details["issues"]))
                    issues.append((seq, side, details["decode_status"], details["content_type"], reason, details.get("body_path")))
            index.write(json.dumps(entry, ensure_ascii=False) + "\n")
            if args.progress and records % 500 == 0:
                print("processed %d records" % records, flush=True)
    index_tmp.replace(output / "index.jsonl")
    report = ["# HTTP JSONL 解码报告", "", "输入：`%s`" % source, "",
              "本次固定读取 %d 字节，%d 条记录；无效 JSONL 行 %d 条。" % (limit, records, malformed), "",
              "## 状态统计", "", "| 状态 | 正文数 |", "| --- | ---: |"]
    report.extend("| %s | %d |" % item for item in sorted(states.items()))
    report += ["", "截断标记为 true 的正文：%d。截断或不完整压缩流仅保存已恢复部分，不冒充完整正文。" % truncated,
               "源记录没有布尔截断标记的非空正文：%d；索引中使用 truncated: null，不推断采集完整。" % truncation_unknown,
               "", "## 格式统计", "", "| 方向 | 格式 | 正文数 |", "| --- | --- | ---: |"]
    report.extend("| %s | %s | %d |" % (side, kind, count) for (side, kind), count in sorted(formats.items()))
    report += ["", "## 索引与正文", "", "- [index.jsonl](index.jsonl)：每条记录的请求与响应摘要、步骤、路径、状态和截断标记。",
               "- `body_path`：格式化内容或识别后的二进制文件；`exact_body_path`：各解码步骤之后的精确字节。",
               "- `wire_body_path`：仅做最外层 Base64 解码后的字节，保留原始内容编码。",
               "- JSON 格式化保留数字字面量、重复键及顺序；没有用浮点转换重写超大整数。",
               "- Protobuf/Tars 未知字段只按数字 tag 展开，不猜测广告或其他业务语义。",
               "- 未识别的二进制不自动标记为加密。没有读取 PCAP、密钥日志或执行 TLS 解密。",
               "", "## 需要核对的记录", "", "| seq | 方向 | 状态 | Content-Type | 原因 | 正文 |",
               "| --- | --- | --- | --- | --- | --- |"]
    for seq, side, state, content_type, reason, path in issues:
        link = "[查看](%s)" % path if path else ""
        report.append("| %s | %s | %s | %s | %s | %s |" % tuple(map(markdown_cell, (seq, side, state, content_type, reason, link))))
    if not issues:
        report.append("| — | — | — | — | 无 | — |")
    (output / "report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    summary = {"input": str(source), "output": str(output), "records": records, "invalid_lines": malformed,
               "snapshot_bytes": limit, "body_states": dict(states), "truncated_bodies": truncated,
               "truncation_unknown_bodies": truncation_unknown,
               "formats": {side + ":" + kind: count for (side, kind), count in formats.items()}}
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="导出的 requests.jsonl")
    parser.add_argument("-o", "--output", help="默认：输入 session 下的 decoded/")
    parser.add_argument("--max-body-bytes", type=int, default=64 * 1024 * 1024,
                        help="单次解压上限，默认 64 MiB；超限时保留原始内容并说明原因")
    parser.add_argument("--descriptor-set", action="append", default=[])
    parser.add_argument("--proto", action="append", default=[], help="需要已安装 protoc")
    parser.add_argument("--message-type", help="descriptor 中的消息全名")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    if args.max_body_bytes < 1:
        parser.error("--max-body-bytes 必须为正整数")
    run(args)


if __name__ == "__main__":
    main()
