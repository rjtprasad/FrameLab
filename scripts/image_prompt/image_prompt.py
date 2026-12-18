"""
Step 5: writes the image prompts and the scene map. Run it from the video's folder:

    python <SKILL_DIR>/scripts/image_prompt/image_prompt.py show
    python <SKILL_DIR>/scripts/image_prompt/image_prompt.py build [--force] <<'PLAN'
    {"characters": {"hasina": {"look": "elderly woman in her late 70s, cream floral sari ...",
                               "avoid": "bindi, sindoor, hijab"}},
     "images": [{"name": "bg_ict_gate", "subject": "entrance of an old red-brick court ...",
                 "avoid": "modern glass building"},
                {"name": "prop_hasina_portrait", "character": "hasina",
                 "subject": "chest-up portrait, serious tired face"}],
     "scenes": [{"scene": 1, "background": null, "props": ["prop_hasina_portrait"]},
                {"scene": 2, "background": "bg_ict_gate", "props": []}]}
    PLAN
    python <SKILL_DIR>/scripts/image_prompt/image_prompt.py restyle

show     prints the story, every scene, the visual report's text and the style the prompts start with.
build    checks the plan, joins every prompt (style + subject + look + avoid) and saves
         image_prompts/image_prompts.json and image_prompts/prompts.txt.
restyle  rebuilds every prompt in image_prompts.json from config/image_style.json (after the
         style, aspect ratio or resolution, or a character's look, was changed). No AI needed.

Each image has a name from the AI (its file name later: <name>.png) and an id from the script:
a number 1, 2, 3 ... in the order the images first appear in the video (restyle keeps them).
An image's type comes from its name: bg_... is a background, prop_... is a prop.
prompts.txt has one line per image, for the user's extension: id | name | aspect_ratio | resolution | prompt

Output (first word):
  DONE          saved
  ALREADY_DONE  image_prompts.json exists; add --force to rebuild it
  NO_SCENES     scenes.json is missing: run Step 2
  NO_REPORT     no .docx or .md report in visual_research/report/
  ERROR         something has problems; every one is listed

Python 3, standard library only.
"""
import json
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

# ---- Settings ----
SCENES_FILE = "scenes.json"                       # input, in the video's folder (from Step 2)
REPORT_DIR = "visual_research/report"             # input: the visual report (any name), from the user
REPORT_EXTENSIONS = (".docx", ".md")              # report types read
OUT_DIR = "image_prompts"                         # output folder, in the video's folder
JSON_FILE = f"{OUT_DIR}/image_prompts.json"
TXT_FILE = f"{OUT_DIR}/prompts.txt"
STYLE_FILE = Path(__file__).resolve().parents[2] / "config" / "image_style.json"
TYPES = {"bg_": "background", "prop_": "prop"}    # name prefix -> image type (and its key in STYLE_FILE)
NAME_PATTERN = r"^(bg|prop)_[a-z0-9_]+$"
CHARACTER_PATTERN = r"^[a-z0-9_]+$"
# ------------------

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def utf8_console():
    """Print and read Hindi safely on Windows (no-op on Mac/Linux)."""
    for stream in (sys.stdout, sys.stdin):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def load_scenes():
    """scenes.json as a dict, or None if it is missing. ValueError if it has no beats."""
    path = Path(SCENES_FILE)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not data.get("beats"):
        raise ValueError(f"{SCENES_FILE} has no beats")
    return data


def scene_numbers(sc):
    return [s["scene"] for b in sc["beats"] for s in b.get("scenes", [])]


def load_style():
    """{type: {"aspect_ratio", "resolution", "style"}} from STYLE_FILE. ValueError if a setting is missing."""
    try:
        data = json.loads(STYLE_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ValueError(f"{STYLE_FILE.name} is not valid JSON: {e}")
    blocks = {t: data.get(t) if isinstance(data.get(t), dict) else {} for t in TYPES.values()}
    problems = [f"{t}.{k}" for t in TYPES.values() for k in ("aspect_ratio", "resolution", "style")
                if not (isinstance(blocks[t].get(k), str) and blocks[t][k].strip())]
    if problems:
        raise ValueError(f"{STYLE_FILE.name} is missing: {', '.join(problems)}")
    return blocks


def find_reports():
    """(reports, other_files): report paths with a readable extension, and anything else in REPORT_DIR."""
    folder = Path(REPORT_DIR)
    if not folder.is_dir():
        return [], []
    files = sorted(f for f in folder.iterdir() if f.is_file() and not f.name.startswith("~$"))
    return ([f for f in files if f.suffix.lower() in REPORT_EXTENSIONS],
            [f for f in files if f.suffix.lower() not in REPORT_EXTENSIONS])


def docx_text(path):
    """The text of a .docx: paragraphs as lines, table rows as 'cell | cell | cell'."""
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("word/document.xml"))

    def para(p):
        return "".join(t.text or "" for t in p.iter(f"{W}t")).strip()

    lines = []
    for el in root.find(f"{W}body"):
        if el.tag == f"{W}p":
            text = para(el)
            if text:
                lines.append(text)
        elif el.tag == f"{W}tbl":
            for row in el.iter(f"{W}tr"):
                cells = [" ".join(para(p) for p in tc.iter(f"{W}p") if para(p)) for tc in row.iter(f"{W}tc")]
                if any(cells):
                    lines.append(" | ".join(cells))
            lines.append("")
    return "\n".join(lines)


def report_text(path):
    return docx_text(path) if path.suffix.lower() == ".docx" else path.read_text(encoding="utf-8")


def show(sc, reports, style):
    print("━━ 1. Story ━━")
    print(f"Project: {sc.get('project', '')}")
    print(f"Genre: {sc.get('genre', '')}")
    print(f"Script:\n{sc.get('script_text', '')}\n")
    print("━━ 2. Scenes ━━")
    for b in sc["beats"]:
        print(f"\nBeat {b['id']} {b.get('beat', '')} ({b.get('type', '')}): {b.get('purpose', '')}")
        for s in b.get("scenes", []):
            print(f"  Scene {s['scene']} [{s['start']:.2f}-{s['end']:.2f}s, {s['length']:.2f}s] {s.get('idea', '')}")
            print(f"      {s.get('narration', '')}")
    print(f"\nTotal: {len(scene_numbers(sc))} scenes")
    for r in reports:
        print(f"\n━━ 3. Visual report: {r.name} ━━")
        print(report_text(r))
    print("\n━━ 4. Style (the script puts this at the start of every prompt; don't repeat it) ━━")
    for t, block in style.items():
        if t in TYPES.values():
            print(f"{t} ({block['aspect_ratio']}, {block['resolution']}): {block['style']}")


def text_ok(value, allow_empty=False):
    return isinstance(value, str) and (allow_empty or value.strip()) and "|" not in value


def check_plan(plan, sc):
    """Every problem in the plan, as a list of messages."""
    if not isinstance(plan, dict):
        return ["the plan must be a JSON object with characters, images and scenes"]
    errors = []

    chars = plan.get("characters", {})
    if not isinstance(chars, dict):
        errors.append('"characters" must be an object: {"name": {"look": ..., "avoid": ...}}')
        chars = {}
    for name, c in chars.items():
        if not re.match(CHARACTER_PATTERN, name):
            errors.append(f'character "{name}": use only a-z, 0-9 and _')
        if not isinstance(c, dict) or not text_ok(c.get("look")):
            errors.append(f'character "{name}": "look" must be a non-empty text without "|"')
        elif not text_ok(c.get("avoid", ""), allow_empty=True):
            errors.append(f'character "{name}": "avoid" must be a text without "|"')

    images = plan.get("images")
    ids = {}
    if not isinstance(images, list) or not images:
        errors.append('"images" must be a list of one or more images')
        images = []
    for n, im in enumerate(images, 1):
        if not isinstance(im, dict):
            errors.append(f"image {n} must be an object")
            continue
        iid = im.get("name")
        where = f'image "{iid}"' if isinstance(iid, str) else f"image {n}"
        if not isinstance(iid, str) or not re.match(NAME_PATTERN, iid):
            errors.append(f"{where}: name must start with bg_ or prop_ and use only a-z, 0-9 and _")
        elif iid in ids:
            errors.append(f'{where}: name used twice')
        else:
            ids[iid] = im
        if not text_ok(im.get("subject")):
            errors.append(f'{where}: "subject" must be a non-empty text without "|"')
        if not text_ok(im.get("avoid", ""), allow_empty=True):
            errors.append(f'{where}: "avoid" must be a text without "|"')
        ch = im.get("character")
        if ch is not None:
            if ch not in chars:
                errors.append(f'{where}: character "{ch}" is not in "characters"')
            elif isinstance(iid, str) and iid.startswith("bg_"):
                errors.append(f'{where}: a background has no people; put "{ch}" in a prop')
    for name in chars:
        if not any(im.get("character") == name for im in images if isinstance(im, dict)):
            errors.append(f'character "{name}" is not used by any image')

    wanted = scene_numbers(sc)
    rows = plan.get("scenes")
    if not isinstance(rows, list):
        errors.append('"scenes" must be a list with one entry per scene')
        rows = []
    seen, used = [], set()
    for row in rows:
        if not isinstance(row, dict) or "scene" not in row:
            errors.append(f"scene entry {row!r} must be an object with a scene number")
            continue
        n = row["scene"]
        if n not in wanted:
            errors.append(f"scene {n}: there is no such scene")
        elif n in seen:
            errors.append(f"scene {n}: listed twice")
        seen.append(n)
        bg, props = row.get("background"), row.get("props", [])
        if bg is not None:
            if not (isinstance(bg, str) and bg.startswith("bg_") and bg in ids):
                errors.append(f'scene {n}: background "{bg}" is not a bg_ image in "images"')
            used.add(bg)
        if not isinstance(props, list):
            errors.append(f'scene {n}: "props" must be a list')
            props = []
        for p in props:
            if not (isinstance(p, str) and p.startswith("prop_") and p in ids):
                errors.append(f'scene {n}: prop "{p}" is not a prop_ image in "images"')
            used.add(p)
        if len(set(map(str, props))) != len(props):
            errors.append(f"scene {n}: the same prop is listed twice")
        if bg is None and not props:
            errors.append(f"scene {n}: needs a background or at least one prop")
    missing = [n for n in wanted if n not in seen]
    if missing:
        errors.append(f"scenes missing from the map: {', '.join(map(str, missing))}")
    unused = [i for i in ids if i not in used]
    if unused:
        errors.append(f"images not used in any scene: {', '.join(unused)}")
    return errors


def sentence(text):
    """One line, ending with a full stop."""
    text = " ".join(str(text).split()).rstrip(" .")
    return text + "." if text else ""


def join_prompt(image, characters, style):
    """style + Subject + Look + Avoid, on one line."""
    parts = [sentence(style), f"Subject: {sentence(image['subject'])}"]
    char = characters.get(image.get("character")) if image.get("character") else None
    if char:
        parts.append(f"Look: {sentence(char['look'])}")
    avoid = [a for a in (image.get("avoid", ""), char.get("avoid", "") if char else "") if a and a.strip()]
    if avoid:
        parts.append(f"Avoid: {sentence('; '.join(a.strip().rstrip('.') for a in avoid))}")
    return " ".join(parts)


def image_type(name):
    return next(t for prefix, t in TYPES.items() if name.startswith(prefix))


def first_use_order(scenes):
    """Image names in the order they first appear: scene by scene, background before props."""
    order = []
    for s in scenes:
        for name in [s.get("background")] + list(s.get("props", [])):
            if name and name not in order:
                order.append(name)
    return order


def make_images(images, characters, style, scenes):
    """The saved images, numbered 1, 2, 3 ... (id) in the order they first appear in the scenes."""
    order = first_use_order(scenes)
    out = []
    for im in sorted(images, key=lambda im: order.index(im["name"])):
        t = image_type(im["name"])
        out.append({"id": len(out) + 1, "name": im["name"], "type": t,
                    "aspect_ratio": style[t]["aspect_ratio"], "resolution": style[t]["resolution"],
                    "character": im.get("character"), "subject": " ".join(im["subject"].split()),
                    "avoid": " ".join(im.get("avoid", "").split()),
                    "prompt": join_prompt(im, characters, style[t]["style"])})
    return out


def save(data):
    Path(OUT_DIR).mkdir(exist_ok=True)
    Path(JSON_FILE).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [f"{im['id']} | {im['name']} | {im['aspect_ratio']} | {im['resolution']} | {im['prompt']}"
             for im in data["images"]]
    Path(TXT_FILE).write_text("\n".join(lines) + "\n", encoding="utf-8")


def summary(data):
    imgs = data["images"]
    bgs = sum(im["type"] == "background" for im in imgs)
    no_bg = sum(s["background"] is None for s in data["scenes"])
    return (f"{len(imgs)} images ({bgs} backgrounds, {len(imgs) - bgs} props), "
            f"{len(data['characters'])} characters, {len(data['scenes'])} scenes ({no_bg} without a background)")


def restyle(style):
    path = Path(JSON_FILE)
    if not path.exists():
        print(f"ERROR {JSON_FILE} not found: run build first")
        sys.exit(1)
    data = json.loads(path.read_text(encoding="utf-8"))
    for im in data["images"]:                      # files made before images had a number: the old id was the name
        if "name" not in im:
            im["name"] = im["id"]
    data["images"] = make_images(data["images"], data.get("characters", {}), style, data["scenes"])
    save(data)
    print(f"DONE restyled {JSON_FILE} and {TXT_FILE}: {summary(data)}")


def main():
    utf8_console()
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd not in ("show", "build", "restyle"):
        print("ERROR run with show, build or restyle")
        sys.exit(1)
    try:
        style = load_style()
    except (OSError, ValueError) as e:
        print(f"ERROR {e}")
        sys.exit(1)
    if cmd == "restyle":
        restyle(style)
        return

    try:
        sc = load_scenes()
    except (ValueError, json.JSONDecodeError) as e:
        print(f"ERROR {e}; redo Step 2")
        sys.exit(1)
    if sc is None:
        print(f"NO_SCENES {SCENES_FILE} not found in this folder")
        sys.exit(1)

    if cmd == "build" and Path(JSON_FILE).exists() and "--force" not in sys.argv[2:]:
        print(f"ALREADY_DONE {JSON_FILE} already exists (add --force to rebuild it)")
        return

    if cmd == "show":
        reports, others = find_reports()
        if not reports:
            found = f" (found only: {', '.join(f.name for f in others)})" if others else ""
            print(f"NO_REPORT no .docx or .md report in {REPORT_DIR}/{found}")
            sys.exit(1)
        try:
            show(sc, reports, style)
        except Exception as e:                             # any report that cannot be read
            print(f"ERROR could not read the report: {e}")
            sys.exit(1)
        return

    try:
        plan = json.loads(sys.stdin.read())
    except json.JSONDecodeError as e:
        print(f"ERROR the plan is not valid JSON: {e}")
        sys.exit(1)
    errors = check_plan(plan, sc)
    if errors:
        print(f"ERROR the plan has {len(errors)} problem(s); fix all of them and run again:")
        for m in errors:
            print(f"  - {m}")
        sys.exit(1)
    characters = {k: {"look": " ".join(v["look"].split()), "avoid": " ".join(v.get("avoid", "").split())}
                  for k, v in plan.get("characters", {}).items()}
    order = {n: i for i, n in enumerate(scene_numbers(sc))}
    scenes = [{"scene": r["scene"], "background": r.get("background"), "props": r.get("props", [])}
              for r in sorted(plan["scenes"], key=lambda r: order[r["scene"]])]
    data = {"project": sc.get("project", Path.cwd().name),
            "report": ", ".join(r.name for r in find_reports()[0]),
            "characters": characters,
            "images": make_images(plan["images"], characters, style, scenes),
            "scenes": scenes}
    save(data)
    print(f"DONE {JSON_FILE} and {TXT_FILE}: {summary(data)}")


if __name__ == "__main__":
    main()
