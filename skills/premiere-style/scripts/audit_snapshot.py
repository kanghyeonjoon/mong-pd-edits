#!/usr/bin/env python3
"""Read-only Premiere snapshot audit. No Premiere or project mutation."""
import argparse
from collections import Counter
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import sys

TICKS_PER_SECOND = 254016000000
TIME_FIELDS = ("start", "end", "inPoint", "outPoint")


def ticks(value):
    if isinstance(value, bool):
        raise ValueError("Boolean is not a tick value")
    parsed = Decimal(str(value))
    if not parsed.is_finite() or parsed != parsed.to_integral_value():
        raise ValueError(f"Expected integer ticks, got {value!r}")
    return int(parsed)


def load_snapshot(path):
    raw = Path(path).read_text(encoding="utf-8-sig")
    relaxed = False
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        if not exc.msg.startswith("Invalid control character"):
            raise
        data = json.loads(raw, strict=False)
        relaxed = True
    if not isinstance(data, dict) or not isinstance(data.get("clips"), list):
        raise ValueError("Snapshot must be an object containing a clips array")
    for clip in data["clips"]:
        if not isinstance(clip, dict):
            raise ValueError("Each clip must be an object")
        for key in TIME_FIELDS:
            ticks(clip[key])
        if ticks(clip["end"]) < ticks(clip["start"]):
            raise ValueError(f"Negative timeline duration: {clip.get('name')}")
    return data, relaxed


def identity(clip):
    return {k: clip.get(k) for k in ("type", "track", "node", "name")}


def index_clips(data):
    result = {}
    for clip in data["clips"]:
        key = (clip.get("type"), clip.get("node"))
        if not all(isinstance(v, str) and v for v in key):
            raise ValueError("Comparison needs nonempty type and node for every clip")
        if key in result:
            raise ValueError(f"Duplicate clip identity: {key}")
        result[key] = clip
    return result


def compare(before, after):
    if not before.get("sequence") or before.get("sequence") != after.get("sequence"):
        raise ValueError("Comparison needs matching nonempty sequence IDs")
    old, new = index_clips(before), index_clips(after)
    changes, counts = [], Counter()
    for key in sorted(old.keys() & new.keys()):
        # Indices are positions, not stable identity; report all other fields.
        fields = sorted(k for k in old[key].keys() | new[key].keys()
                        if k != "index" and old[key].get(k) != new[key].get(k))
        if fields:
            changes.append({**identity(new[key]), "fields": fields})
            counts.update(fields)
    return {
        "added": [identity(new[k]) for k in sorted(new.keys() - old.keys())],
        "removed": [identity(old[k]) for k in sorted(old.keys() - new.keys())],
        "changed_count": len(changes), "changed_field_counts": dict(counts),
        "changed": changes,
        "sequence_end_changed": before.get("end") != after.get("end"),
        "ignored_fields": ["index"],
    }


def audit(data, selected_tracks=()):
    mismatches, manual = [], []
    for clip in data["clips"]:
        if not clip.get("mgt") or clip.get("disabled"):
            continue
        if str(clip.get("speed")) not in ("1", "1.0"):
            manual.append(identity(clip))
            continue
        duration = ticks(clip["end"]) - ticks(clip["start"])
        source = ticks(clip["outPoint"]) - ticks(clip["inPoint"])
        if abs(source - duration) > 1:
            mismatches.append({**identity(clip), "timeline_ticks": str(duration),
                               "source_span_ticks": str(source),
                               "difference_seconds": (source - duration) / TICKS_PER_SECOND})
    track_reports = []
    for kind, track in selected_tracks:
        spans = sorted((ticks(c["start"]), ticks(c["end"])) for c in data["clips"]
                       if c.get("type") == kind and c.get("track") == track
                       and not c.get("disabled"))
        gaps, covered_until = [], None
        for start, end in spans:
            if covered_until is not None and start > covered_until:
                gaps.append({"start_ticks": str(covered_until), "end_ticks": str(start),
                             "seconds": (start - covered_until) / TICKS_PER_SECOND})
            covered_until = max(end, covered_until if covered_until is not None else end)
        track_reports.append({"type": kind, "track": track, "active_clip_count": len(spans),
                              "internal_gaps": gaps})
    return {"sequence": data.get("sequence"), "name": data.get("name"),
            "clip_count": len(data["clips"]),
            "mgt_count": sum(bool(c.get("mgt")) for c in data["clips"]),
            "mgt_span_mismatch_count": len(mismatches), "mgt_span_mismatches": mismatches,
            "mgt_requiring_manual_speed_review": manual, "selected_tracks": track_reports}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--before")
    parser.add_argument("--out", help="Create a new JSON report; never overwrite existing files")
    parser.add_argument("--video-track", type=int, action="append", default=[])
    parser.add_argument("--audio-track", type=int, action="append", default=[])
    args = parser.parse_args()
    try:
        selected = [(k, n) for k, ns in (("video", args.video_track), ("audio", args.audio_track))
                    for n in ns]
        if any(n < 0 for _, n in selected):
            raise ValueError("Track indices must be nonnegative")
        data, relaxed = load_snapshot(args.snapshot)
        report = audit(data, selected)
        report["relaxed_control_character_parsing"] = {"snapshot": relaxed}
        if args.before:
            previous, previous_relaxed = load_snapshot(args.before)
            report["relaxed_control_character_parsing"]["before"] = previous_relaxed
            report["comparison"] = compare(previous, data)
        report["scope"] = "Read-only structural checks; no visual, listening or UI verification"
        rendered = json.dumps(report, ensure_ascii=False, indent=2)
        if args.out:
            with Path(args.out).open("x", encoding="utf-8") as handle:
                handle.write(rendered + "\n")
            print(json.dumps({"report": str(Path(args.out).resolve()),
                              "clips": report["clip_count"],
                              "mgt_span_mismatches": report["mgt_span_mismatch_count"],
                              "changed": report.get("comparison", {}).get("changed_count")},
                             ensure_ascii=False))
        else:
            print(rendered)
        return 0
    except (OSError, ValueError, KeyError, TypeError, InvalidOperation) as exc:
        print(f"Audit error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
