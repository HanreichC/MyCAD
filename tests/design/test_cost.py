# SPDX-License-Identifier: LGPL-2.1-or-later
"""A1 Druckzeit und Gramm: Schätzung aus Wänden, Deckeln und Füllung, Abgleich mit dem Slicer, Unterschied je Schritt"""
from design import *
import DesignCost as C


class Estimate(DesignTest):
    def tearDown(self):
        C.reset()
        p = C.params()
        p.SetString("EstimateMaterial", "PLA")
        p.SetFloat("EstimateInfill", 15.0)
        super().tearDown()

    def test_cube_like_a_slicer(self):
        # 20-mm-Würfel: PrusaSlicer (Vorgaben, 0,3 mm, 3 Umfänge, 20 %) sagt 3,59 cm³ und 13 min 54 s; mit unseren
        # Vorgaben (2 Umfänge, 15 %) etwas weniger Kunststoff, Größenordnung muss stimmen
        box(self.doc, 20, 20, 20)
        t, g = C.estimate(self.doc)
        self.assertTrue(2.5 < g / 1.24 < 4.5, g)   # cm³ Kunststoff
        self.assertTrue(4 * 60 < t < 20 * 60, t)

    def test_infill_and_material_change_the_grams(self):
        box(self.doc, 40, 40, 20)
        _, g15 = C.estimate(self.doc)
        C.params().SetFloat("EstimateInfill", 50.0)
        _, g50 = C.estimate(self.doc)
        self.assertGreater(g50, g15 * 1.5)
        C.params().SetString("EstimateMaterial", "ABS")
        _, abs50 = C.estimate(self.doc)
        self.assertAlmostEqual(abs50 / g50, 1.04 / 1.24, places=6)

    def test_hollow_part_needs_less(self):
        _, b = box(self.doc, 40, 40, 20)
        _, g_full = C.estimate(self.doc)
        dress(self.doc, "Design::Shell", b, [top_face(b)], Size=1.5)
        self.assertNoErrors()
        _, g_shell = C.estimate(self.doc)
        self.assertLess(g_shell, g_full)

    def test_match_your_slicer(self):
        box(self.doc, 30, 30, 10)
        t, g = C.raw(self.doc)
        self.assertEqual(C.calibrate(self.doc, 2 * t, 1.5 * g), (2.0, 1.5))
        t2, g2 = C.estimate(self.doc)
        self.assertAlmostEqual(t2, 2 * t, places=6)
        self.assertAlmostEqual(g2, 1.5 * g, places=6)
        self.assertEqual(C.calibrate(self.doc, 1000 * t, 0), (5.0, 1.5))  # Unsinn gedeckelt, 0 = Gramm bleibt
        C.reset()
        self.assertEqual(C.estimate(self.doc), C.raw(self.doc))

    def test_step_delta(self):
        _, b = box(self.doc, 40, 40, 10)
        sk = sketch(self.doc, circle(20, 20, 8), App.Placement(V(0, 0, 10), App.Rotation()))
        f, _ = extrude(self.doc, sk, 10, op="Join", bodies=[b])
        dt, dg = C.step_delta(f)
        self.assertGreater(dt, 0)
        self.assertGreater(dg, 0)
        self.assertTrue(C.delta_text(f, de=False).startswith("≈ +"), C.delta_text(f, de=False))
        cut, _ = extrude(self.doc, sketch(self.doc, rect(0, 0, 20, 40)), 20, op="Cut", bodies=[b])  # halber Block weg
        self.assertLess(C.step_delta(cut)[1], 0)
        small, _ = extrude(self.doc, sketch(self.doc, circle(30, 30, 3)), 20, op="Cut", bodies=[b])
        self.assertGreater(C.step_delta(small)[1], 0)  # ein Loch braucht Wände ringsum: mehr Kunststoff, wie im Slicer
        self.assertIsNone(C.step_delta(sk))  # Skizze ändert nichts am Druck

    def test_standard_parts_are_not_printed(self):
        from test_purpose import plates, m4
        up, low = plates(self.doc)
        f = m4(up)
        screw = f.Bodies[2]
        self.assertEqual(sorted(b.Name for b in C.printed_bodies(self.doc)), sorted([up.Name, low.Name]))
        screw_only = C._raw(screw.Shape, V(0, 0, 1))[1]
        self.assertGreater(screw_only, 0)
        total = sum(C._raw(b.Shape, V(0, 0, 1))[1] for b in (up, low))
        self.assertAlmostEqual(C.estimate(self.doc)[1], total, places=6)  # die Schraube wird gekauft

    def test_text(self):
        self.assertEqual(C.summary(self.doc, de=False), "")
        box(self.doc, 20, 20, 20)
        self.assertTrue(C.summary(self.doc, de=True).startswith("≈ "))
        self.assertIn(" · ", C.summary(self.doc, de=True))

    def test_reading_what_a_slicer_shows(self):
        for text, s in (("2:14", 8040), ("2 h 14 min", 8040), ("1h 2m 3s", 3723), ("45m", 2700), ("134 min", 8040),
                        ("0:45:30", 2730), ("90", 5400), ("1,5 h", 5400)):
            self.assertEqual(C.parse_time(text), s, text)
        for text in ("", "abc"):
            self.assertIsNone(C.parse_time(text), text)
        self.assertEqual(C.format_time(8040), "2 h 14 min")
        self.assertEqual(C.format_grams(38.4), "38 g")
        self.assertEqual(C.format_grams(2.45, de=True), "2,5 g")


if __name__ == "__main__":
    unittest.main()
