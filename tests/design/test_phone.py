# SPDX-License-Identifier: LGPL-2.1-or-later
"""C13 Handy als Kamera und AR-Fenster: QR-Code (mit eigenem kleinen Leser geprüft: Formatinfo, Reed-Solomon über
Syndrome, Text zurück), Server nur mit Schlüssel, Foto kommt an, Modell als glb und usdz in Metern, y oben, 1:1.
Den Dialog prüft tests/gui/test_phone_ui.py"""
import json
import os
import re
import struct
import tempfile
import threading
import urllib.error
import urllib.request
import zipfile

import DesignPhone as P
from design import *

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 64


def read_qr(m):
    """kleiner QR-Leser, unabhängig vom Schreiber: (Text, Maske); wirft bei kaputtem Code"""
    n = len(m)
    v = (n - 17) // 4
    a = [m[i][8] for i in (0, 1, 2, 3, 4, 5, 7, 8)] + [m[8][7]] + [m[8][i] for i in (5, 4, 3, 2, 1, 0)]
    b = [m[8][n - 1 - i] for i in range(8)] + [m[n - 7 + i][8] for i in range(7)]
    bits = [sum(int(f[i]) << i for i in range(15)) ^ 0x5412 for f in (a, b)]
    assert bits[0] == bits[1], "the two copies of the format info differ"
    assert m[n - 8][8], "dark module missing"
    g = 0x537  # gültig, wenn durch das BCH-Generatorpolynom teilbar
    r = bits[0]
    for s in range(14, 9, -1):
        if r >> s & 1:
            r ^= g << (s - 10)
    assert r == 0, "format info is no BCH codeword"
    ecc, mask = bits[0] >> 13, bits[0] >> 10 & 7
    assert ecc == 1, "not error correction level L"
    func = [[False] * n for _ in range(n)]  # Funktionsfelder: Suchmuster+Rand, Takt, Ausrichtung, Format
    for y in range(n):
        for x in range(n):
            func[y][x] = ((x < 9 and y < 9) or (x >= n - 8 and y < 9) or (x < 9 and y >= n - 8) or x == 6 or y == 6
                          or (v > 1 and abs(x - (n - 7)) <= 2 and abs(y - (n - 7)) <= 2))
    order = []  # Spaltenpaare von rechts, abwechselnd hoch und runter, Spalte 6 übersprungen
    cols = [c for c in range(n - 1, 0, -2)]
    cols = [c if c > 6 else c - 1 for c in cols]
    for k, c in enumerate(cols):
        rows = range(n - 1, -1, -1) if k % 2 == 0 else range(n)
        order += [(c - d, y) for y in rows for d in (0, 1) if not func[y][c - d]]
    cond = [lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0,
            lambda x, y: (x + y) % 3 == 0, lambda x, y: (x // 3 + y // 2) % 2 == 0,
            lambda x, y: (x * y) % 2 + (x * y) % 3 == 0, lambda x, y: ((x * y) % 2 + (x * y) % 3) % 2 == 0,
            lambda x, y: ((x + y) % 2 + (x * y) % 3) % 2 == 0][mask]
    stream = [int(m[y][x] != cond(x, y)) for x, y in order]
    total, ec = {1: (26, 7), 2: (44, 10), 3: (70, 15), 4: (100, 20), 5: (134, 26)}[v]
    words = [int("".join(map(str, stream[i * 8:i * 8 + 8])), 2) for i in range(total)]

    def mul(p, q):  # GF(256), Polynom 0x11D, Bit für Bit
        r = 0
        while q:
            if q & 1:
                r ^= p
            p = (p << 1) ^ (0x11D if p & 0x80 else 0)
            q >>= 1
        return r

    alpha = 1
    for i in range(ec):  # Syndrome: das Codewort-Polynom verschwindet an α^0 … α^(ec-1)
        s = 0
        for w in words:
            s = mul(s, alpha) ^ w
        assert s == 0, "Reed-Solomon syndrome %d is %d" % (i, s)
        alpha = mul(alpha, 2)
    data = "".join(format(w, "08b") for w in words[:total - ec])
    assert data[:4] == "0100", "not byte mode"
    length = int(data[4:12], 2)
    return bytes(int(data[12 + 8 * i:20 + 8 * i], 2) for i in range(length)).decode("utf-8"), mask


def get(url, body=None, headers=None):
    """(Status, Inhalt); body → POST"""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=headers or {}), timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def fetch_model(url):
    """Modell holen, während der Hauptfaden poll() aufruft (wie die Oberfläche mit ihrem Takt)"""
    out = {}
    t = threading.Thread(target=lambda: out.update(r=get(url)))
    t.start()
    while t.is_alive():
        P.poll()
        t.join(0.05)
    return out["r"]


class Phone(DesignTest):
    def tearDown(self):
        P.stop()
        super().tearDown()

    def test_qr_reads_back(self):
        texts = ["a", "http://192.168.178.23:48080/Ab3_xYz-90pQ/", "Grüße ÄÖÜ €"] + ["x" * n for n in
                                                                                   (17, 18, 32, 33, 53, 54, 78, 79, 106)]
        for t in texts:
            m = P.qr(t)
            v = (len(m) - 17) // 4
            room = {1: 17, 2: 32, 3: 53, 4: 78, 5: 106}
            self.assertEqual(v, min(k for k, c in room.items() if c >= len(t.encode())), t)  # kleinste Version
            self.assertEqual(read_qr(m)[0], t)
            for k in range(8):  # jede Maske gibt einen gültigen Code
                self.assertEqual(read_qr(P.qr(t, mask=k)), (t, k))
        with self.assertRaises(ValueError):
            P.qr("x" * 107)

    def test_phone_page_photo_and_model(self):
        _, b = box(self.doc, 40, 30, 10)
        b.Label = "Bracket"
        self.doc.Label = "Shelf"
        url = P.start(self.doc, de=False)
        self.assertRegex(url, r"^http://\d+\.\d+\.\d+\.\d+:\d+/[A-Za-z0-9_-]{12}/$")
        self.assertEqual(read_qr(P.qr(url))[0], url)
        status, page = get(url)
        self.assertEqual(status, 200)
        self.assertIn(b"Take Photo", page)
        self.assertIn(b"<title>Shelf", page)
        self.assertEqual(P.poll()["visits"], 1)
        base = url.rsplit("/", 2)[0]
        for wrong in (base + "/", base + "/wrongkey1234/", base + "/" + url.split("/")[3][:-1] + "/"):
            self.assertEqual(get(wrong)[0], 404, wrong)  # ohne den Schlüssel nichts
        self.assertEqual(get(base + "/x/photo", PNG)[0], 404)

        self.assertEqual(get(url + "photo", PNG, {"Content-Type": "image/png"})[0], 200)
        self.assertEqual(get(url + "photo", b"<html>")[0], 415)  # nur Bilder
        photos = P.poll()["photos"]
        self.assertEqual(len(photos), 1)
        with open(photos[0], "rb") as f:
            self.assertEqual(f.read(), PNG)
        self.assertEqual(P.poll()["photos"], [])  # jedes Foto nur einmal

        status, glb = fetch_model(url + "model.glb")
        self.assertEqual(status, 200)
        magic, version, length = struct.unpack("<III", glb[:12])
        self.assertEqual((magic, version, length), (0x46546C67, 2, len(glb)))
        n = struct.unpack("<I", glb[12:16])[0]
        gltf = json.loads(glb[20:20 + n])
        acc = gltf["accessors"][0]
        size = [hi - lo for lo, hi in zip(acc["min"], acc["max"])]
        for got, want in zip(size, (0.04, 0.01, 0.03)):  # Meter, y oben: 40 breit, 10 hoch, 30 tief
            self.assertAlmostEqual(got, want, places=6)
        self.assertAlmostEqual(acc["min"][1], 0, places=9)  # steht auf dem Tisch
        self.assertAlmostEqual(acc["min"][0] + acc["max"][0], 0, places=9)  # mittig
        self.assertEqual(gltf["nodes"][0]["name"], "Bracket")

        status, usdz = fetch_model(url + "model.usdz")
        self.assertEqual(status, 200)
        path = os.path.join(tempfile.mkdtemp(), "m.usdz")
        with open(path, "wb") as f:
            f.write(usdz)
        with zipfile.ZipFile(path) as z:
            info = z.infolist()[0]
            self.assertEqual((info.filename, info.compress_type), ("model.usda", zipfile.ZIP_STORED))
            text = z.read(info).decode()
        name_len, extra_len = struct.unpack("<HH", usdz[info.header_offset + 26:info.header_offset + 30])
        self.assertEqual((info.header_offset + 30 + name_len + extra_len) % 64, 0)  # USDZ: Daten ausgerichtet
        self.assertIn("metersPerUnit = 1", text)
        self.assertIn('upAxis = "Y"', text)
        points = re.findall(r"\(([-0-9.e]+), ([-0-9.e]+), ([-0-9.e]+)\)", text.split("point3f[] points")[1])
        self.assertAlmostEqual(max(float(p[1]) for p in points), 0.01, places=6)  # 10 mm hoch, in Metern

        folder = P._server.state["folder"]
        P.stop()
        self.assertFalse(os.path.exists(folder))  # Fotos und Modelle wieder weg
        with self.assertRaises(OSError):
            urllib.request.urlopen(url, timeout=3)

    def test_too_big_photo_is_refused(self):
        box(self.doc, 10, 10, 10)
        url = P.start(self.doc, de=True)
        req = urllib.request.Request(url + "photo", data=b"", method="POST",
                                     headers={"Content-Length": str(P.MAX_PHOTO + 1)})
        try:
            urllib.request.urlopen(req, timeout=10)
            self.fail("accepted")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 413)
            self.assertIn("Senden ging nicht", e.read().decode())
        self.assertEqual(P.poll()["photos"], [])

    def test_closed_design_gives_busy_not_an_old_model(self):
        box(self.doc, 10, 10, 10)
        url = P.start(self.doc)
        self.assertEqual(fetch_model(url + "model.glb")[0], 200)
        P._server.state["doc"] = None  # wie ein geschlossenes Design
        self.assertEqual(fetch_model(url + "model.glb")[0], 503)
