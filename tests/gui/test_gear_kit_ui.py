# SPDX-License-Identifier: LGPL-2.1-or-later
"""F1 Zahnrad-Baukasten über die Oberfläche, wie ein Mensch mit der Maus: zwei Steine anklicken (das zweite rastet am
ersten ein), ein Rad am Rand drehen (das andere dreht gegenläufig mit), eins in der Mitte greifen und ziehen (rastet
neu ein, Rückgängig holt es zurück), ein drittes auf ein Rad stapeln, Drehen mit U/min, eins zurück ins Panel ziehen,
einen Stein aus dem Panel ins 3D-Fenster fallen lassen"""
import math

from harness import *
import DesignGears as G

S = {}
W = ("wait", lambda: None)
MOVE, PRESS, RELEASE = QtCore.QEvent.MouseMove, QtCore.QEvent.MouseButtonPress, QtCore.QEvent.MouseButtonRelease


def gear(z):
    return [g for g in G.gears(doc()) if g.z == z][0]


def chip(z):
    return [b for b in visible(QtWidgets.QToolButton) if b.objectName() == "Gear%d" % z][0]


def press(w):
    """wie ein Mensch: ist das Panel länger als das Fenster, erst dorthin scrollen, dann klicken"""
    p = w.parentWidget()
    while p is not None and not isinstance(p, QtWidgets.QScrollArea):
        p = p.parentWidget()
    if p is not None:
        p.ensureWidgetVisible(w)
        QtWidgets.QApplication.processEvents()
    click(w)


def status():
    return [w for w in visible(QtWidgets.QLabel) if w.objectName() == "GearStatus"][0].text()


def mouse(kind, p, buttons):
    vp = view().viewport()
    button = QtCore.Qt.NoButton if kind == MOVE else QtCore.Qt.LeftButton
    QtWidgets.QApplication.sendEvent(vp, QtGui.QMouseEvent(kind, QtCore.QPointF(p), QtCore.QPointF(vp.mapToGlobal(p)),
                                                           button, buttons, QtCore.Qt.NoModifier))


def drag(points):
    """Maus hin, drücken, über die Punkte ziehen, loslassen (Punkte im Viewport)"""
    mouse(MOVE, points[0], QtCore.Qt.NoButton)
    mouse(PRESS, points[0], QtCore.Qt.LeftButton)
    for p in points[1:]:
        mouse(MOVE, p, QtCore.Qt.LeftButton)
    mouse(RELEASE, points[-1], QtCore.Qt.NoButton)


def line(a, b, n=10):
    return [screen_of(a + (b - a) * (k / n)) for k in range(n + 1)]


def turned(before, after):
    return math.degrees(G._angle(before, after, App.Vector(0, 0, 1)))


def top_view():
    v = Gui.ActiveDocument.ActiveView
    v.viewTop()
    v.fitAll()


def placed():
    gs = G.gears(doc())
    check("two clicks lay two gears, each its own component", len(gs) == 2 and all(g.own for g in gs),
          str([(g.z, g.own) for g in gs]))
    a, b = gear(20), gear(40)
    check("the second snaps into the first, tooth in gap", G.meshes(a, b) and abs(G.phase_error(a, b)) < 1e-6,
          "%.3f" % G.distance(a, b))
    check("the panel says what turns with it", status().split("\n")[0] == "1 gear turns with it · 2 : 1", status())


def turn_by_rim():
    S["a"], S["b"] = gear(20).tooth, gear(40).tooth
    c, r = App.Vector(0, 0, 6), 9.9  # Rand des 20er (Kopfkreis 11)
    drag([screen_of(c + App.Vector(r * math.cos(math.radians(d)), r * math.sin(math.radians(d)), 0))
          for d in range(90, 151, 10)])


def turned_both():
    da, db = turned(S["a"], gear(20).tooth), turned(S["b"], gear(40).tooth)
    check("grabbing the rim turns the gear", abs(da - 60) < 3, "%.2f°" % da)
    check("the other turns the other way at half the speed", abs(db + da / 2) < 1e-6, "%.2f° vs %.2f°" % (db, da))
    check("still tooth in gap", abs(G.phase_error(gear(20), gear(40))) < 1e-6)


def move_by_middle():
    S["before"] = gear(40).center
    drag(line(App.Vector(30, 0, 6), App.Vector(3, 31, 6)))


def moved():
    a, b = gear(20), gear(40)
    check("dragged to the top it snaps in again", abs(G.distance(a, b) - 30) < 1e-6 and b.center.y > 25,
          "%s" % b.center)
    check("tooth in gap after the move", abs(G.phase_error(a, b)) < 1e-6)


def undone():
    check("undo brings it back", gear(40).center.isEqual(S["before"], 1e-6), "%s" % gear(40).center)


def stack():
    b, c = gear(40), gear(16)
    drag(line(App.Vector(c.center.x, c.center.y, 6), App.Vector(b.center.x, b.center.y, 6)))


def stacked():
    b, c = gear(40), gear(16)
    check("a gear dropped on the middle of another sits on top", G.stacked(b, c) and abs(c.center.z - 6) < 1e-6,
          "%s" % c.center)
    check("the panel counts it", status().startswith("2 gears turn with it"), status())


def animate_on():
    S["a"] = gear(20).tooth
    # krumme Drehzahl: bei 30 U/min dreht das 20er je Takt 14,4°, nach 25 Takten stünde der Zahn wieder gleich
    [w for w in visible(QtWidgets.QDoubleSpinBox) if w.accessibleName() == "Speed of the gear you touched last"][0].setValue(7)
    [w for w in visible(QtWidgets.QDoubleSpinBox) if w.accessibleName() == "Torque at the gear you touched last"][0].setValue(0.5)
    press([b for b in visible(QtWidgets.QPushButton) if b.objectName() == "GearTurn"][0])


def animate_off():
    press([b for b in visible(QtWidgets.QPushButton) if b.objectName() == "GearTurn"][0])


def animated():
    check("Turn runs the whole train", abs(turned(S["a"], gear(20).tooth)) > 5, "%.2f°" % turned(S["a"], gear(20).tooth))
    check("after turning it still meshes", abs(G.phase_error(gear(20), gear(40))) < 1e-6)
    check("the panel shows the play at the output", "Play at the output (Gear 20): " in status(), status())


def put_away():
    c = gear(16)
    panel = [w for w in visible(QtWidgets.QWidget) if w.objectName() == "GearKit"][0]
    p = harness_pos(panel)
    start = screen_of(App.Vector(c.center.x, c.center.y, 12))
    drag([start + (p - start) * (k / 10) for k in range(11)])


def harness_pos(w):
    import harness
    p = harness._pos(w)
    return QtCore.QPoint(int(p.x()), int(p.y()))


def away():
    check("dragged back onto the panel it is gone", sorted(g.z for g in G.gears(doc())) == [20, 40],
          str(sorted(g.z for g in G.gears(doc()))))


def drop():
    vp = view().viewport()
    mime = QtCore.QMimeData()
    mime.setData("application/x-mycad-gear", QtCore.QByteArray(b"24"))
    p = screen_of(App.Vector(-35, -20, 0))
    for kind in (QtCore.QEvent.DragEnter, QtCore.QEvent.Drop):
        QtWidgets.QApplication.sendEvent(vp, QtGui.QDropEvent(QtCore.QPointF(p), QtCore.Qt.CopyAction, mime,
                                                              QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, kind))


def dropped():
    g = [g for g in G.gears(doc()) if g.z == 24]
    check("a gear dropped from the panel lies where it fell", len(g) == 1 and (g[0].center - App.Vector(-35, -20, 0)).Length < 1.5,
          str([q.center for q in g]))


def ratio(text):
    def go():
        S["count"] = len(G.gears(doc()))
        f = [e for e in visible(QtWidgets.QLineEdit) if e.objectName() == "GearRatio"][0]
        f.setFocus()
        f.setText(text)
        press([b for b in visible(QtWidgets.QPushButton) if b.objectName() == "GearLay"][0])
    return go


def laid():
    new = sorted(g.z for g in G.gears(doc()))
    check("typing 1:4 lays two more gears", len(new) == S["count"] + 2 and 12 in new and 48 in new, str(new))
    check("the panel says what it found", status().endswith("1 : 4 with 12/48"), status())


def refused():
    check("a ratio it cannot read says how to type it", status() == "Type a ratio like 1:3"
          and len(G.gears(doc())) == S["count"], status())


def rack():
    return [g for g in G.gears(doc()) if g.kind == "rack"][0]


def rack_added():
    k = rack()
    partner = [g for g in G.gears(doc()) if g.kind == "spur" and G.meshes(g, k)]
    check("the Rack brick lays a rack under the last gear, tooth in gap",
          len(partner) == 1 and abs(G.phase_error(partner[0], k)) < 1e-6, str([g.z for g in partner]))
    S["partner"] = partner[0].name if partner else ""


def slide_rack():
    k = rack()
    S["t"] = [g for g in G.gears(doc()) if g.name == S["partner"]][0].tooth
    top = k.center + k.axis * k.h
    start = top + k.tooth * (0.1 * k.length) + k.y * 0.2  # Zahnseite, weit weg vom Rad
    drag(line(start, start + k.tooth * 10))


def rack_slid():
    g = [q for q in G.gears(doc()) if q.name == S["partner"]][0]
    d = turned(S["t"], g.tooth)
    want = math.degrees(10 / g.r)
    check("pushing the rack along turns its gear", abs(d - want) < 3, "%.2f° (want %.2f°)" % (d, want))
    check("and it stays in mesh", abs(G.phase_error(g, rack())) < 1e-6)


def helical_pair():
    S["before"] = {g.name for g in G.gears(doc())}
    press([b for b in visible(QtWidgets.QPushButton) if b.text() == "Helical"][0])
    press(chip(20))
    press(chip(30))


def helical_snapped():
    new = [g for g in G.gears(doc()) if g.name not in S["before"]]
    a, b = sorted(new, key=lambda g: g.z) if len(new) == 2 else (None, None)
    check("with Helical two new gears have slanted teeth of opposite hands and mesh",
          a is not None and abs(a.beta) == 20 and a.beta == -b.beta and G.meshes(a, b)
          and abs(G.phase_error(a, b)) < 1e-6, str([(g.z, g.beta) for g in new]))


def two_pulleys():
    S["before"] = {g.name for g in G.gears(doc())}
    for _ in range(2):
        press([b for b in visible(QtWidgets.QToolButton) if b.objectName() == "GearPulley"][0])


def belted():
    new = [g for g in G.gears(doc()) if g.name not in S["before"] and g.kind == "pulley"]
    pairs = [(a.name, b.name) for a, b in G.belted(G.gears(doc()))]
    check("two Pulley clicks lay two pulleys with a belt between them",
          len(new) == 2 and len(pairs) == 1 and set(pairs[0]) == {g.name for g in new}, str(pairs))
    check("the panel names the belt", "GT2 belt " in status(), status())


def search_gear():
    S["count"] = len(G.gears(doc()))
    Gui.runCommand("MyCAD_Search")
    f = [e for e in visible(QtWidgets.QLineEdit) if e.accessibleName() == "Search"][0]
    f.clear()
    f.insert("gear 20 teeth")
    QtTest.QTest.keyClick(f, QtCore.Qt.Key_Return)


def searched():
    check("Ctrl+K 'gear 20 teeth' opens the kit and lays a gear",
          len(G.gears(doc())) == S["count"] + 1 and any(w.objectName() == "GearKit" for w in visible(QtWidgets.QWidget)),
          "%d gears" % len(G.gears(doc())))


def planetary():
    S["before"] = {g.name for g in G.gears(doc())}
    f = [e for e in visible(QtWidgets.QLineEdit) if e.objectName() == "GearRatio"][0]
    f.setText("1:5")
    press([b for b in visible(QtWidgets.QToolButton) if b.objectName() == "GearPlanet"][0])


def planetary_laid():
    new = [g for g in G.gears(doc()) if g.name not in S["before"]]
    carriers = [g for g in new if g.kind == "carrier"]
    rings = [g for g in new if g.kind == "ring"]
    check("the Planet brick lays sun, planets, a held ring and a carrier",
          len(carriers) == 1 and len(rings) == 1 and rings[0].held and len(new) == 6, str([(g.kind, g.z) for g in new]))
    sun = [g for g in new if g.kind == "spur" and G.carrier_of(g, G.gears(doc())) is None]
    if carriers and sun:
        ratio, jam = G.train(G.gears(doc()), sun[0])
        check("the sun drives the carrier 1 : 5", not jam and abs(ratio[carriers[0].name] - 0.2) < 1e-9, str(ratio))
    check("the panel says what it laid", "Planetary gear 1 : 5" in status(), status())


def bevel():
    S["before"] = {g.name for g in G.gears(doc())}
    [e for e in visible(QtWidgets.QLineEdit) if e.objectName() == "GearRatio"][0].setText("1:1")
    press([b for b in visible(QtWidgets.QToolButton) if b.objectName() == "GearBevel"][0])


def bevel_laid():
    new = [g for g in G.gears(doc()) if g.name not in S["before"]]
    check("the Bevel brick lays a pair at a right angle that meshes",
          len(new) == 2 and all(g.kind == "bevel" for g in new) and G.meshes(*new)
          and abs(new[0].axis.dot(new[1].axis)) < 1e-9, str([(g.kind, g.z) for g in new]))


def worm():
    S["before"] = {g.name for g in G.gears(doc())}
    [e for e in visible(QtWidgets.QLineEdit) if e.objectName() == "GearRatio"][0].setText("1:20")
    press([b for b in visible(QtWidgets.QToolButton) if b.objectName() == "GearWorm"][0])


def worm_laid():
    new = [g for g in G.gears(doc()) if g.name not in S["before"]]
    worms = [g for g in new if g.kind == "worm"]
    check("the Worm brick lays a worm and its wheel that mesh",
          len(new) == 2 and len(worms) == 1 and G.meshes(*new), str([(g.kind, g.z) for g in new]))
    check("the panel says it locks itself", "self-locking" in status(), status())


def cycloid():
    S["before"] = {g.name for g in G.gears(doc())}
    [e for e in visible(QtWidgets.QLineEdit) if e.objectName() == "GearRatio"][0].setText("1:10")
    press([b for b in visible(QtWidgets.QToolButton) if b.objectName() == "GearCycloid"][0])


def cycloid_laid():
    new = [g for g in G.gears(doc()) if g.name not in S["before"]]
    check("the Cycloid brick lays a pin ring and its disc", sorted(g.kind for g in new) == ["disc", "pinring"],
          str([(g.kind, g.z) for g in new]))
    check("the panel says how the disc turns", "Cycloid: the disc turns 1 : 10 against the crank" in status(), status())


run([("activate", activate),
     ("kit", lambda: Gui.runCommand("Design_GearKit")), W,
     ("20", lambda: press(chip(20))), W,
     ("40", lambda: press(chip(40))), W,
     ("placed", placed),
     ("top", top_view), W,
     ("turn", turn_by_rim), W,
     ("turned", turned_both),
     ("move", move_by_middle), W,
     ("moved", moved),
     ("undo", lambda: Gui.runCommand("Std_Undo")), W,
     ("undone", undone),
     ("redo", lambda: Gui.runCommand("Std_Redo")), W,
     ("16", lambda: press(chip(16))), W,
     ("stack", stack), W,
     ("stacked", stacked),
     ("animate", animate_on), W, ("shot", lambda: shot("gear_kit")), W,
     ("stop", animate_off), W,
     ("animated", animated),
     ("put away", put_away), W,
     ("away", away),
     ("drop", drop), W,
     ("dropped", dropped),
     ("ratio", ratio("1:4")), W,
     ("laid", laid),
     ("bad ratio", ratio("fast")), W,
     ("refused", refused),
     ("rack", lambda: press([b for b in visible(QtWidgets.QToolButton) if b.objectName() == "GearRack"][0])), W,
     ("rack added", rack_added),
     ("fit", top_view), W,
     ("slide", slide_rack), W,
     ("slid", rack_slid),
     ("shot rack", lambda: shot("gear_rack")),
     ("helical", helical_pair), W, W,
     ("helical snapped", helical_snapped),
     ("shot helical", lambda: (top_view(), shot("gear_helical"))),
     ("straight again", lambda: press([b for b in visible(QtWidgets.QPushButton) if b.text() == "Straight"][0])),
     ("pulleys", two_pulleys), W, W,
     ("belted", belted),
     ("shot belt", lambda: (top_view(), shot("gear_belt"))),
     ("planetary", planetary), W, W,
     ("planetary laid", planetary_laid),
     ("shot planetary", lambda: (top_view(), shot("gear_planetary"))),
     ("bevel", bevel), W,
     ("bevel laid", bevel_laid),
     ("worm", worm), W, W,
     ("worm laid", worm_laid),
     ("cycloid", cycloid), W, W,
     ("cycloid laid", cycloid_laid),
     ("shot bevel", lambda: (Gui.ActiveDocument.ActiveView.viewIsometric(), Gui.SendMsgToActiveView("ViewFit"),
                             shot("gear_bevel"))),
     ("close", lambda: Gui.Control.closeDialog()), W,
     ("search", search_gear), W, W,
     ("searched", searched),
     ("close again", lambda: Gui.Control.closeDialog()), W,
     ("errors", lambda: check("no errors", not errors(), str(errors()))),
     ])
