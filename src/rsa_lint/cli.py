"""Command-line interface for rsa-lint."""
from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .checks import Result, check_ad
from .reader import read_file

DELIMITERS = {"comma": ",", "semicolon": ";", "tab": "\t"}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rsa-lint",
                                description="Validate Google Ads Responsive Search Ad text in CSV/TSV files.")
    p.add_argument("files", nargs="+", help="CSV or TSV files to check")
    p.add_argument("--json", action="store_true", help="print results as JSON")
    p.add_argument("--errors-only", action="store_true", help="hide warnings")
    p.add_argument("--strict", action="store_true", help="exit with 1 on warnings too")
    p.add_argument("--delimiter", choices=sorted(DELIMITERS), help="force delimiter (default: auto)")
    p.add_argument("--encoding", help="force file encoding (default: auto)")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def format_text(path: str, results: list[Result]) -> str:
    lines = []
    for r in results:
        if not r.issues:
            continue
        lines.append(f"{path}:{r.ad.row}  {r.ad.label}")
        for i in r.issues:
            lines.append(f"  {i.severity:<8}{i.field:<14} {i.rule}: {i.message}")
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    delim = DELIMITERS.get(args.delimiter) if args.delimiter else None
    report, out, ads = {}, [], 0
    errors = warnings = 0
    for path in args.files:
        try:
            results = [check_ad(ad) for ad in read_file(path, args.encoding, delim)]
        except (OSError, UnicodeError, LookupError) as e:
            print(f"rsa-lint: cannot read {path}: {e}", file=sys.stderr)
            return 2
        for r in results:
            if args.errors_only:
                r.issues = [i for i in r.issues if i.severity == "error"]
            errors += sum(i.severity == "error" for i in r.issues)
            warnings += sum(i.severity == "warning" for i in r.issues)
        ads += len(results)
        report[path] = [r.to_dict() for r in results if r.issues]
        out.append(format_text(path, results))
    if args.json:
        print(json.dumps({"ads": ads, "errors": errors, "warnings": warnings, "files": report},
                         ensure_ascii=False, indent=2))
    else:
        body = "".join(out)
        if body:
            print(body)
        print(f"{ads} ad(s) checked: {errors} error(s), {warnings} warning(s)")
    return 1 if errors or (args.strict and warnings) else 0


if __name__ == "__main__":
    sys.exit(main())
