"""Content-addressed runs: AI consumes summary/review, not the full timeline."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from . import __version__
from .model import (InvalidInput, apply_plan, canonical, digest, index, read_json,
                    snapshot_hash, write_json, verify)
from .rules import evaluate


def engine_hash():
    source = Path(__file__).parent
    return digest({p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(source.glob("*.py"))})


def check_cache(folder, run_id):
    manifest, _ = read_json(folder / "manifest.json")
    if manifest.get("run_id") != run_id:
        raise InvalidInput("Cache manifest mismatch")
    expected_files = {"audit.json", "plan.json", "review.json", "summary.json", "verification.json", "report.md"}
    if set(manifest.get("files", {})) != expected_files:
        raise InvalidInput("Invalid cache file manifest")
    for name, checksum in manifest["files"].items():
        if sha256((folder / name).read_bytes()).hexdigest() != checksum:
            raise InvalidInput(f"Cache modified: {name}; use a new run directory")


def analyze(snapshot_path, profile_path, decisions_path, output_root):
    snapshot, warnings = read_json(snapshot_path)
    profile, pw = read_json(profile_path)
    decisions, dw = read_json(decisions_path) if decisions_path else ({}, [])
    identity = {"engine_version": __version__, "engine_hash": engine_hash(),
                "snapshot_hash": snapshot_hash(snapshot), "profile_hash": digest(profile),
                "decisions_hash": digest(decisions)}
    run_id = digest(identity)
    folder = Path(output_root).resolve() / run_id
    if folder.exists():
        check_cache(folder, run_id)
        summary, _ = read_json(folder / "summary.json")
        return {"cache_hit": True, "run_dir": str(folder), "summary": summary}
    result = evaluate(snapshot, profile, decisions)
    simulated = apply_plan(snapshot, result["plan"])
    # A second execution must be a no-op, without reapplying a trim.
    if snapshot_hash(apply_plan(simulated, result["plan"])) != snapshot_hash(simulated):
        raise InvalidInput("Idempotence check failed")
    verification = verify(snapshot, simulated, result["plan"])
    review = [f for f in result["findings"] if f["mode"] != "planned"]
    refs = index(snapshot)
    requests = [{**item, "clips": [{"id": i, "name": refs[i].get("name", ""),
                                    "start": refs[i]["start"], "end": refs[i]["end"]}
                                   for i in item["targets"] if i in refs]} for item in review]
    summary = {"schema": 1, **identity, "phase": "offline_plan",
               "clips": len(snapshot["clips"]), "patches": len(result["plan"]["patches"]),
               "findings_by_mode": result["counts"],
               "findings_by_rule": dict(Counter(f["rule"] for f in result["findings"])),
               "review_ids": [f["id"] for f in review[:8]], "review_count": len(review),
               "simulation_verified": verification["passed"], "live_project_modified": False,
               "llm_calls": 0, "visual_audio_ui": "not_checked",
               "parser_notes": warnings + pw + dw}
    folder.mkdir(parents=True, exist_ok=False)
    write_json(folder / "audit.json", {"identity": identity, "findings": result["findings"]})
    write_json(folder / "plan.json", result["plan"])
    write_json(folder / "review.json", {"schema": 1, "snapshot_hash": identity["snapshot_hash"], "items": requests})
    write_json(folder / "summary.json", summary)
    write_json(folder / "verification.json", verification)
    report = (f"# 클라이언트 편집 규칙 실행\n\n엔진 {__version__} · 오프라인 수정 계획\n\n"
              f"- 검사한 클립: {summary['clips']}\n- 시간 속성 수정 계획: {summary['patches']}개 클립\n"
              f"- 판단/검토 필요: {len(review)}건\n- 외부 AI 호출: 0회\n"
              "- 실제 Premiere 수정·출력·청취·시각 검수: 수행하지 않음\n\n"
              "`summary.json`을 먼저 읽고 필요한 항목만 `review.json`에서 확인한다. "
              "`audit.json`과 원본 스냅샷 전체를 매번 AI에 보내지 않는다.\n\n"
              "수정 계획은 입력 스냅샷에 묶여 있다. 사용자가 편집한 뒤에는 최신 스냅샷으로 다시 실행한다. "
              "캐시 적중은 동일 입력의 분석 재사용이며 현재 편집본의 시각/소리 검수 통과가 아니다.\n")
    (folder / "report.md").write_text(report, encoding="utf-8")
    files = {p.name: sha256(p.read_bytes()).hexdigest() for p in folder.iterdir() if p.is_file()}
    write_json(folder / "manifest.json", {"run_id": run_id, "files": files})
    return {"cache_hit": False, "run_dir": str(folder), "summary": summary}
