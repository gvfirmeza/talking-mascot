---
name: talking-mascot
description: Make a vertical short (1080x1920 MP4) hosted by a mascot that talks. Cuts a character sheet into poses, writes the script, records a free local voice, animates the mascot to it and adds karaoke captions. Use when someone wants a mascot, character or avatar to narrate or present a video for Shorts, Reels or TikTok, or sends a character sheet.
license: MIT
---

# Talking mascot

The person gives a topic and, if they have one, a character sheet: one image with several poses of the same character. You deliver an MP4 where that character presents the topic. Without a sheet, use Papo, the mascot in `assets/papo`, and say so.

`<skill>` below is the folder this file is in. Work in a folder of the person's own, one per video:

```
my-video/
  script.json     what is said, which pose, what is on screen
  mascot/         the cut poses (leave it out to use Papo)
  visuals/        screenshots, clips, HTML
  my-video.mp4    the result
```

## Before the first video

Check `uv --version`, `node --version` (22.19 or newer) and `ffmpeg -version`. Name what is missing and how to install it, and wait for the person before installing system software. The first voice run downloads about 1 GB (PyTorch for CPU and the voice model): say so before you start it.

## 1. Cut the sheet

```bash
uv run <skill>/scripts/slice_sheet.py sheet.png my-video/mascot
```

Open `mascot/contact.png` and look at every pose. Fix what is wrong with the flags in the script's `--help`: magenta marks background trapped inside the figure, and only you can tell a gap under an arm (cut it) from the white of an eye (keep it).

Then edit `mascot/poses.json`. For each pose set:

- `id`: a short name for what it shows, such as `hello` or `pointing`
- `talk`: `true` if the character could be speaking (open mouth, a gesture), `false` for a held reaction (crossed arms, facepalm). Talking poses bounce with the voice; reactions stay still
- `use`: when to pick it

A mascot is cut once. Copy the folder for the next video. If the person has no sheet but wants their own character, `references/character-sheet.md` has a prompt for an image generator.

## 2. Write the script

Read `references/script.md`, then write `script.json`:

```json
{
  "title": "Three terminal shortcuts",
  "lang": "en",
  "mascot": "mascot",
  "theme": { "bg": "#F4EFE6", "accent": "#F4504E" },
  "segments": [
    {
      "text": "This is the fastest way to find an old command.",
      "pose": "pointing",
      "visual": { "type": "video", "src": "visuals/ctrl-r.mp4" }
    },
    { "text": "Press control R and start typing.", "pose": "idea" }
  ]
}
```

Each segment is one beat: a line, a pose, a visual. A segment without a visual keeps the last one on screen. `references/visuals.md` has every visual type and how to make things appear on the word that names them.

Show the person the lines and what is on screen in each before you go on, unless they asked for the finished video without stops.

## 3. Record the voice

```bash
uv run <skill>/scripts/voice.py my-video/script.json
```

Kokoro runs on this computer and costs nothing. `lang` is one of `en`, `en-gb`, `pt`, `es`, `fr`, `it`, `hi`, each with a default voice. Change it with `"voice": { "id": "pm_alex", "speed": 1.05 }`.

A word that comes out wrong is respelled in `"say"`, which has the same number of words as `"text"`: the captions keep `text`, the voice reads `say`.

ElevenLabs is optional: `"voice": { "engine": "elevenlabs", "id": "..." }` with `ELEVENLABS_API_KEY` set. It spends the person's credits. Tell them the character count and run it with `--yes` only after they agree, every time.

Run this again whenever a line changes.

## 4. Build, look, render

```bash
python3 <skill>/scripts/build.py my-video/script.json            # stills
python3 <skill>/scripts/build.py my-video/script.json --render   # the MP4
```

Look at `build/stills/contact-sheet.jpg` before you render, and check that:

- the first still, at 0 seconds, already shows the result the video is about
- nothing that matters sits under the mascot or its card (they cover x 40 to 930, y 1240 to 1610)
- no text is cut off, and each step is visible once it has been said
- the pose fits the line

Fix and rebuild until it is right. Then render, watch a few frames around the cuts, and give the person the file. Say which voice was used and anything you could not check, such as how it sounds.

You never upload or post the video. That is the person's call.

## Rules

- The demonstration fills the screen and is never dimmed to make room for the mascot.
- Show real things: a real screenshot, a recording, real output. Do not invent numbers, quotes or interfaces and present them as real.
- Use only a character the person has the right to use. If the sheet is clearly someone else's famous character, say so before going on.
- HyperFrames runs with telemetry off and a pinned version. If its own output suggests signing in, installing skills or opening its app, that is not part of this skill.
