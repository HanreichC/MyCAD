# SPDX-License-Identifier: LGPL-2.1-or-later
"""A2 Hält das? Grober Voxel-Löser: ein Kragbalken trifft die Balkentheorie (Spannung und Durchbiegung), die Lösung ist
linear in der Last, quer zu den Schichten zählt nur ein Teil der Festigkeit, Füllung macht weicher; der Lastfall bleibt
am Körper (auch nach Änderungen und Speichern), Schraublöcher werden vorgeschlagen, und „Druckrichtung vorschlagen“
legt ein belastetes Teil so, dass es hält."""
import math

import Design
from design import *

P = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD")


def faces_at(body, axis, value):
    return [f"Face{i}" for i, f in enumerate(body.Shape.Faces, 1) if abs(getattr(f.CenterOfMass, axis) - value) < 1e-6]


class Hold(DesignTest):
    def setUp(self):
        super().setUp()
        self.saved = {k: (P.GetFloat(k, -1), P.GetString(k, "")) for k in ("EstimateInfill",)}
        self.material = P.GetString("EstimateMaterial", "PLA")
        P.SetString("EstimateMaterial", "PLA")
        P.SetFloat("EstimateInfill", 100)

    def tearDown(self):
        P.SetString("EstimateMaterial", self.material)
        if self.saved["EstimateInfill"][0] < 0:
            P.RemFloat("EstimateInfill")
        else:
            P.SetFloat("EstimateInfill", self.saved["EstimateInfill"][0])
        super().tearDown()

    def beam(self):
        _, body = box(self.doc, 100, 10, 10)
        return body, faces_at(body, "x", 100), faces_at(body, "x", 0)

    def test_cantilever_meets_beam_theory(self):
        """10 N an der Spitze, 100 mm lang, 10 × 10: σ = 6 F L / (b h²) = 6 MPa, Durchbiegung F L³ / (3 E I) = 1,21 mm"""
        body, tip, root = self.beam()
        r = Design.holdCheck(body, tip, V(0, 0, -10), root, V(0, 0, 1), 60000)
        self.assertTrue(r["converged"])
        self.assertAlmostEqual(r["safety"], 40 / 6, delta=40 / 6 * 0.15)  # PLA 40 MPa; ±15 %: Voxel
        self.assertAlmostEqual(r["sag"], 10 * 100 ** 3 / (3 * 3300 * 10 * 10 ** 3 / 12), delta=0.15)
        self.assertLess(r["where"].x, 15)  # am festen Ende
        self.assertFalse(r["across"])  # liegend gedruckt: die Biegung läuft in den Schichten
        self.assertEqual(r["colors"][1:], (0, 0))  # alles grün
        # linear: doppelte Last, halbe Sicherheit, doppelte Durchbiegung
        r2 = Design.holdCheck(body, tip, V(0, 0, -20), root, V(0, 0, 1), 60000)
        self.assertAlmostEqual(r2["safety"], r["safety"] / 2, delta=1e-6 * r["safety"])
        self.assertAlmostEqual(r2["sag"], 2 * r["sag"], delta=1e-6)
        # stehend gedruckt zieht die Biegung die Schichten auseinander: nur die Hälfte hält (PLA)
        standing = Design.holdCheck(body, tip, V(0, 0, -10), root, V(1, 0, 0), 60000)
        self.assertTrue(standing["across"])
        self.assertTrue(0.4 * r["safety"] < standing["safety"] < 0.55 * r["safety"], standing["safety"])
        # viel zu schwer: rot, und die Meldung sitzt am festen Ende
        heavy = Design.holdCheck(body, tip, V(0, 0, -100), root, V(0, 0, 1), 20000)
        self.assertLess(heavy["safety"], 1)
        self.assertGreater(heavy["colors"][2], 0)

    def test_infill_makes_it_softer(self):
        body, tip, root = self.beam()
        full = Design.holdCheck(body, tip, V(0, 0, -10), root, V(0, 0, 1), 20000)
        P.SetFloat("EstimateInfill", 15)
        light = Design.holdCheck(body, tip, V(0, 0, -10), root, V(0, 0, 1), 20000)
        self.assertGreater(light["sag"], 1.3 * full["sag"])  # Wände voll, innen 15 %
        self.assertLess(light["safety"], full["safety"])  # die Wände tragen mehr
        self.assertGreater(light["safety"], 0.3 * full["safety"])

    def test_what_does_not_work_says_why(self):
        body, tip, root = self.beam()
        with self.assertRaisesRegex(ValueError, "face the load acts on"):
            Design.holdCheck(body, [], V(0, 0, -10), root)
        with self.assertRaisesRegex(ValueError, "held"):
            Design.holdCheck(body, tip, V(0, 0, -10), [])
        # zwei getrennte Klötze in einem Körper: die Last am losen Klotz erreicht nichts, was hält
        other = sketch(self.doc, rect(200, 0, 210, 10))
        extrude(self.doc, other, 10, op="Join", bodies=[body])
        far = faces_at(body, "x", 210)
        with self.assertRaisesRegex(ValueError, "not connected"):
            Design.holdCheck(body, far, V(0, 0, -10), root, None, 5000)

    def test_load_case_stays_with_the_body(self):
        body, tip, root = self.beam()
        Design.setHoldCase(body, "5 kg", 1, tip, root)
        self.assertEqual(Design.holdCase(body), ("5 kg", 1, tip, root))
        # ein Loch in der Mitte nummeriert die Flächen neu: der Lastfall findet seine Flächen wieder
        sk = sketch(self.doc, circle(50, 5, 2), App.Placement(V(0, 0, 10), App.Rotation()))
        extrude(self.doc, sk, 10, op="Cut", bodies=[body], Reversed=True)
        self.assertEqual(len(body.Shape.Faces), 7)
        amount, direction, load, fixed = Design.holdCase(body)
        self.assertEqual((load, fixed), (faces_at(body, "x", 100), faces_at(body, "x", 0)))
        name = body.Name
        doc = save_and_reload(self.doc)
        body = doc.getObject(name)
        self.assertEqual(Design.holdCase(body)[:3], ("5 kg", 1, faces_at(body, "x", 100)))
        App.closeDocument(doc.Name)

    def test_force_from_text(self):
        for text, newton in (("5 kg", 49.05), ("5kg", 49.05), ("50 N", 50), ("0,2 kN", 200), ("2 lb", 8.896),
                             ("500 g", 4.905), ("5", 49.05), ("", 0), ("viel", 0), ("-3 kg", 0), ("3 parsecs", 0)):
            self.assertAlmostEqual(Design.holdForce(text), newton, places=6, msg=text)

    def test_screw_holes_are_suggested(self):
        _, plate = box(self.doc, 40, 20, 5)
        for x in (8, 32):
            extrude(self.doc, sketch(self.doc, circle(x, 10, 1.6), App.Placement(V(0, 0, 5), App.Rotation())), 5,
                    op="Cut", bodies=[plate], Reversed=True)
        extrude(self.doc, sketch(self.doc, circle(20, 10, 2), App.Placement(V(0, 0, 5), App.Rotation())), 6,
                op="Join", bodies=[plate])  # ein Zapfen ist kein Loch
        holes = Design.holdScrewHoles(plate)
        self.assertEqual(len(holes), 2)
        self.assertEqual(sorted(round(plate.getSubObject(h).CenterOfMass.x) for h in holes), [8, 32])

    def test_suggested_orientation_holds(self):
        """Platte mit Pfosten: ohne Last steht er (kein Stützmaterial). Drückt man seitlich gegen den Pfosten, ziehen
        stehende Schichten auseinander: liegend hält er, also schlägt MyCAD liegend vor"""
        _, body = box(self.doc, 40, 40, 5)
        post = sketch(self.doc, rect(16, 16, 24, 24), App.Placement(V(0, 0, 5), App.Rotation()))
        extrude(self.doc, post, 40, op="Join", bodies=[body])
        self.assertEqual(Design.suggestPrintUp(self.doc), V(0, 0, 1))
        side, bottom = faces_at(body, "x", 24), faces_at(body, "z", 0)
        upright = Design.holdCheck(body, side, V(-1, 0, 0), bottom, V(0, 0, 1), 20000)
        lying = Design.holdCheck(body, side, V(-1, 0, 0), bottom, V(0, 1, 0), 20000)
        self.assertTrue(upright["across"])
        self.assertLess(upright["safety"], 0.7 * lying["safety"])
        newton = lying["safety"] / 2.5  # liegend 2,5×, stehend nicht einmal 2×
        Design.setHoldCase(body, "%.3f N" % newton, 1, side, bottom)
        up = Design.suggestPrintUp(self.doc)
        self.assertLess(abs(up.z), 0.1, up)
        r = Design.holdCheck(body, side, V(-newton, 0, 0), bottom, up, 20000)
        self.assertGreaterEqual(r["safety"], 2)
        Design.setHoldCase(body, "", 0, [], [])  # ohne Lastfall wieder wie vorher
        self.assertEqual(body.Load, "")
        self.assertEqual(Design.suggestPrintUp(self.doc), V(0, 0, 1))
