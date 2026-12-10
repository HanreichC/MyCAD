# SPDX-License-Identifier: LGPL-2.1-or-later
"""B8 Mechanismus als Strichmännchen über die Oberfläche: Viergelenk-Skizze wählen, ZUSAMMENBAUEN › Gestänge bauen
öffnet das Panel und baut gleich vier Glieder; eine neue Breite baut neu (nicht doppelt); OK, die Kurbel dreht, Strg+Z
nimmt alles in einem Schritt zurück. In der Skizze zeichnet Bahnkurve (WERKZEUGE) die Wege als Hilfskurven.
Auf einer Skizze ohne Glieder sagt ein Hinweis, was fehlt, ohne Traceback im Log (GUI-Fuzz 10.12., Seed 124)"""
import math

import Design
import Sketcher
from harness import *

S = {}
W = ("wait", lambda: None)


def setup():
    a = App.Vector(5, 10 * math.sin(math.radians(60)), 0)
    c = App.Vector(40, 0, 0)
    d = (c - a).Length
    x = (d * d + 35 * 35 - 20 * 20) / (2 * d)
    u = (c - a) * (1 / d)
    b = a + u * x + App.Vector(-u.y, u.x, 0) * math.sqrt(35 * 35 - x * x)
    sk = Design.newSketch(Design.root(doc()))
    for p, q in [(App.Vector(), c), (App.Vector(), a), (a, b), (b, c)]:
        sk.addGeometry(Part.LineSegment(p, q))
    sk.addConstraint([Sketcher.Constraint("Block", 0), Sketcher.Constraint("Coincident", 0, 1, 1, 1),
                      Sketcher.Constraint("Coincident", 1, 2, 2, 1), Sketcher.Constraint("Coincident", 2, 2, 3, 1),
                      Sketcher.Constraint("Coincident", 3, 2, 0, 2)])
    doc().recompute()
    S["sketch"] = sk
    Gui.SendMsgToActiveView("ViewFit")


def comps():
    return [o for o in doc().Objects if o.TypeId == "App::Part" and o.Label in ("Frame", "Crank", "Link C", "Link D")]


def build():
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(S["sketch"])
    click(button("Design_BuildLinkage"))


def built():
    check("the panel opens with the sizes", shown("Width") and shown("Thickness") and shown("Pin diameter")
          and shown("Clearance"))
    check("and the linkage is there right away", len(comps()) == 4, str([c.Label for c in comps()]))
    S["frame"] = frame().Shape.BoundBox.YLength


def frame():
    return [o for c in comps() if c.Label == "Frame" for o in c.Group if o.TypeId == "Design::Body"][0]


def wider():
    field("Width").lineEdit().setText("12 mm")  # auf einmal (wie Einfügen): beim Tippen wäre „1“ kurz zu schmal


def rebuilt():
    check("a new width builds again instead of twice", len(comps()) == 4, str([c.Label for c in comps()]))
    width = frame().Shape.BoundBox.YLength
    check("with the new width", abs(width - 12) < 1e-6 and abs(S["frame"] - 8) < 1e-6, "%.3f -> %.3f" % (S["frame"], width))
    shot("panel")


def turned():
    check("no errors", not errors(), str(errors()))
    crank = [j for j in doc().Objects if j.TypeId == "Design::Joint" and j.Moving.Label == "Crank"][0]
    crank.Angle = crank.Angle.Value + 40
    doc().recompute()
    check("the crank turns the linkage", not errors() and any(not c.Placement.isIdentity() for c in comps()
                                                               if c.Label == "Link D"), str(errors()))
    shot("turned")


def undone():
    doc().undo()
    doc().recompute()
    check("Ctrl+Z takes the whole linkage back", not comps(), str([c.Label for c in comps()]))


def edit():
    Gui.ActiveDocument.setEdit(S["sketch"].Name)


def trace():
    Gui.Selection.clearSelection()
    click(button("Design_TracePath"))


def traced():
    curves = [i for i, g in enumerate(S["sketch"].Geometry) if g.TypeId == "Part::GeomBSplineCurve"]
    check("two paths as construction curves", len(curves) == 2 and all(S["sketch"].getConstruction(i) for i in curves),
          str(curves))
    check("and the hint says the crank turns all the way", any("all the way" in n for n in notices()), str(notices()))
    shot("traced")


def no_links():
    Gui.Control.closeDialog()
    sk = Design.newSketch(Design.root(doc()))
    sk.addGeometry(Part.Circle(App.Vector(80, 0, 0), App.Vector(0, 0, 1), 5))
    doc().recompute()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(sk)
    click(button("Design_BuildLinkage"))


def no_links_hint():
    check("Build Linkage on a sketch without links says so", any("meet at their ends" in n for n in notices()), str(notices()))
    Gui.Control.closeDialog()


run([("activate", activate), ("setup", setup), W,
     ("build", build), W, W,
     ("built", built),
     ("wider", wider), W, W,
     ("rebuilt", rebuilt),
     ("ok", ok), W,
     ("turned", turned),
     ("undo", undone), W,
     ("edit", edit), W, W,
     ("trace", trace), W,
     ("traced", traced),
     ("leave", lambda: Gui.ActiveDocument.resetEdit()), W,
     ("no links", no_links), W,
     ("no links hint", no_links_hint),
     ("errors", lambda: check("no errors at the end", not errors(), str(errors()))),
     ])
