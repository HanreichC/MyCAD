# SPDX-License-Identifier: LGPL-2.1-or-later
"""C14 Größenvergleich: die Dinge haben ihre echten Maße und stehen in einer Reihe rechts neben dem Modell"""
from design import *
import DesignCompare as C


class Compare(DesignTest):
    def test_real_sizes(self):
        sizes = {"coin": (23.25, 23.25, 2.33), "battery": (50.5, 14.5, 14.5), "card": (85.6, 53.98, 0.76),
                 "phone": (147.0, 71.5, 7.8), "ruler": (200.0, 16.0, 3.0)}
        for kind, (x, y, z) in sizes.items():
            s = C.shape(kind)
            self.assertTrue(s.isValid(), kind)
            bb = s.optimalBoundingBox()
            self.assertAlmostEqual(bb.XLength, x, delta=0.01, msg=kind)
            self.assertAlmostEqual(bb.YLength, y, delta=0.01, msg=kind)
            self.assertAlmostEqual(bb.ZLength, z, delta=0.01, msg=kind)
            self.assertAlmostEqual(bb.XMin, 0, delta=0.01, msg=kind)
            self.assertAlmostEqual(bb.YMin, 0, delta=0.01, msg=kind)
            self.assertAlmostEqual(bb.ZMin, 0, delta=0.01, msg=kind)
        self.assertAlmostEqual(C.shape("card").Volume, 85.6 * 53.98 * 0.76 - (4 - math.pi) * 3.18 ** 2 * 0.76, delta=0.01)

    def test_hand(self):
        s = C.shape("hand")
        self.assertTrue(s.isValid())
        self.assertEqual(len(s.Solids), 1)  # Finger und Daumen hängen an der Handfläche
        bb = s.optimalBoundingBox()
        self.assertAlmostEqual(bb.YLength, 189, delta=3)  # Handgelenk bis Mittelfingerspitze
        self.assertTrue(84 < bb.XLength < 140, bb.XLength)  # Handfläche und abgespreizter Daumen
        self.assertAlmostEqual(bb.ZLength, 22, delta=0.01)

    def test_row_next_to_the_model(self):
        _, b = box(self.doc, 40, 30, 20)
        row = C.layout(self.doc, ["coin", "card", "battery"])
        self.assertEqual([k for k, _ in row], ["coin", "card", "battery"])
        bb = b.Shape.BoundBox
        self.assertAlmostEqual(row[0][1].x, bb.XMax + C.GAP)
        self.assertAlmostEqual(row[1][1].x, bb.XMax + C.GAP + 23.25 + C.GAP, places=6)
        self.assertAlmostEqual(row[2][1].x, row[1][1].x + 85.6 + C.GAP, places=6)
        for _, at in row:  # vorne bündig, auf der Unterseite
            self.assertAlmostEqual(at.y, bb.YMin)
            self.assertAlmostEqual(at.z, bb.ZMin)

    def test_empty_design_and_names(self):
        self.assertEqual(C.layout(self.doc, ["coin"]), [("coin", App.Vector())])
        self.assertEqual(C.name("coin", de=True), "1-€-Münze")
        self.assertEqual(C.name("ruler", de=False), "Folding rule")
        self.assertEqual(len(C.ticks()), 19)  # je Zentimeter, ohne Anfang und Ende
        with self.assertRaises(ValueError):
            C.shape("elephant")


if __name__ == "__main__":
    unittest.main()
