# SPDX-License-Identifier: LGPL-2.1-or-later
"""E17 über die Oberfläche: Druckansicht an, oben „CNC“: die Legende heißt Fräsansicht, zeigt die Zeilen fürs Fräsen,
Lage vorschlagen und Drucken sind weg; die Tasche hat vier scharfe Innenecken, „Runden“ rundet sie (Strg+Z nimmt es
zurück), „3D-Druck“ schaltet zurück"""
import Design
from harness import *

S = {}
W = ("wait", lambda: None)


def pocket():
    """Block 60 × 40 × 20 mit eckiger Tasche 30 × 20, 10 tief"""
    b = make_body(rect(0, 0, 60, 40), 0, 20, "Block")
    d = doc()
    root = [o for o in d.Objects if o.TypeId == "App::Part"][0]
    sk = d.addObject("Sketcher::SketchObject", "Sketch")
    sk.Placement.Base.z = 10
    for g in rect(15, 10, 45, 30):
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
    S["block"] = b
    S["volume"] = b.Shape.Volume
    Gui.SendMsgToActiveView("ViewFit")


def segment(text):
    found = [b for b in visible(QtWidgets.QPushButton) if b.objectName() == "Segment" and b.text() == text]
    return found[0] if found else None


def labels():
    return [l.text() for l in visible(QtWidgets.QLabel)]


def buttons(text):
    return [b for b in visible(QtWidgets.QPushButton) if b.text() == text]


def fix_rows():
    return [w for w in visible(QtWidgets.QWidget) if w.objectName() == "MillFix"]


def milling():
    check("the design is milled now", Design.process(doc()) == "CNC", Design.process(doc()))
    check("the legend is the Milling View", "Milling View" in labels(), labels())
    check("with the rows for milling", "Sharp inner corner" in labels() and "Not reachable from above" in labels())
    check("no Suggest Orientation, no Print", not buttons("Suggest Orientation") and not buttons("Print"))
    check("Choose Bottom Face stays", bool(buttons("Choose Bottom Face")))
    check("the pocket has four sharp inner corners", any("4 sharp inner corners" in t for t in labels()),
          [t for t in labels() if "corner" in t])


def rounded():
    fillets = [o for o in doc().Objects if o.TypeId == "Design::Fillet"]
    check("Round adds a fillet a bit larger than the tool", len(fillets) == 1 and abs(fillets[0].Size.Value - 3.3) < 1e-6,
          [(f.Name, str(f.Size)) for f in fillets])
    check("the corners are gone from the legend", not fix_rows())
    check("the block got material in the corners", S["block"].Shape.Volume > S["volume"] + 10)


def undone():
    check("Ctrl+Z takes the rounding back", abs(S["block"].Shape.Volume - S["volume"]) < 1e-6)
    check("and the corners are back", len(fix_rows()) == 1)


def printing():
    check("back to 3D print", Design.process(doc()) == "FDM" and "Print View" in labels() and bool(buttons("Print")))
    check("no milling rows", "Sharp inner corner" not in labels() and not fix_rows())


run([("activate", activate), ("setup", pocket), W,
     ("on", lambda: click(button("Design_PrintView"))), W,
     ("cnc", lambda: press(segment("CNC"))), W, W,
     ("milling", milling), ("shot", lambda: shot("cnc")),
     ("round", lambda: press(fix_rows()[0].findChildren(QtWidgets.QPushButton)[0])), W, W,
     ("rounded", rounded), ("shot", lambda: shot("rounded")),
     ("undo", lambda: Gui.runCommand("Std_Undo")), W, W,
     ("undone", undone),
     ("fdm", lambda: press(segment("3D Print"))), W, W,
     ("printing", printing),
     ("off", lambda: click(button("Design_PrintView"))), W,
     ("errors", lambda: check("no errors", not errors(), str(errors()))),
     ])
