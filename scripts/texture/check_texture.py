"""
Step 3, part 3: checks textures.json on its own (it shares no code with build_texture.py,
so a mistake in the builder is caught here instead of being copied).
Run it from the video's folder:  python <SKILL_DIR>/scripts/texture/check_texture.py

Prints PASS or FAIL for each of 8 checks with the reasons, then RESULT: PASSED or
RESULT: FAILED. Exit code 0 = all passed, 1 = something failed.
Python 3, standard library only.
"""
import json
import sys
from pathlib import Path

# ---- Settings ----
SCENES_FILE = "scenes.json"
TEXTURES_FILE = "textures.json"
CATEGORIES_FILE = Path(__file__).resolve().parents[2] / "references" / "texture" / "categories.json"
TOL = 0.011    # times are rounded to 2 decimals
# ------------------

if hasattr(sys.stdout, "reconfigure"):   # print Hindi safely on Windows
    sys.stdout.reconfigure(encoding="utf-8")

NAMES = {
    1: "Valid JSON and fields",
    2: "Category is in categories.json",
    3: "Texture and accent belong to the category",
    4: "Beats: same count, ids and names as scenes.json",
    5: "Timing: same as scenes.json, starts at 0, ends at duration, no gaps",
    6: "Every colour is in the category's palette",
    7: "Hex colours match categories.json",
    8: "No two beats in a row with the same colour",
}


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def text(x):
    return isinstance(x, str) and x.strip() != ""


def check_fields(d):
    e = []
    if not isinstance(d, dict):
        return ["top level is not an object"]
    for k, ok in [("genre", text), ("category", text), ("texture", text), ("accent", text),
                  ("duration", num), ("total_beats", lambda v: isinstance(v, int)),
                  ("beats", lambda v: isinstance(v, list) and v)]:
        if k not in d:
            e.append(f"missing '{k}'")
        elif not ok(d[k]):
            e.append(f"'{k}' is empty or has the wrong type")
    for i, b in enumerate(d.get("beats") if isinstance(d.get("beats"), list) else [], 1):
        if not isinstance(b, dict):
            e.append(f"beat {i} is not an object")
            continue
        for k in ("id", "beat", "type", "start", "end", "colour", "hex"):
            if k not in b:
                e.append(f"beat {i} missing '{k}'")
        for k in ("start", "end"):
            if k in b and not num(b[k]):
                e.append(f"beat {i}: '{k}' must be a number")
        h = b.get("hex")
        if "hex" in b and not (isinstance(h, dict) and text(h.get("colour")) and text(h.get("dark"))):
            e.append(f"beat {i}: 'hex' needs 'colour' and 'dark'")
    if isinstance(d.get("beats"), list) and d.get("total_beats") != len(d["beats"]):
        e.append(f"total_beats is {d.get('total_beats')}, real count {len(d['beats'])}")
    return e


def run():
    res = {}
    spath, tpath = Path(SCENES_FILE), Path(TEXTURES_FILE)
    if not spath.exists():
        return {1: [f"{SCENES_FILE} not found"]}
    sc = json.loads(spath.read_text(encoding="utf-8"))
    try:
        d = json.loads(tpath.read_text(encoding="utf-8"))
        res[1] = check_fields(d)
    except FileNotFoundError:
        res[1] = [f"{TEXTURES_FILE} not found"]
    except json.JSONDecodeError as ex:
        res[1] = [f"not valid JSON: {ex}"]
    if res[1]:
        return res

    cats = {k: v for k, v in json.loads(CATEGORIES_FILE.read_text(encoding="utf-8")).items()
            if not k.startswith("_")}
    beats, sbeats = d["beats"], sc["beats"]

    # 2. Category
    cat = cats.get(d["category"])
    res[2] = [] if cat else [f"category {d['category']!r} is not in categories.json ({', '.join(cats)})"]

    # 3. Texture and accent
    e = []
    if cat:
        if d["texture"] != cat["texture"]:
            e.append(f"texture is {d['texture']!r}, the {d['category']} category says {cat['texture']!r}")
        if d["accent"] != cat["accent"]:
            e.append(f"accent is {d['accent']!r}, the {d['category']} category says {cat['accent']!r}")
        if d["genre"] != sc.get("genre"):
            e.append(f"genre is {d['genre']!r}, scenes.json says {sc.get('genre')!r}")
    else:
        e.append("skipped: the category is unknown")
    res[3] = e

    # 4. Beats match scenes.json
    e = []
    if len(beats) != len(sbeats):
        e.append(f"{len(beats)} beats, scenes.json has {len(sbeats)}")
    for i, (b, s) in enumerate(zip(beats, sbeats), 1):
        if b["id"] != i or s["id"] != i:
            e.append(f"beat #{i} has id {b['id']} (scenes.json: {s['id']})")
        if b["beat"] != s["beat"] or b["type"] != s["type"]:
            e.append(f"beat {i} is {b['beat']}/{b['type']}, scenes.json has {s['beat']}/{s['type']}")
    res[4] = e

    # 5. Timing
    e = []
    duration = round(float(sc["duration"]), 2)
    if abs(d["duration"] - duration) > TOL:
        e.append(f"duration is {d['duration']}, scenes.json says {duration}")
    for b, s in zip(beats, sbeats):
        if abs(b["start"] - s["start"]) > TOL or abs(b["end"] - s["end"]) > TOL:
            e.append(f"beat {b['id']} is {b['start']}-{b['end']}s, scenes.json has {s['start']}-{s['end']}s")
    if abs(beats[0]["start"]) > TOL:
        e.append(f"beat 1 starts at {beats[0]['start']}, must be 0")
    if abs(beats[-1]["end"] - duration) > TOL:
        e.append(f"last beat ends at {beats[-1]['end']}, must be {duration}")
    for p, n in zip(beats, beats[1:]):
        if abs(n["start"] - p["end"]) > TOL:
            e.append(f"gap or overlap between beat {p['id']} ({p['end']}) and beat {n['id']} ({n['start']})")
    res[5] = e

    # 6. Colours in the palette
    palette = cat["palette"] if cat else {}
    res[6] = [f"beat {b['id']}: colour {b['colour']!r} is not in the {d['category']} palette"
              for b in beats if b["colour"] not in palette] if cat else ["skipped: the category is unknown"]

    # 7. Hex colours
    e = []
    for b in beats:
        p = palette.get(b["colour"])
        if p and (b["hex"]["colour"] != p["colour"] or b["hex"]["dark"] != p["dark"]):
            e.append(f"beat {b['id']}: hex {b['hex']} is not the palette's {p['colour']}/{p['dark']}")
    res[7] = e

    # 8. No repeats
    res[8] = [f"beats {p['id']} and {n['id']} both use {n['colour']!r}"
              for p, n in zip(beats, beats[1:]) if p["colour"] == n["colour"]]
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
