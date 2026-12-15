"""
wav2vec2 forced alignment: gets the voice-over and the script's words, returns when each word is spoken.
It runs on this computer (no API). The words are never changed, only timed.
To switch tool, write another module with the same align_words() function
and change the import in scripts/transcript/create_transcript.py.
"""
import os
from pathlib import Path

# ---- Settings: change them here ----
MODEL = "theainerd/Wav2Vec2-large-xlsr-hindi"   # a wav2vec2 model for the script's language (Hugging Face)
LANGUAGE = "hi"
CHUNK_SECONDS = 25                              # the model hears the audio in parts this long, cut inside pauses (saves RAM)
# ------------------------------------

MODELS_DIR = Path(__file__).resolve().parents[1] / "models"   # downloaded once (about 1.2 GB), then used offline
SAMPLE_RATE = 16000
FRAME = 320                                     # the model gives one answer per 320 samples (0.02 s)


def chunk_cuts(total, pauses):
    """Sample positions where the audio is cut: in the middle of a pause, about every CHUNK_SECONDS."""
    middles = [int((p["start"] + p["end"]) / 2 * SAMPLE_RATE) // FRAME * FRAME for p in pauses]
    size, cuts = CHUNK_SECONDS * SAMPLE_RATE, [0]
    while total - cuts[-1] > size:
        fits = [m for m in middles if cuts[-1] < m <= cuts[-1] + size]
        later = [m for m in middles if m > cuts[-1] + size]
        if not fits and not later:
            break
        cuts.append(fits[-1] if fits else later[0])
    return cuts + [total]


class ChunkedModel:
    """The model, hearing the audio part by part. whisperx calls it as if it were the whole model."""

    def __init__(self, model, pauses):
        self.model, self.pauses = model, pauses

    def __call__(self, wave):
        import torch
        from types import SimpleNamespace
        cuts = chunk_cuts(wave.shape[-1], self.pauses)
        parts = []
        for a, b in zip(cuts, cuts[1:]):
            # 80 extra samples, so a part of n samples gives exactly n / 320 answers and the times don't drift
            part = torch.nn.functional.pad(wave[:, a:b], (0, max(80, 400 - (b - a))))
            parts.append(self.model(part).logits)
        return SimpleNamespace(logits=torch.cat(parts, dim=1))


def align_words(audio_path, words, pauses):
    """When each word is spoken. Returns (audio length in seconds, [{word, start, end, last_letter, score}, ...]),
    one entry per word in the same order. last_letter: when the word's last letter is heard (the end is less
    reliable: it often stretches into a pause). score: 0-1, how clearly the word was heard.
    A time is None if it could not be found."""
    nltk_dir = MODELS_DIR / "nltk_data"
    nltk_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("NLTK_DATA", str(nltk_dir))
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    import torch
    import whisperx
    from whisperx.alignment import align, load_align_model

    device = "cuda" if torch.cuda.is_available() else "cpu"
    downloaded = any(MODELS_DIR.glob(f"models--{MODEL.replace('/', '--')}/snapshots/*/config.json"))
    model, info = load_align_model(language_code=LANGUAGE, device=device, model_name=MODEL,
                                   model_dir=str(MODELS_DIR), model_cache_only=downloaded)
    model.eval()
    audio = whisperx.load_audio(str(audio_path))
    duration = len(audio) / SAMPLE_RATE
    segment = [{"text": " ".join(words), "start": 0.0, "end": duration}]
    result = align(segment, ChunkedModel(model, pauses), info, audio, device, return_char_alignments=True)
    found = result["word_segments"]
    if [w["word"] for w in found] != list(words):
        raise RuntimeError(f"the aligner returned {len(found)} words, the script has {len(words)}")

    letters = [c for s in result["segments"] for c in s["chars"] if c["char"] != " "]
    if [c["char"] for c in letters] != list("".join(words)):
        raise RuntimeError("the aligner's letters are not the script's letters")
    last, k = [], 0
    for word in words:
        k += len(word)
        last.append(letters[k - 1])

    def number(w, k):
        return round(float(w[k]), 2) if w.get(k) is not None else None
    return duration, [{"word": w["word"], "start": number(w, "start"), "end": number(w, "end"),
                       "last_letter": number(c, "start"), "score": number(w, "score")} for w, c in zip(found, last)]
