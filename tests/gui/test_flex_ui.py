# SPDX-License-Identifier: LGPL-2.1-or-later
"""B9 über die Oberfläche: Biegeschnitte auf die Fläche einer Platte (Schnitt, mittig, Breite und Dicke von der
Platte), Filmscharnier mit Warnung für PLA und Knopf für die Biegelänge, die hält"""
from harness import *

S = {}
W = ("wait", lambda: None)


def prim(kind):
    found = [o for o in doc().Objects if o.TypeId == "Design::Primitive" and o.Type == kind]
    return found[0] if found else None


def setup():
    S["plate"] = make_body(rect(-50, -30, 50, 30), 0, 3, "Plate")
    S["volume"] = S["plate"].Shape.Volume
    Gui.SendMsgToActiveView("ViewFit")


def kerf():
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc().Name, S["plate"].Name, top_face(S["plate"]))
    Gui.runCommand("Design_KerfBend")


def kerf_panel():
    f = prim("Kerf Bend")
    check("the panel shows the bend", shown("Bend angle") and shown("Radius") and shown("Row spacing"))
    check("the length follows from the bend", not field("Length").isEnabled())
    check("it cuts the plate", f is not None and f.Operation == "Cut", f and f.Operation)
    check("width and thickness come from the plate", f is not None and abs(f.Width.Value - 60) < 1e-6
          and abs(f.Height.Value - 3) < 1e-6, f and "%s %s" % (f.Width, f.Height))


def kerf_done():
    p = S["plate"]
    check("the slits are in the plate", p.Shape.isValid() and p.Shape.Volume < S["volume"] - 100,
          "%.1f -> %.1f" % (S["volume"], p.Shape.Volume))
    check("the plate stays one piece", len(p.Shape.Solids) == 1)


def hinge():
    Gui.Selection.clearSelection()
    Gui.runCommand("Design_LivingHinge")


def fix_button():
    found = [b for b in visible(QtWidgets.QPushButton) if b.text().startswith("Use bend length")]
    return found[0] if found else None


def hinge_panel():
    f = prim("Living Hinge")
    check("the hinge warns for PLA", f is not None and "may break" in f.Warning, f and f.Warning)
    check("and offers a bend length that holds", fix_button() is not None and "31.5" in fix_button().text(),
          fix_button() and fix_button().text())


def hinge_fixed():
    f = prim("Living Hinge")
    check("the button sets the bend length", abs(f.BendLength.Value - 31.5) < 1e-6, str(f.BendLength))
    check("the warning is gone", f.Warning == "", f.Warning)


run([("activate", activate), ("setup", setup), W,
     ("kerf", kerf), W, W,
     ("kerf panel", kerf_panel), ("shot", lambda: shot("kerf")),
     ("ok", ok), W, W,
     ("kerf done", kerf_done),
     ("hinge", hinge), W, W,
     ("hinge panel", hinge_panel),
     ("fix", lambda: press(fix_button())), W, W,
     ("hinge fixed", hinge_fixed), ("shot", lambda: shot("hinge")),
     ("ok", ok), W,
     ("errors", lambda: check("no errors", not errors(), str(errors()))),
     ])
