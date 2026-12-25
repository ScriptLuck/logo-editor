#!/usr/bin/env python3
"""Draws the jester's hat icons described in jester.toml.

python3 jester.py         build all SVG files once
python3 jester.py watch   rebuild on every save, with a live preview in the browser
"""
import html
import json
import math
import re
import sys
import threading
import time
import tomllib
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
SETTINGS = HERE / "jester.toml"
MARK = "<!-- made by jester.py -->"  # files without this line are never overwritten
STEPS = 600    # accuracy of the calculated arm
PIECES = 8     # Bezier pieces per long edge: fewer = shorter SVG, more = closer fit

PIXELS = ("length", "root", "center_gap", "curve_start", "curve_tip", "width_start",
          "width_tip", "bell_size", "bell_out", "bell_side", "line", "bell_line")
POSITIVE = ("length", "root", "curve_start", "curve_tip", "width_start", "width_tip",
            "bell_size", "zoom", "taper", "curl_late")
COLOURS = ("ink", "paper", "bell_fill")


class Problem(Exception):
    """A setting that cannot be drawn."""


class Arm:
    """One arm: an invisible spine that bends more and more, with an edge on each side.

    u runs from 0 (hidden root) to 1 (bell). side is 1 for the outer black edge,
    -1 for the inner edge, and anything between for a line inside the arm.
    """

    def __init__(self, s, rotate):
        self.s = s
        total = s["root"] + s["length"]
        step = total / STEPS
        bend0, bend1 = 1 / s["curve_start"], 1 / s["curve_tip"]
        x = y = angle = 0.0
        spine = [(x, y, angle)]
        for i in range(STEPS):
            bend = bend0 + (bend1 - bend0) * ((i + 0.5) / STEPS) ** s["curl_late"]
            middle = angle + bend * step / 2
            x += step * math.cos(middle)
            y += step * math.sin(middle)
            angle += bend * step
            spine.append((x, y, angle))
        # Move the spine so that it passes the icon centre at a distance of center_gap.
        x, y, angle = spine[int(s["root"] / total * STEPS)]
        cx = x - s["center_gap"] * math.sin(angle)
        cy = y + s["center_gap"] * math.cos(angle)
        spine = [(x - cx, y - cy, a) for x, y, a in spine]
        # Spin it so that the bell ends up where "turn" says.
        x, y, _ = spine[-1]
        rotate += math.radians(s["turn"] - 90) - math.atan2(y, x)
        c, n = math.cos(rotate), math.sin(rotate)
        self.spine = [(x * c - y * n, x * n + y * c, a + rotate) for x, y, a in spine]

    def width(self, u):
        s = self.s
        return s["width_start"] + (s["width_tip"] - s["width_start"]) * u ** s["taper"]

    def point(self, u, side):
        i = min(int(u * STEPS), STEPS - 1)
        t = u * STEPS - i
        x, y, angle = (a + (b - a) * t for a, b in zip(self.spine[i], self.spine[i + 1]))
        out = side * self.width(u) / 2
        return x + out * math.sin(angle), y - out * math.cos(angle)

    def direction(self, u, side):
        a, b = max(u - 1e-3, 0), min(u + 1e-3, 1)
        p, q = self.point(a, side), self.point(b, side)
        return (q[0] - p[0]) / (b - a), (q[1] - p[1]) / (b - a)

    def bell(self):
        x, y, angle = self.spine[-1]
        out, side = self.s["bell_out"], self.s["bell_side"]
        return (x + out * math.cos(angle) + side * math.sin(angle),
                y + out * math.sin(angle) - side * math.cos(angle))


def whole(*numbers):
    return " ".join(str(round(n)) for n in numbers)


def curve(arm, side, start, end, pieces=PIECES):
    """SVG curve commands along one edge of an arm."""
    size = (end - start) / pieces
    out = []
    for i in range(pieces):
        u, v = start + i * size, start + (i + 1) * size
        p, q = arm.point(u, side), arm.point(v, side)
        d, e = arm.direction(u, side), arm.direction(v, side)
        # Handle length that follows a circular arc through the same two points.
        dl, el = math.hypot(*d), math.hypot(*e)
        cosine = (d[0] * e[0] + d[1] * e[1]) / (dl * el)
        half = math.acos(max(-1, min(1, cosine))) / 2
        k = math.dist(p, q) * 2 / 3 / (1 + math.cos(half)) * math.copysign(1, size)
        out.append("C" + whole(p[0] + d[0] / dl * k, p[1] + d[1] / dl * k,
                               q[0] - e[0] / el * k, q[1] - e[1] / el * k, *q))
    return " ".join(out)


def meet(arm, side, cover):
    """Where an edge comes out from under the covering arm: (u on arm, u on cover)."""
    n = 240
    edge = [arm.point(i / n, side) for i in range(n // 2 + 1)]
    lid = [cover.point(i / n, -1) for i in range(n + 1)]
    found = None
    for i, ((x1, y1), (x2, y2)) in enumerate(zip(edge, edge[1:])):
        for j, ((x3, y3), (x4, y4)) in enumerate(zip(lid, lid[1:])):
            det = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
            if not det:
                continue
            t = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / det
            w = ((x3 - x1) * (y2 - y1) - (y3 - y1) * (x2 - x1)) / det
            if 0 <= t < 1 and 0 <= w < 1:
                found = (i + t) / n, (j + w) / n
    if not found:
        raise Problem("the arms do not overlap: try a longer root or a different center_gap")
    return found


def check(s):
    for key, value in s.items():
        if key in COLOURS:
            if not isinstance(value, str):
                raise Problem(f'{key} must be a colour in quotes, like "#000"')
        elif key == "flip":
            if not isinstance(value, bool):
                raise Problem("flip must be true or false")
        elif isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise Problem(f"{key} must be a number")
        elif key in POSITIVE and value <= 0:
            raise Problem(f"{key} must be above 0")
        elif value < 0 and key in ("line", "bell_line"):
            raise Problem(f"{key} cannot be negative")
    if not isinstance(s["arms"], int) or not 2 <= s["arms"] <= 12:
        raise Problem("arms must be a whole number from 2 to 12")
    if not 0 <= s["black"] <= 100:
        raise Problem("black must be from 0 to 100")


def draw(settings):
    """Returns the SVG text for one icon."""
    check(settings)
    s = dict(settings)
    for key in PIXELS:
        s[key] = s[key] * s["zoom"] / 100
    turn = 360 / s["arms"]
    arm, cover = Arm(s, 0), Arm(s, -math.radians(turn))
    split = 1 - 2 * s["black"] / 100

    outer, cover_outer = meet(arm, 1, cover)
    middle, cover_middle = meet(arm, split, cover)
    inner, _ = meet(arm, -1, cover)
    black = " ".join((
        "M" + whole(*arm.point(outer, 1)), curve(arm, 1, outer, 1),
        "L" + whole(*arm.point(1, split)), curve(arm, split, 1, middle),
        curve(cover, -1, cover_middle, cover_outer, 1), "Z"))
    line = "M" + whole(*arm.point(inner, -1)) + " " + curve(arm, -1, inner, 1)
    x, y = arm.bell()

    def copies(name):
        return "\n".join(f'<use href="#{name}" transform="rotate({turn * i:g})"/>'
                         for i in range(1, s["arms"]))

    ink, paper, fill = (html.escape(s[k]) for k in COLOURS)
    flip = " scale(-1 1)" if s["flip"] else ""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="2048" height="2048" viewBox="0 0 2048 2048">
{MARK}
<rect width="2048" height="2048" fill="{paper}"/>
<g transform="translate(1024 1024){flip}" stroke="{ink}" stroke-linejoin="round" stroke-linecap="round">
<g id="arm" stroke-width="{s["line"]:g}">
<path fill="{ink}" d="{black}"/>
<path fill="none" d="{line}"/>
</g>
{copies("arm")}
<circle id="bell" cx="{round(x)}" cy="{round(y)}" r="{round(s["bell_size"])}" fill="{fill}" stroke-width="{s["bell_line"]:g}"/>
{copies("bell")}
</g>
</svg>
'''


def build():
    """Rebuilds every icon. Returns [(name, svg or None, problem or None)]."""
    try:
        data = tomllib.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        return [("jester.toml", None, str(e))]
    shared = data.pop("shared", {})
    if not isinstance(shared, dict):
        return [("jester.toml", None, "[shared] must be a section")]
    known = set(PIXELS + POSITIVE + COLOURS) | {"arms", "turn", "flip", "black"}
    result = []
    for name, own in data.items():
        try:
            if not isinstance(own, dict):
                raise Problem("this setting is outside a section")
            if not re.fullmatch(r"[\w-]+", name):
                raise Problem("use only letters, digits, - and _ in the name")
            s = shared | own
            if s.keys() - known:
                raise Problem("unknown setting: " + ", ".join(sorted(s.keys() - known)))
            if known - s.keys():
                raise Problem("missing setting: " + ", ".join(sorted(known - s.keys())))
            path = HERE / f"{name}.svg"
            if path.exists() and MARK not in path.read_text(encoding="utf-8"):
                raise Problem(f"{name}.svg was not made by this script, so it is left alone")
            svg = draw(s)
            path.write_text(svg, encoding="utf-8")
            result.append((name, svg, None))
        except (Problem, OSError, ArithmeticError) as e:
            result.append((name, None, str(e)))
    return result


def report(result):
    for name, _, problem in result:
        print(f"{name}: {problem}" if problem else f"{name}.svg")


PAGE = """<!doctype html><meta charset="utf-8"><title>jester</title>
<style>
body{margin:0;padding:24px;background:#e4e4e4;color:#222;font:16px system-ui,sans-serif;
display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));gap:24px}
figure{margin:0}img{display:block;width:100%;background:#fff}
figcaption{padding-top:8px;text-align:center}p{margin:0;padding:24px;background:#fff;color:#b00020}
</style><body><script>
let seen
async function look(){
  try{
    const r=await(await fetch('/state')).json()
    if(r.version!==seen){
      seen=r.version
      document.body.replaceChildren(...r.icons.map(([name,svg,problem])=>{
        const f=document.createElement('figure'),c=document.createElement('figcaption')
        const e=document.createElement(problem?'p':'img')
        if(problem)e.textContent=problem
        else{e.src='data:image/svg+xml,'+encodeURIComponent(svg);e.alt=name}
        c.textContent=name;f.append(e,c);return f
      }))
    }
  }catch{}
  setTimeout(look,300)
}
look()
</script>"""


def watch():
    state = {"version": 0, "icons": []}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/state":
                body, kind = json.dumps(state), "application/json"
            elif self.path == "/":
                body, kind = PAGE, "text/html; charset=utf-8"
            else:
                return self.send_error(404)
            body = body.encode()
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    try:
        server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    except OSError:  # port taken: let the system pick a free one
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"Preview: {url}\nStop with Ctrl+C", flush=True)
    last = None
    try:
        while True:
            try:
                now = SETTINGS.stat().st_mtime_ns
            except OSError:  # some editors replace the file while saving
                now = last
            if now != last or state["version"] == 0:
                icons = build()
                state.update(version=str(time.time_ns()), icons=icons)
                print(time.strftime("\n%H:%M:%S"))
                report(icons)
                sys.stdout.flush()
                if last is None:
                    webbrowser.open(url)
                last = now
            time.sleep(0.2)
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    if sys.argv[1:] == ["watch"]:
        watch()
    elif not sys.argv[1:]:
        icons = build()
        report(icons)
        sys.exit(any(problem for _, _, problem in icons))
    else:
        sys.exit(__doc__.strip())
