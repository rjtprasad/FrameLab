"""
Fixes the word times from create_transcript.py, checks them and saves transcript.json.
Run it from the video's folder:  python <SKILL_DIR>/scripts/transcript/check_transcript.py

Inputs: word_times.json, the script (the one .txt file) and the voice-over (for the timeline report).

  Fixes, in this order. Pauses are measured from the sound, so they never move, only words do:
    1. In a pause   the voice is silent there, so the word is cut back to the side of the pause
                    where its last letter is heard
    2. Too long     more than SEC_PER_AKSHAR_MAX per akshara: the end is cut back
    3. Too short    less than SEC_PER_AKSHAR_MIN per akshara: it grows up to the next word or pause

  Final check. FAILED (transcript.json is not written) if:
    a word is missing, start >= end, two words overlap, a word is outside the audio or inside a pause
  Only a warning in the report if:
    the first / last word is far from where the voice starts / ends, or the voice speaks where no word is

Output (first word):
  DONE    transcript.json and timeline_report.html saved (fixes and warnings are in the report and printed)
  FAILED  the message says what is wrong
"""
import json
from pathlib import Path

from build_report import build_report
from transcript_utils import (TIMELINE_FILE, TRANSCRIPT_FILE, WORD_TIMES_FILE, aksharas, find_scripts,
                              find_voiceovers, read_script, stop, utf8_console)

# ---- Settings ----
SEC_PER_AKSHAR_MAX = 0.25     # a word longer than this per akshara is too long   (देखो = 2 aksharas -> 0.50 s)
SEC_PER_AKSHAR_MIN = 0.035    # a word shorter than this per akshara is too short (देखो -> 0.07 s)
SEC_PER_AKSHAR = 0.09         # normal speed: a too short word grows to this      (देखो -> 0.18 s)
EDGE_TOLERANCE = 0.3          # first / last word further than this from the voice's start / end: warning
EMPTY_VOICE = 0.6             # the voice speaks this long (seconds) with no word on it: warning
KEEP_WORD_TIMES = True        # False: delete word_times.json when the transcript is done
# ------------------
TOL = 0.011                   # rounding


def fix_pauses(words, pauses, last_letters):
    """A word is on the side of the pause where its last letter is heard: if that was before the pause,
    the whole word was already spoken. (Its end can't tell: wav2vec2 often stretches it over the pause.)"""
    for i, w in enumerate(words):
        for p in pauses:
            a, b = p["start"], p["end"]
            if w["end"] <= a or w["start"] >= b:
                continue
            spoken_before = last_letters[i] < (a + b) / 2
            if spoken_before and w["start"] < a:
                w["end"] = a
            elif not spoken_before and w["end"] > b:
                w["start"] = b
            else:                                                  # all of it is inside: use the free time next to it
                left = a - (words[i - 1]["end"] if i else 0)
                right = (words[i + 1]["start"] if i + 1 < len(words) else b) - b
                need = aksharas(w["word"]) * SEC_PER_AKSHAR
                if left > 0 and (spoken_before or right <= 0):
                    w["start"], w["end"] = a - min(need, left), a
                elif right > 0:
                    w["start"], w["end"] = b, b + min(need, right)  # no room at all: the final check stops it
        w["start"], w["end"] = round(w["start"], 2), round(w["end"], 2)


def fix_long(words):
    for w in words:
        longest = aksharas(w["word"]) * SEC_PER_AKSHAR_MAX
        if w["end"] - w["start"] > longest + TOL:
            w["end"] = round(w["start"] + longest, 2)


def fix_short(words, pauses, duration):
    for i, w in enumerate(words):
        n = aksharas(w["word"])
        if w["end"] - w["start"] >= n * SEC_PER_AKSHAR_MIN - 0.001:
            continue
        need = n * SEC_PER_AKSHAR
        limit = min([words[i + 1]["start"] if i + 1 < len(words) else duration]
                    + [p["start"] for p in pauses if p["start"] >= w["end"] - TOL])
        w["end"] = round(max(w["end"], min(w["start"] + need, limit)), 2)
        if w["end"] - w["start"] < n * SEC_PER_AKSHAR_MIN - 0.001:   # still too short: use free time before it
            limit = max([words[i - 1]["end"] if i else 0.0]
                        + [p["end"] for p in pauses if p["end"] <= w["start"] + TOL])
            w["start"] = round(min(w["start"], max(w["end"] - need, limit)), 2)


def problems(words, script, pauses, duration):
    """Everything that must never reach the next steps."""
    out = []
    if [w["word"] for w in words] != script:
        out.append(f"the words are not the script's words ({len(words)} timed, {len(script)} in the script): "
                   "run create_transcript.py --force again")
        return out
    for i, w in enumerate(words):
        name = f"word {i + 1} '{w['word']}' ({w['start']}-{w['end']})"
        if w["start"] >= w["end"]:
            out.append(f"{name}: start is not before end")
        if w["start"] < 0 or w["end"] > duration + TOL:
            out.append(f"{name}: outside the audio ({duration}s)")
        if i and w["start"] < words[i - 1]["end"] - TOL:
            out.append(f"{name}: overlaps '{words[i - 1]['word']}' before it")
        for p in pauses:
            if min(w["end"], p["end"]) - max(w["start"], p["start"]) > TOL:
                out.append(f"{name}: inside the pause {p['start']}-{p['end']}")
    return out


def warnings(words, pauses, duration):
    """Does the whole timeline match the voice?"""
    out = []
    voice_start = pauses[0]["end"] if pauses and pauses[0]["start"] < 0.05 else 0.0
    voice_end = pauses[-1]["start"] if pauses and pauses[-1]["end"] > duration - 0.1 else duration
    if abs(words[0]["start"] - voice_start) > EDGE_TOLERANCE:
        out.append(f"the voice starts at {voice_start:.2f}s, the first word at {words[0]['start']:.2f}s")
    if abs(words[-1]["end"] - voice_end) > EDGE_TOLERANCE:
        out.append(f"the voice ends at {voice_end:.2f}s, the last word at {words[-1]['end']:.2f}s")
    for a, b in zip(words, words[1:]):
        s = a["end"]
        for p in [p for p in pauses if a["end"] - TOL <= p["start"] < b["start"]] + [{"start": b["start"], "end": 0}]:
            if p["start"] - s > EMPTY_VOICE:
                out.append(f"{s:.2f}-{p['start']:.2f}s: the voice speaks, but no word is there "
                           f"(between '{a['word']}' and '{b['word']}')")
            s = p["end"]
    return out


def main():
    utf8_console()
    scripts, audio = find_scripts(), find_voiceovers()
    if len(scripts) != 1 or len(audio) != 1:
        stop(1, "FAILED: the folder must hold exactly one .txt script and one voice-over")
    if not Path(WORD_TIMES_FILE).exists():
        stop(1, f"FAILED: {WORD_TIMES_FILE} is missing. Run create_transcript.py first.")
    script_text, script = read_script(scripts[0])
    data = json.loads(Path(WORD_TIMES_FILE).read_text(encoding="utf-8"))
    duration, pauses, found = data["duration"], data["pauses"], data["words"]
    if any("last_letter" not in w for w in found):
        stop(1, f"FAILED: {WORD_TIMES_FILE} was made by an older version. Run create_transcript.py --force again.")
    untimed = [w["word"] for w in found if None in (w["start"], w["end"], w["last_letter"])]
    if untimed:
        stop(1, "FAILED: no time found for:", ", ".join(untimed[:10]))

    words = [{"id": i, "word": w["word"], "start": w["start"], "end": w["end"]} for i, w in enumerate(found, 1)]
    reasons = {}                                                   # word id -> why it was changed
    for why, fix in (("in a pause", lambda: fix_pauses(words, pauses, [w["last_letter"] for w in found])), ("too long", lambda: fix_long(words)),
                     ("too short", lambda: fix_short(words, pauses, duration))):
        before = [(w["start"], w["end"]) for w in words]
        fix()
        for w, old in zip(words, before):
            if max(abs(w["start"] - old[0]), abs(w["end"] - old[1])) > TOL:
                reasons.setdefault(w["id"], []).append(why)

    bad = problems(words, script, pauses, duration)
    if bad:
        stop(1, f"FAILED: {len(bad)} problem(s):\n  " + "\n  ".join(bad[:10]))
    warns = warnings(words, pauses, duration)

    transcript = {"metadata": {"project": Path.cwd().name,          # the video folder's name
                               "duration": duration,                # audio length, seconds
                               "start": words[0]["start"],          # first word starts
                               "end": words[-1]["end"]},            # last word ends
                  "script_text": script_text, "pauses": pauses, "words": words}
    Path(TRANSCRIPT_FILE).write_text(json.dumps(transcript, ensure_ascii=False, indent=2), encoding="utf-8")

    fixes = {i: {"start": found[i - 1]["start"], "end": found[i - 1]["end"], "why": ", ".join(why)}
             for i, why in reasons.items()}
    Path(TIMELINE_FILE).write_text(build_report(transcript, fixes, warns, audio[0]), encoding="utf-8")
    if not KEEP_WORD_TIMES:
        Path(WORD_TIMES_FILE).unlink()

    print(f"DONE: {len(words)} words, {len(pauses)} pauses, {len(fixes)} times fixed, {len(warns)} warnings")
    for w in warns:
        print("WARNING:", w)
    print("Saved:", TRANSCRIPT_FILE, "and", TIMELINE_FILE)


if __name__ == "__main__":
    main()
