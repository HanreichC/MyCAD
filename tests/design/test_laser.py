# SPDX-License-Identifier: LGPL-2.1-or-later
"""E17 Laser: welche Körper aus einer flachen Platte geschnitten werden können, und der DXF-Export, der sie flach aufs
Blatt legt und um die halbe Schnittbreite vergrößert (Löcher enger)"""
import os
import tempfile

import DesignLaser
from design import *


def dxf(path):
    """Linien, Kreise und Bögen einer DXF-Datei (R12, Gruppencode/Wert-Paare)"""
    with open(path) as f:
        rows = [line.strip() for line in f]
    pairs = list(zip(rows[::2], rows[1::2]))
    out, cur = [], None
    for code, value in pairs:
        if code == "0":
            cur = {"type": value}
            out.append(cur)
        elif cur is not None:
            cur[code] = value
    return [e for e in out if e["type"] in ("LINE", "CIRCLE", "ARC")]


def extent(entities):
    xs, ys = [], []
    for e in entities:
        if e["type"] == "LINE":
            xs += [float(e["10"]), float(e["11"])]
            ys += [float(e["20"]), float(e["21"])]
        else:
            r = float(e["40"])
            xs += [float(e["10"]) - r, float(e["10"]) + r]
            ys += [float(e["20"]) - r, float(e["20"]) + r]
    return min(xs), min(ys), max(xs), max(ys)


class Settings:
    """Laser-Einstellungen für die Dauer eines with-Blocks"""

    def __init__(self, **values):
        self.values = values

    def __enter__(self):
        self.grp = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD")
        self.old = {k: self.grp.GetFloat(k, -1) for k in self.values}
        for k, v in self.values.items():
            self.grp.SetFloat(k, v)

    def __exit__(self, *_):
        for k, v in self.old.items():
            self.grp.RemFloat(k) if v == -1 else self.grp.SetFloat(k, v)


class Laser(DesignTest):
    def plate(self, x=60, y=40, t=3, at=(0, 0)):
        return box(self.doc, x, y, t, at)[1]

    def cut(self, body, geos, z, depth):
        sk = sketch(self.doc, geos, App.Placement(V(0, 0, z), App.Rotation()))
        extrude(self.doc, sk, depth, op="Cut", bodies=[body])

    def out(self):
        d = tempfile.mkdtemp()
        return os.path.join(d, "parts.dxf")

    def test_process_laser_is_saved(self):
        Design.setProcess(self.doc, "Laser")
        self.doc = save_and_reload(self.doc)
        self.assertEqual(Design.process(self.doc), "Laser")

    def test_plate_with_a_hole_is_a_plate(self):
        b = self.plate()
        self.cut(b, circle(30, 20, 5), 0, 3)
        face, t = Design.plate(b.Shape.Solids[0])
        self.assertAlmostEqual(t, 3, places=6)
        self.assertAlmostEqual(face.Area, 60 * 40 - math.pi * 25, places=3)
        self.assertEqual(Design.laserCheck(b), {"plates": [3.0], "flat": True})

    def test_disc_and_tall_block_are_plates(self):
        """ein Zylinder ist eine runde Platte; ein Klotz liegt auf seiner größten Fläche"""
        sk = sketch(self.doc, circle(0, 0, 15))
        _, disc = extrude(self.doc, sk, 4)
        self.assertAlmostEqual(Design.plate(disc.Shape.Solids[0])[1], 4, places=6)
        block = self.plate(20, 50, 20, at=(100, 0))
        face, t = Design.plate(block.Shape.Solids[0])
        self.assertAlmostEqual(t, 20, places=6)
        self.assertAlmostEqual(face.Area, 50 * 20, places=6)

    def test_pocket_chamfer_and_step_are_not_plates(self):
        pocket = self.plate()
        self.cut(pocket, rect(10, 10, 30, 30), 1.5, 1.5)
        self.assertIsNone(Design.plate(pocket.Shape.Solids[0]))
        self.assertEqual(Design.laserCheck(pocket), {"plates": [], "flat": False})
        chamfered = self.plate(at=(100, 0))
        dress(self.doc, "Design::Chamfer", chamfered, [edge_where(chamfered, lambda p: abs(p.z - 3) < 1e-6
                                                                  and abs(p.y - 0) < 1e-6)], Size=1)
        self.assertIsNone(Design.plate(chamfered.Shape.Solids[0]))

    def test_export_grows_outlines_and_shrinks_holes_by_half_the_kerf(self):
        b = self.plate()
        self.cut(b, circle(30, 20, 5), 0, 3)
        with Settings(LaserKerf=0.2):
            files, skipped = DesignLaser.write(self.doc, self.out())
        self.assertEqual(skipped, [])
        self.assertEqual(len(files), 1)
        path, t, n = files[0]
        self.assertEqual((t, n), (3.0, 1))
        e = dxf(path)
        circles = [x for x in e if x["type"] == "CIRCLE"]
        self.assertEqual(len(circles), 1)
        self.assertAlmostEqual(float(circles[0]["40"]), 4.9, places=4)  # Loch enger
        x0, y0, x1, y1 = extent(e)
        self.assertAlmostEqual(x1 - x0, 60.2, places=3)  # Kontur größer
        self.assertAlmostEqual(y1 - y0, 40.2, places=3)
        self.assertAlmostEqual(x0, DesignLaser.GAP, places=3)  # am Rand des Blatts
        self.assertEqual(len([x for x in e if x["type"] == "ARC"]), 4)  # runde Ecken des Strahls

    def test_gear_plate_with_kerf(self):
        """ein Zahnrad als Platte: die BSpline-Flanken werden zum Linienzug versetzt (am Original hing makeOffset2D
        minutenlang, Fuzz 15, Seed 19); die Kontur wächst rundum um die halbe Schnittbreite"""
        f = feature(self.doc, "Design::Primitive", Type="Spur Gear", Module=1.5, Teeth=20, Height=3)
        b = new_body(f)
        self.doc.recompute()
        (_, _, face), = DesignLaser.parts([b], kerf=0.15)[0]
        plain, _ = Design.plate(b.Shape.Solids[0])
        # Kontur größer, Bohrung enger: im Mittel rundum 0,075 mm mehr (der Linienzug liegt bis 0,01 mm innen)
        self.assertAlmostEqual((face.Area - plain.Area) / plain.Length, 0.075, delta=0.01)
        self.assertTrue(face.isValid())

    def test_not_flat_bodies_are_left_out(self):
        self.plate()
        pocket = self.plate(at=(100, 0))
        self.cut(pocket, rect(110, 10, 130, 30), 1.5, 1.5)
        files, skipped = DesignLaser.write(self.doc, self.out())
        self.assertEqual([n for _, _, n in files], [1])
        self.assertEqual(skipped, [pocket.Label])

    def test_no_plate_is_an_error(self):
        pocket = self.plate()
        self.cut(pocket, rect(10, 10, 30, 30), 1.5, 1.5)
        with self.assertRaisesRegex(ValueError, "no flat plate"):
            DesignLaser.write(self.doc, self.out())

    def test_one_file_per_thickness_and_sheet(self):
        for i in range(3):
            self.plate(100, 80, 3, at=(0, 100 * i))
        self.plate(100, 80, 6, at=(200, 0))
        path = self.out()
        with Settings(SheetWidth=230, SheetHeight=100, LaserKerf=0):
            files, _ = DesignLaser.write(self.doc, path)
        stem = path[:-4]
        # 230 breit: zwei Platten nebeneinander (5 + 100 + 5 + 100 + 5 = 215), eine Reihe je Blatt
        self.assertEqual([(os.path.basename(f), t, n) for f, t, n in files],
                         [(os.path.basename(stem) + "-3mm.dxf", 3.0, 2), (os.path.basename(stem) + "-3mm-2.dxf", 3.0, 1),
                          (os.path.basename(stem) + "-6mm.dxf", 6.0, 1)])
        self.assertTrue(all(os.path.exists(f) for f, _, _ in files))

    def test_layout_rows_and_sheets(self):
        """25 Platten 100 × 80 auf 600 × 400: 5 je Reihe, 4 Reihen je Blatt, also 20 und 5"""
        items = [("p%d" % i, Part.Face(Part.makePolygon([V(0, 0, 0), V(100, 0, 0), V(100, 80, 0), V(0, 80, 0), V(0, 0, 0)])))
                 for i in range(25)]
        sheets = DesignLaser.layout(items, 600, 400)
        self.assertEqual([len(s) for s in sheets], [20, 5])
        for sheet in sheets:
            for (_, a), (_, b) in [(p, q) for i, p in enumerate(sheet) for q in sheet[i + 1:]]:
                self.assertAlmostEqual(a.common(b).Area, 0, places=6)  # nichts überlappt
            self.assertTrue(all(f.BoundBox.XMax <= 600 - DesignLaser.GAP + 1e-6 and f.BoundBox.YMax <= 400 - DesignLaser.GAP + 1e-6
                                for _, f in sheet))

    def test_plate_larger_than_the_sheet(self):
        self.plate(700, 40, 3)
        with self.assertRaisesRegex(ValueError, "larger than the laser sheet"):
            DesignLaser.write(self.doc, self.out())

    def block(self, x0, y0, z0, x1, y1, z1):
        sk = sketch(self.doc, rect(x0, y0, x1, y1), App.Placement(V(0, 0, z0), App.Rotation()))
        return extrude(self.doc, sk, z1 - z0)[1]

    def assertBoxIntact(self, plates, union):
        """kein Material verloren oder doppelt, keine Platte steckt in einer anderen, jede bleibt eine Platte"""
        self.assertNoErrors()
        shapes = [p.Shape for p in plates]
        self.assertAlmostEqual(shapes[0].fuse(shapes[1:]).Volume, union, places=3)
        self.assertAlmostEqual(sum(s.Volume for s in shapes), union, places=3)
        for i, a in enumerate(shapes):
            self.assertEqual(len(a.Solids), 1)
            self.assertIsNotNone(Design.plate(a.Solids[0]), plates[i].Label)
            for b in shapes[i + 1:]:
                self.assertAlmostEqual(a.common(b).Volume, 0, places=4)

    def test_finger_joint_where_plates_overlap(self):
        """Boden 100 × 60 × 3 und Wand 100 × 3 × 40 überlappen 100 × 3 × 3: 9 Zinken, 5 für den Boden, 4 für die Wand"""
        bottom = self.block(0, 0, 0, 100, 60, 3)
        wall = self.block(0, 0, 0, 100, 3, 40)
        f = Design.fingerJoints([bottom, wall])
        self.assertNoErrors()
        self.assertEqual(f.TypeId, "Design::FingerJoint")
        self.assertAlmostEqual(bottom.Shape.Volume, 18000 - 900 + 5 * 100, places=3)
        self.assertAlmostEqual(wall.Shape.Volume, 12000 - 900 + 4 * 100, places=3)
        self.assertBoxIntact([bottom, wall], 18000 + 12000 - 900)
        f.FingerWidth = 30  # 100 / 30 → 3 Zinken: zwei für den Boden
        self.doc.recompute()
        self.assertAlmostEqual(bottom.Shape.Volume, 18000 - 900 + 2 * 300, places=3)

    def test_finger_joint_where_a_wall_stands_on_the_bottom(self):
        """stumpf: die Wand steht auf dem Boden; die Zinken der Wand greifen in den Boden"""
        bottom = self.block(0, 0, 0, 100, 60, 3)
        wall = self.block(0, 0, 3, 100, 3, 40)
        Design.fingerJoints([bottom, wall])
        self.assertAlmostEqual(bottom.Shape.Volume, 18000 - 900 + 5 * 100, places=3)
        self.assertAlmostEqual(wall.Shape.Volume, 100 * 3 * 37 + 4 * 100, places=3)
        self.assertAlmostEqual(wall.Shape.BoundBox.ZMin, 0, places=6)  # reicht jetzt bis unten
        self.assertBoxIntact([bottom, wall], 18000 + 11100)

    def test_open_box_of_five_plates(self):
        """Boden und vier Wände, an den Ecken überlappend: jede Ecke mit drei Platten gehört danach genau einer"""
        plates = [self.block(0, 0, 0, 100, 60, 3), self.block(0, 0, 0, 100, 3, 40), self.block(0, 57, 0, 100, 60, 40),
                  self.block(0, 0, 0, 3, 60, 40), self.block(97, 0, 0, 100, 60, 40)]
        union = plates[0].Shape.fuse([p.Shape for p in plates[1:]]).Volume
        f = Design.fingerJoints(plates)
        self.assertEqual(len(f.Bodies), 5)
        self.assertBoxIntact(plates, union)
        files, skipped = DesignLaser.write(self.doc, self.out())
        self.assertEqual((sum(n for _, _, n in files), skipped), (5, []))  # alle fünf auf dem Blatt

    def test_closed_box_of_six_plates_away_from_the_origin(self):
        """mit Deckel, weit weg vom Ursprung (die Zinken lagen anfangs um den Ursprung und verfehlten ferne Stöße)"""
        x, y = 300, -200
        plates = [self.block(x, y, 0, x + 100, y + 60, 3), self.block(x, y, 37, x + 100, y + 60, 40),
                  self.block(x, y, 0, x + 100, y + 3, 40), self.block(x, y + 57, 0, x + 100, y + 60, 40),
                  self.block(x, y, 0, x + 3, y + 60, 40), self.block(x + 97, y, 0, x + 100, y + 60, 40)]
        union = plates[0].Shape.fuse([p.Shape for p in plates[1:]]).Volume
        Design.fingerJoints(plates)
        self.assertBoxIntact(plates, union)

    def test_finger_joints_need_plates_that_meet(self):
        a = self.block(0, 0, 0, 100, 60, 3)
        b = self.block(0, 0, 10, 100, 60, 13)  # parallel darüber
        f = Design.fingerJoints([a, b])
        self.assertIn("do not meet", f.getStatusString())
        c = self.block(200, 0, 0, 300, 60, 3)
        pocket = self.block(200, 0, 0, 300, 3, 40)
        self.cut(pocket, rect(210, 0, 230, 2), 20, 5)  # Tasche in der Wand: keine Platte mehr
        f = Design.fingerJoints([c, pocket])
        self.assertIn("not flat", f.getStatusString())

    def test_standing_plate_lies_flat(self):
        """eine senkrecht stehende Platte (Seitenwand eines Kastens) liegt im DXF flach, die lange Seite waagrecht"""
        sk = sketch(self.doc, rect(0, 0, 3, 50), App.Placement(V(0, 0, 0), App.Rotation()))
        _, wall = extrude(self.doc, sk, 30)
        with Settings(LaserKerf=0):
            files, _ = DesignLaser.write(self.doc, self.out())
        x0, y0, x1, y1 = extent(dxf(files[0][0]))
        self.assertAlmostEqual(x1 - x0, 50, places=4)
        self.assertAlmostEqual(y1 - y0, 30, places=4)

    def slices(self, body, **props):
        """wie Scheiben für den Laser in der Oberfläche: ein neuer Körper aus Platten"""
        f = feature(self.doc, "Design::Slices", Design.componentOf(body))
        copy = self.doc.addObject("Design::Body", "Body")
        self.doc.getObject("Bodies").addObject(copy)
        copy.Tip = f
        f.SourceBodies = [body]
        f.SourceFeatures = [body.Tip]
        f.Bodies = [copy]
        for k, v in props.items():
            setattr(f, k, v)
        self.doc.recompute()
        return f, copy

    def assertPlates(self, body, count, thickness):
        """lauter getrennte Platten der Dicke thickness"""
        self.assertNoErrors()
        solids = body.Shape.Solids
        self.assertEqual(len(solids), count)
        for i, a in enumerate(solids):
            _, t = Design.plate(a)
            self.assertAlmostEqual(t, thickness, places=4)
            for b in solids[i + 1:]:
                self.assertAlmostEqual(a.common(b).Volume, 0, places=4)

    def test_stacked_slices_cover_the_body(self):
        """40 × 30 × 10 in 3-mm-Lagen: 4 Lagen mittig um die Höhe, die äußeren ragen je 1 mm über"""
        _, body = box(self.doc, 40, 30, 10)
        f, layers = self.slices(body, Thickness=3)
        self.assertEqual(f.TypeId, "Design::Slices")
        self.assertPlates(layers, 4, 3)
        self.assertAlmostEqual(layers.Shape.Volume, 4 * 40 * 30 * 3, places=3)
        self.assertAlmostEqual(layers.Shape.BoundBox.ZMin, -1, places=6)
        f.Thickness = 5  # genau zwei Lagen, kein Überstand
        self.doc.recompute()
        self.assertPlates(layers, 2, 5)
        self.assertAlmostEqual(layers.Shape.Volume, body.Shape.Volume, places=3)
        files, _ = DesignLaser.write(self.doc, self.out(), [layers])
        self.assertEqual(sum(n for _, _, n in files), 2)
        # Scheiben aus diesen zwei Lagen in 10/3 mm: die mittlere Ebene liegt genau auf der Fuge, eine Platte, nicht
        # zwei übereinander (Fuzz 15, Seed 22)
        _, again = self.slices(layers, Thickness=10 / 3)
        self.assertPlates(again, 3, 10 / 3)

    def test_stacked_slices_keep_holes_and_islands(self):
        """ein Loch bleibt in jeder Lage ein Loch; zwei getrennte Teile einer Lage werden zwei Platten"""
        _, body = box(self.doc, 60, 20, 6)
        self.cut(body, rect(25, -1, 35, 21), 0, 6)  # durchgeschnitten: zwei Klötze
        self.cut(body, circle(10, 10, 3), 0, 6)
        _, layers = self.slices(body, Thickness=3)
        self.assertPlates(layers, 4, 3)
        self.assertAlmostEqual(layers.Shape.Volume, body.Shape.Volume, places=3)

    def test_interlocked_slices_slot_together(self):
        """100 × 60 × 40 alle 20 mm: 5 Scheiben quer, 3 längs, 15 Kreuzungen; jede Scheibe gibt an jeder Kreuzung die
        halbe Höhe her (quer oben, längs unten), so stecken sie ohne Überlappung zusammen"""
        _, body = box(self.doc, 100, 60, 40)
        f, grid = self.slices(body, Method="Interlocked", Thickness=3, Spacing=20)
        self.assertPlates(grid, 8, 3)
        across = [s for s in grid.Shape.Solids if s.BoundBox.XLength < 4]
        self.assertEqual(len(across), 5)
        for s in across:
            self.assertAlmostEqual(s.Volume, 3 * 60 * 40 - 3 * 3 * 3 * 20, places=3)
            self.assertAlmostEqual(s.BoundBox.ZMax, 40, places=6)  # Stege zwischen den Schlitzen reichen bis oben
        self.assertAlmostEqual(grid.Shape.Volume, 5 * 7200 + 3 * 12000 - 15 * 360, places=3)
        files, _ = DesignLaser.write(self.doc, self.out(), [grid])
        self.assertEqual(sum(n for _, _, n in files), 8)

    def test_slices_refuse_bad_values(self):
        _, body = box(self.doc, 100, 60, 40)
        f, _ = self.slices(body, Method="Interlocked", Thickness=3, Spacing=5)
        self.assertIn("twice the sheet thickness", f.getStatusString())
        f.Method = "Stacked"
        f.Thickness = 0.05
        self.doc.recompute()
        self.assertIn("at least 0.1 mm", f.getStatusString())
        sk = sketch(self.doc, rect(0, 0, 10, 10))
        _, tall = extrude(self.doc, sk, 50)
        g, _ = self.slices(tall, Thickness=0.1)
        self.assertIn("more than 400", g.getStatusString())

    def test_slices_follow_the_body(self):
        """wird der Körper später geändert, ändern sich die Scheiben mit"""
        ext, body = box(self.doc, 40, 30, 9)
        _, layers = self.slices(body, Thickness=3)
        self.assertEqual(len(layers.Shape.Solids), 3)
        ext.Distance = 12
        self.doc.recompute()
        self.assertPlates(layers, 4, 3)

    def test_layer_on_a_pocket_floor_stays_one_plate(self):
        """Block 20 hoch, 7 Lagen: die mittlere liegt genau auf dem Taschenboden bei 10 und blieb in zwei Platten
        (Boden der Tasche und Rahmen), die aneinanderstießen"""
        _, body = box(self.doc, 60, 40, 20)
        self.cut(body, rect(15, 10, 45, 30), 10, 10)
        _, layers = self.slices(body, Thickness=3)
        self.assertPlates(layers, 7, 3)
        self.assertEqual(sorted(round(s.Volume) for s in layers.Shape.Solids), [5400] * 3 + [7200] * 4)

    def test_thick_narrow_slice_with_a_slot_is_a_plate(self):
        """Fuzz 14, Seed 10: eine gesteckte Scheibe 7 dick und nur 10 breit, mit Schlitz von oben; ihre Seite (7 × 17)
        ist größer als der Deckel (U-Form), die Platten-Erkennung nahm nur die größte Fläche und nannte sie nicht flach"""
        _, body = box(self.doc, 20, 10, 17)
        _, grid = self.slices(body, Method="Interlocked", Thickness=7, Spacing=14)
        self.assertPlates(grid, 2, 7)
        self.assertEqual(Design.laserCheck(grid)["flat"], True)

    def test_small_pieces_of_a_layer_are_plates(self):
        """Fuzz 14, Seed 4: Lagen eines Zahnrads zerfallen in kleine Stücke, schmaler als das Blatt dick ist; sie sind
        trotzdem Platten. Eine Platte mit gefaster Längskante bleibt keine (60 dick quer dazu)"""
        _, body = box(self.doc, 3.4, 1.4, 2.2)
        self.assertAlmostEqual(Design.plate(body.Shape.Solids[0])[1], 1.4, places=6)  # liegt auf der größten Fläche
        sk = sketch(self.doc, [Part.LineSegment(V(10, 0, 0), V(13.4, 0, 0)), Part.LineSegment(V(13.4, 0, 0), V(12, 1.4, 0)),
                               Part.LineSegment(V(12, 1.4, 0), V(10, 1.4, 0)), Part.LineSegment(V(10, 1.4, 0), V(10, 0, 0))])
        _, tooth = extrude(self.doc, sk, 2.2)  # Trapez: nur von oben eine Platte, 2,2 dick bei 1,4 Breite
        self.assertAlmostEqual(Design.plate(tooth.Shape.Solids[0])[1], 2.2, places=6)

    def test_interlocked_ring_around_a_bore(self):
        """Fuzz 14, Seed 5: Ring um eine Bohrung, je eine Scheibe quer und längs durch die Mitte; ihre Kreuzung
        zerfällt in Stücke neben der Bohrung, die Schlitze gingen nur halb durch die Platte (nicht mehr flach)"""
        _, ring = extrude(self.doc, sketch(self.doc, circle(0, 0, 13)), 6)
        self.cut(ring, circle(0, 0, 2.5), 0, 6)
        _, grid = self.slices(ring, Method="Interlocked", Thickness=7.5, Spacing=21.8)
        self.assertPlates(grid, 4, 7.5)
