# SPDX-License-Identifier: LGPL-2.1-or-later
"""B11 Stempel: ein Schraubdom (Skizze auf der Deckfläche, Extrudieren, Rundung oben) als Gruppe speichern und in
einem anderen Design auf die Deckfläche und auf eine Seitenfläche setzen: gleiches Volumen dazu, Mitte am Klickpunkt,
Rundung ohne Warnung, Gruppe in der Timeline, bleibt nach Speichern. Was (noch) kein Stempel sein kann, sagt warum."""
import os
import tempfile

import DesignStamp as S
from design import *


def on_face(doc, body, face, geos_at):
    """Skizze auf face, Geometrie an globalen Punkten: geos_at(local) bekommt die Umrechnung global → Skizze"""
    sk = sketch(doc, [], support=(body, face))
    for g in geos_at(lambda p: sk.Placement.inverse().multVec(p)):
        sk.addGeometry(g)
    doc.recompute()
    return sk


def boss(doc, body, at, r=4, h=8, fillet=1):
    """Schraubdom auf der Deckfläche, Mitte at (global), oben gerundet; Rückgabe: [Skizze, Extrudieren, Rundung]"""
    sk = on_face(doc, body, top_face(body), lambda loc: circle(loc(at).x, loc(at).y, r))
    f, _ = extrude(doc, sk, h, op="Join", bodies=[body])
    top = at.z + h
    edge = edge_where(body, lambda c: abs(c.z - top) < 1e-6 and abs(c.x - at.x) < 1e-6)
    fil = dress(doc, "Design::Fillet", body, [edge], Size=fillet)
    return [sk, f, fil]


class Stamp(DesignTest):
    def source(self):
        _, a = box(self.doc, 60, 40, 5)
        plate = a.Shape.Volume
        steps = boss(self.doc, a, V(20, 20, 5))
        self.assertTrue(Design.setTimelineGroup(steps, "Boss"))
        self.assertEqual(errors(self.doc), [])
        return a, a.Shape.Volume - plate

    def folder(self):
        return os.path.join(tempfile.mkdtemp(), "Stamps")

    def test_boss_on_another_design(self):
        _, gain = self.source()
        path = S.save(self.doc, "Boss", self.folder(), de=False)
        self.assertEqual(App.ActiveDocument, self.doc)  # das versteckte Öffnen nahm einem sonst das Design weg
        self.assertEqual(S.stamps(os.path.dirname(path)), [("Boss", path)])
        other = new_doc("Other")
        _, b = box(other, 80, 50, 10)
        plain = b.Shape.Volume
        made = S.insert(other, path, b, top_face(b), V(50, 25, 10))
        self.assertEqual(App.ActiveDocument, other)
        self.assertEqual(errors(other), [])
        self.assertAlmostEqual(b.Shape.Volume - plain, gain, delta=1e-6 * gain)
        self.assertEqual(made[2].Warning, "")  # die Rundung fand ihre Kante, ohne zu raten
        bore = [f for f in b.Shape.Faces if f.Surface.TypeId == "Part::GeomCylinder"]
        self.assertTrue(bore)
        self.assertAlmostEqual(bore[0].Surface.Center.x, 50, places=6)  # Mitte am Klickpunkt
        self.assertAlmostEqual(bore[0].Surface.Center.y, 25, places=6)
        self.assertAlmostEqual(b.Shape.BoundBox.ZMax, 18, places=6)
        self.assertEqual([Design.timelineGroup(o) for o in made], ["Boss"] * 3)
        again = S.insert(other, path, b, top_face(b), V(15, 15, 10))  # zweimal: zweite Gruppe
        self.assertEqual(Design.timelineGroup(again[0]), "Boss 2")
        self.assertAlmostEqual(b.Shape.Volume - plain, 2 * gain, delta=1e-6 * gain)
        vol, name = b.Shape.Volume, b.Name
        other = save_and_reload(other)
        other.recompute()
        self.assertAlmostEqual(other.getObject(name).Shape.Volume, vol, delta=1e-6 * vol)
        App.closeDocument(other.Name)

    def test_on_a_side_face(self):
        _, gain = self.source()
        path = S.save(self.doc, "Boss", self.folder())
        other = new_doc("Side")
        _, b = box(other, 30, 30, 30)
        plain = b.Shape.Volume
        side = face_where(b, lambda c, f: abs(c.x - 30) < 1e-6)
        made = S.insert(other, path, b, side, V(30, 15, 15))
        self.assertEqual(errors(other), [])
        self.assertAlmostEqual(b.Shape.Volume - plain, gain, delta=1e-6 * gain)
        self.assertAlmostEqual(b.Shape.BoundBox.XMax, 38, places=6)  # zeigt nach außen, 8 mm hoch
        self.assertEqual(made[2].Warning, "")
        App.closeDocument(other.Name)

    def test_vent_grille_cuts_through(self):
        _, a = box(self.doc, 60, 40, 3)
        plate = a.Shape.Volume
        sk = on_face(self.doc, a, top_face(a), lambda loc: [g for k in range(3) for g in rect(
            loc(V(10 + 8 * k, 10, 3)).x, loc(V(10 + 8 * k, 10, 3)).y, loc(V(14 + 8 * k, 30, 3)).x, loc(V(14 + 8 * k, 30, 3)).y)])
        f, _ = extrude(self.doc, sk, 3, op="Cut", bodies=[a], Reversed=True)
        cut = plate - a.Shape.Volume
        self.assertAlmostEqual(cut, 3 * 4 * 20 * 3, places=6)
        Design.setTimelineGroup([sk, f], "Vent")
        path = S.save(self.doc, "Vent", self.folder())
        other = new_doc("Lid")
        _, b = box(other, 100, 60, 3)
        plain = b.Shape.Volume
        S.insert(other, path, b, top_face(b), V(70, 30, 3))
        self.assertEqual(errors(other), [])
        self.assertAlmostEqual(plain - b.Shape.Volume, cut, places=6)
        holes = [e for e in b.Shape.Faces if abs(e.normalAt(0, 0).x) > 0.99 and 30 < e.CenterOfMass.x < 100]
        self.assertTrue(all(56 < h.CenterOfMass.x < 84 for h in holes), [h.CenterOfMass for h in holes])  # um 70 herum
        App.closeDocument(other.Name)

    def test_a_stamp_that_makes_its_own_body(self):
        _, a = box(self.doc, 60, 40, 5)
        sk = on_face(self.doc, a, top_face(a), lambda loc: circle(loc(V(30, 20, 5)).x, loc(V(30, 20, 5)).y, 3))
        f, peg = extrude(self.doc, sk, 6)  # neuer Körper, steht auf der Fläche
        fil = dress(self.doc, "Design::Chamfer", peg, [edge_where(peg, lambda c: abs(c.z - 11) < 1e-6)], Size=0.5)
        Design.setTimelineGroup([sk, f, fil], "Peg")
        path = S.save(self.doc, "Peg", self.folder())
        other = new_doc("Pegs")
        _, b = box(other, 40, 40, 10)
        plain = b.Shape.Volume
        made = S.insert(other, path, b, top_face(b), V(20, 20, 10))
        self.assertEqual(errors(other), [])
        self.assertAlmostEqual(b.Shape.Volume, plain, places=6)  # der Grundkörper bleibt
        new = [o for o in other.Objects if o.TypeId == "Design::Body" and o != b]
        self.assertEqual(len(new), 1)
        self.assertAlmostEqual(new[0].Shape.Volume, peg.Shape.Volume, places=6)
        self.assertAlmostEqual(new[0].Shape.BoundBox.ZMin, 10, places=6)
        self.assertEqual(made[2].Warning, "")
        App.closeDocument(other.Name)

    def test_the_stamp_file_stands_alone(self):
        self.source()
        path = S.save(self.doc, "Boss", self.folder())
        d = App.openDocument(path, True)
        try:
            names = sorted(o.TypeId for o in d.Objects)
            self.assertEqual(names, ["Design::Extrude", "Design::Fillet", "Sketcher::SketchObject"])
            for o in d.Objects:  # keine Verweise auf etwas außerhalb
                self.assertTrue(all(x in d.Objects for x in o.OutList), (o.Name, [x.Name for x in o.OutList]))
        finally:
            App.closeDocument(d.Name)
        self.assertEqual(errors(self.doc), [])  # das Original blieb, wie es war

    def test_what_is_no_stamp_says_why(self):
        _, a = box(self.doc, 60, 40, 5)
        loose = sketch(self.doc, circle(10, 10, 3))  # auf der XY-Ebene, nicht auf einer Fläche
        f, _ = extrude(self.doc, loose, 3, op="Join", bodies=[a])
        Design.setTimelineGroup([loose, f], "Loose")
        with self.assertRaisesRegex(ValueError, "flat face"):
            S.save(self.doc, "Loose", self.folder())
        steps = boss(self.doc, a, V(40, 20, 5))
        sh = feature(self.doc, "Design::Shell", Size=1)
        sh.Label = "Hollow"
        Design.attachToBodies(sh, [a])
        self.assertTrue(Design.setTimelineGroup(steps + [sh], "Mixed"))
        with self.assertRaisesRegex(ValueError, "Hollow cannot go into a stamp"):
            S.save(self.doc, "Mixed", self.folder())
