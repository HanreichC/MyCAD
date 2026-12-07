# SPDX-License-Identifier: LGPL-2.1-or-later
"""D15 Review-Datei: Export schreibt eine HTML-Datei mit dem Modell (Dreiecke je Fläche, Weltlage) und dem Betrachter.
Der JavaScript-Kern des Betrachters läuft hier in QJSEngine: er dekodiert das Modell, trifft mit einem Klick von oben
die Deckfläche, und „Speichern“ schreibt die Anmerkungen so in die Datei, dass MyCAD sie wieder liest, auch mit
</script> im Text. Zurück im Design wird Tinte ein Rotstift-Scribble auf ihrem Blatt; was von außen kommt, wird geprüft."""
import json
import math
import os
import re
import tempfile

import DesignReview
from design import *


def engine(page):
    """QJSEngine mit dem Kern des Betrachters (ohne document läuft nur der Kern)"""
    import sys
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtQml import QJSEngine
    engine.app = QCoreApplication.instance() or QCoreApplication(sys.argv)
    js = QJSEngine()
    script = page[page.rindex("<script>") + len("<script>"):page.rindex("</script>")]
    # ein schließendes Script-Tag im Code beendete den Block im Browser mitten im Betrachter (QJSEngine merkt das nicht)
    assert "</script" not in script.lower(), "the viewer script must not contain a closing script tag"
    r = js.evaluate(script + "\nthis.Review = Review;")
    if r.isError():
        raise AssertionError("viewer script: %s (line %s)" % (r.toString(), r.property("lineNumber").toString()))
    model = re.search(r'<script id="model" type="application/json">(.*?)</script>', page, re.S).group(1)
    js.globalObject().setProperty("MODEL", js.evaluate("(" + model + ")"))
    return js


def run(js, code):
    r = js.evaluate(code)
    if r.isError():
        raise AssertionError(r.toString())
    return json.loads(r.toString()) if r.isString() else r.toVariant()


class Review(DesignTest):
    def write(self, doc=None):
        path = os.path.join(tempfile.mkdtemp(), "Review.html")
        r = DesignReview.export(doc or self.doc, path)
        with open(path, encoding="utf-8") as f:
            return path, f.read(), r

    def test_export_holds_the_model(self):
        _, body = box(self.doc, 40, 20, 10)
        f, pin = extrude(self.doc, sketch(self.doc, circle(60, 10, 5)), 15)
        self.doc.Label = 'Lid <b>&"'
        path, page, r = self.write()
        self.assertEqual(r["bodies"], 2)
        self.assertNotIn("<b>", page)  # Name als Text, nie als HTML
        self.assertIn("<title>Lid &lt;b&gt;&amp;&quot; – MyCAD</title>", page)
        model = json.loads(re.search(r'<script id="model" type="application/json">(.*?)</script>', page, re.S).group(1))
        self.assertEqual(model["name"], 'Lid <b>&"')
        self.assertEqual(model["uid"], self.doc.Uid)
        self.assertEqual([b["name"] for b in model["bodies"]], [body.Label, pin.Label])
        self.assertAlmostEqual(model["box"][3], 65, places=3)  # Zylinder reicht bis x = 65
        self.assertAlmostEqual(model["box"][5], 15, places=3)
        js = engine(page)
        info = run(js, "JSON.stringify(Review.bodies(MODEL).map(b => [b.pos.length / 3, b.face.length, Math.max(...b.face),"
                       " b.verts.length / 3, b.edges.length > 0]))")
        self.assertEqual(info[0][2], len(body.Shape.Faces))  # jedes Dreieck kennt seine Fläche
        self.assertEqual(info[0][3], len(body.Shape.Vertexes))
        self.assertEqual(info[1][2], len(pin.Shape.Faces))
        self.assertTrue(info[0][4] and info[1][4])
        self.assertEqual(r["triangles"], info[0][1] + info[1][1])
        area = run(js, "(function(){ const b = Review.bodies(MODEL)[0]; let a = 0; for (let t = 0; t < b.face.length; t++) {"
                       " const p = k => [b.pos[3*b.tri[3*t+k]], b.pos[3*b.tri[3*t+k]+1], b.pos[3*b.tri[3*t+k]+2]];"
                       " const e1 = Review.sub(p(1), p(0)), e2 = Review.sub(p(2), p(0));"
                       " const c = [e1[1]*e2[2]-e1[2]*e2[1], e1[2]*e2[0]-e1[0]*e2[2], e1[0]*e2[1]-e1[1]*e2[0]];"
                       " a += Math.hypot(c[0], c[1], c[2]) / 2; } return a; })()")
        self.assertAlmostEqual(area, body.Shape.Area, delta=body.Shape.Area * 1e-6)  # ein Quader: genau
        top = int(top_face(body)[4:])
        # Klick von oben (Blick senkrecht, Mitte des Fensters über (10 | 5)): trifft die Deckfläche bei z = 10
        hit = run(js, "JSON.stringify(Review.pick(Review.bodies(MODEL), Review.ray({target: [10, 5, 0], yaw: 0,"
                      " pitch: Math.PI / 2 - 1e-9, h: 30, depth: 200}, 400, 300, 800, 600)))")
        self.assertEqual((hit["body"], hit["face"]), (0, top))
        self.assertLess(abs(hit["point"][2] - 10) + abs(hit["point"][0] - 10) + abs(hit["point"][1] - 5), 1e-3)
        self.assertGreater(hit["normal"][2], 0.999)
        # Bild und Strahl passen zusammen: ein Punkt landet dort, wo der Klick ihn trifft
        px = run(js, "JSON.stringify(Review.project({target: [20, 0, 0], yaw: -0.7, pitch: 0.6, h: 30, depth: 200},"
                     " [40, 20, 10], 800, 600))")
        back = run(js, "JSON.stringify(Review.pick(Review.bodies(MODEL), Review.ray({target: [20, 0, 0], yaw: -0.7,"
                       " pitch: 0.6, h: 30, depth: 200}, %r, %r, 800, 600)))" % (px[0], px[1]))
        self.assertLess(math.dist(back["point"], [40, 20, 10]), 1e-3)
        # Tiefe: näher am Auge kleiner (sonst verdeckt die Rückseite die Vorderseite)
        z = run(js, "(function(){ const m = Review.matrix({target: [0, 0, 0], yaw: 0, pitch: 0, h: 10, depth: 100}, 1);"
                    " const z = p => m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14]; return z([5, 0, 0]) < z([-5, 0, 0]); })()")
        self.assertTrue(z)

    def test_notes_and_ink_come_back(self):
        _, body = box(self.doc, 40, 20, 10)
        path, page, _ = self.write()
        js = engine(page)
        evil = "Wand zu dünn </script><script>alert(1)</script> ✓"
        review = {"v": 1, "notes": [{"text": "R2", "at": [20, 0.5, 10], "view": [0, 0, -1], "body": body.Label, "face": 6},
                                    {"text": evil, "at": [20, 10, 10], "view": [0, 0, -1]}],
                  "strokes": [{"pts": [[5, 5, 60], [8, 8, 60], [11, 5, 60]], "view": [0, 0, -1], "up": [0, 1, 0],
                               "width": 0.4, "depth": 50},
                              {"pts": [[0, -30, 5], [10, -30, 5]], "view": [0, 1, 0], "up": [0, 0, 1], "width": 0.4,
                               "depth": 30}]}
        js.globalObject().setProperty("SRC", js.toScriptValue(page))
        saved = js.evaluate("Review.withReview(SRC, %s)" % json.dumps(review)).toString()
        self.assertEqual(saved.count("</script>"), page.count("</script>"))  # der Text beendet keinen Block
        self.assertEqual(saved.replace(saved[saved.index('<script id="review"'):saved.index("</script>",
                         saved.index('<script id="review"'))], ""),
                         page.replace(page[page.index('<script id="review"'):page.index("</script>",
                         page.index('<script id="review"'))], ""))  # sonst bleibt die Seite gleich
        with open(path, "w", encoding="utf-8") as f:
            f.write(saved)
        r = DesignReview.read(path)
        self.assertEqual([n["text"] for n in r["notes"]], ["R2", evil])
        self.doc.UndoMode = 1
        self.assertEqual(len(r["strokes"]), 2)
        result = DesignReview.insert(path, self.doc.Name)
        self.assertEqual((result["notes"], result["strokes"], result["scribbles"]), (2, 2, 2))  # zwei Blickrichtungen
        scribbles = [o for o in self.doc.Objects if o.TypeId == "Design::Scribble"]
        self.assertEqual(len(scribbles), 2)
        top = [s for s in scribbles if s.Normals[0].z > 0.99][0]
        self.assertEqual(list(top.Counts), [3])
        self.assertTrue(top.OnModel and top.Tracing)
        self.assertEqual(top.Points[1], V(8, 8, 60))
        self.assertAlmostEqual(top.Depths[0], 50)
        z = top.Sheet.Rotation.multVec(V(0, 0, 1))
        y = top.Sheet.Rotation.multVec(V(0, 1, 0))
        self.assertLess((z - V(0, 0, 1)).Length, 1e-9)  # Blatt zum Auge, oben wie beim Schreiben: Handschrift steht
        self.assertLess((y - V(0, 1, 0)).Length, 1e-9)
        side = [s for s in scribbles if s is not top][0]
        self.assertLess((side.Sheet.Rotation.multVec(V(0, 1, 0)) - V(0, 0, 1)).Length, 1e-9)
        self.assertEqual(top.getParentGroup().Label, "Scribbles")
        self.doc.undo()  # ein Schritt
        self.assertEqual([o for o in self.doc.Objects if o.TypeId == "Design::Scribble"], [])

    def test_what_comes_from_outside_is_checked(self):
        box(self.doc, 10, 10, 10)
        path, page, _ = self.write()
        folder = os.path.dirname(path)

        def bad(name, text):
            p = os.path.join(folder, name)
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
            return p
        with self.assertRaisesRegex(ValueError, "not a MyCAD review"):
            DesignReview.read(bad("other.html", "<html><body>hello</body></html>"))
        nan = page.replace('{"v":1,"notes":[],"strokes":[]}', '{"v":1,"notes":[{"text":"x","at":[NaN,0,0],"view":[0,0,-1]}],"strokes":[]}')
        with self.assertRaisesRegex(ValueError, "damaged"):
            DesignReview.read(bad("nan.html", nan))
        many = page.replace('{"v":1,"notes":[],"strokes":[]}', json.dumps(
            {"v": 1, "notes": [{"text": "x", "at": [0, 0, 0], "view": [0, 0, -1]}] * 1001, "strokes": []}))
        with self.assertRaisesRegex(ValueError, "too many"):
            DesignReview.read(bad("many.html", many))
        long = page.replace('{"v":1,"notes":[],"strokes":[]}', json.dumps(
            {"v": 1, "notes": [{"text": "x" * 5000, "at": [0, 0, 0], "view": [0, 0, -1]}], "strokes": []}))
        self.assertEqual(len(DesignReview.read(bad("long.html", long))["notes"][0]["text"]), DesignReview.MAX_TEXT)
        other = new_doc("Other")
        with self.assertRaisesRegex(ValueError, "another design"):
            DesignReview.insert(path, other.Name)
        empty = new_doc("Empty")
        with self.assertRaisesRegex(ValueError, "no visible body"):
            DesignReview.export(empty, os.path.join(folder, "x.html"))
