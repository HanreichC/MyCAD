# SPDX-License-Identifier: LGPL-2.1-or-later
"""12.5 Werkstattblatt über die Oberfläche: im Menü DATEI neben Export, Dateidialog mit PDF/DXF, Datei liegt danach da,
Hinweis sagt wo; ohne Körper ein Hinweis statt eines leeren Blatts"""
import os
from harness import *

DXF = os.environ["OUT"] + ".sheet.dxf"


def build():
    if os.path.exists(DXF):  # vom letzten Lauf: sonst fragt der Dialog „Überschreiben?“ und der Test hängt
        os.remove(DXF)
    make_body(rect(0, 0, 40, 30), 0, 8, "Plate")


def in_file_menu():
    b = button("Design_Export")
    check("Workshop Sheet sits next to Export in FILE", "Design_WorkshopSheet" in str(b.property("command")),
          str(b.property("command")))


def make_sheet():
    def pick():
        d = visible(QtWidgets.QFileDialog)
        if not d:
            L("  no file dialog"); return
        filters = d[0].nameFilters()
        check("the dialog offers PDF and DXF", len(filters) == 2 and "pdf" in filters[0] and "dxf" in filters[1], str(filters))
        [e for e in d[0].findChildren(QtWidgets.QLineEdit) if e.isVisible()][0].setText(DXF)
        d[0].accept()
        activate()
    Gui.Selection.clearSelection()
    QtCore.QTimer.singleShot(800, pick)
    Gui.runCommand("Design_WorkshopSheet")


def written():
    ok = os.path.exists(DXF)
    check("the DXF is written", ok, DXF)
    if ok:
        lines = open(DXF, encoding="cp1252").read().splitlines()
        check("with views and the main dimensions", "VISIBLE" in lines and "40" in lines and "30" in lines and "8" in lines,
              str(lines.count("LINE")))
    check("a note says where it went", any("Workshop sheet saved" in n for n in notices()), str(notices()))


def nothing_to_draw():
    body("Plate").Visibility = False
    Gui.runCommand("Design_WorkshopSheet")


def says_why():
    check("without a body there is a hint, no dialog", not visible(QtWidgets.QFileDialog)
          and any("no body for a workshop sheet" in n for n in notices()), str(notices()))
    body("Plate").Visibility = True


W = ("wait", lambda: None)
run([("activate", activate), ("build", build), W,
     ("menu", in_file_menu),
     ("sheet", make_sheet), W, W, W,
     ("written", written),
     ("empty", nothing_to_draw), W,
     ("why", says_why),
     ("errors", lambda: check("no errors", not errors(), str(errors()))),
     ])
