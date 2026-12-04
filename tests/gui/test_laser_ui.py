# SPDX-License-Identifier: LGPL-2.1-or-later
"""E17 Laser über die Oberfläche: Druckansicht an, oben „Laser“: die Legende heißt Laseransicht, zählt die Platten und
nennt den Klotz, der keine ist; „Export für Laser“ statt Drucken; Fingerzinken an Boden und Wand öffnen ihr Panel;
„Scheiben für den Laser“ macht aus dem Klotz einen neuen Körper aus Platten und blendet ihn aus; „3D-Druck“ zurück"""
import Design
from harness import *

S = {}
W = ("wait", lambda: None)


def setup():
    """Boden 100 × 60 × 3 und Wand 100 × 3 × 40 (überlappen an der Kante), daneben ein Klotz 40 × 30 × 20 mit einer
    Tasche 20 × 10, 10 tief: keine Platte"""
    S["bottom"] = make_body(rect(0, 0, 100, 60), 0, 3, "Bottom")
    S["wall"] = make_body(rect(0, 0, 100, 3), 0, 40, "Wall")
    S["block"] = b = make_body(rect(150, 0, 190, 30), 0, 20, "Block")
    d = doc()
    root = [o for o in d.Objects if o.TypeId == "App::Part"][0]
    sk = d.addObject("Sketcher::SketchObject", "Sketch")
    sk.Placement.Base.z = 10
    for g in rect(160, 10, 180, 20):
        sk.addGeometry(g)
    d.getObject("Sketches").addObject(sk)
    prof = d.addObject("Design::Profiles", "Profiles")
    prof.Sketch = sk
    root.addObject(prof)
    ext = d.addObject("Design::Extrude", "Extrude")
    ext.Profile = (prof, [])
    ext.Distance = 10
    ext.Operation = "Cut"
    root.addObject(ext)
    Design.attachToBodies(ext, [b])
    sk.Visibility = False
    prof.Visibility = False
    d.recompute()
    Gui.SendMsgToActiveView("ViewFit")


def segment(text):
    found = [b for b in visible(QtWidgets.QPushButton) if b.objectName() == "Segment" and b.text() == text]
    return found[0] if found else None


def labels():
    return [l.text() for l in visible(QtWidgets.QLabel)]


def buttons(text):
    return [b for b in visible(QtWidgets.QPushButton) if b.text() == text]


def plates_text():
    found = [l.text() for l in visible(QtWidgets.QLabel) if l.objectName() == "LaserPlates"]
    return found[0] if found else ""


def laser():
    check("the design is cut by laser now", Design.process(doc()) == "Laser", Design.process(doc()))
    check("the legend is the Laser View", "Laser View" in labels(), labels())
    check("with the rows for the laser", "Not cut from one flat plate" in labels() and "Outline the laser cuts" in labels())
    check("Export for Laser instead of Print", bool(buttons("Export for Laser")) and not buttons("Print"))
    check("two 3 mm plates are counted", "2 × 3 mm" in plates_text(), plates_text())
    check("the stepped block is not flat", any("not flat" in t for t in labels()), labels())


def joints():
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(S["bottom"])
    Gui.Selection.addSelection(S["wall"])
    Gui.runCommand("Design_FingerJoint")


def jointed():
    f = [o for o in doc().Objects if o.TypeId == "Design::FingerJoint"]
    check("one Finger Joints step", len(f) == 1, [o.Name for o in f])
    check("its panel shows the finger width", shown("Finger width"))
    check("bottom and wall interlock without overlap", S["bottom"].Shape.common(S["wall"].Shape).Volume < 1e-6)
    check("no errors", not errors(), str(errors()))


def slice_block():
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(S["block"])
    Gui.runCommand("Design_LaserSlices")


def sliced():
    layers = [o for o in doc().Objects if o.TypeId == "Design::Body" and o.Label == "Block Slices"]
    check("a new body Block Slices", len(layers) == 1, volumes())
    check("the block itself is hidden", not S["block"].Visibility)
    check("its panel offers stacked or interlocked", shown("Method") and shown("Thickness") and not shown("Spacing"))
    solids = layers[0].Shape.Solids if layers else []
    check("seven layers of 3 mm, each a plate", len(solids) == 7
          and all(Design.plate(s) and abs(Design.plate(s)[1] - 3) < 1e-6 for s in solids), len(solids))
    S["layers"] = layers[0] if layers else None


def interlocked():
    choose("Interlocked", 1)


def interlocked_shown():
    check("interlocked shows the spacing", shown("Spacing"))
    solids = S["layers"].Shape.Solids if S["layers"] else []
    check("interlocked slices are plates too", len(solids) > 2 and all(Design.plate(s) for s in solids), volumes())


def counted():
    n = 2 + len(S["layers"].Shape.Solids)  # Boden, Wand und die Scheiben, gleich nach dem Anlegen (fehlten erst)
    check("the legend counts the slices and nothing is not flat", plates_text() == "%d × 3 mm" % n
          and not any("not flat" in t for t in labels()), (plates_text(), labels()))


def printing():
    check("back to 3D print", Design.process(doc()) == "FDM" and "Print View" in labels() and bool(buttons("Print")))
    check("no laser rows", "Outline the laser cuts" not in labels() and not buttons("Export for Laser"))


run([("activate", activate), ("setup", setup), W,
     ("on", lambda: click(button("Design_PrintView"))), W,
     ("laser", lambda: press(segment("Laser"))), W, W,
     ("laser view", laser), ("shot", lambda: shot("laser")),
     ("joints", joints), W, W,
     ("jointed", jointed), ("shot", lambda: shot("joints")),
     ("ok", ok), W,
     ("slice", slice_block), W, W,
     ("sliced", sliced), ("shot", lambda: shot("slices")),
     ("interlocked", interlocked), W, W,
     ("interlocked shown", interlocked_shown),
     ("ok", ok), W, W,
     ("counted", counted),
     ("fdm", lambda: press(segment("3D Print"))), W, W,
     ("printing", printing),
     ("off", lambda: click(button("Design_PrintView"))), W,
     ("errors", lambda: check("no errors", not errors(), str(errors()))),
     ])
