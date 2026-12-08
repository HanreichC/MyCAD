# SPDX-License-Identifier: LGPL-2.1-or-later
"""F1 Zahnrad-Baukasten: Räder wie Legosteine legen, schieben, einrasten, stapeln; eins drehen dreht alle gekoppelten,
eine Schleife, die gegen sich selbst dreht, klemmt"""
from design import *
import DesignGears as G


def shape(g):
    import DesignSheet
    return DesignSheet.world_shape([b for b in G._bodies(g.comp)][0]) if g.own else g.obj.Shape


def by_name(doc, name):
    return [g for g in G.gears(doc) if g.name == name][0]


class Kit(DesignTest):
    def assertMeshTight(self, a, b):
        """kämmen ohne Überlappung, Zahn in Lücke"""
        a, b = by_name(self.doc, a.Name), by_name(self.doc, b.Name)
        self.assertTrue(G.meshes(a, b))
        self.assertAlmostEqual(G.phase_error(a, b), 0, places=6)
        self.assertLess(shape(a).common(shape(b)).Volume, 0.05)

    def test_frame_of_a_gear(self):
        f = feature(self.doc, "Design::Primitive", Type="Spur Gear", Module=1, Teeth=20, Height=6, PositionX=30,
                    PositionY=5, Rotation=90)
        new_body(f)
        self.doc.recompute()
        g = by_name(self.doc, f.Name)
        self.assertTrue(g.center.isEqual(V(30, 5, 0), 1e-9))
        self.assertTrue(g.axis.isEqual(V(0, 0, 1), 1e-9))
        self.assertTrue(g.tooth.isEqual(V(0, 1, 0), 1e-9))  # erster Zahn um 90° gedreht
        self.assertFalse(g.own)  # liegt in der Wurzel, nicht in eigener Komponente

    def test_second_gear_snaps_next_to_the_first(self):
        a = G.add(self.doc, 20, de=False)
        b = G.add(self.doc, 40, de=False)
        ga, gb = by_name(self.doc, a.Name), by_name(self.doc, b.Name)
        self.assertAlmostEqual(G.distance(ga, gb), 30, places=6)  # 1 · (20 + 40) / 2
        self.assertAlmostEqual(gb.center.z, 0, places=6)
        self.assertEqual(gb.comp.Label, "Gear 40")
        self.assertTrue(gb.own)
        self.assertMeshTight(a, b)
        self.assertNoErrors()

    def test_turning_one_turns_the_other_the_other_way(self):
        a, b = G.add(self.doc, 20, de=False), G.add(self.doc, 40, de=False)
        before = by_name(self.doc, b.Name).tooth
        self.assertTrue(G.turn(self.doc, a.Name, 30))
        after = by_name(self.doc, b.Name).tooth
        self.assertAlmostEqual(math.degrees(G._angle(before, after, V(0, 0, 1))), -15, places=6)
        self.assertMeshTight(a, b)
        for _ in range(37):  # viele kleine Schritte: bleibt im Eingriff
            G.turn(self.doc, b.Name, 7.3)
        self.assertMeshTight(a, b)

    def test_drag_snaps_and_free_drop_lies_on_the_ground(self):
        a, b = G.add(self.doc, 24, de=False), G.add(self.doc, 12, de=False)
        r = G.place(self.doc, b.Name, V(0, 18.7, 0))  # nahe am Achsabstand 18 über a
        self.assertEqual(r["snap"], a.Name)
        self.assertAlmostEqual(r["ratio"], 2)  # das kleine dreht doppelt so schnell
        gb = by_name(self.doc, b.Name)
        self.assertTrue(gb.center.isEqual(V(0, 18, 0), 1e-6))
        self.assertMeshTight(a, b)
        r = G.place(self.doc, b.Name, V(80, 0, 0))
        self.assertEqual(r["snap"], "")
        self.assertTrue(by_name(self.doc, b.Name).center.isEqual(V(80, 0, 0), 1e-6))
        self.assertFalse(G.meshes(by_name(self.doc, a.Name), by_name(self.doc, b.Name)))

    def test_other_module_does_not_snap_and_clashes(self):
        a = G.add(self.doc, 20, module=1, de=False)
        b = G.add(self.doc, 20, module=2, de=False)
        r = G.place(self.doc, b.Name, V(25, 0, 0))
        self.assertEqual(r["snap"], "")
        self.assertEqual(r["clash"], [a.Name])

    def test_stack_turns_with_and_moves_with(self):
        a, b, c = (G.add(self.doc, z, de=False) for z in (20, 40, 16))
        r = G.place(self.doc, c.Name, by_name(self.doc, b.Name).center + V(1, 1, 0))  # auf die Mitte von b
        self.assertEqual(r["stack"], b.Name)
        gb, gc = by_name(self.doc, b.Name), by_name(self.doc, c.Name)
        self.assertTrue(G.stacked(gb, gc))
        self.assertAlmostEqual(gc.center.z, 6, places=6)  # auf b
        ratio, jam = G.train(G.gears(self.doc), by_name(self.doc, a.Name))
        self.assertFalse(jam)
        self.assertAlmostEqual(ratio[c.Name], -0.5)  # dreht wie b
        # ein viertes Rad rastet oben an c ein: zweistufig 20 → 40 = 16 → 32, Gesamt 1 : 4
        d = G.add(self.doc, 32, de=False)
        r = G.place(self.doc, d.Name, by_name(self.doc, c.Name).center + V(0, 25, 0))
        self.assertEqual(r["snap"], c.Name)
        self.assertAlmostEqual(by_name(self.doc, d.Name).center.z, 6, places=6)  # auf der Höhe von c
        ratio, _ = G.train(G.gears(self.doc), by_name(self.doc, a.Name))
        self.assertAlmostEqual(ratio[d.Name], 0.25)
        self.assertIn("1 : 4", G.summary(self.doc, a.Name, de=False))
        # b samt c schieben: c geht mit und bleibt oben
        G.place(self.doc, b.Name, V(-40, -40, 0))
        gb, gc = by_name(self.doc, b.Name), by_name(self.doc, c.Name)
        self.assertTrue(G.stacked(gb, gc))
        self.assertTrue(gc.center.isEqual(V(-40, -40, 6), 1e-6))

    def test_triangle_jams(self):
        a = G.add(self.doc, 20, at=V(0, 0, 0), de=False)
        b = G.add(self.doc, 20, at=V(20, 0, 0), de=False)
        c = G.add(self.doc, 20, at=V(10, 10 * math.sqrt(3), 0), de=False)
        gs = G.gears(self.doc)
        self.assertEqual(len(G.links(gs)), 3)
        before = [g.tooth for g in gs]
        self.assertFalse(G.turn(self.doc, a.Name, 10))
        self.assertEqual([g.tooth for g in G.gears(self.doc)], before)  # nichts dreht
        self.assertIn("jams", G.summary(self.doc, a.Name, de=False))

    def test_a_standard_gear_couples_too(self):
        """Stirnrad aus dem Standardteil (Wurzel, keine eigene Komponente) dreht über seinen Drehwinkel mit"""
        f = feature(self.doc, "Design::Primitive", Type="Spur Gear", Module=1, Teeth=30, Height=6)
        new_body(f)
        self.doc.recompute()
        a = G.add(self.doc, 20, de=False)
        G.place(self.doc, a.Name, V(25.4, 0, 0))
        self.assertMeshTight(f, a)
        G.turn(self.doc, a.Name, 12)
        self.doc.recompute()
        self.assertAlmostEqual(f.Rotation.Value, -8, places=6)
        self.assertMeshTight(f, a)
        with self.assertRaises(ValueError):
            G.place(self.doc, f.Name, V(50, 0, 0))

    def test_speeds_and_texts(self):
        a, b = G.add(self.doc, 20, de=False), G.add(self.doc, 60, de=False)
        rpm, jam = G.speeds(self.doc, a.Name, 90)
        self.assertFalse(jam)
        self.assertAlmostEqual(rpm[b.Name], -30)
        self.assertEqual(G.speed_text(rpm[b.Name], de=True), "↺ 30 U/min")
        self.assertEqual(G.speed_text(90, de=False), "↻ 90 rpm")
        self.assertEqual(G.ratio_text(1 / 3, de=False), "1 : 3")
        self.assertEqual(G.ratio_text(2.5, de=True), "2,5 : 1")
        self.assertEqual(G.summary(self.doc, b.Name, de=False), "1 gear turns with it · 3 : 1")
        self.assertTrue(G.step(self.doc, a.Name, 60, 0.5))  # eine halbe Sekunde mit 60 U/min: halbe Umdrehung
        self.assertMeshTight(a, b)

    def test_turned_from_outside_takes_the_train_along(self):
        """ein Drehgelenk dreht ein Rad (hier seine Komponente von Hand, wie Joint::execute): follow nimmt die Kette mit"""
        a, b = G.add(self.doc, 20, de=False), G.add(self.doc, 40, de=False)
        before = G.teeth(self.doc)
        ga = by_name(self.doc, a.Name)
        ga.comp.Placement = App.Placement(V(), App.Rotation(V(0, 0, 1), 24), ga.center).multiply(ga.comp.Placement)
        self.assertTrue(G.follow(self.doc, before))
        self.assertAlmostEqual(math.degrees(G._angle(before[b.Name][0], by_name(self.doc, b.Name).tooth, V(0, 0, 1))), -12,
                               places=6)
        self.assertMeshTight(a, b)
        self.assertTrue(G.follow(self.doc, G.teeth(self.doc)))  # nichts gedreht: nichts passiert

    def test_bore(self):
        self.assertEqual(G.bore_for(1, 20), 5)
        self.assertEqual(G.bore_for(0.5, 12), 2.5)
        self.assertEqual(G.bore_for(1, 12), 5)

    def test_remove_leaves_nothing_behind(self):
        count = len(self.doc.Objects)
        a = G.add(self.doc, 20, de=False)
        G.remove(self.doc, a.Name)
        self.assertEqual(len(self.doc.Objects), count)
        self.assertEqual(G.gears(self.doc), [])

    def test_saved_and_reloaded_still_mesh(self):
        a, b = G.add(self.doc, 20, de=False), G.add(self.doc, 36, de=False)
        G.turn(self.doc, a.Name, 17)
        names = a.Name, b.Name
        self.doc = save_and_reload(self.doc)
        ga, gb = (by_name(self.doc, n) for n in names)
        self.assertTrue(G.meshes(ga, gb))
        self.assertAlmostEqual(G.phase_error(ga, gb), 0, places=6)


class RackAndRing(DesignTest):
    """F3: Zahnstange und Hohlrad, als Schritt und als Steine im Baukasten"""

    def assertTight(self, a, b):
        a, b = by_name(self.doc, a.Name), by_name(self.doc, b.Name)
        self.assertTrue(G.meshes(a, b), "%s and %s do not mesh" % (a.name, b.name))
        self.assertAlmostEqual(G.phase_error(a, b), 0, places=6)
        self.assertLess(shape(a).common(shape(b)).Volume, 0.05)

    def test_shapes(self):
        f = feature(self.doc, "Design::Primitive", Type="Gear Rack", Module=1, Teeth=10, Height=6, Back=3)
        b = new_body(f)
        self.doc.recompute()
        bb = b.Shape.optimalBoundingBox()  # die grobe Box umschließt die Kontrollpunkte der Gewindefläche
        self.assertTrue(b.Shape.isValid())
        self.assertAlmostEqual(bb.XLength, 10 * math.pi, places=6)
        self.assertAlmostEqual(bb.YMin, -4.25, places=6)  # Fuß 1,25 m, Rücken 3
        self.assertAlmostEqual(bb.YMax, 1, places=6)      # Kopf m
        self.assertAlmostEqual(bb.ZLength, 6, places=6)
        f2 = feature(self.doc, "Design::Primitive", Type="Ring Gear", Module=1, Teeth=60, Height=6, Back=3)
        b2 = new_body(f2)
        self.doc.recompute()
        self.assertTrue(b2.Shape.isValid())
        self.assertAlmostEqual(b2.Shape.BoundBox.XLength, 2 * (30 + 1.25 + 3), places=4)
        radii = [round(x.Surface.Radius, 4) for x in b2.Shape.Faces if x.Surface.TypeId == "Part::GeomCylinder"]
        self.assertEqual(radii.count(29.0), 60)  # Köpfe der Zähne innen
        self.assertIn(34.25, radii)              # Kranz außen
        self.assertEqual(Design.partName(f2), "")

    def test_pinion_in_a_ring(self):
        r = G.add(self.doc, 60, kind="ring", de=False)
        p = G.add(self.doc, 20, de=False)  # liegt erst in der Mitte
        res = G.place(self.doc, p.Name, V(19.2, 1, 0))
        self.assertEqual(res["snap"], r.Name)
        self.assertAlmostEqual(G.distance(by_name(self.doc, r.Name), by_name(self.doc, p.Name)), 20, places=6)
        self.assertTight(r, p)
        before = by_name(self.doc, r.Name).tooth
        self.assertTrue(G.turn(self.doc, p.Name, 30))
        self.assertAlmostEqual(math.degrees(G._angle(before, by_name(self.doc, r.Name).tooth, V(0, 0, 1))), 10, places=6)
        self.assertTight(r, p)
        self.assertEqual(G.interference(self.doc, p.Name), [])
        self.assertEqual(G.place_text(res, de=False), ("Snaps in · 3 : 1", False))

    def test_ring_laid_around_the_last_gear(self):
        p = G.add(self.doc, 16, de=False)
        r = G.add(self.doc, 60, kind="ring", de=False)
        self.assertTight(p, r)
        self.assertEqual(by_name(self.doc, r.Name).comp.Label, "Ring Gear 60")

    def test_gear_on_a_rack(self):
        g = G.add(self.doc, 20, de=False)
        k = G.add(self.doc, 20, kind="rack", de=False)  # mittig darunter
        self.assertTight(g, k)
        x0 = by_name(self.doc, k.Name).center
        self.assertTrue(G.turn(self.doc, g.Name, 36))  # links herum: unten läuft der Zahn nach +X
        self.assertAlmostEqual((by_name(self.doc, k.Name).center - x0).x, 10 * math.radians(36), places=6)
        self.assertTight(g, k)
        t0 = by_name(self.doc, g.Name).tooth
        self.assertTrue(G.turn(self.doc, k.Name, -10))  # die Stange schieben dreht das Rad
        self.assertAlmostEqual(math.degrees(G._angle(t0, by_name(self.doc, g.Name).tooth, V(0, 0, 1))),
                               -math.degrees(1.0), places=6)
        self.assertTight(g, k)
        self.assertEqual(G.interference(self.doc, g.Name), [])

    def test_rack_dragged_to_a_gear_snaps(self):
        g = G.add(self.doc, 20, de=False)
        k = G.add(self.doc, 20, kind="rack", at=V(-60, -60, 0), de=False)
        res = G.place(self.doc, k.Name, V(-10, -10.6, 0))
        self.assertEqual(res["snap"], g.Name)
        self.assertIsNone(res["ratio"])
        self.assertEqual(G.place_text(res, de=False), ("Snaps in", False))
        self.assertTight(g, k)

    def test_two_meshing_gears_on_one_rack_jam(self):
        a = G.add(self.doc, 20, at=V(0, 0, 0), de=False)
        b = G.add(self.doc, 20, de=False)
        G.add(self.doc, 20, kind="rack", de=False)
        self.assertEqual(len(G.links(G.gears(self.doc))), 3)
        self.assertFalse(G.turn(self.doc, a.Name, 10))

    def test_speed_force_and_play_at_the_rack(self):
        g = G.add(self.doc, 20, de=False)
        k = G.add(self.doc, 20, kind="rack", de=False)
        out = G.loads(self.doc, g.Name, 60, torque=1.0)
        self.assertAlmostEqual(out[k.Name][0], -60 * 360 / 60 * 10 * math.pi / 180, places=6)  # 1 U/s im Uhrzeigersinn
        self.assertAlmostEqual(out[k.Name][1], 1.0 / 0.010 * 0.98, places=6)  # F = M / r
        self.assertAlmostEqual(out[k.Name][2], 0.4, places=9)  # Flankenspiel beider in mm
        self.assertTrue(G.captions(self.doc, g.Name, 60, torque=1.0, de=False)[k.Name].startswith("← 62.83 mm/s · 98 N · "))
        self.assertEqual(G.summary(self.doc, g.Name, de=False), "1 part moves with it")
        self.assertEqual(G.play_text(self.doc, g.Name, de=False), "Play at the output (Rack 20): 0.4 mm")
        self.assertTrue(G.step(self.doc, k.Name, 5, 2))  # die Stange als Antrieb: 5 mm/s


class Helical(DesignTest):
    """F3c: Schräg- und Pfeilverzahnung; die echten, verdrillten Körper überschneiden sich im Eingriff nicht"""

    def assertTight(self, a, b):
        a, b = by_name(self.doc, a.Name), by_name(self.doc, b.Name)
        self.assertTrue(G.meshes(a, b), "%s and %s do not mesh" % (a.name, b.name))
        self.assertAlmostEqual(G.phase_error(a, b), 0, places=6)
        self.assertLess(shape(a).common(shape(b)).Volume, 0.05)

    def test_shapes(self):
        for kind, extra in (("Spur Gear", {}), ("Ring Gear", {"Teeth": 48}), ("Gear Rack", {"Teeth": 10})):
            for herring in (False, True):
                props = dict(Type=kind, Module=1, Height=8, HelixAngle=20, Herringbone=herring, **extra)
                f = feature(self.doc, "Design::Primitive", **props)
                b = new_body(f)
                plain = feature(self.doc, "Design::Primitive", **dict(props, HelixAngle=0))
                bp = new_body(plain)
                self.doc.recompute()
                self.assertNotIn("Invalid", f.State, (kind, herring))
                self.assertTrue(b.Shape.isValid(), (kind, herring))
                self.assertAlmostEqual(b.Shape.BoundBox.ZLength, 8, places=4)
                # verdrillt bleibt das Volumen gleich (die Zahnstange schert nur)
                self.assertAlmostEqual(b.Shape.Volume, bp.Shape.Volume, delta=bp.Shape.Volume * 0.01, msg=(kind, herring))

    def test_tip_chamfer(self):
        """F3e: Köpfe oben und unten 45° angefast, damit der erste Layer (Elefantenfuß) nicht klemmt"""
        f = feature(self.doc, "Design::Primitive", Type="Spur Gear", Module=1, Teeth=20, Height=6, TipChamfer=0.3)
        b = new_body(f)
        plain = feature(self.doc, "Design::Primitive", Type="Spur Gear", Module=1, Teeth=20, Height=6)
        bp = new_body(plain)
        self.doc.recompute()
        self.assertTrue(b.Shape.isValid())
        self.assertAlmostEqual(b.Shape.BoundBox.ZLength, 6, places=6)
        self.assertLess(b.Shape.Volume, bp.Shape.Volume)
        low = max(v.Point.Length for w in b.Shape.slice(V(0, 0, 1), 0.001) for v in w.Vertexes)
        self.assertLess(low, 11 - 0.3 + 0.01)  # unten reicht der Kopf nur bis ra − Fase
        f.TipChamfer = 3.5  # größer als die halbe Dicke
        self.doc.recompute()
        self.assertIn("Invalid", f.State)

    def test_two_helical_gears_snap_with_opposite_hands(self):
        a = G.add(self.doc, 20, height=8, helix=20, de=False)
        b = G.add(self.doc, 30, height=8, helix=20, de=False)
        self.assertAlmostEqual(by_name(self.doc, b.Name).beta, -20)  # die Hand stellt das Einrasten
        self.assertTight(a, b)
        G.turn(self.doc, a.Name, 23)
        self.assertTight(a, b)
        self.assertEqual(G.interference(self.doc, a.Name), [])

    def test_herringbone_pair_and_ring_and_rack(self):
        a = G.add(self.doc, 16, height=8, helix=25, herringbone=True, de=False)
        b = G.add(self.doc, 24, height=8, helix=25, herringbone=True, de=False)
        self.assertTight(a, b)
        r = G.add(self.doc, 60, height=8, helix=25, herringbone=True, kind="ring", de=False)  # ums letzte Rad
        self.assertAlmostEqual(by_name(self.doc, r.Name).beta, by_name(self.doc, b.Name).beta)  # innen: gleiche Hand
        self.assertTight(b, r)

    def test_helical_rack(self):
        g = G.add(self.doc, 20, height=8, helix=20, de=False)
        k = G.add(self.doc, 20, height=8, helix=20, kind="rack", de=False)
        self.assertTight(g, k)
        G.turn(self.doc, k.Name, 7.5)
        self.assertTight(g, k)

    def test_straight_and_helical_do_not_snap(self):
        a = G.add(self.doc, 20, de=False)
        b = G.add(self.doc, 20, helix=20, de=False)  # nichts Passendes: daneben, nicht hinein
        self.assertFalse(G.meshes(by_name(self.doc, a.Name), by_name(self.doc, b.Name)))
        res = G.place(self.doc, b.Name, V(20.3, 0, 0))
        self.assertEqual(res["snap"], "")


class Belts(DesignTest):
    """F3b: GT2-Riemenscheiben; ein Riemen koppelt gleichsinnig, der Abstand rastet auf ganze Riemenzähne"""

    def belts(self):
        return [(a.name, b.name) for a, b in G.belted(G.gears(self.doc))]

    def test_pulley_shape(self):
        f = feature(self.doc, "Design::Primitive", Type="GT2 Pulley", Teeth=20, Height=7, Bore=5, Flanges=True)
        b = new_body(f)
        self.doc.recompute()
        s = b.Shape
        self.assertTrue(s.isValid())
        od = 20 * 2 / math.pi - 0.508
        self.assertAlmostEqual(s.BoundBox.ZLength, 9, places=6)  # 7 Zähne + 2 × 1 Bordscheibe
        self.assertAlmostEqual(s.BoundBox.XLength, od + 3, places=4)
        grooves = {(round(x.Surface.Center.x, 3), round(x.Surface.Center.y, 3)) for x in s.Faces
                   if x.Surface.TypeId == "Part::GeomCylinder" and abs(x.Surface.Radius - 0.555) < 1e-6}
        self.assertEqual(len(grooves), 20)  # je Rille ein Kreis (die Naht teilt manche in zwei Flächen)
        self.assertEqual(Design.partName(f), "")

    def test_second_pulley_gets_a_belt_on_whole_teeth(self):
        a = G.add(self.doc, 20, kind="pulley", de=False)
        b = G.add(self.doc, 40, kind="pulley", de=False)
        self.assertEqual(self.belts(), [(b.Name, a.Name)])
        ga, gb = by_name(self.doc, a.Name), by_name(self.doc, b.Name)
        teeth = G.belt_length(ga, gb) / G.GT2
        self.assertAlmostEqual(teeth, round(teeth), places=6)
        t0 = gb.tooth
        self.assertTrue(G.turn(self.doc, a.Name, 30))
        self.assertAlmostEqual(math.degrees(G._angle(t0, by_name(self.doc, b.Name).tooth, V(0, 0, 1))), 15, places=6)
        self.assertTrue(G.summary(self.doc, a.Name, de=False).startswith("1 gear turns with it · 1 : 2\nGT2 belt "))
        out = G.loads(self.doc, a.Name, 60, torque=1.0)  # über den Riemen: halbe Drehzahl, doppeltes Moment (Fuzz, 02.12.)
        self.assertAlmostEqual(out[b.Name][0], 30)
        self.assertAlmostEqual(out[b.Name][1], 2 * 0.98)
        self.assertEqual(G.strength(self.doc, a.Name, 1.0), {})  # Scheiben: der Riemen trägt, keine Zahnprüfung
        item = [i for i in G.listing(self.doc) if i["name"] == b.Name][0]
        self.assertGreater(len(item["belt"]), 20)
        self.assertRegex(item["belttext"], r"^GT2 belt [\d.]+ mm · %d teeth$" % round(teeth))

    def test_dragging_keeps_whole_teeth(self):
        a = G.add(self.doc, 20, kind="pulley", de=False)
        b = G.add(self.doc, 20, kind="pulley", de=False)
        res = G.place(self.doc, b.Name, by_name(self.doc, b.Name).center + V(7.3, 2, 0))
        self.assertTrue(res["belt"].startswith("GT2 belt "), res)
        self.assertEqual(G.place_text(res, de=False), (res["belt"], False))
        teeth = G.belt_length(by_name(self.doc, a.Name), by_name(self.doc, b.Name)) / G.GT2
        self.assertAlmostEqual(teeth, round(teeth), places=6)

    def test_belt_on_and_off(self):
        a = G.add(self.doc, 20, kind="pulley", de=False)
        b = G.add(self.doc, 30, kind="pulley", de=False)
        self.assertEqual(G.belt_toggle(self.doc, de=False), "Belt taken off")
        self.assertEqual(self.belts(), [])
        said = G.belt_toggle(self.doc, at=by_name(self.doc, a.Name).center, de=False)
        self.assertTrue(said.startswith("GT2 belt "), said)
        self.assertEqual(self.belts(), [(a.Name, b.Name)])
        self.assertEqual(G.belt_toggle(self.doc, at=V(500, 500, 0), de=False), "Drop the belt on a pulley")

    def test_pulley_on_a_gear_and_removal(self):
        g = G.add(self.doc, 20, de=False)
        p = G.add(self.doc, 20, kind="pulley", de=False)
        G.place(self.doc, p.Name, by_name(self.doc, g.Name).center)  # obendrauf: gleiche Welle
        q = G.add(self.doc, 40, kind="pulley", de=False)
        ratio, jam = G.train(G.gears(self.doc), by_name(self.doc, g.Name))
        self.assertFalse(jam)
        self.assertAlmostEqual(ratio[q.Name], 0.5)
        G.remove(self.doc, p.Name)
        self.assertEqual(self.belts(), [])
        self.assertEqual(getattr(by_name(self.doc, q.Name).obj, "Belt", ""), "")

    def test_belt_survives_save_and_reload(self):
        a = G.add(self.doc, 20, kind="pulley", de=False)
        b = G.add(self.doc, 36, kind="pulley", de=False)
        names = a.Name, b.Name
        self.doc = save_and_reload(self.doc)
        self.assertEqual(self.belts(), [(names[1], names[0])])


class Strength(DesignTest):
    """F7: Hält der Zahn? Zahnfußspannung nach Lewis, Werkstoff aus der Druckschätzung"""

    def setUp(self):
        super().setUp()
        self.p = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD")
        self.was = self.p.GetString("EstimateMaterial", "PLA")
        self.p.SetString("EstimateMaterial", "PLA")

    def tearDown(self):
        self.p.SetString("EstimateMaterial", self.was)
        super().tearDown()

    def test_form_factor(self):
        self.assertAlmostEqual(G.lewis_y(20), 0.322)
        self.assertAlmostEqual(G.lewis_y(25), (0.337 + 0.346) / 2)
        self.assertAlmostEqual(G.lewis_y(8), 0.245)
        self.assertAlmostEqual(G.lewis_y(1000), 0.472)

    def test_stress_and_safety(self):
        a, b = G.add(self.doc, 20, de=False), G.add(self.doc, 40, de=False)
        ga = by_name(self.doc, a.Name)
        self.assertAlmostEqual(G.tooth_stress(ga, 1.0), 100 / (6 * 1 * 0.322), places=6)  # F = 1 N·m / 10 mm
        res = G.strength(self.doc, a.Name, 0.2)
        self.assertAlmostEqual(res[a.Name][1], 25 / (20 / (6 * 0.322)), places=6)
        self.assertGreater(res[b.Name][1], res[a.Name][1])  # das große Rad trägt leichter
        self.assertEqual(G.strength_text(res[a.Name][1], de=False), "✓ 2.42×")
        self.assertTrue(G.captions(self.doc, a.Name, 30, torque=0.2, de=False)[a.Name].endswith("· ✓ 2.42×"))

    def test_advice_when_it_breaks(self):
        a, b = G.add(self.doc, 20, de=False), G.add(self.doc, 40, de=False)
        self.assertEqual(G.advice(self.doc, a.Name, 1.0, de=False),
                         "Weakest gear: Gear 20 ⚠ 0.48× breaks (PLA) · holds with thickness 19 mm or module 2")
        self.assertTrue(G.advice(self.doc, a.Name, 0.1, de=True).startswith("Schwächstes Rad: Gear 20 ✓ "))
        self.p.SetString("EstimateMaterial", "TPU")
        self.assertIn("(TPU)", G.advice(self.doc, a.Name, 0.1, de=False))
        self.assertEqual(G.advice(self.doc, a.Name, 0, de=False), "")


class Everywhere(DesignTest):
    """F8: Zahnräder auf dem Werkstattblatt (Verzahnung, Zahnweite zum Nachmessen), Riemen in der Stückliste"""

    def test_span_width(self):
        import DesignSheet as S
        self.assertEqual(S.span_width(1, 20, 20)[0], 3)
        self.assertAlmostEqual(S.span_width(1, 20, 20)[1], 7.6604, places=3)  # Tabellenwert m 1, z 20
        k, w = S.span_width(2, 40, 20, backlash=0.2)
        self.assertEqual(k, 5)
        self.assertAlmostEqual(w, 2 * math.cos(math.radians(20)) * (math.pi * 4.5 + 40 * (math.tan(math.radians(20))
                                                                                       - math.radians(20)))
                               - 0.2 * math.cos(math.radians(20)), places=9)

    def test_sheet_lists_the_gear(self):
        import DesignSheet as S
        f = G.add(self.doc, 20, de=False)
        g = by_name(self.doc, f.Name)
        body = G._bodies(g.comp)[0]
        pages = S.pages(self.doc, [body], de=False)
        title, rows = pages[0].meta["gears"][0]
        self.assertEqual(title, "Spur gear")
        signs = dict(rows)
        self.assertEqual(signs["m"], "1 mm module")
        self.assertEqual(signs["z"], "20 teeth")
        self.assertEqual(signs["W3"], "%s mm span over 3 teeth (caliper)" % S.Words(False).num(S.span_width(1, 20, 20, 0, f.Backlash.Value)[1]))
        de = dict(S.pages(self.doc, [body], de=True)[0].meta["gears"][0][1])
        self.assertTrue(de["W3"].endswith("Zahnweite über 3 Zähne (Messschieber)"), de["W3"])

    def test_parts_list_counts_the_belt(self):
        a = G.add(self.doc, 20, kind="pulley", de=False)
        b = G.add(self.doc, 40, kind="pulley", de=False)
        teeth = round(G.belt_length(by_name(self.doc, a.Name), by_name(self.doc, b.Name)) / G.GT2)
        parts = Design.partsList(self.doc)
        self.assertEqual(parts.get("GT2 belt closed 6 mm, %d teeth (%d mm)" % (teeth, 2 * teeth)), 1, parts)


class Bevel(DesignTest):
    """F3d: Kegelradpaar im rechten Winkel, gemeinsame Spitze, dreht richtig herum und bleibt Zahn in Lücke"""

    def test_shape(self):
        f = feature(self.doc, "Design::Primitive", Type="Bevel Gear", Module=1, Teeth=20, PitchAngle=45, Height=5, Bore=4)
        b = new_body(f)
        self.doc.recompute()
        self.assertNotIn("Invalid", f.State)
        self.assertTrue(b.Shape.isValid())
        self.assertAlmostEqual(b.Shape.BoundBox.ZLength, 5 * math.cos(math.radians(45)), places=4)
        self.assertAlmostEqual(b.Shape.BoundBox.ZMin, 0, places=6)
        f.Height = 9  # mehr als die halbe Kegellänge (14,1 / 2)
        self.doc.recompute()
        self.assertIn("Invalid", f.State)

    def test_pair_turns_at_a_right_angle(self):
        name, text = G.lay_bevel(self.doc, 0.8, de=False)
        self.assertEqual(text, "Bevel pair 1 : 1.25 · 20 and 25 teeth, 90°")
        a, b = sorted([g for g in G.gears(self.doc) if g.kind == "bevel"], key=lambda g: g.z)
        self.assertAlmostEqual(abs(a.axis.dot(b.axis)), 0, places=9)
        self.assertTrue(G.meshes(a, b))
        self.assertAlmostEqual(G.phase_error(a, b), 0, places=6)
        self.assertLess(shape(a).common(shape(b)).Volume, 0.05)
        ratio, jam = G.train(G.gears(self.doc), a)
        self.assertFalse(jam)
        self.assertAlmostEqual(abs(ratio[b.name]), 0.8, places=9)
        self.assertTrue(G.turn(self.doc, a.name, 25))
        a2, b2 = (by_name(self.doc, g.name) for g in (a, b))
        self.assertAlmostEqual(G.phase_error(a2, b2), 0, places=6)
        self.assertLess(shape(a2).common(shape(b2)).Volume, 0.05)
        self.assertEqual(G.interference(self.doc, a.name), [])
        with self.assertRaises(ValueError):
            G.place(self.doc, a.name, V(50, 0, 0))
        with self.assertRaises(ValueError):  # ungleicher: die genäherten Zähne stießen (siehe bevelGear)
            G.lay_bevel(self.doc, 0.5)

    def test_miter_pair(self):
        """1 : 1, das übliche Winkelgetriebe: dreht gleich schnell, quer"""
        G.lay_bevel(self.doc, 1.0, de=False)
        a, b = [g for g in G.gears(self.doc) if g.kind == "bevel"]
        self.assertAlmostEqual(G.phase_error(a, b), 0, places=6)
        self.assertLess(shape(a).common(shape(b)).Volume, 0.05)
        ratio, _ = G.train(G.gears(self.doc), a)
        self.assertAlmostEqual(abs(ratio[b.name]), 1, places=9)


class Worm(DesignTest):
    """F3d: Schnecke und Rad; eingängig sperrt die Schnecke (das Rad dreht sie nicht)"""

    def test_shape(self):
        f = feature(self.doc, "Design::Primitive", Type="Worm", Module=1, Teeth=1, Radius=5, Length=20, Bore=3)
        b = new_body(f)
        self.doc.recompute()
        self.assertNotIn("Invalid", f.State)
        self.assertTrue(b.Shape.isValid())
        bb = b.Shape.optimalBoundingBox()  # die grobe Box umschließt die Kontrollpunkte der Gewindefläche
        self.assertAlmostEqual(bb.ZLength, 20, places=4)
        self.assertAlmostEqual(bb.XLength, 2 * 6, delta=0.05)  # Kopfkreis r + m
        two = feature(self.doc, "Design::Primitive", Type="Worm", Module=1, Teeth=2, Radius=5, Length=20, Bore=3)
        b2 = new_body(two)
        self.doc.recompute()
        self.assertAlmostEqual(b2.Shape.Volume, b.Shape.Volume, delta=0.5)  # zwei Gänge mit doppelter Steigung: gleich viel

    def test_worm_drives_the_wheel_but_not_back(self):
        name, text = G.lay_worm(self.doc, 1 / 20, de=False)
        self.assertEqual(text, "Worm with 1 start(s) and wheel 20 · 1 : 20 · self-locking: the wheel cannot turn the worm")
        w = by_name(self.doc, name)
        wheel = [g for g in G.gears(self.doc) if g.kind == "spur"][0]
        self.assertTrue(G.meshes(w, wheel))
        self.assertLess(shape(w).common(shape(wheel)).Volume, 0.05)
        ratio, jam = G.train(G.gears(self.doc), w)
        self.assertFalse(jam)
        self.assertAlmostEqual(abs(ratio[wheel.name]), 1 / 20, places=9)
        self.assertTrue(G.turn(self.doc, name, 90))
        self.assertLess(shape(by_name(self.doc, name)).common(shape(by_name(self.doc, wheel.name))).Volume, 0.05)
        self.assertFalse(G.turn(self.doc, wheel.name, 5))  # selbsthemmend
        self.assertEqual(G.summary(self.doc, wheel.name, de=False),
                         "The worm locks: it is self-locking, the wheel cannot turn it")
        self.assertEqual(G.interference(self.doc, name), [])


class Cycloid(DesignTest):
    """F5: Zykloidgetriebe; die Kurbel lässt die Scheibe kreisen, sie dreht langsam zurück und schneidet die Bolzen nie"""

    def test_shapes(self):
        d = feature(self.doc, "Design::Primitive", Type="Cycloid Disc", Teeth=11, Radius=25, PinDiameter=4, Eccentricity=1.1,
                    Height=6, Planets=4, Length=14, Bore=8)
        r = feature(self.doc, "Design::Primitive", Type="Pin Ring", Teeth=11, Radius=25, PinDiameter=4, Height=6, Back=4,
                    Eccentricity=1.1)
        bd, br = new_body(d), new_body(r)
        self.doc.recompute()
        self.assertTrue(bd.Shape.isValid() and br.Shape.isValid())
        self.assertNotIn("Invalid", d.State)
        d.Eccentricity = 3  # R / (e·n) < 1: die Kurve hätte Schleifen
        self.doc.recompute()
        self.assertIn("Invalid", d.State)
        s = feature(self.doc, "Design::Primitive", Type="Eccentric Shaft", Radius=3.6, Eccentricity=1.1, Height=6, Bore=4,
                    Length=8)
        bs = new_body(s)
        self.doc.recompute()
        self.assertTrue(bs.Shape.isValid())
        self.assertAlmostEqual(bs.Shape.Volume, math.pi * (3.6 ** 2 * 6 + 2 ** 2 * 16), delta=0.5)  # Nocken + Stummel
        s.Bore = 5  # 2,5 + 1,1 > 3,6 − 0,3: die Welle ragte aus dem Nocken
        self.doc.recompute()
        self.assertIn("Invalid", s.State)

    def test_crank_turns_the_disc_back(self):
        name, text = G.lay_cycloid(self.doc, 0.1, de=False)
        self.assertTrue(text.startswith("Cycloidal drive 1 : 10 · 11 pins, disc with 10 lobes"), text)
        self.assertTrue(text.endswith("shaft Ø 4 mm"), text)
        gs = G.gears(self.doc)
        ring = [g for g in gs if g.kind == "pinring"][0]
        shaft = [g for g in gs if g.kind == "shaft"][0]
        out = [g for g in gs if g.kind == "carrier"][0]
        self.assertEqual((out.label(), shaft.label()), ("Output Disc", "Eccentric Shaft"))
        start, out0 = by_name(self.doc, name), out

        def clear(after):
            d, o, s = (by_name(self.doc, n) for n in (name, out.name, shaft.name))
            for a, b in ((d, ring), (d, o), (d, s), (o, s), (o, ring)):
                self.assertLess(shape(a).common(shape(b)).Volume, 0.05, "%s / %s after %d°" % (a.kind, b.kind, after))
            return d, o, s
        clear(0)
        turned = 0
        for who, step, crank in ((name, 37, 37), (shaft.name, 90, 90), (out.name, -20, 200)):  # Abtrieb: 1 : 10 zurück
            self.assertTrue(G.turn(self.doc, who, step))
            turned += crank
            d, o, s = clear(turned)
        self.assertAlmostEqual(math.degrees(G._angle(start.tooth, d.tooth, V(0, 0, 1))), -turned / 10, places=6)
        self.assertAlmostEqual(math.degrees(G._angle(out0.tooth, o.tooth, V(0, 0, 1))), -turned / 10, places=6)
        self.assertAlmostEqual(math.degrees(G._angle(shaft.tooth, s.tooth, V(0, 0, 1))) % 360, turned % 360, places=6)
        self.assertAlmostEqual(G.distance(ring, d), start.e, places=6)  # kreist auf dem Kurbelradius
        self.assertEqual(G.summary(self.doc, shaft.name, de=False), "Cycloid: the disc turns 1 : 10 against the crank")
        with self.assertRaises(ValueError):
            G.place(self.doc, shaft.name, V(0, 0, 0))
        self.assertEqual(G.summary(self.doc, name, de=False), "Cycloid: the disc turns 1 : 10 against the crank")
        self.assertEqual(G.advice(self.doc, name, 2.0, de=False), "")  # kein Modul, kein Lewis (GUI: ZeroDivisionError)
        with self.assertRaises(ValueError):
            G.place(self.doc, name, V(0, 0, 0))


class Configurations(DesignTest):
    """F8: Zähnezahlen als Notiz-Parameter; schaltet eine Konfiguration um, rasten die Räder wieder ein"""

    def test_switching_teeth_keeps_the_gears_meshing(self):
        import DesignNotes
        a = G.add(self.doc, 20, de=False)
        b = G.add(self.doc, 40, de=False)
        third = G.add(self.doc, 16, de=False)  # rastet an b ein: die Kette geht mit
        note = self.doc.addObject("Design::Note", "Note")
        note.Text = "Speed: Slow | Fast\nZA = 20 | 30\nZB = 40 | 50"
        Design.syncNoteParameters(note)
        a.setExpression("Teeth", "Parameters.ZA")
        b.setExpression("Teeth", "Parameters.ZB")
        self.doc.recompute()
        by = lambda: {g.name: g for g in G.gears(self.doc)}
        self.assertAlmostEqual(G.distance(by()[a.Name], by()[b.Name]), 30.0, places=6)
        DesignNotes.choose(self.doc, "Speed", "Fast")
        self.assertNoErrors()
        gs = by()
        self.assertEqual((gs[a.Name].z, gs[b.Name].z), (30, 50))
        self.assertAlmostEqual(G.distance(gs[a.Name], gs[b.Name]), 40.0, places=6)
        self.assertTrue(G.meshes(gs[a.Name], gs[b.Name]))
        self.assertTrue(G.meshes(gs[b.Name], gs[third.Name]))  # b ist gewachsen, das dritte Rad folgt
        for p, q in ((a, b), (b, third)):  # Zahn in Lücke, nichts überlappt
            self.assertAlmostEqual(G.phase_error(gs[p.Name], gs[q.Name]), 0, places=4)
            self.assertLess(shape(gs[p.Name]).common(shape(gs[q.Name])).Volume, 0.05)
        self.assertTrue(G.turn(self.doc, a.Name, 10))  # klemmt nicht
        DesignNotes.choose(self.doc, "Speed", "Slow")
        self.assertAlmostEqual(G.distance(by()[a.Name], by()[b.Name]), 30.0, places=6)
        # von Hand verschoben (ohne Baukasten): bleibt, wo es ist, auch nach dem Neuberechnen
        comp = Design.componentOf(third)
        comp.Placement.Base = comp.Placement.Base + V(0, 50, 0)
        far = by()[third.Name].center
        self.doc.recompute()
        self.assertAlmostEqual((by()[third.Name].center - far).Length, 0.0, places=6)


class Labels(DesignTest):
    def test_two_gears_with_the_same_teeth_keep_their_name(self):
        """sonst hieße das zweite „Gear 021“ und sähe aus wie 21 Zähne (02.12.)"""
        a, b = G.add(self.doc, 20, de=False), G.add(self.doc, 20, de=False)
        for f in (a, b):
            g = by_name(self.doc, f.Name)
            self.assertEqual(g.comp.Label, "Gear 20")
            self.assertEqual(G._bodies(g.comp)[0].Label, "Gear 20")
        self.assertFalse(App.ParamGet("User parameter:BaseApp/Preferences/Document").GetBool("DuplicateLabels", False))


class Planetary(DesignTest):
    """F4: Planetengetriebe; Steg mit Zapfen, Planeten wandern mit, festgehaltenes Hohlrad. Ohne numpy wie im AppImage
    und im Flatpak (die bringen es nicht mit; vorher drehte dort nichts mit Steg)"""

    def setUp(self):
        import sys
        super().setUp()
        self.numpy = sys.modules.get("numpy")
        sys.modules["numpy"] = None  # import numpy schlägt fehl

    def tearDown(self):
        import sys
        if self.numpy is None:
            del sys.modules["numpy"]
        else:
            sys.modules["numpy"] = self.numpy
        super().tearDown()

    def parts(self):
        gs = G.gears(self.doc)
        return {k: [g for g in gs if g.kind == k] for k in ("spur", "ring", "carrier")}

    def test_design(self):
        self.assertEqual(G.design_planetary(1 / 5), (12, 18, 48))
        zs, zp, zr = G.design_planetary(1 / 7, planets=4)
        self.assertEqual(zr, zs + 2 * zp)
        self.assertEqual((zs + zr) % 4, 0)
        with self.assertRaises(ValueError):
            G.design_planetary(2.0)

    def test_sun_drives_the_carrier(self):
        sun, text = G.lay_planetary(self.doc, 1 / 5, de=False)
        self.assertEqual(text, "Planetary gear 1 : 5 · sun 12, 3 planets 18, ring 48 · ring held, output at the carrier")
        p = self.parts()
        self.assertEqual((len(p["spur"]), len(p["ring"]), len(p["carrier"])), (4, 1, 1))
        ring, carrier = p["ring"][0], p["carrier"][0]
        self.assertTrue(ring.held)
        planets = [g for g in p["spur"] if g.name != sun]
        self.assertTrue(all(G.carrier_of(g, G.gears(self.doc)) is not None for g in planets))
        ratio, jam = G.train(G.gears(self.doc), by_name(self.doc, sun))
        self.assertFalse(jam)
        self.assertAlmostEqual(ratio[carrier.name], 0.2, places=9)
        self.assertAlmostEqual(ratio[ring.name], 0, places=9)
        before = [g.center for g in planets]
        self.assertTrue(G.turn(self.doc, sun, 90))
        gs = G.gears(self.doc)
        by = {g.name: g for g in gs}
        for g, c0 in zip(planets, before):  # 18° um die Sonne gewandert, noch im Eingriff
            q = by[g.name]
            self.assertAlmostEqual(math.degrees(G._angle(c0 - by[sun].center, q.center - by[sun].center, V(0, 0, 1))), 18,
                                   places=6)
            self.assertAlmostEqual(G.phase_error(by[sun], q), 0, places=6)
            self.assertAlmostEqual(G.phase_error(q, by[ring.name]), 0, places=6)
            self.assertEqual(G.carrier_of(q, gs).name, carrier.name)
        self.assertEqual(G.captions(self.doc, sun, 30, de=False)[ring.name], "held")
        out = G.loads(self.doc, sun, 50, torque=1.0)
        self.assertAlmostEqual(out[carrier.name][0], 10)  # 50 U/min / 5
        self.assertGreater(out[carrier.name][1], 4)       # Moment ×5, abzüglich Verlust

    def test_carrier_drives_the_sun_and_hold_off(self):
        sun, _ = G.lay_planetary(self.doc, 1 / 5, de=False)
        p = self.parts()
        carrier, ring = p["carrier"][0], p["ring"][0]
        ratio, _ = G.train(G.gears(self.doc), by_name(self.doc, carrier.name))
        self.assertAlmostEqual(ratio[sun], 5, places=9)
        self.assertEqual(G.toggle_held(self.doc, ring.Name if hasattr(ring, "Name") else ring.name, de=False),
                         "Ring Gear 48 turns again")
        ratio, jam = G.train(G.gears(self.doc), by_name(self.doc, sun))  # nichts hält: der Steg steht, das Hohlrad dreht
        self.assertFalse(jam)
        self.assertAlmostEqual(ratio[ring.name], -12 / 48, places=9)
        self.assertAlmostEqual(ratio[carrier.name], 0, places=9)

    def test_planet_on_a_rack_stops_the_carrier(self):
        """Fuzz 7/15, 7/22: kämmt ein Planet auch mit einer Zahnstange, kann der Steg nicht umlaufen"""
        sun, _ = G.lay_planetary(self.doc, 1 / 5, de=False)
        rack = G.add(self.doc, 22, kind="rack", de=False).Name
        p = self.parts()
        carrier, ring = p["carrier"][0], p["ring"][0]
        self.assertFalse(G.turn(self.doc, sun, 30))  # Hohlrad fest, Steg fest: klemmt
        G.toggle_held(self.doc, ring.name, de=False)
        gs = G.gears(self.doc)
        ratio, jam = G.train(gs, by_name(self.doc, rack))
        self.assertFalse(jam)
        self.assertAlmostEqual(ratio[carrier.name], 0, places=9)
        before = {(a.name, b.name): G.phase_error(a, b) for a, b, _ in G.links(gs) if G.meshes(a, b)}
        self.assertTrue(G.turn(self.doc, rack, 7.3))
        by = {g.name: g for g in G.gears(self.doc)}
        for (a, b), e in before.items():
            self.assertAlmostEqual((G.phase_error(by[a], by[b]) - e + 0.5) % 1.0 - 0.5, 0, places=6, msg=(a, b))

    def test_gear_bearing_prints_in_one_piece(self):
        sun, text = G.lay_planetary(self.doc, 1 / 5, height=8, helix=25, herringbone=True, de=False)
        self.assertTrue(text.endswith("prints in one piece (gear bearing)"), text)
        p = self.parts()
        self.assertEqual(p["carrier"], [])
        self.assertFalse(p["ring"][0].held)
        for g in p["spur"]:  # alle sauber im Eingriff, kein Teil schneidet ein anderes
            for q in p["spur"] + p["ring"]:
                if g.name != q.name and G.meshes(g, q):
                    self.assertAlmostEqual(G.phase_error(g, q), 0, places=6)
                    self.assertLess(shape(g).common(shape(q)).Volume, 0.05)
        self.assertTrue(G.turn(self.doc, sun, 30))


class Behaviour(DesignTest):
    """F6: Drehmoment je Rad, Spiel am Abtrieb, stoßen die Zähne beim Drehen?"""

    def test_torque_grows_as_speed_falls(self):
        a, b = G.add(self.doc, 20, de=False), G.add(self.doc, 40, de=False)
        c = G.add(self.doc, 20, de=False)
        G.place(self.doc, c.Name, by_name(self.doc, b.Name).center)  # auf b: zweite Stufe beginnt
        d = G.add(self.doc, 60, de=False)
        G.place(self.doc, d.Name, by_name(self.doc, c.Name).center + V(40, 0, 0))
        out = G.loads(self.doc, a.Name, 60, torque=1.0, efficiency=0.98)
        self.assertAlmostEqual(out[b.Name][0], -30)
        self.assertAlmostEqual(out[b.Name][1], 2 * 0.98)
        self.assertAlmostEqual(out[c.Name][1], 2 * 0.98)  # gleiche Welle, kein Eingriff dazwischen
        self.assertAlmostEqual(out[d.Name][0], 10)
        self.assertAlmostEqual(out[d.Name][1], 6 * 0.98 ** 2)
        cap = G.captions(self.doc, a.Name, 60, torque=1.0, de=True)
        self.assertTrue(cap[d.Name].startswith("↻ 10 U/min · 5,76 N·m · "), cap[d.Name])  # dahinter: hält es? (F7)
        self.assertEqual(G.captions(self.doc, a.Name, 60, de=False)[b.Name], "↺ 30 rpm")
        self.assertEqual(G.torque_text(0.0042, de=False), "4.2 N·mm")

    def test_play_adds_up_towards_the_output(self):
        a, b = G.add(self.doc, 20, de=False), G.add(self.doc, 40, de=False)
        for g in (a, b):
            g.Backlash = 0.2
        self.doc.recompute()
        out = G.loads(self.doc, a.Name, 1)
        self.assertAlmostEqual(out[b.Name][2], math.degrees(0.4 / 20), places=9)  # 0,4 mm am Teilkreis von b (r 20)
        self.assertEqual(G.play_text(self.doc, a.Name, de=False), "Play at the output (Gear 40): 1.15°")

    def test_teeth_that_collide_are_found(self):
        a, b = G.add(self.doc, 20, module=2, de=False), G.add(self.doc, 31, module=2, de=False)
        self.assertEqual(G.interference(self.doc, a.Name), [])  # richtig eingerastet: läuft frei
        self.assertEqual(G.check_text(self.doc, a.Name), ("", []))
        for g in (a, b):
            g.Backlash = 0
        self.doc.recompute()
        gb = by_name(self.doc, b.Name)
        p = gb.comp.Placement
        p.Base = p.Base + V(-0.15, 0, 0)  # 0,15 mm zu nah, koppelt noch
        gb.comp.Placement = p
        self.assertTrue(G.meshes(by_name(self.doc, a.Name), by_name(self.doc, b.Name)))
        hits = G.interference(self.doc, a.Name)
        self.assertEqual([h[:2] for h in hits], [(a.Name, b.Name)])
        text, names = G.check_text(self.doc, a.Name, de=False)
        self.assertTrue(text.startswith("Teeth of Gear 20 and Gear 31 collide at "), text)
        self.assertEqual(names, sorted([a.Name, b.Name]))


class Assistant(DesignTest):
    """F2: Übersetzung eintippen, die Räder liegen eingerastet da"""

    def test_parse(self):
        for text, speed in {"1:3,5": 1 / 3.5, "1 : 4": 0.25, "4:1": 4.0, "3,5": 1 / 3.5, "1/3": 1 / 3, "i = 2": 0.5}.items():
            self.assertAlmostEqual(G.parse_ratio(text), speed, msg=text)
        for text in ("abc", "0:1", "1:0", "", "-2"):
            self.assertIsNone(G.parse_ratio(text), text)

    def test_one_stage_smallest_gears_that_hit_it(self):
        self.assertEqual(G.design_train(1 / 3), [(12, 36, 0.0)])
        self.assertEqual(G.design_train(1 / 3.5), [(12, 42, 0.0)])
        self.assertEqual(G.design_train(2.0), [(24, 12, 0.0)])

    def test_two_stages_past_one_to_six(self):
        stages = G.design_train(1 / 20)
        self.assertEqual(len(stages), 2)
        self.assertAlmostEqual(stages[0][0] / stages[0][1] * stages[1][0] / stages[1][1], 1 / 20, places=12)
        for a, b, _ in stages:
            self.assertTrue(1 / 6 <= a / b <= 6 and 12 <= min(a, b) and max(a, b) <= 80)

    def test_centre_distance_with_profile_shift(self):
        (a, b, x), = G.design_train(0.5, 1.0, distance=40.7)
        self.assertAlmostEqual((a + b) / 2 + x, 40.7, places=6)
        self.assertTrue(0 <= x < 1)
        with self.assertRaises(ValueError):
            G.design_train(1 / 7, distance=60)
        with self.assertRaises(ValueError):
            G.design_train(0.5, distance=10)  # zu eng für zwei Räder mit 12 Zähnen

    def test_lay_one_stage(self):
        name, text = G.lay_train(self.doc, 1 / 3, de=False)
        gs = G.gears(self.doc)
        self.assertEqual(sorted(g.z for g in gs), [12, 36])
        ratio, jam = G.train(gs, by_name(self.doc, name))
        self.assertFalse(jam)
        self.assertAlmostEqual(min(ratio.values()), -1 / 3)
        self.assertEqual(text, "1 : 3 with 12/36")
        a, b = gs
        self.assertAlmostEqual(G.phase_error(a, b), 0, places=6)

    def test_lay_two_stages_beside_what_is_there(self):
        G.add(self.doc, 20, de=False)
        name, text = G.lay_train(self.doc, 1 / 20, de=False)
        gs = G.gears(self.doc)
        self.assertEqual(len(gs), 5)
        self.assertGreater(by_name(self.doc, name).center.x, 30)  # neben dem schon liegenden Rad
        ratio, jam = G.train(gs, by_name(self.doc, name))
        self.assertFalse(jam)
        self.assertEqual(len(ratio), 4)  # das alte Rad dreht nicht mit
        self.assertAlmostEqual(min(abs(r) for r in ratio.values()), 1 / 20, places=9)
        self.assertTrue(text.startswith("1 : 20 with "), text)
        self.assertNoErrors()

    def test_lay_on_a_centre_distance(self):
        name, text = G.lay_train(self.doc, 0.5, distance=40.7, de=True)
        a, b = G.gears(self.doc)
        self.assertAlmostEqual(G.distance(a, b), 40.7, places=6)
        self.assertTrue(G.meshes(a, b))
        self.assertIn("Achsabstand 40,7 mm", text)
        self.assertNoErrors()

    def test_contact_ratio(self):
        self.assertGreater(G.contact_ratio(20, 40), 1.5)
        self.assertGreater(G.contact_ratio(12, 12), 1.2)


if __name__ == "__main__":
    unittest.main()
