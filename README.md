# talking-mascot

Claude Code skill that turns your character sheet into a talking host for short videos. Free voice, lip-bounce, karaoke captions, ready for Shorts, Reels and TikTok.

<p align="center">
  <a href="examples/papo-intro/papo-intro.mp4"><img src="docs/demo.gif" width="300" alt="Papo, a chat-bubble mascot, presenting a short with karaoke captions" /></a>
</p>

The same video with sound (the player starts muted, so turn the volume on):

https://github.com/user-attachments/assets/e65b6440-697f-4339-917c-db05fbf7ac40

You send one image with your character in several poses, and a topic. You get a 1080x1920 MP4 with the character presenting it.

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

## What it does

1. **Cuts the sheet.** Uneven grids are fine, as long as the background is one flat colour or transparent. Light bulbs, tears and exclamation marks stay with their pose.
2. **Writes the script**, one pose and one visual per line, and shows it to you.
3. **Records the voice** with [Kokoro](https://github.com/hexgrad/kokoro), in English, Portuguese, Spanish, French, Italian or Hindi. ElevenLabs works too, with your own key.
4. **Animates.** The mascot jumps when the pose changes, bounces with the volume of the voice and breathes when it stops. It does not move its lips. The whole sentence is on screen with the current word highlighted.
5. **Renders** with [HyperFrames](https://github.com/heygen-com/hyperframes). Your screenshots and recordings fill the screen, and each step shows up on the word that names it.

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
- Vertical video only.
- The sound of clips you put on screen is dropped.

## License

The code is [MIT](LICENSE). Papo is [CC0](skills/talking-mascot/assets/papo/LICENSE): use it in your videos, no credit needed. The frog in the YouTube examples belongs to VGT. It is not in this repo and may not be reused.

Kokoro and HyperFrames are Apache-2.0 and are downloaded when you run the skill, not included here.
