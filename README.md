# talking-mascot

Claude Code skill that turns your character sheet into a talking host for short videos. Free voice, lip-bounce, karaoke captions, ready for Shorts, Reels and TikTok.

https://github.com/user-attachments/assets/2fe80df5-30fa-4078-b400-908cc25143a8

*The player starts muted. Turn the volume on.*

You send one image with your character in several poses, and a topic. You get an MP4 with the character presenting it.

## Install

In Claude Code:

```
/plugin install talking-mascot --marketplace gvfirmeza/talking-mascot
```

In other agents that read `SKILL.md`, copy `skills/talking-mascot` into the agent's skills folder.

You need [uv](https://docs.astral.sh/uv/), [Node](https://nodejs.org) 22.19 or newer, and [ffmpeg](https://ffmpeg.org). The first video downloads about 1 GB, mostly the voice engine. After that the voice runs on your computer, no GPU and no account.

## Use

> Here is my mascot (sheet.png). Make a 30-second short about three git commands nobody uses.

No mascot yet? Leave the image out and Papo, the one in the demo, presents it. There is also [a prompt](skills/talking-mascot/references/character-sheet.md) to get a sheet of your own character from an image generator.

Ask for more than one version if you need them:

> Make it in English and Portuguese, vertical for Shorts and wide for YouTube.

## What it does

1. **Cuts the sheet.** Uneven grids are fine, as long as the background is one flat colour or transparent. Light bulbs, tears and exclamation marks stay with their pose.
2. **Writes the script**, one pose and one visual per line, and shows it to you.
3. **Records the voice** with [Kokoro](https://github.com/hexgrad/kokoro), in English, Portuguese, Spanish, French, Italian or Hindi. ElevenLabs works too, with your own key.
4. **Animates.** The mascot jumps when the pose changes, bounces with the volume of the voice and breathes when it stops. If the pose has an open mouth, it can also open and close with the voice. The whole sentence is on screen with the current word highlighted.
5. **Lays it out** as vertical, square or wide, in as many languages as you ask for, from the same script.
6. **Renders** with [HyperFrames](https://github.com/heygen-com/hyperframes). Your screenshots and recordings fill the screen, and each step shows up on the word that names it.

It never posts anything for you.

## Examples

- [Papo intro](examples/papo-intro), the demo above, with its script and visuals
- [A short about HyperFrames](https://youtube.com/shorts/0X-QOQt5iBQ) and [one about Kokoro](https://youtube.com/shorts/KPulO8pZ5vc), both in Portuguese, from the project this skill grew out of

To build the demo yourself:

```bash
uv run skills/talking-mascot/scripts/voice.py examples/papo-intro/script.json
python3 skills/talking-mascot/scripts/build.py examples/papo-intro/script.json --render
```

## Limits

- 2D mascots only, from still poses.
- The mouth follows the volume of the voice, not each sound, and only in poses drawn with it open. It is optional.
- The sound of clips you put on screen is dropped.

## License

The code is [MIT](LICENSE). Papo is [CC0](skills/talking-mascot/assets/papo/LICENSE): use it in your videos, no credit needed. The frog in the YouTube examples belongs to VGT. It is not in this repo and may not be reused.

Kokoro and HyperFrames are Apache-2.0 and are downloaded when you run the skill, not included here.
