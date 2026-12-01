# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Notiz rechnet rückwärts, über die Oberfläche: Regeln in eine Notiz tippen und Enter schreibt „→ ok“ bzw. „⚠ …“
dahinter; ein Ziel setzt den Parameter so, dass die Höhe stimmt; wird das Teil später zu groß, meldet sich die Regel
von selbst; Strg+K „Does it tip over?“ antwortet als Hinweis"""
from harness import *

S = {}
W = ("wait", lambda: None)


def note_edit():
    return [e for e in visible(QtWidgets.QPlainTextEdit) if e.objectName() == "NoteText"][0]


def note():
    return [o for o in doc().Objects if o.TypeId == "Design::Note"][0]


def setup():
    S["box"] = make_body(rect(0, 0, 40, 20), 0, 10, "Box")


def write(text):
    def go():
        note_edit().setFocus()
        note_edit().setPlainText(text)
        QtTest.QTest.keyClick(note_edit(), QtCore.Qt.Key_End, QtCore.Qt.ControlModifier)
        QtTest.QTest.keyClick(note_edit(), QtCore.Qt.Key_Return)  # Enter gleicht ab
    return go


def bind():
    ext = [o for o in doc().Objects if o.TypeId == "Design::Extrude"][0]
    ext.setExpression("Distance", "Parameters.Tall")
    doc().recompute()


def rules_checked():
    lines = note().Text.split("\n")
    S["lines"] = lines
    check("a rule that holds gets → ok", any(l.startswith("Rule: fits in 50 x 50 x 50 → ok") for l in lines), str(lines))
    check("a rule that fails says why", any(l.startswith("Rule: fits in 30 x 30 x 30 ⚠ is 40 × 20 × 10 mm") for l in lines),
          str(lines))


def goal():
    text = note().Text
    write(text.split("\n")[0] + "\n" + "\n".join(l.split(" →")[0].split(" ⚠")[0] for l in text.split("\n")[1:])
          + "\nGoal: Height = 25 mm by Tall")()


def goal_reached():
    h = S["box"].Shape.BoundBox.ZLength
    check("the goal sets the parameter so the height fits", abs(h - 25) < 0.05, "%.3f" % h)
    lines = note().Text.split("\n")
    check("the parameter line follows", lines[0].startswith("Tall = 25"), lines[0])
    check("the goal line says what it found", any(l.startswith("Goal: Height = 25 mm by Tall → Tall = 25") for l in lines),
          str(lines))


def taller():
    ext = [o for o in doc().Objects if o.TypeId == "Design::Extrude"][0]
    ext.setExpression("Distance", None)
    ext.Distance = 60
    doc().recompute()


def rule_breaks():
    lines = note().Text.split("\n")
    check("after the change the rule fails by itself", any(l.startswith("Rule: fits in 50 x 50 x 50 ⚠") for l in lines),
          str(lines))
    said = [n for n in notices() if "Rule: fits in" in n and "Rule: Rule:" not in n]
    check("a newly broken rule says so once", sum("fits in 50 x 50 x 50 ⚠" in n for n in notices()) == 1, str(notices()))
    check("a rule that stays broken does not repeat", sum("fits in 30 x 30 x 30 ⚠" in n for n in notices()) == 1, str(said))


def ask_tip():
    Gui.runCommand("MyCAD_Search")
    f = [e for e in visible(QtWidgets.QLineEdit) if e.accessibleName() == "Search"][0]
    f.clear(); f.insert("Does it tip over?")
    QtTest.QTest.keyClick(f, QtCore.Qt.Key_Return)


def tip_answered():
    check("Ctrl+K answers whether it stands", any("Does it tip over?: It stands." in n for n in notices()), str(notices()))


run([("activate", activate), ("setup", setup), W,
     ("new note", lambda: click(button("Design_Note"))), W,
     ("write", write("Tall = 10 mm\nRule: fits in 50 x 50 x 50\nRule: fits in 30 x 30 x 30")), W, W,
     ("rules", rules_checked),
     ("bind", bind), W,
     ("goal", goal), W, W, W,
     ("reached", goal_reached),
     ("taller", taller), W, W, W,
     ("breaks", rule_breaks),
     ("tip", ask_tip), W, W,
     ("tip answered", tip_answered),
     ("errors", lambda: check("no errors", not errors(), str(errors()))),
     ])
