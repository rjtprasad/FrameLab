"""
Step 7: makes the on-screen titles. Run it from the video's folder:

    python <SKILL_DIR>/scripts/titles/titles.py show
    python <SKILL_DIR>/scripts/titles/titles.py build [--force] <<'PLAN'
    {"titles": [{"from_word": 7, "to_word": 9,
                 "lines": [{"text": "79 years", "size": "big"}], "colour": "beat"},
                {"from_word": 52, "to_word": 60,
                 "lines": [{"text": "new army", "size": "small"},
                           {"text": "headquarters", "size": "big"}], "colour": "white"}]}
    PLAN

show   prints the title language and limits, then every beat (with what a "beat" colour would
       look like) and every scene with its numbered words.
build  checks the AI's titles, times them and gives each its colour; saves titles.json.

The AI decides which moments get a title, its text, its lines (one big line, or one big and one
small line in the order it wants) and whether it is white or takes the beat's colour. The script:
  - times: a title starts when from_word starts and ends when to_word ends; one shorter than
    min_seconds is stretched (into the next scene if needed)
  - colour: "beat" = a light shade of the beat's texture colour (same hue; shade_lightness and
    shade_saturation), only if
    that colour is warm (warm_hues, min_saturation); a cool or grey beat colour stays white
  - text: put in CAPITALS
  - checks: lines, word limits, language, no two titles on screen at once, max_seconds

Settings are in config/title_style.json.

Output (first word):
  DONE           titles.json saved
  ALREADY_DONE   titles.json exists; add --force to rebuild it
  NO_TRANSCRIPT  transcript.json is missing: run Step 1
  NO_SCENES      scenes.json is missing: run Step 2
  NO_TEXTURES    textures.json is missing: run Step 3
  ERROR          something has problems; every one is listed

Python 3, standard library only.
"""
import colorsys
import json
import re
import sys
from pathlib import Path

# ---- Settings ----
TRANSCRIPT_FILE = "transcript.json"   # input, in the video's folder (from Step 1)
SCENES_FILE = "scenes.json"           # input (from Step 2)
TEXTURES_FILE = "textures.json"       # input (from Step 3): the beat colours
OUT_FILE = "titles.json"              # output
STYLE_FILE = Path(__file__).resolve().parents[2] / "config" / "title_style.json"
GAP = 0.05                            # seconds kept free between two titles
LANGUAGES = {"english": "latin", "hinglish": "latin", "hindi": "devanagari"}
# ------------------

DEVANAGARI = re.compile(r"[\u0900-\u097F]")


def utf8_console():
    """Print and read Hindi safely on Windows (no-op on Mac/Linux)."""
    for stream in (sys.stdout, sys.stdin):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def load_style():
    try:
        data = json.loads(STYLE_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ValueError(f"{STYLE_FILE.name} is not valid JSON: {e}")
    need = ("language", "default_colour", "shade_lightness", "shade_saturation", "warm_hues", "min_saturation",
            "min_seconds", "max_seconds", "big_max_words", "small_max_words")
    missing = [k for k in need if k not in data]
    if missing:
        raise ValueError(f"{STYLE_FILE.name} is missing: {', '.join(missing)}")
    if data["language"] not in LANGUAGES:
        raise ValueError(f'{STYLE_FILE.name}: language must be one of {", ".join(LANGUAGES)}')
    return data


def load_inputs():
    """(transcript, scenes, textures), or prints NO_... and exits."""
    files = ((TRANSCRIPT_FILE, "NO_TRANSCRIPT", 1), (SCENES_FILE, "NO_SCENES", 2), (TEXTURES_FILE, "NO_TEXTURES", 3))
    out = []
    for name, code, step in files:
        if not Path(name).exists():
            print(f"{code} {name} not found in this folder: run Step {step}")
            sys.exit(1)
        try:
            out.append(json.loads(Path(name).read_text(encoding="utf-8")))
        except json.JSONDecodeError as e:
            print(f"ERROR could not read {name}: {e}")
            sys.exit(1)
    tr, sc, tx = out
    if not tr.get("words") or not sc.get("beats") or not tx.get("beats"):
        print("ERROR transcript.json has no words, or scenes.json / textures.json has no beats")
        sys.exit(1)
    return tr, sc, tx


def scene_list(sc):
    return [s for b in sc["beats"] for s in b.get("scenes", [])]


def scene_of_word(tr, sc):
    """{word id: scene number}, matching the words in order."""
    ids = [w["id"] for w in tr["words"]]
    out, n = {}, 0
    for s in scene_list(sc):
        for _ in s.get("words", []):
            if n < len(ids):
                out[ids[n]] = s["scene"]
            n += 1
    return out


# ---- Colour ----
def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def rgb_hex(rgb):
    return "#" + "".join(f"{round(max(0, min(1, c)) * 255):02x}" for c in rgb)


def is_warm(hexcode, style):
    h, l, s = colorsys.rgb_to_hls(*hex_rgb(hexcode))
    hue = h * 360
    lo, hi = style["warm_hues"]
    in_range = lo <= hue <= hi if lo <= hi else (hue >= lo or hue <= hi)
    return in_range and s >= style["min_saturation"]


def light_shade(hexcode, style):
    """Same hue as the beat colour, at a fixed light lightness and saturation."""
    h, _, _ = colorsys.rgb_to_hls(*hex_rgb(hexcode))
    return rgb_hex(colorsys.hls_to_rgb(h, style["shade_lightness"] / 100, style["shade_saturation"] / 100))


def beat_at(t, tx):
    for b in tx["beats"]:
        if b["start"] <= t < b["end"]:
            return b
    return tx["beats"][-1]


def title_colour(beat, style):
    """(hex, note) a "beat" title gets in this beat."""
    c = beat["hex"]["colour"]
    if is_warm(c, style):
        return light_shade(c, style), "warm"
    return style["default_colour"], "cool, stays white"


# ---- Show ----
def show(tr, sc, tx, style):
    print("━━ 1. Title settings ━━")
    print(f"language: {style['language']}")
    print(f"big line: at most {style['big_max_words']} words · small line: at most {style['small_max_words']} words")
    print(f"on screen: at least {style['min_seconds']}s (shorter ones are stretched), at most {style['max_seconds']}s; "
          "never two titles at once")

    words = {w["id"]: w for w in tr["words"]}
    scene_words = {}
    for wid, s in scene_of_word(tr, sc).items():
        scene_words.setdefault(s, []).append(wid)
    tex_beats = {b["id"]: b for b in tx["beats"]}
    print("\n━━ 2. Beats and scenes ━━")
    for b in sc["beats"]:
        tb = tex_beats.get(b["id"], beat_at(b["start"], tx))
        shade, note = title_colour(tb, style)
        print(f"\nBeat {b['id']} {b.get('beat', '')} ({b.get('type', '')}): {b.get('purpose', '')}")
        print(f"   colour \"beat\" here = {shade} ({tb['colour']}, {note})")
        for s in b.get("scenes", []):
            print(f"  Scene {s['scene']} [{s['start']:.2f}-{s['end']:.2f}s] {s.get('idea', '')}")
            print(f"      {s.get('narration', '')}")
            print("      " + "  ".join(f"{wid} {words[wid]['word']}" for wid in scene_words.get(s["scene"], [])))
    print(f"\nTotal: {len(scene_list(sc))} scenes, {len(words)} words, {tr['metadata'].get('duration')}s")


# ---- Build ----
def check_plan(plan, words, style):
    """(titles, errors): titles with start/end, sorted by time."""
    if not isinstance(plan, dict) or not isinstance(plan.get("titles"), list) or not plan["titles"]:
        return [], ['the plan must be {"titles": [ ... ]} with at least one title']
    errors, out = [], []
    script = LANGUAGES[style["language"]]
    for n, t in enumerate(plan["titles"], 1):
        where = f"title {n}"
        if not isinstance(t, dict):
            errors.append(f"{where} must be an object")
            continue
        a, b = t.get("from_word"), t.get("to_word")
        if not (isinstance(a, int) and isinstance(b, int) and a in words and b in words and a <= b):
            errors.append(f"{where}: from_word and to_word must be word numbers, from_word <= to_word")
            continue
        lines = t.get("lines")
        if not isinstance(lines, list) or len(lines) not in (1, 2):
            errors.append(f"{where}: lines must be a list of 1 or 2 lines")
            continue
        sizes = [ln.get("size") if isinstance(ln, dict) else None for ln in lines]
        if len(lines) == 1 and sizes != ["big"]:
            errors.append(f'{where}: a one-line title is one "big" line')
        if len(lines) == 2 and sorted(map(str, sizes)) != ["big", "small"]:
            errors.append(f'{where}: a two-line title has one "big" and one "small" line')
        clean = []
        for ln in lines:
            text = ln.get("text") if isinstance(ln, dict) else None
            if not isinstance(text, str) or not text.strip():
                errors.append(f"{where}: a line has no text")
                continue
            text = " ".join(text.split())
            limit = style["big_max_words"] if ln.get("size") == "big" else style["small_max_words"]
            if len(text.split()) > limit:
                errors.append(f'{where}: "{text}" has more than {limit} words for a {ln.get("size")} line')
            if script == "latin" and DEVANAGARI.search(text):
                errors.append(f'{where}: "{text}" is not in {style["language"]} (Latin letters)')
            clean.append({"text": text.upper() if script == "latin" else text, "size": ln.get("size")})
        colour = t.get("colour", "white")
        if colour not in ("white", "beat"):
            errors.append(f'{where}: colour must be "white" or "beat"')
        out.append({"from_word": a, "to_word": b, "lines": clean, "colour": colour,
                    "start": words[a]["start"], "end": words[b]["end"], "n": n})
    if errors:
        return [], errors

    out.sort(key=lambda t: t["start"])
    for x, y in zip(out, out[1:]):
        if x["end"] > y["start"]:
            errors.append(f"title {x['n']} (words {x['from_word']}-{x['to_word']}) is still on screen when "
                          f"title {y['n']} (words {y['from_word']}-{y['to_word']}) starts: only one title at a time")
    for t in out:
        if t["end"] - t["start"] > style["max_seconds"]:
            errors.append(f"title {t['n']}: on screen {t['end'] - t['start']:.1f}s, more than {style['max_seconds']}s")
    return out, errors


def stretch(titles, style, duration):
    """Stretch titles shorter than min_seconds. Returns errors for any that can't be."""
    errors = []
    for k, t in enumerate(titles):
        limit = titles[k + 1]["start"] - GAP if k + 1 < len(titles) else duration
        want = t["start"] + style["min_seconds"]
        if t["end"] < want:
            t["end"] = min(want, limit)
        if t["end"] - t["start"] < style["min_seconds"] - 0.01:
            errors.append(f"title {t['n']} (words {t['from_word']}-{t['to_word']}) can't stay "
                          f"{style['min_seconds']}s: the next title starts too soon")
    return errors


def main():
    utf8_console()
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd not in ("show", "build"):
        print("ERROR run with show or build")
        sys.exit(1)
    try:
        style = load_style()
    except (OSError, ValueError) as e:
        print(f"ERROR {e}")
        sys.exit(1)
    tr, sc, tx = load_inputs()
    if cmd == "show":
        show(tr, sc, tx, style)
        return
    if Path(OUT_FILE).exists() and "--force" not in sys.argv[2:]:
        print(f"ALREADY_DONE {OUT_FILE} already exists (add --force to rebuild it)")
        return
    try:
        plan = json.loads(sys.stdin.read())
    except json.JSONDecodeError as e:
        print(f"ERROR the plan is not valid JSON: {e}")
        sys.exit(1)
    words = {w["id"]: w for w in tr["words"]}
    titles, errors = check_plan(plan, words, style)
    duration = tr.get("metadata", {}).get("duration") or max(w["end"] for w in words.values())
    if not errors:
        errors = stretch(titles, style, duration)
    if errors:
        print(f"ERROR the plan has {len(errors)} problem(s); fix all of them and run again:")
        for m in errors:
            print(f"  - {m}")
        sys.exit(1)

    scenes = scene_of_word(tr, sc)
    out, turned_white = [], 0
    for k, t in enumerate(titles, 1):
        beat = beat_at(t["start"], tx)
        if t["colour"] == "beat":
            hexcode, note = title_colour(beat, style)
            turned_white += note != "warm"
        else:
            hexcode = style["default_colour"]
        out.append({"id": k, "scene": scenes.get(t["from_word"]), "beat": beat["id"],
                    "start": round(t["start"], 2), "end": round(t["end"], 2),
                    "from_word": t["from_word"], "to_word": t["to_word"],
                    "lines": t["lines"], "colour": t["colour"], "hex": hexcode})
    data = {"project": sc.get("project", Path.cwd().name), "language": style["language"],
            "total_titles": len(out), "titles": out}
    Path(OUT_FILE).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    two = sum(len(t["lines"]) == 2 for t in out)
    beat_n = sum(t["colour"] == "beat" for t in out)
    print(f"DONE {OUT_FILE}: {len(out)} titles for {len(scene_list(sc))} scenes ({len(out) - two} one-line, "
          f"{two} two-line), {len(out) - beat_n} white, {beat_n} beat colour"
          + (f" ({turned_white} stayed white: cool beat colour)" if turned_white else ""))


if __name__ == "__main__":
    main()
