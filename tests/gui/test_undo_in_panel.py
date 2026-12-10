# SPDX-License-Identifier: LGPL-2.1-or-later
"""GUI-Fuzz 10.12. (Seed 22): Hält das? offen, Rückgängig nahm den Körper weg, OK schrieb den Lastfall in den
gelöschten Körper (SIGSEGV). Rückgängig bei offenem Panel: für jedes Werkzeug mit Panel danach OK, MyCAD läuft."""
from harness import *

TOOLS = ["Design_Hold", "Design_Compare", "Design_Variants", "Design_GearKit", "Design_BuildLinkage", "Design_Measure",
         "Design_OffsetPlane", "Design_Parameters", "Design_Appearance"]


def body():
    d = doc()
    d.openTransaction("Box")  # Rückgängig nimmt den Körper wieder weg, während das Panel offen ist
    b = make_body(rect(0, 0, 40, 30), 0, 10, "Box")
    d.commitTransaction()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(d.Name, b.Name, top_face(b))


def try_ok(tool):
    oks = [b for b in visible(QtWidgets.QPushButton) if b.text().replace("&", "") == "OK"]
    L("  %s: %s" % (tool, "OK" if oks else "no panel"))
    if oks:
        oks[0].click()


steps = [("fit", lambda: Gui.SendMsgToActiveView("ViewFit"))]
for t in TOOLS:
    steps += [("body " + t, body), (t, lambda t=t: Gui.runCommand(t)), ("undo " + t, lambda: Gui.runCommand("Std_Undo")),
              ("ok " + t, lambda t=t: try_ok(t)), ("close " + t, lambda: Gui.Control.closeDialog())]
steps += [("alive", lambda: check("after Undo and OK in every tool panel MyCAD still runs", True))]
run(steps)
