# SPDX-License-Identifier: LGPL-2.1-or-later
"""B9 Biegegelenke: Filmscharnier und Festkörpergelenk mit Dehnungsprüfung je Filament (wie der Schnapphaken), dazu
Biegeschnitte für den Laser, deren Musterlänge aus Biegeradius und Winkel folgt"""
import math

from design import *


def part(doc, kind, **props):
    f = feature(doc, "Design::Primitive", Type=kind, **props)
    b = new_body(f)
    doc.recompute()
    return f, b


class Filament:
    """Filament der Druckschätzung für die Dauer eines with-Blocks"""

    def __init__(self, name):
        self.name = name

    def __enter__(self):
        self.grp = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD")
        self.old = self.grp.GetString("EstimateMaterial", "PLA")
        self.grp.SetString("EstimateMaterial", self.name)

    def __exit__(self, *_):
        self.grp.SetString("EstimateMaterial", self.old)


HINGE = dict(Length=30, Width=15, Height=2, Thickness=0.5, BendLength=3, BendAngle=180)
FLEXURE = dict(Length=6, Width=10, Height=8, Thickness=0.8, BendLength=10, BendAngle=15)


class Flex(DesignTest):
    def test_living_hinge_is_two_leaves_on_a_film(self):
        f, b = part(self.doc, "Living Hinge", **HINGE)
        self.assertNotIn("Invalid", f.State)
        self.assertTrue(b.Shape.isValid())
        self.assertEqual(len(b.Shape.Solids), 1)  # ein Teil, das man faltet
        self.assertVolume(b, 2 * 30 * 15 * 2 + 30 * 3 * 0.5)
        bb = b.Shape.BoundBox
        self.assertAlmostEqual(bb.XLength, 30, places=6)
        self.assertAlmostEqual(bb.YLength, 2 * 15 + 3, places=6)
        self.assertAlmostEqual(bb.ZMin, 0, places=6)  # der Film liegt auf dem Bett
        middle = b.Shape.common(Part.makeBox(40, 2, 10, V(-20, -1, -1)))
        self.assertAlmostEqual(middle.BoundBox.ZMax, 0.5, places=6)
        self.assertAlmostEqual(middle.Volume, 30 * 2 * 0.5, places=6)

    def test_living_hinge_warns_per_filament(self):
        """ε = t·θ/(2g): 0,5 · π / 6 = 26 %; PLA hält 2,5 %, PP 25 %, TPU 50 %"""
        f, b = part(self.doc, "Living Hinge", **HINGE)
        self.assertIn("may break", f.Warning)  # PLA ist voreingestellt
        self.assertTrue(b.Shape.isValid())  # trotzdem gebaut
        self.assertTrue(any("BendLength\t31.5" in fix for fix in f.Fixes), f.Fixes)  # 0,5·π/2/0,025 = 31,4 → 31,5
        with Filament("PP"):
            f.touch()
            self.doc.recompute()
            self.assertIn("may break", f.Warning)  # 26,2 % knapp über 25 %
            self.assertTrue(any("BendLength\t3.2" in fix for fix in f.Fixes), f.Fixes)
            f.BendLength = 3.2
            self.doc.recompute()
            self.assertEqual(f.Warning, "")
        with Filament("TPU"):
            f.BendLength = 3
            self.doc.recompute()
            self.assertEqual(f.Warning, "")

    def test_flexure_is_an_upright_blade(self):
        f, b = part(self.doc, "Flexure", **FLEXURE)
        self.assertNotIn("Invalid", f.State)
        self.assertEqual(len(b.Shape.Solids), 1)
        self.assertVolume(b, 2 * 6 * 10 * 8 + 0.8 * 10 * 8)
        blade = b.Shape.common(Part.makeBox(20, 2, 20, V(-10, -1, -1)))
        self.assertAlmostEqual(blade.BoundBox.XLength, 0.8, places=6)
        self.assertAlmostEqual(blade.BoundBox.ZLength, 8, places=6)  # über die ganze Höhe: druckt ohne Stütze
        self.assertEqual(f.Warning, "")  # 0,8 · 15° / 20 = 1,05 %

    def test_flexure_warns_and_suggests_a_longer_blade(self):
        f, _ = part(self.doc, "Flexure", **dict(FLEXURE, BendAngle=60))
        self.assertIn("flexure bends too much", f.Warning)  # 4,2 %
        self.assertTrue(any("BendLength\t16.8" in fix for fix in f.Fixes), f.Fixes)  # 0,8·π/3/2/0,025 = 16,76
        f.BendLength = 16.8
        self.doc.recompute()
        self.assertEqual(f.Warning, "")

    def test_snap_hook_uses_the_filament_too(self):
        f, _ = part(self.doc, "Snap Hook", Length=8, Width=8, Thickness=1.5, Undercut=1)  # 3,5 %
        self.assertIn("may break", f.Warning)
        with Filament("PETG"):  # hält 4 %
            f.touch()
            self.doc.recompute()
            self.assertEqual(f.Warning, "")

    def test_too_thin_parts_are_refused(self):
        f, _ = part(self.doc, "Living Hinge", **dict(HINGE, Thickness=2))  # Film so dick wie die Blätter
        self.assertIn("Invalid", f.State)
        f, _ = part(self.doc, "Flexure", **dict(FLEXURE, BendLength=0))
        self.assertIn("Invalid", f.State)

    def test_only_its_sizes_are_shown(self):
        f, _ = part(self.doc, "Living Hinge", **HINGE)
        for name in ("Length", "Width", "Height", "Thickness", "BendLength", "BendAngle"):
            self.assertNotIn("Hidden", f.getPropertyStatus(name), name)
        for name in ("Radius", "RowSpacing", "Undercut", "Knuckles"):
            self.assertIn("Hidden", f.getPropertyStatus(name), name)
        f.Type = "Kerf Bend"
        for name in ("Width", "Height", "Radius", "BendAngle", "RowSpacing", "Length"):
            self.assertNotIn("Hidden", f.getPropertyStatus(name), name)
        self.assertIn("ReadOnly", f.getPropertyStatus("Length"))  # folgt aus Radius und Winkel
        self.assertIn("Hidden", f.getPropertyStatus("BendLength"))
        f.Type = "Box"
        self.assertNotIn("ReadOnly", f.getPropertyStatus("Length"))
        self.assertIn("Hidden", f.getPropertyStatus("BendAngle"))


class Kerf(DesignTest):
    def plate(self, x=100, y=60, z=3):
        """Platte x × y × z, Mitte im Ursprung"""
        f, b = part(self.doc, "Box", Length=x, Width=y, Height=z)
        return b

    def kerf(self, plate, **props):
        """auf die Oberseite der Platte; Breite, Dicke und Lage nimmt das Muster von dort"""
        f = feature(self.doc, "Design::Primitive", Type="Kerf Bend",
                    **dict(dict(Radius=10, BendAngle=90, RowSpacing=2), **props))
        f.Plane = Design.stableRef(plate, top_face(plate))
        f.Operation = "Cut"
        Design.attachToBodies(f, [plate])
        self.doc.recompute()
        return f

    def test_cuts_a_face_with_a_left_handed_frame(self):
        """Die Deckfläche einer Zykloidscheibe hat ein linkshändiges Achsensystem: die Schlitze entstanden gespiegelt,
        von innen nach außen (negatives Volumen), und der Schnitt ließ nur ihr Inneres übrig („Result would be empty“)"""
        d = feature(self.doc, "Design::Primitive", Type="Cycloid Disc", Teeth=11, Radius=25, PinDiameter=4,
                    Eccentricity=1.1, Height=6, Planets=4, Length=14, Bore=8)
        b = new_body(d)
        self.doc.recompute()
        before = b.Shape.Volume
        f = self.kerf(b, Radius=7, BendAngle=150, RowSpacing=3)
        self.assertNotIn("Invalid", f.State, f.getStatusString())
        self.assertTrue(b.Shape.isValid())
        self.assertTrue(0.8 * before < b.Shape.Volume < before - 100,  # 0,3-mm-Schlitze nehmen wenig
                         "%.1f -> %.1f" % (before, b.Shape.Volume))

    def removed(self, plate, x, y, z):
        return Part.makeBox(x, y, z, V(-x / 2, -y / 2, 0)).cut(plate.Shape)

    def test_pattern_length_follows_the_bend(self):
        f = self.kerf(self.plate())
        self.assertAlmostEqual(f.Length.Value, math.pi / 2 * (10 + 3), places=6)  # Außenbogen
        f.Radius = 20
        self.doc.recompute()
        self.assertAlmostEqual(f.Length.Value, math.pi / 2 * 23, places=6)
        f.BendAngle = 180
        self.assertAlmostEqual(f.Length.Value, math.pi * 23, places=6)

    def test_slits_go_through_and_stay_inside_the_zone(self):
        """11 Reihen (20,4 mm / 2 + 1); volle Reihen 3 × 16 mm, versetzte 9,5 + 16 + 16 + 9,5 (am Rand offen)"""
        b = self.plate()
        f = self.kerf(b)
        self.assertNotIn("Invalid", f.State)
        self.assertAlmostEqual(f.Width.Value, 60, places=6)  # von der Fläche
        self.assertAlmostEqual(f.Height.Value, 3, places=6)  # so dick wie die Platte
        self.assertTrue(b.Shape.isValid())
        self.assertEqual(len(b.Shape.Solids), 1)  # die Stege halten die Platte zusammen
        cut = 6 * 3 * 16 + 5 * (9.5 + 16 + 16 + 9.5)
        self.assertAlmostEqual(b.Shape.Volume, 100 * 60 * 3 - cut * 0.3 * 3, places=6)
        bb = self.removed(b, 100, 60, 3).BoundBox
        self.assertAlmostEqual(bb.ZLength, 3, places=6)  # ganz durch
        self.assertAlmostEqual(bb.XLength, 10 * 2 + 0.3, places=6)  # Reihen über die Musterlänge
        self.assertAlmostEqual(bb.YLength, 60, places=6)  # versetzte Reihen am Rand offen
        self.assertAlmostEqual(bb.Center.x, 0, places=6)  # mittig auf der Fläche
        self.assertAlmostEqual(bb.Center.y, 0, places=6)

    def test_slits_run_across_the_longer_side(self):
        """Streifen 40 × 120 × 4: biegt sich entlang Y, die Schlitze laufen quer (X) über 40 mm"""
        b = self.plate(40, 120, 4)
        f = self.kerf(b)
        self.assertNotIn("Invalid", f.State)
        self.assertAlmostEqual(f.Width.Value, 40, places=6)
        self.assertAlmostEqual(f.Height.Value, 4, places=6)
        bb = self.removed(b, 40, 120, 4).BoundBox
        self.assertAlmostEqual(bb.XLength, 40, places=6)
        rows = int(math.pi / 2 * 14 / 2) + 1
        self.assertAlmostEqual(bb.YLength, (rows - 1) * 2 + 0.3, places=6)

    def test_too_close_rows_are_refused(self):
        f = self.kerf(self.plate(), RowSpacing=0.2)
        self.assertIn("Invalid", f.State)


if __name__ == "__main__":
    unittest.main()
