"""
Step 6: makes the captions (subtitles). Run it from the video's folder:

    python <SKILL_DIR>/scripts/captions/captions.py show
    python <SKILL_DIR>/scripts/captions/captions.py build [--force] <<'PLAN'
    {"words": {"1": "Indian", "2": "Army", "3": "ko", "7-8": "79", "9": "years"}}
    PLAN

show   prints the caption language and every scene's Hindi words, each with its number.
build  checks the AI's words, cuts them into pages, times every word and saves captions.json.

The AI only writes each word in the caption language (config/caption_style.json, "language"),
keyed by its word number. A key "a-b" joins words a to b into one caption word (a number said in
words: दो हज़ार छब्बीस -> 2026). The script does everything else:
  - times: from transcript.json; a word shorter than min_word_seconds borrows time from the words
    next to it, so its highlight can be seen
  - pages: the words shown together, up to max_lines lines of max_line_words words / max_line_chars
    letters; a new page always starts after a pause, the end of a sentence (। ? ! .) and the end of
    a scene, and a page never spans two scenes
  - a page stays on screen through a pause shorter than hold_pause_seconds, else it hides

Output (first word):
  DONE           captions.json saved
  ALREADY_DONE   captions.json exists; add --force to rebuild it
  NO_TRANSCRIPT  transcript.json is missing: run Step 1
  NO_SCENES      scenes.json is missing: run Step 2
  ERROR          something has problems; every one is listed

Python 3, standard library only.
"""
import json
import re
import sys
from pathlib import Path

# ---- Settings ----
TRANSCRIPT_FILE = "transcript.json"   # input, in the video's folder (from Step 1)
SCENES_FILE = "scenes.json"           # input (from Step 2)
OUT_FILE = "captions.json"            # output
STYLE_FILE = Path(__file__).resolve().parents[2] / "config" / "caption_style.json"
MAX_JOIN = 8                          # most words one "a-b" key may join
SENTENCE_END = "।?!.॥"                # a page always ends after these
SOFT_END = ",;:—–-…"                  # a page likes to end after these
COMMA_BONUS = 40                      # how much a page prefers to end after a SOFT_END mark
PAGE_BREAK_PENALTY = 80               # how much a page avoids a bad cut (see bad_cut)
LINE_BREAK_PENALTY = 8                # the same inside a page, in letters of line width
PAUSE_GAP = 0.25                      # a silence this long between two words counts as a pause
LANGUAGES = {"hinglish": "latin", "english": "latin", "hindi": "devanagari"}
# ------------------

DEVANAGARI = re.compile(r"[\u0900-\u097F]")
LATIN_OR_DIGIT = re.compile(r"[A-Za-z0-9]")
KEY = re.compile(r"^(\d+)(?:-(\d+))?$")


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
    need = ("language", "max_lines", "max_line_words", "max_line_chars",
            "hold_pause_seconds", "tail_seconds", "min_word_seconds")
    missing = [k for k in need if k not in data]
    if missing:
        raise ValueError(f"{STYLE_FILE.name} is missing: {', '.join(missing)}")
    if data["language"] not in LANGUAGES:
        raise ValueError(f'{STYLE_FILE.name}: language must be one of {", ".join(LANGUAGES)}')
    return data


def load_inputs():
    """(transcript, scenes), or prints NO_... and exits."""
    for name, code, step in ((TRANSCRIPT_FILE, "NO_TRANSCRIPT", 1), (SCENES_FILE, "NO_SCENES", 2)):
        if not Path(name).exists():
            print(f"{code} {name} not found in this folder: run Step {step}")
            sys.exit(1)
    try:
        tr = json.loads(Path(TRANSCRIPT_FILE).read_text(encoding="utf-8"))
        sc = json.loads(Path(SCENES_FILE).read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"ERROR could not read the input: {e}")
        sys.exit(1)
    if not tr.get("words") or not sc.get("beats"):
        print("ERROR transcript.json has no words or scenes.json has no beats")
        sys.exit(1)
    return tr, sc


def scene_list(sc):
    return [s for b in sc["beats"] for s in b.get("scenes", [])]


def word_info(tr, sc):
    """{word id: {"word", "start", "end", "scene", "mark"}}: mark = punctuation after it in the narration."""
    words = {w["id"]: dict(w) for w in tr["words"]}
    ids = sorted(words)
    n = 0
    for s in scene_list(sc):
        marks = []
        for tok in s.get("narration", "").split():
            if not any(ch.isalnum() for ch in tok) and marks:      # a lone "—" belongs to the word before
                marks[-1] += tok
                continue
            m = re.search(r"[^\w\u0900-\u097F]+$", tok)
            marks.append(m.group(0) if m else "")
        for k in range(len(s.get("words", []))):
            if n < len(ids):
                words[ids[n]]["scene"] = s["scene"]
                words[ids[n]]["mark"] = marks[k] if k < len(marks) else ""
            n += 1
    for w in words.values():
        w.setdefault("scene", None)
        w.setdefault("mark", "")
    return words


def show(tr, sc, style):
    lang = style["language"]
    print("━━ 1. Caption language ━━")
    print(f"language: {lang}")
    print({"hinglish": "Write every word in English letters as it is spoken (Hinglish).",
           "english": "Translate into simple English. Join words with a-b keys where a phrase must move as one.",
           "hindi": "Write every word in Devanagari, as in the script."}[lang])
    print("\n━━ 2. Words, scene by scene ━━")
    words = word_info(tr, sc)
    by_scene = {}
    for wid in sorted(words):
        by_scene.setdefault(words[wid]["scene"], []).append(wid)
    for s in scene_list(sc):
        print(f"\nScene {s['scene']} [{s['start']:.2f}-{s['end']:.2f}s] {s.get('narration', '')}")
        print("   " + "  ".join(f"{wid} {words[wid]['word']}" for wid in by_scene.get(s["scene"], [])))
    print(f"\nTotal: {len(words)} words, numbered 1 to {max(words)}. Every number must be used exactly once.")


def script_ok(text, lang):
    if LANGUAGES[lang] == "latin":
        return not DEVANAGARI.search(text) and bool(LATIN_OR_DIGIT.search(text))
    return bool(DEVANAGARI.search(text) or re.search(r"\d", text))


def check_plan(plan, words, lang):
    """(tokens, errors): tokens = [{"ids", "text"}] in order."""
    if not isinstance(plan, dict) or not isinstance(plan.get("words"), dict):
        return [], ['the plan must be {"words": {"1": "...", "2": "...", "7-8": "..."}}']
    errors, tokens, owner = [], [], {}
    for key, text in plan["words"].items():
        m = KEY.match(str(key).strip())
        if not m:
            errors.append(f'key "{key}": use a word number ("5") or a range ("7-9")')
            continue
        a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        ids = list(range(a, b + 1))
        if b < a:
            errors.append(f'key "{key}": the range goes backwards')
            continue
        if len(ids) > MAX_JOIN:
            errors.append(f'key "{key}": joins more than {MAX_JOIN} words')
        bad = [i for i in ids if i not in words]
        if bad:
            errors.append(f'key "{key}": there is no word {bad[0]}')
            continue
        if len({words[i]["scene"] for i in ids}) > 1:
            errors.append(f'key "{key}": joins words from two scenes')
        for i in ids:
            if i in owner:
                errors.append(f'word {i} is in both "{owner[i]}" and "{key}"')
            owner[i] = key
        if not isinstance(text, str) or not text.strip():
            errors.append(f'key "{key}": the text is empty')
            continue
        if not script_ok(text, lang):
            errors.append(f'key "{key}" ("{text}"): not in the {lang} script')
        tokens.append({"ids": ids, "text": " ".join(text.split())})
    missing = [i for i in sorted(words) if i not in owner]
    if missing:
        shown = ", ".join(map(str, missing[:15])) + (" ..." if len(missing) > 15 else "")
        errors.append(f"{len(missing)} word(s) missing: {shown}")
    tokens.sort(key=lambda t: t["ids"][0])
    return tokens, errors


def pause_between(a, b, pauses):
    """True if the voice is silent between time a and time b."""
    if b - a >= PAUSE_GAP:
        return True
    return any(p["start"] < b and p["end"] > a for p in pauses)


def bad_cut(a, b, style):
    """How bad it is to cut between caption words a and b: 0 = fine. Bad: b is a word that belongs to
    the one before it (no_line_start), a leads into the next (no_line_end), or a name is split."""
    ta, tb = a["text"], b["text"]
    bad = 0
    if tb.lower().strip("?!") in style.get("no_line_start", ()):
        bad += 1
    if ta.lower().strip("?!") in style.get("no_line_end", ()):
        bad += 1
    if ta[:1].isupper() and tb[:1].isupper() and not any(c in SENTENCE_END for c in a.get("mark", "")):
        bad += 1
    return bad


def split_lines(toks, style):
    """Best way to put toks on lines (list of lists), or None if they don't fit."""
    max_c, max_w, max_l = style["max_line_chars"], style["max_line_words"], style["max_lines"]

    def width(line):
        return len(" ".join(t["text"] for t in line))

    def fits(line):
        return len(line) <= max_w and (width(line) <= max_c or len(line) == 1)

    if fits(toks):
        return [toks]
    if max_l < 2:
        return None
    best = None
    for k in range(1, len(toks)):
        a, b = toks[:k], toks[k:]
        if fits(a) and fits(b):
            score = max(width(a), width(b)) + LINE_BREAK_PENALTY * bad_cut(a[-1], b[0], style)
            if best is None or score < best[0]:
                best = (score, [a, b])
    if best or max_l < 3:
        return best[1] if best else None
    for k in range(1, len(toks) - 1):                     # 3+ lines: rarely used
        rest = split_lines(toks[k:], {**style, "max_lines": max_l - 1})
        if rest and fits(toks[:k]):
            return [toks[:k]] + rest
    return None


def paginate(seg, style):
    """Cut one segment (no hard break inside) into pages: fewest pages, even lengths, cuts after commas."""
    n = len(seg)
    lens = [len(t["text"]) + 1 for t in seg]
    layout = {}

    def page(i, j):
        if (i, j) not in layout:
            layout[(i, j)] = split_lines(seg[i:j], style)
        return layout[(i, j)]

    def solve(ideal):
        best = [None] * (n + 1)
        best[0] = (0.0, None)
        for j in range(1, n + 1):
            for i in range(j - 1, -1, -1):
                if best[i] is None:
                    continue
                if page(i, j) is None:
                    if j - i > 1:
                        break
                    continue
                chars = sum(lens[i:j])
                cost = best[i][0] + 1000 + (0 if ideal is None else (chars - ideal) ** 2 * 0.3)
                if j < n and any(c in SOFT_END for c in seg[j - 1]["mark"]):
                    cost -= COMMA_BONUS
                if j < n:
                    cost += PAGE_BREAK_PENALTY * bad_cut(seg[j - 1], seg[j], style)
                if best[j] is None or cost < best[j][0]:
                    best[j] = (cost, i)
        cuts, j = [], n
        while j > 0:
            i = best[j][1]
            cuts.append((i, j))
            j = i
        return cuts[::-1]

    k = len(solve(None))
    return [page(i, j) for i, j in solve(sum(lens) / k)]


def time_page(lines, style):
    """Each token's highlight span (start, end), with short ones fixed. Returns the number of fixes."""
    toks = [t for line in lines for t in line]
    hold, need_min = style["hold_pause_seconds"], style["min_word_seconds"]
    for k, t in enumerate(toks):
        t["start"], t["end"] = t["t0"], t["t1"]
        if k + 1 < len(toks) and toks[k + 1]["t0"] - t["t1"] < hold:
            t["end"] = toks[k + 1]["t0"]                 # stay lit until the next word starts
    fixes = 0
    for k, t in enumerate(toks):
        short = need_min - (t["end"] - t["start"])
        if short <= 0.001:
            continue
        fixes += 1
        for side in (k + 1, k - 1):                      # borrow from the next word, then the one before
            if short <= 0.001 or not 0 <= side < len(toks):
                continue
            nb = toks[side]
            if side == k + 1 and abs(nb["start"] - t["end"]) > 0.001:
                continue
            if side == k - 1 and abs(nb["end"] - t["start"]) > 0.001:
                continue
            take = min(short, max(0.0, (nb["end"] - nb["start"]) - need_min))
            if side == k + 1:
                t["end"] += take
                nb["start"] += take
            else:
                t["start"] -= take
                nb["end"] -= take
            short -= take
        if short > 0.001 and k == len(toks) - 1:
            t["end"] += short                            # last word: run on into the silence after it
    return fixes


def build_pages(tokens, words, tr, style):
    for t in tokens:
        first, last = words[t["ids"][0]], words[t["ids"][-1]]
        t.update(t0=first["start"], t1=last["end"], scene=first["scene"], mark=last["mark"])
    pauses = tr.get("pauses", [])
    segments, cur = [], []
    for k, t in enumerate(tokens):
        cur.append(t)
        nxt = tokens[k + 1] if k + 1 < len(tokens) else None
        if (nxt is None or nxt["scene"] != t["scene"] or any(c in SENTENCE_END for c in t["mark"])
                or pause_between(t["t1"], nxt["t0"], pauses)):
            segments.append(cur)
            cur = []
    pages = [(seg[0]["scene"], lines) for seg in segments for lines in paginate(seg, style)]

    fixes = sum(time_page(lines, style) for _, lines in pages)
    out = []
    duration = tr.get("metadata", {}).get("duration") or max(w["end"] for w in words.values()) + 1
    for n, (scene, lines) in enumerate(pages):
        toks = [t for line in lines for t in line]
        nxt_start = pages[n + 1][1][0][0]["start"] if n + 1 < len(pages) else duration
        last_end = toks[-1]["end"]
        if nxt_start - last_end < style["hold_pause_seconds"]:
            end = nxt_start
        else:
            end = min(nxt_start, last_end + style["tail_seconds"])
        out.append({"page": n + 1, "scene": scene, "start": round(toks[0]["start"], 2), "end": round(end, 2),
                    "lines": [[{"text": t["text"], "start": round(t["start"], 2), "end": round(t["end"], 2),
                                "words": t["ids"]} for t in line] for line in lines]})
    return out, fixes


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
    tr, sc = load_inputs()
    if cmd == "show":
        show(tr, sc, style)
        return
    if Path(OUT_FILE).exists() and "--force" not in sys.argv[2:]:
        print(f"ALREADY_DONE {OUT_FILE} already exists (add --force to rebuild it)")
        return
    try:
        plan = json.loads(sys.stdin.read())
    except json.JSONDecodeError as e:
        print(f"ERROR the plan is not valid JSON: {e}")
        sys.exit(1)
    words = word_info(tr, sc)
    tokens, errors = check_plan(plan, words, style["language"])
    if errors:
        print(f"ERROR the plan has {len(errors)} problem(s); fix all of them and run again:")
        for m in errors:
            print(f"  - {m}")
        sys.exit(1)
    pages, fixes = build_pages(tokens, words, tr, style)
    data = {"project": sc.get("project", Path.cwd().name), "language": style["language"],
            "total_words": len(words), "total_caption_words": len(tokens), "total_pages": len(pages),
            "time_fixes": fixes, "pages": pages}
    Path(OUT_FILE).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    two = sum(len(p["lines"]) > 1 for p in pages)
    print(f"DONE {OUT_FILE}: {len(words)} words -> {len(tokens)} caption words, {len(pages)} pages "
          f"({len(pages) - two} one-line, {two} two-line), {fixes} short words given more time")


if __name__ == "__main__":
    main()
