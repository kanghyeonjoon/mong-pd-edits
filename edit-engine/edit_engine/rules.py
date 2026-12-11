"""Pure rules: explicit decisions in, repeatable findings and time patches out."""
from collections import Counter
from copy import deepcopy
from .model import (InvalidInput, TPS, TIME_FIELDS, clip_ref, digest, graphic, index, key,
                    seal_plan, snapshot_hash, tick, unit_speed)

RULES = {
    "MGT_SPAN": "MOGRT 소스 길이와 타임라인 길이 일치",
    "QUESTION_HOLD": "현재 질문 풀샷 시작부터 종료까지 바·Q·본문 유지",
    "SPEECH_END": "명시된 발화 종료에 그래픽 그룹 종료",
    "SINGLE_LINE": "줄바꿈 자막의 의미 단위 재분할 검토",
    "TRACK_GAP": "명시한 주 영상·음성 트랙 내부 공백 탐지",
    "MASTER_AUDIO": "명시된 주 음원의 경로 일치 확인",
    "GROUP_BLOCKED": "그룹의 누락·충돌·보호 상태 확인",
    "VISUAL_REVIEW": "첫 프레임의 등장 효과·구도·가독성 확인",
}


def evaluate(snapshot, profile, decisions=None):
    clips = index(snapshot)
    if not isinstance(profile, dict) or (decisions is not None and not isinstance(decisions, dict)):
        raise InvalidInput("Profile and decisions must be objects")
    if profile.get("schema") != 1:
        raise InvalidInput("Unsupported profile schema")
    allowed_profile = {"schema", "name", "normalize_mgt_span", "include_disabled_mgt", "continuity_tracks", "master_audio"}
    if set(profile) - allowed_profile:
        raise InvalidInput("Unknown profile fields: " + str(sorted(set(profile) - allowed_profile)))
    for field in ("normalize_mgt_span", "include_disabled_mgt"):
        if field in profile and type(profile[field]) is not bool:
            raise InvalidInput(f"{field} must be a boolean")
    decisions = decisions or {}
    if set(decisions) - {"schema", "snapshot_hash", "protected", "question_groups", "speech_groups", "captions"}:
        raise InvalidInput("Unknown decision fields")
    if decisions and (decisions.get("schema") != 1 or decisions.get("snapshot_hash") != snapshot_hash(snapshot)):
        raise InvalidInput("Decisions must be bound to this exact snapshot hash")
    protected = set(decisions.get("protected", []))
    if protected - clips.keys():
        raise InvalidInput("Protected clip missing from current snapshot")
    findings, normalise, proposals = [], set(), []

    def finding(rule, targets, mode, reason, **detail):
        item = {"rule": rule, "targets": sorted(targets), "mode": mode, "reason": reason, **detail}
        item["id"] = digest(item)[:20]
        findings.append(item)

    if profile.get("normalize_mgt_span", False):
        for ident, clip in clips.items():
            if not clip["mgt"] or (clip["disabled"] and not profile.get("include_disabled_mgt", False)):
                continue
            if ident in protected:
                continue
            if not unit_speed(clip):
                finding("MGT_SPAN", [ident], "review", "속도 변경 그래픽은 수동 검토")
                continue
            normalise.add(ident)

    groups = decisions.get("question_groups", []) + decisions.get("speech_groups", [])
    ids = [g.get("id") for g in groups]
    if any(not isinstance(i, str) or not i for i in ids) or len(ids) != len(set(ids)):
        raise InvalidInput("Each group needs a unique nonempty ID")
    for group in groups:
        question = group in decisions.get("question_groups", [])
        rule = "QUESTION_HOLD" if question else "SPEECH_END"
        members = group.get("members", [])
        if not members or len(members) != len(set(members)):
            raise InvalidInput("Group needs unique member IDs")
        missing = set(members) - clips.keys()
        if missing or protected.intersection(members):
            finding("GROUP_BLOCKED", members, "blocked", "누락되거나 보호된 그래픽이 있음", group=group["id"])
            continue
        if any(not graphic(clips[i]) or not unit_speed(clips[i]) or clips[i]["disabled"] for i in members):
            finding("GROUP_BLOCKED", members, "blocked", "활성 일반 속도 그래픽 그룹만 처리 가능", group=group["id"])
            continue
        target = {}
        if question:
            anchors = group.get("anchors", [])
            if not anchors or len(anchors) != len(set(anchors)) or set(anchors) - clips.keys():
                finding("GROUP_BLOCKED", members, "blocked", "현재 풀샷이 없거나 앵커가 잘못됨; 삭제한 풀샷을 복원하지 않음", group=group["id"])
                continue
            a = [clips[i] for i in anchors]
            if any(c["type"] != "video" or c["disabled"] or graphic(c) for c in a):
                finding("GROUP_BLOCKED", members, "blocked", "활성 촬영 영상 앵커가 필요함", group=group["id"])
                continue
            spans = sorted((tick(c["start"]), tick(c["end"])) for c in a)
            start, end = spans[0]
            disconnected = False
            for left, right in spans[1:]:
                if left > end:
                    disconnected = True
                end = max(end, right)
            if disconnected:
                finding("GROUP_BLOCKED", members, "blocked", "풀샷 사이 공백을 질문 바로 연결하지 않음", group=group["id"])
                continue
            target = {i: {"start": str(start), "end": str(end)} for i in members}
        else:
            end = tick(group["end_tick"])
            if any(end <= tick(clips[i]["start"]) for i in members):
                finding("GROUP_BLOCKED", members, "blocked", "발화 종료점이 그래픽 시작점 이전임", group=group["id"])
                continue
            if any(end > tick(clips[i]["end"]) for i in members):
                finding("GROUP_BLOCKED", members, "blocked", "발화 종료 규칙은 축소만 수행; 연장은 소스 확인 필요", group=group["id"])
                continue
            target = {i: {"end": str(end)} for i in members}
        proposals.append({"id": group["id"], "rule": rule, "targets": target})

    # Conflicting decisions and expanded lane overlaps block the whole group.
    blocked = set()
    for n, group in enumerate(proposals):
        for other in proposals[n + 1:]:
            for ident in group["targets"].keys() & other["targets"].keys():
                for field in group["targets"][ident].keys() & other["targets"][ident].keys():
                    if group["targets"][ident][field] != other["targets"][ident][field]:
                        blocked.update((group["id"], other["id"]))
    while True:
        proposed = deepcopy(clips)
        for group in proposals:
            if group["id"] not in blocked:
                for ident, fields in group["targets"].items():
                    proposed[ident].update(fields)
        newly_blocked = set()
        for group in proposals:
            if group["id"] in blocked:
                continue
            for ident in group["targets"]:
                c = proposed[ident]
                for other_id, other in proposed.items():
                    if other_id == ident or other["disabled"] or (other["type"], other["track"]) != (c["type"], c["track"]):
                        continue
                    new_a, new_b = max(tick(c["start"]), tick(other["start"])), min(tick(c["end"]), tick(other["end"]))
                    old_a = max(tick(clips[ident]["start"]), tick(clips[other_id]["start"]))
                    old_b = min(tick(clips[ident]["end"]), tick(clips[other_id]["end"]))
                    if new_a < new_b and (new_a < old_a or new_b > old_b or old_a >= old_b):
                        newly_blocked.add(group["id"])
        if not newly_blocked - blocked:
            break
        blocked.update(newly_blocked)

    proposed = deepcopy(clips)
    reasons = {i: {"MGT_SPAN"} for i in normalise}
    for group in proposals:
        members = list(group["targets"])
        if group["id"] in blocked:
            finding("GROUP_BLOCKED", members, "blocked", "다른 결정 또는 같은 트랙 클립과 충돌; 그룹 시간 변경 보류", group=group["id"])
            continue
        for ident, fields in group["targets"].items():
            proposed[ident].update(fields)
            normalise.add(ident)
            reasons.setdefault(ident, set()).add(group["rule"])
        if group["rule"] == "QUESTION_HOLD":
            finding("VISUAL_REVIEW", members, "review", "시간 정렬과 별개로 첫 프레임의 등장 지연·페이드 및 구도 확인", group=group["id"])

    patches = []
    for ident in sorted(normalise):
        after, before = proposed[ident], clips[ident]
        after["outPoint"] = str(tick(after["inPoint"]) + tick(after["end"]) - tick(after["start"]))
        fields = {f: {"before": str(tick(before[f])), "after": str(tick(after[f]))}
                  for f in ("start", "end", "outPoint") if tick(before[f]) != tick(after[f])}
        if fields:
            patches.append({"id": ident, "name": before.get("name", ""), "fields": fields, "rules": sorted(reasons[ident])})
            finding(next(r for r in sorted(reasons[ident], reverse=True)), [ident], "planned", "그래픽 시간 속성만 변경 계획에 포함", fields=sorted(fields))

    for caption in decisions.get("captions", []):
        ident, text = caption["clip"], caption["text"]
        if ident not in clips or not isinstance(text, str):
            raise InvalidInput("Caption decision references a missing clip or invalid text")
        if "\n" in text or "\r" in text:
            finding("SINGLE_LINE", [ident], "review", "조건·부정어를 보존하며 한 줄씩 의미 단위 분할 필요", text=text)

    for lane in profile.get("continuity_tracks", []):
        if lane.get("type") not in ("video", "audio") or type(lane.get("track")) is not int or lane["track"] < 0:
            raise InvalidInput("Invalid continuity track")
        rows = sorted((c for c in clips.values() if c["type"] == lane["type"] and c["track"] == lane["track"] and not c["disabled"]), key=lambda c: tick(c["start"]))
        covered, previous = None, None
        for clip in rows:
            if covered is not None and tick(clip["start"]) > covered:
                finding("TRACK_GAP", [key(previous), key(clip)], "review", "트랙 내부 공백; 의도된 쉼인지 확인 후 결정",
                        start_tick=str(covered), end_tick=clip["start"], seconds=(tick(clip["start"]) - covered) / TPS)
            if covered is None or tick(clip["end"]) > covered:
                covered, previous = tick(clip["end"]), clip

    master = profile.get("master_audio")
    if master:
        if type(master.get("track")) is not int or not master.get("media"):
            raise InvalidInput("master_audio needs track and exact media path")
        for ident, c in clips.items():
            if c["type"] == "audio" and c["track"] == master["track"] and not c["disabled"]:
                normal = lambda p: p.replace("\\", "/").casefold()
                if normal(c.get("media", "")) != normal(master["media"]):
                    finding("MASTER_AUDIO", [ident], "review", "지정 주 음원과 다른 클립; 자동 교체하지 않음", media=c.get("media", ""))

    findings.sort(key=lambda f: (f["mode"], f["rule"], f["id"]))
    return {"findings": findings, "plan": seal_plan(snapshot, patches),
            "counts": dict(Counter(f["mode"] for f in findings))}
