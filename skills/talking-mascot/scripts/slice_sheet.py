#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow", "scipy"]
# ///
"""Cut a character sheet into transparent poses.

    uv run slice_sheet.py sheet.png mascot/

Works on a plain-colour background or on real transparency, with or without an
even grid. Writes into the output folder:

    pose-01.png ...   one transparent PNG per pose, in reading order
    poses.json        draft manifest: name each pose and mark talk true/false
    contact.png       every pose on a dark background, with its number

Look at contact.png before going on. If something is off:

    --grid 6x3        one pose per cell, for characters made of loose parts
    --tolerance 40    more background removed (lower it if the character is eaten)
    --cut-holes 2,5   remove enclosed background, painted magenta (or "all")
    --rows 2          keep only the first rows (skips a palette or notes below)
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

EIGHT = np.ones((3, 3), int)


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("sheet", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--grid", help="COLSxROWS, e.g. 6x3")
    p.add_argument("--rows", type=int, help="keep only the first N rows of poses")
    p.add_argument("--tolerance", type=float, default=26, help="colour distance still counted as background (default 26)")
    p.add_argument("--min-body", type=float, default=0.3, help="smallest body, as a share of the largest (default 0.3)")
    p.add_argument("--cut-holes", default="", help='"all" or hole numbers from contact.png, e.g. 2,5')
    return p.parse_args()


def background(im, tolerance):
    """Return (foreground mask, enclosed-background labels, backdrop colour or None)."""
    rgba = np.asarray(im.convert("RGBA")).astype(np.float32)
    alpha = rgba[..., 3]
    if (alpha < 16).mean() > 0.05:
        return alpha >= 16, np.zeros(alpha.shape, int), None

    rgb = rgba[..., :3]
    edge = np.concatenate([rgb[:3].reshape(-1, 3), rgb[-3:].reshape(-1, 3), rgb[:, :3].reshape(-1, 3), rgb[:, -3:].reshape(-1, 3)])
    colour = np.median(edge, axis=0)
    off = (np.linalg.norm(edge - colour, axis=1) > tolerance).mean()
    if off > 0.35:
        sys.exit("The background is not a plain colour. Use a sheet on a flat background or with transparency.")

    like_bg = np.linalg.norm(rgb - colour, axis=2) <= tolerance
    lab, _ = ndimage.label(like_bg)
    border = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    outside = np.isin(lab, border[border > 0])
    holes = np.where(outside, 0, lab)
    # smaller than this is a glint, not a hole
    sizes = np.bincount(holes.ravel())
    keep = np.flatnonzero(sizes >= max(40, like_bg.size * 0.00002))
    holes[~np.isin(holes, keep[keep > 0])] = 0
    # number them by rough reading order, so contact.png reads left to right
    ids = [int(h) for h in np.unique(holes) if h]
    at = dict(zip(ids, ndimage.center_of_mass(holes > 0, holes, ids))) if ids else {}
    band = like_bg.shape[0] / 12
    ids.sort(key=lambda h: (at[h][0] // band, at[h][1]))
    renumber = np.zeros(lab.max() + 1, int)
    renumber[ids] = range(1, len(ids) + 1)
    return ~outside, renumber[holes], colour


def soft_cutout(rgb, mask, colour):
    """Alpha for the rim, with the backdrop colour taken back out of it (no halo)."""
    if colour is None:
        return rgb, None
    core = ndimage.binary_erosion(mask, iterations=2)
    if not core.any():
        core = mask
    idx = ndimage.distance_transform_edt(~core, return_distances=False, return_indices=True)
    solid = rgb[idx[0], idx[1]]
    span = solid - colour
    norm = (span ** 2).sum(axis=2)
    a = np.where(norm > 400, ((rgb - colour) * span).sum(axis=2) / np.maximum(norm, 1), 1.0).clip(0, 1)
    # one pixel outside the mask holds the last of the anti-aliasing
    reach = ndimage.binary_dilation(mask, EIGHT)
    alpha = np.where(core, 1.0, np.where(reach, a, 0.0))
    rim = reach & ~core
    out = rgb.copy()
    out[rim] = solid[rim]
    return out, alpha


def find_bodies(lab, areas, boxes, cents, args, shape):
    n = len(areas)
    if args.grid:
        cols, rows = (int(v) for v in args.grid.lower().split("x"))
        ch, cw = shape[0] / rows, shape[1] / cols
        best = {}
        for i in range(n):
            cell = (int(cents[i][0] // ch), int(cents[i][1] // cw))
            if areas[i] > areas.max() * 0.05 and (cell not in best or areas[i] > areas[best[cell]]):
                best[cell] = i
        return [best[c] for c in sorted(best)], [c[0] for c in sorted(best)]

    bodies = [i for i in range(n) if areas[i] >= areas.max() * args.min_body]
    # rows: a body starts a new row when its middle is below the bottom of the row so far
    bodies.sort(key=lambda i: (boxes[i][0].start + boxes[i][0].stop) / 2)
    rows, row, floor = [], [], None
    for i in bodies:
        mid = (boxes[i][0].start + boxes[i][0].stop) / 2
        if floor is not None and mid > floor:
            rows.append(row)
            row, floor = [], None
        row.append(i)
        floor = boxes[i][0].stop if floor is None else min(floor, boxes[i][0].stop)
    rows.append(row)
    order, row_of = [], []
    for r, members in enumerate(rows):
        for i in sorted(members, key=lambda i: cents[i][1]):
            order.append(i)
            row_of.append(r)
    return order, row_of


def attach_extras(lab, areas, bodies, args, shape):
    """Give each loose part ("!!", a light bulb, a floating hand) to the nearest body."""
    owner = {b: b for b in bodies}
    small = [i for i in range(len(areas)) if i not in owner and areas[i] >= max(30, areas.max() * 0.0004)]
    if not small:
        return owner
    label_of_body = np.zeros(len(areas) + 1, int)
    label_of_body[[b + 1 for b in bodies]] = [b + 1 for b in bodies]
    body_map = label_of_body[lab]
    dist, idx = ndimage.distance_transform_edt(body_map == 0, return_indices=True)
    # parts of one effect sit close together, so they move as a group
    mask = np.isin(lab, [i + 1 for i in small])
    groups, count = ndimage.label(ndimage.binary_dilation(mask, EIGHT, iterations=max(4, round(min(shape) * 0.012))))
    cell = None
    if args.grid:
        cols, rows = (int(v) for v in args.grid.lower().split("x"))
        cell = (shape[0] / rows, shape[1] / cols)
    for g in range(1, count + 1):
        where = np.nonzero((groups == g) & mask)
        members = set(np.unique(lab[where]) - 1)
        k = np.argmin(dist[where])
        y, x = where[0][k], where[1][k]
        body = body_map[idx[0][y, x], idx[1][y, x]] - 1
        far = dist[y, x] > min(shape) * 0.12
        if cell:
            cy, cx = where[0].mean() // cell[0], where[1].mean() // cell[1]
            same = [b for b in bodies if tuple(np.array(ndimage.center_of_mass(lab == b + 1)) // cell) == (cy, cx)]
            if same:
                body, far = same[0], False
        if not far:
            owner.update({m: body for m in members})
    return owner


def contact_sheet(poses, out, hole_marks):
    cols = min(6, max(3, round(len(poses) ** 0.5 * 1.3)))
    size, pad = 300, 14
    rows = -(-len(poses) // cols)
    sheet = Image.new("RGB", (cols * size, rows * (size + 30)), "#23263a")
    d = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(20)
    for n, p in enumerate(poses):
        im = Image.open(out / p["file"])
        k = min((size - 2 * pad) / im.width, (size - 2 * pad) / im.height)
        left = hole_marks.get(n)
        if left is not None:
            tint = Image.new("RGBA", im.size, "#ff2bd6")
            im.paste(tint, (0, 0), Image.fromarray(((left > 0) * 255).astype(np.uint8)))
        thumb = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
        x, y = n % cols * size, n // cols * (size + 30)
        ox, oy = x + (size - thumb.width) // 2, y + size - pad - thumb.height
        sheet.paste(thumb, (ox, oy), thumb)
        d.text((x + pad, y + size), p["file"].removesuffix(".png"), fill="#ffffff", font=font)
        if left is not None:
            for num in np.unique(left[left > 0]):
                hy, hx = np.nonzero(left == num)
                d.text((ox + hx.mean() * k, oy + hy.mean() * k), str(num), fill="white", font=font,
                       anchor="mm", stroke_width=3, stroke_fill="#5b0a4c")
    sheet.save(out / "contact.png")


def main():
    args = parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    im = Image.open(args.sheet)
    mask, holes, colour = background(im, args.tolerance)

    hole_count = int(holes.max())
    wanted = set(range(1, hole_count + 1)) if args.cut_holes == "all" else {int(v) for v in args.cut_holes.split(",") if v}
    for num in wanted:
        if not 1 <= num <= hole_count:
            sys.exit(f"There is no hole {num}; contact.png numbers them 1 to {hole_count}.")
    mask &= ~np.isin(holes, list(wanted))

    mask = ndimage.binary_opening(mask, iterations=1)
    lab, n = ndimage.label(mask, EIGHT)
    if n == 0:
        sys.exit("Nothing found on the sheet. Try a lower --tolerance.")
    areas = np.bincount(lab.ravel(), minlength=n + 1)[1:]
    boxes = ndimage.find_objects(lab)
    cents = ndimage.center_of_mass(mask, lab, range(1, n + 1))
    bodies, row_of = find_bodies(lab, areas, boxes, cents, args, mask.shape)
    if args.rows:
        bodies = [b for b, r in zip(bodies, row_of) if r < args.rows]
    owner = attach_extras(lab, areas, bodies, args, mask.shape)

    if colour is None:
        rgba = np.asarray(im.convert("RGBA")).astype(np.float32)
        rgb, alpha = rgba[..., :3], rgba[..., 3] / 255
    else:
        rgb = np.asarray(im.convert("RGB")).astype(np.float32)
        rgb, alpha = soft_cutout(rgb, mask, colour)

    for old in args.out.glob("pose-[0-9]*.png"):
        old.unlink()
    poses, marks = [], {}
    for k, b in enumerate(bodies):
        mine = np.isin(lab, [i + 1 for i, o in owner.items() if o == b])
        reach = ndimage.binary_dilation(mine, EIGHT)
        ys, xs = np.nonzero(reach)
        pad = 4
        by = boxes[b][0]
        tall = by.stop - by.start
        # cut off in a straight line at the bottom, instead of standing on feet
        bust = bool(mine[by.stop - 3].sum() > 0.35 * (boxes[b][1].stop - boxes[b][1].start))
        if bust:  # that line usually carries a strip of floor shadow
            reach[by.stop - max(2, round(tall * 0.02)):] = False
            ys, xs = np.nonzero(reach)
        y0, y1 = max(0, ys.min() - pad), min(mask.shape[0], ys.max() + pad + 1)
        x0, x1 = max(0, xs.min() - pad), min(mask.shape[1], xs.max() + pad + 1)
        a = np.where(reach, alpha, 0)[y0:y1, x0:x1]
        px = np.dstack([rgb[y0:y1, x0:x1], a * 255]).round().clip(0, 255).astype(np.uint8)
        name = f"pose-{k + 1:02d}"
        Image.fromarray(px, "RGBA").save(args.out / f"{name}.png", optimize=True)

        foot = lab[max(by.start, by.stop - tall // 4):by.stop] == b + 1
        fx = np.nonzero(foot)[1]
        # how far the figure reaches sideways next to the caption (its lower part)
        low = np.nonzero(mine[max(0, by.stop - round(tall * 0.72)):by.stop])[1]
        middle = (fx.min() + fx.max()) / 2
        poses.append({
            "id": name, "file": f"{name}.png", "talk": True, "use": "",
            "size": [int(x1 - x0), int(y1 - y0)],
            "body": int(tall),
            "anchor": [int(round(middle - x0)), int((ys.max() + 1 if bust else by.stop) - y0)],
            "reach": [int(round(middle - low.min())), int(round(low.max() - middle))],
            # cut off in a straight line at the bottom, instead of standing on feet
            "bust": bust,
        })
        inside = ndimage.binary_fill_holes(mine)[y0:y1, x0:x1]
        left = np.where(inside & ~np.isin(holes[y0:y1, x0:x1], list(wanted)), holes[y0:y1, x0:x1], 0)
        if left.any():
            marks[k] = left

    manifest = args.out / "poses.json"
    previous = {}
    if manifest.exists():  # a second cut keeps the names already given
        previous = {p["file"]: p for p in json.loads(manifest.read_text())["poses"]}
        if len(previous) != len(poses):
            print(f"note: {len(previous)} poses before, {len(poses)} now, so the old names were dropped")
            previous = {}
    for p in poses:
        p.update({f: previous[p["file"]][f] for f in ("id", "talk", "use") if p["file"] in previous})
    manifest.write_text('{"poses": [\n' + ",\n".join("  " + json.dumps(p, ensure_ascii=False) for p in poses) + "\n]}\n")
    contact_sheet(poses, args.out, marks)

    print(f"{len(poses)} poses -> {args.out}")
    if marks:
        print(f"enclosed background kept, numbered in contact.png: {', '.join(str(h) for left in marks.values() for h in np.unique(left[left > 0]))}")
    print(f"next: look at {args.out / 'contact.png'}, then fill id / talk / use in {manifest}")


if __name__ == "__main__":
    main()
