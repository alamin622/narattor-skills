---
name: free-narrator
description: Free, local documentary narration (no API key, no credits) with open-source voices — Kokoro (best quality) or Piper. Use when the user wants a voiceover without ElevenLabs, a timing draft, or a Brian-like deep American male narrator for free. Renders a script with [PAUSE n] markers to a mastered 48 kHz WAV.
---
# Free Narrator (Kokoro / Piper, offline)

**Not ElevenLabs.** Costs nothing; runs on CPU. ElevenLabs "Brian" is a proprietary voice and cannot be copied — this skill uses open voices that are *similar in character* (deep, warm, calm US male).

## Setup (once per container)
```bash
/home/user/OpenMontage/.venv/bin/pip install kokoro-onnx soundfile piper-tts
mkdir -p /root/.kokoro && cd /root/.kokoro && for f in kokoro-v1.0.onnx voices-v1.0.bin; do curl -sSLO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/$f; done
```
Piper voices go in `/root/.piper/models/` (from huggingface.co/rhasspy/piper-voices).

## Use
```bash
PY=/home/user/OpenMontage/.venv/bin/python; S=/home/user/OpenMontage/.claude/skills/free-narrator/narrate.py
$PY $S preview --text "In 1962, a small town set its garbage dump on fire." --out previews/   # 10 voices to compare
$PY $S render VO_S01.txt --out VO_S01.wav --voice am_michael:60,am_onyx:40 --speed 0.92
```
- Voice blends: `name:weight,name:weight` (Kokoro only). Default `am_michael:60,am_onyx:40` = closest free match to a Brian-style narrator.
- `--speed 0.92` ≈ 130 wpm documentary pace. Use 0.88 for slow/emotional scenes, 0.97 for brisk lists.
- Script markup: blank line = 0.6 s; `[PAUSE 2]` = 2 s; `#` lines ignored. One file per scene.
- Pronunciations: edit `pronounce.tsv` (spoken respelling). Subtitles still use the real spelling from the script.
- Output: 48 kHz / 24-bit mono WAV, −16 LUFS, −1.5 dBTP (VO stem; the final mix is normalised to −14 LUFS).

## Quality notes
- Kokoro > Piper for naturalness. Piper is fine for timing drafts.
- Render sentence by sentence (the script does this) — long paragraphs drift in pitch.
- Listen for wrong stress on names and numbers; fix with `pronounce.tsv` or by spelling numbers out in the script.
- For YouTube: AI narration is allowed; disclose synthetic content if the voice could pass as a real person.
