#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow", "scipy"]
# ///
"""Optional: let a pose move its mouth with the voice.

    uv run mouth.py mascot/                                draws mascot/mouth-grid.png, to read positions from
    uv run mouth.py mascot/ hello=26,35,54,53 idea=...     a box around each open mouth, in percent of the image:
                                                           left, top, right, bottom
    uv run mouth.py mascot/ --remove idea                  back to a still mouth

Only an open mouth can move. The lower lip is pulled up in steps and the skin below
it stretches, so the drawing stays the person's own. Look at mascot/mouth.png after
every run: rows that look wrong are removed, and that pose works as before.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

STEPS = [0.05, 0.24, 0.43, 0.62, 0.81]  # how open; the pose as drawn is the last step
BACK = (223, 232, 239, 255)


class Unusable(Exception):
    pass


def lab(rgb):
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    xyz = lin @ np.array([[0.4124, 0.2126, 0.0193], [0.3576, 0.7152, 0.1192], [0.1805, 0.0722, 0.9505]])
    f = np.cbrt(xyz / np.array([0.9505, 1, 1.089]) + 1e-6)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def find_mouth(image, box):
    """The mouth inside the box: whatever does not have the colour of the skin around it."""
    h, w = image.shape[:2]
    x0, y0, x1, y1 = (int(round(v / 100 * s)) for v, s in zip(box, (w, h, w, h)))
    if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h) or min(x1 - x0, y1 - y0) < 12:
        raise Unusable("the box is outside the image or too small")
    colours, solid = lab(image[y0:y1, x0:x1, :3]), image[y0:y1, x0:x1, 3] > 0.9
    rim = max(2, (y1 - y0) // 12)
    ring = np.ones(solid.shape, bool)
    ring[rim:-rim, rim:-rim] = False
    skin = colours[ring & solid & (colours[..., 0] > 30)]
    if len(skin) < 20:
        raise Unusable("there is hardly any skin along the edge of the box")
    middle = np.median(skin[:, 1:], 0)
    skin = skin[np.hypot(*(skin[:, 1:] - middle).T) < 18]
    skin = skin[np.random.default_rng(0).choice(len(skin), min(300, len(skin)), replace=False)]

    def off_skin(px):
        return np.sqrt((((px[..., None, :] - skin) * [0.6, 1, 1]) ** 2).sum(-1)).min(-1)

    found = off_skin(colours) > 14
    labels, n = ndimage.label(found)
    if not n:
        raise Unusable("no mouth in the box")
    sizes = ndimage.sum(found, labels, range(1, n + 1))
    found = labels == 1 + int(np.argmax(sizes))
    found = ndimage.binary_fill_holes(ndimage.binary_closing(np.pad(found, 10), iterations=6)[10:-10, 10:-10])
    sides = [name for name, edge in (("left", found[:, 0]), ("top", found[0]), ("right", found[:, -1]), ("bottom", found[-1])) if edge.any()]
    if sides:
        raise Unusable(f"the mouth runs into the {' and '.join(sides)} of the box: move that edge out, away from glasses, hands and the outline of the face")
    if found.sum() < 0.12 * found.size or (found.any(1).sum()) < 6:
        raise Unusable("what is in the box is not an open mouth, or the box is much too large")
    mask = np.zeros((h, w), bool)
    mask[y0:y1, x0:x1] = found
    return mask, off_skin


def lips(image, mask, off_skin):
    """For every column of the mouth: its top, its bottom and where the skin below it ends."""
    h = image.shape[0]
    cols = np.flatnonzero(mask.any(0))
    top = np.array([np.flatnonzero(mask[:, x])[0] for x in cols], float)
    bottom = np.array([np.flatnonzero(mask[:, x])[-1] + 1 for x in cols], float)
    tall = (bottom - top).max()
    colours = lab(image[..., :3])
    # line art: the dark run along the bottom of the mouth is an outline, and it keeps its thickness
    lines = []
    for x, b in zip(cols, bottom.astype(int)):
        up = colours[int(b - 0.4 * tall):b - 2, x][::-1]
        inside = np.sqrt(((up - colours[b - 3, x]) ** 2).sum(-1)) > 16
        lines.append(2 + int(np.argmax(inside)) if inside.any() else tall)
    line = float(np.percentile(lines, 25))
    edge = np.median([colours[b - 3, x, 0] for x, b in zip(cols, bottom.astype(int))])
    drawn = edge < 25 and 3 <= line < 0.14 * tall
    line = line if drawn else 1.5
    ends = []
    for x, b in zip(cols, bottom.astype(int)):
        far = min(h, int(b + 0.4 * tall))
        under = colours[b + 2:far, x]
        # the skin ends at another colour or at the edge of the figure
        below = (off_skin(under) > 14) | (image[b + 2:far, x, 3] < 0.9)
        if drawn:  # or at the outline of the face, which can be close to the skin in tone
            below[:-3] |= np.sqrt(((under[3:] - under[:-3]) ** 2).sum(-1)) > 9
        ends.append(b + 2 + (int(np.argmax(below)) if below.any() else len(below)))
    smooth = lambda v, s: ndimage.gaussian_filter1d(v, s, mode="nearest")
    ends = np.maximum(smooth(ndimage.minimum_filter1d(np.array(ends, float), 5), 1), bottom + 2)
    return cols, smooth(top, 1.2), smooth(bottom, 1.2), ends, line


def pull_up(image, shape, opened):
    cols, top, bottom, ends, line = shape
    h = image.shape[0]
    flat = image.copy()
    flat[..., :3] *= flat[..., 3:]
    out = image.copy()
    for x, t, b, end in zip(cols, top, bottom, ends):
        gap = max(0.0, b - t - 2 * line)
        now = gap * opened
        lift = gap - now
        inner, lip = t + line, b - lift
        ys = np.arange(int(t), min(h, int(end) + 1))
        src = ys.astype(float)
        i = (ys > inner) & (ys < inner + now)
        src[i] = inner + (ys[i] - inner) / max(now, 1e-6) * gap
        i = (ys >= inner + now) & (ys < lip)
        src[i] = ys[i] + lift
        i = (ys >= lip) & (ys <= end)
        src[i] = b + (ys[i] - lip) / max(end - lip, 1e-6) * (end - b)
        for c in range(4):
            out[ys, x, c] = np.interp(src, np.arange(h), flat[:, x, c])
        out[ys, x, :3] = np.clip(out[ys, x, :3] / np.clip(out[ys, x, 3:], 1e-6, 1), 0, 1)
    return out


def picture(array):
    return Image.fromarray((array * 255).round().astype("uint8"))


def text_font(size):
    try:
        return ImageFont.load_default(size)
    except TypeError:
        return ImageFont.load_default()


def tiles(rows, path, height=360):
    """Rows of (label, images) on one sheet."""
    rows = [(label, [im.resize((max(1, round(im.width * height / im.height)), height), Image.LANCZOS) for im in ims]) for label, ims in rows]
    sheet = Image.new("RGBA", (max(sum(im.width + 12 for im in ims) for _, ims in rows) + 12, len(rows) * (height + 40)), BACK)
    draw = ImageDraw.Draw(sheet)
    for n, (label, ims) in enumerate(rows):
        x = 12
        draw.text((x, n * (height + 40) + 6), label, fill="#1c1b22", font=text_font(20))
        for im in ims:
            sheet.alpha_composite(im, (x, n * (height + 40) + 34))
            x += im.width + 12
    sheet.convert("RGB").save(path)


def grid(folder, poses):
    cells = []
    for p in poses:
        im = Image.open(folder / p["file"]).convert("RGBA")
        im = im.resize((round(im.width * 640 / im.height), 640), Image.LANCZOS)
        back = Image.new("RGBA", im.size, BACK)
        back.alpha_composite(im)
        draw = ImageDraw.Draw(back, "RGBA")
        for v in range(5, 100, 5):
            x, y = back.width * v / 100, back.height * v / 100
            tone = (0, 0, 0, 130 if v % 10 == 0 else 50)
            draw.line((x, 0, x, back.height), fill=tone)
            draw.line((0, y, back.width, y), fill=tone)
            if v % 10 == 0:
                draw.text((x + 2, 0), str(v), fill="#000", font=text_font(15))
                draw.text((1, y), str(v), fill="#000", font=text_font(15))
        cells.append((p["id"], [back]))
    pairs = [(" / ".join(c[0] for c in cells[i:i + 3]), [c[1][0] for c in cells[i:i + 3]]) for i in range(0, len(cells), 3)]
    tiles(pairs, folder / "mouth-grid.png", 640)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mascot", type=Path, help="the folder with poses.json")
    ap.add_argument("boxes", nargs="*", metavar="pose=left,top,right,bottom")
    ap.add_argument("--remove", nargs="+", default=[], metavar="pose")
    args = ap.parse_args()
    folder, manifest = args.mascot, json.loads((args.mascot / "poses.json").read_text())
    poses = {p["id"]: p for p in manifest["poses"]}

    boxes = {}
    for item in args.boxes:
        name, _, numbers = item.partition("=")
        try:
            boxes[name] = [float(v) for v in numbers.split(",")]
            assert len(boxes[name]) == 4
        except (ValueError, AssertionError):
            sys.exit(f"error: write {item!r} as pose=left,top,right,bottom")
    for name in [*boxes, *args.remove]:
        if name not in poses:
            sys.exit(f"error: no pose {name!r}. Poses: {', '.join(poses)}")
    if not boxes and not args.remove:
        grid(folder, [p for p in poses.values() if p["talk"]])
        print(f"next: look at {folder / 'mouth-grid.png'} and give a box for each open mouth")
        return

    def clear(name):
        for old in poses[name].pop("mouth", []):
            (folder / old).unlink(missing_ok=True)

    for name in args.remove:
        clear(name)
        print(f"{name}: still mouth")
    rows, failed = [], []
    for name, box in boxes.items():
        clear(name)
        image = np.asarray(Image.open(folder / poses[name]["file"]).convert("RGBA")).astype(float) / 255
        try:
            mask, off_skin = find_mouth(image, box)
        except Unusable as why:
            failed.append(name)
            print(f"{name}: {why}")
            continue
        shape = lips(image, mask, off_skin)
        frames = [picture(pull_up(image, shape, step)) for step in STEPS]
        poses[name]["mouth"] = [f"{name}.mouth-{i}.png" for i in range(len(STEPS))]
        for file, frame in zip(poses[name]["mouth"], frames):
            frame.save(folder / file, optimize=True)
        painted = image.copy()
        painted[mask] = [1, 0, 1, 1]
        rows.append((name, [picture(painted), frames[0], frames[2], frames[4], picture(image)]))
        print(f"{name}: moves")
    (folder / "poses.json").write_text('{"poses": [\n' + ",\n".join("  " + json.dumps(p, ensure_ascii=False) for p in manifest["poses"]) + "\n]}\n")
    if rows:
        tiles(rows, folder / "mouth.png")
        print(f"next: look at {folder / 'mouth.png'}: the mouth that was found, then shut to open")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
