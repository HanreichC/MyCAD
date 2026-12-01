# SPDX-License-Identifier: LGPL-2.1-or-later
"""B7 Gridfinity-Einsatz aus dem Foto.

Werkzeug auf A4 (oder Rasterpapier) fotografieren, Foto zu Skizze findet die Umrisse (auch mehrere Teile), daraus wird
ein Gridfinity-Behälter: 42-mm-Raster, Höhe in 7-mm-Einheiten, je Feld der gestufte Fuß (0,8 mm Fase, 1,8 mm senkrecht,
2,15 mm Fase, oben 41,5 mm mit Radius 3,75), optional Magnetlöcher Ø6,5 × 2,4 (je Feld vier, 13 mm von der Mitte).
Die Umrisse werden um das Spiel vergrößert als Taschen ausgeschnitten, jede mit einer runden Griffmulde an ihrer
höchsten Stelle zum Herausnehmen.

Der Behälter ist ein Code-Schritt (12.10), die Umrisse stehen im Code, die Maße in einer Notiz (GridX, GridY, Units,
Depth, Gap, Notch, Magnets): eine Zeile ändern, Enter, der Behälter folgt. MyCAD hat den Code selbst geschrieben, darum
ist er auf diesem Rechner gleich freigegeben. ponytail: ohne Stapelrand oben (der Behälter steht in jeder Grundplatte,
stapeln geht erst mit Rand); Taschen mit senkrechten Wänden.
"""
import math

import FreeCAD as App
import Part

PITCH = 42.0      # Raster
UNIT = 7.0        # Höheneinheit
FOOT = 4.75       # Höhe des Fußes
CLEAR = 0.25      # Abstand zum Rasternachbarn je Seite (41,5 statt 42)
RADIUS = 3.75     # Eckradius oben
FLOOR = 1.2       # Boden über dem Fuß unter der tiefsten Tasche
WALL = 2.5        # Rand zwischen Tasche und Außenwand
MAGNET = (6.5, 2.4, 13.0)  # Durchmesser, Tiefe, Abstand von der Feldmitte (x und y)
# Fuß von unten nach oben: (Höhe, Einzug je Seite gegenüber 41,5 mm)
PROFILE = [(0.0, 0.8 + 2.15), (0.8, 2.15), (0.8 + 1.8, 2.15), (FOOT, 0.0)]


def rounded_rect(w, d, r, z=0.0, center=(0.0, 0.0)):
    """Rechteck w × d mit Eckradius r als Linienzug in Höhe z, Mitte center"""
    r = max(0.01, min(r, w / 2 - 1e-3, d / 2 - 1e-3))
    inner = Part.makePlane(w - 2 * r, d - 2 * r, App.Vector(center[0] - w / 2 + r, center[1] - d / 2 + r, z))
    return inner.OuterWire.makeOffset2D(r)


def foot(cx, cy):
    """Gestufter Fuß eines Felds, Mitte (cx, cy), unten auf z = 0"""
    size = PITCH - 2 * CLEAR
    wires = [rounded_rect(size - 2 * inset, size - 2 * inset, RADIUS - inset, z, (cx, cy)) for z, inset in PROFILE]
    parts = [Part.makeLoft([a, b], True, True) for a, b in zip(wires, wires[1:])]
    return parts[0].fuse(parts[1:]).removeSplitter()


def height(units):
    return units * UNIT


def units_for(depth):
    """kleinste Höhe in Einheiten, in die eine Tasche dieser Tiefe passt"""
    return max(2, int(math.ceil((depth + FOOT + FLOOR) / UNIT - 1e-9)))


def grid_for(width, length, gap=1.0):
    """Felder in x und y für Umrisse dieser Größe (mit Spiel und Rand)"""
    need = lambda s: max(1, int(math.ceil((s + 2 * gap + 2 * WALL + 2 * CLEAR) / PITCH - 1e-9)))
    return need(width), need(length)


def outline_wire(item):
    """Umriss als geschlossener Linienzug: ("circle", x, y, r) oder [(x, y), …]"""
    if item and item[0] == "circle":
        _, x, y, r = item
        return Part.Wire(Part.makeCircle(r, App.Vector(x, y, 0)))
    pts = [App.Vector(x, y, 0) for x, y in item]
    return Part.makePolygon(pts + [pts[0]])


def bin_shape(gx, gy, units, outlines=(), depth=12.0, gap=1.0, notch=20.0, magnets=False):
    """Behälter gx × gy Felder, units Einheiten hoch; outlines um (0, 0) zentriert, Taschen depth tief"""
    gx, gy, units = max(1, int(gx)), max(1, int(gy)), max(1, int(units))
    top = height(units)
    w, d = gx * PITCH - 2 * CLEAR, gy * PITCH - 2 * CLEAR
    if depth > top - FOOT - FLOOR + 1e-9:
        raise ValueError("The pockets are deeper than the bin: make Units at least %d" % units_for(depth))
    block = Part.Face(rounded_rect(w, d, RADIUS, FOOT)).extrude(App.Vector(0, 0, top - FOOT))
    feet = [foot((i - (gx - 1) / 2) * PITCH, (j - (gy - 1) / 2) * PITCH) for i in range(gx) for j in range(gy)]
    shape = block.fuse(feet).removeSplitter()
    tools = []
    for item in outlines:
        wire = outline_wire(item)
        grown = wire.makeOffset2D(gap, 0) if gap > 0 else wire  # 0: runde Ecken
        face = Part.Face(grown)
        tools.append(face.extrude(App.Vector(0, 0, depth + 1)).translated(App.Vector(0, 0, top - depth)))
        if notch > 0:  # Griffmulde an der höchsten Stelle des Umrisses
            bb = grown.BoundBox
            hi = max(grown.Vertexes, key=lambda v: v.Point.y).Point if grown.Vertexes else App.Vector(bb.Center.x, bb.YMax, 0)
            x = hi.x if abs(hi.x - bb.Center.x) < bb.XLength / 3 else bb.Center.x
            tools.append(Part.makeCylinder(notch / 2, depth + 1, App.Vector(x, bb.YMax, top - depth)))
    if tools:
        shape = shape.cut(tools).removeSplitter()
    if magnets:
        dia, deep, off = MAGNET
        holes = [Part.makeCylinder(dia / 2, deep, App.Vector((i - (gx - 1) / 2) * PITCH + sx * off,
                                                            (j - (gy - 1) / 2) * PITCH + sy * off, 0))
                 for i in range(gx) for j in range(gy) for sx in (-1, 1) for sy in (-1, 1)]
        shape = shape.cut(holes)
    return shape


def centered(outlines):
    """Umrisse so verschieben, dass ihre gemeinsame Hülle mittig um (0, 0) liegt; (Umrisse, Breite, Länge)"""
    xs, ys = [], []
    for item in outlines:
        if item and item[0] == "circle":
            _, x, y, r = item
            xs += [x - r, x + r]
            ys += [y - r, y + r]
        else:
            xs += [p[0] for p in item]
            ys += [p[1] for p in item]
    if not xs:
        return [], 0.0, 0.0
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    out = []
    for item in outlines:
        if item and item[0] == "circle":
            out.append(("circle", round(item[1] - cx, 3), round(item[2] - cy, 3), round(item[3], 3)))
        else:
            out.append([(round(x - cx, 3), round(y - cy, 3)) for x, y in item])
    return out, max(xs) - min(xs), max(ys) - min(ys)


def outer_outlines(sketch):
    """Umrisse einer Skizze ohne die Löcher darin (ein Werkzeug fällt in die ganze Tasche): je geschlossenem Linienzug,
    der in keinem anderen liegt, die Punkte bzw. der Kreis"""
    wires = [w for w in sketch.Shape.Wires if w.isClosed()]
    faces = [Part.Face(w) for w in wires]
    out = []
    for i, w in enumerate(wires):
        inside = any(j != i and faces[j].Area > faces[i].Area and faces[j].isInside(w.Vertexes[0].Point if w.Vertexes
                     else w.Edges[0].valueAt(w.Edges[0].FirstParameter), 1e-6, True) for j in range(len(wires)))
        if inside:
            continue
        if len(w.Edges) == 1 and isinstance(w.Edges[0].Curve, Part.Circle):
            c = w.Edges[0].Curve
            out.append(("circle", c.Center.x, c.Center.y, c.Radius))
        else:
            pts = [v.Point for v in w.OrderedVertexes]
            out.append([(p.x, p.y) for p in pts])
    return out


CODE = """# Gridfinity bin from a photo (made by MyCAD). The sizes are in the
# note: GridX, GridY, Units (7 mm each), Depth, Gap, Notch, Magnets.
import DesignGridfinity as G
OUTLINES = {outlines!r}
result = G.bin_shape(p.GridX, p.GridY, p.Units, OUTLINES, p.Depth, p.Gap, p.Notch, p.Magnets > 0)
"""

NOTE = {False: ["Gridfinity bin", "GridX = {gx}", "GridY = {gy}", "Units = {units}", "Depth = {depth} mm",
                "Gap = {gap} mm", "Notch = {notch} mm", "Magnets = {magnets}"],
        True: ["Gridfinity-Behälter", "GridX = {gx}", "GridY = {gy}", "Units = {units}", "Depth = {depth} mm",
               "Gap = {gap} mm", "Notch = {notch} mm", "Magnets = {magnets}"]}


def make(doc, outlines=(), depth=12.0, gap=1.0, notch=20.0, magnets=0, de=None):
    """Behälter mit Taschen in doc: Notiz mit den Maßen, Code-Schritt, Körper „Gridfinity Bin“. Rückgabe: der Körper"""
    import Design
    import DesignCode
    from DesignTemplates import german
    de = german() if de is None else de
    outlines, width, length = centered(outlines)
    gx, gy = grid_for(width, length, gap) if outlines else (2, 1)
    units = units_for(depth)
    note = doc.addObject("Design::Note", "Note")
    folder = doc.getObject("Notes")
    (folder if folder is not None else Design.root(doc)).addObject(note)
    num = lambda v: ("%g" % v).replace(".", ",") if de else "%g" % v
    note.Text = "\n".join(line.format(gx=gx, gy=gy, units=units, depth=num(depth), gap=num(gap), notch=num(notch),
                                      magnets=int(magnets)) for line in NOTE[de])
    Design.syncNoteParameters(note)
    doc.recompute()
    step = doc.addObject("Design::CodeStep", "CodeStep")
    Design.root(doc).addObject(step)
    Design.addToTimeline(step)
    step.Code = CODE.format(outlines=outlines)
    DesignCode.approve(step.Code)  # MyCAD hat ihn geschrieben
    body = Design.newBody(step)
    body.Label = "Gridfinity-Behälter" if de else "Gridfinity Bin"
    step.Label = body.Label
    doc.recompute()
    return body
