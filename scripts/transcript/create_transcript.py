"""
Voice-over + script -> when every word is spoken and when the voice is silent, for check_transcript.py.
Run it from the video's folder:
    python <SKILL_DIR>/scripts/transcript/create_transcript.py [--force]

  ffmpeg     finds the pauses (where the voice is silent)
  wav2vec2   gets the script's words and finds when each one is spoken (it never changes a word)

Output file: word_times.json: {voiceover, duration, pauses: [{start, end}], 
                                 words: [{word, start, end, last_letter, score}]}
Output (first word):
  DONE           word_times.json saved: run check_transcript.py
  ALREADY_DONE   transcript.json exists (add --force to redo it)
  NO_VOICEOVER   no audio file in the folder
  ERROR          something is missing; the message says what
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from transcript_utils import (TRANSCRIPT_FILE, WORD_TIMES_FILE, find_scripts, find_voiceovers, read_script,
                              stop, utf8_console)

# ---- Settings ----
SILENCE_DB = -35              # quieter than this counts as silence
PAUSE_MIN = 0.25              # a silence at least this long (seconds) is a pause
# ------------------


def find_pauses(audio):
    """The silent parts of the voice-over, from ffmpeg: [{start, end}, ...]."""
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(audio),
                          "-af", f"silencedetect=noise={SILENCE_DB}dB:d={PAUSE_MIN}", "-f", "null", "-"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    if out.returncode != 0:
        stop(1, "ERROR: ffmpeg could not read the voice-over:", out.stderr.strip().splitlines()[-1:])
    starts = [max(0.0, float(x)) for x in re.findall(r"silence_start: (-?[\d.]+)", out.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out.stderr)]
    return [{"start": round(s, 2), "end": round(e, 2)} for s, e in zip(starts, ends)]


def main():
    utf8_console()
    audio, scripts = find_voiceovers(), find_scripts()
    if not audio:
        stop(3, "NO_VOICEOVER: put the voice-over (mp3, wav, m4a, ...) in", Path.cwd())
    if len(audio) > 1:
        stop(1, "ERROR: several audio files, keep only the voice-over in this folder:", [f.name for f in audio])
    if Path(TRANSCRIPT_FILE).exists() and "--force" not in sys.argv[1:]:
        stop(0, "ALREADY_DONE:", Path.cwd() / TRANSCRIPT_FILE)
    if not scripts:
        stop(1, "ERROR: the script is missing. Put the Hindi script (a .txt file, any name) in this folder.")
    if len(scripts) > 1:
        stop(1, "ERROR: several script files, keep only one .txt script in this folder:", [f.name for f in scripts])
    if not shutil.which("ffmpeg"):
        stop(1, "ERROR: ffmpeg is not installed (see SETUP.md)")
    _, words = read_script(scripts[0])
    if not words:
        stop(1, f"ERROR: the script {scripts[0].name} has no words.")
    not_hindi = [w for w in words if re.search(r"[0-9०-९A-Za-z]", w)]
    if not_hindi:
        stop(1, "ERROR: the script has digits or English letters, write them in Hindi as they are spoken "
                "(14 -> चौदह, DNA -> डीएनए):", ", ".join(not_hindi[:20]))

    Path(WORD_TIMES_FILE).unlink(missing_ok=True)
    pauses = find_pauses(audio[0])
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # so the skill's utils/ folder can be imported
    from utils.wav2vec2_align import align_words                    # slow to load, so only when it's needed
    duration, timed = align_words(audio[0], words, pauses)
    data = {"voiceover": audio[0].name, "duration": round(duration, 2), "pauses": pauses, "words": timed}
    Path(WORD_TIMES_FILE).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"DONE: {len(timed)} words, {len(pauses)} pauses, {duration:.2f}s")
    print("Saved:", WORD_TIMES_FILE)


if __name__ == "__main__":
    main()
