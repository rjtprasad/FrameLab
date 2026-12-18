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
- **DONE**: show the user its summary, then **stop and wait**. Tell the user, in these words or close to them: "The prompt is ready: `visual_research/prompt/visual_research_prompt.txt`. Copy all of it into your research AI (now the Gemini app) — no links needed, it finds its own sources. It gives the report as a `.docx` file (with images) or a `.md` file: download it into the `visual_research/report/` folder, then say continue."
- **NEEDS_SCENES**: run Step 2 first, then Step 4 again.
- **FAILED**: show the problem, then stop.

When the user says continue: look in `visual_research/report/` for a `.docx` or `.md` file. If there is one, that is the report: go on to the next step. If there is only a PDF or other file, ask the user for the `.docx` or `.md` version instead (a PDF loses the local-script text), and wait again. If there is nothing, remind the user to put the report there, and wait again.

To redo it (for example "ask about the airport too"), re-run Step 4, pass the user's wish on to the subagent, and tell it to rebuild with `--force`.

The AI picks only the sections and items this script's scenes need (people, groups, places, objects, key moments, text and signs, street details, weather and light, symbols, colours and mood) and 2–5 story-specific questions; the script adds the title, the rules, what to describe for each section and the Top 10 mistakes. No web search happens in this step: the research is done by the user's research AI. Claude doesn't search the web after the report arrives either: the report is the only source for the looks in the image prompts.

Output of this step:
- `visual_research/prompt/visual_research_prompt.txt`: the prompt for the research AI. The report it asks for is titled "Visual Research of <script name>".
- Later, from the user: the research report as a `.docx` (with images) or `.md` file in `visual_research/report/` (any name). Images labelled "AI image" are only a hint of the look; where they differ from the text, trust the text. It only supports the image prompts: the images must look right for the place and time, not match every detail, so items marked NOT FOUND are fine.

## Step 5: Write the image prompts (`image_prompt`)

1. Read `SKILL_DIR/agents/image_prompt.md`.
2. Launch a subagent with the Agent tool:
   - `subagent_type`: `general-purpose`
   - `model`: `opus`
   - `prompt`: the full text of that file after the frontmatter, with every `<SKILL_DIR>` replaced by the real SKILL_DIR path, followed by the line: "Write the image prompts for the story in the current directory: <current working directory>."

Then act on the first word of its reply:
- **DONE**: show the user its summary, then tell them, in these words or close to them: "`image_prompts/prompts.txt` is ready: make the images with your extension." This is the end of Step 5: don't wait and don't go on. The user runs the next step (image processing) separately, later.
- **NEEDS_SCENES**: run Step 2 first, then Step 5 again.
- **NEEDS_REPORT**: show its message and ask the user to put the visual report (`.docx` or `.md`, any name) in `visual_research/report/`, then stop.
- **FAILED**: show the problem, then stop.

To redo the prompts (for example "make Hasina younger" or "use fewer props"), re-run Step 5, pass the user's wish on to the subagent, and tell it to rebuild with `--force`. To change only the style, size or resolution of every image, the user edits `config/image_style.json`; then run `"$PY" SKILL_DIR/scripts/image_prompt/image_prompt.py restyle` in the video's folder (no subagent needed). After changing a character's `look` in `image_prompts.json` by hand, run `restyle` too.

The AI reads `scenes.json` and only the text of the visual report (`visual_research/report/`, `.docx` or `.md`), and decides the characters, the images and the scene map. The script puts the style from `config/image_style.json` at the start of every prompt, adds each character's look to its props, checks the plan and saves the files. Its hard rules: no text in images except short text on a real thing (a sign, a stamp), always in simple English even when the real text is in another language (it is an explainer video for everyone), only light gore, real people by look only (never their name), and every scene has a background, a prop, or both.

Output of this step (in `image_prompts/`):
- `image_prompts.json`: `project`, `report` (the report's file name), `characters` (each with `look` and `avoid`), `images` and `scenes`. Each image has `id` (a number 1, 2, 3 ... in the order the images first appear in the video; the script gives it), `name` (its file name later: `bg_...` for a background, `prop_...` for a prop), `type`, `aspect_ratio`, `resolution`, `character`, `subject`, `avoid` and the full `prompt` (style + subject + look + avoid). Each scene has `scene` (its number in scenes.json), `background` (an image name, or `null`: use the texture from Step 3) and `props` (image names). An image can be used in many scenes. The image processing step and the editor read it.
- `prompts.txt`: one line per image for the user's extension: `id | name | aspect_ratio | resolution | prompt`. The extension saves each image as `<name>.png`.

## Steps 6 and 7: Captions and on-screen titles (`captions`, `titles`)

They need only Steps 1–3 (`transcript.json`, `scenes.json`, `textures.json`), not the images, and don't depend on each other. Run them when the user asks (for example after Step 5). Launch **both subagents in the same message**, so they run at the same time:

1. Read `SKILL_DIR/agents/captions.md` and `SKILL_DIR/agents/titles.md`.
2. Launch two subagents with the Agent tool, each with `subagent_type`: `general-purpose` and `model`: `sonnet`:
   - captions: the full text of `captions.md` after the frontmatter, with every `<SKILL_DIR>` replaced by the real SKILL_DIR path, followed by the line: "Make the captions for the story in the current directory: <current working directory>."
   - titles: the full text of `titles.md` after the frontmatter, the same way, followed by the line: "Make the on-screen titles for the story in the current directory: <current working directory>."

Then act on the first word of each reply:
- **DONE**: show the user its summary (for titles, its table).
- **NEEDS_TRANSCRIPT** / **NEEDS_SCENES** / **NEEDS_TEXTURES**: run Step 1 / 2 / 3 first, then that step again.
- **FAILED**: show the problem, then stop.

When both are DONE, build the preview (no subagent; temporary, until the editor exists) in the video's folder with `"$PY" SKILL_DIR/scripts/preview/build_preview.py` (`$PY` as in the agents' setup: the skill's `.venv` Python), and tell the user to open `preview.html`: it plays the voice-over with the background, the titles and the captions.

To redo one of them (for example "fewer titles" or "write 'hai' as 'h'"), re-run only that step, pass the user's wish on to the subagent, and tell it to rebuild with `--force`; then build the preview again. To change only the look (fonts, sizes, colours, positions), the user edits `config/caption_style.json` or `config/title_style.json` and the preview is built again (no subagent). To change the language, a page setting or a title limit, edit the config, then redo that step with `--force`.

Captions: the AI writes every spoken word in the caption language (`language` in `config/caption_style.json`; default `hinglish`: English letters, English words in English spelling, numbers as digits), keyed by its word number. The script times every word from `transcript.json` (a very short word borrows time from its neighbours, so its highlight shows) and cuts the words into pages: the words shown together, up to 2 lines of 3–4 words; a new page after every pause, sentence end and scene end. On screen: bottom center, white, the word being spoken in yellow and a little bigger.

Titles: the AI picks the important moments (about one title every 2–3 scenes), writes a short title for each in the title language (`language` in `config/title_style.json`; default `english`), says by word number when it comes and goes, and gives it one big line, or one big and one small line in the order it chooses, and the colour `white` or `beat`. Its hard rules: nothing that isn't in the narration at that moment, short, one title at a time. The script times them (at least `min_seconds` on screen), makes them CAPITALS and turns `beat` into a light shade of the beat's texture colour, only if that colour is warm (a cool one stays white). On screen: top-left, never wider than 75% of the screen, with a shadow.

Output of these steps:
- `captions.json`: `project`, `language`, `total_words`, `total_caption_words`, `total_pages`, `time_fixes` and `pages`. Each page has `page`, `scene`, `start`, `end` and `lines`; each line is a list of caption words, each with `text`, `start`/`end` (when it is highlighted) and `words` (its word numbers in `transcript.json`).
- `titles.json`: `project`, `language`, `total_titles` and `titles`. Each title has `id`, `scene`, `beat`, `start`, `end`, `from_word`, `to_word`, `lines` (top to bottom, each with `text` and `size`: `big` or `small`), `colour` (`white` or `beat`) and `hex`.
- `preview.html` (temporary): the voice-over with the background, titles and captions; click a scene in the list to jump to it. It uses the font files in `assets/fonts/`, so it works offline.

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
- `agents/image_prompt.md`: instructions for the Step 5 subagent.
- `config/image_style.json`: for backgrounds and for props, the aspect ratio, resolution and style text every prompt starts with. Change it, then run `restyle`.
- `scripts/image_prompt/image_prompt.py`: `show` prints the story, the scenes, the report's text and the style for the AI; `build` checks the AI's plan and saves `image_prompts.json` and `prompts.txt`; `restyle` rebuilds every prompt from `config/image_style.json`.
- `agents/captions.md`: instructions for the Step 6 subagent.
- `config/caption_style.json`: the caption language, how words are cut into pages, and the caption look (font, size, colours, outline, position).
- `scripts/captions/captions.py`: `show` prints the language and every scene's numbered words; `build` checks the AI's words, times them, cuts them into pages and saves `captions.json`.
- `agents/titles.md`: instructions for the Step 7 subagent.
- `config/title_style.json`: the title language, word limits, times, colour rules and the title look (font, sizes, position, shadow).
- `scripts/titles/titles.py`: `show` prints the limits, the beats (with their title shade) and the scenes with numbered words; `build` checks the AI's titles, times and colours them and saves `titles.json`.
- `assets/fonts/`: the font files the titles (`Anton-Regular.ttf`) and captions (`Poppins-ExtraBold.ttf`) use, each with its license (`*-OFL.txt`: free to use, keep it next to the font when sharing the skill). The configs point to them with `font_file` (the only font setting); to change a font, add its file here and change `font_file`.
- `scripts/preview/build_preview.py`: temporary, until the editor exists: writes `preview.html` from textures.json, captions.json, titles.json and the voice-over.
- `utils/wav2vec2_align.py`: only the wav2vec2 alignment (through whisperx) and its settings (model, language).
- `models/`: the wav2vec2 model, downloaded the first time Step 1 runs.
- `.env`: holds API keys with a service prefix, for later steps (Step 1 doesn't need one). Created by the user and never shared.
