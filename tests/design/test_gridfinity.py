# SPDX-License-Identifier: LGPL-2.1-or-later
"""B7 Gridfinity aus dem Foto: Fuß und Raster nach Maß, Taschen mit Spiel und Griffmulde, Magnetlöcher, Notiz steuert,
Umrisse aus einer Skizze (Löcher im Werkzeug zählen nicht, mehrere Werkzeuge = mehrere Taschen)"""
import DesignCode
import DesignGridfinity as G
from design import *


def solid_at(shape, x, y, z):
    return shape.isInside(V(x, y, z), 1e-6, True)


class Shape(DesignTest):
    def test_one_foot_like_the_standard(self):
        f = G.foot(0, 0)
        self.assertTrue(f.isValid())
        bb = f.BoundBox
        self.assertAlmostEqual(bb.ZLength, 4.75, places=6)
        self.assertAlmostEqual(bb.XLength, 41.5, places=4)
        bottom = [e for e in f.Edges if abs(e.BoundBox.ZMax) < 1e-6]
        self.assertAlmostEqual(Part.Wire(Part.__sortEdges__(bottom)).BoundBox.XLength, 41.5 - 2 * 2.95, places=4)

    def test_bin_size_and_height(self):
        s = G.bin_shape(2, 1, 3, depth=8)
        self.assertTrue(s.isValid())
        bb = s.BoundBox
        self.assertAlmostEqual(bb.XLength, 2 * 42 - 0.5, places=4)
        self.assertAlmostEqual(bb.YLength, 41.5, places=4)
        self.assertAlmostEqual(bb.ZLength, 21, places=6)
        self.assertEqual(len(s.Solids), 1)
        self.assertFalse(solid_at(s, 0, 0, 0.1))     # zwischen den Füßen frei (Raster der Grundplatte)
        self.assertTrue(solid_at(s, 21, 0, 0.1))     # unter der Mitte eines Felds Fuß

    def test_pocket_with_gap_and_notch(self):
        rect30 = [(-15, -5), (15, -5), (15, 5), (-15, 5)]
        s = G.bin_shape(1, 1, 3, [rect30], depth=10, gap=1.0, notch=20)
        top = 21
        self.assertFalse(solid_at(s, 15.5, 0, top - 5))    # im Spiel neben dem Werkzeug: frei
        self.assertTrue(solid_at(s, 16.5, 0, top - 5))     # dahinter Wand
        self.assertTrue(solid_at(s, 0, 0, top - 10.5))     # unter der Tasche Boden
        self.assertFalse(solid_at(s, 0, 12, top - 5))      # Griffmulde oben am Umriss (Ø20 um y = 6)
        plain = G.bin_shape(1, 1, 3, [rect30], depth=10, gap=1.0, notch=0)
        self.assertTrue(solid_at(plain, 0, 12, top - 5))

    def test_circle_and_magnets(self):
        s = G.bin_shape(1, 1, 2, [("circle", 0, 0, 5)], depth=6, gap=0.5, notch=0, magnets=True)
        self.assertFalse(solid_at(s, 5.3, 0, 14 - 3))
        self.assertTrue(solid_at(s, 5.7, 0, 14 - 3))
        self.assertFalse(solid_at(s, 13, 13, 1.0))         # Magnetloch
        self.assertTrue(solid_at(s, 13, 13, 3.0))

    def test_too_deep_says_how_many_units(self):
        with self.assertRaises(ValueError) as e:
            G.bin_shape(1, 1, 2, [], depth=12)
        self.assertIn("at least 3", str(e.exception))

    def test_sizes_for_a_tool(self):
        self.assertEqual(G.grid_for(30, 10, 1.0), (1, 1))
        self.assertEqual(G.grid_for(80, 30, 1.0), (3, 1))   # 80 + 2 + 5 + 0,5 > 84
        self.assertEqual(G.units_for(12), 3)
        self.assertEqual(G.units_for(1), 2)


class FromSketch(DesignTest):
    def test_holes_in_a_tool_do_not_count(self):
        sk = sketch(self.doc, rect(0, 0, 60, 20) + circle(10, 10, 4) + rect(70, 0, 90, 10))
        out = G.outer_outlines(sk)
        self.assertEqual(len(out), 2)
        self.assertFalse(any(o[0] == "circle" for o in out))
        centered, w, l = G.centered(out)
        self.assertAlmostEqual(w, 90)
        self.assertAlmostEqual(l, 20)

    def test_make_builds_a_bin_the_note_controls(self):
        DesignCode.approve  # Freigabe macht make() selbst
        out = [[(0, 0), (60, 0), (60, 20), (0, 20)], ("circle", 80, 10, 6)]
        body = G.make(self.doc, out, depth=10, de=False)
        self.assertNoErrors()
        self.assertEqual(body.Label, "Gridfinity Bin")
        bb = body.Shape.BoundBox
        self.assertAlmostEqual(bb.XLength, 3 * 42 - 0.5, places=3)  # 86 + Spiel + Rand → 3 Felder
        self.assertAlmostEqual(bb.ZLength, 21, places=4)
        note = [o for o in self.doc.Objects if o.TypeId == "Design::Note"][0]
        note.Text = note.Text.replace("Units = 3", "Units = 4")
        Design.syncNoteParameters(note)
        self.doc.recompute()
        self.assertNoErrors()
        self.assertAlmostEqual(body.Shape.BoundBox.ZLength, 28, places=4)

    def test_german_note(self):
        G.make(self.doc, [], de=True)
        note = [o for o in self.doc.Objects if o.TypeId == "Design::Note"][0]
        self.assertTrue(note.Text.startswith("Gridfinity-Behälter"))
        self.assertIn("Depth = 12 mm", note.Text)
        self.assertNoErrors()


if __name__ == "__main__":
    unittest.main()
