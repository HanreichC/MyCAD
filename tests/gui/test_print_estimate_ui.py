# SPDX-License-Identifier: LGPL-2.1-or-later
"""A1 Druckzeit und Gramm: unten links steht die Schätzung und folgt dem Modell, ein Zeitleisten-Schritt nennt beim
Überfahren, was er am Druck ändert, und Mit Slicer abgleichen in den Einstellungen stellt die Schätzung auf den Slicer"""
from harness import *
import DesignCost

S = {}
W = ("wait", lambda: None)


def label():
    found = [w for w in QtWidgets.QApplication.allWidgets() if w.objectName() == "PrintEstimate"]
    return found[0] if found else None


def build():
    S["b"] = make_body(rect(0, 0, 40, 40), 0, 10, "Plate")


def shown():
    lab = label()
    S["first"] = lab.text() if lab else ""
    check("the estimate stands below the browser", lab is not None and lab.isVisible() and S["first"].startswith("≈ "),
          S["first"])
    check("with time and grams", " · " in S["first"] and S["first"].endswith(" g"), S["first"])


def taller():
    ext = [o for o in doc().Objects if o.TypeId == "Design::Extrude"][0]
    ext.Distance = 30
    doc().recompute()


def follows():
    lab = label()
    check("it follows the model", lab is not None and lab.text() != S["first"] and lab.text().startswith("≈ "),
          "%s -> %s" % (S["first"], lab and lab.text()))


def hover():
    btn = [b for b in timeline() if b.property("timelineObject") and b.property("timelineObject").startswith("Extrude")][0]
    QtWidgets.QApplication.sendEvent(btn, QtGui.QEnterEvent(QtCore.QPointF(5, 5), QtCore.QPointF(5, 5),
                                                            QtCore.QPointF(btn.mapToGlobal(QtCore.QPoint(5, 5)))))
    QtWidgets.QApplication.sendEvent(btn, QtCore.QEvent(QtCore.QEvent.Leave))
    check("hovering a step names what it costs to print", "Print: ≈ +" in btn.toolTip(), btn.toolTip())


def match():
    t, g = DesignCost.raw(doc())
    S["raw"] = (t, g)

    def answer():
        d = [w for w in visible(QtWidgets.QDialog) if w.findChild(QtWidgets.QLineEdit, "SlicerTime")]
        if not d:
            L("  no slicer dialog"); return
        d[0].findChild(QtWidgets.QLineEdit, "SlicerTime").setText("%d:%02d" % divmod(int(round(2 * t / 60)), 60))
        d[0].findChild(QtWidgets.QLineEdit, "SlicerGrams").setText("%.1f g" % (1.5 * g))
        L("  answer %s / %s" % (d[0].findChild(QtWidgets.QLineEdit, "SlicerTime").text(), d[0].findChild(QtWidgets.QLineEdit, "SlicerGrams").text()))
        confirm(10)

    def confirm(tries):
        # unter Last kam OK, bevor exec() seine Schleife lief, und verpuffte: der Dialog blieb offen (CI, halbe Läufe).
        # Jedes Mal neu suchen: der Dialog lebt nur, solange exec() läuft, eine alte Python-Hülle zeigt danach ins Leere
        d = [w for w in visible(QtWidgets.QDialog) if w.findChild(QtWidgets.QLineEdit, "SlicerTime")]
        if d and tries:
            d[0].findChild(QtWidgets.QDialogButtonBox).button(QtWidgets.QDialogButtonBox.Ok).click()
            QtCore.QTimer.singleShot(300, lambda: confirm(tries - 1))
            return
        [w.reject() for w in visible(QtWidgets.QDialog) if w.findChild(QtWidgets.QPushButton, "MatchSlicer")]

    def press():
        settings = [w for w in visible(QtWidgets.QDialog) if w.findChild(QtWidgets.QPushButton, "MatchSlicer")]
        if not settings:
            L("  no settings"); return
        L("  press")
        QtCore.QTimer.singleShot(500, answer)
        settings[0].findChild(QtWidgets.QPushButton, "MatchSlicer").click()
    QtCore.QTimer.singleShot(800, press)
    Gui.runCommand("MyCAD_Settings")


def matched():
    k = DesignCost.settings()
    check("the time follows the slicer", abs(k["time_k"] - 2.0) < 0.05, str(k))
    check("the grams follow the slicer", abs(k["gram_k"] - 1.5) < 0.05, str(k))
    DesignCost.reset()


run([("activate", activate), ("build", build), W, W,
     ("shown", shown),
     ("taller", taller), W, W,
     ("follows", follows),
     ("hover", hover),
     ("match", match), W, W, W,
     ("matched", matched),
     ("errors", lambda: check("no errors", not errors(), str(errors()))),
     ])
