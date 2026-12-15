"""
Shared functions for the transcript step (Step 1). This file is never run on its own:
create_transcript.py and check_transcript.py import these functions.
"""
import re
import sys
import unicodedata
from pathlib import Path

# ---- File settings ----
AUDIO_EXTENSIONS = [".mp3", ".wav", ".m4a", ".flac", ".ogg", ".webm", ".mp4", ".mpeg", ".mpga"]
SCRIPT_EXTENSION = ".txt"                  # the script is the one file with this extension, any name
WORD_TIMES_FILE = "word_times.json"        # working file: what ffmpeg and wav2vec2 found, nothing fixed
TRANSCRIPT_FILE = "transcript.json"        # output
OLD_REPORT_FILE = "transcript_report.txt"  # made by older versions; never taken for the script
TIMELINE_FILE = "timeline_report.html"     # output
# -----------------------

PUNCT = "।॥.,?!:;\"'“”‘’()[]-–—…"          # same as scripts/scenes/scene_utils.py
INDEPENDENT_VOWELS = set("अआइईउऊऋॠऌॡएऐओऔऍऑ")
NUKTA, HALANT = "़", "्"


def utf8_console():
    """Print Hindi safely on Windows (no-op on Mac/Linux)."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def stop(code, *msg):
    print(*msg)
    sys.exit(code)


def find_voiceovers():
    return [f for f in Path.cwd().iterdir() if f.is_file() and f.suffix.lower() in AUDIO_EXTENSIONS]


def find_scripts():
    return [f for f in Path.cwd().iterdir()
            if f.is_file() and f.suffix.lower() == SCRIPT_EXTENSION and f.name != OLD_REPORT_FILE]


def is_word(token):
    """True if the token has letters or digits, False if it is only punctuation."""
    return any(unicodedata.category(c)[0] in "LMN" for c in token)


def read_script(path):
    """(script_text, words). script_text is one line; words are without punctuation.
    A dash between two words gets spaces around it (हिस्सा—ये is two words)."""
    text = re.sub(r"\s*[—–]\s*", " — ", path.read_text(encoding="utf-8-sig"))
    text = " ".join(text.split())
    return text, [t.strip(PUNCT) for t in text.split() if is_word(t)]


def aksharas(word):
    """How many syllables (aksharas) a word has: नींद 2, पुलिस 3, प्रोटीन 3 (प्रो-टी-न).
    A consonant followed by ् (half letter) joins the next one, so it doesn't count."""
    text, count = unicodedata.normalize("NFC", word), 0
    for i, c in enumerate(text):
        if c in INDEPENDENT_VOWELS:
            count += 1
        elif "क" <= c <= "ह" or "क़" <= c <= "य़" or "ॹ" <= c <= "ॿ":
            if text[i + 1:i + 3].replace(NUKTA, "")[:1] != HALANT:
                count += 1
    return max(count, 1)
