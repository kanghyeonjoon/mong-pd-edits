"""Measure artifact bytes and cache behavior, never estimate undisclosed token usage."""
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edit_engine.pipeline import analyze
from edit_engine.model import write_json

p = argparse.ArgumentParser()
p.add_argument("--snapshot", required=True)
p.add_argument("--profile", default="profiles/ep9.json")
p.add_argument("--runs", default="runs")
p.add_argument("--out", required=True)
args = p.parse_args()
t = perf_counter(); first = analyze(args.snapshot, args.profile, None, args.runs); first_time = perf_counter() - t
t = perf_counter(); second = analyze(args.snapshot, args.profile, None, args.runs); second_time = perf_counter() - t
folder = Path(first["run_dir"])
source_bytes = Path(args.snapshot).stat().st_size
summary_bytes = (folder / "summary.json").stat().st_size
review_bytes = (folder / "review.json").stat().st_size
report = {"source_json_bytes": source_bytes, "summary_json_bytes": summary_bytes,
          "review_json_bytes": review_bytes, "summary_and_review_bytes": summary_bytes + review_bytes,
          "summary_and_review_reduction_percent": round(100 * (1 - (summary_bytes + review_bytes) / source_bytes), 3),
          "first_cache_hit": first["cache_hit"], "second_cache_hit": second["cache_hit"],
          "first_elapsed_seconds": round(first_time, 4), "second_elapsed_seconds": round(second_time, 4),
          "llm_calls": 0, "measured_tokens": None, "actual_llm_token_savings": "not_measured",
          "run_dir": first["run_dir"]}
write_json(args.out, report)
print(json.dumps(report, ensure_ascii=False, indent=2))
