# SPDX-License-Identifier: LGPL-2.1-or-later
"""E17 Laser: die Platten eines Designs flach aufs Blatt legen und als DXF schreiben. Jede Kontur ist um die halbe
Schnittbreite (Kerf) nach außen versetzt, Löcher entsprechend enger, so stimmen die Maße nach dem Schneiden. Je
Plattendicke ein Material, je Blatt eine Datei."""
import math

import FreeCAD as App
import Part
import Design

GAP = 5.0  # mm zwischen den Teilen und zum Rand des Blatts


def settings():
    """Schnittbreite, Breite und Höhe des Blatts aus den Einstellungen"""
    p = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD")
    return p.GetFloat("LaserKerf", 0.15), p.GetFloat("SheetWidth", 600), p.GetFloat("SheetHeight", 400)


def flat(face):
    """Fläche in die XY-Ebene gedreht (Normale nach +Z), so dass ihre längere Seite waagrecht liegt"""
    f = face.copy()
    n = f.Surface.Axis
    f.transformShape(App.Placement(App.Vector(), App.Rotation(n, App.Vector(0, 0, 1))).toMatrix())
    bb = f.BoundBox
    if bb.YLength > bb.XLength + 1e-9:
        f.rotate(App.Vector(), App.Vector(0, 0, 1), 90)
    return f


def _plain(wire):
    """der Rand aus Linien und Kreisbögen: Freiformkanten (Zahnflanken) als Linienzug, 0,01 mm genau wie im DXF.
    makeOffset2D hing an den 120 BSpline-Flanken eines Zahnrads minutenlang (Fuzz 15, Seed 19)"""
    if all(isinstance(e.Curve, (Part.Line, Part.Circle)) for e in wire.Edges):
        return wire
    pts = []
    for e in wire.OrderedEdges:
        p = e.discretize(QuasiDeflection=0.01)
        if e.Orientation == "Reversed":
            p.reverse()
        pts += p[1:] if pts else p
    pts[-1] = pts[0]
    return Part.makePolygon(pts)


def widen(face, d):
    """Kontur um d nach außen, Löcher um d enger. Jeder Rand als eigene Fläche versetzt: am Ganzen hängt die Richtung
    an der Orientierung der Fläche (eine Unterseite ließ die Löcher wachsen)"""
    outer = Part.Face(_plain(face.OuterWire)).makeOffset2D(d, join=0)  # Bögen an den Ecken: der Strahl ist rund
    holes = [Part.Face(_plain(w)).makeOffset2D(-d, join=0) for w in face.Wires if not w.isSame(face.OuterWire)]
    return outer.cut(holes).Faces[0] if holes else outer


def parts(bodies, kerf=0.0):
    """(Name, Dicke, flache Kontur) je Platte, um kerf/2 nach außen versetzt; dazu die Namen der Körper (oder Teile),
    die keine Platte sind"""
    out, skipped = [], []
    for b in bodies:
        solids = b.Shape.Solids
        for k, solid in enumerate(solids):
            name = b.Label if len(solids) == 1 else "%s %d" % (b.Label, k + 1)
            r = Design.plate(solid)
            if not r:
                skipped.append(name)
                continue
            face, thickness = r
            f = flat(face)
            if kerf > 0:
                f = widen(f, kerf / 2)
            out.append((name, round(thickness, 3), f))
    return out, skipped


def layout(items, width, height):
    """Regalpacken: die höchsten Teile zuerst, Reihe für Reihe, ein neues Blatt, wenn keine Reihe mehr passt.
    items: [(Name, Fläche)]; liefert Blätter [[(Name, verschobene Fläche)]]. ValueError, wenn ein Teil nicht aufs Blatt
    passt. ponytail: keine Drehung außer 0/90°, kein Verschachteln; Upgrade wäre ein Nesting-Verfahren"""
    sheets, cur, x, y, row = [], [], GAP, GAP, 0.0
    for name, f in sorted(items, key=lambda it: -it[1].BoundBox.YLength):
        bb = f.BoundBox
        if bb.XLength + 2 * GAP > width + 1e-9 or bb.YLength + 2 * GAP > height + 1e-9:
            raise ValueError("%s (%.0f × %.0f mm) is larger than the laser sheet (%.0f × %.0f mm)"
                             % (name, bb.XLength, bb.YLength, width, height))
        if x + bb.XLength + GAP > width + 1e-9:
            x, y, row = GAP, y + row + GAP, 0.0
        if y + bb.YLength + GAP > height + 1e-9:
            sheets.append(cur)
            cur, x, y, row = [], GAP, GAP, 0.0
        g = f.copy()
        g.translate(App.Vector(x - bb.XMin, y - bb.YMin, 0))
        cur.append((name, g))
        x += bb.XLength + GAP
        row = max(row, bb.YLength)
    if cur:
        sheets.append(cur)
    return sheets


def _angle(center, p):
    return math.degrees(math.atan2(p.y - center.y, p.x - center.x)) % 360


def write_dxf(path, faces):
    """DXF R12 in mm, alle Konturen auf der Ebene CUT: Linien, Kreise und Bögen exakt, alles andere als kurze Linien"""
    g = []

    def add(*pairs):
        for code, value in zip(pairs[::2], pairs[1::2]):
            g.extend((str(code), str(value)))

    def num(v):
        return "%.4f" % v

    add(0, "SECTION", 2, "HEADER", 9, "$ACADVER", 1, "AC1009", 9, "$INSUNITS", 70, 4, 0, "ENDSEC")
    add(0, "SECTION", 2, "TABLES", 0, "TABLE", 2, "LAYER", 70, 1, 0, "LAYER", 2, "CUT", 70, 0, 62, 1, 6, "CONTINUOUS",
        0, "ENDTAB", 0, "ENDSEC")
    add(0, "SECTION", 2, "ENTITIES")
    for face in faces:
        for e in face.Edges:
            c = e.Curve
            if isinstance(c, Part.Line):
                a, b = e.Vertexes[0].Point, e.Vertexes[-1].Point
                add(0, "LINE", 8, "CUT", 10, num(a.x), 20, num(a.y), 30, 0, 11, num(b.x), 21, num(b.y), 31, 0)
            elif isinstance(c, Part.Circle) and e.isClosed():
                add(0, "CIRCLE", 8, "CUT", 10, num(c.Center.x), 20, num(c.Center.y), 30, 0, 40, num(c.Radius))
            elif isinstance(c, Part.Circle):
                a0, a1 = _angle(c.Center, e.valueAt(e.FirstParameter)), _angle(c.Center, e.valueAt(e.LastParameter))
                if c.Axis.z < 0:  # DXF-Bögen laufen gegen den Uhrzeigersinn
                    a0, a1 = a1, a0
                add(0, "ARC", 8, "CUT", 10, num(c.Center.x), 20, num(c.Center.y), 30, 0, 40, num(c.Radius),
                    50, num(a0), 51, num(a1))
            else:
                pts = e.discretize(Deflection=0.01)
                for a, b in zip(pts, pts[1:]):
                    add(0, "LINE", 8, "CUT", 10, num(a.x), 20, num(a.y), 30, 0, 11, num(b.x), 21, num(b.y), 31, 0)
    add(0, "ENDSEC", 0, "EOF")
    with open(path, "w", encoding="ascii", newline="\r\n") as f:
        f.write("\n".join(g) + "\n")


def bodies_of(doc):
    return [o for o in doc.Objects if o.TypeId == "Design::Body" and o.Visibility and not o.Shape.isNull()]


def write(doc, path, bodies=None):
    """Alle sichtbaren (oder die gegebenen) Platten nach path: je Dicke und Blatt eine Datei, ab der zweiten mit
    Dicke bzw. Nummer im Namen. Liefert [(Datei, Dicke, Zahl der Teile)] und die Namen, die keine Platte sind.
    ValueError, wenn es keine Platte gibt oder eine nicht aufs Blatt passt"""
    kerf, width, height = settings()
    found, skipped = parts(bodies if bodies is not None else bodies_of(doc), kerf)
    if not found:
        raise ValueError("There is no flat plate to cut. Switch the Print View to Laser to see which bodies are not flat.")
    stem = path[:-4] if path.lower().endswith(".dxf") else path
    thicknesses = sorted({t for _, t, _ in found})
    written = []
    for t in thicknesses:
        sheets = layout([(n, f) for n, tt, f in found if tt == t], width, height)
        for i, sheet in enumerate(sheets):
            name = stem + ("-%gmm" % t if len(thicknesses) > 1 else "") + ("-%d" % (i + 1) if i else "") + ".dxf"
            write_dxf(name, [f for _, f in sheet])
            written.append((name, t, len(sheet)))
    return written, skipped
