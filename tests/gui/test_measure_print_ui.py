# SPDX-License-Identifier: LGPL-2.1-or-later
"""C12 Nachmessen über die Oberfläche: Tabelle mit den Kennungen des Werkstattblatts, das Messfeld der ersten Zeile ist
offen, ein USB-Messschieber tippt Ziffern und Enter (springt in die nächste Zeile), Lernen speichert den Ausgleich und
die Druck-Passung wird gleich größer"""
from harness import *
import Design
import DesignCalibrate

S = {}
W = ("wait", lambda: None)


def build():
    d = doc()
    root = Design.root(d)
    box = d.addObject("Design::Primitive", "Primitive"); root.addObject(box); Design.addToTimeline(box)
    box.Type = "Box"; box.Length = 40; box.Width = 20; box.Height = 10
    plate = Design.newBody(box); plate.Label = "Plate"
    d.recompute()
    sk = d.addObject("Sketcher::SketchObject", "Sketch")
    d.getObject("Sketches").addObject(sk)
    sk.Placement = App.Placement(App.Vector(0, 0, 10), App.Rotation())
    for x in (-10, 10):  # der Quader liegt mittig um den Ursprung
        sk.addGeometry(Part.Point(App.Vector(x, 0, 0)))
    hole = d.addObject("Design::Hole", "Hole"); root.addObject(hole); Design.addToTimeline(hole)
    hole.Sketch = sk; hole.Diameter = 4; hole.ThroughAll = True
    Design.attachToBodies(hole, [plate])
    fit = d.addObject("Design::Fitting", "Fitting"); root.addObject(fit); Design.addToTimeline(fit)
    d.recompute()
    face = [i for i, f in enumerate(plate.Shape.Faces, 1) if f.Surface.TypeId == "Part::GeomCylinder"][0]
    fit.Edges = ["Face%d" % face]
    fit.Fit = "3D print normal"
    fit.Clearance = 0.2
    Design.attachToBodies(fit, [plate])
    sk.Visibility = False
    d.recompute()
    S["before"] = sorted(round(2 * f.Surface.Radius, 3) for f in plate.Shape.Faces if f.Surface.TypeId == "Part::GeomCylinder")


def measure():
    def caliper():
        dlg = [w for w in visible(QtWidgets.QDialog) if w.findChild(QtWidgets.QTableWidget, "MeasureTable")]
        if not dlg:
            L("  no dialog"); return
        table = dlg[0].findChild(QtWidgets.QTableWidget, "MeasureTable")
        S["ids"] = [table.item(r, 0).text() for r in range(table.rowCount())]
        S["editing"] = table.currentRow(), table.currentColumn()
        for value in ("4,20", "3.81"):  # Mensch mit Komma, Messschieber mit Punkt
            editor = QtWidgets.QApplication.focusWidget()
            QtTest.QTest.keyClicks(editor, value)
            QtTest.QTest.keyClick(editor, QtCore.Qt.Key_Return)
            QtWidgets.QApplication.processEvents()
            QtWidgets.QApplication.processEvents()
        S["typed"] = [table.item(r, 4).text() for r in range(table.rowCount())]
        learn = [b for b in dlg[0].findChildren(QtWidgets.QPushButton) if b.text() == "Learn"][0]
        learn.click()
    QtCore.QTimer.singleShot(800, caliper)
    Gui.runCommand("Design_MeasurePrint")


def learned():
    check("the table shows the sheet IDs", sorted(S.get("ids", [])) == ["A1", "B1"], str(S.get("ids")))
    check("the measured field of the first row is open", S.get("editing") == (0, 4), str(S.get("editing")))
    check("Enter jumped to the next row", sorted(S.get("typed", [])) == ["3.81", "4,20"], str(S.get("typed")))
    check("the dialog closed", not [w for w in visible(QtWidgets.QDialog) if w.findChild(QtWidgets.QTableWidget, "MeasureTable")])
    m = DesignCalibrate.measurements()
    check("two holes are stored", len(m) == 2 and all(h for h, _, _ in m), str(m))
    comp = DesignCalibrate.compensation(5, True)
    check("holes are drawn larger from now on", 0.15 < comp < 0.25, "%.3f" % comp)
    plate = body("Plate")
    after = sorted(round(2 * f.Surface.Radius, 3) for f in plate.Shape.Faces if f.Surface.TypeId == "Part::GeomCylinder")
    check("the print fit grew right away", after != S["before"] and max(after) > max(S["before"]) + 0.1,
          "%s -> %s" % (S["before"], after))
    check("a note says what was learned", any("Learned from 2 holes" in n for n in notices()), str(notices()))
    DesignCalibrate.forget()


run([("activate", activate), ("build", build), W,
     ("measure", measure), W, W,
     ("learned", learned),
     ("errors", lambda: check("no errors", not errors(), str(errors()))),
     ])
