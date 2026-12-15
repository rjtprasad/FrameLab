---
name: framelab
description: FrameLab is an AI-powered video creation system that turns scripts into videos, step by step, using subagents. Use when the user asks to make, generate or continue a FrameLab video in the current folder.
---

# FrameLab

The **current working directory is the video's folder**. Every input and output for this video lives there. Never save files anywhere else.

Each step is a subagent. Run them in order, and start a step only after the previous one reports `DONE`.

## Step 1: Transcribe the voice-over (`transcriber`)

The skill folder is `${CLAUDE_SKILL_DIR}` (if that wasn't filled in, it's `~/.claude/skills/framelab`). Call it SKILL_DIR below, written as a full path with forward slashes.

1. Read `SKILL_DIR/agents/transcriber.md`.
2. Launch a subagent with the Agent tool (called Task in older Claude Code versions):
   - `subagent_type`: `general-purpose`
   - `model`: `haiku`
   - `prompt`: the full text of that file after the frontmatter, with every `<SKILL_DIR>` replaced by the real SKILL_DIR path, followed by the line: "Transcribe the voice-over in the current directory: <current working directory>."

Then act on the first word of its reply:
- **DONE**: show the user its summary (words, pauses, times fixed and any warnings), tell them they can open `timeline_report.html` to hear whether the words match, then go on to Step 2.
- **NEEDS_VOICEOVER**: stop and tell the user:
  > **Please provide the voice-over.** I couldn't find an audio file in this folder.
  > Add it here (any name; mp3, wav or m4a), then ask me to continue.
- **FAILED**: show the error and the fix, then stop. If the script is missing, ask the user to add the Hindi script to this folder as a `.txt` file (any name). If there are several `.txt` files, ask them to keep only the script.

The user's Hindi script is the one `.txt` file in the same folder, whatever its name. It must be the same script the voice-over was made from, all in Hindi (numbers as words, as spoken). The words come from the script and are never changed; ffmpeg finds the pauses and wav2vec2 finds when each word is spoken, on this computer, with no API.

Output of this step:
- `transcript.json`: `metadata` (`project`: the folder's name, `duration`: audio length in seconds, `start` and `end`: when the first word starts and the last word ends), `script_text` (the full script), `pauses` (where the voice is silent, each with start/end) and `words` (each script word with its `id`, from 1, and start/end time). No word is ever inside a pause. Later steps build on it.
- `timeline_report.html`: for the user to check: every word and pause in order, with the voice-over and karaoke text, the word times the code fixed (with the time before) and warnings if the timeline doesn't fit the voice.

## Step 2: Break the story into beats and scenes (`scenes`)

1. Read `SKILL_DIR/agents/scenes.md`.
2. Launch a subagent with the Agent tool:
   - `subagent_type`: `general-purpose`
   - `model`: `opus`
   - `prompt`: the full text of that file after the frontmatter, with every `<SKILL_DIR>` replaced by the real SKILL_DIR path, followed by the line: "Break the transcript in the current directory into scenes: <current working directory>."

Then act on the first word of its reply:
- **DONE**: show the user its genre, beats table and scene count, then go on to Step 3.
- **NEEDS_TRANSCRIPT**: run Step 1 first, then Step 2 again.
- **FAILED**: show the failed checks, then stop.

To redo the scenes, re-run Step 2 and tell the subagent to rebuild with `--force`.

The AI decides the genre (one short line, in its own words), the beats (name, type, purpose), where each scene cuts (by word number) and each scene's idea. The scripts fill in the Hindi text and every time, so the AI never types either.

Output of this step:
- `scenes.json`: `project`, `genre`, `script_text`, `duration`, `total_beats`, `total_scenes` and `beats`. Each beat has `id`, `beat` (its name), `type` (from `references/scenes/beat_types.json`), `purpose`, `start`, `end` and its `scenes`. Each scene has `scene`, `start`, `end`, `length` (1.5–6s), `idea` (what the viewer sees, in English), `narration` (its Hindi text, with punctuation) and `words` (each word with its start/end time). Later steps build on it; Step 3 uses `genre` and the beats.

## Step 3: Choose the background colours (`texture`)

1. Read `SKILL_DIR/agents/texture.md`.
2. Launch a subagent with the Agent tool:
   - `subagent_type`: `general-purpose`
   - `model`: `sonnet`
   - `prompt`: the full text of that file after the frontmatter, with every `<SKILL_DIR>` replaced by the real SKILL_DIR path, followed by the line: "Choose the background colours for the scenes in the current directory: <current working directory>."

Then act on the first word of its reply:
- **DONE**: show the user its genre → category line and its beats table, tell them to open `texture_preview.html` to see every beat's background, then go on to Step 4.
- **NEEDS_SCENES**: run Step 2 first, then Step 3 again.
- **FAILED**: show the failed checks, then stop.

To redo it (for example "use the news_politics category for this video"), re-run Step 3, pass the user's wish on to the subagent, and tell it to rebuild with `--force`. If scenes.json was made before Step 2 wrote a `genre`, redo Step 2 first.

The AI matches the genre to the nearest category in `references/texture/categories.json` and gives every beat one colour from that category's palette (never the same colour on two beats in a row). The scripts fill in the times, hex codes, texture and accent.

Output of this step:
- `textures.json`: `project`, `genre`, `category`, `texture` (for the whole video), `accent` (for later steps: titles, highlights), `duration`, `total_beats` and `beats`. Each beat has `id`, `beat` and `type` (as in scenes.json), `start`, `end`, `colour` (its palette name) and `hex` (`colour` for the corner glow, `dark` for the tinted black it fades into). The look (how dark, grain, fade, ...) is in `config/texture_style.json`, used later by the video step.
- `texture_preview.html`: open it in a browser to see every beat's background in order (corner glow, texture, grain and a sample title in the accent colour), drawn from `config/texture_style.json`. Close to the final video, not pixel-exact.

## Step 4: Write the visual research prompt (`visual_research`)

1. Read `SKILL_DIR/agents/visual_research.md`.
2. Launch a subagent with the Agent tool:
   - `subagent_type`: `general-purpose`
   - `model`: `sonnet`
   - `prompt`: the full text of that file after the frontmatter, with every `<SKILL_DIR>` replaced by the real SKILL_DIR path, followed by the line: "Write the visual research prompt for the story in the current directory: <current working directory>."

Then act on the first word of its reply:
- **DONE**: show the user its summary, then **stop and wait**. Tell the user, in these words or close to them: "The prompt is ready: `visual_research/visual_research_prompt.txt`. Copy all of it into your research AI (now the Gemini app) — no links needed, it finds its own sources. It gives the report as a `.docx` file (with images) or a `.md` file: download it into the `visual_research/` folder, then say continue."
- **NEEDS_SCENES**: run Step 2 first, then Step 4 again.
- **FAILED**: show the problem, then stop.

When the user says continue: look in `visual_research/` for a `.docx` or `.md` file. If there is one, that is the report: go on to the next step. If there is only a PDF or other file, ask the user for the `.docx` or `.md` version instead (a PDF loses the local-script text), and wait again. If there is nothing, remind the user to put the report there, and wait again.

To redo it (for example "ask about the airport too"), re-run Step 4, pass the user's wish on to the subagent, and tell it to rebuild with `--force`.

The AI picks only the sections and items this script's scenes need (people, groups, places, objects, key moments, text and signs, street details, weather and light, symbols, colours and mood) and 2–5 story-specific questions; the script adds the title, the rules, what to describe for each section and the Top 10 mistakes. No web search happens in this step: the research is done by the user's research AI. Claude doesn't search the web after the report arrives either: the report is the only source for the looks in the image prompts.

Output of this step:
- `visual_research/visual_research_prompt.txt`: the prompt for the research AI. The report it asks for is titled "Visual Research of <script name>".
- Later, from the user: the research report as a `.docx` (with images) or `.md` file in `visual_research/` (any name). Images labelled "AI image" are only a hint of the look; where they differ from the text, trust the text. It only supports the image prompts: the images must look right for the place and time, not match every detail, so items marked NOT FOUND are fine.

## Files in this skill

- `agents/transcriber.md`: instructions for the Step 1 subagent.
- `requirements.txt`: Python packages. They're installed into the skill's own `.venv` (Python 3.12), which the subagent uses automatically.
- `scripts/transcript/transcript_utils.py`: shared transcript functions (find the files, read the script, count aksharas). Never run on its own.
- `scripts/transcript/create_transcript.py`: finds the pauses (ffmpeg) and every word's time (wav2vec2), saved to `word_times.json`.
- `scripts/transcript/check_transcript.py`: fixes the times (a word in a pause, too long, too short), checks them, and saves `transcript.json` and `timeline_report.html`. Its settings are at the top.
- `scripts/transcript/build_report.py`: makes `timeline_report.html`. Never run on its own.
- `agents/scenes.md`: instructions for the Step 2 subagent.
- `references/scenes/beat_types.json`: the beat types (`hook`, `context`, `story`, ...), each with what that kind of beat does in a story. Every beat gets the nearest one. Add a type by adding a line.
- `scripts/scenes/scene_utils.py`: all the scenes functions (read the files, show the words, check the plan, make and save scenes.json). Never run on its own. Settings at the top.
- `scripts/scenes/show_words.py`: shows the AI the script, the beat types and the numbered words with pauses.
- `scripts/scenes/build_scenes.py`: turns the AI's plan into `scenes.json`.
- `scripts/scenes/check_scenes.py`: the 8 checks on `scenes.json`, independent of the builder. Scene length limits at the top.
- `agents/texture.md`: instructions for the Step 3 subagent.
- `references/texture/categories.json`: the categories (`crime`, `news_politics`, ...), each with which stories it fits, its texture, its accent and a palette of 3–4 colours with their moods. Add a category or colour by adding an entry.
- `config/texture_style.json`: how the background looks (colour intensity, black, corner, grain, texture strength, dither, fade). Not used by the subagent; the video step reads it.
- `scripts/texture/texture_utils.py`: all the texture functions (read the files, show the video, check the plan, make and save textures.json). Never run on its own.
- `scripts/texture/show_texture.py`: shows the AI the genre, the categories and the beats.
- `scripts/texture/build_texture.py`: turns the AI's plan into `textures.json` and `texture_preview.html`.
- `scripts/texture/check_texture.py`: the 8 checks on `textures.json`, independent of the builder.
- `agents/visual_research.md`: instructions for the Step 4 subagent.
- `references/visual_research/visual_research_prompt_template.txt`: the fixed part of the research prompt (rules) and the list of sections the AI can pick, each with what to describe. Change the wording here; add a section by copying a block.
- `scripts/visual_research/visual_research.py`: `show` prints the story and the sections for the AI; `build` fills the template with the AI's plan and saves the prompt.
- `utils/wav2vec2_align.py`: only the wav2vec2 alignment (through whisperx) and its settings (model, language).
- `models/`: the wav2vec2 model, downloaded the first time Step 1 runs.
- `.env`: holds API keys with a service prefix, for later steps (Step 1 doesn't need one). Created by the user and never shared.
