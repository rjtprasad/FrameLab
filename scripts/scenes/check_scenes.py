"""
Step 2, part 3: checks scenes.json on its own (it shares no code with build_scenes.py,
so a mistake in the builder is caught here instead of being copied).
Run it from the video's folder:  python <SKILL_DIR>/scripts/scenes/check_scenes.py

Prints PASS or FAIL for each of 8 checks with the reasons, then RESULT: PASSED or
RESULT: FAILED. Exit code 0 = all passed, 1 = something failed.
Python 3, standard library only.
"""
import json
import re
import sys
from pathlib import Path

# ---- Settings ----
TRANSCRIPT_FILE = "transcript.json"
SCENES_FILE = "scenes.json"
BEAT_TYPES_FILE = Path(__file__).resolve().parents[2] / "references" / "scenes" / "beat_types.json"
MIN_LEN, MAX_LEN = 1.5, 6.0    # allowed scene length, seconds
TINY_WORD = 0.06               # a word shorter than this has a bad time from Step 1
TOL = 0.011                    # times are rounded to 2 decimals
# ------------------

if hasattr(sys.stdout, "reconfigure"):   # print Hindi safely on Windows
    sys.stdout.reconfigure(encoding="utf-8")

PUNCT = "।॥.,?!:;\"'“”‘’()[]-–—…"
NAMES = {
    1: "Valid JSON and fields",
    2: "Text match",
    3: "Timing: starts at 0, ends at duration, no gaps or overlaps",
    4: f"Scene length {MIN_LEN:g}-{MAX_LEN:g}s and length = end - start",
    5: "Clean cuts: each scene starts at its first word",
    6: "Scene words: same as the transcript, match the narration, inside the scene",
    7: "Beats: name, type, purpose, scenes, start/end",
    8: "Numbering and totals",
}


def norm(s):
    return " ".join(str(s).split())


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def text(x):
    return isinstance(x, str) and x.strip() != ""


def bare(narration):
    """The narration's words without punctuation, punctuation-only tokens dropped."""
    return [t.strip(PUNCT) for t in narration.split() if t.strip(PUNCT)]


def check_fields(d):
    e = []
    if not isinstance(d, dict):
        return ["top level is not an object"]
    for k, ok in [("genre", text), ("script_text", text), ("duration", num), ("total_beats", lambda v: isinstance(v, int)),
                  ("total_scenes", lambda v: isinstance(v, int)), ("beats", lambda v: isinstance(v, list))]:
        if k not in d:
            e.append(f"missing '{k}'")
        elif not ok(d[k]):
            e.append(f"'{k}' has the wrong type")
    for bi, b in enumerate(d.get("beats") if isinstance(d.get("beats"), list) else [], 1):
        where = f"beat {bi}"
        if not isinstance(b, dict):
            e.append(f"{where} is not an object")
            continue
        for k in ("id", "beat", "type", "purpose", "start", "end", "scenes"):
            if k not in b:
                e.append(f"{where} missing '{k}'")
        if not isinstance(b.get("scenes"), list):
            e.append(f"{where}: 'scenes' must be a list")
            continue
        for si, s in enumerate(b["scenes"], 1):
            w = f"{where} scene {si}"
            if not isinstance(s, dict):
                e.append(f"{w} is not an object")
                continue
            for k in ("scene", "start", "end", "length", "idea", "narration", "words"):
                if k not in s:
                    e.append(f"{w} missing '{k}'")
            for k in ("start", "end", "length"):
                if k in s and not num(s[k]):
                    e.append(f"{w}: '{k}' must be a number")
            for k in ("idea", "narration"):
                if k in s and not text(s[k]):
                    e.append(f"{w}: '{k}' is empty")
            if not isinstance(s.get("words", []), list):
                e.append(f"{w}: 'words' must be a list")
                continue
            for wi, x in enumerate(s.get("words", []), 1):
                if not (isinstance(x, dict) and isinstance(x.get("word"), str)
                        and num(x.get("start")) and num(x.get("end"))):
                    e.append(f"{w} word {wi} needs word, start and end")
    return e


def run():
    res = {}
    tpath, spath = Path(TRANSCRIPT_FILE), Path(SCENES_FILE)
    if not tpath.exists():
        return {1: [f"{TRANSCRIPT_FILE} not found"]}
    tr = json.loads(tpath.read_text(encoding="utf-8"))
    try:
        d = json.loads(spath.read_text(encoding="utf-8"))
        res[1] = check_fields(d)
    except FileNotFoundError:
        res[1] = [f"{SCENES_FILE} not found"]
    except json.JSONDecodeError as ex:
        res[1] = [f"not valid JSON: {ex}"]
    if res[1]:
        return res

    beats = d["beats"]
    scenes = [s for b in beats for s in b["scenes"]]
    duration = round(float(tr["metadata"]["duration"]), 2)
    tw = tr["words"]

    # 2. Text match: the narrations, joined, are the script
    e = []
    if norm(d["script_text"]) != norm(tr["script_text"]):
        e.append("script_text is not the transcript's script_text")
    joined = norm(" ".join(s["narration"] for s in scenes)).split()
    want = norm(tr["script_text"]).split()
    if joined != want:
        k = next((i for i, (a, b) in enumerate(zip(joined, want)) if a != b), min(len(joined), len(want)))
        e.append(f"narrations differ from the script at token #{k + 1}: "
                 f"got '{' '.join(joined[k:k + 4])}', expected '{' '.join(want[k:k + 4])}'")
    res[2] = e

    # 3. Timing
    e = []
    if abs(d["duration"] - duration) > TOL:
        e.append(f"duration is {d['duration']}, transcript says {duration}")
    if scenes and abs(scenes[0]["start"]) > TOL:
        e.append(f"scene 1 starts at {scenes[0]['start']}, must be 0")
    if scenes and abs(scenes[-1]["end"] - duration) > TOL:
        e.append(f"last scene ends at {scenes[-1]['end']}, must be {duration}")
    for p, n in zip(scenes, scenes[1:]):
        gap = round(n["start"] - p["end"], 2)
        if abs(gap) > TOL:
            e.append(f"{'gap' if gap > 0 else 'overlap'} of {abs(gap)}s between scene {p['scene']} and {n['scene']}")
    res[3] = e

    # 4. Length (and whether a bad Step 1 time is the cause)
    e = []
    for s in scenes:
        real = round(s["end"] - s["start"], 2)
        if abs(s["length"] - real) > TOL:
            e.append(f"scene {s['scene']}: length {s['length']} but end - start = {real}")
        if real < MIN_LEN - TOL or real > MAX_LEN + TOL:
            msg = f"scene {s['scene']} is {real}s (allowed {MIN_LEN:g}-{MAX_LEN:g}s)"
            tiny = [w["word"] for w in s["words"] if w["end"] - w["start"] < TINY_WORD]
            if real < MIN_LEN and tiny:
                msg += (f"; its words {', '.join(tiny)} have Step 1 times under {TINY_WORD}s, "
                        "so the cause may be the transcript, not the cut")
            e.append(msg)
    res[4] = e

    # 5. Clean cuts
    e = []
    for i, s in enumerate(scenes):
        if not s["words"]:
            e.append(f"scene {s['scene']} has no words")
            continue
        want_t = 0.0 if i == 0 else s["words"][0]["start"]
        if abs(s["start"] - want_t) > TOL:
            e.append(f"scene {s['scene']} starts at {s['start']}s, but its first word "
                     f"'{s['words'][0]['word']}' starts at {want_t}s")
    res[5] = e

    # 6. Scene words
    e = []
    allw = [w for s in scenes for w in s["words"]]
    if len(allw) != len(tw):
        e.append(f"scenes hold {len(allw)} words, transcript has {len(tw)}")
    else:
        for i, (a, b) in enumerate(zip(allw, tw), 1):
            if a["word"] != b["word"] or abs(a["start"] - b["start"]) > TOL or abs(a["end"] - b["end"]) > TOL:
                e.append(f"word #{i} '{a['word']}' {a['start']}-{a['end']} is not the transcript's "
                         f"'{b['word']}' {b['start']}-{b['end']}")
                break
    for s in scenes:
        if bare(s["narration"]) != [w["word"] for w in s["words"]]:
            e.append(f"scene {s['scene']}: its words do not match its narration")
        for w in s["words"]:
            if w["start"] < s["start"] - TOL or w["end"] > s["end"] + TOL:
                e.append(f"scene {s['scene']}: '{w['word']}' ({w['start']}-{w['end']}) is outside the scene")
    res[6] = e

    # 7. Beats
    e = []
    types = {k for k in json.loads(BEAT_TYPES_FILE.read_text(encoding="utf-8")) if not k.startswith("_")}
    for b in beats:
        lbl = f"beat {b['id']}"
        if not isinstance(b["beat"], str) or not re.match(r"^[a-z][a-z0-9_]*$", b["beat"]):
            e.append(f"{lbl}: name {b['beat']!r} is not snake_case")
        if b["type"] not in types:
            e.append(f"{lbl}: type {b['type']!r} is not in beat_types.json")
        if not text(b["purpose"]):
            e.append(f"{lbl} has no purpose")
        if not b["scenes"]:
            e.append(f"{lbl} has no scenes")
            continue
        if abs(b["start"] - b["scenes"][0]["start"]) > TOL:
            e.append(f"{lbl} start {b['start']} is not its first scene's start {b['scenes'][0]['start']}")
        if abs(b["end"] - b["scenes"][-1]["end"]) > TOL:
            e.append(f"{lbl} end {b['end']} is not its last scene's end {b['scenes'][-1]['end']}")
    for p, n in zip(beats, beats[1:]):
        if abs(n["start"] - p["end"]) > TOL:
            e.append(f"beat {n['id']} starts at {n['start']}, beat {p['id']} ends at {p['end']}")
    res[7] = e

    # 8. Numbering and totals
    e = []
    for i, b in enumerate(beats, 1):
        if b["id"] != i:
            e.append(f"beat #{i} has id {b['id']}")
    for i, s in enumerate(scenes, 1):
        if s["scene"] != i:
            e.append(f"scene #{i} is numbered {s['scene']}")
    if d["total_beats"] != len(beats):
        e.append(f"total_beats is {d['total_beats']}, real count {len(beats)}")
    if d["total_scenes"] != len(scenes):
        e.append(f"total_scenes is {d['total_scenes']}, real count {len(scenes)}")
    res[8] = e
    return res


def main():
    res = run()
    ok = True
    for k, name in NAMES.items():
        if k not in res:
            print(f"[SKIP] {k}. {name} (fix check 1 first)")
            ok = False
            continue
        errs = res[k]
        ok = ok and not errs
        print(f"[{'FAIL' if errs else 'PASS'}] {k}. {name}")
        for m in errs[:8]:
            print(f"       - {m}")
        if len(errs) > 8:
            print(f"       - ... {len(errs) - 8} more")
    print("RESULT: PASSED" if ok else "RESULT: FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
