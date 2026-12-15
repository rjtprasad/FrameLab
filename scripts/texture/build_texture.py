"""
Step 3, part 2: turns the AI's plan into textures.json.
Run it from the video's folder, with the plan as JSON on stdin:

    python <SKILL_DIR>/scripts/texture/build_texture.py [--force] <<'PLAN'
    {"category": "crime",
     "beats": [{"id": 1, "colour": "danger"},
               {"id": 2, "colour": "mystery"}]}
    PLAN

One entry per beat of scenes.json, in order. Times come from scenes.json; the hex colours,
texture and accent from references/texture/categories.json. It also writes texture_preview.html,
every beat's background as it will look (open it in a browser). All the work is in texture_utils.py.

Output (first word):
  DONE          textures.json and texture_preview.html saved
  ALREADY_DONE  textures.json exists; add --force to rebuild it
  NO_SCENES     scenes.json is missing: run Step 2
  ERROR         the plan (or scenes.json) has problems; every one is listed
"""
import json
import sys
from pathlib import Path

from texture_utils import (PREVIEW_FILE, SCENES_FILE, TEXTURES_FILE, check_plan, load_categories, load_scenes,
                           make_textures, save_preview, save_textures, utf8_console)

utf8_console()
try:
    sc = load_scenes()
except ValueError as e:
    print(f"ERROR {e}; redo Step 2")
    sys.exit(1)
if sc is None:
    print(f"NO_SCENES {SCENES_FILE} not found in this folder")
    sys.exit(1)
if Path(TEXTURES_FILE).exists() and "--force" not in sys.argv[1:]:
    print(f"ALREADY_DONE {TEXTURES_FILE} already exists (add --force to rebuild it)")
    sys.exit(0)

try:
    plan = json.loads(sys.stdin.read())
except json.JSONDecodeError as e:
    print(f"ERROR the plan is not valid JSON: {e}")
    sys.exit(1)

cats = load_categories()
errors = check_plan(plan, sc, cats)
if errors:
    print(f"ERROR the plan has {len(errors)} problem(s); fix all of them and run again:")
    for m in errors:
        print(f"  - {m}")
    sys.exit(1)

data = make_textures(plan, sc, cats)
save_textures(data)
save_preview(data, sc)
print(f"DONE {TEXTURES_FILE}: {data['category']} ({data['texture']}), {data['total_beats']} beats; "
      f"preview: {PREVIEW_FILE}")
