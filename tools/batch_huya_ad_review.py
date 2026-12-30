#!/usr/bin/env python3
"""Review whole exported sessions without requiring per-ad descriptions."""

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("indices", type=Path, nargs="+")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    scripts = Path(__file__).resolve().parent
    workspace = scripts.parent
    if args.output.resolve() in {p.resolve() for p in args.indices}:
        raise ValueError("Output must not overwrite an input index")
    sessions, packages = [], Counter()
    for source in args.indices:
        source = source.resolve()
        root = source.parent
        audit = root / "huya-module-audit.json"
        subprocess.run(["node", str(scripts / "audit_http_modules.cjs"), str(source),
                        "--app", "huya", "--output", str(audit)], cwd=workspace, check=True,
                       stdout=subprocess.PIPE, text=True)
        report = root / "huya-ad-batch-review.json"
        subprocess.run([sys.executable, "-B", str(scripts / "inspect_huya_ad_delivery.py"), str(source),
                        "--audit", str(audit), "--output", str(report)], cwd=workspace, check=True,
                       stdout=subprocess.PIPE, text=True)
        reviewed = json.loads(report.read_text())
        subprocess.run([sys.executable, "-B", str(scripts / "inspect_huya_startup.py"), str(source)],
                       cwd=workspace, check=True, stdout=subprocess.PIPE, text=True)
        startup = json.loads((root / "huya-startup-review/summary.json").read_text())
        for delivery in reviewed["deliveries"]:
            packages[delivery["request_context"].get("c_pkgname", "unattributed")] += 1
        sessions.append({"input": str(source), "report": str(report), "index_sha256": reviewed["index_sha256"],
                         "indexed_records": reviewed["indexed_records"], "summary": reviewed["summary"],
                         "errors": reviewed["errors"],
                         "selected_source_records": startup["selected_source_records"],
                         "pageview_source_records": startup["pageview_source_records"],
                         "observed_references_not_matched_by_module": reviewed["observed_references_not_matched_by_module"]})
    result = {"sessions": sessions, "indexed_records": sum(x["indexed_records"] for x in sessions),
              "responses": sum(x["summary"]["responses"] for x in sessions),
              "nonempty_items": sum(x["summary"]["nonempty_items"] for x in sessions),
              "empty_items": sum(x["summary"]["empty_items"] for x in sessions),
              "observed_package_response_counts": dict(packages),
              "notes": ["Inventory counts ad response entries, not displayed ads or unique creatives.",
                        "Unmatched references are review candidates, including merchant resources and navigation.",
                        "Only already decoded exported HTTP is read. No capture tools, TLS bypass or network requests."]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("indexed_records", "responses", "nonempty_items", "empty_items",
                                                "observed_package_response_counts")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
