"""
Step 2, part 1: shows the AI what it needs to plan the scenes.
Run it from the video's folder:  python <SKILL_DIR>/scripts/scenes/show_words.py

Prints the script, the beat types and every word with its number, start time and pauses.
Saves nothing. All the work is in scene_utils.py.

Output: the list, or first word NO_TRANSCRIPT / ERROR.
"""
import sys

from scene_utils import TRANSCRIPT_FILE, load_beat_types, load_transcript, show_words, utf8_console

utf8_console()
try:
    tr = load_transcript()
except ValueError as e:
    print(f"ERROR {e}; redo Step 1")
    sys.exit(1)
if tr is None:
    print(f"NO_TRANSCRIPT {TRANSCRIPT_FILE} not found in this folder")
    sys.exit(1)

show_words(tr, load_beat_types())
