# SPDX-License-Identifier: LGPL-2.1-or-later
"""B7 Gridfinity aus Foto über die Oberfläche: Foto mit zwei Werkzeugen auf Papier wählen, Breite angeben, ein neues
Design mit Behälter, zwei Taschen und der Notiz entsteht; eine Zeile der Notiz ändert den Behälter"""
import os
from harness import *

PHOTO = os.environ["OUT"] + ".tools.png"
S = {}
W = ("wait", lambda: None)


def photo():
    # 1000 x 600 px, helles Papier über das ganze Bild, zwei dunkle Werkzeuge: 400 x 120 und 250 x 60 px
    img = QtGui.QImage(1000, 600, QtGui.QImage.Format_RGB32)
    img.fill(QtGui.QColor(225, 225, 220))
    p = QtGui.QPainter(img)
    p.fillRect(100, 150, 400, 120, QtGui.QColor(40, 40, 45))
    p.fillRect(600, 350, 250, 60, QtGui.QColor(40, 40, 45))
    p.end()
    img.save(PHOTO)
    S["docs"] = set(App.listDocuments())


def start():
    def width():
        d = visible(QtWidgets.QInputDialog)
        if not d:
            L("  no width question"); return
        d[0].setDoubleValue(150.0)  # von x = 100 bis 850 px = 750 px → 0,2 mm/px
        d[0].accept()

    def pick():
        d = visible(QtWidgets.QFileDialog)
        if not d:
            L("  no file dialog"); return
        [e for e in d[0].findChildren(QtWidgets.QLineEdit) if e.isVisible()][0].setText(PHOTO)
        QtCore.QTimer.singleShot(900, width)
        d[0].accept()
    QtCore.QTimer.singleShot(800, pick)
    Gui.runCommand("Design_GridfinityPhoto")


def built():
    new = set(App.listDocuments()) - S["docs"]
    check("a new design opened", len(new) == 1, str(new))
    d = App.ActiveDocument
    bins = [b for b in d.Objects if b.TypeId == "Design::Body"]
    check("with one bin", len(bins) == 1 and bins[0].Label == "Gridfinity Bin", str([b.Label for b in bins]))
    if not bins:
        return
    S["bin"] = bins[0]
    bb = bins[0].Shape.BoundBox
    # Werkzeuge 80 x 24 und 50 x 12 mm, zusammen 150 x 64: mit Spiel und Rand 4 x 2 Felder
    check("sized to the grid", abs(bb.XLength - (4 * 42 - 0.5)) < 1e-3 and abs(bb.YLength - (2 * 42 - 0.5)) < 1e-3,
          "%.2f x %.2f" % (bb.XLength, bb.YLength))
    top = bb.ZMax
    pockets = [f for f in bins[0].Shape.Faces if f.Surface.TypeId == "Part::GeomPlane" and abs(f.CenterOfMass.z - (top - 12)) < 1e-3]
    check("two pockets 12 mm deep", len(pockets) == 2, str(len(pockets)))
    notes = [o for o in d.Objects if o.TypeId == "Design::Note"]
    check("the sizes stand in a note", notes and "Depth = 12 mm" in notes[0].Text, notes and notes[0].Text)
    S["note"] = notes[0] if notes else None


def deeper():
    n = S.get("note")
    if n is None:
        return
    n.Text = n.Text.replace("Depth = 12 mm", "Depth = 6 mm")
    import Design
    Design.syncNoteParameters(n)
    App.ActiveDocument.recompute()


def follows():
    b = S.get("bin")
    top = b.Shape.BoundBox.ZMax
    pockets = [f for f in b.Shape.Faces if f.Surface.TypeId == "Part::GeomPlane" and abs(f.CenterOfMass.z - (top - 6)) < 1e-3]
    check("the note changes the pockets", len(pockets) == 2, str(len(pockets)))


run([("activate", activate), ("photo", photo),
     ("start", start), W, W, W, W,
     ("built", built),
     ("deeper", deeper), W,
     ("follows", follows),
     ("errors", lambda: check("no errors", not errors(), str(errors()))),
     ])
