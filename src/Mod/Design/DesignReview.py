# SPDX-License-Identifier: LGPL-2.1-or-later
"""D15 Review-Datei: „Zum Ansehen senden“ schreibt eine einzige HTML-Datei mit dem Modell und einem kleinen Betrachter
(DesignReview.html, WebGL ohne Bibliotheken, läuft offline in jedem Browser). Wer sie bekommt, dreht, misst, schreibt
mit dem Rotstift drauf und heftet Notizen an Flächen; „Speichern“ legt die Anmerkungen in dieselbe Datei. Zurück in
MyCAD (Einfügen oder ins Fenster ziehen) wird die Tinte ein Rotstift-Scribble, gelesen wie in MyCAD, und Notizen
werden Rotstift-Karten an ihren Flächen. Keine Cloud, kein Konto."""
import base64
import html
import io
import json
import math
import os
import re
import struct

import FreeCAD as App

TEMPLATE = os.path.join(os.path.dirname(__file__), "DesignReview.html")
OPEN = '<script id="review" type="application/json">'
RED = (1.0, 0x38 / 255, 0x3C / 255)  # Rotstift wie in MyCAD (systemRed)
# Grenzen für eine fremde Datei (Vertrauensgrenze): mehr nimmt MyCAD nicht an
MAX_NOTES, MAX_TEXT, MAX_STROKES, MAX_POINTS = 1000, 2000, 2000, 5000


def _b64(fmt, values):
    return base64.b64encode(struct.pack("<%d%s" % (len(values), fmt), *values)).decode("ascii")


def model(doc):
    """das Modell für den Betrachter: je sichtbarem Körper Dreiecke mit ihrer Fläche (Weltlage, mm), Kanten als
    Linienstücke, Eckpunkte zum Fangen, Farbe wie in der Ansicht"""
    import DesignPublish
    import DesignSheet
    shapes = [(b, DesignSheet.world_shape(b)) for bs in DesignPublish.groups(doc).values() for b in bs]
    box = App.BoundBox()
    for _, s in shapes:
        box.add(s.BoundBox)
    tolerance = max(0.02, box.DiagonalLength / 2000) if shapes else 0.1
    bodies = []
    for b, s in shapes:
        pos, tri, face = [], [], []
        for n, f in enumerate(s.Faces, 1):
            pts, tris = f.tessellate(tolerance)
            base = len(pos) // 3
            pos += [c for p in pts for c in (p.x, p.y, p.z)]
            tri += [base + k for t in tris for k in t]
            face += [n] * len(tris)
        edges = []
        for e in s.Edges:
            pts = e.discretize(Deflection=tolerance)
            for a, c in zip(pts, pts[1:]):
                edges += [a.x, a.y, a.z, c.x, c.y, c.z]
        verts = [c for v in s.Vertexes for c in (v.X, v.Y, v.Z)]
        if face:
            bodies.append({"name": b.Label, "color": list(DesignPublish._color(b)), "pos": _b64("f", pos),
                           "tri": _b64("I", tri), "face": _b64("I", face), "edges": _b64("f", edges),
                           "verts": _b64("f", verts)})
    return {"v": 1, "name": doc.Label, "uid": doc.Uid, "unit": "mm", "bodies": bodies,
            "box": [box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax] if bodies else [0, 0, 0, 1, 1, 1]}


def _json(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def export(doc, path, de=False):
    """Review-Datei nach path schreiben. Rückgabe: {"bodies", "triangles", "path"}"""
    m = model(doc)
    if not m["bodies"]:
        raise ValueError("There is no visible body to send.")
    with io.open(TEMPLATE, encoding="utf-8") as f:
        page = f.read()
    title = html.escape(doc.Label, quote=True)
    page = page.replace("{{LANG}}", "de" if de else "en").replace("{{TITLE}}", title).replace("{{MODEL}}", _json(m))
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    triangles = sum(len(base64.b64decode(b["face"])) // 4 for b in m["bodies"])
    return {"bodies": len(m["bodies"]), "triangles": triangles, "path": path}


def target(doc, de=False):
    """Vorschlag: neben dem Design, „<Name> – Ansehen.html“"""
    folder = os.path.dirname(doc.FileName) if doc.FileName else os.path.expanduser("~")
    name = re.sub(r'[\\/:*?"<>|]', "_", doc.Label)
    return os.path.join(folder, "%s – %s.html" % (name, "Ansehen" if de else "Review"))


def _vec(v, what):
    if not (isinstance(v, list) and len(v) == 3 and all(isinstance(c, (int, float)) and not isinstance(c, bool)
                                                         and math.isfinite(c) for c in v)):
        raise ValueError("The review file is damaged (%s)." % what)
    return App.Vector(*v)


def read(path):
    """Anmerkungen aus einer Review-Datei, geprüft (die Datei kommt von außen): {"name", "uid", "notes": [{"text",
    "at", "view"}], "strokes": [{"pts", "view", "up", "width", "depth"}]}"""
    with io.open(path, encoding="utf-8", errors="replace") as f:
        page = f.read()
    at = page.find(OPEN)
    end = page.find("</script>", at)
    if at < 0 or end < 0 or '<meta name="generator" content="MyCAD review">' not in page:
        raise ValueError("This is not a MyCAD review file.")
    try:
        data = json.loads(page[at + len(OPEN):end])
        meta = re.search(r'<script id="model" type="application/json">(.*?)</script>', page, re.S)
        info = json.loads(meta.group(1)) if meta else {}
    except ValueError:
        raise ValueError("The review file is damaged (notes).")
    notes, strokes = data.get("notes", []), data.get("strokes", [])
    if not isinstance(notes, list) or not isinstance(strokes, list) or len(notes) > MAX_NOTES or len(strokes) > MAX_STROKES:
        raise ValueError("The review file is damaged (too many notes).")
    out = {"name": str(info.get("name", "")), "uid": str(info.get("uid", "")), "notes": [], "strokes": []}
    for n in notes:
        if not isinstance(n, dict) or not isinstance(n.get("text"), str):
            raise ValueError("The review file is damaged (note).")
        text = n["text"].strip()[:MAX_TEXT]
        if text:
            out["notes"].append({"text": text, "at": _vec(n.get("at"), "note"), "view": _vec(n.get("view"), "note")})
    for s in strokes:
        pts = s.get("pts") if isinstance(s, dict) else None
        if not isinstance(pts, list) or not 2 <= len(pts) <= MAX_POINTS:
            raise ValueError("The review file is damaged (stroke).")
        width, depth = s.get("width", 0.5), s.get("depth", 0)
        if not all(isinstance(x, (int, float)) and math.isfinite(x) for x in (width, depth)):
            raise ValueError("The review file is damaged (stroke).")
        out["strokes"].append({"pts": [_vec(p, "stroke") for p in pts], "view": _vec(s.get("view"), "stroke"),
                               "up": _vec(s.get("up"), "stroke"), "width": min(max(float(width), 0.01), 50.0),
                               "depth": float(depth)})
    return out


def _sheet(point, view, up):
    """Blatt des Rotstifts: z zum Auge (gegen view), y wie oben in der Ansicht beim Schreiben"""
    z = (view * -1)
    z.normalize()
    y = up - z * up.dot(z)
    y.normalize()
    x = y.cross(z)
    m = App.Matrix(x.x, y.x, z.x, point.x, x.y, y.y, z.y, point.y, x.z, y.z, z.z, point.z, 0, 0, 0, 1)
    return App.Placement(m)


def apply(doc, review, de=False):
    """Tinte als Rotstift-Scribbles (je Blickrichtung eins, denn MyCAD liest Handschrift auf ihrem Blatt), Notizen als
    (Text, Punkt, Blickrichtung). Rückgabe: (Scribbles, Notizen)"""
    import Design
    groups = []
    for s in review["strokes"]:
        if groups and (groups[-1][0]["view"] - s["view"]).Length < 1e-6 and (groups[-1][0]["up"] - s["up"]).Length < 1e-6:
            groups[-1].append(s)
        else:
            groups.append([s])
    root = Design.root(doc)
    scribbles = []
    for group in groups:
        first = group[0]
        sc = doc.addObject("Design::Scribble", "Scribble")
        Design.folder(root, "Scribbles").addObject(sc)
        sc.Label = (review["name"] and "%s: %s" % ("Durchsicht" if de else "Review", review["name"])) or (
            "Durchsicht" if de else "Review")
        sc.Sheet = _sheet(first["pts"][0], first["view"], first["up"])
        sc.Tracing = True
        sc.OnModel = True  # wie der Rotstift: die Tinte zeigt sich auf dem Modell
        toEye = first["view"] * -1
        toEye.normalize()
        # Counts zuletzt (wie Scribble::setStrokes): erst dann passen die Listen zusammen
        sc.Points = [p for s in group for p in s["pts"]]
        sc.Widths = [s["width"] for s in group for _ in s["pts"]]
        sc.Tools = [1] * len(group)  # Stift
        sc.Kinds = [0] * len(group)  # Freihand
        sc.Colors = [RED] * len(group)
        sc.Normals = [toEye] * len(group)
        sc.Depths = [max(0.0, s["depth"]) for s in group]
        sc.Counts = [len(s["pts"]) for s in group]
        scribbles.append(sc)
    notes = [(n["text"], n["at"], n["view"]) for n in review["notes"]]
    return scribbles, notes


def insert(filename, docname=None):
    """Einfügen / ins Fenster ziehen (Init.py meldet *.html an): Anmerkungen ins offene Design, Karten zeigen"""
    import DesignSheet
    de = DesignSheet.german()
    doc = App.getDocument(docname) if docname else App.ActiveDocument
    if doc is None:
        raise ValueError("Open the design first, then insert its review file.")
    review = read(filename)
    if review["uid"] and review["uid"] != doc.Uid:
        raise ValueError("This review belongs to another design. Open that design and insert the review there.")
    doc.openTransaction("Review")
    try:
        scribbles, notes = apply(doc, review, de)
        doc.recompute()
    finally:
        doc.commitTransaction()
    cards = 0
    if App.GuiUp:
        import DesignGui
        cards = DesignGui.readReview(doc, scribbles, notes)
    return {"scribbles": len(scribbles), "strokes": len(review["strokes"]), "notes": len(notes), "cards": cards}


def open(filename):  # noqa: A001 (FreeCADs Einlese-Schnittstelle heißt so)
    return insert(filename)
