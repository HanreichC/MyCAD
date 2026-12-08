# SPDX-License-Identifier: LGPL-2.1-or-later
"""GUI-Fuzz 08.12. (Seed 15): Hält das? bei an Druckansicht, Rückgängig, Klick, Esc stürzte ab. Das Panel schaltete
die Druckansicht im Destruktor wieder an, die zeigt „Preparing …“ und verarbeitet dafür Ereignisse; mitten im
verzögerten Löschen des Panels löschte das seine Widgets, ~TaskDialog dann noch einmal"""
from harness import *


def body():
    d = doc()
    d.openTransaction("Box")  # Rückgängig nimmt den Körper wieder weg, während Hält das? offen ist
    make_body(rect(0, 0, 40, 30), 0, 10, "Box")
    d.commitTransaction()


run([
    ("body", body),
    ("fit", lambda: Gui.SendMsgToActiveView("ViewFit")),
    ("print view", lambda: Gui.runCommand("Design_PrintView")),
    ("hold", lambda: Gui.runCommand("Design_Hold")),
    ("undo", lambda: Gui.runCommand("Std_Undo")),
    ("click", lambda: view_click(0.5, 0.5)),
    ("esc", lambda: QtTest.QTest.keyClick(view().viewport(), QtCore.Qt.Key_Escape)),
    ("wait", lambda: None),
    ("back", lambda: check("after Esc in Will It Hold? the print view is on again (and MyCAD still runs)",
                           button("Design_PrintView").isChecked())),
])
