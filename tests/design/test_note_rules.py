# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Notiz rechnet rückwärts: Regeln (B10) mit Hinweis dahinter, Ziele (A4) ändern den Parameter, bis die Größe
stimmt, Kippt es? (A3) aus Schwerpunkt und Standfläche, Varianten-Galerie (A5)"""
from design import *
import DesignCost
import DesignNotes as N


def note(doc, text):
    n = doc.addObject("Design::Note", "Note")
    n.Text = text
    Design.syncNoteParameters(n)
    return n


def param_box(doc, w="Width"):
    """Quader 40 × 20 × 10, Breite aus dem Parameter w"""
    sk = sketch(doc, rect(0, 0, 40, 20))
    f, b = extrude(doc, sk, 10)
    return f, b


class Parse(DesignTest):
    def test_rules_in_both_languages(self):
        cases = {
            "Regel: Wand ≥ 1,6 mm": ("wall", 1.6), "Rule: Wall >= 1.6 mm": ("wall", 1.6),
            "Regel: Überhang ≤ 50°": ("overhang", 50.0), "Rule: overhang at most 45°": ("overhang", 45.0),
            "Regel: nur M3, M4": ("only", ["M3", "M4"]), "Rule: only M3 and M5": ("only", ["M3", "M5"]),
            "Regel: passt in 180 × 180 × 100": ("fits", [100.0, 180.0, 180.0]),
            "Rule: fits in 100 x 50 x 20 mm": ("fits", [20.0, 50.0, 100.0]),
            "Regel: Masse ≤ 1,2 kg": ("mass", 1200.0), "Rule: Mass <= 120 g": ("mass", 120.0),
            "Regel: Filament ≤ 50 g": ("filament", 50.0), "Regel: Druckzeit ≤ 2 h": ("time", 7200),
            "Regel: Bohrung ≥ 3 mm": ("hole", 3.0), "Regel: steht bis 15°": ("stands", 15.0),
            "Rule: stands": ("stands", 0.0),
        }
        for text, expected in cases.items():
            self.assertEqual(N.parse_rule(text), expected, text)
            self.assertEqual(N.parse_rule(text + " → ok"), expected, text + " with hint")
        for text in ("Regel: irgendwas", "Wand = 2 mm", "Regel: nur Schrauben", "Rule:"):
            self.assertIsNone(N.parse_rule(text), text)

    def test_goals(self):
        self.assertEqual(N.parse_goal("Ziel: Masse = 80 g mit Wand"), ("mass", 80.0, "Wand"))
        self.assertEqual(N.parse_goal("Goal: Print time = 1,5 h by Wall"), ("time", 5400.0, "Wall"))
        self.assertEqual(N.parse_goal("Goal: Height = 4 cm with H → H = 40"), ("height", 40.0, "H"))
        self.assertIsNone(N.parse_goal("Ziel: Glück = 3 mit Wand"))


class Rules(DesignTest):
    def test_fits_and_hint_written_back(self):
        box(self.doc, 40, 20, 10)
        n = note(self.doc, "Regel: passt in 50 × 30 × 20\nRule: fits in 30 x 30 x 30")
        broken = N.update(self.doc, de=True)
        lines = n.Text.split("\n")
        self.assertEqual(lines[0], "Regel: passt in 50 × 30 × 20 → ok")
        self.assertTrue(lines[1].startswith("Rule: fits in 30 x 30 x 30 ⚠ ist 40 × 20 × 10 mm"), lines[1])
        self.assertEqual(len(broken), 1)
        N.update(self.doc, de=True)  # zweimal: kein doppelter Hinweis
        self.assertEqual(n.Text.split("\n")[0], "Regel: passt in 50 × 30 × 20 → ok")

    def test_only_these_screws(self):
        from test_hole import hole
        b = box(self.doc, 40, 20, 10, at=(-20, -10))[1]
        hole(self.doc, b, [(0, 0)], 10, Standard="ISO metric", Size="M5x0.8", Kind="Tapped hole", Depth=6)
        n = note(self.doc, "Rule: only M3, M4")
        N.update(self.doc, de=False)
        self.assertTrue(n.Text.endswith("⚠ also M5"), n.Text)

    def test_wall_rule_finds_a_thin_shell(self):
        _, b = box(self.doc, 40, 40, 20)
        dress(self.doc, "Design::Shell", b, [top_face(b)], Size=1.0)
        n = note(self.doc, "Regel: Wand ≥ 1,6 mm\nRegel: Wand ≥ 0,8 mm")
        N.update(self.doc, de=True)
        lines = n.Text.split("\n")
        self.assertIn("⚠ Wand dünner als 1,6 mm", lines[0])
        self.assertTrue(lines[1].endswith("→ ok"), lines[1])

    def test_smallest_hole(self):
        _, b = box(self.doc, 40, 20, 10)
        extrude(self.doc, sketch(self.doc, circle(10, 10, 1.2)), 10, op="Cut", bodies=[b])
        n = note(self.doc, "Rule: Hole >= 3 mm")
        N.update(self.doc, de=False)
        self.assertTrue(n.Text.endswith("⚠ hole Ø2.4"), n.Text)

    def test_filament_and_time_from_the_estimate(self):
        box(self.doc, 40, 40, 20)
        n = note(self.doc, "Rule: Filament <= 1 g\nRule: Print time <= 100 h")
        broken = N.update(self.doc, de=False)
        lines = n.Text.split("\n")
        self.assertIn("⚠ ≈ ", lines[0])
        self.assertIn("→ ≈ ", lines[1])
        self.assertEqual(len(broken), 1)


class Stability(DesignTest):
    def test_box_stands_and_tips_toward_the_narrow_side(self):
        box(self.doc, 40, 10, 40, at=(-20, -5))  # schmal in y: kippt nach vorn oder hinten
        s = N.stability(self.doc)
        self.assertTrue(s["stands"])
        self.assertAlmostEqual(s["angle"], math.degrees(math.atan2(5, 20)), places=3)
        self.assertAlmostEqual(abs(s["toward"][1]), 1.0, places=6)
        self.assertIn("It stands", N.tip_text(self.doc, de=False))

    def test_overhanging_part_tips(self):
        # L-Form: Fuß 10 × 10, darauf ein langer Arm weit über den Fuß hinaus
        box(self.doc, 10, 10, 2)
        sk = sketch(self.doc, rect(0, 0, 80, 10), App.Placement(V(0, 0, 2), App.Rotation()))
        extrude(self.doc, sk, 10)
        s = N.stability(self.doc)
        self.assertFalse(s["stands"])
        self.assertEqual(N.direction_word(s["toward"], False), "to the right")
        n = note(self.doc, "Regel: steht")
        N.update(self.doc, de=True)
        self.assertIn("⚠ kippt", n.Text)

    def test_body_of_two_pieces(self):
        # ein Körper aus zwei getrennten Teilen (Compound): Schwerpunkt über beide, kein Absturz (Fuzz, 01.12.)
        _, b = box(self.doc, 10, 10, 10)
        extrude(self.doc, sketch(self.doc, rect(30, 0, 40, 10)), 10, op="Join", bodies=[b])
        self.assertEqual(len(b.Shape.Solids), 2)
        s = N.stability(self.doc)
        self.assertTrue(s["stands"])
        self.assertAlmostEqual(s["height"], 5, places=6)

    def test_stands_rule_with_angle(self):
        box(self.doc, 40, 40, 10, at=(-20, -20))
        n = note(self.doc, "Rule: stands up to 30°\nRule: stands up to 80°")
        N.update(self.doc, de=False)
        lines = n.Text.split("\n")
        self.assertTrue(lines[0].endswith("→ up to 76°") or "→ up to 7" in lines[0], lines[0])
        self.assertIn("⚠ tips at", lines[1])


class Goals(DesignTest):
    def test_height_by_a_parameter(self):
        n = note(self.doc, "Tall = 10 mm\nGoal: Height = 25 mm by Tall")
        sk = sketch(self.doc, rect(0, 0, 20, 20))
        f, b = extrude(self.doc, sk, 10)
        f.setExpression("Distance", "Parameters.Tall")
        self.doc.recompute()
        N.update(self.doc, de=False)
        self.assertAlmostEqual(b.Shape.BoundBox.ZLength, 25, delta=0.05)
        lines = n.Text.split("\n")
        self.assertTrue(lines[0].startswith("Tall = 25"), lines[0])     # die Parameterzeile folgt
        self.assertIn("→ Tall = 25", lines[1])
        self.assertNoErrors()

    def test_mass_by_wall_thickness(self):
        n = note(self.doc, "Wall = 3 mm\nZiel: Volumen = 9 cm³ mit Wall")
        _, b = box(self.doc, 40, 40, 20)
        s = dress(self.doc, "Design::Shell", b, [top_face(b)], Size=3)
        s.setExpression("Size", "Parameters.Wall")
        self.doc.recompute()
        N.update(self.doc, de=True)
        self.assertAlmostEqual(b.Shape.Volume / 1000, 9.0, delta=0.02)
        self.assertIn("→ Wall = ", n.Text)

    def test_unreachable_and_unknown(self):
        n = note(self.doc, "Tall = 10 mm\nGoal: Height = 25 mm by Nope\nGoal: Height = 0 mm by Tall")
        f, b = extrude(self.doc, sketch(self.doc, rect(0, 0, 20, 20)), 10)
        f.setExpression("Distance", "Parameters.Tall")
        self.doc.recompute()
        N.update(self.doc, de=False)
        lines = n.Text.split("\n")
        self.assertIn("⚠ no parameter Nope in a note", lines[1])
        self.assertIn("⚠ not reachable, closest:", lines[2])
        self.assertNoErrors()


class Variants(DesignTest):
    """A5 Varianten-Galerie: Stufen durchrechnen, danach steht alles wie vorher; eine Stufe übernehmen"""

    def tall(self, text="Tall = 10 mm"):
        n = note(self.doc, text)
        f, b = extrude(self.doc, sketch(self.doc, rect(0, 0, 20, 20)), 10)
        f.setExpression("Distance", "Parameters.Tall")
        self.doc.recompute()
        return n, f, b

    def test_steps(self):
        self.assertEqual(N.steps(10), [5, 7.5, 10, 12.5, 15])
        self.assertEqual(N.steps(0), [-2, -1, 0, 1, 2])
        self.assertEqual(N.steps(4, whole=True), [2, 3, 4, 5, 6])
        self.assertEqual(N.steps(3, whole=True), [2, 3, 4])  # 1,5 … 4,5 gerundet, ohne doppelte
        self.assertEqual(N.steps(0, 1, 3, count=4), [1, 1 + 2 / 3, 1 + 4 / 3, 3])

    def test_parameter_in_steps_and_everything_back(self):
        n, f, b = self.tall()
        text = n.Text
        out = N.gallery(self.doc, "Tall")
        self.assertEqual([v["value"] for v in out], [5, 7.5, 10, 12.5, 15])
        self.assertEqual([v["current"] for v in out], [False, False, True, False, False])
        for v in out:
            self.assertTrue(v["ok"])
            self.assertAlmostEqual(v["size"][2], v["value"], places=6)
            self.assertEqual(v["light"], "green")  # steht auf dem Bett, nichts hängt über
        self.assertLess(out[0]["grams"], out[-1]["grams"])
        self.assertLess(out[0]["time"], out[-1]["time"])
        self.assertLess(out[0]["radius"], out[-1]["radius"])
        self.assertEqual(n.Text, text)
        self.assertAlmostEqual(b.Shape.BoundBox.ZLength, 10, places=6)
        self.assertEqual(N.variant_lines(out[0], "mm", de=False)[:2], ["5 mm", "≈ %s · %s" % (
            DesignCost.format_time(out[0]["time"]), DesignCost.format_grams(out[0]["grams"]))])
        self.assertNoErrors()

    def test_take_a_step(self):
        n, f, b = self.tall()
        N.take(self.doc, "Tall", 12.5)
        self.assertAlmostEqual(b.Shape.BoundBox.ZLength, 12.5, places=6)
        self.assertTrue(n.Text.startswith("Tall = 12.5 mm"), n.Text)

    def test_a_step_that_does_not_compute(self):
        n, f, b = self.tall()
        out = N.gallery(self.doc, "Tall", [0, 10])
        self.assertFalse(out[0]["ok"])
        self.assertEqual(out[0]["light"], "red")
        self.assertEqual(N.variant_lines(out[0], "mm", de=True), ["0 mm", "rechnet so nicht"])
        self.assertTrue(out[1]["ok"])
        self.assertAlmostEqual(b.Shape.BoundBox.ZLength, 10, places=6)
        self.assertNoErrors()

    def test_configuration_columns(self):
        n = note(self.doc, "Größe: S | M | L\nBreite = 20 mm | 30 mm | 40 mm")
        f, b = extrude(self.doc, sketch(self.doc, rect(0, 0, 20, 20)), 10)
        f.setExpression("Distance", "Parameters.Breite")
        self.doc.recompute()
        text = n.Text
        self.assertEqual([(c["name"], c["kind"], c["options"], c["value"]) for c in N.gallery_choices(self.doc, de=False)
                          if c["kind"] == "configuration"], [("Größe", "configuration", ["S", "M", "L"], "S")])
        out = N.gallery(self.doc, "Größe")
        self.assertEqual([(v["value"], v["current"]) for v in out], [("S", True), ("M", False), ("L", False)])
        self.assertEqual([round(v["size"][2], 6) for v in out], [20, 30, 40])
        self.assertEqual(n.Text, text)  # keine Auswahlzeile übrig
        self.assertAlmostEqual(b.Shape.BoundBox.ZLength, 20, places=6)
        N.take(self.doc, "Größe", "L")
        self.assertIn("Größe = L", n.Text)
        self.assertAlmostEqual(b.Shape.BoundBox.ZLength, 40, places=6)
        self.assertEqual(N.find_choice(self.doc, "groesse"), "Größe")
        self.assertEqual(N.find_choice(self.doc, "brei"), "Breite")
        self.assertIsNone(N.find_choice(self.doc, "nope"))
        self.assertNoErrors()

    def test_parameter_without_note_keeps_no_formula(self):
        pset = Design.parameterSet(self.doc, True)
        pset.addProperty("App::PropertyQuantity", "Depth", "Parameters", "Depth")
        pset.setExpression("Depth", "8 mm")  # wie das Parameter-Fenster, dann ohne Formel: nur der Wert bleibt
        self.doc.recompute()
        pset.setExpression("Depth", None)
        f, b = extrude(self.doc, sketch(self.doc, rect(0, 0, 20, 20)), 10)
        f.setExpression("Distance", "Parameters.Depth")
        self.doc.recompute()
        out = N.gallery(self.doc, "Depth", [4, 12])
        self.assertEqual([round(v["size"][2], 6) for v in out], [4, 12])
        self.assertEqual([e for p, e in pset.ExpressionEngine if p.strip(".") == "Depth"], [])
        self.assertAlmostEqual(pset.Depth.Value, 8)
        self.assertAlmostEqual(b.Shape.BoundBox.ZLength, 8, places=6)
        with self.assertRaises(ValueError):
            N.gallery(self.doc, "Nope")

    def test_words_under_the_picture(self):
        base = {"value": 2.5, "ok": True, "time": 600, "grams": 12.0, "mass": 0.0, "overhang": 0.0, "thin": 0.0}
        self.assertEqual(N.variant_lines(dict(base, light="green"), "mm", de=True),
                         ["2,5 mm", "≈ 10 min · 12 g", "Ohne Stützen"])
        self.assertEqual(N.variant_lines(dict(base, light="red", overhang=123.4, mass=15.0), "mm", de=False),
                         ["2.5 mm", "≈ 10 min · 12 g", "Mass 15 g", "Overhang 123 mm²"])
        self.assertEqual(N.variant_lines(dict(base, value="M", light="yellow", thin=4.3), de=True)[-1],
                         "Dünn: 4,3 mm²")


if __name__ == "__main__":
    unittest.main()
