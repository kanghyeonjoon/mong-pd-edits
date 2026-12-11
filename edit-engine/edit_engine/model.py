"""Snapshot/patch protocol. Times remain integer Premiere ticks, never floats."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

TPS = 254016000000
TIME_FIELDS = ("start", "end", "inPoint", "outPoint")
PATCH_FIELDS = {"start", "end", "outPoint"}


class InvalidInput(ValueError):
    pass


def tick(value):
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise InvalidInput(f"Ticks must be an integer or decimal integer string: {value!r}")
    if isinstance(value, str) and (not value or not value.isdecimal()):
        raise InvalidInput(f"Invalid tick string: {value!r}")
    number = int(value)
    if number < 0:
        raise InvalidInput("Negative ticks are unsupported")
    return number


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise InvalidInput(f"Duplicate JSON key: {key}")
        obj[key] = value
    return obj


def read_json(path):
    text = Path(path).read_text(encoding="utf-8-sig")
    def parse(strict):
        return json.loads(text, strict=strict, object_pairs_hook=_unique_object,
                          parse_constant=lambda v: (_ for _ in ()).throw(InvalidInput(v)))
    try:
        return parse(True), []
    except json.JSONDecodeError as error:
        if not error.msg.startswith("Invalid control character"):
            raise
        return parse(False), ["Legacy unescaped string control characters accepted; JSON only, no eval"]


def canonical(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(data):
    return sha256(canonical(data).encode("utf-8")).hexdigest()


def write_json(path, data):
    with Path(path).open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")


def key(clip):
    return f"{clip['type']}:{clip['node']}"


def index(snapshot):
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get("sequence"), str) or not snapshot["sequence"]:
        raise InvalidInput("Snapshot needs a nonempty sequence ID")
    if not isinstance(snapshot.get("clips"), list):
        raise InvalidInput("Snapshot needs a clips array")
    tick(snapshot["end"])
    result = {}
    for clip in snapshot["clips"]:
        if not isinstance(clip, dict):
            raise InvalidInput("Each clip must be an object")
        if clip.get("type") not in ("video", "audio") or not isinstance(clip.get("node"), str) or not clip["node"]:
            raise InvalidInput("Every clip needs type and node")
        ident = key(clip)
        if ident in result:
            raise InvalidInput(f"Duplicate clip identity: {ident}")
        if type(clip.get("track")) is not int or clip["track"] < 0:
            raise InvalidInput(f"Invalid track: {ident}")
        for field in TIME_FIELDS:
            tick(clip[field])
        if tick(clip["end"]) <= tick(clip["start"]) or tick(clip["outPoint"]) < tick(clip["inPoint"]):
            raise InvalidInput(f"Invalid clip duration: {ident}")
        for field in ("mgt", "disabled"):
            if type(clip.get(field)) is not bool:
                raise InvalidInput(f"Explicit {field} boolean required: {ident}")
        result[ident] = clip
    return result


def stable_effect_value(value):
    """Avoid ExtendScript numeric-literal rounding of opaque packed colors."""
    if type(value) in (int, float) and abs(value) > 9007199254740991:
        return {"__premiere_number__": str(value)}
    if isinstance(value, list):
        return [stable_effect_value(item) for item in value]
    if isinstance(value, dict):
        return {k: stable_effect_value(v) for k, v in value.items()}
    return value


def normalized(snapshot):
    index(snapshot)
    result = deepcopy(snapshot)
    result["end"] = str(tick(result["end"]))
    for clip in result["clips"]:
        clip.pop("index", None)  # A position is not an identity.
        for field in TIME_FIELDS:
            clip[field] = str(tick(clip[field]))
        # Premiere's getValue() on an animated property is the evaluated value
        # at the current playhead/render position, not an additional setting.
        # Keep every key time/value; only omit this redundant, volatile sample.
        for component in clip.get("components", []):
            for prop in component.get("properties", []):
                if "value" in prop:
                    prop["value"] = stable_effect_value(prop["value"])
                keys = prop.get("keys")
                if (isinstance(keys, list) and keys and
                        all(isinstance(k, dict) and "ticks" in k and "value" in k for k in keys)):
                    prop.pop("value", None)
                    for frame in keys:
                        frame["value"] = stable_effect_value(frame["value"])
    result["clips"].sort(key=key)
    return result


def snapshot_hash(snapshot):
    return digest(normalized(snapshot))


def graphic(clip):
    return clip["type"] == "video" and (clip["mgt"] or
        Path(clip.get("media", "")).suffix.lower() in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".psd"))


def unit_speed(clip):
    return type(clip.get("speed")) in (int, float) and clip["speed"] == 1


def clip_ref(clip):
    return {"id": key(clip), "name": clip.get("name", ""), "track": clip["track"]}


def seal_plan(before, patches):
    plan = {"schema": 1, "sequence": before["sequence"], "before_hash": snapshot_hash(before), "patches": patches}
    after = deepcopy(before)
    mapping = index(after)
    for patch in patches:
        for field, change in patch["fields"].items():
            mapping[patch["id"]][field] = change["after"]
    plan["after_hash"] = snapshot_hash(after)
    plan["plan_hash"] = digest(plan)
    return plan


def apply_plan(snapshot, plan):
    body = {k: v for k, v in plan.items() if k != "plan_hash"}
    if plan.get("schema") != 1 or plan.get("plan_hash") != digest(body):
        raise InvalidInput("Unsupported or modified plan")
    if snapshot["sequence"] != plan["sequence"]:
        raise InvalidInput("Wrong sequence")
    current_hash = snapshot_hash(snapshot)
    if current_hash == plan["after_hash"]:
        return deepcopy(snapshot)  # Idempotent, including a no-op plan.
    if current_hash != plan["before_hash"]:
        raise InvalidInput("Snapshot changed since planning; analyze the latest snapshot again")
    result = deepcopy(snapshot)
    mapping = index(result)
    seen = set()
    for patch in plan["patches"]:
        ident = patch["id"]
        if ident in seen or ident not in mapping:
            raise InvalidInput(f"Duplicate or missing patch target: {ident}")
        seen.add(ident)
        clip = mapping[ident]
        if not graphic(clip) or not unit_speed(clip):
            raise InvalidInput(f"Only unit-speed graphics can be patched: {ident}")
        for field, change in patch["fields"].items():
            if field not in PATCH_FIELDS or str(tick(clip[field])) != change["before"]:
                raise InvalidInput(f"Invalid patch field/precondition: {ident}.{field}")
            clip[field] = str(tick(change["after"]))
    if snapshot_hash(result) != plan["after_hash"]:
        raise InvalidInput("Plan did not produce its declared result")
    return result


def differences(expected, actual):
    a, b = normalized(expected), normalized(actual)
    ac, bc = index(a), index(b)
    changes = []
    for ident in sorted(ac.keys() & bc.keys()):
        fields = sorted(k for k in ac[ident].keys() | bc[ident].keys()
                        if (k in ac[ident]) != (k in bc[ident]) or ac[ident].get(k) != bc[ident].get(k))
        if fields:
            changes.append({"id": ident, "fields": fields})
    top = sorted(k for k in a.keys() | b.keys() if k != "clips" and
                 ((k in a) != (k in b) or a.get(k) != b.get(k)))
    return {"added": sorted(bc.keys() - ac.keys()), "removed": sorted(ac.keys() - bc.keys()),
            "changed": changes, "sequence_fields": top}


def verify(before, after, plan):
    expected = apply_plan(before, plan)
    delta = differences(expected, after)
    return {"passed": not any(delta.values()), "differences_from_plan": delta,
            "scope": "All snapshot fields except positional clip index and evaluated values of keyed properties; all captured key times/values preserved; no visual/audio/UI test"}
