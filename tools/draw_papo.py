#!/usr/bin/env python3
"""Draw Papo, the mascot that ships with the skill, as a 4x3 character sheet.

    python3 tools/draw_papo.py skills/talking-mascot/assets/papo/sheet.svg

Papo is a chat bubble with a body. Every pose is a head tilt, a face and two
arms, so a new pose is one more entry in POSES. Open the SVG in a browser and
screenshot it at 2048x1536 to get sheet.png.
"""
import sys

CELL = 512
COLS = 4
INK = "#3A1420"
RIM = "#B8323A"

DEFS = """
<radialGradient id="skin" cx="38%" cy="22%" r="95%">
  <stop offset="0" stop-color="#FFB08A"/><stop offset=".38" stop-color="#FF7A5C"/>
  <stop offset=".8" stop-color="#F4504E"/><stop offset="1" stop-color="#DB3B49"/>
</radialGradient>
<linearGradient id="gloss" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#fff" stop-opacity=".82"/><stop offset="1" stop-color="#fff" stop-opacity=".06"/>
</linearGradient>
<linearGradient id="mouth" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#5A1026"/><stop offset="1" stop-color="#8E1B38"/>
</linearGradient>
<linearGradient id="lens" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#4B4F7A"/><stop offset=".5" stop-color="#1B1C33"/><stop offset="1" stop-color="#0E0F20"/>
</linearGradient>
<radialGradient id="neck"><stop offset=".55" stop-color="#B3202F" stop-opacity=".6"/><stop offset="1" stop-color="#B3202F" stop-opacity="0"/></radialGradient>
<clipPath id="body"><path d="%BODY%"/></clipPath>
<clipPath id="lids"><ellipse cx="207" cy="184" rx="29.5" ry="36.5"/><ellipse cx="305" cy="184" rx="29.5" ry="36.5"/></clipPath>
<radialGradient id="bulb" cx="40%" cy="35%" r="75%">
  <stop offset="0" stop-color="#FFF6BF"/><stop offset=".6" stop-color="#FFD84A"/><stop offset="1" stop-color="#F7B21B"/>
</radialGradient>
"""

HEAD = ("M256 82 C346 82 398 128 398 200 C398 272 346 312 262 312 "
        "C240 312 222 310 206 305 C190 322 164 333 136 332 C150 318 156 300 153 283 "
        "C127 264 114 236 114 200 C114 128 166 82 256 82 Z")
BODY = "M256 288 C312 288 338 340 338 392 C338 438 304 458 256 458 C208 458 174 438 174 392 C174 340 200 288 256 288 Z"


def eye_open(x, y, look=(0, 0), s=1.0):
    dx, dy = look
    return (f'<ellipse cx="{x}" cy="{y}" rx="{27*s}" ry="{34*s}" fill="#fff" stroke="{INK}" stroke-width="5"/>'
            f'<ellipse cx="{x+dx}" cy="{y+dy}" rx="{16*s}" ry="{21*s}" fill="{INK}"/>'
            f'<circle cx="{x+dx+6*s}" cy="{y+dy-9*s}" r="{6.5*s}" fill="#fff"/>'
            f'<circle cx="{x+dx-5*s}" cy="{y+dy+9*s}" r="{3*s}" fill="#fff" opacity=".8"/>')


def eye_shiny(x, y):
    return (f'<ellipse cx="{x}" cy="{y}" rx="31" ry="38" fill="{INK}"/>'
            f'<circle cx="{x+9}" cy="{y-13}" r="12" fill="#fff"/><circle cx="{x-10}" cy="{y+12}" r="7" fill="#fff"/>'
            f'<circle cx="{x+10}" cy="{y+16}" r="4" fill="#fff" opacity=".8"/>')


def line(d, w=9, color=INK):
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'


def eyes(kind):
    L, R, Y = 207, 305, 184
    if kind == "open":
        return eye_open(L, Y, (3, 0)) + eye_open(R, Y, (-3, 0))
    if kind == "side":
        return eye_open(L, Y, (10, 2)) + eye_open(R, Y, (10, 2))
    if kind == "up":
        return eye_open(L, Y, (8, -11)) + eye_open(R, Y, (8, -11))
    if kind == "wide":
        return "".join(
            f'<ellipse cx="{x}" cy="{Y}" rx="34" ry="42" fill="#fff" stroke="{INK}" stroke-width="5"/>'
            f'<ellipse cx="{x+d}" cy="{Y}" rx="12" ry="15" fill="{INK}"/><circle cx="{x+d+4}" cy="{Y-6}" r="4.5" fill="#fff"/>'
            for x, d in ((L, 3), (R, -3)))
    if kind == "happy":
        return line(f"M{L-26} {Y+10} Q{L} {Y-30} {L+26} {Y+10}", 11) + line(f"M{R-26} {Y+10} Q{R} {Y-30} {R+26} {Y+10}", 11)
    if kind == "closed":
        return line(f"M{L-25} {Y} Q{L} {Y+22} {L+25} {Y}", 10) + line(f"M{R-25} {Y} Q{R} {Y+22} {R+25} {Y}", 10)
    if kind == "squeeze":
        return line(f"M{L-22} {Y-18} L{L+18} {Y} L{L-22} {Y+18}", 10) + line(f"M{R+22} {Y-18} L{R-18} {Y} L{R+22} {Y+18}", 10)
    if kind == "shiny":
        return eye_shiny(L, Y) + eye_shiny(R, Y)
    if kind == "half":
        out = ""
        for x in (L, R):
            out += eye_open(x, Y, (8, 6))
            out += (f'<rect x="{x-32}" y="{Y-40}" width="64" height="41" fill="#F2604F" clip-path="url(#lids)"/>'
                    f'<path d="M{x-27} {Y} A27 34 0 0 1 {x+27} {Y}" fill="none" stroke="{INK}" stroke-width="5"/>'
                    + line(f"M{x-28} {Y} L{x+28} {Y}", 7))
        return out
    if kind == "shades":
        return (f'<path d="M150 158 L362 158 L360 182 C358 218 338 228 310 228 C280 228 268 212 264 188 L248 188 '
                f'C244 212 232 228 202 228 C174 228 154 218 152 182 Z" fill="url(#lens)" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>'
                '<path d="M170 172 L200 172 L178 208 C170 202 168 190 170 172 Z M282 172 L312 172 L290 208 C282 202 280 190 282 172 Z" fill="#fff" opacity=".35"/>')
    raise KeyError(kind)


def brows(kind):
    return {
        None: "",
        "up": line("M180 134 Q206 116 232 130", 8) + line("M280 130 Q306 116 332 134", 8),
        "sad": line("M178 142 Q200 122 230 122", 8) + line("M334 142 Q312 122 282 122", 8),
        "one": line("M180 144 Q206 136 232 144", 8) + line("M280 126 Q308 104 336 124", 8),
        "flat": line("M180 138 L232 142", 8) + line("M280 132 L334 126", 8),
    }[kind]


def mouth(kind):
    if kind == "smile":
        return line("M224 242 Q256 270 288 242", 9)
    if kind == "smirk":
        return line("M232 252 Q268 264 296 238", 9)
    if kind == "flat":
        return line("M232 254 L284 250", 9)
    if kind == "wobble":
        return line("M222 256 Q236 242 250 254 T278 254 T296 248", 8)
    if kind == "frown":
        return line("M226 264 Q256 240 288 264", 9)
    if kind == "small":
        return line("M242 250 Q256 262 270 250", 9)
    if kind == "talk":
        return (f'<path d="M218 236 Q256 246 294 236 Q292 288 256 288 Q220 288 218 236 Z" fill="url(#mouth)" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>'
                '<path d="M233 272 Q256 254 279 272 Q270 285 256 285 Q242 285 233 272 Z" fill="#FF8FA0"/>')
    if kind == "big":
        return (f'<path d="M206 230 Q256 244 306 230 Q306 298 256 298 Q206 298 206 230 Z" fill="url(#mouth)" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>'
                '<path d="M214 235 Q256 247 298 235 L296 248 Q256 258 216 248 Z" fill="#fff"/>'
                '<path d="M226 282 Q256 258 286 282 Q274 295 256 295 Q238 295 226 282 Z" fill="#FF8FA0"/>')
    if kind == "o":
        return (f'<ellipse cx="256" cy="262" rx="24" ry="30" fill="url(#mouth)" stroke="{INK}" stroke-width="6"/>'
                '<ellipse cx="256" cy="279" rx="14" ry="9" fill="#FF8FA0"/>')
    if kind == "cry":
        return (f'<path d="M212 288 Q214 238 256 238 Q298 238 300 288 Q256 272 212 288 Z" fill="url(#mouth)" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>')
    raise KeyError(kind)


def arm(points, hand="ball"):
    """points: shoulder, elbow, hand. Two strokes give the limb a rim."""
    (sx, sy), (ex, ey), (hx, hy) = points
    d = f"M{sx} {sy} Q{ex} {ey} {hx} {hy}"
    out = line(d, 42, RIM)
    if hand == "point":
        fx, fy = hx + 44 * (1 if hx > ex else -1), hy - 6
        out += line(f"M{hx} {hy} L{fx} {fy}", 28, RIM)
    if hand == "up":
        out += line(f"M{hx} {hy} L{hx+4} {hy-46}", 28, RIM)
    if hand == "thumb":
        out += line(f"M{hx} {hy} L{hx+2} {hy-36}", 28, RIM)
    if hand == "open":
        for ox, oy in ((-25, -24), (0, -36), (25, -24)):
            out += line(f"M{hx} {hy} L{hx+ox} {hy+oy}", 28, RIM)
    out += f'<circle cx="{hx}" cy="{hy}" r="31" fill="{RIM}"/>'
    out += line(d, 31, "#FA6554")
    if hand == "point":
        out += line(f"M{hx} {hy} L{fx} {fy}", 17, "#FF7A5F")
    if hand == "up":
        out += line(f"M{hx} {hy} L{hx+4} {hy-46}", 17, "#FF7A5F")
    if hand == "thumb":
        out += line(f"M{hx} {hy} L{hx+2} {hy-36}", 17, "#FF7A5F")
    if hand == "open":
        for ox, oy in ((-25, -24), (0, -36), (25, -24)):
            out += line(f"M{hx} {hy} L{hx+ox} {hy+oy}", 17, "#FF7A5F")
    out += f'<circle cx="{hx}" cy="{hy}" r="25.5" fill="#FF7A5F"/>'
    out += f'<ellipse cx="{hx-7}" cy="{hy-9}" rx="9" ry="6" fill="#fff" opacity=".45"/>'
    return out


def star(x, y, r, color="#FFC933"):
    k = r * .28
    return (f'<path d="M{x} {y-r} L{x+k} {y-k} L{x+r} {y} L{x+k} {y+k} L{x} {y+r} L{x-k} {y+k} L{x-r} {y} L{x-k} {y-k} Z" '
            f'fill="{color}" stroke="{color}" stroke-width="4" stroke-linejoin="round"/>')


def drop(x, y, s=1.0, rot=0):
    return (f'<path transform="translate({x} {y}) rotate({rot}) scale({s})" d="M0 -20 C10 -4 14 4 14 12 A14 14 0 0 1 -14 12 C-14 4 -10 -4 0 -20 Z" '
            'fill="#5CC4FF" stroke="#2B8FD0" stroke-width="4"/>')


FX = {
    None: "",
    "bang": line("M424 66 L416 112", 17, "#FFB31A") + f'<circle cx="412" cy="138" r="9.5" fill="#FFB31A"/>'
            + line("M462 82 L446 124", 17, "#FFB31A") + f'<circle cx="438" cy="149" r="9.5" fill="#FFB31A"/>',
    "question": line("M412 74 Q414 44 440 46 Q466 50 460 76 Q456 92 440 98 L438 112", 14, "#7B5CFF")
                + '<circle cx="436" cy="136" r="9" fill="#7B5CFF"/>',
    "bulb": ('<g transform="translate(424 88)">' + line("M0 -56 L0 -68", 7, "#FFC933") + line("M42 -36 L51 -45", 7, "#FFC933")
             + line("M-42 -36 L-51 -45", 7, "#FFC933") + line("M54 0 L65 0", 7, "#FFC933")
             + '<path d="M0 -42 C24 -42 38 -25 38 -5 C38 12 26 20 20 34 L-20 34 C-26 20 -38 12 -38 -5 C-38 -25 -24 -42 0 -42 Z" fill="url(#bulb)" stroke="#D98C0A" stroke-width="5"/>'
             + '<rect x="-17" y="36" width="34" height="18" rx="6" fill="#8C90A8" stroke="#5C607A" stroke-width="4"/></g>'),
    "party": star(70, 70, 17) + star(448, 60, 21) + star(474, 238, 12, "#7B5CFF") + star(38, 236, 12, "#7B5CFF"),
    "shine": star(430, 92, 20) + star(462, 142, 11) + star(76, 106, 14),
    "heart": ('<path d="M432 128 C392 100 398 66 420 66 C430 66 432 76 432 78 C432 76 436 66 446 66 C468 66 472 100 432 128 Z" '
              'fill="#FF4D7D" stroke="#C9265A" stroke-width="5" stroke-linejoin="round"/>'),
    "tears": drop(82, 170, 1.0, 35) + drop(68, 226, .8, 50) + drop(432, 170, 1.0, -35) + drop(446, 226, .8, -50),
    "sweat": drop(410, 104, 1.1, 12),
    "wave": line("M432 208 Q450 190 446 166", 8, "#FFB31A") + line("M456 220 Q482 192 474 154", 8, "#FFB31A"),
}

LS, RS = (196, 352), (316, 352)  # shoulders
REST_L = ([LS, (142, 376), (150, 424)], "ball")
REST_R = ([RS, (370, 376), (362, 424)], "ball")

# id: tilt, eyes, brows, mouth, left arm, right arm, fx, arms in front of the head
POSES = [
    ("neutral",   0,  "open",   None,   "smile",  REST_L, REST_R, None, False),
    ("hello",     -5, "happy",  "up",   "big",    REST_L, ([RS, (408, 366), (414, 278)], "open"), "wave", False),
    ("pointing",  4,  "side",   "up",   "talk",   REST_L, ([RS, (366, 388), (420, 352)], "point"), None, False),
    ("idea",      -4, "up",     "up",   "talk",   REST_L, ([RS, (400, 376), (410, 262)], "up"), "bulb", False),
    ("hype",      3,  "happy",  "up",   "big",    ([LS, (88, 372), (76, 286)], "ball"), ([RS, (424, 372), (436, 286)], "ball"), "party", False),
    ("shocked",   0,  "wide",   "up",   "o",      ([LS, (96, 366), (132, 276)], "ball"), ([RS, (416, 366), (380, 276)], "ball"), "bang", True),
    ("thinking",  6,  "up",     "one",  "small",  ([LS, (170, 420), (262, 400)], "ball"), ([RS, (392, 400), (318, 312)], "ball"), None, True),
    ("please",    -4, "shiny",  "sad",  "smile",  ([LS, (166, 424), (234, 374)], "ball"), ([RS, (346, 424), (278, 374)], "ball"), "heart", True),
    ("shrug",     -7, "side",   "one",  "smirk",  ([LS, (120, 400), (84, 330)], "open"), ([RS, (392, 400), (428, 330)], "open"), None, False),
    ("cool",      -5, "shades", None,   "smirk",  REST_L, ([RS, (400, 392), (410, 320)], "thumb"), "shine", False),
    ("confused",  8,  "half",   "flat", "wobble", REST_L, ([RS, (424, 372), (392, 262)], "ball"), "question", "right"),
    ("crying",    0,  "squeeze", "sad", "cry",    ([LS, (110, 380), (150, 296)], "ball"), ([RS, (402, 380), (362, 296)], "ball"), "tears", True),
]


def figure(tilt, eye, brow, mth, left, right, fx, front):
    arms = arm(*left) + arm(*right)
    head = f'<g transform="rotate({tilt} 256 290)">'
    head += f'<path d="{HEAD}" fill="url(#skin)" stroke="{RIM}" stroke-width="6" stroke-linejoin="round"/>'
    head += '<path d="M150 168 C158 118 204 98 258 98 C312 98 352 116 364 160 C330 134 300 128 256 130 C212 131 176 142 150 168 Z" fill="url(#gloss)"/>'
    head += '<ellipse cx="160" cy="236" rx="22" ry="14" fill="#FF9FA5" opacity=".75"/><ellipse cx="352" cy="236" rx="22" ry="14" fill="#FF9FA5" opacity=".75"/>'
    head += eyes(eye) + brows(brow) + mouth(mth) + "</g>"
    body = ('<ellipse cx="216" cy="462" rx="36" ry="19" fill="#DB3B49" stroke="' + RIM + '" stroke-width="6"/>'
            '<ellipse cx="296" cy="462" rx="36" ry="19" fill="#DB3B49" stroke="' + RIM + '" stroke-width="6"/>'
            f'<path d="{BODY}" fill="url(#skin)" stroke="{RIM}" stroke-width="6"/>'
            '<ellipse cx="256" cy="398" rx="55" ry="42" fill="#FFE3CF"/>'
            f'<circle cx="230" cy="398" r="9" fill="{RIM}"/><circle cx="256" cy="398" r="9" fill="{RIM}"/><circle cx="282" cy="398" r="9" fill="{RIM}"/>'
            '<ellipse cx="256" cy="304" rx="104" ry="44" fill="url(#neck)" clip-path="url(#body)"/>')
    if front == "right":
        return arm(*left) + body + head + arm(*right) + FX[fx]
    return (body + head + arms if front else arms + body + head) + FX[fx]


def main():
    rows = -(-len(POSES) // COLS)
    w, h = COLS * CELL, rows * CELL
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
           f"<title>Papo, character sheet</title><defs>{DEFS.replace('%BODY%', BODY)}</defs>", f'<rect width="{w}" height="{h}" fill="#fff"/>']
    for i, (pid, *spec) in enumerate(POSES):
        out.append(f'<g id="{pid}" transform="translate({i % COLS * CELL} {i // COLS * CELL})">{figure(*spec)}</g>')
    out.append("</svg>\n")
    with open(sys.argv[1], "w") as f:
        f.write("\n".join(out))


if __name__ == "__main__":
    main()
