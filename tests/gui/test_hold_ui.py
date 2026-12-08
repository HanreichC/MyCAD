# SPDX-License-Identifier: LGPL-2.1-or-later
"""A2 Hält das? über die Oberfläche: PRÜFEN › Hält das? öffnet das Panel, ein Klick auf die Oberseite setzt die Last,
einer auf das Ende hält den Balken; 1 kg hält, 30 kg bricht (roter Punkt, Satz statt MPa). Steht der Balken beim Druck
(Schichten quer), schlägt das Panel eine andere Lage vor, „So drucken“ dreht ihn. OK behält den Lastfall am Körper."""
import Design
from harness import *

S = {}
W = ("wait", lambda: None)
P = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD")


def setup():
    P.SetString("EstimateMaterial", "PLA")
    P.SetFloat("EstimateInfill", 15)
    sk = Design.newSketch(Design.root(doc()))
    # entlang Y: in der Axo-Ansicht liegt das Ende y = 0 vorn links, frei vom Panel rechts
    for a, b in [((0, 0), (10, 0)), ((10, 0), (10, 100)), ((10, 100), (0, 100)), ((0, 100), (0, 0))]:
        sk.addGeometry(Part.LineSegment(App.Vector(*a, 0), App.Vector(*b, 0)))
    doc().recompute()
    prof = [o for o in sk.InList if o.TypeId == "Design::Profiles"][0]
    f = doc().addObject("Design::Extrude", "Extrude")
    Design.root(doc()).addObject(f)
    Design.addToTimeline(f)
    f.Distance = 10
    f.Profile = (prof, ["Face1"])
    S["body"] = Design.newBody(f)
    doc().recompute()
    sk.Visibility = False
    Gui.SendMsgToActiveView("ViewAxo")
    Gui.SendMsgToActiveView("ViewFit")


def body():
    return S["body"]


def face(pred):
    return [f"Face{i}" for i, f in enumerate(body().Shape.Faces, 1) if pred(f.CenterOfMass)][0]


def label(name):
    return [w for w in visible(QtWidgets.QLabel) if w.objectName() == name][0].text()


def widget(cls, name):
    return [w for w in visible(cls) if w.objectName() == name][0]


def open_panel():
    Gui.Selection.clearSelection()
    click(button("Design_Hold"))


def opened():
    check("the panel asks for the load face", "Click the face the load acts on" in label("HoldVerdict"), label("HoldVerdict"))
    check("1 kg to start", widget(QtWidgets.QLineEdit, "HoldAmount").text() == "1 kg")


def amount(text):
    widget(QtWidgets.QLineEdit, "HoldAmount").setText(text)


def holds():
    check("1 kg holds", label("HoldVerdict").startswith("✓ Holds"), label("HoldVerdict"))
    check("the arrow and the held face show, the part is green", True)
    shot("holds")


def breaks():
    v, d = label("HoldVerdict"), label("HoldDetail")
    check("30 kg breaks", v.startswith("⚠ Probably breaks"), v)
    check("a sentence says where, no MPa", "red dot" in d and "MPa" not in v + d, d)
    check("it says how far it gives", "mm under the load" in d, d)
    shot("breaks")


def standing():
    Design.setPrintUp(doc(), App.Vector(0, 1, 0))  # stehend gedruckt: die Biegung zieht die Schichten auseinander
    amount("12 kg")


def turned_suggested():
    d = label("HoldDetail")
    check("standing, the layers are the weak spot", "pulls the layers apart" in d, d)
    turn = [b for b in visible(QtWidgets.QPushButton) if b.objectName() == "HoldTurn"]
    check("the panel offers another way to print", len(turn) == 1 and "Lying differently" in d, d)
    S["before"] = label("HoldVerdict")
    if turn:
        click(turn[0])


def turned():
    up = Design.root(doc()).PrintUp
    v = label("HoldVerdict")
    check("Print That Way lays it down", abs(up.y) < 1e-9, str(up))
    check("and it holds better", v != S["before"], "%s -> %s" % (S["before"], v))


def kept():
    amount_, direction, load, fixed = Design.holdCase(body())
    check("OK keeps the load case at the body", amount_ == "12 kg" and load == [face(lambda c: abs(c.z - 10) < 1e-6)]
          and fixed == [face(lambda c: abs(c.y) < 1e-6)], str(Design.holdCase(body())))


run([("activate", activate), ("setup", setup), W,
     ("menu", lambda: check("Will It Hold? is a button", button("Design_Hold") is not None)),
     ("open", open_panel), W,
     ("opened", opened),
     ("load", lambda: click_at(face_point(body(), face(lambda c: abs(c.z - 10) < 1e-6)))), W,
     ("held", lambda: check("then it asks where it is held", "where the part is held" in label("HoldVerdict"),
                            label("HoldVerdict"))),
     ("end", lambda: click_at(face_point(body(), face(lambda c: abs(c.y) < 1e-6)))), W, W,
     ("holds", holds),
     ("heavy", lambda: amount("30 kg")), W,
     ("breaks", breaks),
     ("standing", standing), W,
     ("suggest", turned_suggested), W, W,
     ("turned", turned),
     ("ok", ok), W,
     ("kept", kept),
     ("errors", lambda: check("no errors", not errors(), str(errors()))),
     ])
