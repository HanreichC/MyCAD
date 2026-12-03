# SPDX-License-Identifier: LGPL-2.1-or-later
"""A5 Varianten-Galerie über die Oberfläche: Parameter aus der Notiz wählen, Stufen zeigen (Bilder mit Inhalt, Text
mit Druckzeit und Ampel), danach steht das Teil wie vorher; Klick auf ein Bild übernimmt die Stufe, Strg+Z nimmt sie
zurück; eine Konfiguration zeigt ihre Spalten; Strg+K „Variants of Tall 8 to 12“ öffnet und rechnet gleich"""
from harness import *

S = {}
W = ("wait", lambda: None)
TEXT = "Tall = 10 mm\nSize: S | M\nWide = 20 mm | 40 mm"


def note():
    return [o for o in doc().Objects if o.TypeId == "Design::Note"][0]


def setup():
    S["box"] = make_body(rect(0, 0, 40, 20), 0, 10, "Box")


def write():
    e = [e for e in visible(QtWidgets.QPlainTextEdit) if e.objectName() == "NoteText"][0]
    e.setFocus()
    e.setPlainText(TEXT)
    QtTest.QTest.keyClick(e, QtCore.Qt.Key_End, QtCore.Qt.ControlModifier)
    QtTest.QTest.keyClick(e, QtCore.Qt.Key_Return)


def bind():
    ext = [o for o in doc().Objects if o.TypeId == "Design::Extrude"][0]
    ext.setExpression("Distance", "Parameters.Tall")
    doc().recompute()
    S["text"] = note().Text
    note().Visibility = False  # Karte zu (wie ihr ×): sie läge sonst über den unteren Kacheln des Panels


def panel_combo():
    return [c for c in visible(QtWidgets.QComboBox) if c.objectName() == "VariantName"][0]


def pick(prefix):
    def go():
        c = panel_combo()
        c.setCurrentIndex([i for i in range(c.count()) if c.itemText(i).startswith(prefix)][0])
    return go


def show():
    press([b for b in visible(QtWidgets.QPushButton) if b.objectName() == "VariantShow"][0])


def tiles():
    return sorted((t for t in visible(QtWidgets.QToolButton) if t.objectName().startswith("Variant")
                   and t.objectName()[7:].isdigit()), key=lambda t: int(t.objectName()[7:]))


def painted(tile):
    """Anteil der Pixel im Bild, die nicht durchsichtig sind (das Teil ist gerendert, nicht leer)"""
    img = tile.icon().pixmap(tile.iconSize()).toImage()
    step = max(1, img.width() // 40)
    seen = [img.pixelColor(x, y).alpha() > 0 for x in range(0, img.width(), step) for y in range(0, img.height(), step)]
    return sum(seen) / len(seen)


def shown():
    t = tiles()
    S["tiles"] = t
    check("five steps for Tall", len(t) == 5, str([x.text() for x in t]))
    check("first lines are the values", [x.text().split("\n")[0] for x in t] == ["5 mm", "7.5 mm", "10 mm", "12.5 mm", "15 mm"],
          str([x.text().split("\n")[0] for x in t]))
    check("each tile names print time and the check", all("≈" in x.text() and "No supports" in x.text() for x in t),
          t[0].text() if t else "")
    check("pictures show the part", all(painted(x) > 0.05 for x in t), str([round(painted(x), 3) for x in t]))
    check("the current step is marked", [bool(x.property("current")) for x in t] == [False, False, True, False, False])
    check("the part is as before", abs(S["box"].Shape.BoundBox.ZLength - 10) < 1e-6, str(S["box"].Shape.BoundBox.ZLength))
    check("the note is as before", note().Text == S["text"], note().Text)


def take_last():
    press(tiles()[-1])


def taken():
    check("a click takes the step", abs(S["box"].Shape.BoundBox.ZLength - 15) < 1e-6, str(S["box"].Shape.BoundBox.ZLength))
    check("the note line follows", note().Text.startswith("Tall = 15 mm"), note().Text)
    check("the frame moves to it", [bool(x.property("current")) for x in tiles()] == [False, False, False, False, True])
    status = [l for l in visible(QtWidgets.QLabel) if l.objectName() == "VariantStatus"][0].text()
    check("the panel says what it took", status == "Took Tall = 15 mm", status)


def undone():
    check("Ctrl+Z takes it back", abs(S["box"].Shape.BoundBox.ZLength - 10) < 1e-6, str(S["box"].Shape.BoundBox.ZLength))


def config_shown():
    t = tiles()
    check("a configuration shows its columns", [x.text().split("\n")[0] for x in t] == ["S", "M"], str([x.text() for x in t]))
    check("From and To are hidden for a configuration",
          not any(e.objectName() in ("VariantFrom", "VariantTo") for e in visible(QtWidgets.QLineEdit)))


def config_taken():
    check("taking a column writes the choice into the note", "Size = M" in note().Text, note().Text)


def ask():
    Gui.Control.closeDialog()
    Gui.runCommand("MyCAD_Search")
    f = [e for e in visible(QtWidgets.QLineEdit) if e.accessibleName() == "Search"][0]
    f.clear(); f.insert("Variants of Tall 8 to 12")
    QtTest.QTest.keyClick(f, QtCore.Qt.Key_Return)


def asked():
    t = tiles()
    check("Ctrl+K opens the gallery with the range", [x.text().split("\n")[0] for x in t] == ["8 mm", "9 mm", "10 mm", "11 mm", "12 mm"],
          str([x.text().split("\n")[0] for x in t]))
    check("and picks the parameter", panel_combo().currentText().startswith("Tall"), panel_combo().currentText())


run([("activate", activate), ("setup", setup), W,
     ("new note", lambda: click(button("Design_Note"))), W,
     ("write", write), W, W,
     ("bind", bind), W,
     ("open", lambda: Gui.runCommand("Design_Variants")), W,
     ("pick", pick("Tall")), ("show", show), W, W, W,
     ("shown", shown), ("shot", lambda: shot("variants")),
     ("take", take_last), W, W,
     ("taken", taken),
     ("undo", lambda: Gui.runCommand("Std_Undo")), W, W,
     ("undone", undone),
     ("pick config", pick("Size")), ("show config", show), W, W, W,
     ("config shown", config_shown),
     ("take config", lambda: press(tiles()[1])), W, W,
     ("config taken", config_taken),
     ("ask", ask), W, W, W, W, W,
     ("asked", asked),
     ("close", lambda: Gui.Control.closeDialog()), W,
     ("errors", lambda: check("no errors", not errors(), str(errors()))),
     ])
