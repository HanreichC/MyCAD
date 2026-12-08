# SPDX-License-Identifier: LGPL-2.1-or-later
"""Erklär-Clips der Werkzeuge aus Phase 15: Hält das?, Zahnrad-Baukasten, Größenvergleich, Filmscharnier,
Festkörpergelenk, Biegeschnitte, Fingerzinken, Scheiben, Gestänge, Bahnkurve. Läuft nach create.py, utilities.py und
workshop.py in den Globals von tools/help_images.py und nutzt deren Helfer (cr_*, ut_*, ws_*). Eigene Namen: ph_."""
import math


def ph_panel(cls, name):
    """sichtbares Widget im Panel nach objectName"""
    return [w for w in visible(cls) if w.objectName() == name][0]


def ph_click(get):
    """Knopf im Panel: Kreis (auch im Glas), dann auslösen"""
    def go():
        w = get()
        cr_ring(w)
        w.click()
    return go


def ph_drag(points, ms=45):
    """Ziehen in der 3D-Ansicht entlang der 3D-Punkte points (zur Laufzeit auf den Bildschirm gerechnet)"""
    def make():
        pts = [ut_at(*ut_screen(p)) for p in points]
        acts = [lambda: (record_click(ut_view().viewport().mapToGlobal(pts[0].toPoint())),
                         ut_mouse(QtCore.QEvent.MouseMove, pts[0], QtCore.Qt.NoButton, QtCore.Qt.NoButton),
                         ut_mouse(QtCore.QEvent.MouseButtonPress, pts[0]))]
        acts += [lambda p=p: ut_mouse(QtCore.QEvent.MouseMove, p, QtCore.Qt.NoButton) for p in pts[1:]]
        acts.append(lambda: ut_mouse(QtCore.QEvent.MouseButtonRelease, pts[-1], QtCore.Qt.LeftButton, QtCore.Qt.NoButton))
        return acts
    ut_anim(make, len(points) + 1, ms)


def ph_face(b, pred):
    return [f"Face{i}" for i, f in enumerate(b.Shape.Faces, 1) if pred(f.CenterOfMass)][0]


# --- Hält das?: Balken, oben belastet, am Ende gehalten; 3 kg hält, 30 kg bricht -----------------------------------
def ph_hold():
    ut_rec()
    cr_build("beam", cr_fit(0, 0, 0, 10, 100, 10), keep("b", lambda: box(0, 0, 10, 100, 10, name="Shelf Bracket")))
    step("Design_Hold", lambda: cr_use("Design_Hold"))
    wait(2)
    step("load", lambda: cr_sel(st["b"], ph_face(st["b"], lambda c: abs(c.z - 10) < 1e-6), V(5, 70, 10)))
    wait(2)
    step("held", lambda: cr_sel(st["b"], ph_face(st["b"], lambda c: abs(c.y) < 1e-6), V(5, 0, 5)))
    wait(4)
    ut_type(lambda: ph_panel(QtWidgets.QLineEdit, "HoldAmount"), "3 kg", ms=140)
    wait(4)
    ut_type(lambda: ph_panel(QtWidgets.QLineEdit, "HoldAmount"), "30 kg", ms=140)
    wait(4)
    step("check", lambda: L("  hold: %r" % ph_panel(QtWidgets.QLabel, "HoldVerdict").text()))
    step("ok", cr_seq(cr_ok_ring, accept))
    wait()


# --- Zahnrad-Baukasten: zwei Räder antippen, sie rasten ein; am Rand ziehen dreht beide -----------------------------
def ph_gear_kit():
    ut_rec()
    step("fit", lambda: (Gui.ActiveDocument.ActiveView.viewTop(), cr_fit(-15, -25, 0, 75, 25, 6, top=True)()))
    step("Design_GearKit", lambda: cr_use_variant("Design_GearKit"))
    wait(2)
    step("20", ph_click(lambda: ph_panel(QtWidgets.QToolButton, "Gear20")))
    wait(2)
    step("40", ph_click(lambda: ph_panel(QtWidgets.QToolButton, "Gear40")))
    wait(3)
    step("fit", lambda: cr_fit(-15, -25, 0, 75, 25, 6, top=True)())
    wait()
    ph_drag([V(9.9 * math.cos(math.radians(d)), 9.9 * math.sin(math.radians(d)), 6) for d in range(90, 181, 6)])
    wait(3)
    step("check", lambda: L("  gear kit: %s" % ph_panel(QtWidgets.QLabel, "GearStatus").text()))
    step("turn", ph_click(lambda: ph_panel(QtWidgets.QPushButton, "GearTurn")))
    wait(5)
    step("stop", lambda: ph_panel(QtWidgets.QPushButton, "GearTurn").click())
    step("close", lambda: Gui.Control.closeDialog())
    wait()


# --- Größenvergleich: Münze und Karte neben das Teil ----------------------------------------------------------------
def ph_compare():
    ut_rec()
    cr_build("box", cr_fit(-60, -40, 0, 60, 40, 10), keep("b", lambda: box(0, 0, 40, 20, 10, name="Box")))
    step("Design_Compare", lambda: cr_use_variant("Design_Compare"))
    wait(2)
    for kind in ("coin", "card", "hand"):
        step(kind, ph_click(lambda k=kind: ph_panel(QtWidgets.QCheckBox, "Compare_" + k)))
        wait(2)
    step("close", lambda: Gui.Control.closeDialog())
    wait()


# --- Biegen: Biegeschnitte in eine Platte, Filmscharnier, Festkörpergelenk -------------------------------------------
def ph_kerf():
    ut_rec()
    cr_build("plate", cr_fit(-50, -30, 0, 50, 30, 3), keep("b", lambda: box(-50, -30, 50, 30, 3, name="Plate")))
    step("face", lambda: cr_sel(st["b"], top(st["b"]), V(0, 0, 3)))
    wait()
    cr_tool("Design_KerfBend", variant=True, settle=3)
    wait(2)


def ph_living_hinge():
    ut_rec()
    step("fit", cr_fit(-30, -15, 0, 30, 15, 3))
    step("Design_LivingHinge", lambda: cr_use_variant("Design_LivingHinge"))
    wait(3)
    step("fix", ph_click(lambda: [b for b in visible(QtWidgets.QPushButton) if b.text().startswith("Use bend length")][0]))
    wait(3)
    step("ok", cr_seq(cr_ok_ring, accept, lambda: L("  living hinge: errors=%s" % errors())))
    wait()


def ph_flexure():
    ut_rec()
    step("fit", cr_fit(-14, -6, 0, 14, 6, 8))
    cr_tool("Design_Flexure", variant=True, settle=3)
    wait(2)


# --- Laser: Fingerzinken an Boden und Wand, Scheiben aus einem Klotz ------------------------------------------------
def ph_finger_joint():
    ut_rec()

    def build():
        st["bottom"] = box(0, 0, 100, 60, 3, name="Bottom")
        st["wall"] = box(0, 0, 100, 3, 40, name="Wall")
    cr_build("plates", cr_fit(0, 0, 0, 100, 60, 40), build)
    step("select", lambda: (cr_sel(st["bottom"], "", V(50, 40, 3)), QtCore.QTimer.singleShot(
        500, lambda: cr_sel(st["wall"], "", V(50, 0, 30), add=True))))
    wait(2)
    cr_tool("Design_FingerJoint", variant=True, settle=3)
    wait(2)
    step("corner", cr_fit(0, 0, 0, 30, 20, 20))  # nah an die Ecke: in der Totalen sind 3-mm-Zinken nicht zu sehen
    wait(2)
    step("hide wall", lambda: setattr(st["wall"], "Visibility", False))
    wait(3)
    step("show wall", lambda: setattr(st["wall"], "Visibility", True))
    wait(2)


def ph_laser_slices():
    ut_rec()
    cr_build("block", cr_fit(-20, -20, 0, 20, 20, 30),
             keep("b", lambda: make_body([circle(0, 0, 20)], 0, 30, "Vase")))
    step("select", lambda: cr_sel(st["b"], "", V(0, -20, 15)))
    wait()
    cr_tool("Design_LaserSlices", lambda: cr_pick("Method", "Interlocked"), variant=True, settle=3)
    wait(2)


# --- Gestänge: Viergelenk als Strichmännchen, Bahnkurve, Gestänge bauen ---------------------------------------------
def ph_four_bar():
    import Design
    import Sketcher
    a = V(5, 10 * math.sin(math.radians(60)), 0)
    c = V(40, 0, 0)
    d = (c - a).Length
    x = (d * d + 35 * 35 - 20 * 20) / (2 * d)
    u = (c - a) * (1 / d)
    b = a + u * x + V(-u.y, u.x, 0) * math.sqrt(35 * 35 - x * x)
    sk = Design.newSketch(Design.root(doc()))
    for p, q in [(V(), c), (V(), a), (a, b), (b, c)]:
        sk.addGeometry(Part.LineSegment(p, q))
    sk.addConstraint([Sketcher.Constraint("Block", 0), Sketcher.Constraint("Coincident", 0, 1, 1, 1),
                      Sketcher.Constraint("Coincident", 1, 2, 2, 1), Sketcher.Constraint("Coincident", 2, 2, 3, 1),
                      Sketcher.Constraint("Coincident", 3, 2, 0, 2)])
    doc().recompute()
    return sk


def ph_trace_path():
    ut_rec()
    cr_build("sketch", cr_fit(-25, -25, 0, 65, 45, 0, top=True), keep("sk", ph_four_bar))
    step("edit", lambda: (cr_pause(), Gui.ActiveDocument.setEdit(st["sk"].Name)))
    wait(2)
    step("fit", lambda: (Gui.SendMsgToActiveView("ViewFit"), Gui.ActiveDocument.ActiveView.zoomOut()))  # die Skizze zoomt nah heran, der Kurbelkreis ragte links hinaus
    wait()
    step("resume", cr_resume)
    step("Design_TracePath", lambda: cr_use("Design_TracePath"))
    wait(4)
    step("check", lambda: L("  trace: %d curves" % sum(1 for g in st["sk"].Geometry if g.TypeId == "Part::GeomBSplineCurve")))
    step("leave", lambda: (cr_pause(), Gui.ActiveDocument.resetEdit()))
    wait(2)
    step("resume", cr_resume)


def ph_build_linkage():
    ut_rec()
    cr_build("sketch", cr_fit(-15, -25, 0, 55, 45, 10), keep("sk", ph_four_bar))
    step("select", lambda: cr_sel(st["sk"], "", V(20, 0, 0)))
    wait()
    cr_tool("Design_BuildLinkage", settle=4)
    wait(2)

    def turn():
        crank = [j for j in doc().Objects if j.TypeId == "Design::Joint" and j.Moving.Label == "Crank"]
        if crank:
            harness.record_motion([lambda: (setattr(crank[0], "Angle", crank[0].Angle.Value + 6), doc().recompute())] * 20, 90)
    step("turn", turn)
    wait(3)



# --- Dateien: Speichern-Dialog in einen leeren Ordner, Name tippen, Speichern ----------------------------------------
def ph_save(title, name, out):
    """Speichern-Dialog von title (vorher ut_modal) in den leeren Ordner out, name tippen, Speichern"""
    def folder():
        import shutil
        shutil.rmtree(out, ignore_errors=True)
        os.makedirs(out, exist_ok=True)
        visible(QtWidgets.QFileDialog)[0].setDirectory(out)
    step("dialog", folder)
    wait()
    ut_type(lambda: [e for e in visible(QtWidgets.QFileDialog)[0].findChildren(QtWidgets.QLineEdit) if e.isVisible()][0], name)
    wait()
    step("Save", lambda: (ut_press(ut_text_button(visible(QtWidgets.QFileDialog)[0], "Save", QtWidgets.QPushButton)), ut_activate()))
    wait(3)
    step("check", lambda: L("  %s: files=%s" % (title, os.listdir(out))))


def ph_open(path):
    """Öffnen-Dialog: Pfad eintragen, Öffnen"""
    ut_type(lambda: [e for e in visible(QtWidgets.QFileDialog)[0].findChildren(QtWidgets.QLineEdit) if e.isVisible()][0], path, ms=30)
    wait()
    step("Open", lambda: (ut_press(ut_text_button(visible(QtWidgets.QFileDialog)[0], "Open", QtWidgets.QPushButton)), ut_activate()))


def ph_workshop_sheet():
    ut_rec()
    cr_build("plate", keep("b", lambda: box(0, 0, 60, 40, 8, name="Plate")), ut_fit)
    step("Design_WorkshopSheet", lambda: (ut_modal("Workshop Sheet", 150), cr_use_variant("Design_WorkshopSheet")))
    wait(2)
    ph_save("Workshop Sheet", "Plate", "/tmp/clip-sheet")


def ph_laser_export():
    ut_rec()

    def build():
        st["bottom"] = box(0, 0, 100, 60, 3, name="Bottom")
        st["wall"] = box(0, 0, 100, 3, 40, name="Wall")
        ut_fit()
    cr_build("plates", build)
    step("Design_LaserExport", lambda: (ut_modal("Export for Laser", 150), cr_use_variant("Design_LaserExport")))
    wait(2)
    ph_save("Export for Laser", "Box", "/tmp/clip-laser")


def ph_publish():
    ut_rec()

    def build():
        st["b"] = box(0, 0, 40, 30, 10, name="Box")
        import shutil
        shutil.rmtree("/tmp/clip-publish", ignore_errors=True)
        os.makedirs("/tmp/clip-publish")
        doc().saveAs("/tmp/clip-publish/Box.FCStd")
        ut_fit()
    cr_build("saved", build)
    step("Design_Publish", lambda: cr_use_variant("Design_Publish"))
    wait(6)
    step("check", lambda: L("  publish: %s" % sorted(os.listdir("/tmp/clip-publish"))))


REVIEW = "/tmp/clip-review/Box.review.html"


def ph_review():
    ut_rec()

    def build():
        st["b"] = box(0, 0, 20, 20, 10, name="Box")
        import shutil
        shutil.rmtree("/tmp/clip-review", ignore_errors=True)
        ut_fit()
    cr_build("box", build)
    step("Design_Review", lambda: (ut_modal("Send for Review", 150), cr_use_variant("Design_Review")))
    wait(2)
    ph_save("Send for Review", "Box.review.html", "/tmp/clip-review")

    def annotate():  # wie „Speichern“ im Betrachter (der läuft im Browser, nicht im Clip)
        import json
        page = open(REVIEW, encoding="utf-8").read()
        review = {"v": 1, "notes": [{"text": "R1", "at": [10, 0.5, 10], "view": [0, 0, -1]},
                                    {"text": "Edge a bit softer?", "at": [19.5, 10, 10], "view": [0, 0, -1]}],
                  "strokes": [{"pts": [[2, 2, 40], [6, 6, 40], [10, 2, 40]], "view": [0, 0, -1], "up": [0, 1, 0],
                               "width": 0.4, "depth": 30}]}
        open(REVIEW, "w", encoding="utf-8").write(page.replace('{"v":1,"notes":[],"strokes":[]}', json.dumps(review)))
    step("annotate", annotate)
    step("Design_Import", lambda: (ut_modal(None, 150), cr_use("Design_Import")))
    wait(2)
    ph_open(REVIEW)
    wait(4)
    step("apply", lambda: ut_click_glass(lambda: [b for b in visible(QtWidgets.QPushButton) if b.accessibleName() == "Apply R1"][0])())
    wait(4)
    step("check", lambda: L("  review: %s errors=%s" % (volumes(), errors())))


def ph_phone():
    ut_rec()
    cr_build("box", keep("b", lambda: box(0, 0, 40, 30, 10, name="Box")), ut_fit)
    step("Design_ConnectPhone", lambda: (ut_modal("Connect Phone", 150), cr_use_variant("Design_ConnectPhone")))
    wait(6)
    step("disconnect", lambda: ut_press(ut_text_button(ut_dialog("Connect Phone"), "Disconnect", QtWidgets.QPushButton)))
    wait()


def ph_gridfinity_photo():
    ut_rec()
    photo = "/tmp/clip-tools.png"

    def paint():  # Foto: helles Papier, zwei dunkle Werkzeuge (wie test_gridfinity_ui)
        img = QtGui.QImage(1000, 600, QtGui.QImage.Format_RGB32)
        img.fill(QtGui.QColor(225, 225, 220))
        p = QtGui.QPainter(img)
        p.fillRect(100, 150, 400, 120, QtGui.QColor(40, 40, 45))
        p.fillRect(600, 350, 250, 60, QtGui.QColor(40, 40, 45))
        p.end()
        img.save(photo)
    cr_build("photo", paint)
    step("Design_GridfinityPhoto", lambda: (ut_modal("Gridfinity Bin from Photo", 150), cr_use_variant("Design_GridfinityPhoto")))
    wait(2)
    ph_open(photo)
    wait(2)
    ut_type(lambda: visible(QtWidgets.QInputDialog)[0].findChild(QtWidgets.QLineEdit), "150", ms=140)
    step("ok", lambda: (ut_press(ut_text_button(visible(QtWidgets.QInputDialog)[0], "OK", QtWidgets.QPushButton)), ut_activate()))
    wait(5)
    step("fit", ut_fit)
    wait(3)
    step("check", lambda: L("  gridfinity: %s %s" % (App.ActiveDocument.Label, volumes())))


def ph_measure_print():
    ut_rec()

    def build():  # Platte mit zwei Löchern und Druck-Passung (wie test_measure_print_ui)
        d = doc()
        root = Design.root(d)
        b = d.addObject("Design::Primitive", "Primitive"); root.addObject(b); Design.addToTimeline(b)
        b.Type = "Box"; b.Length = 40; b.Width = 20; b.Height = 10
        plate = Design.newBody(b); plate.Label = "Plate"
        d.recompute()
        sk = d.addObject("Sketcher::SketchObject", "Sketch")
        d.getObject("Sketches").addObject(sk)
        sk.Placement = App.Placement(V(0, 0, 10), App.Rotation())
        for x in (-10, 10):
            sk.addGeometry(Part.Point(V(x, 0, 0)))
        h = d.addObject("Design::Hole", "Hole"); root.addObject(h); Design.addToTimeline(h)
        h.Sketch = sk; h.Diameter = 4; h.ThroughAll = True
        Design.attachToBodies(h, [plate])
        sk.Visibility = False
        d.recompute()
        ut_fit()
    import Design
    cr_build("plate", build)
    step("Design_MeasurePrint", lambda: (ut_modal("Measure the Print", 150), cr_use_variant("Design_MeasurePrint")))
    wait(2)

    def caliper():
        acts = []
        for value in ("4,20\n", "3.81\n"):  # wie ein USB-Messschieber: Ziffern, dann Enter
            for c in value:
                acts.append(lambda c=c: QtTest.QTest.keyClick(QtWidgets.QApplication.focusWidget(), QtCore.Qt.Key_Return)
                            if c == "\n" else QtTest.QTest.keyClicks(QtWidgets.QApplication.focusWidget(), c))
        return acts
    ut_anim(caliper, 10, 160)
    wait(2)
    step("learn", lambda: ut_press(ut_text_button(ut_dialog("Measure the Print"), "Learn", QtWidgets.QPushButton)))
    wait(3)
    step("forget", lambda: (L("  measured: %s" % __import__("DesignCalibrate").measurements()),
                            __import__("DesignCalibrate").forget()))  # spätere Clips ohne Ausgleich


def ph_stamp():
    ut_rec()

    def build():  # Platte mit Dom (Gruppe „Boss“) und ein Deckel daneben (wie test_stamp_ui)
        import Design
        import tempfile
        App.ParamGet("User parameter:BaseApp/Preferences/MyCAD").SetString("ProjectsFolder", tempfile.mkdtemp())
        plate = box(0, 0, 60, 40, 5, name="Plate")
        st["lid"] = box(100, 0, 180, 50, 10, name="Lid")
        sk = Design.newSketch(Design.root(doc()))
        sk.AttachmentSupport = [Design.stableRef(plate, top(plate))]
        sk.MapMode = "FlatFace"
        doc().recompute()
        c = sk.Placement.inverse().multVec(V(20, 20, 5))
        sk.addGeometry(Part.Circle(V(c.x, c.y, 0), V(0, 0, 1), 4))
        doc().recompute()
        prof = [o for o in sk.InList if o.TypeId == "Design::Profiles"][0]
        f = doc().addObject("Design::Extrude", "Extrude"); Design.root(doc()).addObject(f); Design.addToTimeline(f)
        f.Profile = (prof, ["Face1"]); f.Distance = 8; f.Operation = "Join"
        Design.attachToBodies(f, [plate])
        doc().recompute()
        Design.setTimelineGroup([sk, f], "Boss")
        sk.Visibility = False
        ut_fit()
    cr_build("boss", build)

    def menu_pick(entry):
        for m in visible(QtWidgets.QMenu):
            hit = [a for a in m.actions() if a.text() == entry]
            if hit:
                r = m.actionGeometry(hit[0])
                QtTest.QTest.mouseMove(m.windowHandle(), r.center())
                QtTest.QTest.mouseClick(m.windowHandle(), QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, r.center())

    def save():
        chip = [b for b in visible(QtWidgets.QToolButton) if b.property("timelineGroup") == "Boss"][0]
        ut_ring(chip)
        QtCore.QTimer.singleShot(1200, lambda: menu_pick("Save as Stamp"))
        QtWidgets.QApplication.sendEvent(chip, QtGui.QContextMenuEvent(QtGui.QContextMenuEvent.Mouse, chip.rect().center()))
    step("save", save)
    wait(3)

    def stamp():
        QtCore.QTimer.singleShot(1200, lambda: menu_pick("Boss"))
        cr_use_variant("Design_Stamp")
    step("Design_Stamp", stamp)
    wait(3)
    step("place", lambda: (ut_ring_at(V(140, 25, 10)), click_at(V(140, 25, 10))))
    wait(3)
    step("check", lambda: L("  stamp: %s errors=%s" % (volumes(), errors())))


def ph_variants():
    ut_rec()

    cr_build("box", keep("b", lambda: box(0, 0, 40, 20, 10, name="Box")), ut_fit)
    step("Design_Note", lambda: use("Design_Note"))
    wait()
    ut_note_keys("Tall = 10 mm\n")
    wait()

    def bind():
        ext = [o for o in doc().Objects if o.TypeId == "Design::Extrude"][0]
        ext.setExpression("Distance", "Parameters.Tall")
        doc().recompute()
        [o for o in doc().Objects if o.TypeId == "Design::Note"][0].Visibility = False
    step("bind", bind)
    wait()
    step("Design_Variants", lambda: cr_use_variant("Design_Variants"))
    wait(2)

    def pick():
        c = [c for c in visible(QtWidgets.QComboBox) if c.objectName() == "VariantName"][0]
        ut_ring(c)
        c.setCurrentIndex([i for i in range(c.count()) if c.itemText(i).startswith("Tall")][0])
    step("pick", pick)
    wait()
    step("show", ph_click(lambda: ph_panel(QtWidgets.QPushButton, "VariantShow")))
    wait(16)  # die Bilder rechnen eine Weile; danach stehen sie ein paar Sekunden

    def tiles():
        return sorted((t for t in visible(QtWidgets.QToolButton) if t.objectName().startswith("Variant")
                       and t.objectName()[7:].isdigit()), key=lambda t: int(t.objectName()[7:]))
    step("take", lambda: ph_click(lambda: tiles()[1])())  # die zweite: weiter unten liegen sie außerhalb des Panels
    wait(5)
    step("check", lambda: L("  variants: %d tiles %s" % (len(tiles()), volumes())))
    step("close", lambda: Gui.Control.closeDialog())
    wait()


def ph_print_estimate():
    ut_rec()
    cr_build("plate", keep("b", lambda: box(0, 0, 40, 40, 10, name="Plate")), ut_fit,
             lambda: [Gui.ActiveDocument.ActiveView.zoomOut() for _ in range(2)])
    step("wide", lambda: (harness._rec["frames"].clear(), harness._rec.__setitem__("crop", (0, 1100)),
                          harness._record_frame()))  # die Anzeige steht unter dem Browser, links im Fenster

    def ring():
        lab = [w for w in QtWidgets.QApplication.allWidgets() if w.objectName() == "PrintEstimate"][0]
        cr_ring(lab)
        L("  estimate: %s" % lab.text())
    step("estimate", ring)
    wait(2)

    def taller():
        ext = [o for o in doc().Objects if o.TypeId == "Design::Extrude"][0]
        return [lambda h=h: (setattr(ext, "Distance", h), doc().recompute()) for h in range(12, 31, 2)]
    ut_anim(taller, 10, 250)
    wait()
    step("fit", lambda: (ut_fit(), [Gui.ActiveDocument.ActiveView.zoomOut() for _ in range(2)]))
    step("estimate", ring)
    wait(3)


def ph_note_rules():
    ut_rec()
    cr_build("box", keep("b", lambda: box(0, 0, 40, 20, 10, name="Box")), ut_fit)
    step("Design_Note", lambda: use("Design_Note"))
    wait()
    ut_note_keys("Tall = 10 mm\n")

    def bind():
        ext = [o for o in doc().Objects if o.TypeId == "Design::Extrude"][0]
        ext.setExpression("Distance", "Parameters.Tall")
        doc().recompute()
    step("bind", bind)
    ut_note_keys("Rule: fits in 50 x 50 x 50\n", ms=70)
    wait(2)
    ut_note_keys("Goal: Height = 25 mm by Tall\n", ms=70)
    wait(3)
    step("fit", ut_fit)
    wait(2)
    step("check", lambda: L("  note rules: %r height=%.2f" % (ut_note_edit().toPlainText(), st["b"].Shape.BoundBox.ZLength)))


# --- Zahnrad neu: schräg verzahnt mit Kopffase, das Gegenrad mit entgegengesetztem Winkel ----------------------------
def ph_gear():
    cr_build("fit", cr_fit(-20, -20, 0, 38, 20, 6))
    cr_tool("Design_Gear", lambda: cr_type_at("Module", "1.5"), lambda: cr_type_at("Teeth", "24"),
            lambda: cr_type_at("Helix angle", "20"), lambda: cr_type_at("Tip chamfer", "0.3"),
            lambda: cr_type_at("Bore", "8"), variant=True)
    wait()
    cr_tool("Design_Gear", lambda: cr_type_at("Module", "1.5"), lambda: cr_type_at("Teeth", "12"),
            lambda: cr_type_at("Helix angle", "-20"), lambda: cr_type_at("Position X", "27"),
            lambda: cr_type_at("Rotation", "195"), variant=True)
    wait(2)



# --- Druck: Lage vorschlagen (eine stehende Platte legt sich hin), zu langes Teil zum Drucken teilen -----------------
def ph_print_suggest():
    """der Hut aus der Druckansicht: aufrecht hängt die Platte über (orange), der Vorschlag legt sie aufs Bett"""
    def build():
        dz = ci_design(); d = doc()
        _, b = dz.box(d, 20, 20, 20, at=(-10, -10))
        dz.extrude(d, dz.sketch(d, dz.rect(-25, -25, 25, 25), App.Placement(V(0, 0, 20), App.Rotation())), 3, op="Join", bodies=[b])
        for o in d.Objects:
            if o.TypeId == "Sketcher::SketchObject":
                o.Visibility = False
    ci_model(build, 1.4, 40, CI_LOW)
    step("Design_PrintView", lambda: use("Design_PrintView"))
    wait(3)
    step("suggest", lambda: ci_press([b for b in visible(QtWidgets.QPushButton) if b.text() == "Suggest Orientation"][0]))
    wait(3)
    step("turn up", lambda: ci_turn(CI_LOW, CI_ISO))
    wait(3)
    step("check", lambda: L("  suggest: errors=%s" % errors()))


def ph_print_split():
    """zu lang fürs Bett (220 mm): in der Mitte geteilt, das rechte Stück kurz weggeschoben, damit Stift und Loch zu sehen sind"""
    ci_model(lambda: box(0, 0, 300, 30, 10, name="Rail"), 1.2, 40)
    step("Design_PrintSplit", lambda: cr_use_variant("Design_PrintSplit"))
    wait(5)

    def apart():
        right = max((o for o in doc().Objects if o.TypeId == "Design::Body"), key=lambda o: o.Shape.BoundBox.XMin)
        ci_later([lambda k=k: setattr(right, "Placement", App.Placement(V(3 * k, 0, 0), App.Rotation())) for k in range(1, 11)], 90)
    step("apart", apart)
    wait(2)
    step("closer", lambda: ci_later([lambda: ci_zoom(0.88) for _ in range(3)], 90))
    wait(3)
    step("check", lambda: L("  split: %s errors=%s" % (volumes(), errors())))


# --- Skizze: Maße ergänzen aus der Palette ------------------------------------------------------------------------
def ph_sketch_complete():
    import Sketcher
    L_ = lambda x0, y0, x1, y1: Part.LineSegment(V(x0, y0, 0), V(x1, y1, 0))
    sd_open_sketch([L_(-25, -15, 25, -15), L_(25, -15, 25, 15), L_(25, 15, -25, 15), L_(-25, 15, -25, -15)],
                   [Sketcher.Constraint("Coincident", i, 2, (i + 1) % 4, 1) for i in range(4)])
    wait()

    def complete():
        b = [b for b in visible(QtWidgets.QToolButton) if b.objectName() == "PaletteRow" and "missing" in b.text()][0]
        record_click(sd_vp().mapToGlobal(sd_pos(b)))
        L("  palette: %r" % b.text())
        b.click()
    step("complete", complete)
    wait(4)
    step("check", lambda: L("  complete: dof=%s constraints=%d" % (st["sk"].solve(), st["sk"].ConstraintCount)))
    sd_leave()


# --- Zahnräder per Satz: Strg+K „ratio 1:4“, dann „planetary 1:5“ -------------------------------------------------
def ph_search_gears():
    ut_rec()
    step("top", lambda: (Gui.ActiveDocument.ActiveView.viewTop(), cr_fit(-20, -40, 0, 80, 40, 6, top=True)()))
    ws_command("ratio 1:4")
    wait(4)
    step("fit", lambda: (Gui.ActiveDocument.ActiveView.viewTop(), panel_fit()))
    wait(3)
    step("check", lambda: L("  gears: %s" % [w.text() for w in visible(QtWidgets.QLabel) if w.objectName() == "GearStatus"]))

scenario("Design_Hold", ph_hold, view="none", fixed=True)
scenario("Design_GearKit", ph_gear_kit, view="none", fixed=True)
scenario("Design_Compare", ph_compare, view="none", fixed=True)
scenario("Design_KerfBend", ph_kerf, view="none", fixed=True)
scenario("Design_LivingHinge", ph_living_hinge, view="none", fixed=True)
scenario("Design_Flexure", ph_flexure, view="none", fixed=True)
scenario("Design_FingerJoint", ph_finger_joint, view="none", fixed=True)
scenario("Design_LaserSlices", ph_laser_slices, view="none", fixed=True)
scenario("Design_TracePath", ph_trace_path, view="none", fixed=True)
scenario("Design_BuildLinkage", ph_build_linkage, view="none", fixed=True)
scenario("Design_WorkshopSheet", ph_workshop_sheet, view="none", fixed=True)
scenario("Design_LaserExport", ph_laser_export, view="none", fixed=True)
scenario("Design_Publish", ph_publish, view="none", fixed=True)
scenario("Design_Review", ph_review, view="none", fixed=True)
scenario("Design_ConnectPhone", ph_phone, view="none", fixed=True)
scenario("Design_GridfinityPhoto", ph_gridfinity_photo, view="none", fixed=True)
scenario("Design_MeasurePrint", ph_measure_print, view="none", fixed=True)
scenario("Design_Stamp", ph_stamp, view="none", fixed=True)
scenario("Design_Variants", ph_variants, view="none", fixed=True)
scenario("print_estimate", ph_print_estimate, view="none", fixed=True)
scenario("note_rules", ph_note_rules, view="none", fixed=True)
scenario("Design_Gear", ph_gear, view="none", fixed=True)
ci_scenario("Design_PrintSuggest", ph_print_suggest, final=None)
ci_scenario("Design_PrintSplit", ph_print_split, final=None)
sd_sketch_clip("Design_SketchComplete", ph_sketch_complete)
scenario("search_gears", ph_search_gears, view="none", fixed=True)
