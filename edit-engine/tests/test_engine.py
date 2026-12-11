from copy import deepcopy
from contextlib import contextmanager
from pathlib import Path
import tempfile
import unittest

from edit_engine.model import (InvalidInput, TPS, apply_plan, differences, digest, index, normalized,
                                read_json, snapshot_hash, tick, verify, write_json)
from edit_engine.pipeline import analyze
from edit_engine.rules import evaluate
from edit_engine.premiere import export_jsx


def clip(node, start=0, end=5, track=0, kind="video", mgt=False, media="camera.mp4"):
    return {"type": kind, "track": track, "index": 0, "node": node, "name": node,
            "start": str(start * TPS), "end": str(end * TPS), "inPoint": "0",
            "outPoint": str((120 if mgt else end - start) * TPS), "speed": 1,
            "disabled": False, "mgt": mgt, "media": media,
            "components": [{"name": "ADBE Test", "properties": [{"name": "Value", "value": 50}]}]}


def fixture():
    return {"sequence": "demo-sequence", "name": "클라이언트 규칙 데모", "end": str(10 * TPS), "clips": [
        clip("wide", 0, 5), clip("single", 5, 10),
        clip("bar", 1, 3, track=1, media="bar.png"),
        clip("q", 1, 3, track=2, mgt=True, media="text.aegraphic"),
        clip("text", 1, 3, track=3, mgt=True, media="text.aegraphic"),
        clip("voice", 0, 10, kind="audio", media="kim-microphone.wav")
    ]}


PROFILE = {"schema": 1, "normalize_mgt_span": True, "include_disabled_mgt": True, "continuity_tracks": []}


@contextmanager
def task_temp():
    root = (Path(__file__).resolve().parents[1] / "runs" / "test-tmp").resolve()
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as directory:
        assert Path(directory).resolve().parent == root
        yield directory


def decisions(snapshot):
    return {"schema": 1, "snapshot_hash": snapshot_hash(snapshot), "protected": [],
            "question_groups": [{"id": "question-1", "anchors": ["video:wide"],
                                 "members": ["video:bar", "video:q", "video:text"]}],
            "speech_groups": [], "captions": []}


class EngineTests(unittest.TestCase):
    def test_opaque_large_colors_keep_decimal_string_in_jsx(self):
        s = fixture()
        s['clips'][0]['components'][0]['properties'][0]['value'] = 18374686479671623000
        normalized_s = normalized(s)
        self.assertEqual(normalized_s['clips'][1]['components'][0]['properties'][0]['value'], 50)
        prop = index(normalized_s)['video:wide']['components'][0]['properties'][0]
        self.assertEqual(prop['value'], {'__premiere_number__': '18374686479671623000'})
        tagged = deepcopy(s)
        tagged['clips'][0]['components'][0]['properties'][0] = prop
        self.assertEqual(snapshot_hash(s), snapshot_hash(tagged))
        tagged['clips'][0]['components'][0]['properties'][0]['value']['__premiere_number__'] = '18374686479671621000'
        self.assertNotEqual(snapshot_hash(s), snapshot_hash(tagged))

    def test_animated_evaluated_value_is_not_a_user_edit(self):
        s = fixture()
        prop = s['clips'][-1]['components'][0]['properties'][0]
        prop['keys'] = [{'ticks': '0', 'value': 0}, {'ticks': str(TPS), 'value': 50}]
        plan = evaluate(s, PROFILE)['plan']
        after = apply_plan(s, plan)
        after['clips'][-1]['components'][0]['properties'][0]['value'] = 12.5
        self.assertTrue(verify(s, after, plan)['passed'])
        after['clips'][-1]['components'][0]['properties'][0]['keys'][1]['value'] = 49
        self.assertFalse(verify(s, after, plan)['passed'])

    def test_empty_or_incomplete_keys_do_not_hide_static_changes(self):
        for keys in ([], [{'ticks': '0'}]):
            s = fixture()
            s['clips'][0]['components'][0]['properties'][0]['keys'] = keys
            after = deepcopy(s)
            after['clips'][0]['components'][0]['properties'][0]['value'] = 123
            self.assertNotEqual(snapshot_hash(s), snapshot_hash(after))

    def test_normalize_only_source_out_preserve_style_audio(self):
        s = fixture(); r = evaluate(s, PROFILE); after = apply_plan(s, r["plan"])
        self.assertEqual(len(r["plan"]["patches"]), 2)
        self.assertTrue(all(x["fields"] == ["outPoint"] for x in differences(s, after)["changed"]))
        self.assertEqual(s["clips"][5], after["clips"][5])

    def test_question_three_members_follow_current_wide(self):
        s = fixture(); r = evaluate(s, PROFILE, decisions(s)); after = index(apply_plan(s, r["plan"]))
        for ident in ("video:bar", "video:q", "video:text"):
            self.assertEqual(after[ident]["start"], "0")
            self.assertEqual(after[ident]["end"], str(5 * TPS))
            self.assertEqual(after[ident]["outPoint"], str(5 * TPS))
        self.assertTrue(any(f["rule"] == "VISUAL_REVIEW" for f in r["findings"]))

    def test_idempotent_and_input_not_mutated(self):
        s = fixture(); original = deepcopy(s); p = evaluate(s, PROFILE, decisions(s))["plan"]
        once = apply_plan(s, p)
        self.assertEqual(once, apply_plan(once, p)); self.assertEqual(s, original)

    def test_no_mgt_patch_after_normalized(self):
        s = fixture(); p = evaluate(s, PROFILE)["plan"]
        self.assertEqual(evaluate(apply_plan(s, p), PROFILE)["plan"]["patches"], [])

    def test_stale_plan_preserves_user_edit(self):
        s = fixture(); p = evaluate(s, PROFILE)["plan"]; s["clips"][0]["name"] = "user edit"
        with self.assertRaises(InvalidInput): apply_plan(s, p)

    def test_stale_decisions_rejected(self):
        s = fixture(); d = decisions(s); s["clips"][0]["end"] = str(4 * TPS)
        with self.assertRaises(InvalidInput): evaluate(s, PROFILE, d)

    def test_removed_wide_not_recreated(self):
        s = fixture(); d = decisions(s); s["clips"] = s["clips"][1:]; d["snapshot_hash"] = snapshot_hash(s)
        r = evaluate(s, PROFILE, d)
        self.assertTrue(any(f["mode"] == "blocked" for f in r["findings"]))
        self.assertTrue(all(set(p["fields"]) == {"outPoint"} for p in r["plan"]["patches"]))

    def test_missing_group_member_is_blocked(self):
        s = fixture(); d = decisions(s); d["question_groups"][0]["members"].append("video:missing")
        self.assertTrue(any(f["mode"] == "blocked" for f in evaluate(s, PROFILE, d)["findings"]))

    def test_collision_blocks_whole_group(self):
        s = fixture(); s["clips"].append(clip("occupied", 3, 4, track=2, mgt=True))
        r = evaluate(s, PROFILE, decisions(s)); after = index(apply_plan(s, r["plan"]))
        self.assertEqual(after["video:bar"]["start"], str(TPS))
        self.assertTrue(any(f["mode"] == "blocked" for f in r["findings"]))

    def test_conflicting_groups_cannot_partially_apply(self):
        s = fixture(); d = decisions(s)
        d["speech_groups"] = [{"id": "conflict", "members": ["video:q"], "end_tick": str(2 * TPS)}]
        r = evaluate(s, PROFILE, d)
        self.assertEqual(sum(f["mode"] == "blocked" for f in r["findings"]), 2)
        self.assertTrue(all(set(p["fields"]) == {"outPoint"} for p in r["plan"]["patches"]))

    def test_disconnected_wides_not_bridged(self):
        s = fixture(); s["clips"].append(clip("later-wide", 6, 8, track=4)); d = decisions(s)
        d["question_groups"][0]["anchors"].append("video:later-wide")
        self.assertTrue(any(f["mode"] == "blocked" for f in evaluate(s, PROFILE, d)["findings"]))

    def test_current_anchor_determines_timing(self):
        s = fixture(); s["clips"][0]["end"] = str(4 * TPS)
        p = evaluate(s, PROFILE, decisions(s))["plan"]
        self.assertEqual(index(apply_plan(s, p))["video:text"]["end"], str(4 * TPS))

    def test_protected_target_no_patch(self):
        s = fixture(); d = decisions(s); d["protected"] = ["video:q"]
        r = evaluate(s, PROFILE, d)
        self.assertNotIn("video:q", [p["id"] for p in r["plan"]["patches"]])

    def test_retimed_graphic_only_review(self):
        s = fixture(); s["clips"][3]["speed"] = 2
        r = evaluate(s, PROFILE)
        self.assertNotIn("video:q", [p["id"] for p in r["plan"]["patches"]])
        self.assertTrue(any(f["mode"] == "review" for f in r["findings"]))

    def test_speech_end_trims_group(self):
        s = fixture(); d = decisions(s); d["question_groups"] = []
        d["speech_groups"] = [{"id": "speech-1", "members": ["video:q", "video:text"], "end_tick": str(2 * TPS)}]
        after = index(apply_plan(s, evaluate(s, PROFILE, d)["plan"]))
        self.assertEqual(after["video:q"]["end"], str(2 * TPS))

    def test_speech_extension_requires_review(self):
        s = fixture(); d = decisions(s); d["question_groups"] = []
        d["speech_groups"] = [{"id": "speech-1", "members": ["video:q"], "end_tick": str(6 * TPS)}]
        r = evaluate(s, PROFILE, d)
        self.assertTrue(any(f["mode"] == "blocked" for f in r["findings"]))

    def test_caption_semantics_not_blindly_rewritten(self):
        s = fixture(); d = decisions(s); d["captions"] = [{"clip": "video:text", "text": "붓기가 있다고 해서\n다 안 하는 건 아닙니다"}]
        r = evaluate(s, PROFILE, d)
        self.assertTrue(any(f["rule"] == "SINGLE_LINE" for f in r["findings"]))
        self.assertTrue(all(set(p["fields"]) <= {"start", "end", "outPoint"} for p in r["plan"]["patches"]))

    def test_audio_gap_report_does_not_cut(self):
        s = fixture(); s["clips"][5]["end"] = str(3 * TPS)
        s["clips"].append(clip("voice2", 4, 10, kind="audio", media="kim-microphone.wav"))
        p = {**PROFILE, "continuity_tracks": [{"type": "audio", "track": 0}]}
        r = evaluate(s, p)
        self.assertEqual(sum(f["rule"] == "TRACK_GAP" for f in r["findings"]), 1)
        self.assertFalse(any(p["id"].startswith("audio:") for p in r["plan"]["patches"]))

    def test_master_audio_mismatch(self):
        p = {**PROFILE, "master_audio": {"track": 0, "media": "other.wav"}}
        self.assertTrue(any(f["rule"] == "MASTER_AUDIO" for f in evaluate(fixture(), p)["findings"]))

    def test_ambiguous_identity_rejected(self):
        s = fixture(); s["clips"].append(deepcopy(s["clips"][0]))
        with self.assertRaises(InvalidInput): evaluate(s, PROFILE)

    def test_integer_precision_beyond_javascript_number(self):
        s = fixture(); s["clips"][3]["inPoint"] = "9007199254740993"; s["clips"][3]["outPoint"] = "9008199254740993"
        after = index(apply_plan(s, evaluate(s, PROFILE)["plan"]))
        self.assertEqual(int(after["video:q"]["outPoint"]), 9007199254740993 + 2 * TPS)

    def test_float_ticks_rejected(self):
        with self.assertRaises(InvalidInput): tick(12.0)

    def test_tampered_plan_rejected(self):
        s = fixture(); p = evaluate(s, PROFILE)["plan"]; p["patches"][0]["fields"]["outPoint"]["after"] = "1"
        with self.assertRaises(InvalidInput): apply_plan(s, p)

    def test_unexpected_audio_change_fails_verification(self):
        s = fixture(); p = evaluate(s, PROFILE)["plan"]; a = apply_plan(s, p); a["clips"][5]["outPoint"] = str(9 * TPS)
        self.assertFalse(verify(s, a, p)["passed"])

    def test_style_change_fails_verification(self):
        s = fixture(); p = evaluate(s, PROFILE)["plan"]; a = apply_plan(s, p); a["clips"][3]["components"][0]["properties"][0]["value"] = 51
        self.assertFalse(verify(s, a, p)["passed"])

    def test_positional_index_ignored(self):
        s = fixture(); t = deepcopy(s); t["clips"][1]["index"] = 999; t["clips"].reverse()
        self.assertEqual(snapshot_hash(s), snapshot_hash(t))

    def test_legacy_json_and_duplicate_keys(self):
        with task_temp() as d:
            p = Path(d) / "data.json"; p.write_text('{"text":"a\nb"}', encoding="utf-8")
            self.assertTrue(read_json(p)[1])
            p.write_text('{"a":1,"a":2}', encoding="utf-8")
            with self.assertRaises(InvalidInput): read_json(p)

    def test_cache_reuse_and_tampering(self):
        with task_temp() as d:
            root = Path(d); s, p = root / "snapshot.json", root / "profile.json"
            write_json(s, fixture()); write_json(p, PROFILE)
            first = analyze(s, p, None, root / "runs"); second = analyze(s, p, None, root / "runs")
            self.assertFalse(first["cache_hit"]); self.assertTrue(second["cache_hit"])
            (Path(first["run_dir"]) / "plan.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(InvalidInput): analyze(s, p, None, root / "runs")

    def test_wrong_profile_key_rejected(self):
        with self.assertRaises(InvalidInput): evaluate(fixture(), {**PROFILE, "normalise_mgt_span": True})

    def test_jsx_is_dry_by_default_and_never_overwrites(self):
        s = fixture(); p = evaluate(s, PROFILE)["plan"]
        with task_temp() as d:
            target = Path(d) / "preview.jsx"
            self.assertFalse(export_jsx(s, p, target)["executed"])
            self.assertIn("var APPLY = false", target.read_text())
            with self.assertRaises(FileExistsError): export_jsx(s, p, target)
            with self.assertRaises(InvalidInput): export_jsx(s, p, Path(d)/"apply.jsx", True)


if __name__ == "__main__":
    unittest.main()
