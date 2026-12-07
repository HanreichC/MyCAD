# SPDX-License-Identifier: LGPL-2.1-or-later
"""C13 Handy als Kamera und AR-Fenster: eine kleine Seite im eigenen Netz, erreichbar über einen QR-Code mit
Einmal-Schlüssel im Pfad. Das Handy schickt Fotos (landen in Foto zu Skizze) und holt das Modell 1:1 als glb
(Android, Scene Viewer) oder usdz (iPhone, AR Quick Look). Nur Standardbibliothek: QR-Code, glb und usdz von Hand.

ponytail: einfaches HTTP im eigenen Netz; der Schlüssel schützt vor fremdem Zugriff, nicht vor Mitlesen im WLAN.
Der Server läuft nur, solange das Fenster „Handy verbinden“ offen ist."""
import hmac
import html
import http.server
import json
import os
import secrets
import shutil
import socket
import struct
import tempfile
import threading
import zipfile

import FreeCAD as App

PORT = 48080  # fest, damit man ihn in einer Firewall freigeben kann; belegt: irgendeiner
MAX_PHOTO = 40 * 1024 * 1024

# --- QR-Code: Modell 2, Byte-Modus, Fehlerkorrektur L, Version 1–5 (ein Block, keine Versionsinfo) -------------

_EC = {1: (26, 7), 2: (44, 10), 3: (70, 15), 4: (100, 20), 5: (134, 26)}  # Version: (Codewörter, davon Korrektur)
_EXP, _LOG = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i], _LOG[_x] = _x, _i
    _x = (_x << 1) ^ (0x11D if _x & 0x80 else 0)
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _rs(data, n):
    """Reed-Solomon-Rest (n Korrektur-Codewörter) über GF(256)"""
    gen = [1]
    for i in range(n):  # · (x + α^i)
        gen = [p ^ (_EXP[_LOG[q] + i] if q else 0) for p, q in zip(gen + [0], [0] + gen)]
    rem = list(data) + [0] * n
    for i in range(len(data)):
        c = rem[i]
        if c:
            for j in range(1, n + 1):
                if gen[j]:
                    rem[i + j] ^= _EXP[_LOG[gen[j]] + _LOG[c]]
    return rem[len(data):]


_MASKS = (lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0,
          lambda x, y: (x + y) % 3 == 0, lambda x, y: (x // 3 + y // 2) % 2 == 0,
          lambda x, y: x * y % 2 + x * y % 3 == 0, lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
          lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0)


def _penalty(m):
    n = len(m)
    lines = m + [list(c) for c in zip(*m)]
    score = 0
    for line in lines:  # Läufe ab 5 gleichen
        run = 1
        for a, b in zip(line, line[1:] + [None]):
            if a == b:
                run += 1
            else:
                score += 3 + run - 5 if run >= 5 else 0
                run = 1
    for y in range(n - 1):  # 2×2-Blöcke
        for x in range(n - 1):
            score += 3 if m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1] else 0
    finder = ([1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0], [0, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1])
    for line in lines:  # sieht aus wie ein Suchmuster
        bits = [int(v) for v in line]
        score += 40 * sum(bits[i:i + 11] in finder for i in range(n - 10))
    dark = sum(map(sum, m))
    return score + 10 * ((abs(dark * 20 - n * n * 10) + n * n - 1) // (n * n) - 1)


def qr(text, mask=None):
    """QR-Code als Matrix [Zeile][Spalte] (True = dunkel), ohne Ruhezone; mask nur für Tests"""
    data = text.encode("utf-8")
    for v, (total, ec) in sorted(_EC.items()):
        if len(data) <= total - ec - 2:
            break
    else:
        raise ValueError("Text too long for a QR code")
    cap = total - ec
    bits = "0100" + format(len(data), "08b") + "".join(format(b, "08b") for b in data)
    bits += "0" * min(4, cap * 8 - len(bits))
    bits += "0" * (-len(bits) % 8)
    words = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    words += ([0xEC, 0x11] * cap)[:cap - len(words)]
    words += _rs(words, ec)
    size = 17 + 4 * v
    m = [[False] * size for _ in range(size)]
    fn = [[False] * size for _ in range(size)]

    def put(x, y, dark):
        m[y][x], fn[y][x] = dark, True

    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):  # Suchmuster mit hellem Rand
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                if 0 <= cx + dx < size and 0 <= cy + dy < size:
                    put(cx + dx, cy + dy, max(abs(dx), abs(dy)) not in (2, 4))
    for i in range(size):  # Taktlinien
        if not fn[6][i]:
            put(i, 6, i % 2 == 0)
        if not fn[i][6]:
            put(6, i, i % 2 == 0)
    if v > 1:  # ein Ausrichtungsmuster unten rechts
        c = size - 7
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                put(c + dx, c + dy, max(abs(dx), abs(dy)) != 1)
    for i in range(9):  # Platz für die Formatinfo
        fn[8][i] = fn[i][8] = True
    for i in range(8):
        fn[8][size - 1 - i] = fn[size - 1 - i][8] = True
    i, right = 0, size - 1  # Daten im Zickzack von unten rechts
    while right >= 1:
        if right == 6:
            right = 5
        for vert in range(size):
            for j in (0, 1):
                x = right - j
                y = size - 1 - vert if (right + 1) & 2 == 0 else vert
                if not fn[y][x] and i < len(words) * 8:
                    m[y][x] = (words[i >> 3] >> (7 - (i & 7))) & 1 == 1
                    i += 1
        right -= 2

    def masked(k):
        out = [[m[y][x] != (not fn[y][x] and _MASKS[k](x, y)) for x in range(size)] for y in range(size)]
        d = 8 | k  # Fehlerkorrektur L = 01
        r = d
        for _ in range(10):
            r = (r << 1) ^ ((r >> 9) * 0x537)
        f = ((d << 10) | r) ^ 0x5412
        bit = lambda b: (f >> b) & 1 == 1  # noqa: E731
        for b in range(6):
            out[b][8] = bit(b)
        out[7][8], out[8][8], out[8][7] = bit(6), bit(7), bit(8)
        for b in range(9, 15):
            out[8][14 - b] = bit(b)
        for b in range(8):
            out[8][size - 1 - b] = bit(b)
        for b in range(8, 15):
            out[size - 15 + b][8] = bit(b)
        out[size - 8][8] = True
        return out

    if mask is not None:
        return masked(mask)
    return min((masked(k) for k in range(8)), key=_penalty)


def qr_rows(text):
    return ["".join("1" if c else "0" for c in row) for row in qr(text)]


# --- Modell fürs Handy: Meter, y nach oben, unten mittig auf 0 ----------------------------------------------

def meshes(doc):
    """[(Name, Punkte, Dreiecke, sRGB)] der sichtbaren Körper wie in der Ansicht (auch Normteile)"""
    import DesignPublish
    import DesignSheet
    shapes = [(b, DesignSheet.world_shape(b)) for bs in DesignPublish.groups(doc).values() for b in bs]
    if not shapes:
        return []
    bb = App.BoundBox()
    for _, s in shapes:
        bb.add(s.BoundBox)
    tolerance = max(0.02, bb.DiagonalLength / 2000)
    nets = [(b, *s.tessellate(tolerance)) for b, s in shapes]
    nets = [n for n in nets if n[2]]
    every = [p for _, pts, _ in nets for p in pts]  # nicht BoundBox: die umfasst bei Kurven die Pole, das Teil schwebte
    if not every:
        return []
    cx = (min(p.x for p in every) + max(p.x for p in every)) / 2
    cy = (min(p.y for p in every) + max(p.y for p in every)) / 2
    z0 = min(p.z for p in every)
    return [(b.Label, [((p.x - cx) / 1000, (p.z - z0) / 1000, -(p.y - cy) / 1000) for p in pts],
             [tuple(t) for t in tris], DesignPublish._color(b)) for b, pts, tris in nets]


def _linear(rgb):
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]


def write_glb(ms, path):
    """glTF 2.0 binär: je Körper ein Netz mit eigener Farbe"""
    blob, views, accessors, materials, nodes = bytearray(), [], [], [], []
    for name, pts, tris, rgb in ms:
        for data, target in ((struct.pack("<%df" % (3 * len(pts)), *[c for p in pts for c in p]), 34962),
                             (struct.pack("<%dI" % (3 * len(tris)), *[k for t in tris for k in t]), 34963)):
            views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), "target": target})
            blob += data
        accessors.append({"bufferView": len(views) - 2, "componentType": 5126, "count": len(pts), "type": "VEC3",
                          "min": [min(p[k] for p in pts) for k in range(3)],
                          "max": [max(p[k] for p in pts) for k in range(3)]})
        accessors.append({"bufferView": len(views) - 1, "componentType": 5125, "count": 3 * len(tris),
                          "type": "SCALAR"})
        materials.append({"name": name, "pbrMetallicRoughness": {
            "baseColorFactor": _linear(rgb) + [1.0], "metallicFactor": 0.0, "roughnessFactor": 0.6}})
        nodes.append({"name": name, "mesh": len(nodes)})
    gltf = {"asset": {"version": "2.0", "generator": "MyCAD"}, "scene": 0,
            "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes,
            "meshes": [{"name": n["name"], "primitives": [{"attributes": {"POSITION": 2 * i}, "indices": 2 * i + 1,
                                                           "material": i}]} for i, n in enumerate(nodes)],
            "materials": materials, "accessors": accessors, "bufferViews": views,
            "buffers": [{"byteLength": len(blob)}]}
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(blob)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + blob)


def write_usdz(ms, path):
    """USDZ = unkomprimiertes ZIP mit einer usda, Daten auf 64 Byte ausgerichtet; Farbe als UsdPreviewSurface"""
    g = lambda v: "%.6g" % v  # noqa: E731
    out = ['#usda 1.0', '(', '    defaultPrim = "Model"', '    metersPerUnit = 1', '    upAxis = "Y"', ')', '',
           'def Xform "Model" (', '    kind = "component"', ')', '{']
    for i, (name, pts, tris, rgb) in enumerate(ms):
        out += ['    def Material "Color%d"' % i, '    {',
                '        token outputs:surface.connect = </Model/Color%d/Surface.outputs:surface>' % i,
                '        def Shader "Surface"', '        {', '            uniform token info:id = "UsdPreviewSurface"',
                '            color3f inputs:diffuseColor = (%s)' % ", ".join(g(c) for c in _linear(rgb)),
                '            float inputs:metallic = 0', '            float inputs:roughness = 0.6',
                '            token outputs:surface', '        }', '    }',
                '    def Mesh "Body%d" (' % i, '        prepend apiSchemas = ["MaterialBindingAPI"]',
                '        customData = {', '            string label = %s' % json.dumps(name), '        }', '    )',
                '    {', '        int[] faceVertexCounts = [%s]' % ", ".join(["3"] * len(tris)),
                '        int[] faceVertexIndices = [%s]' % ", ".join(str(k) for t in tris for k in t),
                '        point3f[] points = [%s]' % ", ".join("(%s, %s, %s)" % tuple(map(g, p)) for p in pts),
                '        rel material:binding = </Model/Color%d>' % i,
                '        uniform token subdivisionScheme = "none"', '    }']
    out.append('}')
    name = "model.usda"
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    pad = -(30 + len(name) + 4) % 64  # erster Eintrag ab 0: Kopf 30 + Name + Zusatzfeld-Kopf 4
    info.extra = struct.pack("<HH", 0x1986, pad) + b"\0" * pad
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
        z.writestr(info, "\n".join(out) + "\n")


# --- Seite und Server --------------------------------------------------------------------------------------

_TEXT = {
    False: dict(lang="en", photo="Take Photo", ar="Place on the Table", sending="Sending …",
                sent="Sent. Trace it on the computer.", failed="Could not send. Is the computer still connected?",
                no_ar="Placing on the table needs an iPhone or an Android phone with Google Play Services for AR.",
                hint="Photos go straight into Photo to Sketch. On the table the design stands at 1:1."),
    True: dict(lang="de", photo="Foto aufnehmen", ar="Auf den Tisch stellen", sending="Wird gesendet …",
               sent="Gesendet. Am Computer nachzeichnen.", failed="Senden ging nicht. Ist der Computer noch verbunden?",
               no_ar="Auf den Tisch stellen geht mit einem iPhone oder einem Android-Handy mit Google Play-Dienste für AR.",
               hint="Fotos landen direkt in Foto zu Skizze. Auf dem Tisch steht das Design 1:1."),
}
_CUBE = ("data:image/svg+xml," + "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' "
         "stroke='white' stroke-width='2' stroke-linejoin='round'%3E%3Cpath d='M12 2l9 5v10l-9 5-9-5V7z"
         "M3 7l9 5 9-5M12 12v10'/%3E%3C/svg%3E")


def page(title, de):
    """die Seite fürs Handy: zwei Knöpfe, Farben aus MyStyle (Theme.cpp), hell und dunkel wie das Handy"""
    t = _TEXT[bool(de)]
    js = json.dumps({k: t[k] for k in ("sending", "sent", "failed", "no_ar")} | {"title": title})
    return """<!DOCTYPE html>
<html lang="%(lang)s"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s – MyCAD</title>
<style>
:root { --bg: #F4F5F7; --label: #1D1D1F; --label2: #5E5E63; --accent: #0088FF; --on: #FFFFFF; }
@media (prefers-color-scheme: dark) { :root { --bg: #2A2A2E; --label: #F5F5F7; --label2: #A1A1A6; --accent: #0091FF; } }
body { margin: 0; padding: 24px; background: var(--bg); color: var(--label);
       font: 17px/1.4 Inter, system-ui, -apple-system, sans-serif; }
h1 { font-size: 22px; font-weight: 600; margin: 8px 0 24px; overflow-wrap: anywhere; }
.button { display: flex; align-items: center; justify-content: center; gap: 10px; min-height: 52px;
          margin: 0 0 12px; border-radius: 14px; background: var(--accent); color: var(--on);
          font-weight: 600; text-decoration: none; cursor: pointer; }
.button img { width: 22px; height: 22px; }
.button[aria-disabled="true"] { opacity: 0.4; pointer-events: none; }
input { position: absolute; width: 1px; height: 1px; opacity: 0; }
input:focus-visible + label, a:focus-visible { outline: 3px solid var(--label); outline-offset: 2px; }
p { color: var(--label2); }
</style></head><body>
<h1>%(title)s</h1>
<input type="file" id="photo" accept="image/*" capture="environment">
<label class="button" for="photo">%(photo)s</label>
<a class="button" id="ar" href="#"><img src="%(cube)s" alt="">%(ar)s</a>
<p id="status" role="status" aria-live="polite"></p>
<p>%(hint)s</p>
<script>
const T = %(js)s;
const status = document.getElementById("status"), input = document.getElementById("photo");
input.onchange = async () => {
  const f = input.files[0];
  if (!f) return;
  status.textContent = T.sending;
  try {
    const r = await fetch("photo", {method: "POST", body: f, headers: {"Content-Type": f.type || "application/octet-stream"}});
    status.textContent = r.ok ? T.sent : await r.text();
  } catch (e) { status.textContent = T.failed; }
  input.value = "";
};
const ar = document.getElementById("ar"), probe = document.createElement("a");
if (probe.relList && probe.relList.supports && probe.relList.supports("ar")) {
  ar.rel = "ar"; ar.href = "model.usdz#allowsContentScaling=0";
} else if (/Android/i.test(navigator.userAgent)) {
  const glb = new URL("model.glb", location.href).href;
  ar.href = "intent://arvr.google.com/scene-viewer/1.0?file=" + encodeURIComponent(glb) +
    "&mode=ar_preferred&resizable=false&title=" + encodeURIComponent(T.title) +
    "#Intent;scheme=https;package=com.google.ar.core;action=android.intent.action.VIEW;S.browser_fallback_url=" +
    encodeURIComponent(location.href) + ";end;";
} else {
  ar.setAttribute("aria-disabled", "true"); ar.removeAttribute("href"); status.textContent = T.no_ar;
}
</script></body></html>
""" % dict(t, title=html.escape(title), cube=_CUBE, js=js.replace("</", "<\\/"))


class _Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _name(self):
        """Dateiname hinter dem Schlüssel, sonst None"""
        parts = self.path.split("?")[0].split("/")
        if len(parts) < 3 or not hmac.compare_digest(parts[1].encode(), self.server.state["key"].encode()):
            return None
        return "/".join(parts[2:])

    def _send(self, code, body, kind="text/plain; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        s, name = self.server.state, self._name()
        if name == "":
            with s["lock"]:
                s["visits"] += 1
            return self._send(200, s["page"].encode(), "text/html; charset=utf-8")
        if name in ("model.glb", "model.usdz"):
            ready = threading.Event()
            with s["lock"]:
                s["wanted"].append((name, ready))
            path = os.path.join(s["folder"], name)
            if not ready.wait(20) or not os.path.exists(path):  # die Oberfläche baut es beim nächsten poll()
                return self._send(503, b"MyCAD is busy, try again")
            with open(path, "rb") as f:
                body = f.read()
            return self._send(200, body, "model/gltf-binary" if name.endswith("glb") else "model/vnd.usdz+zip")
        self._send(404, b"Not found")

    def do_POST(self):
        s = self.server.state
        if self._name() != "photo":
            return self._send(404, b"Not found")
        n = int(self.headers.get("Content-Length") or 0)
        if not 0 < n <= MAX_PHOTO:
            return self._send(413, s["text"]["failed"].encode())
        body = self.rfile.read(n)
        kind = {b"\xff\xd8\xff": "jpg", b"\x89PNG": "png", b"RIFF": "webp"}
        ext = next((e for magic, e in kind.items() if body.startswith(magic)), None)
        if not ext:
            return self._send(415, b"Please send a JPEG or PNG photo")
        with s["lock"]:
            path = os.path.join(s["folder"], "photo_%d.%s" % (len(s["received"]) + 1, ext))
            with open(path, "wb") as f:
                f.write(body)
            s["received"].append(path)
            s["photos"].append(path)
        self._send(200, b"OK")


_server = None


def local_ip():
    """Adresse im eigenen Netz (die Schnittstelle der Standardroute; es wird nichts gesendet)"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def start(doc, de=False):
    """startet den Server (ein laufender wird ersetzt) und gibt die Adresse fürs Handy zurück"""
    global _server
    stop()
    ip = local_ip()
    if ip.startswith("127."):
        raise ValueError("The computer is in no network. Connect it to the Wi-Fi the phone uses")
    state = dict(key=secrets.token_urlsafe(9), folder=tempfile.mkdtemp(prefix="mycad-phone-"), doc=doc,
                 lock=threading.Lock(), visits=0, photos=[], received=[], wanted=[], text=_TEXT[bool(de)],
                 page=page(doc.Label, de))
    try:
        srv = http.server.ThreadingHTTPServer(("0.0.0.0", PORT), _Handler)
    except OSError:
        srv = http.server.ThreadingHTTPServer(("0.0.0.0", 0), _Handler)
    srv.state = state
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    _server = srv
    return "http://%s:%d/%s/" % (ip, srv.server_address[1], state["key"])


def poll():
    """aus der Oberfläche (Hauptfaden) aufrufen: baut gewünschte Modelle, gibt Besuche und neue Fotos zurück"""
    if not _server:
        return {"visits": 0, "photos": []}
    s = _server.state
    with s["lock"]:
        wanted, s["wanted"] = s["wanted"], []
        photos, s["photos"] = s["photos"], []
        visits = s["visits"]
    for name, ready in wanted:
        path = os.path.join(s["folder"], name)
        try:
            (write_glb if name.endswith("glb") else write_usdz)(meshes(s["doc"]), path)
        except Exception:  # Design geschlossen o. Ä.: das Handy bekommt „beschäftigt“, kein altes Modell
            if os.path.exists(path):
                os.remove(path)
        ready.set()
    return {"visits": visits, "photos": photos}


def stop():
    global _server
    if _server:
        _server.shutdown()
        _server.server_close()
        shutil.rmtree(_server.state["folder"], ignore_errors=True)
        _server = None
