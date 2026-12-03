# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Notiz rechnet rückwärts (Phase 15: A4 Zielwert, B10 Prüfregeln, A3 Kippt es?, A5 Varianten-Galerie).

Regeln stehen als Zeilen in einer Notiz und gelten nach jeder Änderung:
    Regel: Wand ≥ 1,6 mm            Rule: Wall >= 1.6 mm
    Regel: Überhang ≤ 50°           Rule: Overhang <= 50°
    Regel: nur M3, M4               Rule: only M3, M4
    Regel: passt in 180 × 180 × 100 Rule: fits in 180 x 180 x 100
    Regel: Masse ≤ 120 g            Rule: Mass <= 120 g        (Werkstoff der Körper)
    Regel: Filament ≤ 50 g          Rule: Filament <= 50 g     (Druckschätzung, A1)
    Regel: Druckzeit ≤ 2 h          Rule: Print time <= 2 h
    Regel: Bohrung ≥ 3 mm           Rule: Hole >= 3 mm         (kleinste Bohrung)
    Regel: steht bis 15°            Rule: stands up to 15°     (kippt erst ab diesem Winkel)
Dahinter schreibt MyCAD „→ ok“ oder „⚠ …“ mit dem, was nicht passt.

Ein Ziel sucht den Wert eines Parameters, bei dem eine Größe stimmt:
    Ziel: Masse = 80 g mit Wand     Goal: Mass = 80 g by Wall
Größen: Masse, Filament, Druckzeit, Volumen, Höhe, Breite, Tiefe, Kippwinkel. Der Parameter muss als Zeile
„Wand = 2 mm“ in einer Notiz stehen; MyCAD ändert diese Zeile auf den gefundenen Wert (Bisektion, bis 0,1 %).

Kippt es: Schwerpunkt aller sichtbaren Körper über der Standfläche (alles, was unten aufliegt, als konvexe Hülle); der
Winkel, um den man das Ganze neigen kann, bis es kippt, je Richtung; der kleinste zählt.

Varianten-Galerie: ein Parameter in Stufen (oder die Spalten einer Konfiguration) durchgerechnet, je mit Druckzeit,
Filament, Masse und Ampel der Druckansicht; danach steht alles wie vorher, ein Klick übernimmt eine Stufe.
"""
import math
import re

import FreeCAD as App

V = App.Vector
HINT = re.compile(r" (→|⚠) .*$")
NUM = r"(-?\d+(?:[.,]\d+)?)"


def german():
    from DesignTemplates import german as g
    return g()


def _num(text):
    return float(text.replace(",", "."))


def _fmt(v, de, digits=2):
    s = ("%.*f" % (digits, v)).rstrip("0").rstrip(".")
    return s.replace(".", ",") if de else s


def strip_hint(line):
    return HINT.sub("", line)


def with_hint(line, ok=None, problem=None):
    base = strip_hint(line)
    if problem:
        return base + " ⚠ " + problem
    return base + (" → " + ok if ok else "")


# --- Messen ----------------------------------------------------------------------------------------------------

def visible_bodies(doc):
    return [b for b in doc.Objects if b.TypeId == "Design::Body" and b.Visibility and not b.Shape.isNull()
            and b.Shape.Solids]


def printed(doc):
    import DesignSheet
    return DesignSheet.drawing_bodies(doc)


def world(b):
    import DesignSheet
    return DesignSheet.world_shape(b)


def mass_g(doc):
    import Design
    return sum(Design.mass(b) for b in printed(doc)) * 1000.0


def bounds(doc):
    bb = App.BoundBox()
    for b in printed(doc):
        bb.add(world(b).BoundBox)
    return bb


def stability(doc):
    """{"stands": bool, "angle": kleinster Kippwinkel in Grad, "toward": Richtung (x, y) dorthin, "height": Schwerpunkt
    über der Standfläche} oder None ohne Körper. Gewichtet nach Masse (ohne Werkstoff nach Volumen)"""
    import Design
    bodies = visible_bodies(doc)
    if not bodies:
        return None
    shapes = [(b, world(b)) for b in bodies]
    zmin = min(s.BoundBox.ZMin for _, s in shapes)
    total, com = 0.0, V()
    for b, s in shapes:
        m = Design.mass(b) or s.Volume * 1e-6  # ohne Werkstoff: Volumen als Gewicht
        # Schwerpunkt über die Volumenkörper: ein Körper aus mehreren Teilen ist ein Compound ohne CenterOfMass
        # (Fuzz, 01.12.2026)
        vol = sum(sol.Volume for sol in s.Solids)
        if vol <= 0:
            continue
        centre = V()
        for sol in s.Solids:
            centre += sol.CenterOfMass * (sol.Volume / vol)
        total += m
        com += centre * m
    if total <= 0:
        return None
    com = com * (1.0 / total)
    pts = []
    for _, s in shapes:  # was unten aufliegt: Punkte der Flächen und Kanten in der untersten Ebene
        for e in s.Edges:
            if e.BoundBox.ZMax < zmin + 0.05:
                pts += [(p.x, p.y) for p in e.discretize(Deflection=0.05)]
        for vx in s.Vertexes:
            if vx.Point.z < zmin + 0.05:
                pts.append((vx.Point.x, vx.Point.y))
    hull = _hull(pts)
    height = com.z - zmin
    if len(hull) < 3 or height <= 1e-9:
        return {"stands": False, "angle": 0.0, "toward": (0.0, 0.0), "height": height}
    best = None
    for (x0, y0), (x1, y1) in zip(hull, hull[1:] + hull[:1]):  # gegen den Uhrzeigersinn: innen links der Kante
        ex, ey = x1 - x0, y1 - y0
        length = math.hypot(ex, ey)
        if length < 1e-9:
            continue
        d = (ex * (com.y - y0) - ey * (com.x - x0)) / length  # > 0: Schwerpunkt innen
        out = (ey / length, -ex / length)
        angle = math.degrees(math.atan2(d, height))
        if best is None or angle < best[0]:
            best = (angle, out)
    return {"stands": best[0] > 0, "angle": best[0], "toward": best[1], "height": height}


def _hull(points):
    pts = sorted(set((round(x, 6), round(y, 6)) for x, y in points))
    if len(pts) < 3:
        return pts
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def direction_word(toward, de):
    x, y = toward
    if abs(x) > abs(y):
        return ("nach rechts" if x > 0 else "nach links") if de else ("to the right" if x > 0 else "to the left")
    return ("nach hinten" if y > 0 else "nach vorn") if de else ("to the back" if y > 0 else "to the front")


def tip_text(doc, de=None):
    """Antwort auf „Kippt es?“"""
    de = german() if de is None else de
    s = stability(doc)
    if s is None:
        return "Es gibt keinen Körper." if de else "There is no body."
    where = direction_word(s["toward"], de)
    if not s["stands"]:
        return ("Es kippt %s: der Schwerpunkt liegt außerhalb der Standfläche." % where if de else
                "It tips over %s: the center of mass is outside what it stands on." % where)
    return ("Es steht. Es kippt erst, wenn man es um %s° %s neigt (Schwerpunkt %s mm hoch)."
            % (_fmt(s["angle"], de, 1), where, _fmt(s["height"], de, 1)) if de else
            "It stands. It tips only when tilted %s° %s (center of mass %s mm high)."
            % (_fmt(s["angle"], de, 1), where, _fmt(s["height"], de, 1)))


# --- Regeln ----------------------------------------------------------------------------------------------------

PREFIX = re.compile(r"^\s*(Regel|Rule)\s*:\s*(.+)$", re.I)
GE = r"(?:≥|>=|>|mindestens|at least|min\.?)"
LE = r"(?:≤|<=|<|höchstens|hoechstens|at most|max\.?)"


def parse_rule(text):
    """(Art, Werte) oder None. Arten: wall, overhang, only, fits, mass, filament, time, hole, stands"""
    m = PREFIX.match(strip_hint(text))
    if not m:
        return None
    body = m.group(2).strip()
    low = body.lower()
    pats = [
        ("wall", r"(?:wand|wall)\w*\s*" + GE + r"\s*" + NUM + r"\s*mm"),
        ("overhang", r"(?:überhang|ueberhang|overhang)\w*\s*" + LE + r"\s*" + NUM + r"\s*°?"),
        ("mass", r"(?:masse|mass|gewicht|weight)\s*" + LE + r"\s*" + NUM + r"\s*(g|kg)"),
        ("filament", r"(?:filament|gramm|grams)\s*" + LE + r"\s*" + NUM + r"\s*(g|kg)"),
        ("hole", r"(?:bohrung|bohrungen|loch|löcher|hole|holes)\s*" + GE + r"\s*" + NUM + r"\s*mm"),
        ("fits", r"(?:passt in|fits in|fits into)\s*" + NUM + r"\s*[x×]\s*" + NUM + r"\s*[x×]\s*" + NUM + r"\s*(?:mm)?"),
        ("stands", r"(?:steht|stands|kippt nicht|does not tip)(?:\s*(?:bis|up to|to)\s*" + NUM + r"\s*°?)?"),
    ]
    for kind, pat in pats:
        r = re.fullmatch(pat, low)
        if r:
            vals = [g for g in r.groups() if g is not None]
            if kind in ("mass", "filament"):
                return kind, _num(vals[0]) * (1000 if vals[1] == "kg" else 1)
            if kind == "fits":
                return kind, sorted(_num(v) for v in vals)
            if kind == "stands":
                return kind, _num(vals[0]) if vals else 0.0
            return kind, _num(vals[0])
    r = re.fullmatch(r"(?:druckzeit|print time)\s*" + LE + r"\s*(.+)", low)
    if r:
        import DesignCost
        seconds = DesignCost.parse_time(r.group(1))
        return ("time", seconds) if seconds else None
    r = re.fullmatch(r"(?:nur|only)\s+(.+)", body, re.I)
    if r:
        sizes = [s.strip().upper() for s in re.split(r"[,;/]|\s+(?:und|and|oder|or)\s+", r.group(1)) if s.strip()]
        if sizes and all(re.fullmatch(r"M\d+(?:[.,]\d+)?", s) for s in sizes):
            return "only", [s.replace(",", ".") for s in sizes]
    return None


def _thread_sizes(doc):
    """[(Größe "M3", Schritt)] der Bohrungen, Schrauben und Gewinde"""
    out = []
    for o in doc.Objects:
        if "Invalid" in o.State or getattr(o, "Suppressed", False):
            continue
        if o.TypeId == "Design::Hole" and o.Standard != "Custom":
            out.append((str(o.Size).split("x")[0], o))
        elif o.TypeId == "Design::Fastener":
            out.append((o.Size, o))
        elif o.TypeId == "Design::Thread" and o.Standard != "Custom":
            out.append(((o.AutoSize or o.ThreadSize).split("x")[0], o))
    return out


def check_rule(doc, rule, de):
    """("ok"-Text, Problem-Text oder None)"""
    import Design
    kind, value = rule
    f = lambda v, d=2: _fmt(v, de, d)
    if kind in ("wall", "overhang"):
        p = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD")
        up = Design.printUp(doc)
        bad = []
        for b in printed(doc):
            # ponytail: Druckrichtung in Koordinaten des Körpers wie die Druckansicht; gedrehte Komponenten prüft sie gleich
            r = Design.printCheck(b, up, value if kind == "overhang" else p.GetFloat("OverhangAngle", 45),
                                  value if kind == "wall" else p.GetFloat("MinWall", 0.8))
            hits = r["thin"] if kind == "wall" else r["overhang"]
            if hits > 1e-3:
                bad.append(b.Label)
        if bad:
            what = ("Wand dünner als %s mm: %s" if de else "wall thinner than %s mm: %s") if kind == "wall" else \
                   ("Überhang flacher als %s°: %s" if de else "overhang beyond %s°: %s")
            return None, what % (f(value), ", ".join(bad))
        return "ok", None
    if kind == "only":
        wrong = sorted({s for s, _ in _thread_sizes(doc) if s.upper() not in value})
        if wrong:
            return None, ("auch %s" if de else "also %s") % ", ".join(wrong)
        return "ok", None
    if kind == "fits":
        bb = bounds(doc)
        size = sorted([bb.XLength, bb.YLength, bb.ZLength]) if bb.isValid() else [0, 0, 0]
        if any(s > v + 1e-6 for s, v in zip(size, value)):
            dims = " × ".join(f(s, 1) for s in (bb.XLength, bb.YLength, bb.ZLength))
            return None, ("ist %s mm" if de else "is %s mm") % dims
        return "ok", None
    if kind == "mass":
        m = mass_g(doc)
        return (None, "%s g" % f(m, 1)) if m > value + 1e-9 else ("%s g" % f(m, 1), None)
    if kind in ("filament", "time"):
        import DesignCost
        t, g = DesignCost.estimate(doc)
        actual = g if kind == "filament" else t
        text = ("≈ %s g" % f(g, 1)) if kind == "filament" else "≈ " + DesignCost.format_time(t, de)
        return (None, text) if actual > value + 1e-9 else (text, None)
    if kind == "hole":
        import DesignSheet
        small = []
        for b in printed(doc):
            for bore in DesignSheet.bores(world(b)):
                if bore["inner"]:
                    d = 2 * min(bore["segs"])[0]
                    if d < value - 1e-6:
                        small.append(d)
        if small:
            return None, ("Bohrung Ø%s" if de else "hole Ø%s") % f(min(small))
        return "ok", None
    if kind == "stands":
        s = stability(doc)
        if s is None:
            return "ok", None
        if not s["stands"] or s["angle"] < value - 1e-6:
            return None, ("kippt ab %s° %s" if de else "tips at %s° %s") % (f(max(0, s["angle"]), 1),
                                                                            direction_word(s["toward"], de))
        return ("bis %s°" if de else "up to %s°") % f(s["angle"], 1), None
    return None, None


# --- Ziele -----------------------------------------------------------------------------------------------------

GOAL = re.compile(r"^\s*(Ziel|Goal)\s*:\s*(.+?)\s*=\s*" + NUM + r"\s*([a-zA-Z°³µ]*)\s+(?:mit|über|ueber|durch|by|with|via)\s+(\S+)\s*$",
                  re.I)
QUANTITIES = {"masse": "mass", "mass": "mass", "gewicht": "mass", "weight": "mass", "filament": "filament",
              "gramm": "filament", "grams": "filament", "druckzeit": "time", "print time": "time", "volumen": "volume",
              "volume": "volume", "höhe": "height", "hoehe": "height", "height": "height", "breite": "width",
              "width": "width", "tiefe": "depth", "depth": "depth", "kippwinkel": "tip", "tip angle": "tip"}


def parse_goal(text):
    """(Größe, Zielwert in Grundeinheit, Parametername) oder None. Grundeinheiten: g, s, mm³, mm, °"""
    m = GOAL.match(strip_hint(text))
    if not m:
        return None
    what = QUANTITIES.get(m.group(2).strip().lower())
    if not what:
        return None
    value, unit = _num(m.group(3)), m.group(4).lower()
    scale = {"kg": 1000, "g": 1, "h": 3600, "min": 60, "s": 1, "cm³": 1000, "cm3": 1000, "mm³": 1, "mm3": 1,
             "m": 1000, "cm": 10, "mm": 1, "°": 1, "": 1}.get(unit)
    if scale is None:
        return None
    return what, value * scale, m.group(5)


def measure(doc, what):
    if what == "mass":
        return mass_g(doc)
    if what in ("filament", "time"):
        import DesignCost
        t, g = DesignCost.estimate(doc)
        return g if what == "filament" else t
    if what == "volume":
        return sum(world(b).Volume for b in printed(doc))
    if what == "tip":
        s = stability(doc)
        return s["angle"] if s else 0.0
    bb = bounds(doc)
    return {"height": bb.ZLength, "width": bb.XLength, "depth": bb.YLength}[what] if bb.isValid() else 0.0


def _parameter(doc, name):
    import Design
    pset = Design.parameterSet(doc, False)
    if pset is None:
        return None, None
    for prop in pset.PropertiesList:
        if prop == name or pset.getDocumentationOfProperty(prop) == name:
            if pset.getGroupOfProperty(prop) == "Parameters":
                return pset, prop
    return None, None


def _unit(q):
    """(Wert, Einheit) für einen Ausdruck wie "2.5 mm": Längen in mm, Winkel in °, sonst in der Anzeige-Einheit (die
    Anzeige schaltet bei großen Längen auf m, das ergäbe springende Stufen); ohne Einheit ("")"""
    if not hasattr(q, "Unit"):
        return float(q), ""
    if q.Unit == App.Units.Unit():
        return q.Value, ""
    if q.Unit == App.Units.Length:
        return q.Value, "mm"
    if q.Unit == App.Units.Angle:
        return q.Value, "°"
    _, factor, unit = q.getUserPreferred()
    return q.Value / factor, unit


def solve(doc, goal, tol=1e-3, steps=40):
    """Wert des Parameters, bei dem measure() den Zielwert trifft. (Wert, erreicht, Messwert) oder ValueError"""
    what, target, name = goal
    pset, prop = _parameter(doc, name)
    if pset is None:
        raise ValueError(name)
    q = getattr(pset, prop)
    start, unit = _unit(q)
    original = pset.ExpressionEngine

    def at(v):
        pset.setExpression(prop, ("%.6g %s" % (v, unit)).strip())
        doc.recompute()
        if any("Invalid" in o.State for o in doc.Objects if o.isDerivedFrom("Design::Feature")):
            return None  # bei diesem Wert scheitert ein Schritt: überspringen
        return measure(doc, what) - target

    best = None
    try:
        f0 = at(start)
        if f0 is None:
            raise RuntimeError
        best = (abs(f0), start, f0)
        lo = hi = None
        for factor in (1.1, 1.25, 1.5, 2, 3, 5, 10, 30, 100):
            for v in (start * factor, start / factor) if start > 0 else (factor - 1, -(factor - 1)):
                fv = at(v)
                if fv is None:
                    continue
                if abs(fv) < best[0]:
                    best = (abs(fv), v, fv)
                if (fv > 0) != (f0 > 0):
                    lo, hi = (start, v) if start < v else (v, start)
                    break
            if lo is not None:
                break
        if lo is not None:
            flo = at(lo)
            for _ in range(steps):
                mid = 0.5 * (lo + hi)
                fm = at(mid)
                if fm is None:
                    break
                if abs(fm) < best[0]:
                    best = (abs(fm), mid, fm)
                if abs(fm) <= tol * max(1.0, abs(target)):
                    break
                if (fm > 0) == (flo > 0):
                    lo, flo = mid, fm
                else:
                    hi = mid
    except RuntimeError:
        pass
    if best is None:
        _restore(pset, prop, original, doc)
        raise ValueError("model")
    value = best[1]
    pset.setExpression(prop, ("%.4g %s" % (value, unit)).strip())
    doc.recompute()
    reached = best[0] <= max(tol * max(1.0, abs(target)), 1e-6) * 5
    return value, reached, best[2] + target


def _restore(pset, prop, original, doc):
    for path, expr in original:
        if path.strip(".") == prop:
            pset.setExpression(prop, expr)
    doc.recompute()


# --- Notiz -----------------------------------------------------------------------------------------------------

UNIT_OF = {"mass": "g", "filament": "g", "time": "", "volume": "mm³", "height": "mm", "width": "mm", "depth": "mm",
           "tip": "°"}


def update(doc, goals=True, de=None):
    """Regeln (und mit goals die Ziele) aller Notizen auswerten und die Hinweise dahinter schreiben. Rückgabe: Liste
    der verletzten Regeln [(Notiz, Zeile, Problem)]"""
    de = german() if de is None else de
    broken = []
    for note in [o for o in doc.Objects if o.TypeId == "Design::Note"]:
        original = note.Text.split("\n")
        changes = {}  # Zeilennummer → (Zeile ohne Hinweis, neue Zeile); erst am Ende in den dann aktuellen Text
        for i, line in enumerate(original):
            new = line
            rule = parse_rule(line)
            if rule:
                ok, problem = check_rule(doc, rule, de)
                new = with_hint(line, ok, problem)
                if problem:
                    # die Regel ohne "Regel:" davor (die Meldung sagt selbst, dass es eine Regel ist)
                    broken.append((note.Label, PREFIX.match(strip_hint(line)).group(2).strip(), problem))
            elif goals and PREFIX_GOAL.match(line):
                new = _goal_line(doc, line, de)
            if new != line:
                changes[i] = (strip_hint(line), new)
        if changes:  # ein Ziel kann die Zeile seines Parameters umgeschrieben haben: in den aktuellen Text einsetzen
            lines = note.Text.split("\n")
            for i, (base, new) in changes.items():
                if i < len(lines) and strip_hint(lines[i]) == base:
                    lines[i] = new
            note.Text = "\n".join(lines)
    return broken


PREFIX_GOAL = re.compile(r"^\s*(Ziel|Goal)\s*:", re.I)


def _goal_line(doc, line, de):
    goal = parse_goal(line)
    if goal is None:
        return with_hint(line, problem="Ziel nicht verstanden" if de else "goal not understood")
    try:
        value, reached, got = solve(doc, goal)
    except ValueError as e:
        if str(e) == goal[2]:
            return with_hint(line, problem=("kein Parameter %s in einer Notiz" if de else "no parameter %s in a note") % goal[2])
        return with_hint(line, problem="das Modell rechnet so nicht" if de else "the model does not compute")
    if goal[0] == "time":
        import DesignCost
        shown = "≈ " + DesignCost.format_time(got, de)
    else:
        shown = ("%s %s" % (_fmt(got, de, 1), UNIT_OF[goal[0]])).strip()
    text = "%s = %s (%s)" % (goal[2], _fmt(value, de, 3), shown)
    if reached:
        return with_hint(line, ok=text)
    return with_hint(line, problem=("nicht erreichbar, am nächsten: %s" if de else "not reachable, closest: %s") % text)


def has_lines(doc):
    """Gibt es Regeln oder Ziele in einer Notiz? (dann lohnt update)"""
    for o in doc.Objects:
        if o.TypeId == "Design::Note" and re.search(r"^\s*(Regel|Rule|Ziel|Goal)\s*:", o.Text, re.I | re.M):
            return True
    return False


# --- A5 Varianten-Galerie ----------------------------------------------------------------------------------------

NAME = r"[A-Za-z_À-ÿ][A-Za-z0-9_À-ÿ]*"  # wie NoteParameters::isName
HEADER = re.compile(r"^(" + NAME + r")\s*:\s*([^=]*)$")
request = None  # (Name, von, bis): hinterlegt von Strg+K "Varianten Wand 1 bis 3", das Panel holt es ab


def _notes(doc):
    return [o for o in doc.Objects if o.TypeId == "Design::Note"]


def _write(note, text):
    """Notiztext setzen und die Parameter daraus ableiten (wie nach dem Tippen in der Notiz)"""
    import Design
    note.Text = text
    Design.syncNoteParameters(note)


def fold(text):
    """wie die Befehlssuche vergleicht: klein, ä → ae, ö → oe, ü → ue, ß → ss"""
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.lower().replace(a, b)
    return text.lower()


def configurations(doc):
    """Konfigurationen der Notizen (Phase 11.7, wie NoteParameters::configurations): Kopfzeile "Größe: S | M | L",
    Auswahlzeile "Größe = M" (ohne sie gilt die erste Spalte). [(Notiz, Name, Spalten, aktive Spalte)]"""
    out = []
    for note in _notes(doc):
        lines = [strip_hint(line).strip() for line in note.Text.split("\n")]
        for text in lines:
            m = HEADER.match(text)
            options = [o.strip() for o in m.group(2).split("|")] if m else []
            if len(options) < 2 or not all(re.fullmatch(NAME, o) or o.isdigit() for o in options):
                continue
            active = options[0]
            for other in lines:
                chosen = re.fullmatch(re.escape(m.group(1)) + r"\s*=\s*(\S+)", other)
                if chosen and chosen.group(1) in options:
                    active = chosen.group(1)
            out.append((note, m.group(1), options, active))
    return out


def choose(doc, name, option):
    """Spalte option der Konfiguration name wählen: Auswahlzeile ersetzen oder unter die Kopfzeile schreiben"""
    for note, n, options, _ in configurations(doc):
        if n != name or option not in options:
            continue
        lines = note.Text.split("\n")
        line = "%s = %s" % (n, option)
        chosen = [i for i, t in enumerate(lines) if re.fullmatch(re.escape(n) + r"\s*=\s*\S+", strip_hint(t).strip())]
        if chosen:
            lines[chosen[0]] = line
        else:
            header = [i for i, t in enumerate(lines) if (HEADER.match(strip_hint(t).strip()) or [None, None])[1] == n][0]
            lines.insert(header + 1, line)
        _write(note, "\n".join(lines))
        doc.recompute()
        return True
    raise ValueError(name)


def gallery_choices(doc, de=None):
    """was die Galerie zeigen kann, Parameter (aus Notizen oder dem Parameter-Fenster) und Konfigurationen:
    [{"name", "kind": "parameter" | "configuration", "value", "unit", "text", "options"}]"""
    import Design
    de = german() if de is None else de
    out = [{"name": n, "kind": "configuration", "value": active, "unit": "", "text": active, "options": options}
           for _, n, options, active in configurations(doc)]
    pset = Design.parameterSet(doc, False)
    for prop in pset.PropertiesList if pset is not None else []:
        if pset.getGroupOfProperty(prop) != "Parameters":
            continue
        value, unit = _unit(getattr(pset, prop))
        out.append({"name": pset.getDocumentationOfProperty(prop) or prop, "kind": "parameter", "value": value,
                    "unit": unit, "text": ("%s %s" % (_fmt(value, de, 3), unit)).strip(), "options": []})
    return out


def find_choice(doc, text, de=None):
    """Name der Galerie-Auswahl, die zum (gefalteten) Wort aus der Suche passt: genau, sonst als Anfang; sonst None"""
    names = [c["name"] for c in gallery_choices(doc, de)]
    for test in (lambda n: fold(n) == fold(text), lambda n: fold(n).startswith(fold(text))):
        hits = [n for n in names if test(n)]
        if hits:
            return hits[0]
    return None


def steps(value, lo=None, hi=None, count=5, whole=False):
    """count Stufen von lo bis hi (ohne: ±50 % um value, bei 0 von −2 bis 2); ganze Zahlen (Anzahlen) ohne doppelte"""
    if lo is None or hi is None:
        span = abs(value) * 0.5 if value else 2.0
        lo, hi = value - span, value + span
    out = [lo + (hi - lo) * k / (count - 1) for k in range(count)] if count > 1 else [lo]
    return sorted({float(round(v)) for v in out}) if whole else out


def _facts(doc):
    """was eine Stufe ausmacht: rechnet sie, Masse, Druckzeit und Filament (A1), Ampel der Druckansicht, Größe"""
    import Design
    import DesignCost
    ok = not any("Invalid" in o.State for o in doc.Objects if o.isDerivedFrom("Design::Feature"))
    overhang = thin = 0.0
    for b in printed(doc):
        r = Design.printCheck(b)  # wie die Druckansicht: rot hängt über, gelb ist zu dünn
        overhang += r["overhang"]
        thin += r["thin"]
    t, g = DesignCost.estimate(doc)
    bb = bounds(doc)
    valid = bb.isValid()
    return {"ok": ok, "mass": mass_g(doc), "time": t, "grams": g, "overhang": overhang, "thin": thin,
            "light": "red" if not ok or overhang > 1e-3 else "yellow" if thin > 1e-3 else "green",
            "size": [bb.XLength, bb.YLength, bb.ZLength] if valid else [0.0, 0.0, 0.0],
            "radius": bb.DiagonalLength / 2 if valid else 0.0}


def gallery(doc, name, values=None, shot=None, lo=None, hi=None, count=5):
    """A5: name (Parameter oder Konfiguration) Stufe für Stufe durchrechnen; danach steht alles wie vorher (Notizen,
    Parameter, Neuberechnung). values: Zahlen in der Einheit des Parameters (ohne: fünf Stufen ±50 %), bei einer
    Konfiguration Spalten (ohne: alle). shot(i) nach jeder Neuberechnung (die Oberfläche macht dort ihr Bild).
    Je Stufe {"value", "current", "ok", "mass", "time", "grams", "overhang", "thin", "light", "size", "radius"}"""
    configs = {n: (options, active) for _, n, options, active in configurations(doc)}
    pset, prop = (None, None) if name in configs else _parameter(doc, name)
    if name not in configs and pset is None:
        raise ValueError(name)
    texts = {o.Name: o.Text for o in _notes(doc)}
    if pset is not None:
        q = getattr(pset, prop)
        start, unit = _unit(q)
        before = [e for path, e in pset.ExpressionEngine if path.strip(".") == prop]
        if values is None:
            values = steps(start, lo, hi, count, whole=not unit and float(start).is_integer())
    else:
        start = configs[name][1]
        values = values or configs[name][0]
    out = []
    try:
        for i, v in enumerate(values):
            if pset is not None:
                pset.setExpression(prop, ("%.6g %s" % (v, unit)).strip())
                doc.recompute()
            else:
                choose(doc, name, v)
            here = {"value": v, "current": v == start if pset is None else abs(v - start) <= 1e-9 * max(1, abs(start))}
            here.update(_facts(doc))
            out.append(here)
            if shot:
                shot(i)
    finally:
        if pset is not None:  # erst den Parameter (schreibt die Notizzeile neu), dann die Notizen wörtlich
            pset.setExpression(prop, before[0] if before else None)
            if not before:
                setattr(pset, prop, q)
        for o in _notes(doc):
            if o.Text != texts[o.Name]:
                _write(o, texts[o.Name])
        doc.recompute()
    return out


def take(doc, name, value):
    """den Wert einer Stufe übernehmen (die Notizzeile folgt)"""
    if name in {n for _, n, _, _ in configurations(doc)}:
        choose(doc, name, value)
        return
    pset, prop = _parameter(doc, name)
    if pset is None:
        raise ValueError(name)
    _, unit = _unit(getattr(pset, prop))
    pset.setExpression(prop, ("%.6g %s" % (value, unit)).strip())
    doc.recompute()


def variant_lines(v, unit="", de=None):
    """Text unter dem Bild einer Stufe: Wert, Druck (A1), Masse, Ampel in Worten (die Farbe sagt es nie allein)"""
    import DesignCost
    de = german() if de is None else de
    value = v["value"] if isinstance(v["value"], str) else ("%s %s" % (_fmt(v["value"], de, 3), unit)).strip()
    if not v["ok"]:
        return [value, "rechnet so nicht" if de else "does not compute"]
    lines = [value, "≈ %s · %s" % (DesignCost.format_time(v["time"], de), DesignCost.format_grams(v["grams"], de))]
    if v["mass"] > 0:
        lines.append(("Masse %s" if de else "Mass %s") % DesignCost.format_grams(v["mass"], de))
    area = lambda a: _fmt(a, de, 0 if a >= 10 else 1)
    lines.append({"red": ("Überhang %s mm²" if de else "Overhang %s mm²") % area(v["overhang"]),
                  "yellow": ("Dünn: %s mm²" if de else "Thin: %s mm²") % area(v["thin"]),
                  "green": "Ohne Stützen" if de else "No supports"}[v["light"]])  # kurz: passt in die Kachel
    return lines


def gallery_view(doc, name, values=None, folder=None, px=240, de=None, lo=None, hi=None, count=5):
    """fürs Panel: gallery() mit einem Bild je Stufe (folder/variant_<i>.png, Blick wie in der Ansicht, eingepasst,
    durchsichtiger Grund) und Text. "scale" verkleinert die Bilder kleinerer Stufen, damit alle im selben Maßstab
    stehen. ponytail: Einpassen umfasst alles Sichtbare, der Maßstab nur die Körper (Skizzen daneben verschieben ihn)"""
    import os
    import tempfile
    import FreeCADGui
    folder = folder or tempfile.mkdtemp(prefix="mycad-variants-")
    view = FreeCADGui.getDocument(doc.Name).activeView()
    camera = view.getCamera()
    paths = []

    def shot(i):
        view.fitAll()
        paths.append(os.path.join(folder, "variant_%d.png" % i))
        view.saveImage(paths[-1], px, px, "Transparent")

    try:
        result = gallery(doc, name, values, shot, lo, hi, count)
    finally:
        view.setCamera(camera)
    unit = next((c["unit"] for c in gallery_choices(doc, de) if c["name"] == name), "")
    big = max((v["radius"] for v in result), default=0.0)
    for v, path in zip(result, paths):
        v["image"] = path
        v["scale"] = v["radius"] / big if big > 0 else 1.0
        v["lines"] = variant_lines(v, unit, de)
    return result
