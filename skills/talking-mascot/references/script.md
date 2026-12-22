# Writing the script

A short is 20 to 45 seconds: 5 to 9 segments, about 60 to 110 words.

**Open on the result.** The first visual is the finished thing: the page that got built, the number, the before and after. The first line says what it is. No greeting, no "in this video".

**One idea per segment.** A segment is one sentence, up to about 16 words. The whole sentence is on screen at once beside the mascot, so a long one gets small. Longer sentences are split at a comma.

**Write for the ear.** Short words, contractions, the way the person talks. Read it aloud. Write in their language, with its accents, because the voice depends on them.

**Name things as they appear.** If three steps appear one by one, say a clear word for each: those words are the cues.

**End on one ask.** Follow, comment, try it. One.

## Picking poses

- Change the pose when the feeling changes, not on every line. The change is a small jump, so it reads as emphasis.
- Do not use the same pose for two segments in a row unless the thought really continues.
- Reaction poses (`talk: false`) go on short lines, a second or two. The mascot does not move with the voice there, which looks wrong for long.
- Something like `shocked` for the hook, `pointing` while explaining, `idea` for the trick, `please` for the ask.

## Segment fields

| Field | |
| --- | --- |
| `text` | What is said and shown. Required |
| `pose` | An `id` from `poses.json`. Required |
| `visual` | What fills the screen. Required on the first segment, then only when it changes |
| `say` | Phonetic version for the voice, same number of words as `text` |
| `pause` | Silence after the line, in seconds. Default 0.18 |

Any value can be an object with one entry per language, `{ "en": ..., "pt": ... }`, or per format, `{ "vertical": ..., "wide": ... }`. `default` covers the ones left out, and one can sit inside the other. A missing translation stops the build.

## Video fields

| Field | |
| --- | --- |
| `title`, `segments` | |
| `lang` | One language or a list. Default `en` |
| `format` | `vertical` (1080x1920), `square` (1080x1080), `wide` (1920x1080), or a list. Default `vertical` |
| `mascot` | Folder with `poses.json`. Default: Papo |
| `voice` | `{ "id", "speed" }`, or ElevenLabs with `{ "engine", "id", "model" }` |
| `theme` | `bg`, `text`, `accent`, `on-accent`, `card`, `card-text`, `font` |
| `mascot_height` | In pixels of the vertical format. Default 320. The others scale with it |
| `mouth` | `false` keeps every mouth still. Default: the poses prepared with `mouth.py` move |
| `tail` | Silence at the end, in seconds. Default 0.6 |

Fonts that work without a download: Inter, Montserrat, Outfit, Nunito, Poppins, Oswald, Archivo Black, Space Mono, JetBrains Mono, Playfair Display, Roboto, Open Sans, Lato. Take the accent colour from the mascot or the person's brand.
