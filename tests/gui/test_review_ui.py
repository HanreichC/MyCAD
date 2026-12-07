# SPDX-License-Identifier: LGPL-2.1-or-later
"""D15 über die Oberfläche: „Send for Review“ steht in DATEI neben Export, Dateidialog, Datei liegt da, Hinweis sagt
wie es weitergeht; mit Notizen zurück (wie der Betrachter sie speichert) über Einfügen: Rotstift-Karten erscheinen,
„R1“ rundet die Kante, eine Notiz ohne Korrektur steht als Karte da; Tinte wird ein Scribble; ins Fenster ziehen
geht denselben Weg"""
import json
import os
import sys
from harness import *
import harness

sys.path.append(os.path.join(os.path.dirname(harness.__file__), "..", "design"))
import design  # noqa: E402

PATH = os.environ["OUT"] + ".review.html"
EMPTY = '{"v":1,"notes":[],"strokes":[]}'
DOWN = [0, 0, -1]


def setup():
    if os.path.exists(PATH):  # vom letzten Lauf: sonst fragt der Dialog „Überschreiben?“ und der Test hängt
        os.remove(PATH)
    design.box(doc(), 20, 20, 10)
    for o in doc().Objects:
        if o.TypeId == "Sketcher::SketchObject":
            o.Visibility = False
    Gui.SendMsgToActiveView("ViewAxo")
    Gui.SendMsgToActiveView("ViewFit")


def in_file_menu():
    cmd = str(button("Design_Export").property("command"))
    check("Send for Review sits next to Export in FILE", "Design_Review" in cmd, cmd)


def send():
    def pick():
        d = visible(QtWidgets.QFileDialog)
        if not d:
            L("  no file dialog"); return
        check("the dialog offers a file for any browser", "html" in d[0].nameFilters()[0], str(d[0].nameFilters()))
        [e for e in d[0].findChildren(QtWidgets.QLineEdit) if e.isVisible()][0].setText(PATH)
        d[0].accept()
        activate()
    QtCore.QTimer.singleShot(800, pick)
    Gui.runCommand("Design_Review")


def written():
    ok = os.path.exists(PATH)
    check("the review file is written", ok, PATH)
    check("a note says how it goes on", any("drag it into MyCAD" in n for n in notices()), str(notices()))


def annotate():
    """wie „Speichern“ im Betrachter: Notizen und Tinte in den Review-Block derselben Datei"""
    page = open(PATH, encoding="utf-8").read()
    review = {"v": 1, "notes": [{"text": "R1", "at": [10, 0.5, 10], "view": DOWN},
                                {"text": "Kante etwas weicher?", "at": [19.5, 10, 10], "view": DOWN}],
              "strokes": [{"pts": [[2, 2, 40], [6, 6, 40], [10, 2, 40]], "view": DOWN, "up": [0, 1, 0],
                           "width": 0.4, "depth": 30}]}
    open(PATH, "w", encoding="utf-8").write(page.replace(EMPTY, json.dumps(review)))


def insert():
    def pick():
        d = visible(QtWidgets.QFileDialog)
        if not d:
            L("  no file dialog"); return
        [e for e in d[0].findChildren(QtWidgets.QLineEdit) if e.isVisible()][0].setText(PATH)
        d[0].accept()
        activate()
    QtCore.QTimer.singleShot(800, pick)
    click(button("Design_Import"))


def names():
    return [b.accessibleName() for b in visible(QtWidgets.QPushButton)]


def scribbles():
    return [o for o in doc().Objects if o.TypeId == "Design::Scribble"]


def fillets():
    return [o for o in doc().Objects if o.TypeId == "Design::Fillet"]


def cards_shown():
    check("the cards appear", any(w.objectName() == "Corrections" for w in visible(QtWidgets.QWidget)))
    check("R1 can be applied", "Apply R1" in names(), str(names()))
    labels = [w.text() for w in visible(QtWidgets.QLabel)]
    check("the plain note stands as a card", any("Kante etwas weicher?" in t for t in labels)
          and any("Note from the review" in t for t in labels), str(labels))
    check("the ink became a red pen scribble", len(scribbles()) == 1 and list(scribbles()[0].Counts) == [3],
          str([list(s.Counts) for s in scribbles()]))
    check("a note says what came back", any("1 red pen strokes" in n or "2 notes" in n for n in notices()), str(notices()))


def apply_r1():
    [b for b in visible(QtWidgets.QPushButton) if b.accessibleName() == "Apply R1"][0].click()


def dropped():
    """ins Fenster ziehen: MainWindow::loadUrls ruft DesignReview.insert über die angemeldete Endung"""
    vp = Gui.ActiveDocument.ActiveView.graphicsView().viewport()
    mime = QtCore.QMimeData()
    mime.setUrls([QtCore.QUrl.fromLocalFile(PATH)])
    p = QtCore.QPointF(vp.width() / 2, vp.height() / 2)
    for kind in (QtCore.QEvent.DragEnter, QtCore.QEvent.Drop):
        QtWidgets.QApplication.sendEvent(vp, QtGui.QDropEvent(p, QtCore.Qt.CopyAction, mime, QtCore.Qt.LeftButton,
                                                              QtCore.Qt.NoModifier, kind))


W = ("wait", lambda: None)
run([("activate", activate), ("setup", setup), W,
     ("menu", in_file_menu),
     ("send", send), W, W, W,
     ("written", written),
     ("annotate", annotate),
     ("insert", insert), W, W, W,
     ("cards", cards_shown),
     ("apply", apply_r1), W,
     ("filleted", lambda: check("R1 rounds the front edge", len(fillets()) == 1
                                and abs(fillets()[0].Size.Value - 1) < 1e-9, str(len(fillets())))),
     ("drop", dropped), W, W,
     ("again", lambda: check("dropping the file adds its ink again", len(scribbles()) == 2, str(len(scribbles())))),
     ("errors", lambda: check("no errors", not errors(), str(errors()))),
     ])
