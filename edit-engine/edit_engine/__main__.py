import argparse
import json
from pathlib import Path
import sys
from .model import InvalidInput, apply_plan, read_json, snapshot_hash, verify, write_json
from .pipeline import analyze
from .premiere import export_jsx, export_snapshot_jsx
from .rules import RULES


def main():
    parser = argparse.ArgumentParser(description="클라이언트 편집 규칙 엔진 — 로컬 계산, AI 호출 없음")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("rules", help="List implemented rules")
    collector = sub.add_parser("export-snapshot-jsx", help="Generate a read-only Premiere snapshot collector")
    collector.add_argument("--out", required=True, help="New .jsx filename")
    collector.add_argument("--snapshot-out", required=True, help="New absolute .json path on the Premiere host")
    collector.add_argument("--sequence", help="Sequence ID; omit to use the active sequence at execution time")
    a = sub.add_parser("analyze", help="Audit, build a plan, simulate, cache and report")
    a.add_argument("--snapshot", required=True)
    a.add_argument("--profile", default="profiles/ep9.json")
    a.add_argument("--decisions")
    a.add_argument("--out", default="runs")
    b = sub.add_parser("decisions-template", help="Bind an empty decision manifest to a snapshot")
    b.add_argument("--snapshot", required=True)
    b.add_argument("--out", required=True)
    for command in ("simulate", "verify", "export-jsx"):
        c = sub.add_parser(command)
        c.add_argument("--snapshot", required=True, help="Before snapshot")
        c.add_argument("--plan", required=True)
        c.add_argument("--out", required=True)
        if command == "verify":
            c.add_argument("--after", required=True)
        if command == "export-jsx":
            c.add_argument("--enable-apply", action="store_true")
            c.add_argument("--backup")
    args = parser.parse_args()
    try:
        if args.command == "rules":
            result = RULES
        elif args.command == "export-snapshot-jsx":
            result = export_snapshot_jsx(args.out, args.snapshot_out, args.sequence)
        elif args.command == "analyze":
            result = analyze(args.snapshot, args.profile, args.decisions, args.out)
        else:
            snapshot, _ = read_json(args.snapshot)
            if args.command == "decisions-template":
                result = {"schema": 1, "snapshot_hash": snapshot_hash(snapshot), "protected": [],
                          "question_groups": [], "speech_groups": [], "captions": []}
                write_json(args.out, result)
                result = {"file": str(Path(args.out).resolve()), "snapshot_hash": result["snapshot_hash"]}
            else:
                plan, _ = read_json(args.plan)
                if args.command == "simulate":
                    after = apply_plan(snapshot, plan)
                    write_json(args.out, after)
                    result = {"file": str(Path(args.out).resolve()), "phase": "offline_simulation", "live_project_modified": False}
                elif args.command == "verify":
                    after, _ = read_json(args.after)
                    result = verify(snapshot, after, plan)
                    write_json(args.out, result)
                    print(json.dumps(result, ensure_ascii=False))
                    return 0 if result["passed"] else 1
                else:
                    result = export_jsx(snapshot, plan, args.out, args.enable_apply, args.backup)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (InvalidInput, ValueError, KeyError, TypeError, OSError) as error:
        print(json.dumps({"error": str(error), "live_project_modified": False}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
