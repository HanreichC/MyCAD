# SPDX-License-Identifier: LGPL-2.1-or-later
"""Größenvergleich (Phase 15, C14): bekannte Dinge neben das Modell stellen, Hand, AA-Batterie, Handy, 1-€-Münze,
Kreditkarte, Zollstock. Halbtransparent und nur in der Ansicht (Knoten im Szenengraph, kein Dokument-Objekt): nicht im
Export, nicht in der Stückliste, nicht in der Datei.

Maße: 1-€-Münze Ø 23,25 × 2,33 mm; AA (IEC R6) Ø 14,5 × 50,5 mm; Kreditkarte ID-1 (ISO/IEC 7810) 85,60 × 53,98 ×
0,76 mm, Ecken r 3,18; Handy wie ein übliches 6,1-Zoll-Gerät 147 × 71,5 × 7,8 mm; Zollstock ein Glied 200 × 16 × 3 mm
mit Strichen je Zentimeter; Hand eines Erwachsenen 189 mm lang, Handfläche 84 mm breit (flach, 22 mm dick).
"""
import math

import FreeCAD as App
import Part

V = App.Vector
GAP = 10.0  # Abstand zum Modell und untereinander
KINDS = ["hand", "battery", "phone", "coin", "card", "ruler"]
NAMES = {"hand": ("Hand", "Hand"), "battery": ("AA battery", "AA-Batterie"), "phone": ("Phone", "Handy"),
         "coin": ("1 € coin", "1-€-Münze"), "card": ("Credit card", "Kreditkarte"), "ruler": ("Folding rule", "Zollstock")}
shown = {}  # Dokumentname → [Arten], was gerade daneben steht


def _rounded(length, width, height, r):
    """Quader mit runden Ecken (senkrechte Kanten), Ecke unten links im Ursprung"""
    box = Part.makeBox(length, width, height)
    return box.makeFillet(r, [e for e in box.Edges if abs(e.Vertexes[0].Point.z - e.Vertexes[1].Point.z) > 1e-9])


def _capsule(width, length, height, at, angle=0.0):
    """Finger: Stab mit runden Enden, Fuß bei at, um angle (Grad) aus der Senkrechten gedreht"""
    r = width / 2
    s = Part.makeBox(width, length - width, height, V(-r, r, 0))
    s = s.fuse([Part.makeCylinder(r, height, V(0, r, 0)), Part.makeCylinder(r, height, V(0, length - r, 0))])
    s.rotate(V(), V(0, 0, 1), angle)
    s.translate(at)
    return s


def _hand():
    """flache rechte Hand, Handfläche nach unten, Finger in +y; 189 mm vom Handgelenk zur Mittelfingerspitze"""
    t = 22.0
    palm = _rounded(84, 105, t, 12)
    fingers = [(_capsule(19, 74, t, V(12, 92, 0), 6)), (_capsule(19, 84, t, V(32, 105 - 0, 0), 1)),
               (_capsule(18, 78, t, V(52, 100, 0), -3)), (_capsule(16, 62, t, V(72, 90, 0), -9)),
               (_capsule(23, 68, t, V(6, 30, 0), 48))]  # Daumen schräg nach links
    s = palm.fuse(fingers).removeSplitter()
    bb = s.BoundBox
    s.translate(V(-bb.XMin, -bb.YMin, 0))
    return s


def shape(kind):
    """Form der Art kind, liegend, ihre Hüllbox beginnt im Ursprung"""
    if kind == "coin":
        r = 23.25 / 2
        return Part.makeCylinder(r, 2.33, V(r, r, 0))
    if kind == "battery":  # liegt in x; Pluspol als kleiner Zapfen
        r = 14.5 / 2
        body = Part.makeCylinder(r, 49.5, V(0, r, r), V(1, 0, 0))
        return body.fuse(Part.makeCylinder(2.75, 1.0, V(49.5, r, r), V(1, 0, 0)))
    if kind == "card":
        return _rounded(85.60, 53.98, 0.76, 3.18)
    if kind == "phone":
        return _rounded(147.0, 71.5, 7.8, 9.0)
    if kind == "ruler":
        return Part.makeBox(200.0, 16.0, 3.0)
    if kind == "hand":
        return _hand()
    raise ValueError(kind)


def ticks():
    """Striche des Zollstocks auf der Oberseite: [(Anfang, Ende)] je Zentimeter, länger bei 5 und 10 cm"""
    out = []
    for cm in range(1, 20):
        length = 7.0 if cm % 10 == 0 else 5.0 if cm % 5 == 0 else 3.0
        out.append((V(cm * 10.0, 16.0 - length, 3.01), V(cm * 10.0, 16.0, 3.01)))
    return out


def model_box(doc):
    """Hüllbox der sichtbaren Körper (was gedruckt würde); leer ohne Körper"""
    import DesignNotes
    return DesignNotes.bounds(doc)


def layout(doc, kinds):
    """[(Art, Verschiebung)]: in einer Reihe rechts neben dem Modell, vorne bündig, auf seiner Unterseite; ohne Modell
    ab dem Ursprung"""
    bb = model_box(doc)
    x, y, z = (bb.XMax + GAP, bb.YMin, bb.ZMin) if bb.isValid() else (0.0, 0.0, 0.0)
    out = []
    for kind in kinds:
        out.append((kind, V(x, y, z)))
        x += shape(kind).BoundBox.XLength + GAP
    return out


def name(kind, de=None):
    if de is None:
        from DesignTemplates import german
        de = german()
    return NAMES[kind][1 if de else 0]


# --- Ansicht ---------------------------------------------------------------------------------------------------

_nodes = {}  # Dokumentname → Coin-Knoten in seiner Ansicht


def _mesh_node(kind, offset):
    from pivy import coin
    s = shape(kind)
    s.translate(offset)
    points, facets = s.tessellate(0.1)
    sep = coin.SoSeparator()
    coords = coin.SoCoordinate3()
    coords.point.setValues(0, len(points), [(p.x, p.y, p.z) for p in points])
    faces = coin.SoIndexedFaceSet()
    index = []
    for a, b, c in facets:
        index += [a, b, c, -1]
    faces.coordIndex.setValues(0, len(index), index)
    sep.addChild(coords)
    sep.addChild(faces)
    if kind == "ruler":  # Striche dunkel darauf
        lines = coin.SoSeparator()
        color = coin.SoBaseColor()
        color.rgb = (0.1, 0.1, 0.1)
        pts = [(p.x + offset.x, p.y + offset.y, p.z + offset.z) for seg in ticks() for p in seg]
        c3 = coin.SoCoordinate3()
        c3.point.setValues(0, len(pts), pts)
        ls = coin.SoLineSet()
        ls.numVertices.setValues(0, len(pts) // 2, [2] * (len(pts) // 2))
        lines.addChild(color)
        lines.addChild(c3)
        lines.addChild(ls)
        sep.addChild(lines)
    return sep


def _root(view):
    """der Zweig mit den Teilen: was dort hängt, zählt fürs Einpassen (getSceneGraph liefert die Wurzel darüber)"""
    from pivy import coin
    root = view.getSceneGraph()
    kind = coin.SoType.fromName("SoFCUnifiedSelection")
    return next((n for n in (root.getChild(i) for i in range(root.getNumChildren())) if n.isOfType(kind)), root)


def show(doc, kinds):
    """kinds neben das Modell in die Ansicht von doc stellen (ersetzt, was vorher stand); leer räumt weg"""
    import FreeCADGui
    from pivy import coin
    view = FreeCADGui.getDocument(doc.Name).activeView()
    root = _root(view)
    old = _nodes.pop(doc.Name, None)
    if old is not None and root.findChild(old) >= 0:
        root.removeChild(old)
    shown[doc.Name] = list(kinds)
    if not kinds:
        return
    sep = coin.SoSeparator()
    pick = coin.SoPickStyle()
    pick.style = coin.SoPickStyle.UNPICKABLE  # man klickt durch sie hindurch aufs Modell
    material = coin.SoMaterial()
    material.diffuseColor = (0.62, 0.66, 0.72)
    material.transparency = 0.55
    sep.addChild(pick)
    sep.addChild(material)
    for kind, offset in layout(doc, kinds):
        sep.addChild(_mesh_node(kind, offset))
    root.addChild(sep)
    _nodes[doc.Name] = sep
    view.fitAll()  # ein Zollstock neben einem kleinen Teil läge sonst außerhalb des Bilds


def toggle(doc, kind):
    """kind dazustellen oder wegnehmen; Reihenfolge wie im Panel. Rückgabe: was jetzt daneben steht"""
    now = shown.get(doc.Name, [])
    now = [k for k in KINDS if (k in now) != (k == kind)]
    show(doc, now)
    return now
