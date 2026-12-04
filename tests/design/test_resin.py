# SPDX-License-Identifier: LGPL-2.1-or-later
"""E17 Harz: die Harzansicht zeigt geschlossene Hohlräume (das Harz bleibt drin, der Unterdruck reißt den Druck ab) und
Wände unter der Grenze für Harz; "Ablauflöcher setzen" bohrt vom Boden jedes Hohlraums nach unten hinaus"""
import math

from design import *

R = 1.75  # halber Ablaufloch-Durchmesser (Vorgabe 3,5 mm)


class Settings:
    """MyCAD-Einstellungen für die Dauer eines with-Blocks"""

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


class Resin(DesignTest):
    def hollow_box(self, x=60, y=40, z=30, wall=2):
        """Quader, innen hohl (Wandstärke ohne geöffnete Fläche): ein geschlossener Hohlraum"""
        ext, b = box(self.doc, x, y, z)
        dress(self.doc, "Design::Shell", b, [], Size=wall)
        return ext, b

    def test_process_resin_is_saved(self):
        Design.setProcess(self.doc, "Resin")
        self.doc = save_and_reload(self.doc)
        self.assertEqual(Design.process(self.doc), "Resin")

    def test_closed_hollow_gets_two_drain_holes(self):
        """60 × 40 × 30, Wand 2: ein Hohlraum; zwei Löcher Ø3,5 ein Viertel von den Enden der langen Seite durch den
        2 mm dicken Boden"""
        _, b = self.hollow_box()
        self.assertEqual(Design.resinCheck(b)["hollows"], 1)
        before = b.Shape.Volume
        f = Design.drainHollows(b)
        self.assertNoErrors()
        self.assertEqual(f.TypeId, "Design::DrainHoles")
        self.assertEqual(Design.resinCheck(b)["hollows"], 0)
        self.assertAlmostEqual(before - b.Shape.Volume, 2 * math.pi * R * R * 2, places=2)
        for x in (16, 44):  # Hohlraum 2..58: bei einem und drei Vierteln
            self.assertFalse(b.Shape.isInside(V(x, 20, 1), 1e-6, True), x)
        self.assertTrue(b.Shape.isInside(V(30, 20, 1), 1e-6, True))  # dazwischen bleibt der Boden

    def test_small_hollow_gets_one_hole(self):
        _, b = self.hollow_box(12, 12, 12)
        before = b.Shape.Volume
        Design.drainHollows(b)
        self.assertNoErrors()
        self.assertAlmostEqual(before - b.Shape.Volume, math.pi * R * R * 2, places=2)
        self.assertFalse(b.Shape.isInside(V(6, 6, 1), 1e-6, True))

    def test_ring_hollow_around_a_bore(self):
        """Quader mit Bohrung Ø16 mittig, ausgehöhlt: der Hohlraum ist ein Ring, seine Mitte liegt in der Bohrung.
        Ein Loch an der tiefsten Stelle der Wand (vorher: "kein geschlossener Hohlraum", Fuzz 15, Seeds 16 und 21)"""
        _, b = box(self.doc, 40, 40, 20)
        sk = sketch(self.doc, circle(20, 20, 8), App.Placement(V(0, 0, 0), App.Rotation()))
        extrude(self.doc, sk, 20, op="Cut", bodies=[b])
        dress(self.doc, "Design::Shell", b, [], Size=2)
        self.assertEqual(Design.resinCheck(b)["hollows"], 1)
        before = b.Shape.Volume
        f = Design.drainHollows(b)
        self.assertNoErrors()
        self.assertEqual(Design.resinCheck(b)["hollows"], 0)
        self.assertAlmostEqual(before - b.Shape.Volume, math.pi * R * R * 2, delta=0.5)  # durch den 2-mm-Boden
        self.assertFalse(f.getStatusString() and "Invalid" in f.State)

    def test_hollowing_a_bevel_gear_gives_up_in_time(self):
        """eine geschlossene Wand im Kegelrad: OCCT rechnete über eine Minute und stürzte dann ab, bei jedem
        Neuberechnen wieder (Fuzz 15, Seed 20); jetzt nach 10 s eine Meldung"""
        import time
        import DesignGears as G
        G.lay_bevel(self.doc, 1.0, module=1.0, de=False)
        self.doc.recompute()
        b = [o for o in self.doc.Objects if o.TypeId == "Design::Body" and o.Shape.Solids][-1]
        t = time.time()
        f = dress(self.doc, "Design::Shell", b, [], Size=1.5)
        self.assertLess(time.time() - t, 20)
        if "Invalid" in f.State:  # ein schnellerer Rechner schafft es vielleicht
            self.assertIn("after 10 s", f.getStatusString())

    def test_holes_go_against_the_print_direction(self):
        """liegt das Teil auf der Seite (oben = +X), laufen die Löcher zur Seite x = 0 hinaus"""
        _, b = self.hollow_box()
        Design.setPrintUp(self.doc, V(1, 0, 0))
        Design.drainHollows(b)
        self.assertNoErrors()
        self.assertEqual(Design.resinCheck(b)["hollows"], 0)
        bottom = [f for f in b.Shape.Faces if f.Surface.TypeId == "Part::GeomPlane" and abs(f.CenterOfMass.x) < 1e-6]
        self.assertEqual(len(bottom), 1)
        self.assertEqual(len(bottom[0].Wires), 3)  # Außenrand und zwei Löcher
        for y in (11, 29):  # Hohlraum y 2..38 ist die längere Seite quer zu oben: bei einem und drei Vierteln
            self.assertFalse(b.Shape.isInside(V(1, y, 15), 1e-6, True), y)

    def test_drain_holes_follow_the_body(self):
        ext, b = self.hollow_box()
        f = Design.drainHollows(b)
        ext.Distance = 50
        self.doc.recompute()
        self.assertNoErrors()
        self.assertEqual(Design.resinCheck(b)["hollows"], 0)
        f.Diameter = 6
        self.doc.recompute()
        self.assertNoErrors()
        f.Diameter = 0.2
        self.doc.recompute()
        self.assertIn("at least 0.5 mm", f.getStatusString())

    def test_open_or_solid_bodies_need_no_drain(self):
        _, solid = box(self.doc, 20, 20, 20)
        self.assertEqual(Design.resinCheck(solid)["hollows"], 0)
        self.assertIsNone(Design.drainHollows(solid))
        _, cup = box(self.doc, 30, 30, 20, at=(100, 0))
        dress(self.doc, "Design::Shell", cup, [top_face(cup)], Size=2)
        self.assertEqual(Design.resinCheck(cup)["hollows"], 0)

    def test_thin_walls_use_the_resin_limit(self):
        """eine Wand von 0,5 mm ist für FDM zu dünn (0,8), für Harz erst unter der Grenze aus den Einstellungen"""
        _, cup = box(self.doc, 30, 30, 20)
        dress(self.doc, "Design::Shell", cup, [top_face(cup)], Size=0.5)
        with Settings(ResinWall=0.6):
            self.assertGreater(Design.resinCheck(cup)["thin"], 0)
        with Settings(ResinWall=0.4):
            self.assertEqual(Design.resinCheck(cup)["thin"], 0)
