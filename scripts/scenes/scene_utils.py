"""
Shared functions for the scenes step (Step 2). This file is never run on its own:
show_words.py and build_scenes.py import these functions and call them in order.

  load_transcript()   reads transcript.json (from Step 1) and checks it
  load_beat_types()   reads references/scenes/beat_types.json
  show_words()        prints the script, the beat types and the numbered words for the AI
  check_plan()        finds every mistake in the AI's plan
  make_scenes()       turns the plan into scenes.json data: text, times, lengths, numbers
  save_scenes()       writes scenes.json

Python 3, standard library only.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

# ---- Settings ----
TRANSCRIPT_FILE = "transcript.json"   # input, in the video's folder (from Step 1)
SCENES_FILE = "scenes.json"           # output, in the video's folder
BEAT_TYPES_FILE = Path(__file__).resolve().parents[2] / "references" / "scenes" / "beat_types.json"
PAUSE_MIN = 0.3                       # a silence at least this long between two words is shown as ⏸
# ------------------

PUNCT = "।॥.,?!:;\"'“”‘’()[]-–—…"                     # same as scripts/transcript/transcript_utils.py
BEAT_NAME = re.compile(r"^[a-z][a-z0-9_]*$")         # snake_case


def utf8_console():
    """Print and read Hindi safely on Windows (no-op on Mac/Linux)."""
    for stream in (sys.stdout, sys.stdin):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def is_word(token):
    """True if the token has letters or digits, False if it is only punctuation (e.g. '—').
    Same rule transcript_utils.py uses to pick the script's words."""
    t = re.sub("[़ँं‌‍]", "", unicodedata.normalize("NFD", token))
    return any(unicodedata.category(c)[0] in "LMN" for c in t)


def word_texts(tr):
    """Each word as written in the script, with its punctuation ('ना,' not 'ना'),
    one per entry in tr['words']. A punctuation-only token joins the word before it."""
    texts, lead = [], ""
    for token in tr["script_text"].split():
        if is_word(token):
            texts.append(lead + token)
            lead = ""
        elif texts:
            texts[-1] += " " + token
        else:
            lead += token + " "
    return texts


def load_transcript():
    """transcript.json as a dict, with 'texts' added (see word_texts).
    None if the file is missing. ValueError if it doesn't fit together."""
    path = Path(TRANSCRIPT_FILE)
    if not path.exists():
        return None
    tr = json.loads(path.read_text(encoding="utf-8"))
    for k in ("metadata", "script_text", "words"):
        if k not in tr:
            raise ValueError(f"{TRANSCRIPT_FILE} has no '{k}' (made by an older version)")
    texts = word_texts(tr)
    if len(texts) != len(tr["words"]):
        raise ValueError(f"{TRANSCRIPT_FILE} has {len(tr['words'])} words but its script_text has {len(texts)}")
    for i, (text, w) in enumerate(zip(texts, tr["words"]), 1):
        if text.split()[0].strip(PUNCT) != w["word"]:
            raise ValueError(f"{TRANSCRIPT_FILE} word #{i} is '{w['word']}' but script_text has '{text}'")
    tr["texts"] = texts
    return tr


def load_beat_types():
    """{type: description}. Keys starting with '_' are notes, not types."""
    data = json.loads(BEAT_TYPES_FILE.read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def show_words(tr, types):
    """Print what the AI reads before planning: the script, the beat types, the numbered words."""
    words, texts = tr["words"], tr["texts"]
    print("━━ 1. Script ━━")
    print(tr["script_text"])
    print()
    print("━━ 2. Beat types (give every beat the nearest one) ━━")
    for name, desc in types.items():
        print(f"{name:<11} {desc}")
    print()
    print(f"━━ 3. Numbered words ({len(words)} words, audio {tr['metadata']['duration']}s) ━━")
    print("  #  start  word          (⏸ = silence before the next word)")
    for i, (w, text) in enumerate(zip(words, texts), 1):
        print(f"{i:>3}  {w['start']:6.2f}  {text}")
        if i < len(words):
            gap = words[i]["start"] - w["end"]
            if gap >= PAUSE_MIN:
                print(f"           ⏸ {gap:.2f}s")
    print(f"     {float(tr['metadata']['duration']):6.2f}  (end of audio)")
    print()
    print("A scene runs from its first word's start to the next scene's first word's start "
          "(the first scene starts at 0, the last ends at the end of audio).")


def check_plan(plan, tr, types):
    """Every mistake in the plan, as a list of messages (empty = the plan is fine)."""
    n = len(tr["words"])
    if not isinstance(plan, dict) or not isinstance(plan.get("beats"), list) or not plan["beats"]:
        return ['the plan must be {"genre": "...", "beats": [...]} with at least one beat']
    errors, ends = [], []
    if not isinstance(plan.get("genre"), str) or not plan["genre"].strip():
        errors.append("'genre' is missing: one short line for the kind of story, e.g. \"true crime\"")
    for bi, b in enumerate(plan["beats"], 1):
        where = f"beat {bi}"
        if not isinstance(b, dict):
            errors.append(f"{where} is not an object")
            continue
        name = b.get("beat")
        if not isinstance(name, str) or not BEAT_NAME.match(name):
            errors.append(f"{where}: 'beat' must be a snake_case name like hook_falling_jolt, got {name!r}")
        if b.get("type") not in types:
            errors.append(f"{where}: 'type' is {b.get('type')!r}; pick the nearest of: {', '.join(types)}")
        if not isinstance(b.get("purpose"), str) or not b["purpose"].strip():
            errors.append(f"{where}: 'purpose' is missing")
        scenes = b.get("scenes")
        if not isinstance(scenes, list) or not scenes:
            errors.append(f"{where}: 'scenes' must be a list with at least one scene")
            continue
        for si, s in enumerate(scenes, 1):
            w = f"{where} scene {si}"
            if not isinstance(s, dict):
                errors.append(f"{w} is not an object")
                continue
            end = s.get("end")
            if not isinstance(end, int) or isinstance(end, bool):
                errors.append(f"{w}: 'end' must be a word number, got {end!r}")
            else:
                ends.append((w, end))
            if not isinstance(s.get("idea"), str) or not s["idea"].strip():
                errors.append(f"{w}: 'idea' is missing")
    prev = 0
    for w, end in ends:
        if end <= prev:
            errors.append(f"{w}: ends at word #{end}, but the scene before ends at #{prev}; numbers must go up")
        elif end > n:
            errors.append(f"{w}: ends at word #{end}, but there are only {n} words")
        prev = max(prev, end)
    if ends and ends[-1][1] != n and not errors:
        errors.append(f"the last scene ends at word #{ends[-1][1]}; it must end at #{n} (the last word)")
    return errors


def make_scenes(plan, tr):
    """scenes.json data from a checked plan. Every time comes from the transcript."""
    words, texts = tr["words"], tr["texts"]
    duration = round(float(tr["metadata"]["duration"]), 2)

    flat, first = [], 0                                   # (beat, scene, first word index, end index)
    for b in plan["beats"]:
        for s in b["scenes"]:
            flat.append((b, s, first, s["end"]))
            first = s["end"]

    beats = []
    for i, (b, s, a, z) in enumerate(flat):
        start = 0.0 if i == 0 else round(float(words[a]["start"]), 2)
        end = duration if i == len(flat) - 1 else round(float(words[flat[i + 1][2]]["start"]), 2)
        scene = {"scene": i + 1, "start": start, "end": end, "length": round(end - start, 2),
                 "idea": s["idea"].strip(), "narration": " ".join(texts[a:z]),
                 "words": [{"word": w["word"], "start": w["start"], "end": w["end"]} for w in words[a:z]]}
        if not beats or beats[-1]["_plan"] is not b:
            beats.append({"_plan": b, "id": len(beats) + 1, "beat": b["beat"], "type": b["type"],
                          "purpose": b["purpose"].strip(), "start": start, "end": end, "scenes": []})
        beats[-1]["scenes"].append(scene)
        beats[-1]["end"] = end
    for b in beats:
        del b["_plan"]

    return {"project": tr["metadata"]["project"], "genre": plan["genre"].strip(),
            "script_text": tr["script_text"], "duration": duration,
            "total_beats": len(beats), "total_scenes": len(flat), "beats": beats}


def save_scenes(data):
    Path(SCENES_FILE).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
