#!/usr/bin/env python3
"""Free local narration (no API, no credits). Engines: kokoro (best) | piper.
Usage:
  narrate.py preview --text "..." --out DIR            # one line in every candidate voice
  narrate.py render SCRIPT.txt --out FILE.wav [--engine kokoro --voice am_michael:60,am_onyx:40 --speed 0.92]
Script markup: blank line = paragraph pause (0.6 s); [PAUSE 2] = 2 s silence; lines starting with # are ignored.
Pronunciations come from pronounce.tsv next to this file (word<TAB>spoken form)."""
import argparse, os, re, subprocess, sys, tempfile, wave
import numpy as np, soundfile as sf
HERE = os.path.dirname(os.path.abspath(__file__))
KOKORO = ("/root/.kokoro/kokoro-v1.0.onnx", "/root/.kokoro/voices-v1.0.bin")
PIPER_DIR = "/root/.piper/models"
SR = 24000
PREVIEW = ["kokoro:am_michael", "kokoro:am_onyx", "kokoro:am_fenrir", "kokoro:am_eric",
           "kokoro:am_michael:60,am_onyx:40", "kokoro:am_michael:50,am_fenrir:50",
           "piper:en_US-ryan-high", "piper:en_US-joe-medium", "piper:en_US-norman-medium", "piper:en_US-hfc_male-medium"]

def pron(text):
    p = os.path.join(HERE, "pronounce.tsv")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            if "\t" in line and not line.startswith("#"):
                a, b = line.rstrip("\n").split("\t", 1)
                text = re.sub(r"\b%s\b" % re.escape(a), b, text)
    return text

_k = None
def kokoro(text, voice, speed):
    global _k
    from kokoro_onnx import Kokoro
    if _k is None: _k = Kokoro(*KOKORO)
    if ":" in voice or "," in voice:                      # blend "a:60,b:40"
        parts = [v.split(":") for v in voice.split(",")]
        w = np.array([float(x[1]) if len(x) > 1 else 1 for x in parts]); w = w / w.sum()
        voice = sum(wi * _k.get_voice_style(x[0]) for wi, x in zip(w, parts))
    a, sr = _k.create(text, voice=voice, speed=speed, lang="en-us")
    return np.asarray(a, dtype=np.float32), sr

def piper(text, voice, speed):
    from piper import PiperVoice, SynthesisConfig
    v = PiperVoice.load(os.path.join(PIPER_DIR, voice + ".onnx"))
    f = tempfile.mktemp(suffix=".wav")
    with wave.open(f, "wb") as w:
        v.synthesize_wav(text, w, syn_config=SynthesisConfig(length_scale=1 / speed))
    a, sr = sf.read(f, dtype="float32"); os.remove(f)
    return a, sr

def say(text, engine, voice, speed):
    a, sr = (kokoro if engine == "kokoro" else piper)(pron(text), voice, speed)
    if sr != SR:
        t = tempfile.mktemp(suffix=".wav"); sf.write(t, a, sr)
        r = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", t, "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True)
        os.remove(t); a = np.frombuffer(r.stdout, np.float32)
    return a

def parse(path):
    segs, buf = [], []
    def flush():
        if buf: segs.append(("t", " ".join(buf))); buf.clear()
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        if line.startswith("#"): continue
        m = re.fullmatch(r"\[PAUSE\s*([\d.]*)\s*s?\]", line, re.I)
        if m: flush(); segs.append(("p", float(m.group(1) or 1.5))); continue
        if not line: flush(); segs.append(("p", 0.6)); continue
        buf.append(line)
    flush(); return segs

def master(inp, out):
    """48 kHz mono 24-bit, gentle EQ/comp, loudness -16 LUFS / -1.5 dBTP (VO stem)."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", inp, "-af",
        "highpass=f=70,equalizer=f=180:t=q:w=1:g=2,equalizer=f=3500:t=q:w=1.2:g=1.5,"
        "acompressor=threshold=-20dB:ratio=3:attack=10:release=120,loudnorm=I=-16:TP=-1.5:LRA=7",
        "-ar", "48000", "-ac", "1", "-c:a", "pcm_s24le", out], check=True)

def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("preview"); p.add_argument("--text", required=True); p.add_argument("--out", required=True)
    p.add_argument("--speed", type=float, default=0.92)
    r = sub.add_parser("render"); r.add_argument("script"); r.add_argument("--out", required=True)
    r.add_argument("--engine", default="kokoro"); r.add_argument("--voice", default="am_michael:60,am_onyx:40")
    r.add_argument("--speed", type=float, default=0.92)
    a = ap.parse_args()
    if a.cmd == "preview":
        os.makedirs(a.out, exist_ok=True)
        for i, spec in enumerate(PREVIEW, 1):
            eng, voice = spec.split(":", 1)
            name = "%02d_%s_%s.wav" % (i, eng, re.sub(r"[^A-Za-z0-9_-]+", "-", voice))
            if os.path.exists(os.path.join(a.out, name)): continue
            tmp = os.path.join(a.out, "_t.wav"); sf.write(tmp, say(a.text, eng, voice, a.speed), SR)
            name = "%02d_%s_%s.wav" % (i, eng, re.sub(r"[^A-Za-z0-9_-]+", "-", voice))
            master(tmp, os.path.join(a.out, name)); os.remove(tmp); print("ok", name, flush=True)
        return
    parts = []
    for kind, v in parse(a.script):
        if kind == "p": parts.append(np.zeros(int(SR * v), np.float32))
        else:
            for sent in re.split(r"(?<=[.!?])\s+", v):          # sentence by sentence = steadier prosody
                if sent.strip(): parts += [say(sent, a.engine, a.voice, a.speed), np.zeros(int(SR * .28), np.float32)]
    tmp = a.out + ".raw.wav"; sf.write(tmp, np.concatenate(parts), SR); master(tmp, a.out); os.remove(tmp)
    print("wrote", a.out, "%.1fs" % (sum(len(x) for x in parts) / SR))

if __name__ == "__main__": main()
