# SPDX-License-Identifier: LGPL-2.1-or-later
"""Hilfen für GUI-Tests: echte Mausklicks auf Glass-Panels, Schritte mit Pause, Protokoll nach $OUT.txt."""
import os
import FreeCAD as App, FreeCADGui as Gui, Part
from PySide6 import QtCore, QtGui, QtWidgets, QtTest

# Immer gespeichert (Idee 7) stört den festen Takt der Tests: aus, test_versions_ui schaltet es gezielt ein
App.ParamGet("User parameter:BaseApp/Preferences/MyCAD").SetBool("AlwaysSave", False)
# Tests klicken Werkzeuge direkt in der Toolbar: alle zeigen (kompakt mit Kategorien prüft test_toolbar_categories)
App.ParamGet("User parameter:BaseApp/Preferences/MyCAD").SetBool("ToolbarFull", True)
# Hinweise unter dem ViewCube erscheinen nur bei aktivem Fenster (für Nutzer bleibt das so). Am Desktop läuft ein Test
# oft ohne Fokus und sähe sie nie, unter Xvfb ist das Fenster dagegen aktiv: für Tests immer zeigen
App.ParamGet("User parameter:BaseApp/Preferences/NotificationArea").SetBool("PreventNonIntrusiveNotificationsWhenWindowNotActive", False)
mw = Gui.getMainWindow()
mw.resize(1500, 950)
_log = open(os.environ["OUT"] + ".txt", "w")
_keep = []  # Python-Wrapper am Leben halten, sonst löscht PySide die C++-Objekte


def L(text):
    _log.write(text + "\n"); _log.flush()


def doc():
    return App.ActiveDocument


def view():
    """3D-Ansicht des aktiven Designs; die erste sichtbare wäre bei zwei offenen Designs oft die des anderen (dann
    lenkte activate() den Fokus und das aktive Design dorthin um). Ohne Design: die Startseite."""
    try:
        v = Gui.ActiveDocument.ActiveView.graphicsView()
    except Exception:
        v = [v for v in mw.findChildren(QtWidgets.QGraphicsView) if v.isVisible()][0]
    _keep.append(v); return v


def _pos(w):
    top = w
    while top.parentWidget():
        top = top.parentWidget()
    proxy = top.graphicsProxyWidget(); _keep.extend([w, top, proxy])
    return view().mapFromScene(proxy.mapToScene(QtCore.QPointF(w.mapTo(top, w.rect().center()))))


def click(w):
    p = _pos(w)
    record_click(view().viewport().mapToGlobal(p.toPoint() if hasattr(p, "toPoint") else p))
    QtTest.QTest.mouseClick(view().viewport(), QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, p)


def press(w):
    """wie ein Mensch: ist das Panel länger als das Fenster, erst dorthin scrollen, dann klicken"""
    p = w.parentWidget()
    while p is not None and not isinstance(p, QtWidgets.QScrollArea):
        p = p.parentWidget()
    if p is not None:
        p.ensureWidgetVisible(w)
        QtWidgets.QApplication.processEvents()
    click(w)


# --- Aufnahme als GIF (Erklär-Clips der Hilfe, tools/help_images.py) ------------------------------------------------
_rec = {}


def record_start(path, width=880, fps=8, left=306):
    """Fenster laufend aufnehmen, bis record_stop(); Klicks (click, record_click) bekommen einen Kreis, weil das Bild
    den Mauszeiger nicht enthält. left: so viel links weglassen (die Seitenleiste gehört nicht zur Erklärung);
    880 breit = Inhaltsbreite auf GitHub, die Hilfe zeigt den Clip kleiner"""
    import time
    timer = QtCore.QTimer()
    _rec.clear()
    _rec.update(path=path, width=width, ms=1000 // fps, frames=[], clicks=[], timer=timer, clock=time.monotonic, busy=0.0, left=left)
    timer.setInterval(_rec["ms"])
    timer.timeout.connect(_record_frame)
    timer.start()
    _keep.append(timer)
    _record_frame()


def record_click(global_point):
    if _rec:
        p = mw.mapFromGlobal(global_point)
        _rec["clicks"].append((p.x(), p.y(), _rec["clock"]()))


def _record_frame():
    """Bild des Fensters samt offener Dialoge und Menüs (eigene Fenster: mw.grab() sieht sie nicht) und Klick-Kreisen.
    _rec["crop"] = (x, Breite): anderer Ausschnitt als "ohne die linken left Pixel" (z. B. mit Seitenleiste)"""
    if not _rec:
        return
    tops = [w for w in QtWidgets.QApplication.topLevelWidgets()
            if w.isVisible() and w is not mw and w.isWindow() and w.metaObject().className() != "QTipLabel"
            and w.graphicsProxyWidget() is None  # Glas-Panels (GlassContent) liegen in der Szene, mw.grab() hat sie schon
            and w.width() > 8 and w.height() > 8]
    if QtCore.QThread.currentThread().loopLevel() > 1 and not tops:
        return  # verschachtelte Schleife ohne Dialog: das Bild griffe mitten in einen Umbau der Szene (Absturz)
    now = _rec["clock"]() + _rec.get("offset", 0.0)  # offset: Uhr des Clips nach einer Bewegung (record_motion)
    img = mw.grab().toImage().convertToFormat(QtGui.QImage.Format_RGB888)
    painter = QtGui.QPainter(img)
    painter.setRenderHint(QtGui.QPainter.Antialiasing)
    for w in tops:
        at = mw.mapFromGlobal(w.mapToGlobal(QtCore.QPoint(0, 0)))
        if isinstance(w, QtWidgets.QDialog) and not w.testAttribute(QtCore.Qt.WA_TranslucentBackground):
            # Fensterrahmen fehlt unter Xvfb: leichter Schatten statt dessen
            painter.fillRect(QtCore.QRect(at + QtCore.QPoint(-1, -1), w.size() + QtCore.QSize(2, 2)), QtGui.QColor(0, 0, 0, 28))
        painter.drawPixmap(at, w.grab())
    for x, y, t0 in _rec["clicks"]:
        age = now - t0
        if 0 <= age < 0.7:  # Klick: Kreis wächst und blendet aus
            c = QtGui.QColor(0, 136, 255)
            c.setAlphaF(0.85 * (1 - age / 0.7))
            painter.setPen(QtGui.QPen(c, 4))
            painter.setBrush(QtCore.Qt.NoBrush)
            r = 10 + 26 * age / 0.7
            painter.drawEllipse(QtCore.QPointF(x, y), r, r)
    painter.end()
    x0, w = _rec.get("crop") or (_rec["left"], img.width() - _rec["left"])
    _rec["frames"].append((img.copy(x0, 0, w, img.height()).scaledToWidth(_rec["width"], QtCore.Qt.SmoothTransformation), now))
    _rec["busy"] += _rec["clock"]() + _rec.get("offset", 0.0) - now
    _rec["at"] = _rec["clock"]()


_motion = [0]  # laufende record_motion-Folgen: der nächste Schritt wartet, bis sie durch sind


def record_motion(actions, ms=60):
    """Bewegung im Clip flüssig: die Aktionen (Maus ziehen, Rad, Tippen) nacheinander, nach jeder genau ein Bild mit
    festem Abstand ms im GIF, egal wie lange Zeichnen und Aufnehmen dauern. Im Takt der Uhr (unter Software-OpenGL
    ~0,25 s je Bild) fehlten Zwischenstufen, Drehungen und Fahrten ruckelten. Ohne Aufnahme: im Abstand ms wie bisher."""
    actions = list(actions)
    if not _rec:
        for i, a in enumerate(actions):
            QtCore.QTimer.singleShot(i * ms, a)
        return
    _motion[0] += 1
    _rec["timer"].stop()

    def go(i):
        if not _rec:
            _motion[0] -= 1
            return
        if i < len(actions):
            try:
                actions[i]()
            except Exception as e:
                L("  exc in motion: %s: %s" % (type(e).__name__, e))
            QtWidgets.QApplication.processEvents()  # MyCAD zeichnet den Schritt, bevor das Bild entsteht
            frames = _rec["frames"]
            n = len(frames)
            prev = frames[-1][1] if frames else _rec["clock"]()
            _record_frame()
            if len(frames) == n + 1:
                t = prev + ms / 1000.0
                frames[-1] = (frames[-1][0], t)
                _rec["offset"] = t - _rec["clock"]()  # die Uhr des Clips läuft ab hier weiter
                _rec.setdefault("motion", set()).add(t)
            QtCore.QTimer.singleShot(0, lambda: go(i + 1))
        else:
            _motion[0] -= 1
            _rec["timer"].start()
    go(0)


def drive_timer(interval, ticks, ms=60, then=None):
    """Animation von MyCAD (Gelenk: ein Schritt je Tick ihres Timers) im Clip flüssig: den laufenden Timer anhalten und
    je Bild genau einen Tick auslösen. Frei laufend kamen unter Software-OpenGL nur ~4 Bilder/s mit großen Sprüngen"""
    timers = [t for w in QtWidgets.QApplication.topLevelWidgets() for t in w.findChildren(QtCore.QTimer)
              if t.isActive() and t.interval() == interval]
    if not timers:
        L("  drive_timer: no running %d ms timer" % interval)
        return then and then()
    t = timers[-1]
    t.stop()
    t.setSingleShot(True)  # start(0) feuert genau einmal, im processEvents von record_motion vor dem Bild

    def done():
        t.setSingleShot(False)
        if then:
            then()
    record_motion([lambda: t.start(0)] * ticks + [done], ms)


def _swatches():
    """Farben, die im Clip kräftig bleiben müssen, auch wenn sie nur als dünne Linie oder kurz zu sehen sind: Akzent
    (OK, Klick-Kreis), Auswahl und Vorauswahl, Achsen, Skizzenkanten (aus den Einstellungen, die die Shell setzt),
    oranges Profil (ViewProviders.cpp) und Systemfarben (MyStyle-Tokens); Flächenfarben auch schattiert"""
    grp = App.ParamGet("User parameter:BaseApp/Preferences/View")
    def unpack(name):
        v = grp.GetUnsigned(name, 0)
        return (v >> 24 & 255, v >> 16 & 255, v >> 8 & 255)
    lines = [unpack(n) for n in ("AxisXColor", "AxisYColor", "AxisZColor", "EditedEdgeColor", "ConstructionColor",
                                 "ExternalColor", "SketchSelectionColor") if grp.GetUnsigned(n, 0)]
    lines += [(0, 136, 255), (0, 113, 227), (255, 56, 60), (255, 141, 40), (52, 199, 89)]  # accent, accentText, red, orange, green
    faces = [unpack(n) for n in ("SelectionColor", "HighlightColor") if grp.GetUnsigned(n, 0)] + [(255, 199, 133)]
    return lines + [tuple(int(c * k) for c in rgb) for rgb in faces for k in (1.0, 0.85, 0.7, 0.55)]


def _quantize(frames):
    """Eine Palette für alle Bilder (Unverändertes bleibt gleich, die GIF speichert nur Änderungen): Grundfarben aus bis
    zu 16 Bildern über den ganzen Clip, eigene Plätze für kräftige Farben (aus nur ein paar Bildern fehlten das Rot der
    Überhänge und das Blau der Auswahl, sie wurden gelb bzw. grau) und für die festen Farben aus _swatches()"""
    from PIL import Image
    w, h = frames[0].size
    pick = [frames[i * (len(frames) - 1) // 15] for i in range(16)] if len(frames) > 16 else frames
    sample = Image.new("RGB", (w, h * len(pick)))
    for i, f in enumerate(pick):
        sample.paste(f, (0, h * i))
    # NEAREST: eine verkleinerte Probe mittelte dünne farbige Linien (Achsen, Skizzenkanten) in den Hintergrund
    small = sample.resize((w // 2, h * len(pick) // 2), Image.NEAREST)
    vivid = [px for px in getattr(small, "get_flattened_data", small.getdata)() if max(px) - min(px) > 70]
    fixed = [c for rgb in _swatches() for c in rgb]
    extra = []
    if vivid:
        v = Image.new("RGB", (len(vivid), 1)); v.putdata(vivid)
        extra = v.quantize(40, method=Image.Quantize.MEDIANCUT).getpalette()[:40 * 3]
    n = 256 - (len(fixed) + len(extra)) // 3
    base = sample.quantize(n, method=Image.Quantize.MEDIANCUT).getpalette()[:n * 3]
    pal = Image.new("P", (1, 1)); pal.putpalette((base + extra + fixed + [0] * 768)[:768])
    return [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]


def record_stop(hold=1.5, longest=1.2):
    """Aufnahme beenden und als GIF speichern. Gleiche Bilder hintereinander werden eins; was länger still steht (Warten
    auf den nächsten Schritt), zeigt der Clip höchstens longest Sekunden. Das letzte Bild steht hold Sekunden, dann
    beginnt der Clip von vorn."""
    from PIL import Image
    _rec["timer"].stop()
    _record_frame()
    frames, times = [], []
    last = None
    for q, t in _rec["frames"]:
        raw = bytes(q.constBits())
        if raw == last:
            continue
        last = raw
        frames.append(Image.frombuffer("RGB", (q.width(), q.height()), raw, "raw", "RGB", q.bytesPerLine(), 1))
        times.append(t)
    motion = _rec.get("motion", set())
    times.append(_rec["frames"][-1][1])
    durations = [max(_rec["ms"], min(int((b - a) * 1000), int(longest * 1000))) for a, b in zip(times, times[1:])]
    durations[-1] += int(hold * 1000)
    w, h = frames[0].size
    # MyCAD zeichnet nach einem Kamera- oder Farbwechsel ein paar Mal nach (Schatten, Schraffur): solche kurzen
    # Zwischenbilder fallen weg, wenn gleich danach wieder fast das ganze Bild wechselt (spart je ~100 KB)
    from PIL import ImageChops
    keep_f, keep_d = [frames[0]], [durations[0]]
    for f, d, t in zip(frames[1:], durations[1:], times[1:]):
        b = ImageChops.difference(f, keep_f[-1]).getbbox()
        # Bewegungsbilder (record_motion) bleiben alle: zusammengelegt ruckelte jede Drehung
        if t not in motion and keep_d[-1] < 200 and len(keep_f) > 1 and b and (b[2] - b[0]) * (b[3] - b[1]) > w * h // 4:
            prev = ImageChops.difference(keep_f[-1], keep_f[-2]).getbbox()
            if prev and (prev[2] - prev[0]) * (prev[3] - prev[1]) > w * h // 4:
                keep_f[-1] = f; keep_d[-1] += d
                continue
        keep_f.append(f); keep_d.append(d)
    frames = _quantize(keep_f)
    durations = keep_d
    frames[0].save(_rec["path"], save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=False)
    L("GIF %s: %d Bilder, %.1f s, %d KB" % (os.path.basename(_rec["path"]), len(frames), sum(durations) / 1000,
                                           os.path.getsize(_rec["path"]) // 1024))
    _rec.clear()


def dclick(w):
    vp, p = view().viewport(), _pos(w)
    QtTest.QTest.mousePress(vp, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, p)
    QtTest.QTest.mouseRelease(vp, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, p)
    QtTest.QTest.mouseDClick(vp, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, p)
    QtTest.QTest.mouseRelease(vp, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, p)


def visible(cls):
    r = [w for w in QtWidgets.QApplication.allWidgets() if isinstance(w, cls) and w.isVisible()]
    _keep.extend(r); return r


def button(cmd):
    """Glass-Toolbar-Button eines Befehls (nicht der gleichnamige der Kontext-Leiste an der Auswahl)"""
    for b in visible(QtWidgets.QToolButton):
        if b.objectName() in ("GlassButton", "GlassProminent") and not b.property("contextBar") and cmd in (b.property("command"), str(b.property("command")).split("|")[0]):
            return b
    raise RuntimeError("no glass button for " + cmd)


def timeline():
    return [b for b in visible(QtWidgets.QToolButton) if b.objectName() == "GlassButton" and not b.property("command")]


def ok():
    click([b for b in visible(QtWidgets.QPushButton) if b.text().replace("&", "") == "OK"][0])


def view_click(fx, fy):
    v = view(); p = QtCore.QPoint(int(v.width() * fx), int(v.height() * fy))
    QtTest.QTest.mouseMove(v.viewport(), p)
    QtTest.QTest.mouseClick(v.viewport(), QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, p)


def esc():
    QtTest.QTest.keyClick(view().viewport(), QtCore.Qt.Key_Escape)


def type_into(n, text, cls=QtWidgets.QAbstractSpinBox):
    """n-tes sichtbares Eingabefeld (von oben) überschreiben"""
    box = sorted(visible(cls), key=lambda w: w.mapToGlobal(QtCore.QPoint(0, 0)).y())[n]
    box.lineEdit().selectAll(); QtTest.QTest.keyClicks(box.lineEdit(), text)


def field(label):
    """Eingabefeld rechts neben der Beschriftung label (Feature-Dialog). Über die Lage statt über das QFormLayout:
    PySide verwechselt sonst das Layout eines neuen Dialogs mit dem eines schon gelöschten."""
    kinds = (QtWidgets.QAbstractSpinBox, QtWidgets.QComboBox, QtWidgets.QPushButton, QtWidgets.QLineEdit)
    for lab in visible(QtWidgets.QLabel):
        if lab.text() != label:
            continue
        top = lab.mapToGlobal(QtCore.QPoint(0, 0)); mid = top.y() + lab.height() // 2
        cands = [w for cls in kinds for w in visible(cls) if w.parentWidget() is lab.parentWidget()
                 and w.mapToGlobal(QtCore.QPoint(0, 0)).x() > top.x()
                 and abs(w.mapToGlobal(QtCore.QPoint(0, w.height() // 2)).y() - mid) < max(lab.height(), 12)]
        if cands:
            w = min(cands, key=lambda w: w.mapToGlobal(QtCore.QPoint(0, 0)).x())
            _keep.append(w); return w
    raise RuntimeError("no field " + label)


def shown(label):
    """Ist ein Feld mit dieser Beschriftung sichtbar?"""
    try:
        return field(label).isVisible()
    except RuntimeError:
        return False


def type_field(label, text):
    box = field(label)
    edit = box.lineEdit() if hasattr(box, "lineEdit") else box
    edit.selectAll(); QtTest.QTest.keyClicks(edit, text)  # kein Enter: das bestätigt den ganzen Dialog


def choose(item_text, index):
    cb = [c for c in visible(QtWidgets.QComboBox) if c.findText(item_text) >= 0][0]
    cb.setCurrentIndex(index)


def checkbox(text):
    return [b for b in visible(QtWidgets.QCheckBox) if b.text() == text][0]


def body(label):
    return [o for o in doc().Objects if o.TypeId == "Design::Body" and o.Label == label][0]


def volumes():
    return [(b.Label, round(b.Shape.Volume, 1), b.Visibility) for b in doc().Objects if b.TypeId == "Design::Body"]


def errors():
    return [(o.Name, o.getStatusString()) for o in doc().Objects if "Invalid" in o.State]


def make_body(geos, z, h, name):
    """Body per Skript (Skizze + Profil + Extrude) für schnelle Testaufbauten"""
    d = doc(); root = [o for o in d.Objects if o.TypeId == "App::Part"][0]
    sk = d.addObject("Sketcher::SketchObject", "Sketch"); sk.Placement.Base.z = z
    for g in geos:
        sk.addGeometry(g)
    d.getObject("Sketches").addObject(sk)
    prof = d.addObject("Design::Profiles", "Profiles"); prof.Sketch = sk; root.addObject(prof)
    ext = d.addObject("Design::Extrude", "Extrude"); ext.Profile = (prof, []); ext.Distance = h; root.addObject(ext)
    b = d.addObject("Design::Body", "Body"); b.Label = name; ext.Bodies = [b]; b.Tip = ext
    d.getObject("Bodies").addObject(b)
    sk.Visibility = False; prof.Visibility = False
    d.recompute(); return b


def rect(x0, y0, x1, y1):
    p = [App.Vector(x0, y0, 0), App.Vector(x1, y0, 0), App.Vector(x1, y1, 0), App.Vector(x0, y1, 0)]
    return [Part.LineSegment(p[i], p[(i + 1) % 4]) for i in range(4)]


def top_face(b):
    return "Face%d" % (1 + max(range(len(b.Shape.Faces)), key=lambda k: b.Shape.Faces[k].CenterOfMass.z))


START_PAGE = False  # True: Test beginnt auf der Startseite (ohne Design)


def _when_idle(fn, quiet=0.25, limit=10.0):
    """fn aufrufen, sobald MyCAD mit allem fertig ist: 0,25 s lang kommt jeder 25-ms-Timer pünktlich dran.
    Unter Last (CI: 8 GUI-Tests parallel mit Software-OpenGL) dauert das von selbst länger; nach 10 s geht es
    trotzdem weiter, damit eine Daueranimation den Test nicht aufhält."""
    import time
    start = calm = last = time.monotonic()

    recorded = [_rec.get("busy", 0.0)]
    before = [last]

    def tick():
        nonlocal calm, last
        now = time.monotonic()
        own = _rec.get("busy", 0.0) - recorded[0]  # eine laufende GIF-Aufnahme (record_start) ist keine Arbeit von MyCAD
        recorded[0] = _rec.get("busy", 0.0)
        # Nach jedem Bild der Aufnahme zeichnet Qt die 3D-Ansicht neu (50–90 ms mit Software-OpenGL, nicht in "busy"):
        # ohne diese Nachsicht kam MyCAD während einer Aufnahme nie zur Ruhe und jeder Schritt wartete 10 s.
        # ponytail: feste 0,1 s statt gemessener Zeichenzeit; längere Arbeit (Neuberechnung) bleibt Unruhe
        if _rec.get("at", -1.0) >= before[0]:
            own += 0.1
        # Timer kam zu spät: es lief noch Arbeit; oder eine Clip-Bewegung läuft (außer sie wartet in einem modalen Feld,
        # das ein Klick am Ende geöffnet hat: dann ist der nächste Schritt dran, er tippt hinein)
        if now - last - own > 0.045 or (_motion[0] and not QtWidgets.QApplication.activeModalWidget()):
            calm = now
        before[0], last = last, now
        if now - calm >= quiet or now - start >= limit:
            if now - calm < quiet:
                # H2: zeichnet MyCAD ständig neu, kostet das Akku. Ein Fehler, außer der Test erwartet es (Animation,
                # absichtlich lange Rechnung): dann steht im Test eine Zeile "# log-ok: nicht zur Ruhe". Auf einer stark
                # belasteten Maschine (CI: 8 GUI-Tests parallel mit Software-OpenGL) nur ein Hinweis: dort dauert schon
                # gewöhnliche Arbeit länger als 10 s, und ein Test fiele ohne eigenen Fehler
                script = os.environ.get("SCRIPT", "")
                allowed = not script or "# log-ok: nicht zur Ruhe" in open(script, encoding="utf-8").read() \
                    or slowness() >= 2.0
                L(("  busy" if allowed else "FAIL busy") + ": MyCAD kam %.0f s lang nicht zur Ruhe" % limit)
            fn()
        else:
            QtCore.QTimer.singleShot(25, tick)
    QtCore.QTimer.singleShot(25, tick)


_field_fails = set()


def _check_fields():
    """MyStyle-Textfelder überall (9.3), in jedem Zustand jedes GUI-Tests: kein sichtbares Feld in Qts Standard-Optik.
    Auf 50 % Grau gerendert bleibt ein MyStyle-Feld grau (fill.tertiary ist durchscheinend), Qts Feld ist deckend
    (weiß bzw. Verlauf); ein Zahlenfeld hat keine Pfeil-Knöpfe. Jedes Feld wird nur einmal gemeldet."""
    for w in QtWidgets.QApplication.allWidgets():
        if not isinstance(w, (QtWidgets.QLineEdit, QtWidgets.QAbstractSpinBox, QtWidgets.QComboBox)) \
                or not w.isVisible() or w.width() < 12 or w.height() < 12:
            continue
        if isinstance(w, QtWidgets.QLineEdit) and isinstance(w.parentWidget(), (QtWidgets.QAbstractSpinBox, QtWidgets.QComboBox)):
            continue  # das Eingabefeld im Zahlen-/Auswahlfeld zeichnet Qt ohne eigenen Rahmen
        img = QtGui.QImage(w.size(), QtGui.QImage.Format_ARGB32)
        img.fill(QtGui.QColor(128, 128, 128))
        w.render(img, QtCore.QPoint(), QtGui.QRegion(), QtWidgets.QWidget.RenderFlag.DrawChildren)
        why = []
        for c in (img.pixelColor(w.width() // 2, 2), img.pixelColor(w.width() // 2, w.height() - 3)):  # Rand: kein Text
            if max(abs(c.red() - 128), abs(c.green() - 128), abs(c.blue() - 128)) > 24:
                why.append("opaque %s" % c.name())
                break
        if isinstance(w, QtWidgets.QAbstractSpinBox):
            opt = QtWidgets.QStyleOptionSpinBox()
            opt.initFrom(w)
            opt.subControls = QtWidgets.QStyle.SubControl.SC_SpinBoxUp | QtWidgets.QStyle.SubControl.SC_SpinBoxDown
            opt.buttonSymbols = w.buttonSymbols()
            up = w.style().subControlRect(QtWidgets.QStyle.ComplexControl.CC_SpinBox, opt, QtWidgets.QStyle.SubControl.SC_SpinBoxUp, w)
            if up.width() > 0 and w.buttonSymbols() != QtWidgets.QAbstractSpinBox.ButtonSymbols.NoButtons:
                why.append("arrow buttons")
            edit = w.lineEdit()
            if w.width() > 30 and edit is not None and edit.width() < 10:  # Text hat keinen Platz (Stylesheet ohne subcontrol-origin)
                why.append("edit field %d px wide" % edit.width())
            if edit is not None and edit.x() + edit.textMargins().left() < 8:  # Text klebt am linken Rand (MyStyle: 10 seitlich)
                why.append("text %d px from the left edge" % (edit.x() + edit.textMargins().left()))
        key = (type(w).__name__, w.objectName(), w.accessibleName(), w.window().windowTitle())
        if why and key not in _field_fails:
            _field_fails.add(key)
            L("FAIL field not MyStyle: %s name=%r label=%r window=%r (%s)" % (key + (", ".join(why),)))


def _sequence(steps, delay, arm_first):
    """Schritte nacheinander; jeder wartet delay und dann, bis MyCAD mit dem vorigen fertig ist. Kein fester Takt
    mehr: auf einer langsamen CI kam ein Schritt sonst dran, bevor der Dialog des vorigen offen war."""
    def next_step():
        _check_fields()
        if not steps:
            L("step done"); App.saveParameter(); os._exit(0)  # "step done": run_all.sh erkennt das saubere Ende
        name, fn = steps.pop(0)
        L("step " + name)
        arm = lambda: QtCore.QTimer.singleShot(delay, lambda: _when_idle(next_step))
        if arm_first:  # run(): schon vorher, damit ein Schritt mit modalem Dialog den nächsten nicht blockiert
            arm()
        try:
            fn()
        except Exception as e:
            L("  exc %s: %s" % (type(e).__name__, e))
        if not arm_first:
            arm()
    QtCore.QTimer.singleShot(5000, lambda: _when_idle(next_step))


def run(steps, delay=1300):
    """Schritte nacheinander ausführen, Fehler protokollieren, am Ende Screenshot + Beenden"""
    start = [] if START_PAGE else [("design", lambda: App.ActiveDocument or Gui.runCommand("Std_New"))]
    _sequence(start + list(steps) + [("shot", lambda: mw.grab().save(os.environ["OUT"] + ".png"))], delay, True)


def shot(name):
    """Zwischen-Screenshot <OUT>.<name>.png und Fensterzustand ins Protokoll"""
    mw.grab().save(os.environ["OUT"] + "." + name + ".png")
    subs = mw.findChildren(QtWidgets.QMdiSubWindow)
    L("  window visible=%s minimized=%s views=%d %s" % (mw.isVisible(), mw.isMinimized(), len(subs),
                                                    [(s.isVisible(), s.isMaximized()) for s in subs]))


def notices():
    """Texte der Hinweise unter dem ViewCube (Werkzeug-Hinweise wie "Extrude: Click a flat face …")"""
    return [w.text() for w in visible(QtWidgets.QLabel) if w.inherits("Gui::NotificationLabel")]


# Desktop (Ryzen, Container, sonst ruhig): so lange braucht slowness() für ihre feste Arbeit
REFERENCE_SECONDS = 0.11  # gemessen 2026-11-17, dreimal allein: 0,110 … 0,112 s
_slowness = []


def slowness():
    """Wie viel langsamer diese Maschine gerade ist als der Desktop, auf dem die Zeitgrenzen gemessen sind (1 … 4).
    Zeitgrenzen damit malnehmen: eine langsame CI oder parallele Tests reißen sie dann nicht mehr, eine quadratische
    Stelle (zehn- bis fünfzigmal langsamer) aber weiter. Feste Arbeit: OCC-Booleans und eine Python-Schleife."""
    if not _slowness:
        import time
        t = time.monotonic()
        b = Part.makeBox(10, 10, 10)
        for i in range(30):
            b = b.cut(Part.makeCylinder(1 + i * 0.05, 10, App.Vector(5, 5, 0)))
        sum(i * i for i in range(300000))
        raw = time.monotonic() - t
        _slowness.append(min(4.0, max(1.0, raw / REFERENCE_SECONDS)) if REFERENCE_SECONDS else 1.0)
        L("slowness: reference work took %.3f s -> factor %.2f" % (raw, _slowness[0]))
    return _slowness[0]


def check(name, ok, detail=""):
    """Prüfung fürs Protokoll; Fehler stehen als FAIL darin"""
    L("%s %s %s" % ("ok  " if ok else "FAIL", name, detail))


# --- 13.0 Alltagstest: Punkte im Modell treffen und Handlungen messen ------------------------------------------------

def screen_of(p):
    """Punkt im Modell (global) -> Pixel im Viewport der 3D-Ansicht"""
    vp = view().viewport(); dpr = vp.devicePixelRatioF()
    x, y = Gui.ActiveDocument.ActiveView.getPointOnViewport(p)
    return QtCore.QPoint(int(x / dpr), int(vp.height() - y / dpr))


def click_at(p, modifier=QtCore.Qt.NoModifier):
    """echter Mausklick auf einen Punkt im Modell, vorher die Maus dorthin bewegen (Vorauswahl wie bei einem Menschen)"""
    vp = view().viewport(); q = screen_of(p)
    for r in (q - QtCore.QPoint(2, 2), q):
        QtWidgets.QApplication.sendEvent(vp, QtGui.QMouseEvent(QtCore.QEvent.MouseMove, QtCore.QPointF(r),
                                                               QtCore.QPointF(vp.mapToGlobal(r)), QtCore.Qt.NoButton,
                                                               QtCore.Qt.NoButton, modifier))
    QtTest.QTest.mouseClick(vp, QtCore.Qt.LeftButton, modifier, q)


def face_point(body, name):
    """ein Punkt mitten auf der Fläche (global), für click_at"""
    f = body.Shape.getElement(name)
    u0, u1, v0, v1 = f.ParameterRange
    return f.valueAt((u0 + u1) / 2, (v0 + v1) / 2)


def face_where(body, pred):
    """Name der ersten Fläche, deren Mitte pred erfüllt"""
    for i, f in enumerate(body.Shape.Faces, 1):
        if pred(f.CenterOfMass):
            return "Face%d" % i
    raise AssertionError("no matching face")


_perf = []


class _Paints(QtCore.QObject):
    count = 0

    def eventFilter(self, obj, event):
        if event.type() == QtCore.QEvent.Paint:
            _Paints.count += 1
        return False


_paints = _Paints()


def timed(name, fn, budget_ms):
    """Schritt, der eine Handlung misst: Zeit von fn bis MyCAD wieder ruhig ist (Rechnen, Zeichnen, Nacharbeit über
    Timer), die längste Blockade am Stück (das gefühlte Ruckeln) und wie oft die 3D-Ansicht dabei neu gezeichnet wird.
    Ergebnis im Protokoll ("perf …") und als Tabelle in $OUT.perf.txt. Budget in ms gilt für den Desktop mit Grafikkarte; unter Xvfb (Software-OpenGL) und Last wird es mit
    slowness() und für Software-Zeichnen ×3 gestreckt. FAIL nur über dem Doppelten: grobe Ausreißer, keine Feinheiten."""
    import time

    def step():
        vp = view().viewport()
        vp.installEventFilter(_paints)
        _Paints.count = 0
        start = time.monotonic()
        try:
            fn()
        except Exception as e:
            L("  exc in %s: %s: %s" % (name, type(e).__name__, e))
        state = {"busy": time.monotonic(), "last": time.monotonic()}
        state["worst"] = state["last"] - start

        def tick():
            now = time.monotonic()
            if now - state["last"] > 0.03:  # Timer kam zu spät: es lief Arbeit
                state["busy"] = now
                state["worst"] = max(state["worst"], now - state["last"] - 0.01)
            state["last"] = now
            if now - state["busy"] < 0.3 and now - start < 20:
                QtCore.QTimer.singleShot(10, tick)
                return
            ms = (state["busy"] - start) * 1000
            factor = slowness() * (3 if os.environ.get("LIBGL_ALWAYS_SOFTWARE") else 1)
            limit = budget_ms * factor
            worst = state["worst"] * 1000
            _perf.append((name, ms, worst, _Paints.count, budget_ms))
            with open(os.environ["OUT"] + ".perf.txt", "w") as out:
                out.write("%-40s %9s %9s %7s %9s\n" % ("Handlung", "ms", "Blockade", "Bilder", "Budget"))
                for n, t, w, f, b in _perf:
                    out.write("%-40s %9.0f %9.0f %7d %9d\n" % (n, t, w, f, b))
            check("perf %s: %.0f ms, longest block %.0f ms, %d paints (budget %d ms, here x%.1f)"
                  % (name, ms, worst, _Paints.count, budget_ms, factor),
                  ms <= 2 * limit)
        QtCore.QTimer.singleShot(10, tick)
    return (name, step)


def activate():
    """Das Testfenster ist auf dem Desktop oft nicht aktiv; dann vergibt Qt keinen Tastaturfokus"""
    QtWidgets.QApplication.setActiveWindow(mw)
    QtWidgets.QApplication.sendEvent(view().scene(), QtCore.QEvent(QtCore.QEvent.WindowActivate))
    view().viewport().setFocus()


def in_order(steps, delay=1200):
    """Wie run(), aber der nächste Schritt wird erst nach dem Ende des vorigen gestellt (Tippen, lange Schritte)"""
    start = [] if START_PAGE else [("design", lambda: App.ActiveDocument or Gui.runCommand("Std_New"))]
    _sequence(start + list(steps) + [("shot", lambda: mw.grab().save(os.environ["OUT"] + ".png"))], delay, False)


# --- Echter Bildschirm (Compositor), nicht Qts eigenes Rendern ------------------------------------------------------
def screen_shot(name, timeout=10.0):
    """Bildschirmfoto vom echten Bildschirm als QImage: nur auf dem Desktop (run.sh lässt dort spectacle auf Anfrage
    fotografieren), unter Xvfb None. Fehler wie die schwarzen Ränder der Slicer-Liste sah nur der Compositor."""
    import time
    if not os.environ.get("MYCAD_SCREEN"):
        return None
    base = os.environ["OUT"] + ".screen-" + name
    open(base + ".request", "w").close()
    start = time.monotonic()
    while not os.path.exists(base + ".png") and time.monotonic() - start < timeout:
        QtWidgets.QApplication.processEvents()
        time.sleep(0.02)
    img = QtGui.QImage(base + ".png")
    return None if img.isNull() else img


def _rows(img):
    img = img.convertToFormat(QtGui.QImage.Format_RGB888)
    return img, bytes(img.constBits())[:img.bytesPerLine() * img.height()], img.bytesPerLine()


def _locate(screen, sbuf, sbpl, part, pbuf, pbpl):
    """Lage von part (deckend, exakt gleiche Pixel) im Bildschirmfoto: Suche über die mittlere Zeile, Prüfung der
    mittleren Hälfte (Ecken und Ränder dürfen durchscheinen)"""
    w, h = part.width(), part.height()
    x0, x1 = w // 4, 3 * w // 4
    probe = pbuf[(h // 2) * pbpl + 3 * x0:(h // 2) * pbpl + 3 * x1]
    at = sbuf.find(probe)
    while at >= 0:
        y, x = at // sbpl - h // 2, (at % sbpl) // 3 - x0
        if (at % sbpl) % 3 == 0 and x >= 0 and y >= 0 and x + w <= screen.width() and y + h <= screen.height() and all(
                sbuf[(y + r) * sbpl + 3 * (x + x0):(y + r) * sbpl + 3 * (x + x1)] == pbuf[r * pbpl + 3 * x0:r * pbpl + 3 * x1]
                for r in range(h // 4, 3 * h // 4)):
            return x, y
        at = sbuf.find(probe, at + 1)
    return None


def screen_position(widget, name="widget"):
    """Lage eines deckenden widget auf dem echten Bildschirm in Bildschirmpixeln: (x, y); None ohne echten Bildschirm
    (Xvfb), False, wenn es dort nicht so erscheint, wie Qt es zeichnet"""
    shot = screen_shot(name)
    if shot is None:
        return None
    part, pbuf, pbpl = _rows(widget.grab().toImage())
    screen, sbuf, sbpl = _rows(shot)
    return _locate(screen, sbuf, sbpl, part, pbuf, pbpl) or False


def screen_region(widget, anchor, anchor_at, name="region"):
    """Ausschnitt eines neuen Bildschirmfotos, wo widget liegt: über seinen Abstand zu anchor, dessen Lage anchor_at
    (screen_position) vorher bestimmt wurde. Für durchscheinendes Glas und Popups, die den Anker verdecken. Unter
    Wayland sind globale Lagen nur relativ zueinander verlässlich."""
    shot = screen_shot(name)
    if shot is None or not anchor_at:
        return None
    dpr = widget.devicePixelRatioF()
    d = widget.mapToGlobal(QtCore.QPoint(0, 0)) - anchor.mapToGlobal(QtCore.QPoint(0, 0))
    return shot.copy(anchor_at[0] + round(d.x() * dpr), anchor_at[1] + round(d.y() * dpr),
                     round(widget.width() * dpr), round(widget.height() * dpr))


def on_screen(widget, name="widget"):
    """So, wie ein deckendes widget wirklich auf dem Bildschirm erscheint (Ausschnitt des Bildschirmfotos); None ohne
    echten Bildschirm, False, wenn es dort nicht so erscheint, wie Qt es zeichnet"""
    at = screen_position(widget, name)
    if not at:
        return at
    return screen_region(widget, widget, at, name + "-again")


def looks_like(real, widget, tolerance=12):
    """Anteil der Pixel (mittlere Hälfte), in denen das Bildschirmbild Qts eigenem Bild von widget gleicht, bis auf
    tolerance je Farbkanal (Glas lässt ein wenig Hintergrund durch)"""
    own = widget.grab().toImage()
    w, h = min(own.width(), real.width()), min(own.height(), real.height())
    same = total = 0
    for y in range(h // 4, 3 * h // 4, 2):
        for x in range(w // 4, 3 * w // 4, 2):
            a, b = own.pixelColor(x, y), real.pixelColor(x, y)
            same += max(abs(a.red() - b.red()), abs(a.green() - b.green()), abs(a.blue() - b.blue())) <= tolerance
            total += 1
    return same / total if total else 0.0


def _array(img):
    import numpy as np
    img = img.convertToFormat(QtGui.QImage.Format_RGB888)
    rows = np.frombuffer(bytes(img.constBits())[:img.bytesPerLine() * img.height()], np.uint8)
    return rows.reshape(img.height(), img.bytesPerLine())[:, :img.width() * 3].reshape(img.height(), img.width(), 3)


def screen_baseline(name):
    """Zwei Bildschirmfotos kurz nacheinander, bevor ein Fenster aufgeht: was sich zwischen ihnen ändert (Uhr, andere
    Programme), zählt später nicht. None ohne echten Bildschirm (Xvfb)."""
    import time
    first = screen_shot(name + "-a")
    if first is None:
        return None
    time.sleep(0.3)
    second = screen_shot(name + "-b")
    return (_array(first), _array(second)) if second is not None else None


def new_black(baseline, name):
    """Neu entstandene reinschwarze Pixel über vorher hellem Inhalt, wo sich der Bildschirm seit screen_baseline geändert hat: schwarze
    Ecken, Schatten oder Ränder rahmenloser Fenster (sieht nur der Compositor). (Anzahl, (x0, y0, x1, y1))"""
    import numpy as np
    a1, a2 = baseline
    shot = screen_shot(name + "-after")
    if shot is None:
        return 0, None
    b = _array(shot)
    if b.shape != a2.shape:
        return 0, None
    moving = np.any(a1 != a2, axis=2)
    changed = np.any(b != a2, axis=2) & ~moving
    # über hellem Inhalt: abgedunkelte Schrift (Scrim hinter einer Rückfrage) wird auch schwarz, ist aber gewollt
    black = (b.max(axis=2) <= 3) & (a2.max(axis=2) > 60)
    ys, xs = np.nonzero(changed & black)
    if len(xs) < 4:  # einzelne Pixel sind Rauschen
        return 0, None
    return len(xs), (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
