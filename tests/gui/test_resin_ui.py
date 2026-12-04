# SPDX-License-Identifier: LGPL-2.1-or-later
"""E17 Harz über die Oberfläche: Druckansicht an, oben „Harz“: die Legende heißt Harzansicht und nennt unter „Harz
ablaufen lassen“ den hohlen Kasten; „Ablauflöcher setzen“ bohrt zwei Löcher (Strg+Z nimmt sie zurück), „3D-Druck“
schaltet zurück"""
import Design
from harness import *

S = {}
W = ("wait", lambda: None)


def setup():
    """Kasten 60 × 40 × 30, innen hohl mit 2 mm Wand und ohne Öffnung"""
    b = make_body(rect(0, 0, 60, 40), 0, 30, "Box")
    d = doc()
    root = [o for o in d.Objects if o.TypeId == "App::Part"][0]
    shell = d.addObject("Design::Shell", "Shell")
    shell.Size = 2
    root.addObject(shell)
    Design.attachToBodies(shell, [b])
    d.recompute()
    S["box"] = b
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
    return [w for w in visible(QtWidgets.QWidget) if w.objectName() == "ResinFix"]


def resin():
    check("the design is printed in resin now", Design.process(doc()) == "Resin", Design.process(doc()))
    check("the legend is the Resin View", "Resin View" in labels(), labels())
    check("with the rows for resin", "Hollow without a drain" in labels() and "Lies on the build plate" in labels())
    check("Choose Bottom Face stays, no Print", bool(buttons("Choose Bottom Face")) and not buttons("Print"))
    check("the box has a hollow without a drain", "Box: a hollow without a drain" in labels(),
          [t for t in labels() if "hollow" in t])


def drained():
    holes = [o for o in doc().Objects if o.TypeId == "Design::DrainHoles"]
    check("Add Drain Holes adds one Drain Holes step", len(holes) == 1, [o.Name for o in doc().Objects])
    check("two holes through the floor", abs(S["volume"] - S["box"].Shape.Volume - 2 * 3.14159265 * 1.75 ** 2 * 2) < 0.01,
          S["volume"] - S["box"].Shape.Volume)
    check("the hollow is gone from the legend", not fix_rows())


def undone():
    check("Ctrl+Z takes the holes back", abs(S["box"].Shape.Volume - S["volume"]) < 1e-6)
    check("and the hollow is back", len(fix_rows()) == 1)


def printing():
    check("back to 3D print", Design.process(doc()) == "FDM" and "Print View" in labels() and bool(buttons("Print")))
    check("no resin rows", "Hollow without a drain" not in labels() and not fix_rows())


run([("activate", activate), ("setup", setup), W,
     ("on", lambda: click(button("Design_PrintView"))), W,
     ("resin", lambda: press(segment("Resin"))), W, W,
     ("resin view", resin), ("shot", lambda: shot("resin")),
     ("drain", lambda: press(fix_rows()[0].findChildren(QtWidgets.QPushButton)[0])), W, W,
     ("drained", drained), ("shot", lambda: shot("drained")),
     ("undo", lambda: Gui.runCommand("Std_Undo")), W, W,
     ("undone", undone),
     ("fdm", lambda: press(segment("3D Print"))), W, W,
     ("printing", printing),
     ("off", lambda: click(button("Design_PrintView"))), W,
     ("errors", lambda: check("no errors", not errors(), str(errors()))),
     ])
