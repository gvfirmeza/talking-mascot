# Visuals

A visual fills the whole frame. Keep what matters above the mascot:

| Format | Frame | Clear part |
| --- | --- | --- |
| `vertical` | 1080x1920 | y 200 to 1180. Apps draw over the top. TikTok also covers a strip on the right from about y 840 down |
| `square` | 1080x1080 | y 56 to 756 |
| `wide` | 1920x1080 | y 64 to 744. Right of x 1160, down to the bottom |

Paths start at the folder of `script.json`.

| Type | Fields | Use for |
| --- | --- | --- |
| `video` | `src`, `from`, `speed`, `fit` | A screen recording. Its own sound is dropped |
| `image` | `src`, `fit`, `zoom` | A screenshot or photo |
| `html` | `src`, `text` | Anything custom: a chart, a mock terminal, a diagram |
| `steps` | `title`, `items: [{ "text", "cue" }]` | Up to four steps |
| `title` | `text`, `kicker` | One big line. Rarely the best choice for the first segment |

`fit` is `cover` (default, fills and crops) or `contain` (all of it, on the background colour). Landscape recordings are unreadable at phone size with `contain`: crop to the part that matters first, for example `ffmpeg -i in.mp4 -vf "crop=608:1080:300:0" out.mp4`.

A recording rarely suits two shapes. Give each its own: `"src": { "vertical": "phone.mp4", "default": "desktop.mp4" }`. `steps` and `title` rearrange themselves.

## Cues: appear on the word

A cue is a word or phrase from the lines spoken while the visual is up. The element shows up when that word starts.

```json
{ "type": "steps", "title": "Setup", "items": [
  { "text": "Install it", "cue": "install" },
  { "text": "Run it once", "cue": "run" }
] }
```

Case and accents do not matter. `"run#2"` is the second time it is said. `"1.5s"` is a time after the visual appears. If the word is never said, the build stops and lists the words it has.

## HTML visuals

The file is a fragment, not a page: a `<style>`, some markup, maybe a `<script>`. Put everything in one element with a unique id and prefix the CSS with it, since all visuals share the page. The theme is there as `var(--bg)`, `var(--text)`, `var(--accent)`, `var(--card)`.

```html
<style>
  #demo { position: absolute; inset: 0; background: #14161c; color: #fff; }
  #demo .cmd { position: absolute; left: 72px; top: 300px; font: 700 56px "JetBrains Mono"; }
</style>
<div id="demo">
  <div class="cmd">$ npm test</div>
  <img src="result.png" alt="" data-cue="passed" data-in="pop" />
</div>
```

Other formats need their own positions in the same file. The build stops if a file has none:

```css
[data-format="wide"] #demo .cmd { left: 110px; top: 90px; }
```

For several languages, put the words in `script.json` and a `{{name}}` in the HTML, in cues too:

```json
{ "type": "html", "src": "visuals/demo.html", "text": {
  "headline": { "en": "One image.", "pt": "Uma imagem." }, "done": { "en": "passed", "pt": "passou" }
} }
```

```html
<h1>{{headline}}</h1> <img src="result.png" alt="" data-cue="{{done}}" />
```

- `data-cue` makes an element appear on a word. `data-in` is how: `up` (default), `left`, `right`, `pop`, `fade`. The entrance writes the element's `transform`, so position it with `left` and `top`.
- Image paths start at the HTML file.
- For motion, use `onFrame((t, el) => { ... })` in a `<script>`: `t` is seconds since the visual appeared, `el` is the visual. Set styles from `t` alone. `voiceLevel(seconds)` is how loud the voice is at a moment of the whole video, 0 to 1.
- No `setTimeout`, `Date.now()`, unseeded `Math.random()`, CSS animations or network requests. Frames are rendered out of order, so anything that is not computed from `t` will flicker or freeze.
