"""Compare deterministic rules with the saved Show9 edit, without opening Premiere."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edit_engine.model import read_json, verify, snapshot_hash, tick, write_json
from edit_engine.rules import evaluate


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--archive", required=True, help="ep9_20261014 folder")
    p.add_argument("--out", required=True)
    args = p.parse_args()
    root = Path(args.archive)
    before, _ = read_json(root / "TextDurationV14" / "before.json")
    after, _ = read_json(root / "TextDurationV14" / "after.json")
    profile, _ = read_json(Path(__file__).resolve().parents[1] / "profiles/ep9.json")
    result = evaluate(before, profile)
    report = verify(before, after, result["plan"])
    fields = Counter(f for patch in result["plan"]["patches"] for f in patch["fields"])
    assert report["passed"] and len(result["plan"]["patches"]) == 372
    assert fields == {"outPoint": 372}
    # V18 uses explicit semantic anchors from the final archive; no name guessing for new jobs.
    final, _ = read_json(root / "QuestionHoldV18" / "after.json")
    old_plan, _ = read_json(root / "QuestionHoldV18" / "plan.json")
    groups = []
    for group in old_plan["groups"]:
        prefix = "WIDE_V15_F_" + group["suffix"]
        anchors = ["video:" + c["node"] for c in final["clips"]
                   if c["type"] == "video" and (c["name"] == prefix or c["name"].startswith(prefix + "_"))]
        if not anchors:
            raise AssertionError("Historical anchor missing: " + prefix)
        groups.append({"id": "archive-question-" + group["suffix"], "anchors": anchors,
                       "members": ["video:" + n for n in group["ids"]]})
    decision = {"schema": 1, "snapshot_hash": snapshot_hash(final), "question_groups": groups}
    final_result = evaluate(final, {"schema": 1, "normalize_mgt_span": False}, decision)
    assert not any(f["mode"] == "blocked" for f in final_result["findings"]), final_result["findings"]
    assert not any(f in ("start", "end") for p in final_result["plan"]["patches"] for f in p["fields"])
    output = {"v14": {"clips": len(before["clips"]), "patches": 372, "changed_fields": dict(fields),
                       "matches_historical_after": report["passed"]},
              "v18": {"question_groups": len(groups), "members": sum(len(g["members"]) for g in groups),
                       "timing_changes_needed": 0, "visual_review_still_required": True},
              "scope": "Archived snapshots only; no live project mutation, listening or rendering"}
    write_json(args.out, output)
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
