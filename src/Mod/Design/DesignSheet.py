# SPDX-License-Identifier: LGPL-2.1-or-later
"""12.5 Werkstattblatt: Zeichnung ohne Zeichnen.

Ein Blatt je Körper: Vorder-, Drauf- und Seitenansicht (Projektionsmethode 1, wie in Europa üblich) mit verdeckten
Kanten, eine Isometrie, die Hauptmaße, eine Bohrungstabelle (Lage, Durchmesser, Gewinde, Senkung, Passung, aus den
Schritten des Designs), das Schriftfeld (Name, Werkstoff, Masse, Maßstab, Datum, Version). Ändern geht über das Modell.

Die Bohrungen findet die Geometrie (innere Zylinder, gleiche Achse = eine Bohrung mit Senkung); was sie bedeuten,
sagen die Schritte, die sie gemacht haben: Bohrung (Norm, Gewinde, Senkung), Schraube hier, Gewinde, Passung.

Ausgabe als PDF (eigener kleiner Schreiber: Linien und Helvetica, keine Abhängigkeit, läuft ohne Oberfläche) oder DXF
(R12, Ebenen Sichtbar/Verdeckt/Mitte/Maße/Text, für CAD und Laser).
"""
import datetime
import math
import os

import FreeCAD as App
import Part

V = App.Vector
PT = 72 / 25.4
PAPERS = (("A4", 297.0, 210.0), ("A3", 420.0, 297.0))
SCALES = (10, 5, 2, 1, 1 / 2, 1 / 5, 1 / 10, 1 / 20, 1 / 50, 1 / 100)
FRAME_LEFT, FRAME = 20.0, 10.0  # Heftrand links, sonst 10 mm (ISO 5457)
RIGHT = 100.0  # rechte Spalte: Isometrie, Tabelle, Schriftfeld
GAP = 16.0  # Abstand zwischen den Ansichten, Platz für ein Maß
TITLE_H = 42.0
ROW = 4.6  # Zeilenhöhe der Tabelle

# Blickrichtung zum Betrachter (ZDir des HLR-Projektors) und Rechts-Richtung der Ansicht; oben = ZDir × XDir
VIEWS = (("front", V(0, -1, 0), V(1, 0, 0)),  # von vorn (−Y), oben ist +Z
         ("top", V(0, 0, 1), V(1, 0, 0)),  # von oben, unter der Vorderansicht
         ("left", V(-1, 0, 0), V(0, -1, 0)))  # von links, rechts neben der Vorderansicht (Methode 1)
ISO = (V(1, -1, 1).normalize(), V(1, 1, 0).normalize())

TEXT = {
    "title": ("Title", "Benennung"),
    "material": ("Material", "Werkstoff"),
    "mass": ("Mass", "Masse"),
    "scale": ("Scale", "Maßstab"),
    "projection": ("Projection", "Projektion"),
    "method": ("First angle (ISO 5456-2)", "Methode 1 (ISO 5456-2)"),
    "tolerance": ("General tolerances", "Allgemeintoleranzen"),
    "units": ("Units", "Maße"),
    "mm": ("mm", "mm"),
    "date": ("Date", "Datum"),
    "version": ("Version", "Version"),
    "sheet": ("Sheet", "Blatt"),
    "made": ("Made with MyCAD", "Erstellt mit MyCAD"),
    "iso": ("Isometric (not to scale)", "Isometrie (nicht maßstäblich)"),
    "holes": ("Holes", "Bohrungen"),
    "features": ("Threads and fits", "Gewinde und Passungen"),
    "id": ("ID", "Kz."),
    "what": ("Feature", "Ausführung"),
    "datum": ("from the lower left corner of the", "ab der Ecke unten links der"),
    "front": ("front view", "Vorderansicht"),
    "top": ("top view", "Draufsicht"),
    "left": ("left view", "Seitenansicht"),
    "through": ("through", "durch"),
    "deep": ("deep", "tief"),
    "thread": ("thread", "Gewinde"),
    "inner": ("internal thread", "Innengewinde"),
    "outer": ("external thread", "Außengewinde"),
    "cbore": ("counterbore", "Senkung"),
    "csink": ("countersink", "Kegelsenkung"),
    "clear": ("clearance", "Durchgang"),
    "for": ("for", "für"),
    "insert": ("heat-set insert", "Einschmelzmutter"),
    "nut": ("nut trap", "Mutterfalle"),
    "play": ("play", "Spiel"),
    "printfit": ("print play", "Druckspiel"),
    "shaft": ("shaft", "Welle"),
    "none": ("no material", "ohne Werkstoff"),
    "more": ("continued on the next sheet", "weiter auf dem nächsten Blatt"),
    "unnamed": ("Part", "Teil"),
    # F8 Verzahnungstabelle
    "Spur Gear": ("Spur gear", "Stirnrad"),
    "Ring Gear": ("Ring gear", "Hohlrad"),
    "Gear Rack": ("Rack", "Zahnstange"),
    "GT2 Pulley": ("GT2 pulley", "GT2-Riemenscheibe"),
    "module": ("module", "Modul"),
    "teeth": ("teeth", "Zähne"),
    "pressure": ("pressure angle", "Eingriffswinkel"),
    "shift": ("profile shift", "Profilverschiebung"),
    "helix": ("helix angle", "Schrägungswinkel"),
    "herring": ("herringbone", "Pfeilverzahnung"),
    "pitchd": ("pitch diameter", "Teilkreis"),
    "tipd": ("tip diameter", "Kopfkreis"),
    "rootd": ("root diameter", "Fußkreis"),
    "span": ("span over %d teeth (caliper)", "Zahnweite über %d Zähne (Messschieber)"),
    "pitch": ("pitch", "Teilung"),
    "length": ("length", "Länge"),
    "outside": ("outside diameter", "Außendurchmesser"),
    "backlash": ("backlash", "Flankenspiel"),
}
FIT_WORDS = {"Fine": ("fine", "fein"), "Medium": ("medium", "mittel"), "Coarse": ("coarse", "grob"),
             "tight": ("tight", "eng"), "normal": ("normal", "normal"), "loose": ("loose", "locker")}


def german():
    return App.ParamGet("User parameter:BaseApp/Preferences/General").GetString("Language", "English") == "German"


class Words:
    def __init__(self, de):
        self.de = de

    def __call__(self, key):
        return TEXT[key][1 if self.de else 0]

    def num(self, v, digits=2):
        s = ("%.*f" % (digits, v)).rstrip("0").rstrip(".")
        s = "0" if s in ("-0", "") else s
        return s.replace(".", ",") if self.de else s

    def fit(self, word):
        pair = FIT_WORDS.get(word)
        return pair[1 if self.de else 0] if pair else word


# --- Geometrie ---------------------------------------------------------------------------------------------------

def world_shape(obj):
    """Form in Weltlage (Komponenten verschoben oder gedreht), Lage in die Geometrie gerechnet"""
    shape = obj.Shape.copy()
    place = obj.getGlobalPlacement() if hasattr(obj, "getGlobalPlacement") else obj.Placement
    shape.Placement = App.Placement()
    shape.transformShape(place.toMatrix(), True)
    return shape


def component_place(obj):
    import Design
    comp = Design.componentOf(obj)
    return comp.getGlobalPlacement() if comp is not None else App.Placement()


def frame(zdir, xdir):
    return zdir, xdir, zdir.cross(xdir)


def to2d(p, view):
    _, x, y = view
    return (p.dot(x), p.dot(y))


FREEFORM = {"Part::GeomBSplineSurface", "Part::GeomBezierSurface", "Part::GeomOffsetSurface"}  # gezogene Kurven (gerade Zähne) bleiben exakt


def project(shape, zdir, xdir, hidden=True, deflection=0.02):
    """Sichtbare und verdeckte Kanten als 2D-Linienzüge [(x, y), …] in Modell-mm, Achsen wie to2d. Freiformflächen
    (verdrillte Zähne, Sweeps, Lofts) gehen übers Netz: das exakte HLR von OCCT stürzte an ihren Umrissen ab (Fuzz,
    01.12.2026: Schrägrad, verrundet und per Press Pull geändert)"""
    if any(f.Surface.TypeId in FREEFORM for f in shape.Faces):
        mesh = shape.copy()
        mesh.tessellate(0.05)
        algo = Part.HLRBRep.PolyAlgo()
        algo.load(mesh)
        algo.setProjector(Origin=V(0, 0, 0), ZDir=zdir, XDir=xdir)
        algo.update()
        hlr = Part.HLRBRep.PolyHLRToShape()
        hlr.update(algo)
    else:
        algo = Part.HLRBRep.Algo()
        algo.add(shape)
        algo.setProjector(Origin=V(0, 0, 0), ZDir=zdir, XDir=xdir)
        algo.update()
        algo.hide()
        hlr = Part.HLRBRep.HLRToShape(algo)

    def lines(names):
        out = []
        for name in names:
            comp = getattr(hlr, name)()
            if comp.isNull():
                continue
            for e in comp.Edges:
                pts = e.discretize(Deflection=deflection)
                if len(pts) >= 2:
                    out.append([(p.x, p.y) for p in pts])
        return out
    return lines(("vCompound", "outLineVCompound")), (lines(("hCompound", "outLineHCompound")) if hidden else [])


def box2d(polys):
    xs = [x for pl in polys for x, _ in pl]
    ys = [y for pl in polys for _, y in pl]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else (0.0, 0.0, 0.0, 0.0)


def _canonical(axis, point):
    """Achsrichtung mit festem Vorzeichen und der Punkt der Achse, der dem Ursprung am nächsten liegt"""
    a = V(axis)
    a.normalize()
    if a.z < -1e-9 or (abs(a.z) < 1e-9 and (a.y < -1e-9 or (abs(a.y) < 1e-9 and a.x < 0))):
        a = -a
    return a, point - a * point.dot(a)


def bores(shape):
    """Bohrungen und Wellen: koaxiale Zylinder (und Kegel = Kegelsenkung) als eine Achse.
    [{"inner": bool, "axis", "point", "segs": [(Radius, t0, t1)], "cones": [(größter Radius, t0, t1)]}], t entlang axis.
    Nur volle Umfänge (Rundungen in Innenecken sind Viertelzylinder und keine Bohrung)."""
    groups = []
    for f in shape.Faces:
        s = f.Surface
        cone = isinstance(s, Part.Cone)
        if not (isinstance(s, Part.Cylinder) or cone):
            continue
        u0, u1, v0, v1 = f.ParameterRange
        u, v = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        p, n = f.valueAt(u, v), f.normalAt(u, v)
        axis = V(s.Axis)
        center = V(s.Center) if not cone else V(s.Apex)
        radial = p - center
        radial = radial - axis * radial.dot(axis)
        inner = n.dot(radial) < 0
        a, point = _canonical(axis, center)
        ts = [(vx.Point - point).dot(a) for vx in f.Vertexes]
        if not ts:
            continue
        if cone:
            rmax = max((vx.Point - point - a * (vx.Point - point).dot(a)).Length for vx in f.Vertexes)
            seg = ("cone", round(rmax, 4), round(min(ts), 4), round(max(ts), 4), inner)
        else:
            seg = ("cyl", round(s.Radius, 4), round(min(ts), 4), round(max(ts), 4), inner)
        for g in groups:
            if g["axis"].cross(a).Length < 1e-6 and (g["point"] - point).Length < 1e-3:
                g["parts"][seg] = g["parts"].get(seg, 0) + (u1 - u0)
                break
        else:
            groups.append({"axis": a, "point": point, "parts": {seg: u1 - u0}})
    out = []
    for g in groups:
        for inner in (True, False):
            segs = sorted((r, t0, t1) for (k, r, t0, t1, i), span in g["parts"].items()
                          if k == "cyl" and i == inner and span > 1.5 * math.pi)
            if not segs:
                continue
            cones = sorted((r, t0, t1) for (k, r, t0, t1, i), span in g["parts"].items()
                           if k == "cone" and i == inner and span > 1.5 * math.pi)
            out.append({"inner": inner, "axis": g["axis"], "point": g["point"], "segs": segs, "cones": cones})
    return out


def _on_line(bore, point, direction=None, tol=0.02):
    a = bore["axis"]
    if direction is not None and V(direction).cross(a).Length > 1e-4 * max(1.0, V(direction).Length):
        return False
    d = point - bore["point"]
    return (d - a * d.dot(a)).Length < tol


def _face_of(feature, name, body):
    """Fläche name eines DressUp-Schritts im Zustand davor, in Weltlage"""
    try:
        i = list(feature.Bodies).index(body)
        base = feature.BaseFeatures[i] if i < len(feature.BaseFeatures) else None
    except ValueError:
        return None
    if base is None or base.Shape.isNull():
        return None
    try:
        face = base.Shape.getElement(name).copy()
    except Exception:
        return None
    face.transformShape(component_place(body).toMatrix(), True)
    return face


def _elements(feature, body):
    """Elemente des Schritts, die zu body gehören"""
    names = list(feature.Edges)
    idx = list(getattr(feature, "ElementBodies", []) or [])
    try:
        mine = list(feature.Bodies).index(body)
    except ValueError:
        return []
    return [n for k, n in enumerate(names) if (idx[k] if k < len(idx) else 0) == mine]


def _thread_name(size, standard):
    """"M5x0.8" → "M5" für ISO-Regelgewinde; Feingewinde und Zoll bleiben ausgeschrieben"""
    if standard == "ISO metric" and "x" in size:
        return size.split("x")[0]
    return size


def _active(o):
    return not getattr(o, "Suppressed", False) and "Invalid" not in o.State


def annotate(doc, body, found, w):
    """Beschriftet die Bohrungen/Wellen in found (bores) mit dem, was die Schritte wissen: "text"; Wellen ohne
    Bedeutung (kein Gewinde, keine Passung) fallen weg"""
    shape = world_shape(body)
    for b in found:
        b["notes"] = []
    for o in doc.Objects:
        if not _active(o):
            continue
        if o.TypeId == "Design::Hole" and o.Sketch is not None and body in o.Bodies:
            place = component_place(o.Sketch)
            centers = [place.multVec(c.Point) for c in o.Sketch.Shape.childShapes() if c.ShapeType == "Vertex"]
            direction = place.Rotation.multVec(o.Sketch.Placement.Rotation.multVec(V(0, 0, -1)))
            for b in found:
                if b["inner"] and any(_on_line(b, c, direction) for c in centers):
                    b["hole"] = o
        elif o.TypeId == "Design::Fastener" and body in o.Bodies:
            pos, direction = V(o.Position), V(o.Direction)
            for b in found:
                if b["inner"] and _on_line(b, pos, direction):
                    b["fastener"] = (o, o.Bodies[0] == body)  # oben ist der erste Körper (makeFastener)
        elif o.TypeId in ("Design::Thread", "Design::Fitting") and body in o.Bodies:
            for name in _elements(o, body):
                face = _face_of(o, name, body)
                if face is None or not isinstance(face.Surface, Part.Cylinder):
                    continue
                a, point = _canonical(V(face.Surface.Axis), V(face.Surface.Center))
                for b in found:
                    if _on_line(b, point, a):
                        b["thread" if o.TypeId == "Design::Thread" else "fit"] = o
    for b in found:
        b["text"] = describe(b, shape, w)
    return [b for b in found if b["inner"] or "thread" in b or "fit" in b]


def _through(b, shape):
    a, p = b["axis"], b["point"]
    ts = [t for _, t0, t1 in b["segs"] for t in (t0, t1)] + [t for _, t0, t1 in b["cones"] for t in (t0, t1)]
    t0, t1 = min(ts), max(ts)
    outside = [not shape.isInside(p + a * t, 1e-6, True) for t in (t0 - 0.05, t1 + 0.05)]
    return outside, t1 - t0


def describe(b, shape, w):
    """Text der Bohrung bzw. Welle in der Sprache von w"""
    bore = min(b["segs"])  # kleinster Durchmesser: die eigentliche Bohrung
    d = 2 * bore[0]
    (open0, open1), length = _through(b, shape)
    through = open0 and open1
    depth = w("through") if through else "× %s %s" % (w.num(length), w("deep"))
    heads = [s for s in b["segs"] if s[0] > bore[0] + 1e-6]
    extra = ""
    if heads:
        h = max(heads)
        extra = ", %s Ø%s × %s" % (w("cbore"), w.num(2 * h[0]), w.num(h[2] - h[1]))
    elif b["cones"]:
        c = max(b["cones"])
        extra = ", %s Ø%s" % (w("csink"), w.num(2 * c[0]))
    hole = b.get("hole")
    if hole is not None:
        size = _thread_name(hole.Size, hole.Standard) if hole.Standard != "Custom" else ""
        if hole.ThreadDesignation:
            text = "%s %s %s" % (size, w("thread"), w("through") if hole.ThroughAll else
                                 "× %s %s" % (w.num(hole.Depth.Value), w("deep")))
        elif size:
            text = "Ø%s %s (%s %s %s)" % (w.num(hole.Diameter.Value), depth, w("clear"), size, w.fit(hole.Fit))
        else:
            text = "Ø%s %s" % (w.num(hole.Diameter.Value), depth)
        if hole.HoleType == "Counterbore":
            extra = ", %s Ø%s × %s" % (w("cbore"), w.num(hole.HeadDiameter.Value), w.num(hole.HeadDepth.Value))
        elif hole.HoleType == "Countersink":
            extra = ", %s %s° Ø%s" % (w("csink"), w.num(hole.CountersinkAngle.Value, 0), w.num(hole.HeadDiameter.Value))
        text += extra
    elif "fastener" in b:
        f, top = b["fastener"]
        if top:
            text = "Ø%s %s, %s %s %s%s" % (w.num(d), w("through"), w("for"), f.Screw, f.Size, extra)
        elif f.Bottom == "Tapped hole":
            text = "%s %s %s" % (f.Size, w("thread"), depth)
        elif f.Bottom == "Heat-set insert":
            text = "Ø%s %s, %s %s" % (w.num(d), depth, w("insert"), f.Size)
        else:
            text = "Ø%s %s, %s %s" % (w.num(d), depth, w("nut"), f.Size)
    elif "thread" in b:
        t = b["thread"]
        size = t.AutoSize or t.ThreadSize
        name = _thread_name(size, t.Standard) if t.Standard != "Custom" else "P %s" % w.num(t.Pitch.Value)
        lh = " LH" if t.LeftHanded else ""
        text = "%s%s %s" % (name, lh, w("inner") if b["inner"] else "%s, L %s" % (w("outer"), w.num(length)))
    else:
        text = "Ø%s %s%s" % (w.num(d), depth, extra) if b["inner"] else "%s Ø%s" % (w("shaft"), w.num(d))
    # Passung gilt für jede Bohrung und Welle, egal welcher Schritt sie gemacht hat
    if "fit" in b:
        fit = b["fit"]
        nominal = fit.UsedNominal.Value or d
        if "/" in fit.Fit:  # ISO: das Toleranzfeld bestimmt den Durchmesser
            cls = fit.Fit.split("/")[0 if b["inner"] else 1]
            text = ("Ø%s %s" % (w.num(nominal), cls)) + (" " + (depth + extra) if b["inner"] else "")
            if fit.Play:
                text += " (%s %s)" % (w("play"), fit.Play)
        else:
            text += " (%s %s, %s mm)" % (w("printfit"), w.fit(fit.Fit.split()[-1]), w.num(fit.Clearance.Value))
    return text


# --- Blatt aufbauen ----------------------------------------------------------------------------------------------

class Page:
    """Inhalt eines Blatts in Papier-mm (Ursprung unten links): Linienzüge mit Stil und Texte"""

    def __init__(self, width, height):
        self.width, self.height = width, height
        self.items = []

    def line(self, style, pts):
        self.items.append(("line", style, [tuple(p) for p in pts]))

    def text(self, x, y, size, s, anchor="l", bold=False):
        self.items.append(("text", x, y, size, s, anchor, bold))

    def rect(self, x0, y0, x1, y1, style="thin"):
        self.line(style, [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)])

    def texts(self):
        return [i[4] for i in self.items if i[0] == "text"]


def _arrow(page, tip, direction):
    dx, dy = direction
    n = math.hypot(dx, dy) or 1
    dx, dy = dx / n, dy / n
    for s in (1, -1):  # 30° offene Pfeilspitze, 2,5 mm
        c, sn = math.cos(math.radians(15)), s * math.sin(math.radians(15))
        page.line("thin", [tip, (tip[0] - 2.5 * (dx * c - dy * sn), tip[1] - 2.5 * (dy * c + dx * sn))])


def dimension(page, p0, p1, offset, text, vertical):
    """Maß zwischen p0 und p1 (Papier), um offset quer verschoben (Hilfslinien), Zahl in der Mitte über der Maßlinie"""
    if vertical:
        x = p0[0] + offset
        a, b = (x, p0[1]), (x, p1[1])
        for q in (p0, p1):
            page.line("thin", [(q[0] + math.copysign(1, offset), q[1]), (x + math.copysign(1.5, offset), q[1])])
    else:
        y = p0[1] + offset
        a, b = (p0[0], y), (p1[0], y)
        for q in (p0, p1):
            page.line("thin", [(q[0], q[1] + math.copysign(1, offset)), (q[0], y + math.copysign(1.5, offset))])
    page.line("thin", [a, b])
    _arrow(page, a, (a[0] - b[0], a[1] - b[1]))
    _arrow(page, b, (b[0] - a[0], b[1] - a[1]))
    mid = (0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1]))
    if vertical:
        page.items.append(("text", mid[0] - 1, mid[1], 3.0, text, "c", False, 90))
    else:
        page.text(mid[0], mid[1] + 1, 3.0, text, "c")


def _scale_text(s):
    return "%d:1" % round(s) if s >= 1 else "1:%d" % round(1 / s)


def _fits(width, height, need_w, need_h, s):
    region_w = width - FRAME_LEFT - FRAME - RIGHT - 2 * GAP
    region_h = height - 2 * FRAME - 2 * GAP
    return need_w * s <= region_w and need_h * s <= region_h


def choose_paper(sizes):
    """(Papiername, Breite, Höhe, Maßstab): Vorderansicht + Seitenansicht nebeneinander, Draufsicht darunter. Größter
    Normmaßstab auf A4; A3 nur, wenn A4 verkleinern müsste und A3 größer zeigt"""
    (fw, fh), (tw, th), (lw, lh) = sizes
    need_w, need_h = fw + lw, fh + th
    best = []
    for name, width, height in PAPERS:
        s = next((s for s in SCALES if _fits(width, height, need_w, need_h, s)), SCALES[-1])
        best.append((name, width, height, s))
    a4, a3 = best
    return a3 if a4[3] < 1 and a3[3] > a4[3] else a4


def sheet(doc, body, w, info=None):
    """Seiten (meist eine) für body"""
    info = info or {}
    shape = world_shape(body)
    views = {}
    for name, z, x in VIEWS:
        vis, hid = project(shape, z, x)
        views[name] = {"frame": frame(z, x), "vis": vis, "hid": hid, "box": box2d(vis + hid)}
    sizes = [(v["box"][2] - v["box"][0], v["box"][3] - v["box"][1]) for v in (views["front"], views["top"], views["left"])]
    paper, width, height, s = choose_paper(sizes)
    page = Page(width, height)
    page.rect(FRAME_LEFT, FRAME, width - FRAME, height - FRAME, "frame")

    # Lage: Vorderansicht oben links, Draufsicht darunter, Seitenansicht rechts daneben (Methode 1)
    left = FRAME_LEFT + GAP
    top = height - FRAME - GAP * 0.6
    fw, fh = sizes[0]
    origin = {"front": (left, top - fh * s), "top": (left, top - fh * s - GAP - sizes[1][1] * s),
              "left": (left + fw * s + GAP, top - fh * s)}

    def paper_xy(name, x, y):
        box = views[name]["box"]
        return (origin[name][0] + (x - box[0]) * s, origin[name][1] + (y - box[1]) * s)

    for name in ("front", "top", "left"):
        for style, polys in (("hidden", views[name]["hid"]), ("visible", views[name]["vis"])):
            for pl in polys:
                page.line(style, [paper_xy(name, x, y) for x, y in pl])

    # Hauptmaße: Breite unter der Vorderansicht, Höhe links daneben, Tiefe links der Draufsicht
    def corner(name, i, j):
        box = views[name]["box"]
        return paper_xy(name, box[2 * i], box[1 + 2 * j])
    dimension(page, corner("front", 0, 0), corner("front", 1, 0), -GAP / 2, w.num(sizes[0][0]), False)
    dimension(page, corner("front", 0, 0), corner("front", 0, 1), -GAP / 2, w.num(sizes[0][1]), True)
    dimension(page, corner("top", 0, 0), corner("top", 0, 1), -GAP / 2, w.num(sizes[1][1]), True)

    # Bohrungen: in der Ansicht, in der sie rund erscheinen, mit Mittellinienkreuz und Kennung
    found = annotate(doc, body, bores(shape), w)
    rows = {"front": [], "top": [], "left": [], None: []}
    for b, ident in zip(found, identify(found)):
        where = None
        for name in ("top", "front", "left"):
            if views[name]["frame"][0].cross(b["axis"]).Length < 1e-6:
                where = name
                break
        r = max(seg[0] for seg in b["segs"])
        if where is not None:
            fr = views[where]["frame"]
            cx, cy = to2d(b["point"], fr)
            px, py = paper_xy(where, cx, cy)
            ext = r * s + 1.5
            page.line("center", [(px - ext, py), (px + ext, py)])
            page.line("center", [(px, py - ext), (px, py + ext)])
            page.text(px + 0.75 * r * s + 0.8, py + 0.75 * r * s + 0.8, 2.5, ident)
            box = views[where]["box"]
            rows[where].append((ident, w.num(cx - box[0]), w.num(cy - box[1]), b["text"]))
        else:
            rows[None].append((ident, "", "", b["text"]))
        # Achse als Mittellinie in den Ansichten, in denen die Bohrung von der Seite zu sehen ist
        ts = [t for _, t0, t1 in b["segs"] for t in (t0, t1)]
        for name in ("front", "top", "left"):
            fr = views[name]["frame"]
            if abs(fr[0].dot(b["axis"])) < 1e-6:
                a = paper_xy(name, *to2d(b["point"] + b["axis"] * (min(ts) - 1.5 / s), fr))
                c = paper_xy(name, *to2d(b["point"] + b["axis"] * (max(ts) + 1.5 / s), fr))
                page.line("center", [a, c])

    # rechte Spalte: Isometrie oben, Schriftfeld unten, dazwischen die Tabelle
    col = width - FRAME - RIGHT
    vis, _ = project(shape, ISO[0], ISO[1], hidden=False)
    if vis:
        box = box2d(vis)
        iso_h = min(70.0, height - 2 * FRAME - TITLE_H - 60)
        k = min((RIGHT - 10) / max(box[2] - box[0], 1e-9), iso_h / max(box[3] - box[1], 1e-9))
        ox = col + (RIGHT - (box[2] - box[0]) * k) / 2
        oy = height - FRAME - 5 - iso_h + (iso_h - (box[3] - box[1]) * k) / 2
        for pl in vis:
            page.line("visible", [(ox + (x - box[0]) * k, oy + (y - box[1]) * k) for x, y in pl])
        page.text(col + RIGHT / 2, height - FRAME - 9 - iso_h, 2.2, w("iso"), "c")
        table_top = height - FRAME - 14 - iso_h
    else:
        table_top = height - FRAME - 6

    lines = []
    for name in ("top", "front", "left", None):
        rows[name].sort(key=lambda r: (r[0][0], int(r[0][1:])))
        if rows[name]:
            head = w("features") if name is None else "%s – %s %s" % (w("holes"), w("datum"), w(name))
            lines.append(("head", head))
            lines.extend(("row", r) for r in rows[name])
    gears = gear_rows(doc, body, w)
    for title, values in gears:  # F8: Verzahnung, ohne X/Y-Spalten
        lines.append(("title", title))
        lines.extend(("row", (sign, "", "", value)) for sign, value in values)
    pages = [page]
    _title(page, w, info, body, s, paper)
    y = table_top
    bottom = FRAME + TITLE_H + 3
    cur = page
    for kind, data in lines:
        if y - ROW < bottom:
            cur.text(col + 2, y - 3.5, 2.2, w("more"))
            cur = Page(width, height)
            cur.rect(FRAME_LEFT, FRAME, width - FRAME, height - FRAME, "frame")
            _title(cur, w, info, body, s, paper)
            pages.append(cur)
            col, y, bottom = FRAME_LEFT + 5, height - FRAME - 6, FRAME + 6
        if kind == "title":
            cur.text(col + 2, y - 3.5, 2.3, data, bold=True)
            cur.line("thin", [(col + 1, y - ROW + 0.4), (col + RIGHT - 1, y - ROW + 0.4)])
        elif kind == "head":
            cur.text(col + 2, y - 3.5, 2.3, data, bold=True)
            y -= ROW
            cur.text(col + 2, y - 3.5, 2.2, w("id"), bold=True)
            cur.text(col + 22, y - 3.5, 2.2, "X", "r", bold=True)
            cur.text(col + 36, y - 3.5, 2.2, "Y", "r", bold=True)
            cur.text(col + 40, y - 3.5, 2.2, w("what"), bold=True)
            cur.line("thin", [(col + 1, y - ROW + 0.4), (col + RIGHT - 1, y - ROW + 0.4)])
        else:
            ident, x, yy, what = data
            cur.text(col + 2, y - 3.5, 2.2, ident)
            cur.text(col + 22, y - 3.5, 2.2, x, "r")
            cur.text(col + 36, y - 3.5, 2.2, yy, "r")
            for k, part in enumerate(_wrap(what, 34)):
                if k:
                    y -= ROW * 0.8
                cur.text(col + 40, y - 3.5, 2.2, part)
        y -= ROW
    for n, p in enumerate(pages, 1):
        p.text(width - FRAME - RIGHT / 2 - 2, FRAME + 2.2, 2.5, "%s %d/%d" % (w("sheet"), n, len(pages)), "r")
    for p in pages:
        p.meta = {"scale": s, "paper": paper, "holes": [r for v in rows.values() for r in v], "gears": gears}
    return pages


GEAR_TYPES = ("Spur Gear", "Ring Gear", "Gear Rack", "GT2 Pulley")


def span_width(m, z, alpha_deg, x=0.0, backlash=0.0):
    """Zahnweite W_k über k Zähne (Stirnrad außen, gerade Zähne): W = m cos α [π(k − ½) + z inv α] + 2xm sin α, das
    Flankenspiel macht jeden Zahn am Teilkreis um backlash dünner. k so, dass der Messschieber nahe am Teilkreis
    anliegt: k = z·α/180° + ½ (gerundet), mindestens 2. Rückgabe (k, W)"""
    a = math.radians(alpha_deg)
    k = max(2, int(round(z * alpha_deg / 180 + 0.5)))
    w = m * math.cos(a) * (math.pi * (k - 0.5) + z * (math.tan(a) - a)) + 2 * x * m * math.sin(a)
    return k, w - backlash * math.cos(a)


def gear_rows(doc, body, w):
    """F8: je Zahnrad-Schritt des Körpers die Verzahnung, zum Fertigen und Nachmessen: [(Überschrift, [(Zeichen,
    Wert und Bedeutung)])]"""
    out = []
    for o in doc.Objects:
        if o.TypeId != "Design::Primitive" or o.Type not in GEAR_TYPES or body not in o.Bodies or not _active(o):
            continue
        m, z, a = o.Module.Value, int(o.Teeth), o.PressureAngle.Value
        mm = lambda v: w.num(v) + " mm"
        rows = []
        if o.Type == "GT2 Pulley":
            d = z * 2 / math.pi
            rows = [("z", "%d %s" % (z, w("teeth"))), ("p", "2 mm %s (GT2)" % w("pitch")),
                    ("d", "%s %s" % (mm(d), w("pitchd"))), ("da", "%s %s" % (mm(d - 0.508), w("outside")))]
        else:
            rows = [("m", "%s %s" % (mm(m), w("module"))), ("z", "%d %s" % (z, w("teeth"))),
                    ("α", "%s° %s" % (w.num(a), w("pressure")))]
            beta = o.HelixAngle.Value
            if abs(beta) > 1e-9:
                rows.append(("β", "%s° %s%s" % (w.num(beta), w("helix"), ", " + w("herring") if o.Herringbone else "")))
            if o.Type == "Spur Gear":
                x = o.ProfileShift
                if abs(x) > 1e-9:
                    rows.append(("x", "%s %s" % (w.num(x), w("shift"))))
                rows += [("d", "%s %s" % (mm(m * z), w("pitchd"))), ("da", "%s %s" % (mm(m * (z + 2 + 2 * x)), w("tipd"))),
                         ("df", "%s %s" % (mm(m * (z - 2.5 + 2 * x)), w("rootd")))]
                if abs(beta) < 1e-9:
                    k, width = span_width(m, z, a, x, o.Backlash.Value)
                    rows.append(("W%d" % k, "%s %s" % (mm(width), w("span") % k)))
            elif o.Type == "Ring Gear":
                rows += [("d", "%s %s" % (mm(m * z), w("pitchd"))), ("da", "%s %s" % (mm(m * (z - 2)), w("tipd"))),
                         ("df", "%s %s" % (mm(m * (z + 2.5)), w("rootd")))]
            else:
                rows += [("p", "%s %s" % (mm(math.pi * m), w("pitch"))), ("l", "%s %s" % (mm(z * math.pi * m), w("length")))]
            if o.Backlash.Value > 0:
                rows.append(("j", "%s %s" % (mm(o.Backlash.Value), w("backlash"))))
        out.append((w(o.Type), rows))
    return out


def identify(found):
    """Kennungen A1, A2 … je gleichem Text (gleiche Bohrung = gleicher Buchstabe), in der Reihenfolge von found"""
    letters, counts, out = {}, {}, []
    for b in found:
        letter = letters.setdefault(b["text"], chr(ord("A") + len(letters)) if len(letters) < 26 else "Z")
        counts[letter] = counts.get(letter, 0) + 1
        out.append("%s%d" % (letter, counts[letter]))
    return out


def measurable(doc, de=None):
    """C12 Nachmessen: je Körper des Werkstattblatts seine runden Maße mit derselben Kennung wie auf dem Blatt.
    [{"body", "id", "inner", "diameter", "text"}]; diameter ist der gezeichnete (kleinste) Durchmesser. F8: je
    Stirnrad mit geraden Zähnen die Zahnweite W_k wie in der Verzahnungstabelle ("span": True, diameter = W_k so, wie
    sie gezeichnet ist, also schon mit dem gelernten Ausgleich: gemessen minus das ist, was der Drucker dazutut)"""
    import DesignCalibrate
    w = Words(german() if de is None else de)
    out = []
    for body in drawing_bodies(doc):
        found = annotate(doc, body, bores(world_shape(body)), w)
        for b, ident in zip(found, identify(found)):
            seg = min(b["segs"]) if b["inner"] else max(b["segs"])
            out.append({"body": body.Name, "label": body.Label, "id": ident, "inner": b["inner"],
                        "diameter": round(2 * seg[0], 4), "text": b["text"]})
        for o in doc.Objects:
            if (o.TypeId == "Design::Primitive" and o.Type == "Spur Gear" and body in o.Bodies and _active(o)
                    and abs(o.HelixAngle.Value) < 1e-9):
                a = o.PressureAngle.Value
                play = max(0.0, o.Backlash.Value + DesignCalibrate.gear_span() / math.cos(math.radians(a)))
                k, width = span_width(o.Module.Value, int(o.Teeth), a, o.ProfileShift, play)
                out.append({"body": body.Name, "label": body.Label, "id": "W%d" % k, "inner": False, "span": True,
                            "diameter": round(width, 4),
                            "text": "%s z%d: %s" % (w(o.Type), int(o.Teeth), w("span") % k)})
    return out


def _wrap(text, n):
    words, out, cur = text.split(" "), [], ""
    for word in words:
        if cur and len(cur) + 1 + len(word) > n:
            out.append(cur)
            cur = word
        else:
            cur = (cur + " " + word).strip()
    return out + [cur] if cur else out


def _title(page, w, info, body, s, paper):
    """Schriftfeld unten rechts (100 × 42 mm)"""
    import Design
    x0, x1 = page.width - FRAME - RIGHT, page.width - FRAME
    y0 = FRAME
    page.rect(x0, y0, x1, y0 + TITLE_H)
    rows = [y0 + 32, y0 + 24, y0 + 16, y0 + 8]
    for y in rows:
        page.line("thin", [(x0, y), (x1, y)])
    mid = x0 + RIGHT / 2
    page.line("thin", [(mid, y0), (mid, rows[0])])

    def cell(x, y, label, value, size=3.0):
        page.text(x + 1.5, y + 5.6, 1.8, label)
        page.text(x + 1.5, y + 1.6, size, value)
    name = info.get("title") or body.Label
    page.text(x0 + 1.5, y0 + 38.5, 1.8, w("title"))
    page.text(x0 + 1.5, y0 + 33.6, 4.2, name, bold=True)
    mat = getattr(body, "ShapeMaterial", None)
    mat_name = mat.Name if mat is not None and getattr(mat, "Name", "") not in ("", "Default") else ""
    try:
        kg = Design.mass(body) if mat_name else 0
    except Exception:
        kg = 0
    cell(x0, rows[1], w("material"), mat_name or w("none"))
    cell(mid, rows[1], w("mass"), ("%s g" % w.num(kg * 1000, 1) if kg < 1 else "%s kg" % w.num(kg, 3)) if kg else "–")
    cell(x0, rows[2], w("scale"), "%s (%s)" % (_scale_text(s), paper))
    cell(mid, rows[2], w("projection"), w("method"), 2.2)
    cell(x0, rows[3], w("tolerance"), "ISO 2768-m")
    cell(mid, rows[3], w("units"), w("mm"))
    cell(x0, y0, w("date"), info.get("date") or datetime.date.today().strftime("%d.%m.%Y" if w.de else "%Y-%m-%d"))
    page.text(mid + 1.5, y0 + 5.6, 1.8, w("version"))
    page.text(mid + 1.5, y0 + 2.2, 2.4, info.get("version") or "–")
    page.text(x1 - 1.5, y0 + TITLE_H + 1, 1.8, w("made"), "r")


def drawing_bodies(doc, bodies=None):
    """Sichtbare Körper ohne Normteile (gekauft, nicht gefertigt) und ohne die Schrauben von „Schraube hier“"""
    import Design
    if bodies:
        return [b for b in bodies if b.TypeId == "Design::Body" and not b.Shape.isNull()]
    screws = set()
    for o in doc.Objects:
        if o.TypeId == "Design::Fastener" and len(o.Bodies) > 2:
            screws.add(o.Bodies[2].Name)
    out = []
    for b in doc.Objects:
        if b.TypeId != "Design::Body" or not b.Visibility or b.Shape.isNull() or b.Name in screws:
            continue
        tip = getattr(b, "Tip", None)
        if tip is not None and tip.TypeId == "Design::Primitive" and Design.partName(tip):
            continue
        out.append(b)
    return out


def design_info(doc, w):
    info = {"title": None, "version": None}
    try:
        import DesignVersions
        if doc.FileName:
            named = [v for v in DesignVersions.versions(doc.FileName) if v["title"]]
            if named:
                info["version"] = named[0]["title"]
    except Exception:
        pass
    return info


def pages(doc, bodies=None, de=None):
    w = Words(german() if de is None else de)
    info = design_info(doc, w)
    out = []
    targets = drawing_bodies(doc, bodies)
    for body in targets:
        if len(targets) == 1 and doc.Label not in ("Unnamed", ""):
            info["title"] = doc.Label if body.Label.startswith(("Body", "Körper")) else body.Label
        out.extend(sheet(doc, body, w, info))
        info["title"] = None
    return out


# --- Schreiben ---------------------------------------------------------------------------------------------------

STYLES = {  # Linienbreite in mm, Strichmuster in mm, DXF-Ebene
    "visible": (0.5, None, "VISIBLE"),
    "hidden": (0.25, (2.0, 1.0), "HIDDEN"),
    "center": (0.18, (6.0, 1.0, 1.0, 1.0), "CENTER"),
    "thin": (0.18, None, "DIMENSIONS"),
    "frame": (0.7, None, "FRAME"),
}


def _width(text, size):
    """Breite in Helvetica, genähert (für zentrierte und rechtsbündige Texte)"""
    total = 0.0
    for c in text:
        total += 0.278 if c in " .,:;!|il'()[]/-" else 0.556 if c.isdigit() or c.islower() else 0.667
    return total * size


def _pdf_string(s):
    b = s.encode("cp1252", "replace")
    return b"(" + b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"


def _content(page):
    out = [b"%.5f 0 0 %.5f 0 0 cm 1 J 1 j" % (PT, PT)]
    style = None
    for item in page.items:
        if item[0] == "line":
            _, st, pts = item
            if st != style:
                width, dash, _ = STYLES[st]
                out.append(b"%.3f w [%s] 0 d" % (width, b" ".join(b"%.2f" % d for d in (dash or ()))))
                style = st
            out.append(b"%.3f %.3f m " % pts[0] + b" ".join(b"%.3f %.3f l" % p for p in pts[1:]) + b" S")
        else:
            _, x, y, size, s, anchor, bold = item[:7]
            angle = item[7] if len(item) > 7 else 0
            shift = {"l": 0, "c": 0.5, "r": 1}[anchor] * _width(s, size)
            font = b"/F2" if bold else b"/F1"
            if angle:
                out.append(b"BT %s %.2f Tf 0 1 -1 0 %.3f %.3f Tm %s Tj ET" % (font, size, x, y - shift, _pdf_string(s)))
            else:
                out.append(b"BT %s %.2f Tf %.3f %.3f Td %s Tj ET" % (font, size, x - shift, y, _pdf_string(s)))
    return b"\n".join(out)


def write_pdf(path, pages_):
    objs = [None, None,
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
    kids = []
    for page in pages_:
        content = _content(page)
        objs.append(b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream")
        objs.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.2f %.2f] /Resources << /Font << /F1 3 0 R "
                    b"/F2 4 0 R >> >> /Contents %d 0 R >>" % (page.width * PT, page.height * PT, len(objs)))
        kids.append(len(objs))
    objs[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objs[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(b"%d 0 R" % k for k in kids), len(kids))
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    with open(path, "wb") as f:
        f.write(out)


def _dxf_text(s):
    return s.replace("Ø", "%%c").replace("°", "%%d").replace("±", "%%p")


def write_dxf(path, page):
    """DXF R12 in Papier-mm: Ebenen je Linienart, Linientypen DASHED und CENTER"""
    g = []

    def add(*pairs):
        for code, value in zip(pairs[::2], pairs[1::2]):
            g.extend((str(code), str(value)))
    add(0, "SECTION", 2, "HEADER", 9, "$ACADVER", 1, "AC1009", 9, "$INSUNITS", 70, 4, 9, "$DWGCODEPAGE", 3, "ANSI_1252",
        0, "ENDSEC")
    add(0, "SECTION", 2, "TABLES", 0, "TABLE", 2, "LTYPE", 70, 3)
    for name, desc, pattern in (("CONTINUOUS", "Solid line", ()), ("DASHED", "__ __ __", (2.0, -1.0)),
                                ("CENTER", "____ _ ____", (6.0, -1.0, 1.0, -1.0))):
        add(0, "LTYPE", 2, name, 70, 0, 3, desc, 72, 65, 73, len(pattern), 40, "%.2f" % sum(abs(p) for p in pattern))
        for p in pattern:
            add(49, "%.2f" % p)
    add(0, "ENDTAB", 0, "TABLE", 2, "LAYER", 70, len(STYLES) + 1)
    for st, (width, dash, layer) in STYLES.items():
        add(0, "LAYER", 2, layer, 70, 0, 62, 7, 6, {"hidden": "DASHED", "center": "CENTER"}.get(st, "CONTINUOUS"))
    add(0, "LAYER", 2, "TEXT", 70, 0, 62, 7, 6, "CONTINUOUS", 0, "ENDTAB", 0, "ENDSEC")
    add(0, "SECTION", 2, "ENTITIES")
    for item in page.items:
        if item[0] == "line":
            layer = STYLES[item[1]][2]
            pts = item[2]
            for a, b in zip(pts, pts[1:]):
                add(0, "LINE", 8, layer, 10, "%.4f" % a[0], 20, "%.4f" % a[1], 30, 0,
                    11, "%.4f" % b[0], 21, "%.4f" % b[1], 31, 0)
        else:
            _, x, y, size, s, anchor, bold = item[:7]
            angle = item[7] if len(item) > 7 else 0
            align = {"l": 0, "c": 1, "r": 2}[anchor]
            add(0, "TEXT", 8, "TEXT", 10, "%.4f" % x, 20, "%.4f" % y, 30, 0, 40, "%.3f" % size, 1, _dxf_text(s))
            if angle:
                add(50, angle)
            if align:
                add(72, align, 11, "%.4f" % x, 21, "%.4f" % y, 31, 0)
    add(0, "ENDSEC", 0, "EOF")
    with open(path, "w", encoding="cp1252", errors="replace", newline="\r\n") as f:
        f.write("\n".join(g) + "\n")


def write(doc, path, bodies=None, de=None):
    """Werkstattblatt nach path (.pdf: alle Blätter in einer Datei; .dxf: je Blatt eine Datei, ab dem zweiten mit
    -2, -3 … im Namen). Liefert die geschriebenen Dateien; ValueError, wenn es keinen Körper gibt"""
    result = pages(doc, bodies, de)
    if not result:
        raise ValueError("There is no body for a workshop sheet")
    if path.lower().endswith(".dxf"):
        stem = path[:-4]
        files = [path if i == 0 else "%s-%d.dxf" % (stem, i + 1) for i in range(len(result))]
        for f, page in zip(files, result):
            write_dxf(f, page)
        return files
    write_pdf(path, result)
    return [path]
