"""
Step 4: writes the visual research prompt (the question the user pastes into a research AI,
now the Gemini app). Run it from the video's folder:

    python <SKILL_DIR>/scripts/visual_research/visual_research.py show
    python <SKILL_DIR>/scripts/visual_research/visual_research.py build [--force] <<'PLAN'
    {"story": "One or two sentences: what the video is about.",
     "when_where": "Dhaka, Bangladesh, November-December 2026",
     "sections": {"people": ["Sheikh Hasina (2025-2026)", "..."],
                  "places": ["International Crimes Tribunal, Dhaka", "..."]},
     "special_questions": ["What colour are Dhaka police trousers in December 2026?"]}
    PLAN

show   prints the story (script, genre, beats and scene ideas) and the sections the AI can pick.
build  fills the template (references/visual_research/visual_research_prompt_template.txt) with
       the plan and saves visual_research/prompt/visual_research_prompt.txt. Sections are written in the
       template's order; "(always)" sections are added to every prompt.

Output (first word):
  DONE          the prompt is saved
  ALREADY_DONE  the prompt exists; add --force to rebuild it
  NO_SCENES     scenes.json is missing: run Step 2
  ERROR         scenes.json or the plan has problems; every one is listed

Python 3, standard library only.
"""
import json
import re
import sys
from pathlib import Path

# ---- Settings ----
SCENES_FILE = "scenes.json"                       # input, in the video's folder (from Step 2)
OUT_DIR = "visual_research/prompt"                # output folder, in the video's folder (the report goes in visual_research/report/)
PROMPT_FILE = f"{OUT_DIR}/visual_research_prompt.txt"
TEMPLATE_FILE = (Path(__file__).resolve().parents[2] / "references" / "visual_research"
                 / "visual_research_prompt_template.txt")
SCRIPT_EXTENSION = ".txt"                         # the script: the one .txt file in the video's folder
# ------------------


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


def load_template():
    """(main_text, sections). sections: list of dicts with key, always, heading, for_each, in file order."""
    text = TEMPLATE_FILE.read_text(encoding="utf-8")
    main = text.split("#####")[0].rstrip() + "\n"
    sections = []
    for m in re.finditer(r"^=== SECTION: (\w+)( \(always\))? ===\n(.*?)(?=^=== SECTION:|\Z)", text, re.M | re.S):
        lines = m.group(3).strip().splitlines()
        sections.append({"key": m.group(1), "always": bool(m.group(2)),
                         "heading": lines[0].strip() if lines else m.group(1),
                         "for_each": "\n".join(lines[1:]).strip()})
    return main, sections


def script_name(sc):
    """The script file's name without .txt, or the project name if there isn't exactly one script."""
    scripts = [f for f in Path.cwd().iterdir() if f.is_file() and f.suffix.lower() == SCRIPT_EXTENSION]
    return scripts[0].stem if len(scripts) == 1 else sc.get("project", Path.cwd().name)


def show(sc, sections):
    print("━━ 1. Story ━━")
    print(f"Project: {sc.get('project', '')}")
    print(f"Genre: {sc.get('genre', '')}")
    print(f"Script:\n{sc.get('script_text', '')}\n")
    print("━━ 2. Beats and scene ideas ━━")
    for b in sc["beats"]:
        print(f"Beat {b['id']} ({b.get('type', '')}): {b.get('purpose', '')}")
        for s in b.get("scenes", []):
            print(f"  - {s.get('idea', '')}")
    print("\n━━ 3. Sections you can pick ━━")
    for s in sections:
        tag = " (always added, don't pick)" if s["always"] else ""
        print(f"{s['key']}{tag}: {s['heading']}")
        if s["for_each"]:
            print("    " + s["for_each"].replace("\n", "\n    "))


def check_plan(plan, sections):
    """Every problem in the plan, as a list of messages."""
    errors = []
    if not isinstance(plan, dict):
        return ["the plan must be a JSON object"]
    for field in ("story", "when_where"):
        if not isinstance(plan.get(field), str) or not plan.get(field).strip():
            errors.append(f'"{field}" must be a non-empty text')
    pickable = [s["key"] for s in sections if not s["always"]]
    chosen = plan.get("sections")
    if not isinstance(chosen, dict) or not chosen:
        errors.append(f'"sections" must pick at least one of: {", ".join(pickable)}')
    else:
        for key, items in chosen.items():
            if key not in pickable:
                errors.append(f'unknown section "{key}"; pick from: {", ".join(pickable)}')
            elif (not isinstance(items, list) or not items
                  or not all(isinstance(i, str) and i.strip() for i in items)):
                errors.append(f'section "{key}" must be a list of one or more non-empty texts')
    sq = plan.get("special_questions", [])
    if not isinstance(sq, list) or not all(isinstance(q, str) and q.strip() for q in sq):
        errors.append('"special_questions" must be a list of non-empty texts')
    return errors


def make_prompt(plan, sc, main, sections):
    blocks, n = [], 0
    for s in sections:
        if s["key"] == "special":
            items = [q.strip() for q in plan.get("special_questions", [])]
            if not items:
                continue
        elif s["always"]:
            items = []
        elif s["key"] in plan["sections"]:
            items = [i.strip() for i in plan["sections"][s["key"]]]
        else:
            continue
        n += 1
        lines = [f"{n}. {s['heading']}"]
        letters = "abcdefghijklmnopqrstuvwxyz"
        lines += [f"   {letters[i] if i < 26 else i + 1}. {item}" for i, item in enumerate(items)]
        if s["for_each"]:
            lines += ["   " + line for line in s["for_each"].splitlines()]
        blocks.append("\n".join(lines))
    return (main.replace("{TITLE}", f"Visual Research of {script_name(sc)}")
                .replace("{STORY}", plan["story"].strip())
                .replace("{WHEN_WHERE}", plan["when_where"].strip())
                .replace("{SECTIONS}", "\n\n".join(blocks)))


def main():
    utf8_console()
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd not in ("show", "build"):
        print("ERROR run with show or build")
        sys.exit(1)
    try:
        sc = load_scenes()
    except (ValueError, json.JSONDecodeError) as e:
        print(f"ERROR {e}; redo Step 2")
        sys.exit(1)
    if sc is None:
        print(f"NO_SCENES {SCENES_FILE} not found in this folder")
        sys.exit(1)
    main_text, sections = load_template()

    if cmd == "show":
        show(sc, sections)
        return

    if Path(PROMPT_FILE).exists() and "--force" not in sys.argv[2:]:
        print(f"ALREADY_DONE {PROMPT_FILE} already exists (add --force to rebuild it)")
        return
    try:
        plan = json.loads(sys.stdin.read())
    except json.JSONDecodeError as e:
        print(f"ERROR the plan is not valid JSON: {e}")
        sys.exit(1)
    errors = check_plan(plan, sections)
    if errors:
        print(f"ERROR the plan has {len(errors)} problem(s); fix all of them and run again:")
        for m in errors:
            print(f"  - {m}")
        sys.exit(1)
    Path(OUT_DIR).mkdir(parents=True, exist_ok=True)
    Path(PROMPT_FILE).write_text(make_prompt(plan, sc, main_text, sections), encoding="utf-8")
    picked = [s["key"] for s in sections if s["key"] in plan["sections"]]
    print(f"DONE {PROMPT_FILE}: sections {', '.join(picked)}; "
          f"{len(plan.get('special_questions', []))} special question(s)")


if __name__ == "__main__":
    main()
