"""
Step 3, part 1: shows the AI what it needs to choose the category and the beat colours.
Run it from the video's folder:  python <SKILL_DIR>/scripts/texture/show_texture.py

Prints the genre, the categories with their palettes, and every beat with its narration.
Saves nothing. All the work is in texture_utils.py.

Output: the list, or first word NO_SCENES / ERROR.
"""
import sys

from texture_utils import SCENES_FILE, load_categories, load_scenes, show_texture, utf8_console

utf8_console()
try:
    sc = load_scenes()
except ValueError as e:
    print(f"ERROR {e}; redo Step 2")
    sys.exit(1)
if sc is None:
    print(f"NO_SCENES {SCENES_FILE} not found in this folder")
    sys.exit(1)

show_texture(sc, load_categories())
