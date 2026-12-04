# SPDX-License-Identifier: LGPL-2.1-or-later
"""E17 Fertigungsart CNC: Fräsansicht (3-Achs von oben) mit Hinterschnitt, Spalt enger als der Fräser, zu tief für den
Fräser und scharfen Innenecken; Innenecken per Klick runden oder mit Dogbone freistellen"""
import math

from design import *

UP = V(0, 0, 1)


class Mill(DesignTest):
    def pocket(self):
        """Block 60 × 40 × 20 mit eckiger Tasche 30 × 20, 10 tief, von oben"""
        _, b = box(self.doc, 60, 40, 20)
        sk = sketch(self.doc, rect(15, 10, 45, 30), App.Placement(V(0, 0, 10), App.Rotation()))
        extrude(self.doc, sk, 10, op="Cut", bodies=[b])
        return b

    def test_process_is_saved_with_the_design(self):
        self.assertEqual(Design.process(self.doc), "FDM")
        Design.setProcess(self.doc, "CNC")
        self.assertEqual(Design.process(self.doc), "CNC")
        self.doc = save_and_reload(self.doc)
        self.assertEqual(Design.process(self.doc), "CNC")
        Design.setProcess(self.doc, "Wood carving")  # unbekannt: wie vorher gedruckt
        self.assertEqual(Design.process(self.doc), "FDM")

    def test_pocket_from_above_has_four_sharp_corners_and_nothing_else(self):
        b = self.pocket()
        r = Design.millCheck(b, UP, 6, 4)
        self.assertEqual(len(r["corners"]), 4, r)
        self.assertAlmostEqual(r["unreachable"], 0, places=6)
        self.assertAlmostEqual(r["narrow"], 0, places=6)
        self.assertAlmostEqual(r["deep"], 0, places=6)  # 4 × Ø6 = 24 > 20

    def test_too_deep_is_only_the_part_below_the_limit(self):
        """2 × Ø6 = 12 unter der Oberkante: die Außenwände unter z = 8, die Tasche (bis z = 10) nicht"""
        r = Design.millCheck(self.pocket(), UP, 6, 2)
        self.assertAlmostEqual(r["deep"], 2 * (60 + 40) * 8, places=3)

    def test_upside_down_the_pocket_is_an_undercut(self):
        """von unten gefräst: Taschenwände und -boden sind verdeckt, die Ecken bleiben (sie liegen entlang der Richtung)"""
        r = Design.millCheck(self.pocket(), V(0, 0, -1), 6, 4)
        self.assertAlmostEqual(r["unreachable"], 2 * (30 + 20) * 10 + 30 * 20, places=3)
        self.assertEqual(len(r["corners"]), 4)

    def test_cross_hole_is_unreachable_from_above(self):
        """Bohrung Ø6 quer durch einen Block 40 × 20 × 20: der ganze Mantel ist verdeckt"""
        _, b = box(self.doc, 40, 20, 20)
        sk = sketch(self.doc, [circle(-10, 10, 3)], App.Placement(V(0, 0, 0), App.Rotation(V(0, 1, 0), 90)))
        extrude(self.doc, sk, 40, op="Cut", bodies=[b])
        self.assertAlmostEqual(b.Shape.BoundBox.XLength, 40, places=6)
        r = Design.millCheck(b, UP, 6, 4)
        self.assertAlmostEqual(r["unreachable"], math.pi * 6 * 40, delta=math.pi * 6 * 40 * 0.01)
        self.assertEqual(r["corners"], [])  # rund, keine scharfe Innenkante

    def test_slot_narrower_than_the_tool(self):
        """Nut 4 breit, 5 tief, offen an beiden Enden: beide Wände mit Ø6 zu eng, mit Ø3 nicht"""
        _, b = box(self.doc, 40, 20, 10)
        sk = sketch(self.doc, rect(-1, 8, 41, 12), App.Placement(V(0, 0, 5), App.Rotation()))
        extrude(self.doc, sk, 5, op="Cut", bodies=[b])
        self.assertAlmostEqual(Design.millCheck(b, UP, 6, 4)["narrow"], 2 * 40 * 5, places=3)
        self.assertAlmostEqual(Design.millCheck(b, UP, 3, 4)["narrow"], 0, places=6)

    def test_round_the_corners_with_a_bit_more_than_the_tool_radius(self):
        b = self.pocket()
        before = b.Shape.Volume
        Design.setProcess(self.doc, "CNC")
        f = Design.millCorners(b)
        self.assertNoErrors()
        self.assertEqual(f.TypeId, "Design::Fillet")
        self.assertAlmostEqual(f.Size.Value, 3.3, places=6)  # 1,1 × 3
        r = 3.3
        self.assertAlmostEqual(b.Shape.Volume, before + 4 * (r * r - math.pi * r * r / 4) * 10, places=3)
        self.assertEqual(Design.millCheck(b)["corners"], [])
        self.assertIsNone(Design.millCorners(b))  # nichts mehr zu tun

    def test_dogbone_frees_the_corners(self):
        b = self.pocket()
        before = b.Shape.Volume
        f = Design.millCorners(b, True)
        self.assertNoErrors()
        self.assertTrue(f.Dogbone)
        self.assertTrue(b.Shape.isValid())
        self.assertEqual(len(b.Shape.Solids), 1)
        self.assertLess(b.Shape.Volume, before - 4 * 10)  # Material raus, nicht rein
        # die Tasche bleibt eckig: ein Quader 30 × 20 passt noch hinein
        self.assertAlmostEqual(Part.makeBox(30, 20, 10, V(15, 10, 10)).common(b.Shape).Volume, 0, places=6)
        self.assertEqual(Design.millCheck(b)["corners"], [])  # die Kanten am Freistich sind Außenkanten
        f.Dogbone = False  # derselbe Schritt als Rundung
        self.doc.recompute()
        self.assertGreater(b.Shape.Volume, before)

    def test_tool_from_settings(self):
        grp = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD")
        old = grp.GetFloat("MillTool", 6)
        try:
            grp.SetFloat("MillTool", 10)
            f = Design.millCorners(self.pocket())
            self.assertAlmostEqual(f.Size.Value, 5.5, places=6)
        finally:
            grp.SetFloat("MillTool", old)

    def test_corners_that_cannot_be_rounded_leave_no_step(self):
        """passt die Rundung nicht (Fräser Ø30 in eine Tasche 30 × 20), bleibt kein roter Schritt stehen: er rechnete
        bei jedem Neuberechnen wieder, an 154 Ecken eines Zahnrads zwei Minuten (Fuzz 15, Seed 6); die Meldung rät zu
        Dogbones"""
        b = self.pocket()
        steps, volume = len(Design.timeline(self.doc)), b.Shape.Volume
        grp = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD")
        old = grp.GetFloat("MillTool", 6)
        try:
            grp.SetFloat("MillTool", 30)
            with self.assertRaisesRegex(Exception, "add dogbones instead"):
                Design.millCorners(b)
        finally:
            grp.SetFloat("MillTool", old)
        self.assertEqual(len(Design.timeline(self.doc)), steps)
        self.assertAlmostEqual(b.Shape.Volume, volume, places=6)
        self.assertNoErrors()
