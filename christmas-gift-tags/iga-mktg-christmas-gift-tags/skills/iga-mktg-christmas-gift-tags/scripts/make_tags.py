#!/usr/bin/env python3
"""Make printable Christmas gift tags (9 to a sheet). Standard library only.

Examples
  python3 make_tags.py --style color --out tags-color.html
  python3 make_tags.py --style reindeer --name "Maya|Uncle Joe" --name "Sam" --from "Santa" --out tags.html
  python3 make_tags.py --style bw --names-file list.csv --out tags.html --pdf
"""
import argparse, base64, csv, html, math, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FONT = HERE.parent / "assets" / "fonts" / "Limelight-Regular.ttf"
STYLES = {
    "express": ("color", "Night Express"),
    "ornament": ("color", "Glow Ornament"),
    "tree": ("color", "Sunburst Tree"),
    "clock": ("bw", "Station Clock"),
    "reindeer": ("bw", "Deco Reindeer"),
    "snowflake": ("bw", "Fan Snowflake"),
}
PAPER = {"letter": (8.5, 11.0), "a4": (8.27, 11.69)}
W, H = 225, 325            # tag size, in hundredths of an inch
PLUM, COPPER, COPPER_L = "#1A1018", "#C66538", "#E8956D"
TEAL, TEAL_L, CREAM, INK = "#3C887E", "#5FB8A8", "#F5FFC6", "#1A1018"
CX = W / 2


def polar(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.sin(a), cy - r * math.cos(a)


def line(x1, y1, x2, y2, extra=""):
    return f'<path d="M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}" {extra}/>'


def circ(x, y, r, extra=""):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" {extra}/>'


def mirror(s):
    """The shape plus its mirror image across the middle of the tag."""
    return s + f'<g transform="translate({W} 0) scale(-1 1)">{s}</g>'


def glow(gid, color, strength):
    return (f'<radialGradient id="{gid}"><stop offset="0" stop-color="{color}" stop-opacity="{strength}"/>'
            f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient>')


def star(cx, cy, r, inner=0.2, points=4):
    p = []
    for i in range(points * 2):
        x, y = polar(cx, cy, r if i % 2 == 0 else r * inner, i * 180 / points)
        p.append(f"{x:.1f} {y:.1f}")
    return "M" + "L".join(p) + "Z"


PANEL = "M34 9H191L216 34V204H9V34Z"   # art panel, inside a white border that saves ink


def dark_panel(u, body, spots):
    defs = "".join(glow(f"{u}{i}", c, s) for i, (x, y, r, c, s) in enumerate(spots))
    glows = "".join(circ(x, y, r, f'fill="url(#{u}{i})"') for i, (x, y, r, c, s) in enumerate(spots))
    return (f'<defs>{defs}<clipPath id="{u}c"><path d="{PANEL}"/></clipPath></defs>'
            f'<path d="{PANEL}" fill="{PLUM}"/><g clip-path="url(#{u}c)">{glows}{body}</g>'
            f'<path d="M36 14H189L211 36V199H14V36Z" fill="none" stroke="{COPPER_L}" stroke-width=".9"/>')


def art_express(u):
    rays = "".join(line(*polar(CX, 128, 62, d), *polar(CX, 128, 190, d),
                        f'stroke="{COPPER if i % 2 else TEAL}" stroke-width="1.1" opacity=".55"')
                   for i, d in enumerate(range(-84, 85, 12)))
    snow = "".join(circ(x, y, r, f'fill="{CREAM}" opacity=".85"') for x, y, r in
                   [(31, 62, 1.6), (47, 96, 1.2), (28, 128, 1.4), (60, 48, 1.2), (165, 50, 1.6), (194, 74, 1.2),
                    (181, 108, 1.5), (199, 140, 1.3), (39, 160, 1.5), (188, 168, 1.6), (84, 36, 1.1), (143, 38, 1.2)])
    shell = "M70 178V116C70 80 88 58 112.5 58S155 80 155 116V178Z"
    side = mirror(f'<path d="M78 172V120C78 96 88 77 105 70V172Z" fill="{TEAL}"/>'
                  f'<path d="M83 108C85 94 91 85 102 80V103Z" fill="{CREAM}"/>'
                  f'<path d="M78 150L105 162V168L78 156ZM78 138L105 150V156L78 144Z" fill="{COPPER_L}"/>'
                  f'<path d="M70 178H112.5V192H58Z" fill="{COPPER}"/>'
                  f'<path d="M80 178L72 192M91 178L86 192M102 178L100 192" stroke="{PLUM}" stroke-width="1.6"/>'
                  f'<path d="M78 192L66 205M60 195.5H112.5" stroke="{CREAM}" stroke-width="2" fill="none"/>')
    wreath = (circ(CX, 128, 19, f'fill="{CREAM}" stroke="#1F5A50" stroke-width="9"')
              + circ(CX, 128, 9, 'fill="#fff"'))
    leaves = "".join(line(*polar(CX, 128, 15.5, d), *polar(CX, 128, 24, d + 14),
                          f'stroke="{TEAL_L}" stroke-width="1.6"') for d in range(0, 360, 20))
    berries = "".join(circ(*polar(CX, 128, 19.5, d), 2.2, f'fill="{COPPER_L}"') for d in range(0, 360, 60) if d != 180)
    bow = (f'<path d="M112.5 149L97 140V158ZM112.5 149L128 140V158Z" fill="{COPPER}"/>'
           f'<path d="M111 150L103 168H109L112.5 155L116 168H122L114 150Z" fill="{COPPER}"/>'
           + circ(CX, 149, 3.4, f'fill="{COPPER_L}"'))
    body = (rays + snow + f'<path d="{shell}" fill="#0f2f2c" stroke="{TEAL_L}" stroke-width="2"/>' + side
            + line(CX, 59, CX, 106, f'stroke="{COPPER_L}" stroke-width="3"')
            + circ(CX, 128, 48, f'fill="url(#{u}2)"') + wreath + leaves + berries + bow)
    return dark_panel(u, body, [(CX, 125, 120, COPPER, .75), (200, 200, 90, TEAL, .5), (CX, 128, 48, CREAM, .75)])


def art_ornament(u):
    cy, r = 124, 46
    fans = "".join(f'<path d="M{CX} {cy + r}L{polar(CX, cy + r, 100, d)[0]:.1f} {polar(CX, cy + r, 100, d)[1]:.1f}" '
                   f'stroke="{COPPER_L}" stroke-width="1.3"/>' for d in range(-60, 61, 12))
    arcs = "".join(circ(CX, cy + r, q, f'fill="none" stroke="{c}" stroke-width="{w}"')
                   for q, c, w in [(26, CREAM, 2), (50, COPPER_L, 2.4), (74, CREAM, 2)])
    sparks = "".join(f'<path d="{star(x, y, q)}" fill="{CREAM}"/>' for x, y, q in
                     [(40, 74, 7), (185, 92, 8), (50, 166, 5), (176, 172, 6), (168, 46, 4), (56, 44, 4)])
    body = (sparks + line(CX, 18, CX, 66, f'stroke="{CREAM}" stroke-width="1.2"')
            + f'<clipPath id="{u}b">{circ(CX, cy, r)}</clipPath>'
            + circ(CX, cy, r, f'fill="{TEAL}"') + f'<g clip-path="url(#{u}b)">{fans}'
            + circ(CX, cy + r, 25, f'fill="{COPPER}"') + arcs + '</g>'
            + circ(CX, cy, r, f'fill="none" stroke="{CREAM}" stroke-width="2"')
            + f'<path d="M102 80V73H106V68H119V73H123V80Z" fill="{COPPER_L}"/>')
    return dark_panel(u, body, [(CX, cy, 92, TEAL_L, .75), (30, 30, 95, COPPER, .6), (196, 200, 85, COPPER, .45)])


def art_tree(u):
    sx, sy = CX, 58
    rays = "".join(line(*polar(sx, sy, 20, d), *polar(sx, sy, 38 if i % 2 else 50, d),
                        f'stroke="{COPPER}" stroke-width="1.3" stroke-linecap="round"')
                   for i, d in enumerate(range(-120, 121, 15)) if abs(d) > 14)
    tiers = [(70, 100, 24, TEAL), (92, 129, 38, "#2C6F66"), (117, 158, 52, TEAL), (144, 188, 66, "#2C6F66")]
    body = "".join(f'<path d="M{CX} {t - 4}L{CX + w} {b}H{CX - w}Z" fill="{c}"/>'
                   + "".join(line(CX, t, CX + w * f, b - 1, f'stroke="{CREAM}" stroke-width=".9" opacity=".8"')
                             for f in (-.6, -.3, 0, .3, .6))
                   + line(CX - w, b, CX + w, b, f'stroke="{COPPER_L}" stroke-width="2.4" stroke-linecap="round"')
                   for t, b, w, c in reversed(tiers))
    balls = "".join(circ(CX + s * w, b + 4, 3, f'fill="{COPPER}"') for t, b, w, c in tiers for s in (-1, 1))
    trunk = f'<path d="M105 188H120V194H126V200H99V194H105Z" fill="{COPPER}"/>'
    return (f'<defs>{glow(u + "g", COPPER_L, .6)}</defs>' + circ(sx, sy, 56, f'fill="url(#{u}g)"') + rays + trunk
            + body + balls + f'<path d="{star(sx, sy, 17, .42, 5)}" fill="{COPPER}"/>'
            + f'<path d="M36 12H189L213 36V204H12V36Z" fill="none" stroke="{TEAL}" stroke-width="1.6"/>')


def bw_frame():
    return (f'<path d="M36 12H189L213 36V204H12V36Z"/>'
            + mirror('<path d="M12 186H18V198H30V204M18 204V198"/>'))


def art_clock(u):
    cy = 122
    ticks = "".join(line(*polar(CX, cy, 43 if i % 3 else 38, i * 30), *polar(CX, cy, 49, i * 30),
                         f'stroke-width="{1.4 if i % 3 else 3}"') for i in range(12))
    leaf = "M88 178Q83 172 77 175Q75 168 67 170Q63 164 54 168Q58 174 55 180Q63 180 67 186Q73 182 79 185Q82 179 88 178ZM60 173L86 178"
    body = (line(CX, 28, CX, 50) + mirror('<path d="M112.5 50H104V56H96V62H88V68"/>')
            + circ(CX, cy, 58) + circ(CX, cy, 54) + ticks
            + line(*polar(CX, cy, 7, 150), *polar(CX, cy, 35, -30), 'stroke-width="2.2"')
            + line(*polar(CX, cy, 6, 177), *polar(CX, cy, 24, -3), 'stroke-width="3"')
            + circ(CX, cy, 3.6, 'fill="#fff"')
            + mirror(f'<path d="{leaf}" fill="#fff"/>')
            + "".join(circ(x, y, 4.6, 'fill="#fff"') for x, y in [(105, 182), (120, 182), (CX, 174)])
            + mirror(f'<path d="{star(38, 62, 7)}"/><path d="{star(34, 128, 5)}"/>'))
    return line_art(bw_frame() + body)


def art_reindeer(u):
    antler = ('<path d="M103 104V88L88 74V44M88 62L74 50V38M88 80L66 68L50 52V40M66 68L46 68"/>'
              '<path d="M46 68V80"/><path d="M50 40V34M74 38V32M88 44V36"/>'
              + circ(46, 87, 7) + '<path d="M39.5 87H52.5"/>')
    ear = '<path d="M96 114L70 104L76 118L96 126ZM78 110L93 119"/>'
    head = '<path d="M112.5 102H101L94 114V130L102 152V164L107 172H112.5"/>'
    face = circ(103, 131, 3, f'fill="{INK}"') + '<path d="M112.5 108L104 118"/>'
    scarf = '<path d="M112.5 180H90L84 188L90 196H112.5M97 180V196M104.5 180V196"/>'
    neck = '<path d="M103 169V180"/>'
    body = (mirror(antler + ear + head + face + neck + scarf)
            + circ(CX, 160, 7, f'fill="#fff" stroke-width="1.8"') + circ(CX + 2.3, 157.7, 1.5)
            + mirror(f'<path d="{star(38, 112, 7)}"/><path d="{star(56, 150, 9)}"/><path d="{star(34, 172, 5)}"/>'))
    return line_art(bw_frame() + body)


def art_snowflake(u):
    cy = 120
    arm = (f'<path d="M{CX} {cy - 13}V{cy - 68}"/>'
           + "".join(f'<path d="M{CX - w} {cy - y - w * .6:.1f}L{CX} {cy - y}L{CX + w} {cy - y - w * .6:.1f}"/>'
                     for y, w in [(30, 13), (40, 13), (50, 9)])
           + f'<path d="{star(CX, cy - 68, 5, .35)}" fill="#fff"/>')
    fan = "".join(line(*polar(CX, cy, 17, d), *polar(CX, cy, 28, d)) for d in (22, 30, 38))
    x1, y1 = polar(CX, cy, 28, 18)
    x2, y2 = polar(CX, cy, 28, 42)
    fan += f'<path d="M{x1:.1f} {y1:.1f}A28 28 0 0 1 {x2:.1f} {y2:.1f}"/>'
    body = "".join(f'<g transform="rotate({a} {CX} {cy})">{arm}{fan}</g>' for a in range(0, 360, 60))
    hexa = "M" + "L".join("%.1f %.1f" % polar(CX, cy, 13, a) for a in range(0, 360, 60)) + "Z"
    dots = mirror(circ(34, 64, 2.4) + circ(46, 48, 1.6) + circ(32, 172, 2.4) + circ(50, 188, 1.6))
    return line_art(bw_frame() + body + f'<path d="{hexa}"/>' + circ(CX, cy, 5) + dots)


def line_art(body):
    return f'<g fill="none" stroke="{INK}" stroke-width="1.25" stroke-linejoin="round" stroke-linecap="round">{body}</g>'


ART = {"express": art_express, "ornament": art_ornament, "tree": art_tree,
       "clock": art_clock, "reindeer": art_reindeer, "snowflake": art_snowflake}


def split_name(s):
    """Long names go on two lines, split at the space nearest the middle."""
    spaces = [i for i, c in enumerate(s) if c == " "]
    if len(s) <= 18 or not spaces:
        return [s]
    i = min(spaces, key=lambda p: abs(p - len(s) / 2))
    return [s[:i], s[i + 1:]]


def tag(style, to="", frm="", greeting="Merry Christmas", uid="t0", k=0.01, unit="in"):
    """One tag as HTML. k scales hundredths of an inch into `unit`."""
    u = lambda v: f"{v * k:.4g}{unit}"
    color = STYLES[style][0] == "color"
    accent = "#A34D25" if color else INK
    rule = TEAL if color else INK
    def fit(text, size, width):          # shrink long text so it stays on the tag
        return min(size, width / (0.62 * max(len(text), 1)))
    def text(s, x, y, w, size, col, align="left"):
        return (f'<div style="position:absolute;left:{u(x)};top:{u(y - size)};width:{u(w)};height:{u(size * 1.2)};'
                f'line-height:{u(size * 1.2)};font-size:{u(size)};color:{col};text-align:{align};'
                f'white-space:nowrap">{html.escape(s)}</div>')
    parts = [text(greeting, 12, 233, 201, fit(greeting, 19, 190), accent, "center")]
    for label, value, y in (("To", to, 268), ("From", frm, 302)):
        parts.append(text(label, 18, y, 46, 13, INK))
        if value:
            lines = split_name(value)
            size = min(fit(v, 17 if len(lines) == 1 else 12.5, 138) for v in lines)
            for i, v in enumerate(reversed(lines)):
                parts.append(text(v, 66, y - 1 - i * size * 1.08, 142, size, INK))
    svg = (f'<svg viewBox="0 0 {W} {H}" aria-hidden="true" style="position:absolute;left:0;top:0;width:{u(W)};height:{u(H)}">'
           f'{ART[style](uid)}'
           + circ(CX, 21, 10, f'fill="#fff" stroke="{rule}" stroke-width="1"')
           + f'<path d="M62 271H208M62 305H208" stroke="{rule}" stroke-width="1"/>'
           f'<path d="M29 .5H196L224.5 29V324.5H.5V29Z" fill="none" stroke="#8a8a8a" stroke-width=".7" stroke-dasharray="4 3"/></svg>')
    return (f'<div style="position:relative;width:{u(W)};height:{u(H)};'
            f'font-family:Limelight,Georgia,serif">{svg}{"".join(parts)}</div>')


def sheet(tags, paper="letter", k=0.01, unit="in"):
    """One page of up to nine tags."""
    pw, ph = PAPER[paper]
    s = k * 100
    gap = 0.2 * s
    return (f'<div class="sheet" style="width:{pw * s:.4g}{unit};height:{ph * s:.4g}{unit};box-sizing:border-box;'
            f'background:#fff;display:grid;grid-template-columns:repeat(3,{W * k:.4g}{unit});'
            f'grid-auto-rows:{H * k:.4g}{unit};gap:{gap:.4g}{unit};justify-content:center;align-content:center">'
            + "".join(tags) + "</div>")


def document(pages, paper):
    pw, ph = PAPER[paper]
    font = base64.b64encode(FONT.read_bytes()).decode()
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Christmas gift tags</title><style>
@font-face{{font-family:Limelight;src:url(data:font/ttf;base64,{font})}}
@page{{size:{pw}in {ph}in;margin:0}}
*{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
body{{margin:0;background:#ddd}}
.sheet{{margin:.25in auto;break-after:page}}.sheet:last-child{{break-after:auto}}
@media print{{body{{background:none}}.sheet{{margin:0}}}}
</style></head><body>{''.join(pages)}</body></html>"""


def pick_styles(value):
    out = []
    for part in value.split(","):
        part = part.strip().lower()
        if part in ("color", "bw", "all"):
            out += [s for s, (kind, _) in STYLES.items() if part in (kind, "all")]
        elif part in STYLES:
            out.append(part)
        else:
            sys.exit(f"Unknown style '{part}'. Use color, bw, all, or: {', '.join(STYLES)}")
    return out


def read_people(args):
    """List of (to, from, style or None)."""
    people = []
    for n in args.name or []:
        to, _, frm = n.partition("|")
        people.append((to.strip(), frm.strip() or args.sender, None))
    if args.names_file:
        with open(args.names_file, newline="", encoding="utf-8-sig") as f:
            for i, row in enumerate(csv.reader(f)):
                row = [c.strip() for c in row] + ["", "", ""]
                if not row[0] or (i == 0 and row[0].lower() in ("to", "name")):
                    continue
                style = row[2].lower() or None
                if style and style not in STYLES:
                    sys.exit(f"Row {i + 1}: unknown style '{style}'. Use one of: {', '.join(STYLES)}")
                people.append((row[0], row[1] or args.sender, style))
    return people


def to_pdf(src, dst):
    names = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome", "msedge",
             "/opt/pw-browsers/chromium", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    exe = next((p for p in map(shutil.which, names) if p), None)
    if not exe:
        return False
    subprocess.run([exe, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={dst}", src.resolve().as_uri()],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    return dst.exists()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--style", default="all", help="color, bw, all, or a comma list of: " + ", ".join(STYLES))
    p.add_argument("--name", action="append", help='one tag: "To" or "To|From"; repeat for more')
    p.add_argument("--names-file", help="CSV with columns to, from, style (last two optional)")
    p.add_argument("--from", dest="sender", default="", help="From name used wherever none is given")
    p.add_argument("--greeting", default="Merry Christmas")
    p.add_argument("--paper", choices=PAPER, default="letter")
    p.add_argument("--out", default="christmas-gift-tags.html")
    p.add_argument("--pdf", action="store_true", help="also write a PDF if Chrome or Chromium is installed")
    a = p.parse_args()

    styles = pick_styles(a.style)
    people = read_people(a)
    if people:
        jobs = [(st or styles[i % len(styles)], to, frm) for i, (to, frm, st) in enumerate(people)]
    else:                                # blank tags to fill in by hand: one page per kind, or one per style
        groups = [[s for s in styles if STYLES[s][0] == kind] for kind in ("color", "bw")]
        jobs = [(g[i % len(g)], "", a.sender) for g in groups if g for i in range(9)]
    tags = [tag(s, to, frm, a.greeting, f"t{i}") for i, (s, to, frm) in enumerate(jobs)]
    pages = [sheet(tags[i:i + 9], a.paper) for i in range(0, len(tags), 9)]
    for _, to, frm in jobs:
        for v in (to, frm):
            if max(map(len, split_name(v))) > 25:
                print(f"Check this one, it prints very small: {v}")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(document(pages, a.paper), encoding="utf-8")
    print(f"Wrote {out}: {len(tags)} tags on {len(pages)} page(s)")
    if a.pdf:
        pdf = out.with_suffix(".pdf")
        print(f"Wrote {pdf}" if to_pdf(out, pdf) else "No Chrome or Chromium found, so no PDF. Open the HTML and print it.")


if __name__ == "__main__":
    main()
