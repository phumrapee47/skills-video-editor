"""Build a frame-accurate location storyboard and audit measured cue times."""
import json
from pathlib import Path


def direct(brief):
    def required(obj, key):
        if not isinstance(obj, dict) or not isinstance(obj.get(key), str) or not obj[key].strip():
            raise ValueError("Missing text: " + key)
        return obj[key].strip()

    plan = {k: required(brief, k) for k in ("product", "audience", "usp", "cta")}
    fps = brief.get("fps", 24)
    duration = brief.get("length_s", 20)
    if type(fps) is not int or not 1 <= fps <= 240:
        raise ValueError("fps must be an integer in 1..240")
    if type(duration) not in (int, float) or not 1 <= duration <= 600:
        raise ValueError("length_s must be in 1..600")
    rooms = [
        (("bidet", "toilet", "ฝารองนั่ง", "ชักโครก"), "bathroom", "ceramic bowl, hinge, vanity", "soft window light, warm stone", "quiet room tone"),
        (("coffee", "espresso", "กาแฟ"), "kitchen", "worktop, cup, backsplash", "side-lit morning, warm timber", "kitchen ambience"),
        (("desk lamp", "โคมไฟตั้งโต๊ะ"), "workspace", "desk, book, socket", "evening practical, soft fill", "quiet studio")]
    preset = next((p for keys, *p in rooms if any(k in plan["product"].casefold() for k in keys)), None)
    scene = dict(zip(("location", "props", "light", "ambience"), preset or []))
    if "scene" in brief:
        scene = {k: required(brief["scene"], k) for k in ("location", "props", "light", "ambience")}
    if not scene:
        raise ValueError("Supply scene with location, props, light and ambience")
    features = brief.get("features")
    if not isinstance(features, list) or not features:
        raise ValueError("Provide at least one demonstrable feature")
    shots = [dict(role="context", camera="wide, ease in", show=plan["product"] + " in " + scene["location"],
                  sound=scene["ambience"])]
    for feature in features:
        demo = {k: required(feature, k) for k in ("action", "anchor", "sound")}
        if "claim" in feature:
            demo["claim"] = required(feature, "claim")
            demo["source"] = required(feature, "source")
        shots.append(dict(role="demo", camera="locked", **demo))
    shots.append(dict(role="close", camera="ease out", show=plan["cta"], sound="brand resolve"))
    total = round(duration * fps)
    if total < len(shots) * fps * 2:
        raise ValueError("Allow at least two seconds per shot or reduce features")
    for i, shot in enumerate(shots):
        start, end = [round(total * n / len(shots)) for n in (i, i + 1)]
        event = start + ((end - start) // 3 if shot["role"] == "demo" else 0)
        shot.update(start=start, end_exclusive=end, event=event, sound_frame=event)
    return dict(**plan, scene=scene, fps=fps, frames=total, shots=shots)


def review(plan, measured):
    if not isinstance(measured, list) or len(measured) != len(plan["shots"]):
        raise ValueError("One measured audio onset frame per shot required")
    fixes = []
    for index, (shot, actual) in enumerate(zip(plan["shots"], measured)):
        if type(actual) is not int or not 0 <= actual < plan["frames"]:
            raise ValueError("Invalid measured frame")
        delta = shot["sound_frame"] - actual
        if abs(delta) > 1:
            fixes.append(dict(shot=index, move_audio_frames=delta))
    return fixes


def run(directory, brief_file, cues):
    if not brief_file:
        raise ValueError("direct requires --brief-file")
    plan = direct(json.loads(Path(brief_file).read_text(encoding="utf8")))
    if cues:
        plan["audio_fixes"] = review(plan, json.loads(Path(cues).read_text(encoding="utf8")))
    directory.mkdir(exist_ok=True, parents=True)
    output = directory / "direction.json"
    output.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(output)
    return int(bool(plan.get("audio_fixes")))
