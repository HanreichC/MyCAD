# SPDX-License-Identifier: LGPL-2.1-or-later
"""C14 Größenvergleich über die Oberfläche: Panel öffnen, Münze und Kreditkarte dazustellen (nur in der Ansicht, kein
Objekt im Dokument), Münze wieder weg, Schließen räumt alles weg"""
from harness import *
import DesignCompare as C
from pivy import coin  # vor getCameraNode

S = {}
W = ("wait", lambda: None)


def chip(kind):
    return [b for b in visible(QtWidgets.QCheckBox) if b.objectName() == "Compare_" + kind][0]


def setup():
    S["box"] = make_body(rect(0, 0, 40, 20), 0, 10, "Box")
    S["objects"] = len(doc().Objects)


def in_view():
    node = C._nodes.get(doc().Name)
    return node is not None and C._root(Gui.ActiveDocument.activeView()).findChild(node) >= 0


def opened():
    S["height"] = Gui.ActiveDocument.activeView().getCameraNode().height.getValue()
    names = [b.text() for b in visible(QtWidgets.QCheckBox) if b.objectName().startswith("Compare_")]
    check("six things to pick", len(names) == 6, str(names))
    check("nothing stands yet", not in_view() and not C.shown.get(doc().Name))


def two():
    check("coin and card stand next to the model", C.shown.get(doc().Name) == ["coin", "card"], str(C.shown))
    check("they are in the view", in_view())
    h = Gui.ActiveDocument.activeView().getCameraNode().height.getValue()
    check("the view zooms out to show them", h > S["height"] * 1.5, "%.1f -> %.1f" % (S["height"], h))
    check("but not in the document", len(doc().Objects) == S["objects"], str(len(doc().Objects)))
    check("the boxes are ticked", chip("coin").isChecked() and chip("card").isChecked())


def one():
    check("a second click takes the coin away", C.shown.get(doc().Name) == ["card"], str(C.shown))


def closed():
    check("closing clears the view", not in_view() and not C.shown.get(doc().Name), str(C.shown))


run([("activate", activate), ("setup", setup), W,
     ("open", lambda: Gui.runCommand("Design_Compare")), W,
     ("opened", opened),
     ("coin", lambda: press(chip("coin"))), ("card", lambda: press(chip("card"))), W, W,
     ("two", two), ("shot", lambda: shot("compare")),
     ("coin off", lambda: press(chip("coin"))), W,
     ("one", one),
     ("close", lambda: Gui.Control.closeDialog()), W,
     ("closed", closed),
     ("errors", lambda: check("no errors", not errors(), str(errors()))),
     ])
