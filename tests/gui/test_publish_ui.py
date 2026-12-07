# SPDX-License-Identifier: LGPL-2.1-or-later
"""D16 Zum Veröffentlichen über die Oberfläche: Kasten mit Deckel (Komponente, Gelenk), Design gespeichert; ein Klick
legt daneben den Ordner mit 3MF je Teil, Titelbildern hell und dunkel, Explosionsansicht, Montageschritt und
Beschreibung an, dazu das ZIP; der Hinweis nennt, was entstand. Die Ansicht bleibt, wie sie war"""
import shutil
import tempfile

import Design
from harness import *

S = {}
W = ("wait", lambda: None)


def setup():
    d = doc()
    a = make_body(rect(0, 0, 40, 30), 0, 10, "Box")
    comp = Design.newComponent(Design.root(d))
    comp.Label = "Lid"
    sk = Design.newSketch(comp)
    for g in rect(0, 0, 40, 30):
        sk.addGeometry(g)
    d.recompute()
    prof = [o for o in sk.InList if o.TypeId == "Design::Profiles"][0]
    f = d.addObject("Design::Extrude", "Extrude"); comp.addObject(f); Design.addToTimeline(f)
    f.Profile = (prof, ["Face1"]); f.Distance = 2
    b = Design.newBody(f); b.Label = "Lid panel"
    d.recompute()
    bottom = "Face%d" % (1 + min(range(len(b.Shape.Faces)), key=lambda k: b.Shape.Faces[k].CenterOfMass.z))
    j = d.addObject("Design::Joint", "Joint")
    j.Moving = comp; j.Origin1 = (b, [bottom]); j.Origin2 = (a, [top_face(a)])
    d.recompute()
    comp.setExpression("Placement", j.Name + ".Result")
    d.recompute()
    S["where"] = tempfile.mkdtemp()
    d.saveAs(os.path.join(S["where"], "Box with lid.FCStd"))
    Gui.SendMsgToActiveView("ViewFit")


def pixel(img, x, y):
    c = img.pixelColor(x, y)
    return c.red(), c.green(), c.blue()


def near(a, hex_, tol=6):
    return all(abs(v - int(hex_[i:i + 2], 16)) <= tol for v, i in zip(a, (1, 3, 5)))


def done():
    folder = os.path.join(S["where"], "Box with lid – to publish")
    check("the package folder lies next to the design", os.path.isdir(folder), str(os.listdir(S["where"])))
    files = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
    check("a 3MF per part, pictures and the description",
          files == ["Box.3mf", "Lid panel.3mf", "README.md", "cover.png", "cover_dark.png", "exploded.png", "step_01.png"],
          str(files))
    check("and the same as ZIP", os.path.isfile(folder + ".zip"))
    check("the notice says what was made", any("2 parts and 4 pictures" in t for t in notices()), str(notices()))
    for name, background in (("cover.png", "#F4F5F7"), ("cover_dark.png", "#2A2A2E"), ("exploded.png", "#F4F5F7")):
        img = QtGui.QImage(os.path.join(folder, name))
        check(name + " is 1600 × 1200", (img.width(), img.height()) == (1600, 1200), str((img.width(), img.height())))
        check(name + " has the studio background", near(pixel(img, 5, 5), background), str(pixel(img, 5, 5)))
        middle = pixel(img, 800, 600)
        check(name + " shows the parts in the middle", not near(middle, background, 20), str(middle))
    step = QtGui.QImage(os.path.join(folder, "step_01.png"))
    colors = {pixel(step, x, y) for x in range(400, 1200, 20) for y in range(300, 900, 20)}
    check("the step shows the box in gray", any(near(c, "#8E8E93", 40) for c in colors), str(sorted(colors)[:8]))
    with open(os.path.join(folder, "README.md"), encoding="utf-8") as f:
        text = f.read()
    check("the description lists the parts and the step", "| Lid panel | Lid panel.3mf |" in text and "1. Lid (" in text, text)
    check("the view is as it was", Gui.ActiveDocument.ActiveView.getCamera() == S["camera"])
    shutil.copytree(folder, os.environ["OUT"] + "_package", dirs_exist_ok=True)  # zum Ansehen (CI-Artefakt)


def in_file_menu():
    b = button("Design_Export")
    check("Publish Package sits next to Export in FILE", "Design_Publish" in str(b.property("command")),
          str(b.property("command")))


run([("activate", activate), ("setup", setup), W,
     ("menu", in_file_menu),
     ("camera", lambda: S.update(camera=Gui.ActiveDocument.ActiveView.getCamera())),
     ("publish", lambda: Gui.runCommand("Design_Publish")), W, W, W,
     ("done", done),
     ("errors", lambda: check("no errors", not errors(), str(errors()))),
     ])
