# SPDX-License-Identifier: LGPL-2.1-or-later
"""B11 Stempel über die Oberfläche: Rechtsklick auf die Gruppe „Boss“ › Als Stempel speichern legt die Datei im
Stempel-Ordner ab; ERSTELLEN › Stempel zeigt die Liste, nach der Wahl setzt ein Klick auf die Deckfläche eines anderen
Körpers den Dom mit der Mitte auf den Klickpunkt, als eine Gruppe „Boss 2“; Strg+Z nimmt ihn in einem Schritt zurück"""
import math
import tempfile

import Design
from harness import *

S = {}
W = ("wait", lambda: None)
FOLDER = tempfile.mkdtemp()
App.ParamGet("User parameter:BaseApp/Preferences/MyCAD").SetString("ProjectsFolder", FOLDER)


def setup():
    plate = make_body(rect(0, 0, 60, 40), 0, 5, "Plate")
    S["lid"] = make_body(rect(100, 0, 180, 50), 0, 10, "Lid")
    sk = Design.newSketch(Design.root(doc()))
    sk.AttachmentSupport = [Design.stableRef(plate, top_face(plate))]
    sk.MapMode = "FlatFace"
    doc().recompute()
    c = sk.Placement.inverse().multVec(App.Vector(20, 20, 5))
    sk.addGeometry(Part.Circle(App.Vector(c.x, c.y, 0), App.Vector(0, 0, 1), 4))
    doc().recompute()
    prof = [o for o in sk.InList if o.TypeId == "Design::Profiles"][0]
    f = doc().addObject("Design::Extrude", "Extrude")
    Design.root(doc()).addObject(f)
    Design.addToTimeline(f)
    f.Profile = (prof, ["Face1"])
    f.Distance = 8
    f.Operation = "Join"
    Design.attachToBodies(f, [plate])
    doc().recompute()
    Design.setTimelineGroup([sk, f], "Boss")
    S["lidvol"] = S["lid"].Shape.Volume
    Gui.SendMsgToActiveView("ViewFit")


def pick(entry):
    """den Menüpunkt mit echter Maus anklicken (das Menü läuft modal: vorher per Timer einplanen)"""
    for m in visible(QtWidgets.QMenu):
        L("  menu=%s" % [a.text() for a in m.actions() if a.text()])
        hit = [a for a in m.actions() if a.text() == entry]
        if hit:
            r = m.actionGeometry(hit[0])
            QtTest.QTest.mouseMove(m.windowHandle(), r.center())
            QtTest.QTest.mouseClick(m.windowHandle(), QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, r.center())
            return
    check("menu entry %s" % entry, False)


def save():
    chip = [b for b in visible(QtWidgets.QToolButton) if b.property("timelineGroup") == "Boss"]
    check("the group has a chip in the timeline", bool(chip))
    QtCore.QTimer.singleShot(800, lambda: pick("Save as Stamp"))
    QtWidgets.QApplication.sendEvent(chip[0], QtGui.QContextMenuEvent(QtGui.QContextMenuEvent.Mouse, chip[0].rect().center()))


def saved():
    path = os.path.join(FOLDER, "Stamps", "Boss.FCStd")
    check("the stamp is a file in the Stamps folder", os.path.isfile(path), str(os.listdir(FOLDER)))
    check("and a hint says so", any("saved as a stamp" in n for n in notices()), str(notices()))


def stamp():
    QtCore.QTimer.singleShot(800, lambda: pick("Boss"))
    Gui.runCommand("Design_Stamp")


def place():
    shot("pick")
    click_at(App.Vector(140, 25, 10))


def placed():
    lid = S["lid"]
    gain = lid.Shape.Volume - S["lidvol"]
    check("the boss stands on the lid", abs(gain - math.pi * 16 * 8) < 1e-6 * gain, "%.3f" % gain)
    bore = [f for f in lid.Shape.Faces if f.Surface.TypeId == "Part::GeomCylinder"]
    at = bore[0].Surface.Center if bore else App.Vector()
    check("where the click was", abs(at.x - 140) < 1 and abs(at.y - 25) < 1, str(at))
    made = [o for o in Design.timeline(doc()) if Design.timelineGroup(o) == "Boss 2"]
    check("as its own group in the timeline", len(made) == 2, str([o.Name for o in made]))
    check("no errors", not errors(), str(errors()))
    shot("stamped")


def undo():
    doc().undo()
    doc().recompute()


def undone():
    check("Ctrl+Z takes the whole stamp back", abs(S["lid"].Shape.Volume - S["lidvol"]) < 1e-6
          and not any(Design.timelineGroup(o) == "Boss 2" for o in Design.timeline(doc())), str(volumes()))


run([("activate", activate), ("setup", setup), W,
     ("save", save), W, W,
     ("saved", saved),
     ("stamp", stamp), W,
     ("place", place), W, W,
     ("placed", placed),
     ("undo", undo), W,
     ("undone", undone),
     ])
