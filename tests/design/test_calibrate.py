# SPDX-License-Identifier: LGPL-2.1-or-later
"""12.4 Druckerprofil: Testteil (Löcher mit Spiel 0,05 … 0,40, Stift, Überhänge, Wände) und was die Antworten einstellen"""
from design import *
import DesignCalibrate as C


class TestPiece(DesignTest):
    def test_three_printable_bodies_in_the_timeline(self):
        bodies = C.make(self.doc)
        self.assertEqual([b.Label for b in bodies], ["Fit Plate", "Pin", "Limits"])
        for b in bodies:
            self.assertTrue(b.Shape.isValid() and b.Shape.Volume > 0, b.Label)
            self.assertAlmostEqual(b.Shape.BoundBox.ZMin, 0, places=6)  # liegt auf dem Bett
        self.assertEqual(len(Design.timeline(self.doc)), 3)
        boxes = [b.Shape.BoundBox for b in bodies]
        for i in range(3):
            for j in range(i + 1, 3):
                self.assertFalse(boxes[i].intersect(boxes[j]), "bodies %d and %d overlap" % (i, j))

    def test_holes_grow_by_the_clearance_per_side(self):
        plate = C.shapes()[0][1]
        radii = sorted({round(f.Surface.Radius, 3) for f in plate.Faces if hasattr(f.Surface, "Radius")} - {0.8})  # 0,8: Kerbe an Loch 1 ohne Schrift
        self.assertEqual(radii, [round(C.PIN / 2 + c, 3) for c in C.CLEARANCES])
        pin = C.shapes()[1][1]
        self.assertAlmostEqual(pin.BoundBox.XLength, C.PIN, places=6)

    def test_walls_and_fins_are_there(self):
        limits = C.shapes()[2][1]
        self.assertTrue(limits.isValid())
        self.assertAlmostEqual(limits.BoundBox.ZMax, 10, places=6)  # Wände 8 hoch auf 2 mm Platte
        # die 70°-Finne steht am weitesten über: 3 + 2 + 5 * tan 70°
        fin = [f for f in limits.Faces if f.BoundBox.ZMin > 1.9 and f.BoundBox.XMax > 17]
        self.assertTrue(fin)

    def test_answers_set_the_profile(self):
        self.assertEqual(C.values(hole=4), {"PrintFitTight": 0.1, "PrintFitNormal": 0.2, "PrintFitLoose": 0.3})
        self.assertEqual(C.values(hole=1)["PrintFitTight"], 0.0)  # nie negativ
        self.assertEqual(C.values(angle=50, wall=0.6), {"OverhangAngle": 50.0, "MinWall": 0.6})
        self.assertEqual(C.values(), {})

    def test_apply_writes_what_fit_and_thread_read(self):
        grp = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD")
        try:
            C.apply(hole=6)
            self.assertAlmostEqual(grp.GetFloat("PrintFitNormal"), 0.3)
            self.assertAlmostEqual(grp.GetFloat("PrintFitLoose"), 0.4)
        finally:
            C.apply(hole=4)  # zurück auf die Vorgaben 0,1 / 0,2 / 0,3



class Measure(DesignTest):
    """C12 Nachmessen: gemessene Durchmesser → Ausgleichsgerade je Art → Druck-Schritte zeichnen ausgeglichen"""

    def tearDown(self):
        C.forget()
        super().tearDown()

    def test_numbers_as_people_and_calipers_type_them(self):
        for text, value in (("5,31", 5.31), ("5.31", 5.31), (" 5.31 mm", 5.31), ("Ø20,02", 20.02), ("12", 12.0)):
            self.assertAlmostEqual(C.parse_number(text), value, msg=text)
        for text in ("", "abc", "-3", "0", "nan", "inf"):
            self.assertIsNone(C.parse_number(text), text)

    def test_line_through_the_measurements(self):
        self.assertEqual(C.fit_line([]), (1.0, 0.0))
        k, c = C.fit_line([(5, 4.8), (5, 4.82)])  # ein Durchmesser: nur verschieben
        self.assertEqual(k, 1.0)
        self.assertAlmostEqual(c, -0.19)
        k, c = C.fit_line([(5, 4.85), (10, 9.8), (20, 19.7)])  # größere Löcher verlieren mehr
        self.assertAlmostEqual(k, 0.99, places=6)
        self.assertAlmostEqual(c, -0.1, places=6)
        k, _ = C.fit_line([(5, 5), (7, 9)])  # Unsinn: Steigung bleibt in 0,9 … 1,1
        self.assertEqual(k, 1.1)

    def test_learn_and_draw_holes_larger(self):
        result = C.learn([(True, 5.0, 4.8), (True, 20.0, 19.8), (False, 8.0, 8.1)])
        self.assertEqual((result["holes"], result["shafts"], result["rejected"]), (2, 1, []))
        self.assertAlmostEqual(C.compensation(5, True), 0.2, places=6)
        self.assertAlmostEqual(C.compensation(8, False), -0.1, places=6)
        self.assertAlmostEqual(Design.printCompensation(5, True), 0.2, places=6)  # C++ liest dasselbe
        self.assertAlmostEqual(Design.printCompensation(8, False), -0.1, places=6)
        C.learn([(True, 10.0, 9.8)])  # dazu, nicht statt
        self.assertEqual(len(C.measurements()), 4)
        C.forget()
        self.assertEqual((C.measurements(), C.compensation(5, True), Design.printCompensation(5, True)), ([], 0.0, 0.0))

    def test_typos_are_skipped(self):
        result = C.learn([(True, 5.5, 55.0), (True, 5.5, None), (True, 5.5, 5.3)])
        self.assertEqual(len(result["rejected"]), 2)
        self.assertEqual(result["holes"], 1)
        self.assertAlmostEqual(C.compensation(5.5, True), 0.2, places=6)

    def test_print_fit_hole_grows_by_the_learned_amount_at_once(self):
        from test_purpose import bored_block, fitting, radii, round_face
        hole = bored_block(self.doc, 10, 10)
        f = fitting(self.doc, [(hole, round_face(hole))], Fit="3D print normal", Clearance=0.2)
        self.assertAlmostEqual(2 * radii(hole)[0], 20.4, places=4)
        C.learn([(True, 5.0, 4.8), (True, 20.0, 19.8)])  # rechnet offene Designs gleich neu
        self.assertNoErrors()
        self.assertAlmostEqual(2 * radii(hole)[0], 20.6, places=4)
        C.forget()
        self.assertAlmostEqual(2 * radii(hole)[0], 20.4, places=4)
        self.assertEqual(f.Play, "+0.40 mm")  # das Spiel der Paarung bleibt, der Ausgleich gleicht nur den Drucker aus

    def test_iso_fit_is_not_compensated(self):
        from test_purpose import bored_block, fitting, radii, round_face
        C.learn([(True, 5.0, 4.8), (True, 20.0, 19.8)])
        hole = bored_block(self.doc, 10, 10)
        fitting(self.doc, [(hole, round_face(hole))], Fit="H7/h6")
        self.assertAlmostEqual(2 * radii(hole)[0], 20.0105, places=3)  # gefräst, nicht gedruckt

    def test_heat_set_insert_hole(self):
        from test_purpose import plates, radii
        C.learn([(True, 4.0, 3.85)])
        up, low = plates(self.doc)
        f = Design.fastenerAt(up, V(0, 0, 15), V(0, 0, -1))
        f.Size = "M3"
        f.Bottom = "Heat-set insert"
        self.doc.recompute()
        self.assertNoErrors()
        self.assertAlmostEqual(radii(low)[0], 2.075, places=4)  # Ø4 + 0,15

    def test_printed_thread_gets_the_hole_and_shaft_correction(self):
        from test_purpose import radii, round_face, shaft
        b = shaft(self.doc, 4, 20)
        dress(self.doc, "Design::Thread", b, [round_face(b)], ForPrinting=True)
        before = radii(b)[0]
        C.learn([(False, 8.0, 8.1)])  # Wellen kommen 0,1 dicker heraus: Gewinde 0,05 je Seite schlanker
        self.assertNoErrors()
        self.assertAlmostEqual(before - radii(b)[0], 0.05, places=3)

    def test_same_ids_as_the_workshop_sheet(self):
        import DesignSheet as S
        from test_hole import hole
        b = box(self.doc, 40, 20, 10, at=(-20, -10))[1]
        hole(self.doc, b, [(-10, 0), (0, 0)], 10, Diameter=4, ThroughAll=True)
        hole(self.doc, b, [(10, 0)], 10, Diameter=6, ThroughAll=True)
        rows = S.measurable(self.doc, de=False)
        self.assertEqual(sorted((r["id"], r["diameter"], r["inner"]) for r in rows),
                         [("A1", 4.0, True), ("A2", 4.0, True), ("B1", 6.0, True)])
        sheet = {r[0]: r[3] for r in S.pages(self.doc, de=False)[0].meta["holes"]}
        self.assertEqual({r["id"]: r["text"] for r in rows}, sheet)

    def test_gear_span_makes_the_teeth_thinner(self):
        """F8: Zahnweite W_k nachmessen; was sie zu dick herauskommt, zeichnen alle Räder ihre Zähne dünner"""
        import math
        import DesignGears as G
        import DesignSheet as S
        g = G.add(self.doc, 20, module=1.5, height=6, de=False)
        self.doc.recompute()
        body = g.Bodies[0]
        rack = G.add(self.doc, 10, module=1.5, height=6, de=False, kind="rack")
        self.doc.recompute()
        k, width = S.span_width(1.5, 20, 20, 0.0, g.Backlash.Value)
        rows = [r for r in S.measurable(self.doc, de=False) if r.get("span")]
        self.assertEqual([(r["id"], r["diameter"], r["inner"]) for r in rows], [("W%d" % k, round(width, 4), False)])
        self.assertEqual(rows[0]["text"], "Spur gear z20: span over %d teeth (caliper)" % k)
        vol, rack_vol = body.Shape.Volume, rack.Shape.Volume
        result = C.learn([("w", width, width + 0.1), (True, 5.0, 4.8)])  # gedruckt 0,1 mm zu breit über die Zähne
        self.assertEqual((result["gears"], result["holes"], result["shafts"]), (1, 1, 0))
        self.assertAlmostEqual(Design.printGearSpan(), 0.1, places=6)  # C++ liest dasselbe
        self.assertEqual(C.measurements()[0][0], "w")  # gespeichert und wieder gelesen
        self.assertNoErrors()
        self.assertLess(body.Shape.Volume, vol - 1)  # sofort dünner, ohne die Räder anzufassen
        self.assertLess(rack.Shape.Volume, rack_vol - 0.5)
        # gezeichnet ist die Zahnweite jetzt genau 0,1 kleiner: gedruckt kommt heraus, was das Blatt verlangt
        again = [r for r in S.measurable(self.doc, de=False) if r.get("span")][0]
        self.assertAlmostEqual(again["diameter"], width - 0.1, places=4)
        C.learn([("w", 10.0, 9.0)], replace=True)  # viel zu dünn: mehr als Spiel 0 geht nicht, das Rad bleibt heil
        self.assertNoErrors()
        self.assertAlmostEqual(Design.printGearSpan(), -1.0, places=6)
        C.forget()
        self.assertEqual(Design.printGearSpan(), 0.0)
        self.assertAlmostEqual(body.Shape.Volume, vol, places=3)


if __name__ == "__main__":
    unittest.main()
