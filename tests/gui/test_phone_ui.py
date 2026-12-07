# SPDX-License-Identifier: LGPL-2.1-or-later
"""C13 Handy verbinden über die Oberfläche: DATEI › Handy verbinden zeigt den QR-Code mit der Adresse darunter; ein
„Handy“ (urllib) öffnet die Seite, holt das Modell als glb, schickt ein Foto, das wie bei Foto zu Skizze nach der
Breite fragt und zur Skizze wird. Trennen schließt das Fenster, danach antwortet die Seite nicht mehr"""
import threading
import urllib.request

import DesignPhone
from harness import *

S = {}
W = ("wait", lambda: None)


def dialog():
    d = [w for w in visible(QtWidgets.QDialog) if w.objectName() == "ConnectPhone"]
    return d[0] if d else None


def label(name):
    d = dialog()
    return d.findChild(QtWidgets.QLabel, name) if d else None


def in_file_menu():
    b = button("Design_Import")
    check("Connect Phone sits next to Import in FILE", "Design_ConnectPhone" in str(b.property("command")), str(b.property("command")))


def shown():
    check("the window opens", dialog() is not None)
    if not dialog():
        return
    S["url"] = label("phoneUrl").text()
    check("with the address under the code", S["url"].startswith("http://") and S["url"].endswith("/"), S["url"])
    img = [w for w in dialog().findChildren(QtWidgets.QLabel) if w.pixmap() and not w.pixmap().isNull()][0].pixmap().toImage()
    want = DesignPhone.qr(S["url"])
    n = len(want)
    got = [[QtGui.QColor(img.pixel((x + 4) * 7 + 3, (y + 4) * 7 + 3)).lightness() < 128 for x in range(n)] for y in range(n)]
    check("the QR code shows the address, with a light quiet zone", got == want and img.width() == (n + 8) * 7
          and QtGui.QColor(img.pixel(3, 3)).lightness() > 200, "%d modules, %d px" % (n, img.width()))
    check("waiting for the phone", "Waiting" in label("phoneStatus").text(), label("phoneStatus").text())


def visit():
    with urllib.request.urlopen(S["url"], timeout=10) as r:
        S["page"] = r.read().decode()
    check("the phone gets the page with both buttons", "Take Photo" in S["page"] and "Place on the Table" in S["page"])
    S["glb"] = {}  # das Modell baut die Oberfläche im Takt; also im Hintergrund holen
    threading.Thread(target=lambda: S["glb"].update(r=urllib.request.urlopen(S["url"] + "model.glb", timeout=20).read()),
                     daemon=True).start()


def connected():
    check("the window says the phone is connected", "connected" in label("phoneStatus").text(), label("phoneStatus").text())
    glb = S["glb"].get("r", b"")
    check("the phone gets the model as glb", glb[:4] == b"glTF", repr(glb[:16]))


def send_photo():
    img = QtGui.QImage(1200, 900, QtGui.QImage.Format_RGB32)  # wie test_photo_sketch: Platte mit Loch auf Papier
    img.fill(QtGui.QColor(225, 222, 215))
    p = QtGui.QPainter(img)
    p.setPen(QtCore.Qt.NoPen)
    p.setBrush(QtGui.QColor(60, 62, 70))
    p.drawRect(300, 250, 600, 400)
    p.end()
    buf = QtCore.QBuffer()
    buf.open(QtCore.QIODevice.WriteOnly)
    img.save(buf, "PNG")
    body = bytes(buf.data())
    S["sketches"] = len([o for o in doc().Objects if o.TypeId == "Sketcher::SketchObject"])
    S["sent"] = {}
    req = urllib.request.Request(S["url"] + "photo", data=body, headers={"Content-Type": "image/png"})
    threading.Thread(target=lambda: S["sent"].update(r=urllib.request.urlopen(req, timeout=10).status),
                     daemon=True).start()


def width():
    d = visible(QtWidgets.QInputDialog)
    check("Photo to Sketch asks for the width", bool(d))
    if d:
        d[0].setDoubleValue(60.0)
        d[0].accept()


def traced():
    check("the phone heard OK", S["sent"].get("r") == 200, str(S["sent"]))
    sketches = [o for o in doc().Objects if o.TypeId == "Sketcher::SketchObject"]
    check("the photo became a sketch", len(sketches) == S["sketches"] + 1, str(len(sketches)))
    if len(sketches) > S["sketches"]:
        bb = sketches[-1].Shape.BoundBox
        check("to scale, 60 × 40 mm", abs(bb.XLength - 60) < 1e-6 and abs(bb.YLength - 40) < 0.3, str(bb))
    check("and the window says so", "traced" in label("phoneStatus").text(), label("phoneStatus").text())


def disconnect():
    shot("phone")
    dialog().grab().save(os.environ["OUT"] + ".dialog.png")  # das Fenster selbst (eigenes Fenster, nicht in shot)
    b = [b for b in dialog().findChildren(QtWidgets.QPushButton) if b.text() == "Disconnect"]
    check("Disconnect is a button", bool(b))
    b[0].click()


def gone():
    check("the window is closed", dialog() is None)
    try:
        urllib.request.urlopen(S["url"], timeout=3)
        check("the page is gone", False)
    except OSError:
        check("the page is gone", True)


run([("activate", activate), ("setup", lambda: make_body(rect(0, 0, 40, 30), 0, 10, "Box")), W,
     ("menu", in_file_menu),
     ("connect", lambda: Gui.runCommand("Design_ConnectPhone")), W,
     ("shown", shown),
     ("visit", visit), W, W,
     ("connected", connected),
     ("photo", send_photo), W, W,
     ("width", width), W, W,
     ("traced", traced),
     ("disconnect", disconnect), W,
     ("gone", gone),
     ("errors", lambda: check("no errors", not errors(), str(errors()))),
     ])
