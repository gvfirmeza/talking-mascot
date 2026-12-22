#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["kokoro==0.9.4", "misaki[en]==0.9.4", "numpy<3", "soundfile", "torch==2.8.0", "transformers<6"]
#
# [tool.uv.sources]
# torch = [{ index = "pytorch-cpu", marker = "sys_platform != 'darwin'" }]
#
# [[tool.uv.index]]
# name = "pytorch-cpu"
# url = "https://download.pytorch.org/whl/cpu"
# explicit = true
# ///
"""Speak a script and write down when every word is said.

    uv run voice.py my-video/script.json             every language in "lang"
    uv run voice.py my-video/script.json --lang pt   only this one

Reads "lang", "voice" and "segments[].text" from script.json. Writes, next to it:

    build/<lang>/voice.wav     the narration, evened out to about -14 LUFS
    build/<lang>/timing.json   word times, segment times and loudness per video frame

Kokoro runs on this computer and is free. For ElevenLabs set
"voice": {"engine": "elevenlabs", "id": "<voice id>"} and ELEVENLABS_API_KEY.
That spends the account's credits, so it only runs with --yes.
"""
import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

from variants import KOKORO, languages, resolve

RATE = 24000
FPS = 30


def spoken(word):
    """Letters and digits only, so punctuation does not count as speech."""
    return re.sub(r"[^\w]", "", word)


def spread(words, start, end):
    """Share a stretch of time between words by length, for when nothing better is known."""
    weights = [max(1, len(spoken(w))) for w in words]
    total, t, out = sum(weights), start, []
    for w in weights:
        step = (end - start) * w / total
        out.append((t, t + step))
        t += step
    return out


def word_times(words, phonemes, durations, seconds):
    """Word times from how long the model held each phoneme.

    `durations` has one entry per phoneme plus one at each end. Phoneme groups are
    split on spaces, which line up with the written words except when the
    phonemiser joins or splits some ("10" -> two groups). Those stretches are
    shared out by length between the words around them.
    """
    scale = seconds / max(1, sum(durations))
    edges = np.concatenate([[0], np.cumsum(durations)]) * scale
    groups, begin = [], None
    for i, ch in enumerate(phonemes + " "):
        if ch == " ":
            if begin is not None and any(c.isalpha() for c in phonemes[begin:i]):
                first = next(k for k in range(begin, i) if phonemes[k].isalpha())
                last = next(k for k in range(i - 1, begin - 1, -1) if phonemes[k].isalpha() or phonemes[k] == "ː")
                groups.append((float(edges[first + 1]), float(edges[last + 2])))
            begin = None
        elif begin is None:
            begin = i

    real = [i for i, w in enumerate(words) if spoken(w)]
    if not real or not groups:
        return spread(words, 0, seconds)
    if len(groups) == len(real):
        times = groups
    else:
        # place each word where its share of the letters falls among the phonemes
        share = spread([words[i] for i in real], 0, 1)
        clock_x = np.concatenate([[0], np.cumsum([b - a for a, b in groups])])
        clock_x = clock_x / clock_x[-1]

        def at(x, side):
            k = min(len(groups) - 1, max(0, int(np.searchsorted(clock_x, x, side=side)) - 1))
            a, b = groups[k]
            return a + (b - a) * (x - clock_x[k]) / max(1e-9, clock_x[k + 1] - clock_x[k])
        times = [(at(a, "right"), at(b, "left")) for a, b in share]
    out, last = [None] * len(words), 0.0
    for i, t in zip(real, times):
        out[i] = t
    for i, t in enumerate(out):  # a lone dash takes no time of its own
        out[i] = t or (last, last)
        last = out[i][1]
    return out


def kokoro_speaker(lang, voice, speed):
    import logging
    import warnings
    warnings.filterwarnings("ignore")
    logging.disable(logging.WARNING)
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")  # the plain download survives proxies better
    from kokoro import KPipeline
    code, default = KOKORO[lang]
    pipe = KPipeline(lang_code=code, repo_id="hexgrad/Kokoro-82M")
    voice = voice or default

    def say(text):
        audio, times, offset = [], [], 0.0
        # one sentence per call keeps each one under the model's length limit
        for sentence in re.findall(r"[^.!?…]+(?:[.!?…]+[\"'”’)]*|$)(?=\s|$)|\S.*?$", text) or [text]:
            words = sentence.split()
            parts = list(pipe(" ".join(words), voice=voice, speed=speed))
            if not parts:
                times += [(offset, offset)] * len(words)
                continue
            chunk = np.concatenate([p.audio.numpy() for p in parts])
            seconds = len(chunk) / RATE
            if len(parts) == 1:
                p = parts[0]
                local = word_times(words, p.phonemes, p.pred_dur.tolist(), seconds)
            else:
                local = spread(words, 0, seconds)
            times += [(a + offset, b + offset) for a, b in local]
            audio.append(chunk)
            offset += seconds
        return np.concatenate(audio) if audio else np.zeros(1, np.float32), times
    return say


def elevenlabs_speaker(voice, model, lang):
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        sys.exit("Set ELEVENLABS_API_KEY in the environment to use ElevenLabs.")
    if not voice:
        sys.exit('ElevenLabs needs a voice: "voice": {"engine": "elevenlabs", "id": "..."}')

    def say(text):
        body = {"text": text, "model_id": model or "eleven_multilingual_v2"}
        req = urllib.request.Request(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps?output_format=pcm_24000",
            data=json.dumps(body).encode(), headers={"xi-api-key": key, "content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as res:
                data = json.load(res)
        except urllib.error.HTTPError as e:
            sys.exit(f"ElevenLabs answered {e.code}: {e.read().decode(errors='replace')[:400]}")
        pcm = np.frombuffer(base64.b64decode(data["audio_base64"]), "<i2").astype(np.float32) / 32768
        return pcm, character_times(text, data["alignment"])
    return say


def character_times(text, alignment):
    starts, ends = alignment["character_start_times_seconds"], alignment["character_end_times_seconds"]
    if len(alignment["characters"]) != len(text):
        return spread(text.split(), 0, ends[-1])
    return [(starts[m.start()], ends[m.end() - 1]) for m in re.finditer(r"\S+", text)]


def trim(audio, times, keep=0.05):
    """Drop the silence the engine leaves at both ends."""
    loud = np.flatnonzero(np.abs(audio) > 0.01)
    if not len(loud):
        return audio, times
    a = max(0, loud[0] - int(keep * RATE))
    b = min(len(audio), loud[-1] + int(keep * RATE))
    cut, end = a / RATE, (b - a) / RATE
    return audio[a:b], [(min(end, max(0, s - cut)), min(end, max(0, e - cut))) for s, e in times]


def loudness(audio, frames):
    """0..1 per video frame. Drives the bounce."""
    step = RATE / FPS
    rms = np.array([np.sqrt(np.mean(audio[int(i * step):int((i + 1) * step)] ** 2)) if int(i * step) < len(audio) else 0
                    for i in range(frames)])
    top = np.percentile(rms[rms > 0.005], 95) if (rms > 0.005).any() else 1
    return [round(float(v), 3) for v in np.clip(rms / top, 0, 1)]


def plan(script, lang):
    """Everything to be spoken in one language, checked before any engine starts."""
    script = resolve(script, lang)
    voice = script.get("voice") or {}
    if isinstance(voice, str):
        voice = {"id": voice}
    engine = voice.get("engine", "kokoro")
    if engine not in ("kokoro", "elevenlabs"):
        sys.exit(f"Unknown voice engine: {engine}")
    if engine == "kokoro":
        if lang not in KOKORO:
            sys.exit(f"Kokoro is set up here for: {', '.join(KOKORO)}. Got: {lang}")
        code, own = KOKORO[lang][0], (voice.get("id") or KOKORO[lang][1])[0]
        if own != code and {own, code} != {"a", "b"}:
            sys.exit(f'The voice {voice["id"]} does not speak {lang!r}. Give each language its own, '
                     f'"voice": {{"{lang}": {{"id": "{KOKORO[lang][1]}"}}, ...}}, or leave "id" out.')
    texts = [unicodedata.normalize("NFC", " ".join(s["text"].split())) for s in script["segments"]]
    said = [" ".join((s.get("say") or t).split()) for s, t in zip(script["segments"], texts)]
    for t, s in zip(texts, said):
        if len(t.split()) != len(s.split()):
            sys.exit(f'"say" must have as many words as "text" (join extra ones with a hyphen):\n  {t}\n  {s}')
    return {"lang": lang, "script": script, "voice": voice, "engine": engine, "texts": texts, "said": said}


def record(job, out):
    script, voice, lang = job["script"], job["voice"], job["lang"]
    if job["engine"] == "elevenlabs":
        say = elevenlabs_speaker(voice.get("id"), voice.get("model"), lang)
    else:
        say = kokoro_speaker(lang, voice.get("id"), float(voice.get("speed", 1.0)))

    pieces, segments, t = [], [], 0.0
    for spec, text, line in zip(script["segments"], job["texts"], job["said"]):
        audio, times = trim(*say(line))
        pause = float(spec.get("pause", 0.18))
        words = [{"text": w, "start": round(t + a, 3), "end": round(t + b, 3)} for w, (a, b) in zip(text.split(), times)]
        pieces += [audio, np.zeros(int(pause * RATE), np.float32)]
        length = (len(audio) + len(pieces[-1])) / RATE
        segments.append({"start": round(t, 3), "end": round(t + length, 3), "words": words})
        t += length

    tail = float(script.get("tail", 0.6))
    audio = np.concatenate(pieces + [np.zeros(int(tail * RATE), np.float32)])
    duration = np.ceil(len(audio) / RATE * FPS) / FPS
    segments[-1]["end"] = round(float(duration), 3)

    out.mkdir(parents=True, exist_ok=True)
    import soundfile as sf
    raw, wav = out / "voice.raw.wav", out / "voice.wav"
    sf.write(raw, audio, RATE)
    if shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", wav], check=True)
        raw.unlink()
    else:
        raw.replace(wav)
    (out / "timing.json").write_text(json.dumps({
        "fps": FPS, "duration": round(float(duration), 3), "segments": segments,
        "loudness": loudness(audio, round(duration * FPS)),
    }, ensure_ascii=False))
    print(f"{duration:.1f}s of {job['engine']} narration in {lang} -> {wav}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script", type=Path)
    ap.add_argument("--lang", help="only these languages, such as pt or en,pt")
    ap.add_argument("--yes", action="store_true", help="allow a paid engine to spend credits")
    args = ap.parse_args()
    script = json.loads(args.script.read_text())
    jobs = [plan(script, lang) for lang in languages(script, args.lang)]
    count = sum(len(line) for job in jobs if job["engine"] == "elevenlabs" for line in job["said"])
    if count and not args.yes:
        sys.exit(f"ElevenLabs would be charged for {count} characters. Ask the person, then run again with --yes.")
    for job in jobs:
        record(job, args.script.parent / "build" / job["lang"])


if __name__ == "__main__":
    main()
