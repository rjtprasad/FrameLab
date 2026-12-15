"""
Step 2, part 2: turns the AI's plan into scenes.json.
Run it from the video's folder, with the plan as JSON on stdin:

    python <SKILL_DIR>/scripts/scenes/build_scenes.py [--force] <<'PLAN'
    {"genre": "sleep science",
     "beats": [
      {"beat": "hook_falling_jolt", "type": "hook",
       "purpose": "One line on what this beat does for the viewer.",
       "scenes": [{"end": 7, "idea": "person nodding: this happened to me"},
                  {"end": 13, "idea": "person dozing off in bed"}]}
    ]}
    PLAN

"end" is the number of the scene's last word (from show_words.py). The text, times
and numbers are filled in from transcript.json. All the work is in scene_utils.py.

Output (first word):
  DONE           scenes.json saved
  ALREADY_DONE   scenes.json exists; add --force to rebuild it
  NO_TRANSCRIPT  transcript.json is missing: run Step 1
  ERROR          the plan (or transcript) has problems; every one is listed
"""
import json
import sys
from pathlib import Path

from scene_utils import (SCENES_FILE, TRANSCRIPT_FILE, check_plan, load_beat_types, load_transcript,
                         make_scenes, save_scenes, utf8_console)

utf8_console()
try:
    tr = load_transcript()
except ValueError as e:
    print(f"ERROR {e}; redo Step 1")
    sys.exit(1)
if tr is None:
    print(f"NO_TRANSCRIPT {TRANSCRIPT_FILE} not found in this folder")
    sys.exit(1)
if Path(SCENES_FILE).exists() and "--force" not in sys.argv[1:]:
    print(f"ALREADY_DONE {SCENES_FILE} already exists (add --force to rebuild it)")
    sys.exit(0)

try:
    plan = json.loads(sys.stdin.read())
except json.JSONDecodeError as e:
    print(f"ERROR the plan is not valid JSON: {e}")
    sys.exit(1)

errors = check_plan(plan, tr, load_beat_types())
if errors:
    print(f"ERROR the plan has {len(errors)} problem(s); fix all of them and run again:")
    for m in errors:
        print(f"  - {m}")
    sys.exit(1)

data = make_scenes(plan, tr)
save_scenes(data)
print(f"DONE {SCENES_FILE}: {data['total_beats']} beats, {data['total_scenes']} scenes, {data['duration']}s")
