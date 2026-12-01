#!/usr/bin/env python3
"""Receive YouTube Protobuf structure records without raw payloads or credentials."""

import argparse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import threading


ROOT = Path(__file__).resolve().parent
DEFAULT_OUTPUT = ROOT / "captures"
MAX_RECORD_BYTES = 512 * 1024
TARGET = re.compile(r"https://youtubei(?:-att)?\.googleapis\.com/youtubei/v1/"
                    r"(?:browse|next|player(?:/ad_break)?|search|reel/reel_watch_sequence|get_watch)")
AD_KEYS = {"playerPlacements", "playerSlots", "feedCards", "shortsCards"}
MESSAGE_TYPES = {"Browse", "Content", "SingleColumn", "BrowseTab", "Tab", "Element", "VideoRenderer",
                 "RenderInfo", "SectionList", "Section", "ItemSection", "RichItem", "Shelf", "RichSection",
                 "ReelShelf", "Next", "NextContent", "NextResult", "Search", "Command", "Shorts", "ShortEntry",
                 "ShortCommand", "ReelEndpoint", "AdClientParams", "Watch", "WatchContent", "Player", "Layout", "AdBreak"}


def integer(value, minimum=0, maximum=80000):
    return type(value) is int and minimum <= value <= maximum


def valid_fields(fields):
    return (isinstance(fields, list) and len(fields) <= 128
            and all(isinstance(item, dict) and set(item) == {"number", "wire", "count"}
                    and integer(item["number"], 1, 536870911)
                    and type(item["wire"]) is int and item["wire"] in (0, 1, 2, 5)
                    and integer(item["count"], 1) for item in fields))


def valid_record(record):
    if not isinstance(record, dict) or set(record) != {"version", "capturedAt", "request", "response", "structure"}:
        return False
    request, response, structure = (record.get(key) for key in ("request", "response", "structure"))
    if not all(isinstance(value, dict) for value in (request, response, structure)):
        return False
    return (
        type(record["version"]) is int and record["version"] == 1
        and integer(record["capturedAt"], 0, 9007199254740991)
        and set(request) == {"method", "url"}
        and request["method"] in ("", "GET", "POST", "HEAD")
        and isinstance(request["url"], str) and TARGET.fullmatch(request["url"]) is not None
        and set(response) == {"status", "format", "bodyBytes"}
        and integer(response["status"], 0, 599)
        and response["format"] in ("protobuf", "empty", "text", "oversized", "http-error", "unparsed")
        and integer(response["bodyBytes"], 0, 2147483647)
        and set(structure) == {"topFields", "messages", "layouts", "ads", "truncated"}
        and valid_fields(structure["topFields"])
        and isinstance(structure["messages"], list) and len(structure["messages"]) <= 128
        and all(isinstance(item, dict) and set(item) == {"path", "type", "fields"}
                and isinstance(item["path"], str) and len(item["path"]) <= 360
                and re.fullmatch(r"\$(?:\.[1-9][0-9]{0,8}){0,32}", item["path"])
                and isinstance(item["type"], str) and item["type"] in MESSAGE_TYPES
                and valid_fields(item["fields"]) for item in structure["messages"])
        and isinstance(structure["layouts"], list) and len(structure["layouts"]) <= 128
        and all(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,160}\.eml", value)
                for value in structure["layouts"])
        and isinstance(structure["ads"], dict) and set(structure["ads"]) == AD_KEYS
        and all(integer(value) for value in structure["ads"].values())
        and isinstance(structure["truncated"], bool)
    )


class CaptureStore:
    def __init__(self, directory):
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / ("youtube-capture-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".jsonl")
        self.count = 0
        self.lock = threading.Lock()

    def append(self, record):
        line = json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
        with self.lock:
            with self.path.open("a", encoding="utf-8") as output:
                output.write(line)
            self.count += 1
            return self.count


class Handler(BaseHTTPRequestHandler):
    store = None

    def do_GET(self):
        if self.path != "/status":
            self.send_error(404)
            return
        payload = json.dumps({"status": "ready", "records": self.store.count,
                              "file": str(self.store.path)}, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self):
        if self.path != "/capture":
            self.send_error(404)
            return
        if self.headers.get("X-YOUTUBE-Capture") != "v1":
            self.send_error(403)
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self.send_error(411)
            return
        if not 2 <= length <= MAX_RECORD_BYTES:
            self.send_error(413)
            return
        try:
            record = json.loads(self.rfile.read(length).decode("utf-8"))
            valid = valid_record(record)
        except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError, RecursionError):
            self.send_error(400)
            return
        if not valid:
            self.send_error(422)
            return
        number = self.store.append(record)
        print(f"Captured #{number}: {record['request']['url']}", flush=True)
        self.send_response(204)
        self.end_headers()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=18770)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    Handler.store = CaptureStore(args.output)
    with ThreadingHTTPServer((args.bind, args.port), Handler) as server:
        print(f"YouTube capture receiver: port {server.server_port}, /status", flush=True)
        print(f"Output: {Handler.store.path}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
