#!/usr/bin/env python3
"""Turn script.json and the recorded voice into videos, one per language and format.

    python3 build.py my-video/script.json            build and take preview stills
    python3 build.py my-video/script.json --render   build and render the MP4s
    python3 build.py my-video/script.json --lang pt --format wide,square

Needs Node 22.19+ and ffmpeg. Each version gets a folder, build/<lang>/<format>, with
its HyperFrames project and its stills. The MP4s land next to script.json.
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import unicodedata
from pathlib import Path

from variants import formats, languages, resolve, video_name

HYPERFRAMES = "hyperframes@0.10.63"
GSAP = "gsap@3.12.5"
SKILL = Path(__file__).resolve().parent.parent
THEME = {
    "bg": "#F4EFE6", "text": "#1C1B22", "accent": "#F4504E", "on-accent": "#FFFFFF",
    "card": "#FFFFFF", "card-text": "#1C1B22", "accent-ink": None, "font": "Poppins",
}
# floor: where the host stands. In vertical, apps draw their own text below it and buttons
# to the right of the card. mascot: its height. clear: top and height of the part above it
LAYOUT = {
    "vertical": {"size": (1080, 1920), "floor": 1610, "card": (40, 930), "card_height": 250, "mascot": 320, "clear": (200, 980)},
    "square": {"size": (1080, 1080), "floor": 1044, "card": (36, 1044), "card_height": 196, "mascot": 250, "clear": (56, 700)},
    "wide": {"size": (1920, 1080), "floor": 1036, "card": (60, 1160), "card_height": 200, "mascot": 262, "clear": (64, 680)},
}
MAX_WORDS = 16


def fail(message):
    sys.exit(f"error: {message}")


def norm(word):
    plain = unicodedata.normalize("NFD", word.lower())
    return re.sub(r"[^\w]", "", "".join(c for c in plain if not unicodedata.combining(c)))


def esc(text):
    return html.escape(str(text), quote=True)


def find_cue(cue, words, start, where):
    """When a cue happens: "install", "npm install" (its first word), "install#2" or seconds."""
    if isinstance(cue, (int, float)) or re.fullmatch(r"\d+(\.\d+)?s", str(cue)):
        return start + float(str(cue).rstrip("s"))
    phrase, _, nth = str(cue).partition("#")
    want = [norm(w) for w in phrase.split()]
    have = [norm(w["text"]) for w in words]
    hits = [i for i in range(len(have) - len(want) + 1) if have[i:i + len(want)] == want]
    n = int(nth or 1)
    if not want or len(hits) < n:
        fail(f'{where}: the cue "{cue}" is not said while this visual is up. Words: {" ".join(w["text"] for w in words)}')
    return words[hits[n - 1]]["start"]


class Assets:
    def __init__(self, root, out):
        self.root, self.out, self.seen = root, out, {}

    def add(self, src, where):
        path = (self.root / src).resolve()
        if not path.is_file():
            fail(f"{where}: {src} does not exist (paths start at the folder of script.json)")
        if path not in self.seen:
            name = f"{len(self.seen):02d}-{re.sub(r'[^A-Za-z0-9._-]', '_', path.name)}"
            shutil.copy(path, self.out / name)
            self.seen[path] = f"assets/{name}"
        return self.seen[path]


def visual_html(spec, n, start, length, words, assets, shape):
    where = f"visual {n + 1}"
    kind = spec.get("type")
    timing = f'data-start="{start:.3f}" data-duration="{length:.3f}" data-track-index="0"'

    if kind == "video":  # a video is timed itself, so it takes no wrapper
        src = assets.add(spec["src"], where)
        fit = "contain" if spec.get("fit") == "contain" else "cover"
        return (f'      <video id="v{n}" class="clip fill {fit}" {timing} src="{esc(src)}" muted playsinline '
                f'data-media-start="{float(spec.get("from", 0))}" data-playback-rate="{float(spec.get("speed", 1))}"></video>')

    zoom = 0
    if kind == "image":
        src = assets.add(spec["src"], where)
        fit = "contain" if spec.get("fit") == "contain" else "cover"
        zoom = float(spec.get("zoom", 0.04 if fit == "cover" else 0))
        body = f'<img class="fill {fit}" src="{esc(src)}" alt="" />'
    elif kind == "title":
        kicker = f'<div class="kicker">{esc(spec["kicker"])}</div>' if spec.get("kicker") else ""
        body = f'<div class="safe title">{kicker}<div class="headline">{esc(spec["text"])}</div></div>'
    elif kind == "steps":
        items = []
        for i, item in enumerate(spec["items"], 1):
            at = find_cue(item["cue"], words, start, where)
            items.append(f'<li data-at="{at:.3f}" data-in="left"><span class="n">{i}</span><span>{esc(item["text"])}</span></li>')
        head = f'<div class="headline">{esc(spec["title"])}</div>' if spec.get("title") else ""
        body = f'<div class="safe steps">{head}<ol>{"".join(items)}</ol></div>'
    elif kind == "html":
        path = assets.root / spec["src"]
        if not path.is_file():
            fail(f"{where}: {spec['src']} does not exist")
        body = path.read_text()
        if shape != "vertical" and "data-format" not in body:
            fail(f"""{where}: {spec['src']} is only laid out for vertical. Add CSS under [data-format="{shape}"], or give "src" one file per format.""")
        texts = spec.get("text") or {}

        def put(m):
            if m[1] not in texts:
                fail(f"""{where}: {spec['src']} uses {m[0]}, which is not in the "text" of the visual""")
            return esc(texts[m[1]]).replace("\n", "<br />")
        body = re.sub(r"\{\{(\w+)\}\}", put, body)
        body = re.sub(r'data-cue="([^"]*)"',
                      lambda m: f'data-at="{find_cue(html.unescape(m[1]), words, start, where):.3f}"', body)
        body = re.sub(r'(\s(?:src|href|poster)=")(?!https?:|data:|#|assets/)([^"]+)"',
                      lambda m: f'{m[1]}{assets.add(str(Path(spec["src"]).parent / m[2]), where)}"', body)
        body = re.sub(r"url\((['\"]?)(?!https?:|data:|#|assets/)([^'\")]+)\1\)",
                      lambda m: f"url({assets.add(str(Path(spec['src']).parent / m[2]), where)})", body)
        # inline scripts share one page: keep their names apart and tie each to its visual
        body = re.sub(r"(<script>)(.*?)(</script>)", lambda m: "<script>\n(() => {\nconst onFrame = (fn) => onFrameOf(\"v%d\", fn);%s})();\n</script>" % (n, m[2]), body, flags=re.S)
    else:
        fail(f"{where}: unknown type {kind!r}. Use image, video, html, title or steps.")
    return (f'      <section id="v{n}" class="clip visual" {timing}><div class="inner" data-zoom="{zoom}">\n{body}\n      </div></section>')


def split_pages(words):
    """One sentence per page. A long one is split at the comma nearest its middle."""
    pages, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r"[.!?…][\"'”’)]*$", w["text"]) and (len(cur) > 1 or len(words) == 1):
            pages.append(cur)
            cur = []
    if cur:
        if pages and len(cur) == 1:
            pages[-1] += cur
        else:
            pages.append(cur)
    out = []
    while pages:
        page = pages.pop(0)
        if len(page) <= MAX_WORDS:
            out.append(page)
            continue
        mid = len(page) / 2
        commas = [i + 1 for i, w in enumerate(page[:-1]) if re.search(r"[,;:]$", w["text"]) and 3 <= i + 1 <= len(page) - 3]
        cut = min(commas or [round(mid)], key=lambda i: abs(i - mid))
        pages[:0] = [page[:cut], page[cut:]]
    return out


def captions_html(segments, duration):
    pages = [p for s in segments for p in split_pages(s["words"])]
    starts = [0.0] + [max(0, p[0]["start"] - 0.08) for p in pages[1:]] + [duration + 1]
    out = []
    for i, page in enumerate(pages):
        spans = " ".join(f'<span class="word" data-s="{w["start"]}" data-e="{max(w["end"], w["start"] + 0.08):.3f}">{esc(w["text"])}</span>' for w in page)
        out.append(f'          <div class="page" data-from="{starts[i]:.3f}" data-to="{starts[i + 1]:.3f}"><p>{spans}</p></div>')
    return "\n".join(out)


def contrast(a, b):
    def lum(c):
        c = c.lstrip("#")
        c = "".join(x * 2 for x in c) if len(c) == 3 else c
        v = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def readable(colour, on):
    """The accent, darkened or lightened until it reads as text on the card."""
    c = colour.lstrip("#")
    c = "".join(x * 2 for x in c) if len(c) == 3 else c
    rgb = [int(c[i:i + 2], 16) for i in (0, 2, 4)]
    target = 0 if contrast("#000", on) > contrast("#fff", on) else 255
    for step in range(21):
        mix = "#" + "".join(f"{round(v + (target - v) * step / 20):02x}" for v in rgb)
        if contrast(mix, on) >= 4.5:
            return mix
    return mix


def gsap_file():
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "talking-mascot"
    target = cache / f"{GSAP}.min.js"
    if not target.exists():
        cache.mkdir(parents=True, exist_ok=True)
        name = subprocess.run(["npm", "pack", GSAP, "--silent"], cwd=cache, check=True, capture_output=True, text=True).stdout.split()[-1]
        with tarfile.open(cache / name) as tar:
            target.write_bytes(tar.extractfile("package/dist/gsap.min.js").read())
        (cache / name).unlink()
    return target


def hyperframes(*args, **run):
    env = {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1", "HYPERFRAMES_SKIP_SKILLS": "1"}
    return subprocess.run(["npx", "-y", HYPERFRAMES, *map(str, args)], env=env, **run)


def check(video):
    """Load the page once and stop on script errors, which would otherwise render as a blank host."""
    done = hyperframes("check", video, "--json", capture_output=True, text=True)
    try:
        report = json.loads(done.stdout[done.stdout.index("{"):])
    except ValueError:
        fail(f"HyperFrames could not check the video:\n{(done.stderr or done.stdout)[-1500:]}")
    errors = [f"{f['code']}: {f['message']}" for part in ("lint", "runtime", "layout", "audio")
              for f in report.get(part, {}).get("findings", []) if f["severity"] == "error"]
    if report.get("runtime", {}).get("errorCount"):
        fail("the page has script errors:\n  " + "\n  ".join(errors))
    for e in errors:
        print(f"warning: {e}")


def build(root, script, lang, shape):
    script, layout = resolve(script, lang, shape), LAYOUT[shape]
    voice = root / "build" / lang
    timing_path = voice / "timing.json"
    if not timing_path.exists():
        fail(f"no voice in {lang} yet: run voice.py first")
    timing = json.loads(timing_path.read_text())
    specs, segments = script["segments"], timing["segments"]
    said = [" ".join(w["text"] for w in s["words"]) for s in segments]
    wrote = [unicodedata.normalize("NFC", " ".join(s["text"].split())) for s in specs]
    if said != wrote:
        fail(f"the {lang} text changed since the voice was made: run voice.py again")
    duration = timing["duration"]

    mascot_dir = root / script["mascot"] if script.get("mascot") else SKILL / "assets" / "papo"
    if not (mascot_dir / "poses.json").exists():
        fail(f"no poses.json in {mascot_dir}: run slice_sheet.py first")
    poses = {p["id"]: p for p in json.loads((mascot_dir / "poses.json").read_text())["poses"]}
    used = []
    for n, s in enumerate(specs, 1):
        if s.get("pose") not in poses:
            fail(f"segment {n}: no pose {s.get('pose')!r}. Poses: {', '.join(poses)}")
        if s["pose"] not in used:
            used.append(s["pose"])

    video = voice / shape / "video"
    shutil.rmtree(video, ignore_errors=True)
    (video / "assets").mkdir(parents=True)
    assets = Assets(root, video / "assets")

    # visuals: one that is left out keeps the previous one on screen
    if not specs[0].get("visual"):
        fail("segment 1 needs a visual: the result has to be on screen in the first second")
    groups = []
    for spec, seg in zip(specs, segments):
        if spec.get("visual"):
            groups.append([spec["visual"], seg["start"], []])
        groups[-1][2].extend(seg["words"])
    ends = [g[1] for g in groups[1:]] + [duration]
    visuals = [visual_html(g[0], n, g[1], end - g[1], g[2], assets, shape) for n, (g, end) in enumerate(zip(groups, ends))]

    # every pose keeps the size it has on the sheet and stands on the same spot
    bodies = sorted(p["body"] for p in poses.values())
    k = float(script.get("mascot_height", 320)) / 320 * layout["mascot"] / bodies[len(bodies) // 2]
    left = max(poses[u]["reach"][0] for u in used) * k
    right = max(poses[u]["reach"][1] for u in used) * k
    widest = layout["mascot"] * 1.25
    if left + right > widest:
        k, left, right = (v * widest / (left + right) for v in (k, left, right))
    (card_left, card_right), floor = layout["card"], layout["floor"]
    x = card_left + 22 + left
    text_left = x + right + 22
    images = []
    for u in used:
        p = poses[u]
        # from a shut mouth to the pose as drawn, for poses that went through mouth.py
        moving = p.get("mouth", []) if p["talk"] and script.get("mouth", True) else []
        for level, file in enumerate([*moving, p["file"]]):
            shutil.copy(mascot_dir / file, video / "assets" / f"pose-{u}-{level}.png")
            images.append(f'          <img data-pose="{esc(u)}" src="assets/pose-{esc(u)}-{level}.png" alt="" style="left:{-p["anchor"][0] * k:.1f}px;'
                          f'top:{-p["anchor"][1] * k:.1f}px;width:{p["size"][0] * k:.1f}px;height:{p["size"][1] * k:.1f}px" />')

    theme = {**THEME, **script.get("theme", {})}
    theme["accent-ink"] = theme["accent-ink"] or readable(theme["accent"], theme["card"])
    host = {"--base": f"{floor - 12}px", "--card-top": f"{floor - layout['card_height']}px", "--card-height": f"{layout['card_height']}px",
            "--card-left": f"{card_left}px", "--card-width": f"{card_right - card_left}px",
            "--mascot-x": f"{x:.1f}px", "--text-left": f"{text_left:.1f}px", "--text-width": f"{card_right - 34 - text_left:.1f}px"}
    if sum(bool(poses[u].get("bust")) for u in used) * 2 > len(used):
        host["--base"] = f"{floor}px"  # a cut-off body sits flush with the card's edge

    shutil.copy(voice / "voice.wav", video / "assets" / "voice.wav")
    shutil.copy(gsap_file(), video / "assets" / "gsap.min.js")
    shutil.copy(SKILL / "template" / "stage.js", video / "assets" / "stage.js")
    data = {"fps": timing["fps"], "duration": duration, "loudness": timing["loudness"],
            "pose": {u: {"talk": bool(poses[u]["talk"])} for u in used},
            "beats": [{"start": 0 if i == 0 else s["start"], "pose": spec["pose"]} for i, (spec, s) in enumerate(zip(specs, segments))]}
    fill = {
        "lang": esc(lang), "format": shape, "width": str(layout["size"][0]), "height": str(layout["size"][1]),
        "clear_top": str(layout["clear"][0]), "clear_height": str(layout["clear"][1]),
        "title": esc(script.get("title", root.name)), "duration": f"{duration:.3f}",
        "theme": "\n        ".join(f"--{key}: {value if key != 'font' else json.dumps(value)};" for key, value in theme.items()),
        "css": (SKILL / "template" / "stage.css").read_text().rstrip(),
        "visuals": "\n".join(visuals), "poses": "\n".join(images), "captions": captions_html(segments, duration),
        "host": ";".join(f"{a}:{b}" for a, b in host.items()), "data": json.dumps(data).replace("</", "<\\/"),
    }
    page = re.sub(r"\{\{(\w+)\}\}", lambda m: fill[m[1]], (SKILL / "template" / "index.html").read_text())
    (video / "index.html").write_text(page)
    (video / "hyperframes.json").write_text('{"name": "talking-mascot"}\n')

    # one still per beat, taken where the sentence and its cues have landed
    cue_times = sorted(float(v) for v in re.findall(r'data-at="([\d.]+)"', "".join(visuals)))
    stills = [0.0]
    for i, s in enumerate(segments):
        end = s["end"] - 0.15
        stills.append(round(max([(s["start"] + end) / 2] + [c + 0.5 for c in cue_times if s["start"] <= c and c + 0.5 < end]), 2))
    return video, stills, duration


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script", type=Path)
    ap.add_argument("--lang", help="only these languages, such as pt or en,pt")
    ap.add_argument("--format", help="these formats instead of the ones in script.json: vertical, square, wide")
    ap.add_argument("--render", action="store_true", help="render the MP4s instead of preview stills")
    ap.add_argument("--draft", action="store_true", help="with --render: faster, lower quality")
    ap.add_argument("--no-stills", action="store_true", help="only write the HyperFrames project")
    args = ap.parse_args()
    root = args.script.resolve().parent
    script = json.loads(args.script.read_text())
    todo = [(lang, shape) for lang in languages(script, args.lang) for shape in formats(script, args.format)]
    # build them all first, so a mistake in the last one shows before the first long render
    built = [(lang, shape, *build(root, script, lang, shape)) for lang, shape in todo]
    for lang, shape, video, stills, duration in built:
        print(f"built {lang} {shape}, {duration:.1f}s -> {video}", flush=True)
        if args.no_stills and not args.render:
            continue
        check(video)
        if args.render:
            out = root / video_name(root.name, script, lang, shape)
            out.unlink(missing_ok=True)
            done = hyperframes("render", video, "--output", out, "--fps", 30, "--quality", "draft" if args.draft else "delivery")
            if done.returncode or not out.exists():
                fail("the render failed, see above")
            print(f"rendered -> {out}", flush=True)
        else:
            out = video.parent / "stills"
            if hyperframes("snapshot", video, "--at", ",".join(map(str, stills)), "--no-end", "--output", out).returncode:
                fail("the preview failed, see above")
            print(f"next: look at {out / 'contact-sheet.jpg'}", flush=True)


if __name__ == "__main__":
    main()
