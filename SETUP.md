# FrameLab: Setup

FrameLab is a Claude Code skill: an AI-powered video creation system that turns scripts into videos.

Current steps: transcription, scene breakdown and background colours. More steps will be added.

## Requirements

- Claude Code
- Python 3.12 (3.10 to 3.13 work; 3.14 doesn't, because whisperx doesn't support it yet)
- ffmpeg, on the PATH (`winget install Gyan.FFmpeg` on Windows, `brew install ffmpeg` on Mac, `sudo apt install ffmpeg` on Ubuntu)
- About 3.5 GB of disk space (Python packages and the wav2vec2 model)

## Installation

### 1. Copy the skill folder

Copy the whole `framelab` folder to:

- Windows: `C:\Users\win10\.claude\skills\framelab\`
- Mac and Linux: `~/.claude/skills/framelab/`

### 2. Create the Python environment

The skill uses its own virtual environment (`.venv`) inside the skill folder. Create it once.

Windows (PowerShell):

```powershell
cd C:\Users\win10\.claude\skills\framelab
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

Mac and Linux (Terminal):

```bash
cd ~/.claude/skills/framelab
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

On Ubuntu or Debian, if `venv` is missing, install it first with `sudo apt install python3-venv`.

If you already have a `.venv` from an earlier version, run the `pip install` line again to add new packages.

You don't need to activate it, because the subagents find the venv's Python on their own (`.venv\Scripts\python.exe` on Windows, `.venv/bin/python` on Mac and Linux). The first time Step 1 runs it downloads the wav2vec2 model (about 1.2 GB) into `models`. After that it works offline.

### 3. API keys

No key is needed now: transcription runs on this computer. If a later step needs one, it goes in a `.env` file in the skill folder.

**Security**
- Claude and its subagents must never open, read, edit, print or copy `.env`, and must never ask for the key in chat.
- Never paste the key into a chat, commit `.env` to Git, or share the skill folder with `.env` inside.
- If a key is ever exposed, revoke it at the service that issued it and create a new one.

### 4. Restart Claude Code

Restart Claude Code to load the skill. Restart it again after you change any skill file.

## Folder structure

```
framelab\
├── SKILL.md                     Main skill: runs the steps in order
├── SETUP.md                     This guide
├── requirements.txt             Python packages
├── .env                         API keys for later steps (you create this)
├── models\                      The wav2vec2 model (downloaded by Step 1)
├── agents\
│   ├── transcriber.md           Step 1 subagent
│   ├── scenes.md                Step 2 subagent
│   └── texture.md               Step 3 subagent
├── references\scenes\
│   └── beat_types.json          Beat types (hook, context, story, ...) you can add to
├── references\texture\
│   └── categories.json          Categories with their palette, texture and accent
├── config\
│   └── texture_style.json       How the background looks (black, grain, fade, ...)
├── scripts\transcript\
│   ├── transcript_utils.py      Shared transcript functions (never run on its own)
│   ├── create_transcript.py     Finds the pauses (ffmpeg) and word times (wav2vec2)
│   ├── check_transcript.py      Fixes and checks the times, saves transcript.json
│   └── build_report.py          Makes timeline_report.html (never run on its own)
├── scripts\scenes\
│   ├── scene_utils.py           All the scenes functions (never run on its own)
│   ├── show_words.py            Shows the AI the script, beat types and numbered words
│   ├── build_scenes.py          Turns the AI's plan into scenes.json
│   └── check_scenes.py          Checks scenes.json (8 checks)
├── scripts\texture\
│   ├── texture_utils.py         All the texture functions (never run on its own)
│   ├── show_texture.py          Shows the AI the genre, categories and beats
│   ├── build_texture.py         Turns the AI's plan into textures.json and texture_preview.html
│   └── check_texture.py         Checks textures.json (8 checks)
└── utils\wav2vec2_align.py       The wav2vec2 alignment and its settings
```

## Usage

1. Create a folder for the video and put the voice-over in it (any name; MP3, WAV, M4A and other audio files work). Keep only one audio file in the folder. Put your Hindi script next to it as a `.txt` file (any name; plain text, all in Devanagari, numbers written as they are spoken: चौदह, not 14). It must be the same script the voice-over was made from. Keep only one `.txt` file in the folder.
2. Open Claude Code in that folder and run `/framelab`, or say "make a video".
3. The skill runs these steps and saves all output in the same folder:

| Step | Output | Contents |
|---|---|---|
| 1. Transcribe | `transcript.json` | `metadata` (the `project` name, the audio length `duration`, when speech starts and ends: `start`, `end`), the full script (`script_text`), the `pauses` and each script word with its `id` and start/end time (`words`). Later steps rely on it. |
| | `timeline_report.html` | Open it in a browser to check the times by ear: every word and pause in order, with the voice-over and karaoke text, the word times the code fixed (with the time before) and warnings if the timeline doesn't fit the voice. |
| 2. Scene breakdown | `scenes.json` | The story's `genre` (one short line, e.g. "true crime"), story beats, each with a name, a `type` from `references\scenes\beat_types.json` and a purpose, and inside each beat its scenes (1.5–6s each, one visual idea per scene) with time, an English `idea`, the Hindi narration and word timings. |
| 3. Background colours | `textures.json` | The category nearest to the genre, its texture (one for the whole video) and accent colour, and for each beat one colour from the category's palette, with its hex codes and times. |
| | `texture_preview.html` | Open it in a browser: every beat's background in order, as it will look, with a sample title in the accent colour. It follows `config\texture_style.json`, so after changing a setting, redo the colours to see the new look. |

To redo a step, ask for it, for example "redo the transcript", "redo the scenes" or "redo the colours with the news_politics category".

## Scene settings

At the top of `scripts\scenes\scene_utils.py`: `PAUSE_MIN` (`0.3`), the shortest silence shown to the AI as a pause. At the top of `scripts\scenes\check_scenes.py`: `MIN_LEN` / `MAX_LEN` (`1.5` / `6.0`), the allowed scene length in seconds.

Beat types are in `references\scenes\beat_types.json`. To add one, add a line with its name and a description of what that kind of beat does in a story. The AI always picks the nearest type, so no beat is left without one.

## Background settings

Categories are in `references\texture\categories.json`. Each has `about` (which stories fit), `texture` (`smoke`, `paper`, `frosted_glass` or `canvas`), `accent`, and a `palette` of 3–4 colours, each with its `mood` and two hex codes: `colour` (the corner glow) and `dark` (the tinted black it fades into). Keep palettes small so the video doesn't look like a disco. Add a category or a colour by adding an entry.

The look is in `config\texture_style.json`. The video step uses it; the texture subagent doesn't.

| Setting | Default | Description |
|---|---|---|
| `colour_intensity` | `100` | How rich the corner colour is. 100 = as in the palette. |
| `black` | `80` | How dark it gets away from the corner (0–100). |
| `corner` | `top-right` | Where the light comes from. |
| `grain` | `100` | Film grain strength (0–100), always on. |
| `texture_strength` | `50` | How strong the texture is (0–100). |
| `dither` | `true` | Tiny noise that stops lines (banding) in the gradient. |
| `fade_seconds` | `1.2` | How long one beat's colour takes to blend into the next. |

## Transcription settings

At the top of `utils\wav2vec2_align.py`:

| Setting | Default | Description |
|---|---|---|
| `MODEL` | `theainerd/Wav2Vec2-large-xlsr-hindi` | The wav2vec2 model, from Hugging Face. It must be made for the script's language. |
| `LANGUAGE` | `"hi"` | The script's language. |
| `CHUNK_SECONDS` | `25` | The model hears the audio in parts this long, cut inside pauses. Lower it if memory runs out. |

At the top of `scripts\transcript\create_transcript.py`:

| Setting | Default | Description |
|---|---|---|
| `SILENCE_DB` | `-35` | Quieter than this is silence. Use `-40` if soft words count as pauses, `-30` if pauses are missed. |
| `PAUSE_MIN` | `0.25` | The shortest silence that counts as a pause, in seconds. |

At the top of `scripts\transcript\check_transcript.py`:

| Setting | Default | Description |
|---|---|---|
| `SEC_PER_AKSHAR_MAX` / `SEC_PER_AKSHAR_MIN` | `0.25` / `0.035` | A word longer / shorter than this per akshara gets its end fixed. |
| `SEC_PER_AKSHAR` | `0.09` | Normal speed: what a too short word grows to. |
| `EDGE_TOLERANCE` | `0.3` | Warn if the first / last word is further than this from where the voice starts / ends. |
| `EMPTY_VOICE` | `0.6` | Warn if the voice speaks this long with no word on it. |
| `KEEP_WORD_TIMES` | `True` | Keep `word_times.json` (the times before the fixes), so a setting can be changed without running wav2vec2 again. |

## Troubleshooting

| Problem | Fix |
|---|---|
| `No module named 'whisperx'` | The `.venv` folder is missing or incomplete. Repeat Installation step 2. |
| `ffmpeg is not installed` | Install ffmpeg (see Requirements) and restart Claude Code. |
| `digits or English letters` | Write the listed words in Hindi in the script, as they are spoken. |
| `FAILED` with words listed | Check that the script is exactly what the voice-over says, then redo Step 1. |
| `several audio files` | Keep only the voice-over in the folder; move other audio files out. |
| `script is missing` | Put the Hindi script in the folder as a `.txt` file (any name). |
| `several script files` | Keep only one `.txt` file (the script) in the folder; move the others out. |
| It is slow or runs out of memory | Close other programs. A computer with an NVIDIA GPU is much faster. |
| Skill not found or old version running | Restart Claude Code. |
