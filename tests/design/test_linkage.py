# SPDX-License-Identifier: LGPL-2.1-or-later
"""B8 Mechanismus als Strichmännchen: Viergelenk als Skizze (Steg 40 fixiert, Kurbel 10, Koppel 35, Schwinge 20).
Bahnkurve: die Kurbelspitze läuft ganz herum auf ihrem Kreis, die Schwinge pendelt auf ihrem Bogen; ein zweites Mal
ersetzt die Kurven. Gestänge bauen: vier Komponenten in Lagen, nichts überlappt, die Kurbel treibt und die Kette
bleibt an jedem Drehpunkt geschlossen; was kein Mechanismus ist, sagt warum."""
import math
import os
import random

import DesignLinkage as L
import Sketcher
from design import *

GROUND, CRANK, COUPLER, ROCKER = 0, 1, 2, 3


def four_bar(doc, crank_deg=60, crank=10, coupler=35, rocker=20, ground=40):
    a = V(crank * math.cos(math.radians(crank_deg)), crank * math.sin(math.radians(crank_deg)), 0)
    # Schwingenende: Schnitt der Kreise um a (Koppel) und um das Stegende (Schwinge), oberer Zweig
    c, d = V(ground, 0, 0), (V(ground, 0, 0) - a).Length
    x = (d * d + coupler * coupler - rocker * rocker) / (2 * d)
    u = (c - a) * (1 / d)
    b = a + u * x + V(-u.y, u.x, 0) * math.sqrt(coupler * coupler - x * x)
    pts = [(V(0, 0, 0), c), (V(0, 0, 0), a), (a, b), (b, c)]
    sk = sketch(doc, [Part.LineSegment(p, q) for p, q in pts])
    sk.addConstraint([Sketcher.Constraint("Block", GROUND), Sketcher.Constraint("Coincident", GROUND, 1, CRANK, 1),
                      Sketcher.Constraint("Coincident", CRANK, 2, COUPLER, 1),
                      Sketcher.Constraint("Coincident", COUPLER, 2, ROCKER, 1),
                      Sketcher.Constraint("Coincident", ROCKER, 2, GROUND, 2)])
    doc.recompute()
    return sk, a, b


def paths(sk):
    return [g for g in sk.Geometry if g.TypeId == "Part::GeomBSplineCurve"]


def on_circle(curve, center, r, tol=0.05):
    return all(abs((curve.value(curve.FirstParameter + k * (curve.LastParameter - curve.FirstParameter) / 40) - center).Length
                   - r) < tol for k in range(41))


class Linkage(DesignTest):
    def test_analyse_finds_frame_and_crank(self):
        sk, _, _ = four_bar(self.doc)
        info = L.analyse(sk)
        self.assertEqual(info["ground"], GROUND)
        self.assertEqual(info["crank"], CRANK)
        self.assertEqual(len(info["pivots"]), 4)
        self.assertEqual(sum(info["fixed"]), 2)

    def test_trace_draws_the_paths(self):
        sk, a, b = four_bar(self.doc)
        r = L.trace(sk)
        self.assertEqual(App.ActiveDocument, self.doc)  # die Probe-Skizze nahm sonst das aktive Design weg
        self.assertEqual(r["paths"], 2)
        self.assertTrue(r["full"])  # Kurbel kürzestes Glied am Steg, s + l ≤ p + q: läuft ganz herum
        curves = paths(sk)
        self.assertEqual(len(curves), 2)
        self.assertTrue(all(sk.getConstruction(i) for i, g in enumerate(sk.Geometry) if g.TypeId == "Part::GeomBSplineCurve"))
        tip = [g for g in curves if on_circle(g, V(0, 0, 0), 10)]  # Kurbelspitze auf ihrem Kreis, ganz herum
        arc = [g for g in curves if on_circle(g, V(40, 0, 0), 20)]  # Schwingenende pendelt auf seinem Bogen
        self.assertEqual((len(tip), len(arc)), (1, 1))
        self.assertTrue(tip[0].isPeriodic())
        span = tip[0].value(tip[0].FirstParameter + 0.5 * (tip[0].LastParameter - tip[0].FirstParameter))
        self.assertLess((span - (V(0, 0, 0) * 2 - a)).Length, 1.0)  # halbe Strecke: gegenüber
        L.trace(sk)  # noch einmal: ersetzt, statt zu stapeln
        self.assertEqual(len(paths(sk)), 2)
        self.assertEqual(len(sk.Geometry), 6)
        self.assertEqual(sk.solve(), 0)
        self.assertEqual(sum(1 for c in sk.Constraints if c.Type == "Block"), 3)  # Steg und beide Kurven: keine neuen Maße
        # nur ein gewählter Punkt (wie aus der Auswahl in der Skizze): das Ende der Kurbel
        vertex = [n for n in range(1, 20) if sk.getGeoVertexIndex(n - 1) == (CRANK, 2)][0]
        self.assertEqual(L.trace(sk, ["Vertex%d" % vertex])["paths"], 1)
        self.assertTrue(on_circle(paths(sk)[0], V(0, 0, 0), 10))
        self.assertEqual(errors(self.doc), [])

    def test_a_rocker_that_cannot_turn_gives_an_arc(self):
        sk, a, _ = four_bar(self.doc, crank=25, coupler=30, rocker=30, ground=40)  # s + l > p + q: Dreifachschwinge
        r = L.trace(sk)
        self.assertFalse(r["full"])
        tip = [g for g in paths(sk) if on_circle(g, V(0, 0, 0), 25)]
        self.assertEqual(len(tip), 1)
        self.assertFalse(tip[0].isPeriodic())
        ends = [tip[0].value(tip[0].FirstParameter), tip[0].value(tip[0].LastParameter)]
        self.assertGreater((ends[0] - ends[1]).Length, 5)  # ein Bogen, kein Kreis

    def test_build_makes_a_working_linkage(self):
        sk, a, b = four_bar(self.doc)
        made = L.build(sk, width=8, thickness=3, pin=3, clearance=0.3)
        self.assertEqual(errors(self.doc), [])
        comps = [self.doc.getObject(n) for n in made if self.doc.getObject(n).TypeId == "App::Part"]
        joints = [self.doc.getObject(n) for n in made if self.doc.getObject(n).TypeId == "Design::Joint"]
        self.assertTrue(all(j.getParentGroup() and j.getParentGroup().Label == "Joints" for j in joints))
        self.assertEqual(len(comps), 4)
        self.assertEqual(len(joints), 4)
        bodies = {c.Label: [o for o in c.Group if o.TypeId == "Design::Body"][0] for c in comps}
        self.assertEqual(sorted(bodies), ["Crank", "Frame", "Link C", "Link D"])
        for c in comps:  # bleibt, wo die Skizze es zeigt
            p = c.Placement
            self.assertLess(p.Base.Length, 1e-6, c.Label)
            self.assertLess(min(abs(p.Rotation.Angle), abs(p.Rotation.Angle - 2 * math.pi)), 1e-6, c.Label)

        def apart():
            shapes = []
            for c in comps:
                s = bodies[c.Label].Shape.copy()
                s.Placement = c.getGlobalPlacement().multiply(s.Placement)
                shapes.append((c.Label, s))
            for i in range(len(shapes)):
                for j in range(i + 1, len(shapes)):
                    v = shapes[i][1].common(shapes[j][1]).Volume
                    self.assertLess(v, 1e-6, "%s and %s overlap by %.4f mm³" % (shapes[i][0], shapes[j][0], v))
            return shapes

        apart()  # Lagen und Spiel: druckbar am Stück, nichts verschmolzen
        crank = [j for j in joints if j.Moving.Label == "Crank"][0]
        base = crank.Angle.Value
        for turn in (30, 90, 200):
            crank.Angle = base + turn
            self.doc.recompute()
            self.assertEqual(errors(self.doc), [])
            apart()
            for j in joints:  # jeder Drehpunkt bleibt zu: Achsmitten beider Seiten fallen zusammen
                p = j.Moving.getGlobalPlacement().multVec(self._center(j.Origin1))
                q = Design.componentOf(j.Origin2[0]).getGlobalPlacement().multVec(self._center(j.Origin2))
                self.assertLess((p - q).Length, 1e-4, "%s: %s != %s" % (j.Label, p, q))
        tip = [c for c in comps if c.Label == "Crank"][0].getGlobalPlacement().multVec(a)
        self.assertAlmostEqual(tip.Length, 10, places=4)
        self.assertGreater(abs(math.degrees(math.atan2(tip.y, tip.x)) - 60), 5)  # hat sich gedreht (zuletzt um 200°)
        name = [c for c in comps if c.Label == "Link D"][0].Name
        where = self.doc.getObject(name).getGlobalPlacement()
        doc = save_and_reload(self.doc)
        doc.recompute()
        self.assertEqual(errors(doc), [])
        self.assertTrue(doc.getObject(name).getGlobalPlacement().isSame(where, 1e-6))

    def _center(self, link):
        body, subs = link
        s = body.Shape.getElement(subs[0]).Surface
        f = body.Shape.getElement(subs[0])
        c = f.CenterOfMass
        return s.Center + s.Axis * (c - s.Center).dot(s.Axis)

    def test_what_is_no_mechanism_says_why(self):
        sk, _, _ = four_bar(self.doc)
        sk.delConstraint(0)  # Steg nicht mehr fixiert
        self.doc.recompute()
        with self.assertRaisesRegex(ValueError, "fixed pivots"):
            L.analyse(sk)
        lone = sketch(self.doc, [Part.LineSegment(V(0, 0, 0), V(10, 0, 0))])
        with self.assertRaisesRegex(ValueError, "lines that meet"):
            L.analyse(lone)
        five = sketch(self.doc, [Part.LineSegment(p, q) for p, q in [(V(0, 0, 0), V(50, 0, 0)), (V(0, 0, 0), V(0, 10, 0)),
                                                                       (V(0, 10, 0), V(20, 30, 0)), (V(20, 30, 0), V(40, 20, 0)),
                                                                       (V(40, 20, 0), V(50, 0, 0))]])
        five.addConstraint([Sketcher.Constraint("Block", 0)] + [Sketcher.Constraint("Coincident", a, 2, b, 1)
                                                                  for a, b in [(1, 2), (2, 3), (3, 4)]]
                           + [Sketcher.Constraint("Coincident", 0, 1, 1, 1), Sketcher.Constraint("Coincident", 4, 2, 0, 2)])
        self.doc.recompute()
        with self.assertRaisesRegex(ValueError, "2 ways"):  # Fünfgelenk: zwei Freiheitsgrade, eine Kurbel reicht nicht
            L.analyse(five)
        sk2, _, _ = four_bar(new_doc("Narrow"))
        with self.assertRaisesRegex(ValueError, "wider than the pin holes"):
            L.build(sk2, width=4, pin=3)
        App.closeDocument(sk2.Document.Name)

    def test_random_four_bars(self):
        """Fuzz: zufällige Viergelenke (FUZZ_SEED), Bahnkurve stimmt mit Grashof überein, das gebaute Gestänge stößt
        bei keinem erreichbaren Winkel an und bleibt an jedem Drehpunkt zu"""
        rnd = random.Random(int(os.environ.get("FUZZ_SEED", "0")))
        done = 0
        while done < int(os.environ.get("LINKAGE_CASES", "4")):
            ground, crank, coupler, rocker = rnd.uniform(25, 60), rnd.uniform(6, 25), rnd.uniform(10, 60), rnd.uniform(8, 50)
            deg = rnd.uniform(0, 360)
            a = V(crank * math.cos(math.radians(deg)), crank * math.sin(math.radians(deg)), 0)
            d = (V(ground, 0, 0) - a).Length
            ls = sorted([ground, crank, coupler, rocker])
            margin = ls[1] + ls[2] - ls[0] - ls[3]  # Grashof: s + l ≤ p + q
            if not abs(coupler - rocker) + 1 < d < coupler + rocker - 1 or abs(margin) < 1 or min(crank, rocker) < 8:
                continue
            doc = new_doc("Fuzz%d" % done)
            sk, _, _ = four_bar(doc, deg, crank, coupler, rocker, ground)
            case = "seed %s case %d: g %.2f c %.2f k %.2f r %.2f at %.1f°" % (os.environ.get("FUZZ_SEED", "0"), done, ground,
                                                                            crank, coupler, rocker, deg)
            full = margin > 0 and ls[0] != coupler  # kürzestes am Steg oder der Steg selbst: die Kurbel läuft ganz herum
            self.assertEqual(L.trace(sk)["full"], full, case)
            width, thick = rnd.uniform(6, 12), rnd.uniform(2, 5)
            made = L.build(sk, width=width, thickness=thick, pin=3, clearance=0.3)
            self.assertEqual(errors(doc), [], case)
            comps = [doc.getObject(n) for n in made if doc.getObject(n).TypeId == "App::Part"]
            joints = [doc.getObject(n) for n in made if doc.getObject(n).TypeId == "Design::Joint"]
            bodies = {c.Name: [o for o in c.Group if o.TypeId == "Design::Body"][0] for c in comps}
            drive = [j for j in joints if j.Moving.Label == "Crank"][0]
            base = drive.Angle.Value
            for turn in range(0, 360, 30):
                drive.Angle = base + turn
                doc.recompute()
                if errors(doc):  # außer Reichweite: nur, wenn sie nicht ganz herum läuft
                    self.assertFalse(full, "%s, +%d°: %s" % (case, turn, errors(doc)))
                    continue
                shapes = []
                for c in comps:
                    sh = bodies[c.Name].Shape.copy()
                    sh.Placement = c.getGlobalPlacement().multiply(sh.Placement)
                    shapes.append((c.Label, sh))
                for i in range(len(shapes)):
                    for k in range(i + 1, len(shapes)):
                        v = shapes[i][1].common(shapes[k][1]).Volume
                        self.assertLess(v, 1e-6, "%s, +%d°: %s and %s overlap by %.4f mm³" % (case, turn, shapes[i][0],
                                                                                            shapes[k][0], v))
                for j in joints:
                    p = j.Moving.getGlobalPlacement().multVec(self._center(j.Origin1))
                    q = Design.componentOf(j.Origin2[0]).getGlobalPlacement().multVec(self._center(j.Origin2))
                    self.assertLess((p - q).Length, 1e-4, "%s, +%d°: %s open" % (case, turn, j.Label))
            App.closeDocument(doc.Name)
            done += 1
