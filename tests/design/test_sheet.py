# SPDX-License-Identifier: LGPL-2.1-or-later
"""12.5 Werkstattblatt: Ansichten, Bohrungen erkennen und beschriften, Papier und Maßstab, PDF und DXF"""
import re

from design import *
import DesignSheet as S
from test_hole import hole
from test_purpose import bored_block, fitting, plates, m4, round_face, shaft


def texts(doc, de=False, bodies=None):
    return [t for p in S.pages(doc, bodies, de) for t in p.texts()]


def rows(doc, de=False, bodies=None):
    return [r for p in S.pages(doc, bodies, de)[:1] for r in p.meta["holes"]]


class Bores(DesignTest):
    def test_through_blind_counterbore_and_shaft(self):
        _, b = box(self.doc, 60, 30, 10)
        extrude(self.doc, sketch(self.doc, circle(10, 15, 3)), 10, op="Cut", bodies=[b])  # durch
        sk = sketch(self.doc, circle(30, 15, 2), App.Placement(V(0, 0, 4), App.Rotation()))
        extrude(self.doc, sk, 6, op="Cut", bodies=[b])  # 6 tief von oben
        extrude(self.doc, sketch(self.doc, circle(50, 15, 2.75)), 10, op="Cut", bodies=[b])
        sk = sketch(self.doc, circle(50, 15, 5), App.Placement(V(0, 0, 4.6), App.Rotation()))
        extrude(self.doc, sk, 5.4, op="Cut", bodies=[b])  # Senkung
        found = S.bores(S.world_shape(b))
        holes = sorted((round(f["point"].x, 3), [round(2 * s[0], 3) for s in f["segs"]]) for f in found if f["inner"])
        self.assertEqual(holes, [(10, [6]), (30, [4]), (50, [5.5, 10])])
        w = S.Words(False)
        text = {round(f["point"].x): S.describe(f, S.world_shape(b), w) for f in found}
        self.assertEqual(text[10], "Ø6 through")
        self.assertEqual(text[30], "Ø4 × 6 deep")
        self.assertEqual(text[50], "Ø5.5 through, counterbore Ø10 × 5.4")
        self.assertEqual(S.describe(found[[round(f["point"].x) for f in found].index(30)], S.world_shape(b),
                                    S.Words(True)), "Ø4 × 6 tief")

    def test_inner_fillet_is_no_hole(self):
        # L-Winkel mit gerundeter Innenecke: ein Viertelzylinder ist keine Bohrung
        _, b = box(self.doc, 30, 20, 5)
        sk = sketch(self.doc, rect(0, 0, 5, 20), App.Placement(V(0, 0, 5), App.Rotation()))
        extrude(self.doc, sk, 20, op="Join", bodies=[b])
        inner = edge_where(b, lambda p: abs(p.x - 5) < 1e-6 and abs(p.z - 5) < 1e-6)
        dress(self.doc, "Design::Fillet", b, [inner], Size=3)
        self.assertNoErrors()
        self.assertEqual([f for f in S.bores(S.world_shape(b)) if f["inner"]], [])
        self.assertEqual(rows(self.doc), [])

    def test_countersink_from_the_cone(self):
        b = box(self.doc, 30, 30, 10, at=(-15, -15))[1]
        hole(self.doc, b, [(0, 0)], 10, Standard="ISO metric", Size="M4x0.7", Kind="Clearance hole",
             HoleType="Countersink", ThroughAll=True)
        found = [f for f in S.bores(S.world_shape(b)) if f["inner"]]
        self.assertEqual(len(found), 1)
        self.assertEqual(len(found[0]["cones"]), 1)
        f = found[0]
        f.pop("hole", None)
        self.assertIn("countersink Ø", S.describe(f, S.world_shape(b), S.Words(False)))


class Annotations(DesignTest):
    def test_tapped_and_clearance_holes_from_the_hole_step(self):
        b = box(self.doc, 40, 20, 10, at=(-20, -10))[1]
        hole(self.doc, b, [(-10, 0)], 10, Standard="ISO metric", Size="M5x0.8", Kind="Tapped hole", Depth=8)
        hole(self.doc, b, [(10, 0)], 10, Standard="ISO metric", Size="M5x0.8", Kind="Clearance hole",
             HoleType="Counterbore", Screw="ISO 4762", ThroughAll=True)
        self.assertNoErrors()
        got = {r[0]: r[3] for r in rows(self.doc)}
        self.assertIn("M5 thread × 8 deep", got.values())
        cb = [t for t in got.values() if t.startswith("Ø5.5 through (clearance M5 medium), counterbore Ø")]
        self.assertEqual(len(cb), 1, got)
        de = [r[3] for r in rows(self.doc, de=True)]
        self.assertIn("M5 Gewinde × 8 tief", de)

    def test_hole_positions_from_the_lower_left_corner_of_the_top_view(self):
        b = box(self.doc, 40, 20, 10, at=(-20, -10))[1]
        hole(self.doc, b, [(-10, 0), (10, 5)], 10, Diameter=4, ThroughAll=True)
        got = sorted(r[:3] for r in rows(self.doc))
        self.assertEqual(got, [("A1", "10", "10"), ("A2", "30", "15")])

    def test_same_holes_share_a_letter(self):
        b = box(self.doc, 40, 20, 10, at=(-20, -10))[1]
        hole(self.doc, b, [(-10, 0), (0, 0)], 10, Diameter=4, ThroughAll=True)
        hole(self.doc, b, [(10, 0)], 10, Diameter=6, ThroughAll=True)
        ids = sorted(r[0] for r in rows(self.doc))
        self.assertEqual(ids, ["A1", "A2", "B1"])

    def test_screw_here_top_and_bottom(self):
        up, low = plates(self.doc)
        m4(up)
        self.assertNoErrors()
        top = [r[3] for r in rows(self.doc, bodies=[up])]
        self.assertEqual(len(top), 1)
        self.assertTrue(top[0].startswith("Ø4.5 through, for ISO 4762 M4, counterbore Ø8"), top)
        bottom = [r[3] for r in rows(self.doc, bodies=[low])]
        self.assertEqual(len(bottom), 1)
        self.assertTrue(bottom[0].startswith("M4 thread × "), bottom)

    def test_iso_fit_on_hole_and_shaft(self):
        hole_body = bored_block(self.doc, 10, 10)
        pin = shaft(self.doc, 10, 30, -10)
        fitting(self.doc, [(hole_body, round_face(hole_body)), (pin, round_face(pin))], Fit="H7/g6")
        self.assertNoErrors()
        h = [r[3] for r in rows(self.doc, bodies=[hole_body])]
        self.assertEqual(h, ["Ø20 H7 through (play +7 … +41 µm)"])
        p = [r[3] for p_ in S.pages(self.doc, [pin], False) for r in p_.meta["holes"]]
        self.assertEqual(p, ["Ø20 g6 (play +7 … +41 µm)"])

    def test_fit_on_a_hole_step_is_named(self):
        b = box(self.doc, 40, 20, 10, at=(-20, -10))[1]
        hole(self.doc, b, [(-10, 0), (10, 0)], 10, Diameter=4, ThroughAll=True)
        face = [i for i, f in enumerate(b.Shape.Faces, 1) if f.Surface.TypeId == "Part::GeomCylinder"
                and f.Surface.Center.x < 0][0]
        fitting(self.doc, [(b, "Face%d" % face)], Fit="3D print normal", Clearance=0.2)
        self.assertNoErrors()
        got = sorted(r[3] for r in rows(self.doc))
        self.assertEqual(got, ["Ø4 through", "Ø4 through (print play normal, 0.2 mm)"])

    def test_external_thread_is_listed(self):
        pin = shaft(self.doc, 4, 20)
        dress(self.doc, "Design::Thread", pin, [round_face(pin)])
        self.assertNoErrors()
        got = [r[3] for p in S.pages(self.doc, [pin], False) for r in p.meta["holes"]]
        self.assertEqual(len(got), 1, got)
        self.assertTrue(got[0].startswith("M8 external thread, L "), got)

    def test_moved_component_holes_in_world(self):
        comp = Design.newComponent(Design.root(self.doc))
        sk = sketch(self.doc, rect(0, 0, 20, 20) + circle(5, 5, 2), component=comp)
        faces = profiles(sk).Shape.Faces
        plate = max(range(len(faces)), key=lambda i: faces[i].Area)
        extrude(self.doc, sk, 5, faces=["Face%d" % (plate + 1)])
        comp.Placement = App.Placement(V(100, 50, 0), App.Rotation(V(0, 0, 1), 90))
        self.doc.recompute()
        got = rows(self.doc)
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0][3], "Ø4 through")
        self.assertEqual(got[0][1:3], ("15", "5"))  # gedreht: Loch bei (−5, 5) relativ, Ecke unten links (−20, 0)


class Paper(DesignTest):
    def test_small_part_on_a4_enlarged(self):
        box(self.doc, 20, 10, 5)
        page = S.pages(self.doc, de=False)[0]
        self.assertEqual(page.meta["paper"], "A4")
        self.assertGreater(page.meta["scale"], 1)
        self.assertEqual((page.width, page.height), (297.0, 210.0))

    def test_big_part_on_a3(self):
        box(self.doc, 300, 200, 100)
        page = S.pages(self.doc, de=False)[0]
        self.assertEqual(page.meta["paper"], "A3")
        self.assertLess(page.meta["scale"], 1)

    def test_main_dimensions_are_written(self):
        box(self.doc, 40, 25, 12)
        t = texts(self.doc)
        for value in ("40", "25", "12"):
            self.assertIn(value, t)

    def test_views_are_to_scale_and_do_not_overlap(self):
        box(self.doc, 40, 25, 12)
        page = S.pages(self.doc, de=False)[0]
        s = page.meta["scale"]
        vis = [pts for kind, st, pts in [i[:3] for i in page.items if i[0] == "line"] if st == "visible"]
        xs = [x for pts in vis for x, _ in pts if x < page.width - S.FRAME - S.RIGHT]
        # Vorderansicht + Seitenansicht nebeneinander: 40 + 25 breit, ein Abstand dazwischen
        self.assertAlmostEqual(max(xs) - min(xs), (40 + 25) * s + S.GAP, places=3)

    def test_title_block(self):
        box(self.doc, 40, 25, 12)
        t = texts(self.doc, de=True)
        for word in ("Benennung", "Werkstoff", "Maßstab", "ISO 2768-m", "Blatt 1/1", "Methode 1 (ISO 5456-2)"):
            self.assertIn(word, t)

    def test_standard_parts_and_screws_get_no_sheet(self):
        up, low = plates(self.doc)
        m4(up)
        names = [b.Label for b in S.drawing_bodies(self.doc)]
        self.assertEqual(len(names), 2, names)

    def test_many_holes_continue_on_a_second_sheet(self):
        b = box(self.doc, 200, 20, 5)[1]
        hole(self.doc, b, [(5 + 4.9 * i, 10) for i in range(40)], 5, Diameter=2, ThroughAll=True)
        result = S.pages(self.doc, de=False)
        self.assertEqual(len(result), 2)
        self.assertIn("Sheet 2/2", result[1].texts())
        self.assertEqual(sum(1 for p in result for t in p.texts() if re.fullmatch(r"A\d+", t)), 80)  # Kennung + Zeile

    def test_drawing_changes_nothing(self):
        b = box(self.doc, 40, 20, 10, at=(-20, -10))[1]
        hole(self.doc, b, [(0, 0)], 10, Diameter=4, ThroughAll=True)
        before = [o.Name for o in self.doc.Objects]
        S.pages(self.doc)
        self.assertEqual([o.Name for o in self.doc.Objects], before)
        self.assertFalse([o.Name for o in self.doc.Objects if "Touched" in o.State])


class Files(DesignTest):
    def test_pdf_is_well_formed(self):
        b = box(self.doc, 40, 20, 10, at=(-20, -10))[1]
        hole(self.doc, b, [(0, 0)], 10, Diameter=4, ThroughAll=True)
        path = os.path.join(tempfile.mkdtemp(), "sheet.pdf")
        self.assertEqual(S.write(self.doc, path, de=True), [path])
        data = open(path, "rb").read()
        self.assertTrue(data.startswith(b"%PDF-1.4"))
        self.assertTrue(data.rstrip().endswith(b"%%EOF"))
        xref = int(data.rsplit(b"startxref", 1)[1].split()[0])
        self.assertTrue(data[xref:].startswith(b"xref"))
        entries = data[xref:].split(b"\n")[3:]
        count = int(data[xref:].split(b"\n")[1].split()[1])
        for i, line in enumerate(entries[:count - 1], 1):  # jeder Eintrag zeigt auf sein Objekt
            offset = int(line.split()[0])
            self.assertTrue(data[offset:].startswith(b"%d 0 obj" % i), i)
        self.assertIn(b"/Count 1", data)
        self.assertIn("Ø4 durch".encode("cp1252"), data)

    def test_dxf_has_layers_lines_and_cad_symbols(self):
        b = box(self.doc, 40, 20, 10, at=(-20, -10))[1]
        hole(self.doc, b, [(0, 0)], 10, Diameter=4, ThroughAll=True)
        path = os.path.join(tempfile.mkdtemp(), "sheet.dxf")
        self.assertEqual(S.write(self.doc, path, de=False), [path])
        text = open(path, encoding="cp1252").read()
        lines = text.splitlines()
        self.assertEqual(lines[-1], "EOF")
        self.assertIn("ENTITIES", lines)
        for layer in ("VISIBLE", "HIDDEN", "CENTER", "DIMENSIONS", "TEXT"):
            self.assertIn(layer, lines)
        self.assertGreater(lines.count("LINE"), 30)
        self.assertIn("%%c4 through", lines)

    def test_no_body_is_an_error(self):
        with self.assertRaises(ValueError):
            S.write(self.doc, os.path.join(tempfile.mkdtemp(), "x.pdf"))


if __name__ == "__main__":
    unittest.main()
